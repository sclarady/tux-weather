"""Severe weather warnings from the US National Weather Service (free, no account).

It covers the United States and its territories only. For a town anywhere else, nothing is asked.
Only the rounded position of the chosen town is sent.
"""
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime

ACTIVE = "https://api.weather.gov/alerts/active"
COVERED = ("United States", "Puerto Rico", "Guam", "U.S. Virgin Islands", "American Samoa", "Northern Mariana Islands")
RANK = {"Extreme": 0, "Severe": 1, "Moderate": 2}


def covers(place):
    area = place.get("area") if place else None
    return isinstance(area, str) and area.split(", ")[-1] in COVERED


def _time(text):
    try:
        return datetime.fromisoformat(text).timestamp()
    except (TypeError, ValueError):
        return None


def read_alerts(data):
    """The warnings and watches that matter, worst first. ValueError if the answer makes no sense."""
    features = data.get("features") if isinstance(data, dict) else None
    if not isinstance(features, list):
        raise ValueError("unexpected answer from the warning service")
    found = {}
    for feature in features:
        item = feature.get("properties") if isinstance(feature, dict) else None
        if not isinstance(item, dict) or not isinstance(item.get("event"), str):
            continue
        event, level = item["event"], item.get("severity")
        if item.get("status") != "Actual" or item.get("messageType") == "Cancel":       # tests and drills
            continue
        if level not in ("Extreme", "Severe") and not event.endswith("Warning"):        # advisories and statements
            continue
        text = lambda key: item[key].strip() if isinstance(item.get(key), str) else ""
        alert = {"id": str(item.get("id") or feature.get("id") or event), "event": event, "level": level if level in RANK else "Moderate",
                 "until": _time(item.get("ends")) or _time(item.get("expires")),
                 "headline": text("headline"), "text": text("description"), "advice": text("instruction"), "from": text("senderName")}
        found.setdefault((event, alert["until"]), alert)        # neighboring areas can repeat the same one
    return sorted(found.values(), key=lambda a: (RANK[a["level"]], not a["event"].endswith("Warning"), a["until"] or 0))


def current(alerts, now=None):
    """Leaves out the ones that have run out, for when there is no connection to learn it from."""
    now = now or time.time()
    return [a for a in alerts if a["until"] is None or a["until"] > now]


def fetch(place):
    where = "%s,%s" % (round(place["lat"], 2), round(place["lon"], 2))
    request = urllib.request.Request(ACTIVE + "?" + urllib.parse.urlencode({"point": where}, safe=","),
                                     headers={"User-Agent": "TuxWeather", "Accept": "application/geo+json"})
    with urllib.request.urlopen(request, timeout=20) as reply:
        return read_alerts(json.loads(reply.read(4 * 1024 * 1024)))
