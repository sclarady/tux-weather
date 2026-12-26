"""The icon in the panel or taskbar that brings a hidden Tux Weather back when the mouse points at it.

Most desktops never tell a program that the mouse is over its icon. So there are two kinds of icon:
the ordinary one, and on KDE Plasma a small applet (packaging/plasmoid) that reports to this program over D-Bus.
While the applet is there, the ordinary icon stays away.
"""
import json
import time

from PyQt6.QtCore import QEvent, QObject, QTimer, pyqtClassInfo, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QSystemTrayIcon

try:
    from PyQt6.QtDBus import QDBusConnection
except ImportError:                             # not on Windows
    QDBusConnection = None

NAME = "io.github.sclarady.TuxWeather"
APPLET_ASKS = 3         # seconds between the applet's questions, as set in its main.qml


def over(tray):
    """Is the mouse on this icon? Works where the system says where the icon is, such as Windows and X11 trays."""
    place = tray.geometry()
    return place.isValid() and place.contains(QCursor.pos())


class Tray(QSystemTrayIcon):
    pointed = pyqtSignal()

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip:         # X11 trays send this when the mouse rests on the icon
            self.pointed.emit()
            return True
        return super().event(event)


@pyqtClassInfo("D-Bus Interface", NAME)
class Applet(QObject):
    """What the KDE applet can call."""
    pointed = pyqtSignal()
    clicked = pyqtSignal()

    def __init__(self, parent):
        super().__init__(parent)
        self.seen, self.state = None, {"hide": False, "warning": ""}

    @property
    def there(self):
        return self.seen is not None and time.monotonic() - self.seen < APPLET_ASKS * 4

    @pyqtSlot(result=str)
    def State(self):
        self.seen = time.monotonic()
        return json.dumps(self.state)

    @pyqtSlot()
    def Point(self):
        self.pointed.emit()

    @pyqtSlot()
    def Click(self):
        self.clicked.emit()


class Panel(QObject):
    pointed = pyqtSignal()      # the mouse came onto the icon
    clicked = pyqtSignal()
    asked_menu = pyqtSignal()   # a right click

    def __init__(self, parent=None):
        super().__init__(parent)
        self.on, self.inside, self.icon = False, False, None
        self.tray, self.applet = Tray(self), Applet(self)
        self.tray.setToolTip("Tux Weather")
        self.tray.pointed.connect(self.pointed)
        self.applet.pointed.connect(self.pointed)
        self.applet.clicked.connect(self.clicked)
        self.tray.activated.connect(self.activated)
        self.watch = QTimer(self, interval=150, timeout=self.look)
        self.choose = QTimer(self, interval=2000, timeout=self.pick)

    def connect_applet(self):
        if QDBusConnection:
            bus = QDBusConnection.sessionBus()
            if bus.isConnected() and bus.registerObject("/", self.applet, QDBusConnection.RegisterOption.ExportAllSlots):
                bus.registerService(NAME)

    def activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Context:
            self.asked_menu.emit()
        else:
            self.clicked.emit()

    def set_on(self, on, wait=0):
        """Show an icon or not. At the start, wait a little so the applet can speak up first."""
        self.on = self.applet.state["hide"] = on
        if on:
            self.watch.start()
            self.choose.start()
            QTimer.singleShot(wait, self.pick)
        else:
            self.watch.stop()
            self.choose.stop()
            self.tray.hide()

    def pick(self):
        wanted = self.on and not self.applet.there
        if self.tray.isVisible() != wanted:
            self.tray.setVisible(wanted)

    def look(self):
        inside = self.tray.isVisible() and over(self.tray)
        if inside and not self.inside:
            self.pointed.emit()
        self.inside = inside

    def warn(self, text, icon):
        """Mark the icon while there is a warning."""
        self.applet.state["warning"] = text
        self.tray.setIcon(icon)
        self.tray.setToolTip("Tux Weather" + (": " + text if text else ""))

    def reachable(self):
        return self.applet.there or QSystemTrayIcon.isSystemTrayAvailable()
