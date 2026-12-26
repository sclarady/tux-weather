"""Temporary. app: run the widget from source with a log. Otherwise: drive it."""
import json, os, subprocess, sys, time
from pathlib import Path
TOP = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(TOP))
LOG = Path(os.environ["TEMP"]) / "look.txt"
if sys.argv[1:] == ["app2"]:
    import tux_weather as tw; sys.argv = ["x"]; sys.exit(tw.main())
if sys.argv[1:] == ["app"]:
    import ctypes, tux_weather as tw, windows
    log = open(LOG, "w", buffering=1)
    began = time.time()
    raw = ctypes.WinDLL("user32", use_last_error=True)
    raw.SetWindowPos.argtypes = windows.user32.SetWindowPos.argtypes
    real, look = windows.user32, windows.OnDesktop.look
    F = 0x1 | 0x2 | 0x10
    Q = F | 0x400
    from PyQt6.QtWidgets import QWidget
    from PyQt6.QtCore import Qt
    state = {"n": 0}
    def top(h): return bool(real.GetWindowLongW(h, -20) & 8)
    def helper():
        if "h" not in state:
            w = state["h"] = QWidget(); w.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus)
            w.setGeometry(-50, -50, 1, 1); w.winId()
        return int(state["h"].winId())
    def after_tops(h):
        x, tops = real.GetTopWindow(None), []
        while x:
            if top(x): tops.append(x)
            x = real.GetWindow(x, 2)
        out = []
        for x in reversed(tops):
            raw.SetWindowPos(h, x, 0, 0, 0, 0, Q); out.append(top(h))
            if top(h): break
        return out
    def by_helper(h):
        g = helper(); raw.SetWindowPos(g, -1, 0, 0, 0, 0, Q); a = top(g)
        raw.SetWindowPos(h, g, 0, 0, 0, 0, Q); return a
    tries = {
        "plain": lambda h: raw.SetWindowPos(h, -1, 0, 0, 0, 0, Q),
        "not then top": lambda h: (raw.SetWindowPos(h, -2, 0, 0, 0, 0, Q), raw.SetWindowPos(h, -1, 0, 0, 0, 0, Q)),
        "bottom then top": lambda h: (raw.SetWindowPos(h, 1, 0, 0, 0, 0, Q), raw.SetWindowPos(h, -1, 0, 0, 0, 0, Q)),
        "TOP then topmost": lambda h: (raw.SetWindowPos(h, 0, 0, 0, 0, 0, Q), raw.SetWindowPos(h, -1, 0, 0, 0, 0, Q)),
        "no owner order": lambda h: raw.SetWindowPos(h, -1, 0, 0, 0, 0, Q | 0x200),
        "async": lambda h: raw.SetWindowPos(h, -1, 0, 0, 0, 0, Q | 0x4000),
        "after each top": after_tops,
        "helper": by_helper,
        "twice": lambda h: [raw.SetWindowPos(h, -1, 0, 0, 0, 0, Q) for _ in range(3)],
    }
    raw.GetForegroundWindow.restype = ctypes.c_void_p
    class Spy:
        def __getattr__(self, name): return getattr(real, name)
        def SetWindowPos(self, h, after, *a):
            if after != -1:
                raw.SetWindowPos(h, after, *a); log.write("%.2f down top=%s\n" % (time.time(), top(h))); return
            fg = raw.GetForegroundWindow(); k = ctypes.create_unicode_buffer(64); real.GetClassNameW(fg, k, 64)
            log.write("%.2f failing; front=%s mine=%s\n" % (time.time(), k.value, fg == h))
            for name, act in tries.items():
                raw.SetWindowPos(h, 1, 0, 0, 0, 0, Q)
                r = act(h); log.write("   %-18s top=%s r=%s\n" % (name, top(h), r))
    windows.user32 = Spy()
    sys.argv = ["x"]; sys.exit(tw.main())
settings = Path(os.environ["APPDATA"]) / "tux-weather"; settings.mkdir(parents=True)
(settings / "settings.json").write_text(json.dumps({"place": {"name": "Sample Town", "area": "", "lat": 40.0, "lon": -100.0}, "size": 0.85}))
sys.argv = ["x", "x", "pictures"]
import try_installed as t
p = subprocess.Popen([sys.executable, __file__, "app"])
t.wait(t.window); time.sleep(2); t.clear_desktop()
n = subprocess.Popen(["notepad.exe"]); time.sleep(3)
toggle = ["powershell", "-NoProfile", "-Command", "(New-Object -ComObject Shell.Application).ToggleDesktop()"]
def drag():
    x, y = t.at(400, 90); t.user32.SetCursorPos(x, y); time.sleep(.3); t.mouse(2)
    for i in range(1, 11): t.user32.SetCursorPos(x - 6 * i, y - 4 * i); time.sleep(.03)
    t.mouse(4); time.sleep(.5)
def tile():
    t.user32.SetCursorPos(*t.at(400, 380)); t.mouse(2); t.mouse(4); time.sleep(1)
def menu():
    t.user32.SetCursorPos(*t.at(783, 77)); t.mouse(2); t.mouse(4); time.sleep(1.5)
    t.user32.keybd_event(0x1B, 0, 0, 0); t.user32.keybd_event(0x1B, 0, 2, 0); time.sleep(.5)
def front():
    h = t.user32.FindWindowW("Notepad", None); r = t.rect()
    t.user32.MoveWindow(t.wintypes.HWND(h), r[0] + 100, r[1] + 80, 400, 300, True)
    t.user32.SetCursorPos(*t.at(60, 440)); t.mouse(2); t.mouse(4); time.sleep(1)
def second():
    subprocess.Popen([sys.executable, __file__, "app2"]); time.sleep(3)
for step in (tile, front, front):
    step()
    subprocess.run(toggle); time.sleep(1); t.order("%.2f %s shown" % (time.time(), step.__name__))
    subprocess.run(toggle); time.sleep(1)
p.kill(); n.kill()
lines, last = LOG.read_text().splitlines(), None
for l in lines: print("log", l)
print("log lines", len(lines))
