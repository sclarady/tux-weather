"""The phase of the moon, worked out from the date. Nothing goes online for it.

The angle between the moon and the sun is followed with the main terms of the usual series (Meeus,
Astronomical Algorithms, chapter 47). It is right to about a quarter of an hour.
"""
import math
from datetime import datetime, timedelta, timezone

NAMES = ("New moon", "Waxing crescent", "First quarter", "Waxing gibbous", "Full moon", "Waning gibbous", "Last quarter", "Waning crescent")
MONTH = 29.530588


def angle(when):
    """How far the moon is ahead of the sun, 0 to 360 degrees: 0 is new, 90 first quarter, 180 full."""
    t = (when - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).total_seconds() / 86400 / 36525
    d = 297.8501921 + 445267.1114034 * t        # mean distance from the sun
    s = 357.5291092 + 35999.0502909 * t         # the sun's place in its own orbit
    m = 134.9633964 + 477198.8675055 * t        # the moon's
    f = 93.2720950 + 483202.0175233 * t         # the moon's distance from its node
    for size, a, b, c, e in ((6.289, 0, 0, 1, 0), (-2.100, 0, 1, 0, 0), (1.274, 2, 0, -1, 0), (0.658, 2, 0, 0, 0), (0.214, 0, 0, 2, 0),
                             (-0.114, 0, 0, 0, 2), (0.059, 2, 0, -2, 0), (0.057, 2, -1, -1, 0), (0.053, 2, 0, 1, 0), (0.046, 2, -1, 0, 0),
                             (0.041, 0, -1, 1, 0), (-0.035, 1, 0, 0, 0), (-0.030, 0, 1, 1, 0)):
        d += size * math.sin(math.radians(a * (297.8501921 + 445267.1114034 * t) + b * s + c * m + e * f))
    return d % 360


def lit(degrees):
    """The part of the moon that is lit, 0 to 1."""
    return (1 - math.cos(math.radians(degrees))) / 2


def following(when, target):
    """The next moment the moon reaches this angle."""
    for _ in range(6):                          # each step lands closer, as the moon's speed varies only a little
        ahead = (target - angle(when)) % 360
        if _ and ahead > 180:
            ahead -= 360
        when += timedelta(days=ahead / 360 * MONTH)
    return when


def on(date, offset, now=None):
    """The moon on a day ("2026-12-26") at a place this many seconds ahead of UTC.

    Gives its angle now, or at 9 in the evening on another day, its name, and the next full or new moon.
    The four main phases last a moment, so the whole day on which one happens gets its name.
    """
    zone = timezone(timedelta(seconds=offset))
    start = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=zone)
    end = start + timedelta(days=1)
    when = now if now and start <= now < end else start + timedelta(hours=21)
    degrees, first, last = angle(when), angle(start), angle(end)
    turn = (last - first) % 360
    name = next((NAMES[i * 2] for i in range(4) if (i * 90 - first) % 360 < turn), NAMES[int(degrees // 90) * 2 + 1])
    moment, coming = min((following(end, target), text) for target, text in ((0, "New moon"), (180, "Full moon")))
    moment = moment.astimezone(zone)
    return {"angle": degrees, "name": name, "lit": lit(degrees), "next": "%s %s" % (coming, moment.strftime("%b ") + str(moment.day))}
