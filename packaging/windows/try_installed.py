"""Tries the real installer and the installed program on a Windows PC, the way a person would use them.

For test machines only: it installs, moves the mouse, clicks, and removes the program and its settings.
Usage: python try_installed.py <setup.exe> <folder for pictures>
"""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
import winreg
from ctypes import wintypes
from pathlib import Path

from PyQt6.QtWidgets import QApplication

setup, pictures = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
app_folder = Path(os.environ["LOCALAPPDATA"]) / "Programs/Tux Weather"
exe = app_folder / "Tux Weather.exe"
settings = Path(os.environ["APPDATA"]) / "tux-weather"
shortcut = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Tux Weather.lnk"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
user32 = ctypes.WinDLL("user32")
user32.FindWindowW.restype = user32.GetWindow.restype = user32.WindowFromPoint.restype = user32.GetAncestor.restype = wintypes.HWND
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.GetWindow.argtypes = user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetTopWindow.argtypes, user32.GetTopWindow.restype = [wintypes.HWND], wintypes.HWND
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
qt = QApplication(sys.argv[:1])
failures = []


def check(what, good, note=""):
    print("%s  %s  %s" % ("ok  " if good else "FAIL", what, note), flush=True)
    if not good:
        failures.append(what)


def wait(test, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        answer = test()
        if answer:
            return answer
        time.sleep(0.25)
    return test()


def picture(name):
    pictures.mkdir(parents=True, exist_ok=True)
    qt.primaryScreen().grabWindow(0).save(str(pictures / (name + ".png")))


def top_at(x, y):
    """The window that is in front at a point, as (handle, title)."""
    found = user32.GetAncestor(user32.WindowFromPoint(wintypes.POINT(x, y)), 2)
    title = ctypes.create_unicode_buffer(200)
    user32.GetWindowTextW(wintypes.HWND(found), title, 200)
    return found, title.value


def order(when):
    """Print the visible windows from front to back, down to the desktop."""
    rows, handle = [], user32.GetTopWindow(None)
    while handle and len(rows) < 40:
        if user32.IsWindowVisible(handle):
            kind = ctypes.create_unicode_buffer(200)
            user32.GetClassNameW(wintypes.HWND(handle), kind, 200)
            rows.append(("*" if handle == window() else "") + kind.value + ("(top)" if user32.GetWindowLongW(handle, -20) & 8 else ""))
        handle = user32.GetWindow(handle, 2)
    print("note  order %s: %s" % (when, " > ".join(rows)), flush=True)


def clear_desktop():
    """The widget lives behind everything, so put away whatever the test machine has open, such as its own console."""
    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(handle, _):
        kind = ctypes.create_unicode_buffer(200)
        user32.GetClassNameW(wintypes.HWND(handle), kind, 200)
        if user32.IsWindowVisible(handle) and handle != window() and kind.value not in ("Progman", "WorkerW", "Shell_TrayWnd"):
            r = wintypes.RECT()
            user32.GetWindowRect(handle, ctypes.byref(r))
            print("note  put away: %s %s" % (kind.value, (r.left, r.top, r.right, r.bottom)), flush=True)
            user32.ShowWindow(wintypes.HWND(handle), 0)
        return True
    user32.EnumWindows(each, 0)


def running():
    out = subprocess.run(["tasklist", "/fi", "imagename eq Tux Weather.exe", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout
    return out.count("Tux Weather.exe")


def window():
    found = user32.FindWindowW(None, "Tux Weather")
    return found if found and user32.IsWindowVisible(found) else None


def rect():
    r = wintypes.RECT()
    user32.GetWindowRect(window(), ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def saved():
    try:
        return json.loads((settings / "settings.json").read_text())
    except (OSError, ValueError):
        return {}


def mouse(flag):
    user32.mouse_event(flag, 0, 0, 0, 0)
    time.sleep(0.15)


def at(x, y):
    """A point of the 840 by 512 card, as a point on the screen."""
    left, top, right, bottom = rect()
    return round(left + x * (right - left) / 840), round(top + y * (bottom - top) / 512)


class IconId(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("window", wintypes.HWND), ("id", wintypes.UINT), ("guid", ctypes.c_byte * 16)]


def icon_rect():
    """Where Windows says the program's taskbar icon is, or None."""
    owners = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(handle, _):
        kind = ctypes.create_unicode_buffer(200)
        user32.GetClassNameW(wintypes.HWND(handle), kind, 200)
        if "TrayIcon" in kind.value:
            owners.append(handle)
        return True
    user32.EnumWindows(each, 0)
    for owner in owners:
        for number in range(3):
            r = wintypes.RECT()
            name = IconId(ctypes.sizeof(IconId), owner, number)
            if ctypes.windll.shell32.Shell_NotifyIconGetRect(ctypes.byref(name), ctypes.byref(r)) == 0:
                return r.left, r.top, r.right, r.bottom
    return None


def pin_icon():
    """What dragging the icon out from behind the ^ arrow does."""
    found = False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\NotifyIconSettings") as top:
            for i in range(winreg.QueryInfoKey(top)[0]):
                with winreg.OpenKey(top, winreg.EnumKey(top, i), 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
                    try:
                        if winreg.QueryValueEx(key, "ExecutablePath")[0].endswith("Tux Weather.exe"):
                            winreg.SetValueEx(key, "IsPromoted", 0, winreg.REG_DWORD, 1)
                            found = True
                    except FileNotFoundError:
                        pass
    except FileNotFoundError:
        pass
    return found


def try_hiding():
    """Hide until the mouse points at the icon."""
    subprocess.run(["taskkill", "/f", "/im", "Tux Weather.exe"], capture_output=True)
    (settings / "settings.json").write_text(json.dumps({**saved(), "hide": True}))
    user32.SetCursorPos(400, 20)
    subprocess.Popen([str(exe)])
    check("set to hide, it says hello", bool(wait(window)))
    check("then hides", bool(wait(lambda: not window(), 12)))
    check("its icon is in the taskbar", bool(wait(icon_rect, 8)), str(icon_rect()))
    print("note  icon pinned:", pin_icon(), flush=True)
    time.sleep(3)
    spot = icon_rect()
    picture("7-hidden")
    if not spot:
        return
    user32.SetCursorPos((spot[0] + spot[2]) // 2, (spot[1] + spot[3]) // 2)
    shown = wait(window, 5)
    began = time.time()
    check("pointing at the icon brings it out", bool(shown), str(spot))
    time.sleep(1)
    picture("8-pointed")
    user32.SetCursorPos(400, 20)
    wait(lambda: not window(), 15)
    check("it hides again after 6 seconds", 5 < time.time() - began < 8 and not window(), "%.1f" % (time.time() - began))
    subprocess.Popen([str(exe)])
    check("opening it again brings it out", bool(wait(window, 8)))
    for _ in range(4):              # clicking in it keeps it out
        time.sleep(2)
        if window():
            user32.SetCursorPos(*at(400, 380))
            mouse(2), mouse(4)
    check("it stays while it is being clicked", bool(window()))
    time.sleep(1)
    picture("9-clicked")


def install():
    done = subprocess.run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/LOG=" + str(pictures / "install.log")], timeout=300)
    return done.returncode


def main():
    pictures.mkdir(parents=True, exist_ok=True)
    check("installer finishes", install() == 0)
    check("program and Start menu entry are there", exe.is_file() and shortcut.is_file())
    check("the user guide is there", (app_folder / "_internal/tux-weather-guide.pdf").is_file())

    settings.mkdir(parents=True, exist_ok=True)
    (settings / "settings.json").write_text(json.dumps({"place": {"name": "Sample Town", "area": "", "lat": 40.0, "lon": -100.0}, "size": 0.85}))
    subprocess.Popen([str(exe)])
    check("window opens", bool(wait(window)))
    check("a real forecast arrives over the internet", bool(wait(lambda: (settings / "last.json").is_file(), 60)))
    # The shared address of a test machine can be over GitHub's limit, so this is only reported.
    wait(lambda: (settings / "updates.json").is_file(), 30)
    updates = settings / "updates.json"
    print("note  update check:", updates.read_text() if updates.is_file() else "no answer yet", flush=True)
    clear_desktop()
    time.sleep(1)
    picture("1-open")

    subprocess.Popen([str(exe)])
    time.sleep(5)
    check("a second copy does not open", running() == 1, "%d running" % running())
    check("no taskbar button", bool(user32.GetWindowLongW(window(), -20) & 0x80))

    before, (x, y) = rect(), at(400, 90)
    user32.SetCursorPos(x, y)
    time.sleep(0.3)
    check("the mouse reaches the card", top_at(x, y)[0] == window(), str(top_at(x, y)))
    mouse(2)
    for step in range(1, 11):
        user32.SetCursorPos(x - 6 * step, y - 4 * step)
        time.sleep(0.03)
    mouse(4)
    time.sleep(0.5)
    after = rect()
    check("dragging moves it", (after[0] - before[0], after[1] - before[1]) == (-60, -40), "%s to %s" % (before, after))
    check("its place is remembered", isinstance(saved().get("spot"), list), str(saved().get("spot")))

    user32.SetCursorPos(*at(400, 380))
    mouse(2), mouse(4)
    time.sleep(1)
    picture("2-another-day")

    user32.SetCursorPos(*at(783, 77))
    mouse(2), mouse(4)
    time.sleep(1.5)
    picture("3-menu")
    for key in (0x26, 0x26, 0x26, 0x0D):            # up from the bottom to About Tux Weather, then Enter
        user32.keybd_event(key, 0, 0, 0), user32.keybd_event(key, 0, 2, 0)
        time.sleep(0.2)
    about = wait(lambda: user32.FindWindowW(None, "About Tux Weather"), 8)
    check("the About window opens", bool(about))
    time.sleep(1)
    picture("3-about")
    user32.PostMessageW(wintypes.HWND(about), 0x10, 0, 0)          # WM_CLOSE
    check("and closes, leaving the widget", bool(wait(lambda: not user32.IsWindowVisible(wintypes.HWND(about)), 8)) and bool(window()))
    time.sleep(0.5)

    note = subprocess.Popen(["notepad.exe"])
    time.sleep(4)
    other = user32.GetForegroundWindow()
    user32.MoveWindow(wintypes.HWND(other), after[0] + 100, after[1] + 80, 400, 300, True)
    user32.SetCursorPos(*at(60, 440))
    mouse(2), mouse(4)
    time.sleep(1)
    top = top_at(after[0] + 300, after[1] + 230)
    picture("4-behind-other-windows")
    check("it stays behind other windows, even when clicked", top[0] == other, str(top))
    toggle = ["powershell", "-NoProfile", "-Command", "(New-Object -ComObject Shell.Application).ToggleDesktop()"]
    for turn in range(1, 5):
        subprocess.run(toggle, timeout=60)
        time.sleep(2)
        order("with Show desktop")
        seen = bool(window()) and top_at(*at(400, 90))
        picture("5-show-desktop-%d" % turn)
        check("it stays in view after Show desktop, time %d" % turn, bool(seen) and seen[0] == window(), str(seen))
        subprocess.run(toggle, timeout=60)
        time.sleep(2)
        order("with windows back")
        top = top_at(after[0] + 300, after[1] + 230)
        check("the other window comes back in front, time %d" % turn, top[0] == other, str(top))
    picture("6-windows-back")
    note.kill()
    subprocess.run(["taskkill", "/f", "/im", "notepad.exe"], capture_output=True)

    place = rect()
    check("installing over a running copy works", install() == 0 and exe.is_file())
    subprocess.run(["taskkill", "/f", "/im", "Tux Weather.exe"], capture_output=True)
    subprocess.Popen([str(exe)])
    check("it opens again", bool(wait(window)))
    time.sleep(1)
    check("in the same place", rect() == place, "%s, was %s" % (rect(), place))

    try_hiding()

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        winreg.SetValueEx(key, "Tux Weather", 0, winreg.REG_SZ, '"%s"' % exe)
    gone = subprocess.run([str(app_folder / "unins000.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], timeout=300)
    check("uninstaller finishes", gone.returncode == 0)
    check("it closes the program and removes everything", bool(wait(lambda: not running() and not app_folder.exists() and not shortcut.exists())))
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        try:
            winreg.QueryValueEx(key, "Tux Weather")
            left = True
        except FileNotFoundError:
            left = False
    check("it no longer starts at login", not left)
    shutil.rmtree(settings, ignore_errors=True)
    print("\n%d problem(s)" % len(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
