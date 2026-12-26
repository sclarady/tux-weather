import ctypes, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QWidget
import windows
u = ctypes.WinDLL("user32", use_last_error=True)
u.SetWindowPos.argtypes = windows.user32.SetWindowPos.argtypes
g = windows.user32
app = QApplication([])
w = QWidget()
w.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnBottomHint)
w.setGeometry(200, 200, 300, 200); w.show()
def run(s):
    end = time.time() + s
    while time.time() < end:
        app.processEvents(); time.sleep(.01)
def order():
    rows, h, above = [], g.GetTopWindow(None), None
    seen = False
    while h:
        if g.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(64); g.GetClassNameW(h, b, 64)
            if b.value in ("Progman", "WorkerW"): seen = True
            if not seen and h != int(w.winId()): above = h
            rows.append(("*ME" if h == int(w.winId()) else b.value[:14]) + ("^" if g.GetWindowLongW(h, -20) & 8 else ""))
        h = g.GetWindow(h, 2)
    return " > ".join(rows), above
def pos(after, flags):
    ctypes.set_last_error(0)
    r = u.SetWindowPos(int(w.winId()), after, 0, 0, 0, 0, flags)
    return r, ctypes.get_last_error()
F = 0x1 | 0x2 | 0x10
Q = F | 0x400
toggle = ["powershell", "-NoProfile", "-Command", "(New-Object -ComObject Shell.Application).ToggleDesktop()"]
n = subprocess.Popen(["notepad.exe"]); run(3)
print("start", order()[0], flush=True)
def top_then_after(q=Q):
    a = pos(-1, q); mid = order()[0]
    return a, mid, pos(order()[1], q)
def flags_change():
    w.setWindowFlag(Qt.WindowType.WindowStaysOnBottomHint, False); w.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True); w.show()
for name, act, undo in (("TOPMOST quiet", lambda: pos(-1, Q), None), ("TOPMOST loud", lambda: pos(-1, F), None),
             ("AFTER quiet", lambda: pos(order()[1], Q), None), ("TOPMOST+AFTER", top_then_after, None), ("TOP quiet", lambda: pos(0, Q), None),
             ("TOPMOST quiet again", lambda: pos(-1, Q), None), ("NOTHING", lambda: None, None)):
    subprocess.run(toggle); run(1.5)
    before = order()[0]
    r = act(); now = order()[0]; run(.3); soon = order()[0]; run(1.2)
    print("==", name, r, "\n  before", before, "\n  now   ", now, "\n  0.3s  ", soon, "\n  1.5s  ", order()[0], flush=True)
    subprocess.run(toggle); run(1.5)
    print("  back  ", order()[0], flush=True)
    pos(1, Q)
n.kill()
