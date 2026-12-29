"""Takes the pictures for the user guide, with a made-up town and weather. Run it on a KDE desktop, then run make.sh.

panel.jpg is a photo of a real KDE panel and is not made here.
"""
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

os.environ["QT_SCALE_FACTOR"] = "2"
sys.dont_write_bytecode = True
TOP = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(TOP))
import tux_weather as tw
tw.update_now.label = lambda: "Update now"        # as it is once installed
from PyQt6.QtCore import QPoint, QRect, QRectF, Qt
from PyQt6.QtGui import QPainter, QPixmap
from PyQt6.QtWidgets import QMenu

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else TOP / "docs/guide/pictures"
SKY = (0, "#5b7cf0"), (.55, "#8f6be0"), (1, "#e88bb4")          # the pretend desktop behind the widget
app = tw.QApplication(sys.argv[:1])
app.setQuitOnLastWindowClosed(False)


def save(picture, name, crop=None):
    """On the pretend desktop, as a JPEG, which keeps the guide small."""
    ratio = picture.devicePixelRatio()
    image = QPixmap(picture.size())
    whole = QRectF(image.rect())
    p = QPainter(image)
    p.fillRect(whole, tw.art.down(whole, *SKY))
    picture.setDevicePixelRatio(1)
    p.drawPixmap(0, 0, picture)
    p.end()
    if crop:
        image = image.copy(QRect(*(round(v * ratio) for v in crop)))
    if not image.save(str(OUT / (name + ".jpg")), "JPG", 88):
        sys.exit("could not save " + name)


def settle(seconds=0.6):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def widget(folder, kind="mixed", day=True, warning=False):
    w = tw.Weather(Path(folder), still=True)
    w.opt.place = {"name": "Sample Town", "area": "Ohio, United States", "lat": 40.0, "lon": -83.0}
    w.data, w.fetched, w.alerts_at = tw.sample(kind, day), time.time(), time.time()
    w.alerts = tw.sample_alerts() if warning else []
    w.began -= 20
    return w


def menu_pictures(w):
    """The real menu, and the times inside it."""
    def look(menu, at):
        menu.popup(QPoint(200, 40))
        settle()
        save(menu.grab(), "menu")
        times = next(a.menu() for a in menu.actions() if a.menu() and a.text().replace("&", "").startswith("Stay"))
        times.popup(QPoint(700, 40))
        settle()
        save(times.grab(), "menu-stay")
        times.close()
        menu.close()
    with mock.patch.object(tw, "QMenu", type("Menu", (QMenu,), {"exec": look})), mock.patch.object(tw, "login_on", return_value=True):
        w.menu(QPoint(200, 40))


with tempfile.TemporaryDirectory() as folder:
    save(widget(folder).grab(), "day")
    for picture, name in ((widget(folder).grab(), "widget"), (tw.app_icon(400), "icon")):       # clear around the edges, for the cover
        if not picture.save(str(OUT / (name + ".png"))):
            sys.exit("could not save " + name)
    save(widget(folder, "clear", False).grab(), "night")
    save(widget(folder, "snow", True, True).grab(), "warning")
    another = widget(folder)
    another.day = 4
    save(another.grab(), "another-day")
    first = widget(folder)
    first.opt.place = first.data = None
    save(first.grab(), "first")
    late = widget(folder)
    late.update_tip = "9.9"
    save(late.grab(), "new-version", (203, 51, 358, 46))

    towns = tw.PlaceDialog()
    towns.box.setText("Sample Town, Ohio")
    towns.show_places(0, [{"name": "Sample Town", "area": area} for area in ("Ohio, United States", "Iowa, United States", "Oregon, United States")], "")
    about = tw.about.About(tw.VERSION, tw.app_icon(), tw.FONT)
    text = tw.AlertDialog()
    text.fill(tw.sample_alerts()[:1])
    text.resize(520, 400)
    for window, name in ((towns, "town"), (about, "about"), (text, "warning-text")):
        window.show()
        settle()
        save(window.grab(), name)
        window.close()
    another.opt.hide = True
    menu_pictures(another)
    moons = QPixmap(1600, 200)
    moons.fill(Qt.GlobalColor.transparent)
    p = QPainter(moons)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(moons.rect(), tw.art.down(QRectF(moons.rect()), (0, "#0b0f42"), (1, "#38227f")))
    for i in range(8):
        tw.art.draw_moon(p, 100 + i * 200, 100, 66, i * 45)
    p.end()
    save(moons, "moons")
print("saved in", OUT)
