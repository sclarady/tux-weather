#!/usr/bin/python3
"""Tux Weather: a colorful 7-day forecast that sits on the desktop. Drag it to any screen."""
import argparse
import hashlib
import html
import json
import math
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
WINDOWS = sys.platform == "win32"
CONFIG = Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming") if WINDOWS else Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
VERSION = "1.2.1"
FONT = "Segoe UI" if WINDOWS else "Ubuntu"

if __name__ == "__main__" and os.environ.get("DISPLAY") and os.environ.get("QT_QPA_PLATFORM", "").split(":")[0] in ("", "wayland", "wayland-egl"):
    os.environ["QT_QPA_PLATFORM"] = "xcb"   # Wayland does not let a program put its window back where it was

from PyQt6.QtCore import QLockFile, QPoint, QPointF, QRectF, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QActionGroup, QBrush, QColor, QCursor, QDesktopServices, QFont, QFontMetricsF, QIcon, QLinearGradient, QPainter, QPen, QPixmap, QTransform
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
                             QMessageBox, QPushButton, QTextBrowser, QVBoxLayout, QWidget)

import about
import alerts
import art
import forecast
import moon
from panel import Panel
import update_now
from updates import PAGE as DOWNLOAD_PAGE, Updates
if WINDOWS:
    import windows

W, H = 840, 512
CARD = QRectF(30, 50, 780, 424)
GEAR = QRectF(768, 62, 30, 30)
BANNER = QRectF(212, 57, 340, 34)
ALERT = QRectF(58, 19, 470, 38)         # rises out of the top of the card
FIND = QRectF(305, 330, 230, 50)
SIZES = (("Small", 0.7), ("Medium", 0.85), ("Large", 1.0), ("Extra large", 1.25), ("Huge", 1.5))
REFRESH, RETRY = 30 * 60, 3 * 60
ALERT_REFRESH, ALERT_OLD = 5 * 60, 30 * 60
GUIDE = "tux-weather-guide.pdf"
GUIDE_ONLINE = about.PROJECT + "/blob/main/docs/" + GUIDE
SECONDS = 6                             # how long it stays visible when it is set to hide
WHITE = QColor("#ffffff")
A = Qt.AlignmentFlag


def tile_rect(i):
    """Today's tile is a little bigger and stands higher than the rest."""
    first, gap, left, right = 122, 7, 48, 792
    other = (right - left - first - gap * 6) / 6
    if i == 0:
        return QRectF(left, 286, first, 172)
    return QRectF(left + first + gap + (i - 1) * (other + gap), 298, other, 160)


def clock(text):
    """"2026-12-26T08:01" as "8:01 AM"."""
    try:
        return datetime.fromisoformat(text).strftime("%I:%M %p").lstrip("0")
    except ValueError:
        return "–"


def write_json(path, value):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(value))
        os.replace(temporary, path)
    except OSError as err:
        print("Could not save %s: %s" % (path, err), file=sys.stderr)


def read_json(path):
    try:
        value = json.loads(path.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


class Settings:
    def __init__(self, folder):
        self.path = folder / "settings.json"
        saved = read_json(self.path)
        place = saved.get("place")
        good = (isinstance(place, dict) and isinstance(place.get("name"), str)
                and all(type(place.get(k)) in (int, float) for k in ("lat", "lon")))
        self.place = place if good else None
        self.fahrenheit = saved.get("fahrenheit") is not False
        self.motion = saved.get("motion") is not False
        self.warnings = saved.get("warnings") is not False
        self.hide = saved.get("hide") is True
        seconds = saved.get("seconds")
        self.seconds = seconds if type(seconds) is int and 1 <= seconds <= 600 else SECONDS
        size = saved.get("size")
        self.size = size if size in [s for _, s in SIZES] else 1.0
        self.screen = saved.get("screen") if isinstance(saved.get("screen"), str) else ""
        spot = saved.get("spot")
        self.spot = spot if isinstance(spot, list) and len(spot) == 2 and all(type(v) is int for v in spot) else None

    def save(self):
        write_json(self.path, {k: v for k, v in vars(self).items() if k != "path"})


# --- starting at login, and the entry in the applications menu ---

DESKTOP = """[Desktop Entry]
Type=Application
Name=Tux Weather
Comment=Colorful 7-day forecast on the desktop
Icon=tux-weather
Exec=%s
Terminal=false
Categories=Utility;
"""


def desktop_entry():
    if HERE == Path("/usr/lib/tux-weather"):        # installed from the .deb
        return DESKTOP % "tux-weather"
    script = str(HERE / "tux_weather.py").replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$").replace("%", "%%")
    return DESKTOP % ('/usr/bin/python3 "%s"' % script)


def login_entry():
    return CONFIG / "autostart/tux-weather.desktop"


def login_on():
    return windows.login_on() if WINDOWS else login_entry().exists()


def set_login(on):
    if WINDOWS:
        windows.set_login(on)
    elif on:
        login_entry().parent.mkdir(parents=True, exist_ok=True)
        login_entry().write_text(desktop_entry())
    else:
        login_entry().unlink(missing_ok=True)


class PlaceDialog(QDialog):
    chosen = pyqtSignal(dict)
    _found = pyqtSignal(int, list, str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Choose your town")
        self.resize(430, 380)
        self.turn = 0
        self.box = QLineEdit(placeholderText="Town or ZIP code, such as Springfield, Ohio")
        self.button = QPushButton("Search", default=True)
        self.list = QListWidget()
        self.note = QLabel("Type your town or ZIP code, then press Enter.", wordWrap=True)
        self.use = QPushButton("Use this town", enabled=False, autoDefault=False)
        row = QHBoxLayout()
        row.addWidget(self.box)
        row.addWidget(self.button)
        layout = QVBoxLayout(self)
        layout.addLayout(row)
        layout.addWidget(self.list)
        layout.addWidget(self.note)
        layout.addWidget(self.use)
        self.button.clicked.connect(self.look)
        self.use.clicked.connect(self.accept_place)
        self.list.itemDoubleClicked.connect(self.accept_place)
        self.list.currentRowChanged.connect(lambda row: self.use.setEnabled(row >= 0))
        self._found.connect(self.show_places)

    def look(self):
        text = self.box.text().strip()
        if len(text) < 2:
            return
        self.turn += 1
        turn = self.turn
        self.list.clear()
        self.note.setText("Searching…")

        def work():
            try:
                answer = (forecast.search(text), "")
            except Exception as err:
                print("Town search: %s" % err, file=sys.stderr)
                answer = ([], "The search did not work. Check your internet connection and try again.")
            try:
                self._found.emit(turn, *answer)
            except RuntimeError:
                pass
        threading.Thread(target=work, daemon=True).start()

    def show_places(self, turn, places, problem):
        if turn != self.turn:
            return
        for place in places:
            item = QListWidgetItem("%s  –  %s" % (place["name"], place["area"]))
            item.setData(Qt.ItemDataRole.UserRole, place)
            self.list.addItem(item)
        self.note.setText(problem or ("Pick your town from the list." if places else "Nothing found. Check the spelling, or try the ZIP code."))
        if places:
            self.list.setCurrentRow(0)

    def accept_place(self):
        item = self.list.currentItem()
        if item:
            self.chosen.emit(item.data(Qt.ItemDataRole.UserRole))
            self.accept()


class AlertDialog(QDialog):
    """The full text of the warnings."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Severe weather warnings")
        self.resize(560, 520)
        self.text = QTextBrowser()
        note = QLabel("From the US National Weather Service. In danger, follow your local officials, not this widget.", wordWrap=True)
        close = QPushButton("Close", default=True)
        close.clicked.connect(self.accept)
        layout = QVBoxLayout(self)
        layout.addWidget(self.text)
        layout.addWidget(note)
        layout.addWidget(close)

    def fill(self, items):
        lines = lambda text: "<p>%s</p>" % html.escape(text).replace("\n\n", "</p><p>").replace("\n", " ")
        self.text.setHtml("<hr>".join(
            "<h2 style='color:%s'>%s</h2>" % (art.WARNING[a["level"]][0], html.escape(a["event"])) + "<b>%s</b>" % lines(a["headline"]) * bool(a["headline"])
            + lines(a["text"]) + ("<h3>What to do</h3>" + lines(a["advice"]) if a["advice"] else "") + lines(a["from"]) for a in items))


class Weather(QWidget):
    _answer = pyqtSignal(int, object)
    _warned = pyqtSignal(int, object)

    def __init__(self, folder, still=False):
        super().__init__()
        self.setWindowTitle("Tux Weather")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.folder, self.opt = folder, Settings(folder)
        self.set_layer()
        self.data, self.fetched, self.failed, self.busy, self.turn, self.next = None, 0, False, False, 0, 0
        self.day, self.hover = 0, None          # the day shown large, and what the mouse is over
        self.press = self.grab_at = None
        self.moved = False
        self.layers, self.layer_key = None, None
        self.dialog, self.update_tip = None, ""
        self.alerts, self.alerts_at, self.alerts_next, self.alert_turn, self.alert_busy = [], 0, 0, 0, False
        self.alert_dialog, self.about_dialog, self.known_alerts = None, None, set()
        self.panel = Panel(self)
        self.panel.pointed.connect(self.reveal)
        self.panel.clicked.connect(self.reveal)
        self.panel.asked_menu.connect(lambda: self.menu(QCursor.pos()))
        self.linger = QTimer(self, singleShot=True, timeout=self.time_up)
        self.motion, self.began, self.started = art.Motion(), time.monotonic(), time.time()
        self.updates = Updates(VERSION, folder / "updates.json", self)
        self.updates.checked.connect(self.show_update)
        self._answer.connect(self.receive)
        self._warned.connect(self.receive_alerts)
        self.mark_icon()
        self.back = QTimer(self, singleShot=True, interval=30000, timeout=lambda: self.select(0))
        self.resize_card()
        self.load_saved()
        if not still:
            self.ticker = QTimer(self, interval=15000, timeout=self.tick)
            self.ticker.start()
            self.mover = QTimer(self, interval=66, timeout=self.update)
            QTimer.singleShot(0, self.tick)

    # --- weather ---

    def load_saved(self):
        """Show the last forecast right away while a new one is on its way."""
        saved = read_json(self.folder / "last.json")
        if self.opt.place and saved.get("place") == self.opt.place and type(saved.get("fetched")) in (int, float):
            try:
                self.data = self.checked(saved["data"])
                self.fetched = saved["fetched"]
            except (KeyError, TypeError, ValueError):
                self.data = None

    @staticmethod
    def checked(data):
        for day in data["days"]:
            day["high"] + day["low"] + day["code"], day["date"] + day["sunrise"] + day["sunset"], day["rain"], day["wind"], day["uv"]
        data["now"]["temp"] + data["now"]["code"] + data["offset"], data["now"]["feels"], data["now"]["day"]
        return data

    def tick(self):
        now = time.time()
        if self.opt.place and not self.busy and (now >= self.next or now < self.fetched):
            self.refresh()
        if self.watched() and not self.alert_busy and (now >= self.alerts_next or now < self.alerts_at):
            self.refresh_alerts()
        self.mark_icon()
        self.update()

    def refresh(self):
        if not self.opt.place:
            return
        self.busy = True
        self.turn += 1
        turn, place = self.turn, dict(self.opt.place)

        def work():
            try:
                answer = forecast.fetch(place)
            except Exception as err:
                print("Weather: %s" % err, file=sys.stderr)
                answer = None
            try:
                self._answer.emit(turn, answer)
            except RuntimeError:
                pass                    # the widget closed meanwhile
        threading.Thread(target=work, daemon=True).start()

    def receive(self, turn, data):
        if turn != self.turn:           # an answer for a town that has since been changed
            return
        self.busy, self.failed = False, data is None
        self.next = time.time() + (RETRY if self.failed else REFRESH)
        if data:
            self.data, self.fetched = data, time.time()
            write_json(self.folder / "last.json", {"place": self.opt.place, "fetched": self.fetched, "data": data})
        self.update()

    # --- severe weather warnings ---

    def watched(self):
        return self.opt.warnings and alerts.covers(self.opt.place)

    def refresh_alerts(self):
        self.alert_busy = True
        self.alert_turn += 1
        turn, place = self.alert_turn, dict(self.opt.place)

        def work():
            try:
                answer = alerts.fetch(place)
            except Exception as err:
                print("Warnings: %s" % err, file=sys.stderr)
                answer = None
            try:
                self._warned.emit(turn, answer)
            except RuntimeError:
                pass                    # the widget closed meanwhile
        threading.Thread(target=work, daemon=True).start()

    def receive_alerts(self, turn, items):
        if turn != self.alert_turn:     # for another town, or the warnings were turned off
            return
        self.alert_busy = False
        self.alerts_next = time.time() + (RETRY if items is None else ALERT_REFRESH)
        if items is None:               # keep the last ones until they run out
            return
        self.alerts, self.alerts_at = items, time.time()
        events = {a["event"] for a in self.warned()}
        fresh, self.known_alerts = events - self.known_alerts, events
        self.mark_icon()
        if fresh:
            self.reveal()               # a new warning is worth a look, also when set to hide
        self.update()

    def forget_alerts(self):
        self.alert_turn += 1
        self.alerts, self.alerts_at, self.alerts_next, self.alert_busy, self.known_alerts = [], 0, 0, False, set()
        self.mark_icon()

    def warned(self):
        return alerts.current(self.alerts)

    def mark_icon(self):
        first = next((a["event"] for a in self.warned()), "")
        if first != getattr(self, "marked", None):
            self.marked = first
            self.panel.warn(first, QIcon(app_icon(64, bool(first))))

    def until(self, stamp):
        """When a warning ends, on the clock of the town."""
        zone = timezone(timedelta(seconds=self.data["offset"])) if self.data else None
        when = datetime.fromtimestamp(stamp, zone)
        same = when.date() == datetime.now(zone).date()
        return "until " + ("" if same else when.strftime("%a ")) + when.strftime("%I:%M %p").lstrip("0")

    def show_alerts(self):
        if self.alert_dialog is None:
            self.alert_dialog = AlertDialog()
        self.alert_dialog.fill(self.warned())
        self.open_window(self.alert_dialog)

    def lift(self, window):
        """Keep its own windows above the widget, which is on top of everything when it is set to hide."""
        window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.opt.hide)

    def open_window(self, window):
        if not window.isVisible():
            self.lift(window)
        window.show()
        window.raise_()
        window.activateWindow()

    # --- hiding until the mouse points at the icon ---

    def set_layer(self):
        """On the desktop, under other windows, or above them when it only comes out for a moment."""
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                            | (Qt.WindowType.WindowStaysOnTopHint if self.opt.hide else Qt.WindowType.WindowStaysOnBottomHint))

    def start(self):
        """Show it for the first time. When it is set to hide, it says hello for a moment."""
        self.panel.connect_applet()
        self.panel.set_on(self.opt.hide, 4000)
        self.appear()
        if self.opt.hide:
            self.stay()

    def appear(self):
        self.put_back()
        self.show()
        self.put_back()                 # some window managers pick their own place for a new window
        QTimer.singleShot(300, self.hide_panel_entry)

    def reveal(self):
        """Bring it out for the chosen number of seconds. Without the hide setting it is always there."""
        if self.opt.hide:
            if not self.isVisible():
                self.appear()
            if not self.in_use():
                self.raise_()
            self.stay()

    def stay(self):
        """Start counting from the beginning."""
        if self.opt.hide:
            self.linger.start(self.opt.seconds * 1000)

    def in_use(self):
        """A button held down, an open menu, or one of its own windows."""
        return (self.press is not None or QApplication.activePopupWidget() is not None
                or any(isinstance(w, QDialog) and w.isVisible() for w in QApplication.topLevelWidgets()))

    def time_up(self):
        if self.opt.hide:
            self.stay() if self.in_use() else self.hide()

    def set_hide(self, on):
        self.opt.hide = on
        self.opt.save()
        self.linger.stop()
        self.panel.set_on(on)
        self.set_layer()                # this takes the window away for a moment
        self.appear()
        self.stay()
        if on and not self.panel.applet.there and "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", ""):
            self.explain("Log out and back in once, so that KDE loads the Tux Weather icon that notices the mouse.\n\n"
                         "Until then, click the icon to see the forecast.")
        elif on and not self.panel.reachable():
            self.explain("No place for an icon was found on this desktop.\n\nTo see the forecast, open Tux Weather again from the applications menu.")

    def explain(self, text):
        box = QMessageBox(QMessageBox.Icon.Information, "Tux Weather", text)
        self.lift(box)
        box.exec()
        self.stay()

    def set_seconds(self, seconds):
        self.opt.seconds = seconds
        self.opt.save()
        self.stay()

    def ask_seconds(self):
        seconds, good = QInputDialog.getInt(None, "Tux Weather", "Seconds to stay visible:", self.opt.seconds, 1, 600,
                                           flags=Qt.WindowType.WindowStaysOnTopHint)
        if good:
            self.set_seconds(seconds)

    def showEvent(self, event):
        if self.opt.motion and hasattr(self, "mover"):
            self.mover.start()

    def hideEvent(self, event):
        if hasattr(self, "mover"):
            self.mover.stop()

    def days(self):
        return forecast.upcoming(self.data) if self.data else []

    def shown(self):
        """Kind of weather and whether it is daytime, for the big picture and the sky."""
        days = self.days()
        if not days:
            return "partly", True
        if self.day == 0 or self.day >= len(days):
            return forecast.kind(self.data["now"]["code"]), self.data["now"]["day"]
        return forecast.kind(days[self.day]["code"]), True

    def degrees(self, c):
        return "%d°" % math.floor((c * 9 / 5 + 32 if self.opt.fahrenheit else c) + 0.5)

    def speed(self, kmh):
        return "–" if kmh is None else "%d mph" % round(kmh * 0.621371) if self.opt.fahrenheit else "%d km/h" % round(kmh)

    # --- drawing ---

    def write(self, p, rect, text, size, weight=QFont.Weight.Medium, align=A.AlignLeft | A.AlignVCenter, color=WHITE, dark=90):
        font = QFont(FONT)
        font.setPixelSize(size)
        font.setWeight(weight)
        while QFontMetricsF(font).horizontalAdvance(text) > rect.width() and font.pixelSize() > 9:
            font.setPixelSize(font.pixelSize() - 1)
        p.setFont(font)
        if dark:
            p.setPen(QColor(10, 8, 50, dark))
            p.drawText(rect.translated(0, max(1, size / 28)), align | Qt.TextFlag.TextSingleLine, text)
        p.setPen(color)
        p.drawText(rect, align | Qt.TextFlag.TextSingleLine, text)

    def image(self, p, kind, day, rect):
        ratio = self.scale * self.devicePixelRatioF()
        picture = art.icon(kind, day, rect.width(), ratio, *(() if day else self.moon_look()))
        p.drawPixmap(rect, picture, QRectF(picture.rect()))

    def moon_look(self):
        """The moon's angle now, and whether the town is south of the equator, where it looks mirrored."""
        return moon.angle(datetime.now(timezone.utc)), bool(self.opt.place and self.opt.place["lat"] < 0)

    def glass(self, p, rect, radius, strength=38):
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.setBrush(art.down(rect, (0, QColor(255, 255, 255, strength + 22)), (0.5, QColor(255, 255, 255, strength - 14)),
                            (1, QColor(20, 20, 90, 40))))
        p.drawRoundedRect(rect, radius, radius)

    def paint_tile(self, p, i, day, low, high):
        rect, today = tile_rect(i), i == 0
        kind = forecast.kind(day["code"])
        if self.hover == i or (self.day == i and i):
            rect.translate(0, -7)
        art.shadow(p, rect, 18, 11, 120, 7)
        a, b = art.TILE[kind]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(art.mix(b, "#0a0838", 0.45))                    # the tile's thick lower edge
        p.drawRoundedRect(rect.translated(0, 4), 18, 18)
        p.setBrush(art.down(rect, (0, a), (1, b)))
        p.drawRoundedRect(rect, 18, 18)
        p.save()
        p.setClipPath(art.rounded(rect, 18))
        p.fillRect(rect, art.ball(rect.left() + 18, rect.top(), rect.width() * 1.1, (0, QColor(255, 255, 255, 88)), (1, QColor(255, 255, 255, 0))))
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 235 if self.day == i else 95), 2 if self.day == i else 1))
        p.drawRoundedRect(rect.adjusted(.7, .7, -.7, -.7), 17.5, 17.5)

        x, y, w = rect.left(), rect.top(), rect.width()
        name = "Today" if today else datetime.strptime(day["date"], "%Y-%m-%d").strftime("%a")
        self.write(p, QRectF(x + 6, y + 7, w - 12, 22), name, 18 if today else 16, QFont.Weight.Bold, A.AlignCenter)
        size = 74 if today else 66
        self.image(p, kind, True, QRectF(x + (w - size) / 2, y + 27, size, size))
        top = y + size + 27
        rain = day["rain"]
        self.write(p, QRectF(x + 4, top - 1, w - 8, 15), "%d%% %s" % (rain, "snow" if kind == "snow" else "rain") if rain else "", 12,
                   QFont.Weight.DemiBold, A.AlignCenter, QColor("#e2f8ff"))
        # low on the left, high on the right, over a bar showing where the day sits in the week
        self.write(p, QRectF(x + 11, top + 16, w / 2 - 11, 24), self.degrees(day["low"]), 17, QFont.Weight.Medium, color=QColor(255, 255, 255, 225))
        self.write(p, QRectF(x + w / 2, top + 14, w / 2 - 9, 26), self.degrees(day["high"]), 22 if today else 20, QFont.Weight.Bold,
                   A.AlignRight | A.AlignVCenter)
        bar = QRectF(x + 11, rect.bottom() - 17, w - 22, 7)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(10, 8, 60, 105))
        p.drawRoundedRect(bar, 3.5, 3.5)
        spread = max(high - low, 1)
        start = bar.left() + bar.width() * (day["low"] - low) / spread
        end = bar.left() + bar.width() * (day["high"] - low) / spread
        length = max(end - start, 8)
        part = QRectF(min(start, bar.right() - length), bar.top(), length, bar.height())
        g = QLinearGradient(part.topLeft(), part.topRight())
        for step in range(5):
            g.setColorAt(step / 4, art.heat(day["low"] + (day["high"] - day["low"]) * step / 4))
        p.setBrush(g)
        p.drawRoundedRect(part, 3.5, 3.5)

    def paint_top(self, p, days):
        """The big reading and the six small facts, for today or for the day that was clicked."""
        day, now, today = days[self.day], self.data["now"], self.day == 0
        date = datetime.strptime(day["date"], "%Y-%m-%d")
        self.write(p, QRectF(58, 62, 500, 30), self.opt.place["name"], 24, QFont.Weight.Bold)
        self.write(p, QRectF(58, 90, 480, 20), date.strftime("%A, %B ") + str(date.day), 15)
        self.write(p, QRectF(54, 108, 250, 112), self.degrees(now["temp"] if today else day["high"]), 108, QFont.Weight.Light, dark=110)
        self.write(p, QRectF(58, 214, 250, 30), forecast.words(now["code"] if today else day["code"], now["day"] if today else True), 23, QFont.Weight.DemiBold)
        percent = lambda v: "–" if v is None else "%d%%" % round(v)
        chips = ([("High / Low", "%s / %s" % (self.degrees(day["high"]), self.degrees(day["low"]))),
                  ("Feels like", "–" if now["feels"] is None else self.degrees(now["feels"]))] if today else
                 [("Low", self.degrees(day["low"])), ("UV index", "–" if day["uv"] is None else "%d" % round(day["uv"]))])
        chips += [("Chance of snow" if forecast.kind(day["code"]) == "snow" else "Chance of rain", percent(day["rain"])),
                  ("Wind", self.speed(now["wind"] if today else day["wind"])),
                  ("Sunrise", clock(day["sunrise"])), ("Sunset", clock(day["sunset"]))]
        for i, (name, value) in enumerate(chips):
            rect = QRectF(306 + (i % 2) * 129, 108 + (i // 2) * 44, 122, 39)
            self.glass(p, rect, 13)
            self.write(p, QRectF(rect.left() + 11, rect.top() + 3, 102, 15), name, 11, QFont.Weight.Medium)
            self.write(p, QRectF(rect.left() + 11, rect.top() + 16, 102, 21), value, 17, QFont.Weight.Bold)
        self.paint_moon(p, day["date"], QRectF(306, 240, 251, 43))

    def paint_moon(self, p, date, rect):
        look = moon.on(date, self.data["offset"], datetime.now(timezone.utc))
        self.glass(p, rect, 13)
        art.draw_moon(p, rect.left() + 25, rect.center().y(), 14, look["angle"], self.moon_look()[1])
        self.write(p, QRectF(rect.left() + 52, rect.top() + 4, 192, 15), "Moon %d%% lit · %s" % (round(look["lit"] * 100), look["next"]), 11, QFont.Weight.Medium)
        self.write(p, QRectF(rect.left() + 52, rect.top() + 18, 192, 21), look["name"], 17, QFont.Weight.Bold)

    def paint_alert(self, p, items):
        first = items[0]
        rect = ALERT.translated(0, -3 if self.hover == "alert" else 0)
        a, b = art.WARNING[first["level"]]
        art.shadow(p, rect, 19, 9, 130, 5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(art.mix(b, "#0a0838", 0.45))
        p.drawRoundedRect(rect.translated(0, 3), 19, 19)
        p.setBrush(art.down(rect, (0, a), (1, b)))
        p.setPen(QPen(QColor(255, 255, 255, 170), 1.2))
        p.drawRoundedRect(rect, 19, 19)
        art.draw_warning(p, rect.left() + 25, rect.center().y(), 9)
        more = " · +%d more" % (len(items) - 1) if len(items) > 1 else ""
        when = (self.until(first["until"]) if first["until"] else "") + more
        self.write(p, QRectF(rect.left() + 46, rect.top(), 240, 38), first["event"], 17, QFont.Weight.Bold)
        self.write(p, QRectF(rect.left() + 292, rect.top(), 150, 38), when.removeprefix(" · "), 13, QFont.Weight.DemiBold, A.AlignRight | A.AlignVCenter)
        self.write(p, QRectF(rect.right() - 25, rect.top() - 1, 14, 38), "›", 20, QFont.Weight.Bold, A.AlignCenter)

    def status(self):
        if not self.data:
            return "Could not reach the weather service. Trying again soon." if self.failed else "Getting your forecast…"
        when = datetime.fromtimestamp(self.fetched)
        late = time.time() - self.fetched > 2 * 60 * 60
        text = when.strftime("%a ").lstrip() * late + when.strftime("%I:%M %p").lstrip("0")
        blind = self.watched() and time.time() - self.alerts_at > ALERT_OLD and time.time() - self.started > 60
        return ("Offline · last updated " if self.failed else "Updated ") + text + " · could not check for warnings" * blind

    def paint_layers(self):
        """Everything that stands still, as two images: behind and in front of the moving parts."""
        ratio, days = self.devicePixelRatioF(), self.days()
        self.day = self.day if self.day < len(days) else 0
        kind, light = self.shown()
        key = (self.width(), ratio, self.day, self.hover, self.fetched, self.failed, self.opt.fahrenheit, self.update_tip,
               str(self.opt.place), days[0]["date"] if days else "", self.status(), str(self.warned()))
        if key == self.layer_key:
            return
        self.layer_key, self.layers = key, []
        for front in (False, True):
            image = QPixmap(round(self.width() * ratio), round(self.height() * ratio))
            image.setDevicePixelRatio(ratio)
            image.fill(Qt.GlobalColor.transparent)
            p = QPainter(image)
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            p.scale(self.width() / W, self.height() / H)
            if not front:
                art.shadow(p, CARD, 34, 29, 135, 8)
                sky = QPixmap(image.size())             # painted square, then used as a brush, for smooth round corners
                sky.setDevicePixelRatio(ratio)
                s = QPainter(sky)
                s.setRenderHint(QPainter.RenderHint.Antialiasing)
                s.scale(self.width() / W, self.height() / H)
                art.scene(s, CARD, kind, light)
                s.end()
                p.save()
                p.resetTransform()
                q = art.rounded(CARD, 34)
                zoom = self.width() / W * ratio
                p.scale(1 / ratio, 1 / ratio)
                sky.setDevicePixelRatio(1)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(sky))
                p.drawPath(QTransform.fromScale(zoom, zoom).map(q))
                p.restore()
            else:
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(art.down(CARD, (0, QColor(255, 255, 255, 190)), (0.4, QColor(255, 255, 255, 60)), (1, QColor(255, 255, 255, 35))), 1.6))
                p.drawRoundedRect(CARD.adjusted(.8, .8, -.8, -.8), 33.2, 33.2)
                self.paint_front(p, days)
            p.end()
            self.layers.append(image)

    def paint_front(self, p, days):
        if days:
            self.paint_top(p, days)
            low, high = min(d["low"] for d in days), max(d["high"] for d in days)
            for i, day in enumerate(days):
                self.paint_tile(p, i, day, low, high)
            self.write(p, QRectF(58, 243, 240, 18), self.status(), 12, color=QColor(255, 255, 255, 235))
        elif not self.opt.place:
            self.write(p, QRectF(60, 130, 460, 50), "Welcome to Tux Weather", 36, QFont.Weight.Bold)
            self.write(p, QRectF(60, 182, 460, 28), "Choose your town to see the next 7 days.", 19)
            rect = FIND.translated(0, -3 if self.hover == "find" else 0)
            art.shadow(p, rect, 25, 10, 120, 6)
            p.setBrush(art.down(rect, (0, "#f58a1c"), (1, "#d8325f")))
            p.setPen(QPen(QColor(255, 255, 255, 150), 1.2))
            p.drawRoundedRect(rect, 25, 25)
            self.write(p, rect, "Choose your town", 19, QFont.Weight.Bold, A.AlignCenter)
        else:
            self.write(p, QRectF(60, 130, 460, 50), self.opt.place["name"], 36, QFont.Weight.Bold)
            self.write(p, QRectF(60, 182, 480, 28), "Getting your forecast…" if self.busy and not self.failed else self.status(), 18)
        if self.warned():
            self.paint_alert(p, self.warned())
        # the gear
        self.glass(p, GEAR, 15, 80 if self.hover == "gear" else 36)
        p.save()
        p.translate(GEAR.center())
        p.setPen(QPen(WHITE, 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for i in range(8):
            p.drawLine(QPointF(0, -6), QPointF(0, -7.6))
            p.rotate(45)
        p.setPen(QPen(WHITE, 2.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(0, 0), 4.6, 4.6)
        p.restore()
        if self.update_tip:
            art.shadow(p, BANNER, 17, 8, 110, 4)
            p.setPen(QPen(QColor(255, 255, 255, 170), 1))
            p.setBrush(art.down(BANNER, (0, "#7b4be0"), (1, "#4a2bb0")))
            p.drawRoundedRect(BANNER, 17, 17)
            self.write(p, QRectF(BANNER.left() + 15, BANNER.top(), 190, 34), "Version %s is out" % self.update_tip, 14, QFont.Weight.DemiBold)
            button = self.download_rect()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ffffff"))
            p.drawRoundedRect(button, 12, 12)
            self.write(p, button, update_now.label(), 13, QFont.Weight.Bold, A.AlignCenter, QColor("#4a2bb0"), 0)
            self.write(p, self.close_rect(), "✕", 14, QFont.Weight.Bold, A.AlignCenter)

    @staticmethod
    def download_rect():
        return QRectF(BANNER.right() - 128, BANNER.top() + 5, 90, 24)

    @staticmethod
    def close_rect():
        return QRectF(BANNER.right() - 34, BANNER.top() + 3, 28, 28)

    def paintEvent(self, event):
        self.paint_layers()
        kind, light = self.shown()
        if self.opt.motion and hasattr(self, "mover"):      # slow drifting needs fewer pictures a second than rain
            pace = 66 if kind in ("rain", "snow", "storm") else 125
            if self.mover.interval() != pace:
                self.mover.setInterval(pace)
        t = time.monotonic() - self.began if self.opt.motion else 0
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(0, 0, self.layers[0])
        p.scale(self.width() / W, self.height() / H)
        p.save()
        p.setClipPath(art.rounded(CARD.adjusted(2, 2, -2, -2), 32))
        self.motion.draw(p, CARD, kind, light, t)
        p.restore()
        size = 216                      # the big picture rises out of the top of the card
        self.image(p, kind, light, QRectF(552, 26 + 3 * math.sin(t * .8), size, size))
        p.resetTransform()
        p.drawPixmap(0, 0, self.layers[1])

    # --- mouse ---

    def spot(self, pos):
        x, y = pos.x() * W / self.width(), pos.y() * H / self.height()
        point = QPointF(x, y)
        if self.update_tip:
            if self.download_rect().contains(point):
                return "download"
            if self.close_rect().contains(point):
                return "dismiss"
        if self.warned() and ALERT.adjusted(0, -3, 0, 3).contains(point):
            return "alert"
        if GEAR.adjusted(-4, -4, 4, 4).contains(point):
            return "gear"
        if not self.opt.place:
            return "find" if FIND.contains(point) else None
        return next((i for i in range(len(self.days())) if tile_rect(i).adjusted(0, -7, 0, 4).contains(point)), None)

    def set_hover(self, spot):
        if spot != self.hover:
            self.hover = spot
            self.setCursor(Qt.CursorShape.ArrowCursor if spot is None else Qt.CursorShape.PointingHandCursor)
            self.update()

    def mousePressEvent(self, event):
        self.stay()
        if event.button() == Qt.MouseButton.LeftButton:
            self.press, self.moved = event.globalPosition().toPoint(), False
            self.grab_at = self.press - self.pos()

    def mouseMoveEvent(self, event):
        place = event.globalPosition().toPoint()
        if self.press is None or not event.buttons() & Qt.MouseButton.LeftButton:
            self.set_hover(self.spot(event.position()))
            return
        if self.moved or (place - self.press).manhattanLength() >= QApplication.startDragDistance():
            self.moved = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.move(place - self.grab_at)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.press is None:
            return
        self.press = None
        self.stay()
        if self.moved:
            self.hover = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.remember()
            self.update()
            return
        spot = self.spot(event.position())
        if spot == "gear":
            self.menu(event.globalPosition().toPoint())
        elif spot == "alert":
            self.show_alerts()
        elif spot == "find":
            self.choose_place()
        elif spot == "download":
            self.download()
            self.dismiss_update()
        elif spot == "dismiss":
            self.dismiss_update()
        elif spot is not None:
            self.select(0 if spot == self.day else spot)

    def leaveEvent(self, event):
        self.set_hover(None)

    def contextMenuEvent(self, event):
        self.menu(event.globalPos())

    def select(self, day):
        """Show one day large. It goes back to today by itself after half a minute."""
        self.day = day
        self.back.start() if day else self.back.stop()
        self.update()

    # --- where it sits ---

    def resize_card(self, screen=None):
        """The chosen size, or smaller where the screen is too narrow for it, such as one turned on its side."""
        self.scale = min(self.opt.size, screen.geometry().width() / W) if screen else self.opt.size
        self.setFixedSize(round(W * self.scale), round(H * self.scale))

    def fit(self, screen):
        """Take the right size for this screen, staying centered on the same point."""
        center = self.geometry().center()
        before = self.size()
        self.resize_card(screen)
        if self.size() != before:
            x, area = center.x() - self.width() // 2, screen.geometry()
            if self.scale < self.opt.size:      # it fills the width, so line it up with the screen
                x = area.left()
            self.move(x, center.y() - self.height() // 2)

    def remember(self):
        screen = QApplication.screenAt(self.geometry().center()) or self.screen()
        if screen:
            self.fit(screen)
            offset = self.pos() - screen.geometry().topLeft()
            self.opt.screen, self.opt.spot = screen.name(), [offset.x(), offset.y()]
            self.opt.save()

    def put_back(self):
        """Return to the remembered screen, or the main one if that screen is not connected."""
        screens = {s.name(): s for s in QApplication.screens()}
        screen = screens.get(self.opt.screen) or QApplication.primaryScreen()
        if not screen:
            return
        self.resize_card(screen)
        area, spot = screen.geometry(), self.opt.spot
        if not spot:
            self.move(area.center() - self.rect().center())
            return
        # part of it may hang over an edge, as long as enough is left to grab
        x = max(120 - self.width(), min(spot[0], area.width() - 120))
        y = max(-round(40 * self.scale), min(spot[1], area.height() - 120))
        self.move(area.topLeft() + QPoint(x, y))

    def hide_panel_entry(self):
        tool = shutil.which("wmctrl")
        if tool and QApplication.platformName() == "xcb":
            try:
                subprocess.run([tool, "-ir", hex(int(self.winId())), "-b", "add,skip_taskbar,skip_pager"], timeout=2, capture_output=True)
            except (OSError, subprocess.SubprocessError):
                pass

    # --- menu ---

    def menu(self, at):
        menu = QMenu(self)
        newer = self.updates.known()
        if newer:
            menu.addAction(("Update to version %s…" if update_now.can_install() else "Download version %s…") % newer, self.download)
            menu.addSeparator()
        menu.addAction("Choose town…", self.choose_place)
        menu.addAction("Refresh now", self.refresh).setEnabled(bool(self.opt.place) and not self.busy)
        menu.addSeparator()

        def group(where, choices, current, action):
            together = QActionGroup(menu)
            for name, value in choices:
                item = where.addAction(name)
                item.setCheckable(True)
                item.setChecked(value == current)
                together.addAction(item)
                item.triggered.connect(lambda _, value=value: action(value))
        group(menu.addMenu("Temperature"), (("Fahrenheit (°F, mph)", True), ("Celsius (°C, km/h)", False)), self.opt.fahrenheit, self.set_units)
        group(menu.addMenu("Size"), SIZES, self.opt.size, self.set_size)

        def switch(where, name, on, action):
            item = where.addAction(name)
            item.setCheckable(True)
            item.setChecked(on)
            item.toggled.connect(action)
        switch(menu, "Hide until I point at its icon", self.opt.hide, lambda on: QTimer.singleShot(0, lambda: self.set_hide(on)))
        times = menu.addMenu("Stay visible for")
        times.setEnabled(self.opt.hide)
        choices = [(n, "%d seconds" % n) for n in sorted({3, SECONDS, 10, 15, 30, self.opt.seconds})]
        group(times, [(name + " (standard)" * (n == SECONDS), n) for n, name in choices], self.opt.seconds, self.set_seconds)
        times.addAction("Other…", self.ask_seconds)
        menu.addSeparator()
        covered = not self.opt.place or alerts.covers(self.opt.place)
        switch(menu, "Severe weather warnings" + ("" if covered else " (US only)"), self.opt.warnings and covered, self.set_warnings)
        menu.actions()[-1].setEnabled(covered)
        switch(menu, "Moving scenery", self.opt.motion, self.set_motion)
        switch(menu, "Start when I log in", login_on(), self.change_login)
        news = menu.addMenu("New versions")
        news.addAction("Check now", lambda: self.updates.look(True))
        switch(news, "Check once a day", self.updates.on, self.updates.set_on)
        menu.addSeparator()
        menu.addAction("User guide", self.show_guide)
        menu.addAction("About Tux Weather", self.show_about)
        menu.addAction("Weather data by Open-Meteo.com", lambda: QDesktopServices.openUrl(QUrl("https://open-meteo.com/")))
        menu.addAction("Close Tux Weather", QApplication.quit)
        menu.exec(at)
        menu.deleteLater()
        self.stay()

    def set_units(self, fahrenheit):
        self.opt.fahrenheit = fahrenheit
        self.opt.save()
        self.update()

    def set_size(self, size):
        center = self.geometry().center()
        self.opt.size = size
        self.resize_card()
        self.move(center - self.rect().center())
        self.remember()
        self.update()

    def set_motion(self, on):
        self.opt.motion = on
        self.opt.save()
        self.mover.start() if on else self.mover.stop()
        self.update()

    def set_warnings(self, on):
        self.opt.warnings = on
        self.opt.save()
        self.forget_alerts()
        self.tick()

    def change_login(self, on):
        try:
            set_login(on)
        except OSError as err:
            QMessageBox.warning(None, "Tux Weather", "That could not be changed.\n\n%s" % err)

    def choose_place(self):
        if self.dialog is None:
            self.dialog = PlaceDialog()
            self.dialog.chosen.connect(self.set_place)
        self.open_window(self.dialog)
        self.dialog.box.setFocus()
        self.dialog.box.selectAll()

    def set_place(self, place):
        self.opt.place, self.data, self.fetched, self.failed, self.day = place, None, 0, False, 0
        self.opt.save()
        self.forget_alerts()
        self.refresh()
        self.tick()

    # --- the guide and the About window ---

    def show_guide(self):
        """Open the guide that came with the program, or the one on the project page if that does not work."""
        file = next((f for f in (HERE / GUIDE, HERE / "docs" / GUIDE) if f.is_file()), None)
        if not file or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(file))):
            QDesktopServices.openUrl(QUrl(GUIDE_ONLINE))

    def show_about(self):
        if self.about_dialog is None:
            self.about_dialog = about.About(VERSION, app_icon(), FONT)
            self.about_dialog.guide.connect(self.show_guide)
            self.about_dialog.check.connect(lambda: self.updates.look(True))
        self.open_window(self.about_dialog)

    # --- new versions ---

    def download(self):
        """Install the new version, or open its page where that can't be done from here (Windows)."""
        if update_now.can_install():
            QTimer.singleShot(0, lambda: update_now.run(None, VERSION, self.close_for_update))
        else:
            QDesktopServices.openUrl(QUrl(DOWNLOAD_PAGE))

    def close_for_update(self):
        QTimer.singleShot(0, QApplication.quit)
        return True

    def dismiss_update(self):
        self.updates.skip(self.update_tip)      # shown once for each version; the menu still offers it
        self.update_tip = ""
        self.update()

    def show_update(self, version, asked, worked):
        if not asked:
            self.update_tip = version
            self.update()
            return
        box = QMessageBox(QMessageBox.Icon.Information, "Tux Weather", "")
        self.lift(box)
        if not worked:
            box.setText("Could not check for a new version. Please try again later.")
        elif version:
            box.setText("Version %s is out. You have %s." % (version, VERSION))
            box.addButton(update_now.label(), QMessageBox.ButtonRole.AcceptRole).clicked.connect(self.download)
            box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        else:
            box.setText("You have the newest version, %s." % VERSION)
        box.exec()


def app_icon(size=256, warning=False):
    image = QPixmap(size, size)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 256, size / 256)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(art.down(QRectF(8, 8, 240, 240), (0, "#1c62cf"), (.55, "#4aa3ec"), (1, "#ffb894")))
    p.drawRoundedRect(QRectF(8, 8, 240, 240), 56, 56)
    p.translate(18, 18)
    p.scale(2.2, 2.2)
    art.draw_icon(p, "partly")
    if warning:
        p.setBrush(QColor("#c0183c"))
        p.drawEllipse(QPointF(74, 74), 27, 27)
        art.draw_warning(p, 74, 72, 13)
    p.end()
    return image


def install():
    """Copy the program to the user's own folder and add it to the applications menu."""
    global HERE
    target = DATA / "tux-weather"
    target.mkdir(parents=True, exist_ok=True)
    guide = HERE / "docs" / GUIDE
    if guide.is_file():
        shutil.copy2(guide, target / GUIDE)
    for name in ("tux_weather.py", "about.py", "alerts.py", "art.py", "forecast.py", "moon.py", "panel.py", "update_now.py", "updates.py"):
        if HERE != target:
            shutil.copy2(HERE / name, target / name)
    HERE = target
    icons, menu = DATA / "icons/hicolor/256x256/apps", DATA / "applications"
    icons.mkdir(parents=True, exist_ok=True)
    menu.mkdir(parents=True, exist_ok=True)
    app_icon().save(str(icons / "tux-weather.png"))
    (menu / "tux-weather.desktop").write_text(desktop_entry())
    print("Installed. Look for Tux Weather in the applications menu.")


def sample(kind="mixed", day=True):
    """Made-up weather for pictures and tests."""
    codes = {"mixed": (2, 0, 61, 95, 73, 3, 45)}.get(kind) or [
        {"clear": 0, "partly": 2, "cloudy": 3, "fog": 45, "rain": 63, "snow": 73, "storm": 95}[kind]] * 7
    start = datetime.now(timezone.utc)
    days = []
    for i, code in enumerate(codes):
        date = (start + timedelta(days=i)).strftime("%Y-%m-%d")
        days.append({"date": date, "code": code, "high": (21, 27, 17, 14, 1, 8, 12)[i], "low": (11, 15, 9, 6, -7, -2, 3)[i],
                     "rain": (10, 0, 80, 90, 70, 20, 5)[i], "wind": 18.0, "uv": 4.2, "sunrise": date + "T08:01", "sunset": date + "T17:06"})
    cold = 22 if kind == "snow" else 0
    for item in days:
        item.update(high=item["high"] - cold, low=item["low"] - cold)
    return {"offset": 0, "days": days, "now": {"temp": 18.4 - cold, "feels": 17.0 - cold, "humidity": 60, "code": codes[0], "wind": 14.0, "day": day}}


def sample_alerts():
    text = ("Heavy snow expected. Total accumulations of 8 to 12 inches. Winds could gust as high as 45 mph.\n\n"
            "This is made-up text for pictures and tests.")
    return [{"id": "1", "event": "Winter Storm Warning", "level": "Severe", "until": time.time() + 9 * 3600, "headline": "Winter Storm Warning for Sample County",
             "text": text, "advice": "If you must travel, keep a flashlight, food, and water in your vehicle.", "from": "Sample Office"},
            {"id": "2", "event": "Flood Watch", "level": "Severe", "until": time.time() + 30 * 3600, "headline": "", "text": text, "advice": "", "from": "Sample Office"}]


def call_name(folder):
    """Where a second start of the program finds the first: a file on Linux, a pipe name on Windows."""
    return str(folder / "show.sock") if os.name == "posix" else "tux-weather-" + hashlib.sha256(str(folder).encode()).hexdigest()[:16]


def call_running(folder):
    """Ask the copy that is already running to show itself."""
    call = QLocalSocket()
    call.connectToServer(call_name(folder))
    return call.waitForConnected(1000)


def answer_calls(widget, folder):
    server = QLocalServer(widget)
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    QLocalServer.removeServer(call_name(folder))        # left behind after a crash

    def called():
        server.nextPendingConnection().deleteLater()
        widget.reveal()
    server.newConnection.connect(called)
    if not server.listen(call_name(folder)):
        print("Opening it a second time will not show it: %s" % server.errorString(), file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    if not WINDOWS:         # there, the installer does this
        parser.add_argument("--install", action="store_true", help="add Tux Weather to your applications menu")
    parser.add_argument("--preview", metavar="PNG", help="save a picture using made-up weather")
    parser.add_argument("--kind", default="mixed", choices=["mixed", *art.SKY], help="weather for --preview")
    parser.add_argument("--night", action="store_true", help="night for --preview")
    parser.add_argument("--warning", action="store_true", help="made-up severe weather warnings for --preview")
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Tux Weather")
    app.setDesktopFileName("tux-weather")
    app.setQuitOnLastWindowClosed(False)
    app.setQuitLockEnabled(False)       # or it would end when the panel icon goes away while the widget is hidden
    app.setWindowIcon(QIcon(app_icon()))
    if not WINDOWS and args.install:
        install()
        return 0
    if args.preview:
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            widget = Weather(Path(folder), still=True)
            widget.opt.place, widget.data, widget.fetched = {"name": "Sample Town", "lat": 0, "lon": 0}, sample(args.kind, not args.night), time.time()
            widget.alerts = sample_alerts() if args.warning else []
            widget.began -= 20
            return 0 if widget.grab().save(args.preview) else 1
    if WINDOWS:
        windows.trust_certificates()
    folder = CONFIG / "tux-weather"
    folder.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(folder / "running.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        call_running(folder)
        print("Tux Weather is already running.", file=sys.stderr)
        return 0
    widget = Weather(folder)
    answer_calls(widget, folder)
    widget.start()
    if WINDOWS:
        windows.OnDesktop(widget)
    widget.updates.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
