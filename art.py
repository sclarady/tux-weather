"""The colors, skies and rounded 3D weather pictures. Everything is drawn here, so there are no image files."""
import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient

SKY = {     # top, middle, bottom, then the hills from far to near
    "clear": ("#0f5fd6", "#2f9df0", "#ffc67a", "#4fae8a", "#2c8a78", "#176468"),
    "partly": ("#1c62cf", "#4aa3ec", "#ffb894", "#5a9fb0", "#357f94", "#1f5f7c"),
    "cloudy": ("#3a4fa8", "#6d7dcb", "#e39cc0", "#7a78bd", "#5559a3", "#383f82"),
    "fog": ("#47709f", "#7f9cc0", "#f0c7a8", "#8f9fc0", "#6c80a8", "#4b6190"),
    "rain": ("#173f86", "#2676ab", "#58c4b4", "#3a93a0", "#21708c", "#134f72"),
    "snow": ("#3563c4", "#6c98e4", "#e9c6ee", "#e6eeff", "#bccff5", "#8aa5de"),
    "storm": ("#1e1452", "#57298f", "#dd5f86", "#5a3a92", "#402772", "#291852"),
}
NIGHT = ("#0b0f42", "#38227f", "#c04c8e", "#4a2f86", "#2f1f66", "#1b1346")
WARNING = {"Extreme": ("#e0218a", "#8a0f5e"), "Severe": ("#ee3b3b", "#a3123f"), "Moderate": ("#f07a1a", "#b8401f")}
TILE = {
    "clear": ("#f58a1c", "#d8325f"), "partly": ("#2f8fee", "#6a4fdc"), "cloudy": ("#7a80d8", "#5146a4"),
    "fog": ("#4f97ad", "#466091"), "rain": ("#1c9dc4", "#1f49b4"), "snow": ("#5c9bf0", "#7a5fd6"),
    "storm": ("#9340d8", "#38197f"),
}
HEAT = ((-15, "#b9a5ff"), (-5, "#7fb0ff"), (5, "#56dcf5"), (14, "#74eba0"), (22, "#ffe25a"), (29, "#ffa23d"), (36, "#ff5a4d"))


def mix(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor(*(round(x + (y - x) * t) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])))


def alpha(color, a):
    color = QColor(color)
    color.setAlpha(a)
    return color


def heat(celsius):
    """Violet for bitter cold through green to red for very hot."""
    if celsius <= HEAT[0][0]:
        return QColor(HEAT[0][1])
    for (t0, c0), (t1, c1) in zip(HEAT, HEAT[1:]):
        if celsius <= t1:
            return mix(c0, c1, (celsius - t0) / (t1 - t0))
    return QColor(HEAT[-1][1])


def sky(kind, day):
    if day:
        return [QColor(c) for c in SKY[kind]]
    if kind in ("clear", "partly"):
        return [QColor(c) for c in NIGHT]
    return [mix(a, b, 0.62) for a, b in zip(SKY[kind], NIGHT)]


def down(rect, *stops):
    g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    for at, color in stops:
        g.setColorAt(at, QColor(color))
    return g


def ball(x, y, r, *stops, fx=None, fy=None):
    g = QRadialGradient(QPointF(x, y), r, QPointF(x if fx is None else fx, y if fy is None else fy))
    for at, color in stops:
        g.setColorAt(at, QColor(color))
    return g


def rounded(rect, r):
    path = QPainterPath()
    path.addRoundedRect(rect, r, r)
    return path


def shadow(p, rect, radius, spread, strength, drop):
    """A soft shadow, built from many faint rounded rectangles."""
    p.setPen(Qt.PenStyle.NoPen)
    steps = 24
    for i in range(steps):
        grow = spread * (1 - i / steps) ** 2        # crowded near the shape, so it fades out softly
        p.setBrush(QColor(8, 6, 40, max(1, round(strength / steps))))
        p.drawRoundedRect(rect.adjusted(-grow, -grow + drop, grow, grow + drop), radius + grow, radius + grow)


def hill(rect, base, height, phase, waves):
    path = QPainterPath(QPointF(rect.left(), rect.bottom()))
    for i in range(61):
        t = i / 60
        y = base - height * (0.5 + 0.34 * math.sin(phase + t * waves) + 0.16 * math.sin(phase * 2.3 + t * waves * 2.1))
        path.lineTo(rect.left() + rect.width() * t, y)
    path.lineTo(rect.right(), rect.bottom())
    path.closeSubpath()
    return path


def scene(p, rect, kind, day):
    """The sky, with a glow near the ground and three layers of hills fading into the distance."""
    top, middle, bottom, *hills = sky(kind, day)
    p.setPen(Qt.PenStyle.NoPen)
    p.fillRect(rect, down(rect, (0, top), (0.42, middle), (0.78, bottom), (1, bottom)))
    x, y = rect.right() - 110, rect.top() + 95
    light = "#fff3c0" if day else "#d9c8ff"
    p.fillRect(rect, ball(x, y, 330, (0, alpha(light, 150 if kind in ("clear", "partly") else 80)), (1, alpha(light, 0))))
    for color, base, height, phase, waves in ((hills[0], 0.62, 70, 0.6, 7.0), (hills[1], 0.70, 58, 2.9, 5.4),
                                              (hills[2], 0.84, 52, 4.6, 6.2)):
        path = hill(rect, rect.top() + rect.height() * base, height, phase, waves)
        box = path.boundingRect()
        p.setBrush(down(box, (0, mix(color, "#ffffff", 0.22)), (0.35, color), (1, mix(color, "#0a0a3a", 0.3))))
        p.drawPath(path)
    # darker at the left, so white writing stays readable on pale skies
    g = QLinearGradient(rect.topLeft(), QPointF(rect.left() + rect.width() * 0.75, rect.top()))
    g.setColorAt(0, QColor(8, 14, 70, 105))
    g.setColorAt(1, QColor(8, 14, 70, 0))
    p.fillRect(rect, g)


# --- the pictures, each drawn in a 100 x 100 square ---

def _sun(p, x, y, r):
    p.setBrush(ball(x, y, r * 1.8, (0, QColor(255, 214, 90, 190)), (0.5, QColor(255, 180, 60, 80)), (1, QColor(255, 170, 50, 0))))
    p.drawEllipse(QPointF(x, y), r * 1.8, r * 1.8)
    for i in range(12):
        p.save()
        p.translate(x, y)
        p.rotate(i * 30)
        length = r * (0.38 if i % 2 else 0.54)
        ray = QRectF(-r * 0.09, -r * 1.24 - length, r * 0.18, length)
        p.setBrush(down(ray, (0, "#ffd84a"), (1, "#ff9a1f")))
        p.drawRoundedRect(ray, r * 0.09, r * 0.09)
        p.restore()
    p.setBrush(ball(x, y, r, (0, "#fffbd0"), (0.35, "#ffe05a"), (0.78, "#ffae1c"), (1, "#f2700f"), fx=x - r * .38, fy=y - r * .42))
    p.drawEllipse(QPointF(x, y), r, r)
    p.setBrush(ball(x - r * .35, y - r * .48, r * .5, (0, QColor(255, 255, 255, 210)), (1, QColor(255, 255, 255, 0))))
    p.drawEllipse(QPointF(x - r * .35, y - r * .48), r * .5, r * .36)


def draw_moon(p, x, y, r, phase=180, south=False):
    """The moon as it looks at this angle from the sun. South of the equator it is lit from the other side."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(ball(x, y, r * 1.9, (0, QColor(214, 200, 255, 150)), (1, QColor(190, 170, 255, 0))))
    p.drawEllipse(QPointF(x, y), r * 1.9, r * 1.9)
    p.setBrush(ball(x, y, r, (0, "#ffffff"), (0.45, "#f3ebff"), (0.82, "#c3b3f0"), (1, "#8b78cf"), fx=x - r * .4, fy=y - r * .4))
    p.drawEllipse(QPointF(x, y), r, r)
    for dx, dy, s in ((.3, -.25, .2), (-.18, .32, .26), (.42, .34, .13), (-.38, -.2, .12)):
        cx, cy = x + dx * r, y + dy * r
        p.setBrush(ball(cx, cy, s * r, (0, "#b7a6e6"), (0.75, "#c6b8ee"), (1, "#efe8ff"), fy=cy - s * r * .4))
        p.drawEllipse(QPointF(cx, cy), s * r, s * r)
    side = -1 if (phase % 360 < 180) != south else 1        # the side in the dark
    dark, edge, bulge = QPainterPath(), r * 1.01, math.cos(math.radians(phase))
    points = [(math.cos(a), math.sin(a)) for a in (math.radians(i * 4.5 - 90) for i in range(41))]
    dark.moveTo(x, y - edge)
    for c, s in points:
        dark.lineTo(x + side * c * edge, y + s * edge)
    for c, s in reversed(points):
        dark.lineTo(x - side * bulge * c * edge, y + s * edge)
    dark.closeSubpath()
    p.setBrush(QColor(30, 20, 84, 222))
    p.drawPath(dark)


def _cloud(p, x, y, s, light="#ffffff", dark="#a9bdf0"):
    """A puffy cloud: each puff is a shaded ball, brightest at its top left."""
    puffs = ((-27, 6, 17), (27, 7, 16), (-10, -8, 21), (13, -3, 19), (-14, 9, 15), (2, 8, 16), (15, 10, 14))
    shape = QPainterPath()
    shape.setFillRule(Qt.FillRule.WindingFill)
    for dx, dy, r in puffs:
        shape.addEllipse(QPointF(x + dx * s, y + dy * s), r * s, r * s)
    shape.addRoundedRect(QRectF(x - 38 * s, y + 3 * s, 76 * s, 21 * s), 10 * s, 10 * s)
    shape = shape.simplified()
    for i in range(6):
        p.setBrush(QColor(12, 10, 60, 10))
        p.drawPath(shape.translated(0, (2 + i * 1.3) * s))
    box = shape.boundingRect()
    p.setBrush(down(box, (0, light), (0.45, mix(light, dark, 0.22)), (1, dark)))
    p.drawPath(shape)
    p.save()
    p.setClipPath(shape, Qt.ClipOperation.IntersectClip)
    for dx, dy, r in puffs[:4]:
        cx, cy, r = x + dx * s, y + dy * s, r * s
        p.setBrush(ball(cx, cy, r, (0, alpha("#ffffff", 235)), (0.55, alpha(light, 120)), (1, alpha(light, 0)),
                        fx=cx - r * .3, fy=cy - r * .42))
        p.drawEllipse(QPointF(cx, cy), r, r)
    p.setBrush(down(QRectF(box.left(), box.bottom() - 15 * s, box.width(), 15 * s), (0, alpha(dark, 0)), (1, alpha(mix(dark, "#2a2f86", .35), 150))))
    p.drawRect(QRectF(box.left(), box.bottom() - 15 * s, box.width(), 15 * s))
    p.restore()


def _drop(p, x, y, r):
    path = QPainterPath(QPointF(x, y - r * 1.8))
    path.cubicTo(x + r * .35, y - r * 1.1, x + r, y - r * .6, x + r, y)
    path.arcTo(QRectF(x - r, y - r, 2 * r, 2 * r), 0, -180)
    path.cubicTo(x - r, y - r * .6, x - r * .35, y - r * 1.1, x, y - r * 1.8)
    p.setBrush(ball(x, y - r * .2, r * 1.9, (0, "#d6fbff"), (0.4, "#4fd0ff"), (1, "#1267e0"), fx=x - r * .4, fy=y - r * .3))
    p.drawPath(path)
    p.setBrush(QColor(255, 255, 255, 200))
    p.drawEllipse(QPointF(x - r * .38, y - r * .05), r * .2, r * .34)


def _flake(p, x, y, r):
    for color, width, shift in ((QColor(40, 60, 150, 110), .34, r * .16), (QColor("#ffffff"), .26, 0)):
        p.setPen(QPen(color, r * width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for i in range(6):
            p.save()
            p.translate(x, y + shift)
            p.rotate(i * 60)
            p.drawLine(QPointF(0, 0), QPointF(0, -r))
            p.drawLine(QPointF(0, -r * .58), QPointF(r * .28, -r * .86))
            p.drawLine(QPointF(0, -r * .58), QPointF(-r * .28, -r * .86))
            p.restore()
    p.setPen(Qt.PenStyle.NoPen)


def _bolt(p, x, y, s):
    points = ((6, -22), (-12, 5), (-1, 5), (-7, 25), (14, -4), (3, -4), (12, -22))
    path = QPainterPath(QPointF(x + points[0][0] * s, y + points[0][1] * s))
    for dx, dy in points[1:]:
        path.lineTo(x + dx * s, y + dy * s)
    path.closeSubpath()
    p.setBrush(ball(x, y, 26 * s, (0, QColor(255, 220, 90, 150)), (1, QColor(255, 200, 60, 0))))
    p.drawEllipse(QPointF(x, y), 26 * s, 26 * s)
    p.setBrush(QColor("#c4570b"))
    p.drawPath(path.translated(1.8 * s, 1.8 * s))
    p.setBrush(down(path.boundingRect(), (0, "#fffbc4"), (0.45, "#ffd935"), (1, "#ff9414")))
    p.drawPath(path)


def draw_warning(p, x, y, r, color="#ffd935"):
    """A rounded warning triangle with an exclamation mark."""
    path = QPainterPath(QPointF(x, y - r))
    path.lineTo(x + r * 1.08, y + r * .84)
    path.lineTo(x - r * 1.08, y + r * .84)
    path.closeSubpath()
    p.setPen(QPen(QColor(color), r * .3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QColor(color))
    p.drawPath(path)
    p.setPen(QPen(QColor("#4a1030"), r * .26, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(x, y - r * .4), QPointF(x, y + r * .2))
    p.drawPoint(QPointF(x, y + r * .62))
    p.setPen(Qt.PenStyle.NoPen)


def draw_icon(p, kind, day=True, phase=180, south=False):
    p.setPen(Qt.PenStyle.NoPen)
    body = _sun if day else lambda *a: draw_moon(*a, phase, south)
    if kind == "clear":
        body(p, 50, 50, 26)
    elif kind == "partly":
        body(p, 62, 37, 20)
        _cloud(p, 43, 63, 0.92)
    elif kind == "cloudy":
        _cloud(p, 62, 39, 0.72, "#cfd6fb", "#7f8bd0")
        _cloud(p, 44, 60, 0.96)
    elif kind == "fog":
        _cloud(p, 50, 38, 0.92, "#ffffff", "#a8b8dc")
        for y, x0, x1, a in ((69, 12, 78, 245), (80, 24, 90, 215), (91, 16, 70, 180)):
            bar = QRectF(x0, y, x1 - x0, 6.5)
            p.setBrush(QColor(20, 30, 90, 60))
            p.drawRoundedRect(bar.translated(0, 2), 3.2, 3.2)
            p.setBrush(down(bar, (0, QColor(255, 255, 255, a)), (1, QColor(190, 208, 240, a))))
            p.drawRoundedRect(bar, 3.2, 3.2)
    elif kind == "rain":
        for x, y in ((28, 82), (49, 91), (70, 82)):
            _drop(p, x, y, 5.6)
        _cloud(p, 50, 41, 0.98, "#eef4ff", "#6f8fd6")
    elif kind == "snow":
        for x, y, r in ((27, 82, 9), (50, 89, 9.5), (73, 82, 9)):
            _flake(p, x, y, r)
        _cloud(p, 50, 40, 0.98, "#ffffff", "#9fb6ee")
    elif kind == "storm":
        _drop(p, 25, 83, 4.8)
        _drop(p, 77, 83, 4.8)
        _cloud(p, 50, 38, 0.98, "#cdbdf5", "#5b479f")
        _bolt(p, 51, 73, 0.95)


_icons = {}


def icon(kind, day, size, ratio, phase=180, south=False):
    """The picture as an image `size` wide, drawn sharply for this screen and kept for next time."""
    phase = 180 if day else max(25, min(335, round(phase / 5) * 5))     # always at least a sliver of moon
    key = (kind, day, round(size * ratio), phase, south)
    if key not in _icons:
        if len(_icons) > 60:
            _icons.clear()
        image = QPixmap(key[2], key[2])
        image.fill(Qt.GlobalColor.transparent)
        p = QPainter(image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(key[2] / 100, key[2] / 100)
        draw_icon(p, kind, day, phase, south)
        p.end()
        _icons[key] = image
    return _icons[key]


class Motion:
    """Drifting clouds, twinkling stars, and falling rain or snow."""

    def __init__(self):
        rng = random.Random(7)
        self.bits = [(rng.random(), rng.random(), rng.random()) for _ in range(90)]

    def draw(self, p, rect, kind, day, t):
        p.setPen(Qt.PenStyle.NoPen)
        w, h = rect.width(), rect.height()
        if not day and kind in ("clear", "partly"):
            for x, y, z in self.bits[:55]:
                p.setBrush(QColor(255, 255, 255, round(110 + 110 * math.sin(t * (0.6 + z * 1.6) + z * 40))))
                p.drawEllipse(QPointF(rect.left() + x * w, rect.top() + y * h * .5), .7 + z * 1.1, .7 + z * 1.1)
        if kind != "clear":
            for i, (x, y, z) in enumerate(self.bits[60:64]):
                span = w + 260
                cx = rect.left() - 130 + (x * .3 + i * .25) * span + t * (3 + z * 4)
                cx = rect.left() - 130 + (cx - rect.left() + 130) % span
                p.setBrush(QColor(255, 255, 255, 34 if day else 20))
                cy, s = rect.top() + 40 + y * 90, .8 + z * .6
                path = QPainterPath()
                path.setFillRule(Qt.FillRule.WindingFill)
                for dx, dy, r in ((-45, 8, 20), (-15, -6, 30), (22, 0, 25), (50, 10, 17)):
                    path.addEllipse(QPointF(cx + dx * s, cy + dy * s), r * s, r * s * .8)
                p.drawPath(path)
        if kind in ("rain", "storm"):
            for x, y, z in self.bits[:70]:
                fall = (y + t * (.55 + z * .45)) % 1
                px, py, size = rect.left() + (x * 1.1 - fall * .06) * w, rect.top() + fall * h, 9 + z * 11
                p.setPen(QPen(QColor(205, 240, 255, round(60 + z * 100)), 1 + z, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(px, py), QPointF(px - size * .16, py + size))
            p.setPen(Qt.PenStyle.NoPen)
        if kind == "snow":
            for x, y, z in self.bits:
                fall = (y + t * (.05 + z * .07)) % 1
                px = rect.left() + x * w + math.sin(t * (.5 + z) + z * 30) * 9
                p.setBrush(QColor(255, 255, 255, round(120 + z * 120)))
                p.drawEllipse(QPointF(px, rect.top() + fall * h), 1.1 + z * 2.2, 1.1 + z * 2.2)
