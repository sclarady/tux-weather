"""The parts of Tux Weather that only Windows needs. Nothing here is loaded on Linux."""
import ctypes
import os
import subprocess
import sys
import winreg
from ctypes import wintypes
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, QTimer

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
NAME = "Tux Weather"


def command():
    """What Windows should run at login: the installed program, or this script when there is none."""
    if getattr(sys, "frozen", False):
        return '"%s"' % sys.executable
    quiet = Path(sys.executable).with_name("pythonw.exe")       # the Python that opens no black window
    return subprocess.list2cmdline([str(quiet), str(Path(__file__).resolve().with_name("tux_weather.py"))])


def _read(path):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            return winreg.QueryValueEx(key, NAME)[0]
    except FileNotFoundError:
        return None


def _delete(path):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, NAME)
    except FileNotFoundError:
        pass


def login_on():
    """Whether it starts at login. It can also be turned off in Task Manager, which Windows notes as an odd first byte."""
    note = _read(APPROVED)
    turned_off = isinstance(note, bytes) and bool(note) and note[0] % 2 == 1
    return _read(RUN) is not None and not turned_off


def set_login(on):
    _delete(APPROVED)       # so that this choice wins over an earlier one in Task Manager
    if on:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command())
    else:
        _delete(RUN)


def trust_certificates():
    """Windows fetches some website certificates only when a browser asks, so a new PC could refuse the weather service.

    The usual public list is packed with the program and used along with the ones Windows has.
    """
    try:
        import certifi
    except ImportError:
        return
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())


user32 = ctypes.WinDLL("user32")
user32.GetWindow.argtypes, user32.GetWindow.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
user32.GetTopWindow.argtypes, user32.GetTopWindow.restype = [wintypes.HWND], wintypes.HWND
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
BOTTOM, TOPMOST = 1, -1                     # HWND_BOTTOM, HWND_TOPMOST
STYLE, ALWAYS_ON_TOP = -20, 0x8             # GWL_EXSTYLE, WS_EX_TOPMOST
NEXT = 2                                    # GW_HWNDNEXT
IN_PLACE = 0x1 | 0x2 | 0x10 | 0x400         # same size and spot, not activated, and not changed by Qt on the way


class OnDesktop(QObject):
    """Keeps the widget right above the desktop, so that Show desktop (Windows+D) does not cover it.

    Show desktop lifts the desktop in front of everything, including a window that stays at the bottom.
    """
    def __init__(self, widget):
        super().__init__(widget)
        self.widget = widget
        self.timer = QTimer(self, interval=250, timeout=self.look)
        self.timer.start()

    def look(self):
        if not self.widget.isVisible() or not self.widget.windowFlags() & Qt.WindowType.WindowStaysOnBottomHint:
            return
        mine, above, found = int(self.widget.winId()), None, False
        handle, name = user32.GetTopWindow(None), ctypes.create_unicode_buffer(64)
        for _ in range(5000):               # front to back; the list can change meanwhile, so never forever
            if not handle:
                return
            if handle == mine:
                found = True
            elif user32.IsWindowVisible(handle) and not user32.GetWindowLongW(handle, STYLE) & ALWAYS_ON_TOP:
                user32.GetClassNameW(handle, name, 64)
                if name.value in ("Progman", "WorkerW"):
                    break
                above, found = handle, False
            handle = user32.GetWindow(handle, NEXT)
        else:
            return
        if not found:       # an ordinary window is between the widget and the desktop, or the desktop is in front
            # A program in the background may pass the desktop only by being marked as always on top, and after a click
            # in the widget Windows ignores that unless it goes to the back first.
            # Going behind an ordinary window takes the mark away again.
            if not above:
                user32.SetWindowPos(mine, BOTTOM, 0, 0, 0, 0, IN_PLACE)
            user32.SetWindowPos(mine, above or TOPMOST, 0, 0, 0, 0, IN_PLACE)
