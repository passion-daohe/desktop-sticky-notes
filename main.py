import ctypes
import gc
import os
import subprocess
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

from PyQt5 import QtCore, QtGui, QtWidgets

from hotkey import (
    GlobalHotkeyManager,
    HOTKEY_PRESETS,
    acquire_single_instance_or_wake,
)
from storage import (
    APP_DIR,
    StorageManager,
    is_autostart_enabled,
    set_autostart,
    today_str,
)
from themes import THEMES, build_stylesheet
from updater import UpdateCheckThread
from version import APP_VERSION, GITHUB_REPO_URL
from widgets import NoteCard, QuickPlainTextEdit, TaskCard, UpdateDialog, paint_soft_shadow


WEEKDAYS_CN = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def trim_working_set() -> None:
    """Ask Windows to release unused paged-in memory pages while keeping wake-up instant."""
    try:
        gc.collect()
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        ctypes.windll.psapi.EmptyWorkingSet(handle)
    except Exception:
        pass


def create_app_icon() -> QtGui.QIcon:
    pixmap = QtGui.QPixmap(64, 64)
    pixmap.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)

    # Sticky note yellow-amber rounded card
    rect = QtCore.QRectF(6, 6, 52, 52)
    painter.setBrush(QtGui.QColor("#F59E0B"))
    painter.setPen(QtGui.QPen(QtGui.QColor("#D97706"), 2))
    painter.drawRoundedRect(rect, 12, 12)

    # Folded corner highlight
    path = QtGui.QPainterPath()
    path.moveTo(42, 58)
    path.lineTo(58, 42)
    path.lineTo(42, 42)
    path.closeSubpath()
    painter.fillPath(path, QtGui.QColor("#FDE68A"))

    # Crisp lines representing notes & tasks
    painter.setPen(QtGui.QPen(QtGui.QColor("#FFFFFF"), 3.2, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
    painter.drawLine(17, 22, 46, 22)
    painter.drawLine(17, 33, 42, 33)
    painter.drawLine(17, 44, 34, 44)
    painter.end()
    return QtGui.QIcon(pixmap)


def format_today_cn() -> str:
    now = datetime.now()
    return f"{now.month}月{now.day}日 {WEEKDAYS_CN[now.weekday()]}"


def force_foreground_window(hwnd: int) -> None:
    """Reliably bring a window to foreground on Windows even when another app has focus."""
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        fg_hwnd = user32.GetForegroundWindow()
        cur_tid = kernel32.GetCurrentThreadId()
        fg_tid = user32.GetWindowThreadProcessId(fg_hwnd, None) if fg_hwnd else 0

        attached = False
        if fg_tid and fg_tid != cur_tid:
            attached = bool(user32.AttachThreadInput(fg_tid, cur_tid, True))
        try:
            user32.ShowWindow(hwnd, 5)  # SW_SHOW
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(fg_tid, cur_tid, False)
    except Exception:
        pass


class DraggableHeader(QtWidgets.QFrame):
    double_clicked = QtCore.pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_pos = None

    def mousePressEvent(self, event: QtGui.QMouseEvent):
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.window().frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QtGui.QMouseEvent):
        if self._drag_pos is not None and event.buttons() & QtCore.Qt.LeftButton:
            self.window().move(event.globalPos() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QtGui.QMouseEvent):
        if event.button() == QtCore.Qt.LeftButton:
            self.double_clicked.emit()
            event.accept()


class StickyNoteWindow(QtWidgets.QWidget):
    def __init__(self, storage: StorageManager):
        super().__init__()
        self.storage = storage
        self.capture_mode = "note"  # "note" or "task"
        self.new_task_recurring = True
        self.active_tab = self.storage.get_setting("active_tab", "all")
        self.is_collapsed = bool(self.storage.get_setting("collapsed", False))
        self.expanded_height = int(self.storage.get_setting("geometry", [None, None, 370, 560])[3] or 560)
        self.hotkey_label = ""
        self.hotkey_manager = None
        self._update_thread = None
        self._notified_tray_once = False
        self._force_quit = False

        # Debounced geometry saver to avoid disk I/O spam while dragging/resizing
        self._geom_save_timer = QtCore.QTimer(self)
        self._geom_save_timer.setSingleShot(True)
        self._geom_save_timer.setInterval(500)
        self._geom_save_timer.timeout.connect(self._save_geometry)

        self.app_icon = create_app_icon()
        self.setWindowIcon(self.app_icon)
        self.setWindowTitle("桌面闪念便签")
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        self.setMinimumWidth(310)
        self.setMinimumHeight(64)

        self._apply_window_flags(initial=True)
        self._build_ui()
        self._apply_theme(self.storage.get_setting("theme", "warm_paper"))
        self._apply_opacity(float(self.storage.get_setting("opacity", 0.96)))
        self._restore_geometry()
        self._setup_tray()
        self._setup_timers()
        self.refresh_all()

        if self.is_collapsed:
            self._apply_collapsed_state(True, save=False)

    def _apply_window_flags(self, initial: bool = False):
        always_on_top = bool(self.storage.get_setting("always_on_top", True))
        flags = QtCore.Qt.FramelessWindowHint | QtCore.Qt.Tool
        if always_on_top:
            flags |= QtCore.Qt.WindowStaysOnTopHint
        was_visible = self.isVisible()
        self.setWindowFlags(flags)
        if not initial and was_visible:
            self.show()

    def _build_ui(self):
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        self.container = QtWidgets.QFrame()
        self.container.setObjectName("mainContainer")
        outer.addWidget(self.container)

        root = QtWidgets.QVBoxLayout(self.container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- Header Bar ----
        self.header = DraggableHeader()
        self.header.setObjectName("headerBar")
        self.header.setFixedHeight(46)
        self.header.double_clicked.connect(self.toggle_collapse)

        h_layout = QtWidgets.QHBoxLayout(self.header)
        h_layout.setContentsMargins(12, 6, 8, 6)
        h_layout.setSpacing(4)

        title_col = QtWidgets.QVBoxLayout()
        title_col.setSpacing(0)
        self.title_lbl = QtWidgets.QLabel("✨ 闪念便签")
        self.title_lbl.setObjectName("appTitle")
        self.date_lbl = QtWidgets.QLabel(format_today_cn())
        self.date_lbl.setObjectName("dateBadge")
        title_col.addWidget(self.title_lbl)
        title_col.addWidget(self.date_lbl)
        h_layout.addLayout(title_col)
        h_layout.addStretch()

        self.pin_btn = QtWidgets.QPushButton("📌")
        self.pin_btn.setProperty("class", "headerBtn")
        self.pin_btn.setToolTip("切换窗口置顶 / 贴在桌面")
        self.pin_btn.clicked.connect(self.toggle_always_on_top)
        h_layout.addWidget(self.pin_btn)

        self.menu_btn = QtWidgets.QPushButton("⚙")
        self.menu_btn.setProperty("class", "headerBtn")
        self.menu_btn.setToolTip("主题、透明度、开机自启与导出")
        self.menu_btn.clicked.connect(self.open_settings_menu)
        h_layout.addWidget(self.menu_btn)

        self.collapse_btn = QtWidgets.QPushButton("—")
        self.collapse_btn.setProperty("class", "headerBtn")
        self.collapse_btn.setToolTip("收起 / 展开（也可双击标题栏）")
        self.collapse_btn.clicked.connect(self.toggle_collapse)
        h_layout.addWidget(self.collapse_btn)

        self.close_btn = QtWidgets.QPushButton("×")
        self.close_btn.setObjectName("closeBtn")
        self.close_btn.setProperty("class", "headerBtn")
        self.close_btn.setToolTip("最小化到托盘（随时按快捷键唤起）")
        self.close_btn.clicked.connect(self.hide_to_tray)
        h_layout.addWidget(self.close_btn)

        root.addWidget(self.header)

        # ---- Body Container (hidden when collapsed) ----
        self.body = QtWidgets.QWidget()
        body_layout = QtWidgets.QVBoxLayout(self.body)
        body_layout.setContentsMargins(12, 10, 12, 6)
        body_layout.setSpacing(9)

        # Quick Capture Box
        self.capture_box = QtWidgets.QFrame()
        self.capture_box.setObjectName("quickCaptureBox")
        cap_layout = QtWidgets.QVBoxLayout(self.capture_box)
        cap_layout.setContentsMargins(9, 7, 9, 7)
        cap_layout.setSpacing(5)

        self.quick_input = QuickPlainTextEdit()
        self.quick_input.submitted.connect(self.on_quick_submit)
        self.quick_input.focus_changed.connect(self._on_input_focus_changed)
        cap_layout.addWidget(self.quick_input)

        cap_bar = QtWidgets.QHBoxLayout()
        cap_bar.setSpacing(6)

        self.mode_btn = QtWidgets.QPushButton("💡 记闪念")
        self.mode_btn.setObjectName("modeToggleBtn")
        self.mode_btn.setToolTip("点击切换：记录闪念 / 添加任务（也可输入 #todo 开头直接建任务）")
        self.mode_btn.clicked.connect(self.toggle_capture_mode)
        cap_bar.addWidget(self.mode_btn)

        self.recurring_btn = QtWidgets.QPushButton("🔁 每日")
        self.recurring_btn.setObjectName("recurringToggleBtn")
        self.recurring_btn.setProperty("active", "true")
        self.recurring_btn.setToolTip("每日任务会在每天凌晨自动重置勾选状态")
        self.recurring_btn.clicked.connect(self.toggle_new_task_recurring)
        self.recurring_btn.setVisible(False)
        cap_bar.addWidget(self.recurring_btn)

        cap_bar.addStretch()

        self.send_btn = QtWidgets.QPushButton("记下来")
        self.send_btn.setObjectName("sendBtn")
        self.send_btn.clicked.connect(self.on_quick_submit)
        cap_bar.addWidget(self.send_btn)

        cap_layout.addLayout(cap_bar)
        body_layout.addWidget(self.capture_box)

        # Tabs Row
        tab_row = QtWidgets.QHBoxLayout()
        tab_row.setSpacing(6)
        self.tab_all_btn = QtWidgets.QPushButton("总览")
        self.tab_tasks_btn = QtWidgets.QPushButton("每日任务")
        self.tab_notes_btn = QtWidgets.QPushButton("闪念库")
        for key, btn in [
            ("all", self.tab_all_btn),
            ("tasks", self.tab_tasks_btn),
            ("notes", self.tab_notes_btn),
        ]:
            btn.setProperty("class", "tabBtn")
            btn.clicked.connect(lambda _=False, k=key: self.switch_tab(k))
            tab_row.addWidget(btn)
        tab_row.addStretch()
        body_layout.addLayout(tab_row)

        # Search input (shown in notes tab)
        self.search_input = QtWidgets.QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("🔍 搜索闪念关键词...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self.refresh_content)
        self.search_input.setVisible(False)
        body_layout.addWidget(self.search_input)

        # Scroll Area
        self.scroll_area = QtWidgets.QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.scroll_content = QtWidgets.QWidget()
        self.scroll_content.setObjectName("scrollContent")
        self.content_layout = QtWidgets.QVBoxLayout(self.scroll_content)
        self.content_layout.setContentsMargins(0, 2, 4, 6)
        self.content_layout.setSpacing(7)
        self.scroll_area.setWidget(self.scroll_content)
        body_layout.addWidget(self.scroll_area, 1)

        # Footer Row with Hotkey Hint & Resize Grip
        footer = QtWidgets.QHBoxLayout()
        footer.setContentsMargins(2, 0, 0, 2)
        self.footer_hint = QtWidgets.QLabel("自动保存 · 拖标题栏移动")
        self.footer_hint.setObjectName("footerHint")
        footer.addWidget(self.footer_hint)
        footer.addStretch()
        self.size_grip = QtWidgets.QSizeGrip(self)
        self.size_grip.setFixedSize(14, 14)
        footer.addWidget(self.size_grip, 0, QtCore.Qt.AlignBottom | QtCore.Qt.AlignRight)
        body_layout.addLayout(footer)

        root.addWidget(self.body, 1)

        self._update_capture_ui()
        self._update_pin_button()

    def _on_input_focus_changed(self, focused: bool):
        self.capture_box.setProperty("focused", "true" if focused else "false")
        self.capture_box.style().unpolish(self.capture_box)
        self.capture_box.style().polish(self.capture_box)

    def _apply_theme(self, theme_key: str):
        if theme_key not in THEMES:
            theme_key = "warm_paper"
        self.storage.set_setting("theme", theme_key)
        self.setStyleSheet(build_stylesheet(theme_key))

    def _apply_opacity(self, value: float):
        value = max(0.55, min(1.0, value))
        self.storage.set_setting("opacity", value)
        self.setWindowOpacity(value)

    def _update_pin_button(self):
        pinned = bool(self.storage.get_setting("always_on_top", True))
        self.pin_btn.setProperty("active", "true" if pinned else "false")
        self.pin_btn.style().unpolish(self.pin_btn)
        self.pin_btn.style().polish(self.pin_btn)
        self.pin_btn.setToolTip("当前：窗口置顶（点击切换为普通桌面窗口）" if pinned else "当前：普通桌面窗口（点击切换为置顶）")

    def toggle_always_on_top(self):
        current = bool(self.storage.get_setting("always_on_top", True))
        self.storage.set_setting("always_on_top", not current)
        self._apply_window_flags(initial=False)
        self._update_pin_button()

    def toggle_collapse(self):
        self._apply_collapsed_state(not self.is_collapsed, save=True)

    def _apply_collapsed_state(self, collapsed: bool, save: bool = True):
        if not self.is_collapsed and collapsed:
            self.expanded_height = max(360, self.height())
        self.is_collapsed = collapsed
        self.body.setVisible(not collapsed)
        self.header.setProperty("collapsed", "true" if collapsed else "false")
        self.header.style().unpolish(self.header)
        self.header.style().polish(self.header)
        self.collapse_btn.setText("▢" if collapsed else "—")
        if collapsed:
            self.setFixedHeight(66)
        else:
            self.setMinimumHeight(340)
            self.setMaximumHeight(16777215)
            self.resize(self.width(), self.expanded_height)
        if save:
            self.storage.set_setting("collapsed", collapsed)
            self._save_geometry()

    def _restore_geometry(self):
        geom = self.storage.get_setting("geometry", [None, None, 370, 560])
        x, y, w, h = geom if len(geom) == 4 else (None, None, 370, 560)
        w = max(320, int(w or 370))
        h = max(380, int(h or 560))
        self.expanded_height = h
        self.resize(w, h)

        screen = QtWidgets.QApplication.primaryScreen().availableGeometry()
        if x is None or y is None:
            x = screen.right() - w - 24
            y = screen.top() + 48
        else:
            x = max(screen.left() - 60, min(int(x), screen.right() - 80))
            y = max(screen.top(), min(int(y), screen.bottom() - 80))
        self.move(x, y)

    def _save_geometry(self):
        h = self.expanded_height if self.is_collapsed else self.height()
        self.storage.set_setting("geometry", [self.x(), self.y(), self.width(), h])

    def paintEvent(self, event):
        paint_soft_shadow(self, radius=16, margin=8)

    def moveEvent(self, event):
        super().moveEvent(event)
        if self.isVisible():
            self._geom_save_timer.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.isVisible() and not self.is_collapsed:
            self.expanded_height = self.height()
            self._geom_save_timer.start()

    def set_hotkey_manager(self, manager: GlobalHotkeyManager):
        self.hotkey_manager = manager
        self.set_hotkey_label(manager.shortcut_label)

    def set_hotkey_label(self, label: str):
        self.hotkey_label = label
        if label:
            self.footer_hint.setText(f"快捷键 {label} 随时呼出 · 自动保存")
            self.close_btn.setToolTip(f"最小化到托盘（按 {label} 随时唤起）")
        else:
            self.footer_hint.setText("托盘图标点击呼出 · 自动保存")
            self.close_btn.setToolTip("最小化到托盘（点击右下角托盘图标唤起）")

    # ---- Quick Capture Logic ----
    def toggle_capture_mode(self):
        self.capture_mode = "task" if self.capture_mode == "note" else "note"
        self._update_capture_ui()
        self.quick_input.setFocus()

    def toggle_new_task_recurring(self):
        self.new_task_recurring = not self.new_task_recurring
        self._update_capture_ui()
        self.quick_input.setFocus()

    def _update_capture_ui(self):
        if self.capture_mode == "note":
            self.mode_btn.setText("💡 记闪念")
            self.send_btn.setText("记下来")
            self.recurring_btn.setVisible(False)
            self.quick_input.setPlaceholderText("随时记下脑海里的想法... (Enter 保存，Shift+Enter 换行)")
        else:
            self.mode_btn.setText("✅ 加任务")
            self.send_btn.setText("添加任务")
            self.recurring_btn.setVisible(True)
            self.recurring_btn.setText("🔁 每日重复" if self.new_task_recurring else "📌 单次任务")
            self.recurring_btn.setProperty("active", "true" if self.new_task_recurring else "false")
            self.recurring_btn.style().unpolish(self.recurring_btn)
            self.recurring_btn.style().polish(self.recurring_btn)
            self.quick_input.setPlaceholderText("输入需要完成的任务... (Enter 添加)")

    def on_quick_submit(self):
        raw = self.quick_input.toPlainText().strip()
        if not raw:
            return

        # Power-user prefix shortcuts
        if raw.startswith("#todo ") or raw.startswith("/t "):
            text = raw.split(" ", 1)[1].strip()
            if text:
                self.storage.add_task(text, recurring=False)
        elif raw.startswith("#daily ") or raw.startswith("/d "):
            text = raw.split(" ", 1)[1].strip()
            if text:
                self.storage.add_task(text, recurring=True)
        elif self.capture_mode == "task":
            self.storage.add_task(raw, recurring=self.new_task_recurring)
        else:
            self.storage.add_note(raw)

        self.quick_input.clear()
        self.refresh_all()

    # ---- Tabs & Content Rendering ----
    def switch_tab(self, tab_key: str):
        self.active_tab = tab_key
        self.storage.set_setting("active_tab", tab_key)
        self.search_input.setVisible(tab_key == "notes")
        if tab_key == "tasks" and self.capture_mode != "task":
            self.capture_mode = "task"
            self._update_capture_ui()
        elif tab_key == "notes" and self.capture_mode != "note":
            self.capture_mode = "note"
            self._update_capture_ui()
        self.refresh_all()

    def refresh_all(self):
        self.date_lbl.setText(format_today_cn())
        tasks = self.storage.get_tasks()
        done_count = sum(1 for t in tasks if t.get("done"))
        notes = self.storage.get_notes()

        self.tab_all_btn.setText("总览")
        self.tab_tasks_btn.setText(f"任务 ({done_count}/{len(tasks)})")
        self.tab_notes_btn.setText(f"闪念 ({len(notes)})")

        for key, btn in [
            ("all", self.tab_all_btn),
            ("tasks", self.tab_tasks_btn),
            ("notes", self.tab_notes_btn),
        ]:
            btn.setProperty("active", "true" if self.active_tab == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        self.search_input.setVisible(self.active_tab == "notes")
        self.refresh_content()

    def _clear_layout(self, layout: QtWidgets.QLayout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

    def refresh_content(self):
        self.scroll_content.setUpdatesEnabled(False)
        try:
            self._clear_layout(self.content_layout)

            if self.active_tab in ("all", "tasks"):
                self._render_tasks_section()

            if self.active_tab == "all":
                spacer = QtWidgets.QFrame()
                spacer.setFixedHeight(6)
                self.content_layout.addWidget(spacer)

            if self.active_tab in ("all", "notes"):
                query = self.search_input.text() if self.active_tab == "notes" else ""
                self._render_notes_section(query=query)

            self.content_layout.addStretch()
        finally:
            self.scroll_content.setUpdatesEnabled(True)

    def _render_tasks_section(self):
        tasks = self.storage.get_tasks()
        total = len(tasks)
        done = sum(1 for t in tasks if t.get("done"))

        head_row = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("✅ 今日任务")
        title.setProperty("class", "sectionTitle")
        sub = QtWidgets.QLabel(f"已完成 {done}/{total}" if total else "还没有任务")
        sub.setProperty("class", "sectionSub")
        head_row.addWidget(title)
        head_row.addStretch()
        head_row.addWidget(sub)
        self.content_layout.addLayout(head_row)

        if total > 0:
            bar = QtWidgets.QProgressBar()
            bar.setObjectName("taskProgress")
            bar.setTextVisible(False)
            bar.setRange(0, total)
            bar.setValue(done)
            self.content_layout.addWidget(bar)

            for task in tasks:
                card = TaskCard(task)
                card.toggled.connect(self._on_toggle_task)
                card.recurring_toggled.connect(self._on_toggle_task_recurring)
                card.edited.connect(self._on_edit_task)
                card.deleted.connect(self._on_delete_task)
                self.content_layout.addWidget(card)
        else:
            empty = QtWidgets.QLabel("切换到「✅ 加任务」添加你的每日习惯或今日待办")
            empty.setProperty("class", "sectionSub")
            empty.setWordWrap(True)
            self.content_layout.addWidget(empty)

    def _render_notes_section(self, query: str = ""):
        notes = self.storage.get_notes(query=query)
        head_row = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("💡 闪念记录")
        title.setProperty("class", "sectionTitle")
        sub = QtWidgets.QLabel(f"共 {len(notes)} 条")
        sub.setProperty("class", "sectionSub")
        head_row.addWidget(title)
        head_row.addStretch()
        head_row.addWidget(sub)
        self.content_layout.addLayout(head_row)

        if notes:
            display_notes = notes[:12] if self.active_tab == "all" else notes
            for note in display_notes:
                card = NoteCard(note)
                card.pinned_toggled.connect(self._on_toggle_note_pin)
                card.converted_to_task.connect(self._on_note_to_task)
                card.edited.connect(self._on_edit_note)
                card.deleted.connect(self._on_delete_note)
                self.content_layout.addWidget(card)
            if self.active_tab == "all" and len(notes) > 12:
                more_btn = QtWidgets.QPushButton(f"查看全部 {len(notes)} 条闪念 →")
                more_btn.setProperty("class", "miniIconBtn")
                more_btn.clicked.connect(lambda: self.switch_tab("notes"))
                self.content_layout.addWidget(more_btn)
        else:
            empty_msg = "没有匹配的闪念" if query else "脑子里有灵感时，直接在上方输入按回车就能留住"
            empty = QtWidgets.QLabel(empty_msg)
            empty.setProperty("class", "sectionSub")
            empty.setWordWrap(True)
            self.content_layout.addWidget(empty)

    # ---- Item Actions ----
    def _on_toggle_task(self, task_id: str):
        self.storage.toggle_task(task_id)
        self.refresh_all()

    def _on_toggle_task_recurring(self, task_id: str):
        self.storage.toggle_task_recurring(task_id)
        self.refresh_all()

    def _on_edit_task(self, task_id: str, new_text: str):
        self.storage.update_task_text(task_id, new_text)
        self.refresh_all()

    def _on_delete_task(self, task_id: str):
        self.storage.delete_task(task_id)
        self.refresh_all()

    def _on_toggle_note_pin(self, note_id: str):
        self.storage.toggle_note_pin(note_id)
        self.refresh_all()

    def _on_note_to_task(self, note_id: str):
        for n in self.storage.data.get("notes", []):
            if n["id"] == note_id:
                self.storage.add_task(n["text"], recurring=False)
                self.refresh_all()
                self.tray.showMessage(
                    "已转为今日任务",
                    n["text"][:40],
                    QtWidgets.QSystemTrayIcon.Information,
                    1800,
                )
                return

    def _on_edit_note(self, note_id: str, new_text: str):
        self.storage.update_note_text(note_id, new_text)
        self.refresh_all()

    def _on_delete_note(self, note_id: str):
        self.storage.delete_note(note_id)
        self.refresh_all()

    # ---- Settings Menu ----
    def open_settings_menu(self):
        menu = QtWidgets.QMenu(self)

        # Theme submenu
        theme_menu = menu.addMenu("🎨 切换主题")
        current_theme = self.storage.get_setting("theme", "warm_paper")
        for key, cfg in THEMES.items():
            act = theme_menu.addAction(cfg["name"])
            act.setCheckable(True)
            act.setChecked(key == current_theme)
            act.triggered.connect(lambda _=False, k=key: self._apply_theme(k))

        # Opacity submenu
        op_menu = menu.addMenu("💧 窗口透明度")
        cur_op = round(float(self.storage.get_setting("opacity", 0.96)), 2)
        for label, val in [("100% 不透明", 1.0), ("95% 柔和（推荐）", 0.95), ("85% 半透明", 0.85), ("75% 轻透", 0.75)]:
            act = op_menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(abs(cur_op - val) < 0.03)
            act.triggered.connect(lambda _=False, v=val: self._apply_opacity(v))

        # Hotkey submenu
        if self.hotkey_manager is not None:
            hk_menu = menu.addMenu("⌨️ 呼出快捷键")
            cur_key = self.hotkey_manager.current_key
            for key_id, _, _, label in HOTKEY_PRESETS:
                act = hk_menu.addAction(label)
                act.setCheckable(True)
                act.setChecked(key_id == cur_key)
                act.triggered.connect(lambda _=False, k=key_id, lb=label: self._change_hotkey(k, lb))

        menu.addSeparator()

        # Autostart toggle
        autostart_act = menu.addAction("🚀 开机自动启动")
        autostart_act.setCheckable(True)
        autostart_act.setChecked(is_autostart_enabled())
        autostart_act.triggered.connect(self._toggle_autostart)

        shortcut_act = menu.addAction("🖥️ 发送快捷方式到桌面")
        shortcut_act.triggered.connect(self._create_desktop_shortcut)

        export_act = menu.addAction("📄 导出为 Markdown")
        export_act.triggered.connect(self._export_markdown)

        data_act = menu.addAction("📂 打开数据所在文件夹")
        data_act.triggered.connect(lambda: os.startfile(str(self.storage.data_path.parent)))

        menu.addSeparator()

        update_act = menu.addAction(f"🔄 检查更新 (v{APP_VERSION})")
        update_act.triggered.connect(lambda: self.check_for_updates(manual=True))

        repo_act = menu.addAction("🌐 打开 GitHub 项目主页")
        repo_act.triggered.connect(lambda: webbrowser.open(GITHUB_REPO_URL))

        menu.addSeparator()
        quit_act = menu.addAction("退出程序")
        quit_act.triggered.connect(self.quit_app)

        pos = self.menu_btn.mapToGlobal(QtCore.QPoint(0, self.menu_btn.height() + 4))
        menu.exec_(pos)

    def _change_hotkey(self, key_id: str, label: str):
        if self.hotkey_manager is None:
            return
        if self.hotkey_manager.register_key(key_id):
            self.storage.set_setting("hotkey", key_id)
            self.set_hotkey_label(self.hotkey_manager.shortcut_label)
            self.tray.showMessage(
                "快捷键已更新",
                f"现在可以随时按 {self.hotkey_manager.shortcut_label} 呼出或隐藏便签！",
                QtWidgets.QSystemTrayIcon.Information,
                2200,
            )
        else:
            self.tray.showMessage(
                "快捷键被占用",
                f"{label} 已被其他软件占用，仍保持使用 {self.hotkey_manager.shortcut_label}",
                QtWidgets.QSystemTrayIcon.Warning,
                2500,
            )

    def _toggle_autostart(self, checked: bool):
        ok = set_autostart(checked)
        if ok:
            msg = "已开启开机自启，下次开机将自动出现在桌面上。" if checked else "已取消开机自启。"
            self.tray.showMessage("开机自启设置", msg, QtWidgets.QSystemTrayIcon.Information, 2000)

    def _create_desktop_shortcut(self):
        if getattr(sys, "frozen", False):
            target_path = Path(sys.executable).resolve()
        else:
            target_path = APP_DIR / "启动便签.vbs"
        desktop = Path(os.path.expanduser("~")) / "Desktop"
        lnk_path = desktop / "桌面闪念便签.lnk"
        ps_cmd = (
            f'$ws = New-Object -ComObject WScript.Shell; '
            f'$s = $ws.CreateShortcut("{lnk_path}"); '
            f'$s.TargetPath = "{target_path}"; '
            f'$s.WorkingDirectory = "{APP_DIR}"; '
            f'$s.Description = "桌面闪念便签与每日任务"; '
            f'$s.Save()'
        )
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self.tray.showMessage("桌面快捷方式已创建", "现在可以直接双击桌面图标启动便签啦！", QtWidgets.QSystemTrayIcon.Information, 2500)
        except Exception as exc:
            self.tray.showMessage("创建快捷方式失败", str(exc)[:100], QtWidgets.QSystemTrayIcon.Warning, 3000)

    def _export_markdown(self):
        default_file = str(self.storage.data_path.parent / f"便签与任务导出_{today_str()}.md")
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "导出为 Markdown", default_file, "Markdown 文件 (*.md)"
        )
        if path:
            self.storage.export_markdown(Path(path))
            self.tray.showMessage("导出成功", f"已导出到：{path}", QtWidgets.QSystemTrayIcon.Information, 2500)

    def check_for_updates(self, manual: bool = False):
        if self._update_thread is not None and self._update_thread.isRunning():
            return
        self._update_thread = UpdateCheckThread(manual=manual, parent=self)
        self._update_thread.update_available.connect(self._on_update_available)
        self._update_thread.up_to_date.connect(self._on_up_to_date)
        self._update_thread.check_failed.connect(self._on_update_check_failed)
        self._update_thread.start()

    def _on_update_available(self, info: dict):
        dlg = UpdateDialog(info, self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            if dlg.chosen_action == "download":
                webbrowser.open(info.get("download_url", GITHUB_REPO_URL))
            elif dlg.chosen_action == "release":
                webbrowser.open(info.get("release_url", GITHUB_REPO_URL))

    def _on_up_to_date(self, version_str: str):
        self.tray.showMessage(
            "已是最新版本",
            f"当前版本 v{version_str} 已是最新，无需更新。",
            QtWidgets.QSystemTrayIcon.Information,
            2200,
        )

    def _on_update_check_failed(self, msg: str):
        self.tray.showMessage("检查更新", msg, QtWidgets.QSystemTrayIcon.Warning, 2600)

    # ---- System Tray & Activation ----
    def _setup_tray(self):
        self.tray = QtWidgets.QSystemTrayIcon(self.app_icon, self)
        self.tray.setToolTip("桌面闪念便签与每日任务")

        tray_menu = QtWidgets.QMenu()
        show_act = tray_menu.addAction("✨ 显示并快速记录")
        show_act.triggered.connect(self.summon_and_focus)
        toggle_pin_act = tray_menu.addAction("📌 切换置顶状态")
        toggle_pin_act.triggered.connect(self.toggle_always_on_top)
        tray_menu.addSeparator()
        export_act = tray_menu.addAction("📄 导出 Markdown")
        export_act.triggered.connect(self._export_markdown)
        quit_act = tray_menu.addAction("退出程序")
        quit_act.triggered.connect(self.quit_app)

        self.tray.setContextMenu(tray_menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason in (QtWidgets.QSystemTrayIcon.Trigger, QtWidgets.QSystemTrayIcon.DoubleClick):
            if self.isVisible() and self.isActiveWindow() and not self.is_collapsed:
                self.hide()
                QtCore.QTimer.singleShot(300, trim_working_set)
            else:
                self.summon_and_focus()

    def hide_to_tray(self):
        self.hide()
        QtCore.QTimer.singleShot(300, trim_working_set)
        if not self._notified_tray_once:
            self._notified_tray_once = True
            tip = (
                f"已最小化到右下角托盘，按 {self.hotkey_label} 或点击托盘图标可随时唤起。"
                if self.hotkey_label
                else "已最小化到右下角托盘，点击托盘图标可随时唤起。"
            )
            self.tray.showMessage("桌面闪念便签仍在后台运行", tip, QtWidgets.QSystemTrayIcon.Information, 2500)

    def toggle_by_hotkey(self):
        if self.isVisible() and not self.is_collapsed and self.isActiveWindow():
            self.hide()
            QtCore.QTimer.singleShot(300, trim_working_set)
        else:
            self.summon_and_focus()

    def summon_and_focus(self):
        self._check_new_day()
        if self.is_collapsed:
            self._apply_collapsed_state(False, save=True)
        self.show()
        self.setWindowState(self.windowState() & ~QtCore.Qt.WindowMinimized | QtCore.Qt.WindowActive)
        self.raise_()
        self.activateWindow()
        force_foreground_window(int(self.winId()))
        self.quick_input.setFocus()

    def _setup_timers(self):
        self.midnight_timer = QtCore.QTimer(self)
        self.midnight_timer.setTimerType(QtCore.Qt.VeryCoarseTimer)
        self.midnight_timer.setInterval(300_000)  # Check every 5 minutes (also checked on wake)
        self.midnight_timer.timeout.connect(self._check_new_day)
        self.midnight_timer.start()

    def _check_new_day(self):
        if self.storage.check_daily_reset():
            self.refresh_all()
            self.tray.showMessage(
                "新的一天开始啦 ☀️",
                "每日重复任务已自动重置，加油！",
                QtWidgets.QSystemTrayIcon.Information,
                3000,
            )

    def closeEvent(self, event: QtGui.QCloseEvent):
        if not self._force_quit:
            event.ignore()
            self.hide_to_tray()
        else:
            self._save_geometry()
            self.tray.hide()
            event.accept()

    def quit_app(self):
        self._force_quit = True
        self._save_geometry()
        self.tray.hide()
        QtWidgets.QApplication.quit()


def main():
    mutex = acquire_single_instance_or_wake()
    if mutex is None:
        sys.exit(0)

    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)

    app = QtWidgets.QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    storage = StorageManager()
    window = StickyNoteWindow(storage)

    hotkey_manager = GlobalHotkeyManager(hotkey_id=101)
    hotkey_manager.triggered.connect(window.toggle_by_hotkey)
    hotkey_manager.wake_requested.connect(window.summon_and_focus)
    preferred_hotkey = storage.get_setting("hotkey", "ctrl_alt_n")
    if hotkey_manager.register_with_fallback(preferred_hotkey):
        if hotkey_manager.current_key != preferred_hotkey:
            storage.set_setting("hotkey", hotkey_manager.current_key)
    window.set_hotkey_manager(hotkey_manager)

    def cleanup():
        hotkey_manager.unregister()
        try:
            ctypes.windll.kernel32.CloseHandle(mutex)
        except Exception:
            pass

    app.aboutToQuit.connect(cleanup)

    window.show()
    # Trim one-time startup pages after initial paint settles
    QtCore.QTimer.singleShot(2500, trim_working_set)
    # Silently check GitHub Releases for updates 6s after startup
    QtCore.QTimer.singleShot(6000, lambda: window.check_for_updates(manual=False))
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
