"""The About window: what this is, which version, who made it, and where the weather comes from."""
from PyQt6.QtCore import QRectF, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QPainter, QPen
from PyQt6.QtWidgets import QDialog, QGridLayout, QLabel, QPushButton, QVBoxLayout

import art

PROJECT = "https://github.com/sclarady/tux-weather"
COFFEE = "https://ko-fi.com/sclarady"
LINK = "style='color:#ffe08a; text-decoration:none; font-weight:bold'"
TEXT = f"""
<p>A colorful 7-day forecast for your desktop.</p>
<p>Weather data by <a {LINK} href='https://open-meteo.com/'>Open-Meteo.com</a>, used under
<a {LINK} href='https://creativecommons.org/licenses/by/4.0/'>CC BY 4.0</a>.<br>
US warnings by the <a {LINK} href='https://www.weather.gov/'>National Weather Service</a>.</p>
<p>Copyright © 2026 Shawn M. Clarady. Free software under the
<a {LINK} href='https://www.gnu.org/licenses/gpl-3.0.html'>GNU GPL, version 3</a>. It comes with no warranty.</p>
"""
BUTTON = """QPushButton { color: white; font-weight: bold; padding: 9px 12px; border-radius: 13px; border: 1px solid rgba(255,255,255,110);
  background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 %s, stop:1 %s); }
QPushButton:hover { border: 2px solid white; padding: 8px 11px; }
QPushButton:focus { border: 2px solid #ffe08a; padding: 8px 11px; }
QPushButton:pressed { background: %s; }"""
SKY = 178           # height of the picture at the top


class About(QDialog):
    guide = pyqtSignal()
    check = pyqtSignal()

    def __init__(self, version, icon, font):
        super().__init__()
        self.setWindowTitle("About Tux Weather")
        self.setFont(QFont(font))
        self.version, self.icon, self.family = version, icon, font
        self.text = QLabel(TEXT, wordWrap=True, openExternalLinks=True)
        self.text.setStyleSheet("color: white; background: transparent; font-size: 14px")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, SKY + 14, 28, 24)
        layout.setSpacing(16)
        layout.addWidget(self.text)
        grid = QGridLayout()
        grid.setSpacing(10)
        layout.addLayout(grid)
        go = lambda address: lambda: QDesktopServices.openUrl(QUrl(address))
        self.buttons = {}
        for i, (name, top, bottom, action) in enumerate((
                ("User guide", "#2fb5c4", "#1a56b8", self.guide.emit), ("Check for a new version", "#8f5bea", "#5a2bb0", self.check.emit),
                ("Project page", "#5a8df0", "#4a3fc0", go(PROJECT)), ("Buy me a coffee", "#f58a1c", "#d8325f", go(COFFEE)))):
            button = QPushButton(name, autoDefault=False)
            button.setStyleSheet(BUTTON % (top, bottom, bottom))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _, action=action: action())
            grid.addWidget(button, i // 2, i % 2)
            self.buttons[name] = button
        close = QPushButton("Close", default=True)
        close.setStyleSheet(BUTTON % ("rgba(255,255,255,60)", "rgba(255,255,255,25)", "rgba(255,255,255,80)"))
        close.clicked.connect(self.accept)
        self.buttons["Close"] = close
        layout.addWidget(close)
        self.setFixedWidth(480)
        layout.activate()
        self.setFixedHeight(layout.totalHeightForWidth(480))
        close.setFocus()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        whole, sky = QRectF(self.rect()), QRectF(0, 0, self.width(), SKY)
        p.fillRect(whole, art.down(whole, (0, "#4b35b4"), (1, "#25145f")))
        p.save()
        p.setClipRect(sky)
        art.scene(p, sky, "partly", True)
        p.restore()
        p.setPen(QPen(QColor(255, 255, 255, 90), 1))
        p.drawLine(sky.bottomLeft(), sky.bottomRight())
        p.drawPixmap(QRectF(26, 29, 120, 120), self.icon, QRectF(self.icon.rect()))
        font = QFont(self.family)
        for y, height, size, weight, words in ((44, 50, 38, QFont.Weight.Bold, "Tux Weather"), (94, 30, 19, QFont.Weight.DemiBold, "Version " + self.version)):
            font.setPixelSize(size)
            font.setWeight(weight)
            p.setFont(font)
            for drop, color in ((2, QColor(10, 8, 50, 110)), (0, QColor("white"))):
                p.setPen(color)
                p.drawText(QRectF(164, y + drop, 300, height), Qt.AlignmentFlag.AlignVCenter, words)
