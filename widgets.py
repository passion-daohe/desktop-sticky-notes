from PyQt5 import QtCore, QtGui, QtWidgets


def paint_soft_shadow(widget: QtWidgets.QWidget, radius: int = 16, margin: int = 8) -> None:
    """Lightweight CPU-friendly soft drop shadow without QGraphicsDropShadowEffect."""
    painter = QtGui.QPainter(widget)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)
    painter.setPen(QtCore.Qt.NoPen)
    w, h = widget.width(), widget.height()
    # 4 subtle layered rounded rects instead of expensive Gaussian offscreen blur
    layers = [
        (0, 8),
        (2, 14),
        (4, 22),
        (6, 32),
    ]
    for inset, alpha in layers:
        m = margin - inset
        if m < 0:
            continue
        painter.setBrush(QtGui.QColor(0, 0, 0, alpha))
        rect = QtCore.QRectF(m, m + 2, w - 2 * m, h - 2 * m)
        painter.drawRoundedRect(rect, radius + (margin - m) * 0.4, radius + (margin - m) * 0.4)
    painter.end()


class QuickPlainTextEdit(QtWidgets.QPlainTextEdit):
    """Multi-line quick capture box: Enter submits, Shift+Enter inserts newline."""

    submitted = QtCore.pyqtSignal()
    focus_changed = QtCore.pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("quickInput")
        self.setFixedHeight(58)
        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setTabChangesFocus(True)

    def focusInEvent(self, event: QtGui.QFocusEvent):
        self.focus_changed.emit(True)
        super().focusInEvent(event)

    def focusOutEvent(self, event: QtGui.QFocusEvent):
        self.focus_changed.emit(False)
        super().focusOutEvent(event)

    def keyPressEvent(self, event: QtGui.QKeyEvent):
        if event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            if event.modifiers() & QtCore.Qt.ShiftModifier:
                super().keyPressEvent(event)
            else:
                self.submitted.emit()
                return
        else:
            super().keyPressEvent(event)


class _DialogDragHeader(QtWidgets.QFrame):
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


class EditItemDialog(QtWidgets.QDialog):
    """Frameless, theme-matched modal dialog for editing a task or note."""

    def __init__(self, title: str, initial_text: str, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            QtCore.Qt.Dialog
            | QtCore.Qt.FramelessWindowHint
            | QtCore.Qt.WindowStaysOnTopHint
        )
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        self.resize(356, 218)

        # Inherit exact active stylesheet from main window
        if parent is not None and parent.styleSheet():
            self.setStyleSheet(parent.styleSheet())

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        container = QtWidgets.QFrame()
        container.setObjectName("editContainer")
        outer.addWidget(container)

        root = QtWidgets.QVBoxLayout(container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Matching rounded header
        header = _DialogDragHeader()
        header.setObjectName("editHeader")
        header.setFixedHeight(40)
        h_layout = QtWidgets.QHBoxLayout(header)
        h_layout.setContentsMargins(14, 4, 8, 4)

        title_lbl = QtWidgets.QLabel(f"✏️ {title}")
        title_lbl.setObjectName("editTitle")
        h_layout.addWidget(title_lbl)
        h_layout.addStretch()

        close_btn = QtWidgets.QPushButton("×")
        close_btn.setObjectName("closeBtn")
        close_btn.setProperty("class", "headerBtn")
        close_btn.setToolTip("关闭 (Esc)")
        close_btn.clicked.connect(self.reject)
        h_layout.addWidget(close_btn)
        root.addWidget(header)

        # Body
        body = QtWidgets.QVBoxLayout()
        body.setContentsMargins(14, 12, 14, 12)
        body.setSpacing(10)

        self.editor = QtWidgets.QPlainTextEdit()
        self.editor.setObjectName("editTextArea")
        self.editor.setPlainText(initial_text)
        # Put cursor at the end for instant continuation
        cursor = self.editor.textCursor()
        cursor.movePosition(QtGui.QTextCursor.End)
        self.editor.setTextCursor(cursor)
        body.addWidget(self.editor, 1)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(8)
        hint_lbl = QtWidgets.QLabel("Ctrl+Enter 保存 · Esc 取消")
        hint_lbl.setObjectName("footerHint")
        btn_row.addWidget(hint_lbl)
        btn_row.addStretch()

        cancel_btn = QtWidgets.QPushButton("取消")
        cancel_btn.setObjectName("editCancelBtn")
        cancel_btn.clicked.connect(self.reject)

        save_btn = QtWidgets.QPushButton("保存")
        save_btn.setObjectName("editSaveBtn")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self.accept)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        body.addLayout(btn_row)
        root.addLayout(body, 1)

        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+Return"), self).activated.connect(self.accept)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+Enter"), self).activated.connect(self.accept)
        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self).activated.connect(self.reject)

        self._center_on_parent(parent)
        QtCore.QTimer.singleShot(0, self.editor.setFocus)

    def _center_on_parent(self, parent):
        screen = QtWidgets.QApplication.primaryScreen().availableGeometry()
        if parent is not None:
            pg = parent.frameGeometry()
            x = pg.center().x() - self.width() // 2
            y = pg.center().y() - self.height() // 2
        else:
            x = screen.center().x() - self.width() // 2
            y = screen.center().y() - self.height() // 2
        x = max(screen.left() + 8, min(x, screen.right() - self.width() - 8))
        y = max(screen.top() + 8, min(y, screen.bottom() - self.height() - 8))
        self.move(x, y)

    def paintEvent(self, event):
        paint_soft_shadow(self, radius=14, margin=8)

    def get_text(self) -> str:
        return self.editor.toPlainText().strip()


class UpdateDialog(QtWidgets.QDialog):
    """Frameless, theme-matched dialog announcing a new GitHub Release."""

    def __init__(self, info: dict, parent=None):
        super().__init__(parent)
        self.info = info
        self.chosen_action = None  # "download" or "release"

        self.setWindowFlags(
            QtCore.Qt.Dialog
            | QtCore.Qt.FramelessWindowHint
            | QtCore.Qt.WindowStaysOnTopHint
        )
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        self.resize(370, 260)

        if parent is not None and parent.styleSheet():
            self.setStyleSheet(parent.styleSheet())

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        container = QtWidgets.QFrame()
        container.setObjectName("editContainer")
        outer.addWidget(container)

        root = QtWidgets.QVBoxLayout(container)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = _DialogDragHeader()
        header.setObjectName("editHeader")
        header.setFixedHeight(40)
        h_layout = QtWidgets.QHBoxLayout(header)
        h_layout.setContentsMargins(14, 4, 8, 4)

        title_lbl = QtWidgets.QLabel(
            f"🚀 发现新版本 v{info.get('latest_version', '')}"
        )
        title_lbl.setObjectName("editTitle")
        h_layout.addWidget(title_lbl)
        h_layout.addStretch()

        close_btn = QtWidgets.QPushButton("×")
        close_btn.setObjectName("closeBtn")
        close_btn.setProperty("class", "headerBtn")
        close_btn.clicked.connect(self.reject)
        h_layout.addWidget(close_btn)
        root.addWidget(header)

        body = QtWidgets.QVBoxLayout()
        body.setContentsMargins(14, 12, 14, 12)
        body.setSpacing(10)

        ver_lbl = QtWidgets.QLabel(
            f"当前版本：v{info.get('current_version', '')}  →  最新版本：v{info.get('latest_version', '')}"
        )
        ver_lbl.setProperty("class", "sectionSub")
        body.addWidget(ver_lbl)

        notes_box = QtWidgets.QPlainTextEdit()
        notes_box.setObjectName("editTextArea")
        notes_box.setReadOnly(True)
        notes_box.setPlainText(info.get("notes", ""))
        body.addWidget(notes_box, 1)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(8)

        release_btn = QtWidgets.QPushButton("查看发布页")
        release_btn.setObjectName("editCancelBtn")
        release_btn.clicked.connect(self._open_release)

        later_btn = QtWidgets.QPushButton("稍后")
        later_btn.setObjectName("editCancelBtn")
        later_btn.clicked.connect(self.reject)

        dl_btn = QtWidgets.QPushButton("立即下载更新")
        dl_btn.setObjectName("editSaveBtn")
        dl_btn.setDefault(True)
        dl_btn.clicked.connect(self._download_now)

        btn_row.addWidget(release_btn)
        btn_row.addStretch()
        btn_row.addWidget(later_btn)
        btn_row.addWidget(dl_btn)
        body.addLayout(btn_row)
        root.addLayout(body, 1)

        QtWidgets.QShortcut(QtGui.QKeySequence("Escape"), self).activated.connect(self.reject)
        self._center_on_parent(parent)

    def _open_release(self):
        self.chosen_action = "release"
        self.accept()

    def _download_now(self):
        self.chosen_action = "download"
        self.accept()

    def _center_on_parent(self, parent):
        screen = QtWidgets.QApplication.primaryScreen().availableGeometry()
        if parent is not None:
            pg = parent.frameGeometry()
            x = pg.center().x() - self.width() // 2
            y = pg.center().y() - self.height() // 2
        else:
            x = screen.center().x() - self.width() // 2
            y = screen.center().y() - self.height() // 2
        x = max(screen.left() + 8, min(x, screen.right() - self.width() - 8))
        y = max(screen.top() + 8, min(y, screen.bottom() - self.height() - 8))
        self.move(x, y)

    def paintEvent(self, event):
        paint_soft_shadow(self, radius=14, margin=8)


class TaskCard(QtWidgets.QFrame):
    """Single daily or one-off task card."""

    toggled = QtCore.pyqtSignal(str)
    recurring_toggled = QtCore.pyqtSignal(str)
    edited = QtCore.pyqtSignal(str, str)
    deleted = QtCore.pyqtSignal(str)

    def __init__(self, task: dict, parent=None):
        super().__init__(parent)
        self.task = task
        self.task_id = task["id"]
        self.setProperty("class", "itemCard")
        self.setCursor(QtCore.Qt.PointingHandCursor)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 8, 8, 8)
        root.setSpacing(4)

        top_row = QtWidgets.QHBoxLayout()
        top_row.setSpacing(8)
        top_row.setAlignment(QtCore.Qt.AlignTop)

        done = bool(task.get("done", False))
        self.check_btn = QtWidgets.QPushButton("✓" if done else "")
        self.check_btn.setProperty("class", "checkBtn")
        self.check_btn.setProperty("done", "true" if done else "false")
        self.check_btn.setToolTip("标记完成 / 未完成")
        self.check_btn.clicked.connect(lambda: self.toggled.emit(self.task_id))
        top_row.addWidget(self.check_btn, 0, QtCore.Qt.AlignTop)

        self.text_label = QtWidgets.QLabel(task.get("text", ""))
        self.text_label.setProperty("class", "itemText")
        self.text_label.setProperty("done", "true" if done else "false")
        self.text_label.setWordWrap(True)
        self.text_label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        top_row.addWidget(self.text_label, 1)

        root.addLayout(top_row)

        meta_row = QtWidgets.QHBoxLayout()
        meta_row.setContentsMargins(26, 0, 0, 0)
        meta_row.setSpacing(6)

        is_recurring = bool(task.get("recurring", False))
        count = int(task.get("completed_count", 0))
        tag_text = (
            f"🔁 每日 · 已打卡 {count} 次"
            if is_recurring and count > 0
            else ("🔁 每日重复" if is_recurring else "📌 单次任务")
        )
        tag_lbl = QtWidgets.QLabel(tag_text)
        tag_lbl.setProperty("class", "dailyTag" if is_recurring else "onceTag")
        meta_row.addWidget(tag_lbl)

        meta_row.addStretch()

        toggle_rec_btn = QtWidgets.QPushButton("切单次" if is_recurring else "设每日")
        toggle_rec_btn.setProperty("class", "miniIconBtn")
        toggle_rec_btn.setToolTip("切换为每日自动重置 / 一次性任务")
        toggle_rec_btn.clicked.connect(lambda: self.recurring_toggled.emit(self.task_id))
        meta_row.addWidget(toggle_rec_btn)

        edit_btn = QtWidgets.QPushButton("改")
        edit_btn.setProperty("class", "miniIconBtn")
        edit_btn.setToolTip("编辑任务（也可双击卡片）")
        edit_btn.clicked.connect(self._on_edit)
        meta_row.addWidget(edit_btn)

        del_btn = QtWidgets.QPushButton("×")
        del_btn.setProperty("class", "miniIconBtn")
        del_btn.setProperty("danger", "true")
        del_btn.setToolTip("删除任务")
        del_btn.clicked.connect(lambda: self.deleted.emit(self.task_id))
        meta_row.addWidget(del_btn)

        root.addLayout(meta_row)

    def mouseDoubleClickEvent(self, event: QtGui.QMouseEvent):
        if event.button() == QtCore.Qt.LeftButton:
            self._on_edit()
            event.accept()

    def _on_edit(self):
        dlg = EditItemDialog("编辑任务", self.task.get("text", ""), self.window())
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            new_text = dlg.get_text()
            if new_text:
                self.edited.emit(self.task_id, new_text)


class NoteCard(QtWidgets.QFrame):
    """Single fleeting thought / sticky note card."""

    pinned_toggled = QtCore.pyqtSignal(str)
    converted_to_task = QtCore.pyqtSignal(str)
    edited = QtCore.pyqtSignal(str, str)
    deleted = QtCore.pyqtSignal(str)

    def __init__(self, note: dict, parent=None):
        super().__init__(parent)
        self.note = note
        self.note_id = note["id"]
        is_pinned = bool(note.get("pinned", False))
        self.setProperty("class", "itemCard")
        self.setProperty("pinned", "true" if is_pinned else "false")

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 8, 8, 7)
        root.setSpacing(5)

        self.text_label = QtWidgets.QLabel(note.get("text", ""))
        self.text_label.setProperty("class", "itemText")
        self.text_label.setWordWrap(True)
        self.text_label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        root.addWidget(self.text_label)

        meta_row = QtWidgets.QHBoxLayout()
        meta_row.setSpacing(4)

        prefix = "⭐ " if is_pinned else ""
        time_lbl = QtWidgets.QLabel(f"{prefix}{note.get('created_at', '')}")
        time_lbl.setProperty("class", "itemMeta")
        meta_row.addWidget(time_lbl)
        meta_row.addStretch()

        pin_btn = QtWidgets.QPushButton("取消置顶" if is_pinned else "置顶")
        pin_btn.setProperty("class", "miniIconBtn")
        pin_btn.clicked.connect(lambda: self.pinned_toggled.emit(self.note_id))
        meta_row.addWidget(pin_btn)

        to_task_btn = QtWidgets.QPushButton("转任务")
        to_task_btn.setProperty("class", "miniIconBtn")
        to_task_btn.setToolTip("把这条想法添加到今日任务中")
        to_task_btn.clicked.connect(lambda: self.converted_to_task.emit(self.note_id))
        meta_row.addWidget(to_task_btn)

        edit_btn = QtWidgets.QPushButton("改")
        edit_btn.setProperty("class", "miniIconBtn")
        edit_btn.setToolTip("编辑闪念（也可双击卡片）")
        edit_btn.clicked.connect(self._on_edit)
        meta_row.addWidget(edit_btn)

        del_btn = QtWidgets.QPushButton("×")
        del_btn.setProperty("class", "miniIconBtn")
        del_btn.setProperty("danger", "true")
        del_btn.clicked.connect(lambda: self.deleted.emit(self.note_id))
        meta_row.addWidget(del_btn)

        root.addLayout(meta_row)

    def mouseDoubleClickEvent(self, event: QtGui.QMouseEvent):
        if event.button() == QtCore.Qt.LeftButton:
            self._on_edit()
            event.accept()

    def _on_edit(self):
        dlg = EditItemDialog("编辑闪念", self.note.get("text", ""), self.window())
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            new_text = dlg.get_text()
            if new_text:
                self.edited.emit(self.note_id, new_text)
