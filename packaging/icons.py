"""Draws the application icon at each size, into the folder given."""
import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tux_weather

app = tux_weather.QApplication([])
for size in (16, 22, 24, 32, 48, 64, 128, 256, 512):
    folder = Path(sys.argv[1]) / ("%dx%d/apps" % (size, size))
    folder.mkdir(parents=True, exist_ok=True)
    if not tux_weather.app_icon(size).save(str(folder / "tux-weather.png")):
        sys.exit("could not save the %d icon" % size)
