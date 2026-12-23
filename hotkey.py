import ctypes
from ctypes import wintypes
from typing import List, Optional, Tuple
from PyQt5 import QtCore, QtWidgets


MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_WAKEUP = 0x8001  # WM_APP + 1 for single-instance wake-up
MSG_WINDOW_TITLE = "DesktopStickyNotesApp_MsgWnd_v1"
MUTEX_NAME = "Local\\DesktopStickyNotesApp_Mutex_v1"


HOTKEY_PRESETS: List[Tuple[str, int, int, str]] = [
    ("ctrl_alt_n", MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("N"), "Ctrl + Alt + N"),
    ("alt_n", MOD_ALT | MOD_NOREPEAT, ord("N"), "Alt + N"),
    ("ctrl_alt_q", MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("Q"), "Ctrl + Alt + Q"),
    ("ctrl_alt_space", MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, 0x20, "Ctrl + Alt + Space"),
    ("ctrl_shift_space", MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, 0x20, "Ctrl + Shift + Space"),
    ("alt_s", MOD_ALT | MOD_NOREPEAT, ord("S"), "Alt + S"),
    ("alt_1", MOD_ALT | MOD_NOREPEAT, ord("1"), "Alt + 1"),
    ("alt_q", MOD_ALT | MOD_NOREPEAT, ord("Q"), "Alt + Q"),
]

PRESET_MAP = {item[0]: item for item in HOTKEY_PRESETS}


class GlobalHotkeyManager(QtWidgets.QWidget):
    """Dedicated persistent hidden window that reliably receives Windows WM_HOTKEY & wake signals."""

    triggered = QtCore.pyqtSignal()
    wake_requested = QtCore.pyqtSignal()

    def __init__(self, hotkey_id: int = 101):
        super().__init__(None)
        self.hotkey_id = hotkey_id
        self.registered = False
        self.current_key: Optional[str] = None
        self.shortcut_label: str = ""
        self.setWindowTitle(MSG_WINDOW_TITLE)
        # Ensure native HWND exists immediately and stays alive for app lifetime
        self.setAttribute(QtCore.Qt.WA_NativeWindow, True)
        self._hwnd = int(self.winId())

    def register_key(self, key_id: str) -> bool:
        """Register a specific preset key. Keeps old registration if new one fails."""
        if key_id not in PRESET_MAP:
            return False

        old_key = self.current_key
        was_registered = self.registered
        if was_registered:
            self.unregister()

        _, mods, vk, label = PRESET_MAP[key_id]
        user32 = ctypes.windll.user32
        if user32.RegisterHotKey(self._hwnd, self.hotkey_id, mods, vk):
            self.registered = True
            self.current_key = key_id
            self.shortcut_label = label
            return True

        # Restore previous hotkey if new one was occupied
        if was_registered and old_key and old_key in PRESET_MAP:
            _, o_mods, o_vk, o_label = PRESET_MAP[old_key]
            if user32.RegisterHotKey(self._hwnd, self.hotkey_id, o_mods, o_vk):
                self.registered = True
                self.current_key = old_key
                self.shortcut_label = o_label
        return False

    def register_with_fallback(self, preferred_key: Optional[str] = None) -> bool:
        """Try preferred hotkey first, then fall through available presets."""
        order = []
        if preferred_key and preferred_key in PRESET_MAP:
            order.append(preferred_key)
        for key_id, _, _, _ in HOTKEY_PRESETS:
            if key_id not in order:
                order.append(key_id)

        for key_id in order:
            if self.register_key(key_id):
                return True
        return False

    def unregister(self) -> None:
        if self.registered:
            try:
                ctypes.windll.user32.UnregisterHotKey(self._hwnd, self.hotkey_id)
            except Exception:
                pass
            self.registered = False

    def nativeEvent(self, eventType, message):
        if eventType == b"windows_generic_MSG" or eventType == "windows_generic_MSG":
            try:
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and msg.wParam == self.hotkey_id:
                    QtCore.QTimer.singleShot(0, self.triggered.emit)
                    return True, 0
                if msg.message == WM_WAKEUP:
                    QtCore.QTimer.singleShot(0, self.wake_requested.emit)
                    return True, 0
            except Exception:
                pass
        return super().nativeEvent(eventType, message)


def acquire_single_instance_or_wake():
    """Return mutex handle if primary instance, or None after waking existing instance."""
    kernel32 = ctypes.windll.kernel32
    user32 = ctypes.windll.user32
    mutex = kernel32.CreateMutexW(None, True, MUTEX_NAME)
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        hwnd = user32.FindWindowW(None, MSG_WINDOW_TITLE)
        if hwnd:
            user32.PostMessageW(hwnd, WM_WAKEUP, 0, 0)
        if mutex:
            kernel32.CloseHandle(mutex)
        return None
    return mutex
