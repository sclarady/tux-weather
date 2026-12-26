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
    class Spy:
        def __getattr__(self, name): return getattr(real, name)
        def SetWindowPos(self, *a):
            ctypes.set_last_error(0); r = raw.SetWindowPos(*a)
            log.write("%.2f set after=%s r=%s err=%s ex=%x\n" % (time.time(), a[1], r, ctypes.get_last_error(), real.GetWindowLongW(a[0], -20)))
    windows.user32 = Spy()
    def spied(self):
        log.write("%.2f look visible=%s flags=%s\n" % (time.time(), self.widget.isVisible(), self.widget.windowFlags()))
        look(self)
    windows.OnDesktop.look = spied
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
for step in (second, drag, tile, menu, front):
    step(); mark = time.time()
    subprocess.run(toggle); time.sleep(1.5); t.order("%.2f %s shown" % (time.time(), step.__name__))
    subprocess.run(toggle); time.sleep(1); 
p.kill(); n.kill()
lines, last = LOG.read_text().splitlines(), None
for l in lines:
    if l.split(" ", 1)[1] != last: print("log", l)
    last = l.split(" ", 1)[1]
print("log lines", len(lines))
