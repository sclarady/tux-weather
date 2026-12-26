"""The parts of Tux Weather that only Windows needs. Nothing here is loaded on Linux."""
import os
import subprocess
import sys
import winreg
from pathlib import Path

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
