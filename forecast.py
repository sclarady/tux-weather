"""Gets the weather from Open-Meteo (free, no account) and turns it into plain values.

Only the rounded position of the chosen town, or the words typed into the town search, are sent.
Temperatures are kept in Celsius and speeds in km/h. The widget converts them for display.
"""
import json
import math
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

FORECAST = "https://api.open-meteo.com/v1/forecast"
SEARCH = "https://geocoding-api.open-meteo.com/v1/search"
CURRENT = ("temperature_2m", "apparent_temperature", "relative_humidity_2m", "weather_code", "wind_speed_10m", "is_day")
DAILY = ("weather_code", "temperature_2m_max", "temperature_2m_min", "precipitation_probability_max",
         "wind_speed_10m_max", "uv_index_max", "sunrise", "sunset")

WORDS = {
    0: "Clear sky", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Freezing fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle", 56: "Freezing drizzle", 57: "Freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light showers", 81: "Showers", 82: "Heavy showers", 85: "Snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Storm with hail", 97: "Heavy storm", 99: "Storm with hail",
}

STATES = dict(pair.split(" ", 1) for pair in (
    "AL Alabama,AK Alaska,AZ Arizona,AR Arkansas,CA California,CO Colorado,CT Connecticut,DE Delaware,"
    "FL Florida,GA Georgia,HI Hawaii,ID Idaho,IL Illinois,IN Indiana,IA Iowa,KS Kansas,"
    "KY Kentucky,LA Louisiana,ME Maine,MD Maryland,MA Massachusetts,MI Michigan,MN Minnesota,MS Mississippi,"
    "MO Missouri,MT Montana,NE Nebraska,NV Nevada,NH New Hampshire,NJ New Jersey,NM New Mexico,NY New York,"
    "NC North Carolina,ND North Dakota,OH Ohio,OK Oklahoma,OR Oregon,PA Pennsylvania,RI Rhode Island,SC South Carolina,"
    "SD South Dakota,TN Tennessee,TX Texas,UT Utah,VT Vermont,VA Virginia,WA Washington,WV West Virginia,"
    "WI Wisconsin,WY Wyoming"
).split(","))


def kind(code):
    """Which picture and colors a weather code gets."""
    if code in (0, 1):
        return "clear"
    if code == 2:
        return "partly"
    if code in (45, 48):
        return "fog"
    if 51 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow"
    if code >= 95:
        return "storm"
    return "cloudy"


def words(code, day=True):
    if code == 0 and day:
        return "Sunny"
    if code == 1 and day:
        return "Mostly sunny"
    return WORDS.get(code, "Cloudy")


def _get(url, values):
    request = urllib.request.Request(url + "?" + urllib.parse.urlencode(values, safe=","),
                                     headers={"User-Agent": "TuxWeather"})
    with urllib.request.urlopen(request, timeout=20) as reply:
        return json.loads(reply.read(1024 * 1024))


def _number(value):
    """A finite number, or None when the service left it out."""
    good = type(value) in (int, float) and math.isfinite(value)
    return value if good else None


def _required(value):
    if _number(value) is None:
        raise ValueError("a needed number is missing")
    return value


def read_forecast(data):
    """Turn the service's answer into plain values. ValueError if it makes no sense."""
    try:
        now, daily, days = data["current"], data["daily"], []
        for i, date in enumerate(daily["time"][:7]):
            datetime.strptime(date, "%Y-%m-%d")
            days.append({
                "date": date, "code": int(_required(daily["weather_code"][i])),
                "high": _required(daily["temperature_2m_max"][i]), "low": _required(daily["temperature_2m_min"][i]),
                "rain": _number(daily["precipitation_probability_max"][i]),
                "wind": _number(daily["wind_speed_10m_max"][i]), "uv": _number(daily["uv_index_max"][i]),
                "sunrise": str(daily["sunrise"][i]), "sunset": str(daily["sunset"][i]),
            })
        if not days:
            raise ValueError("no days")
        return {
            "offset": int(_required(data["utc_offset_seconds"])),
            "now": {"temp": _required(now["temperature_2m"]), "feels": _number(now["apparent_temperature"]),
                    "humidity": _number(now["relative_humidity_2m"]), "code": int(_required(now["weather_code"])),
                    "wind": _number(now["wind_speed_10m"]), "day": bool(now["is_day"])},
            "days": days,
        }
    except (KeyError, IndexError, TypeError, AttributeError) as err:
        raise ValueError("unexpected answer from the weather service") from err


def fetch(place):
    return read_forecast(_get(FORECAST, {
        "latitude": round(place["lat"], 2), "longitude": round(place["lon"], 2),
        "current": ",".join(CURRENT), "daily": ",".join(DAILY), "timezone": "auto", "forecast_days": 7}))


def read_places(data):
    places = []
    for item in (data.get("results") or []) if isinstance(data, dict) else []:
        try:
            area = [item[key] for key in ("admin1", "country") if item.get(key)]
            places.append({"name": str(item["name"]), "area": ", ".join(area),
                           "lat": float(item["latitude"]), "lon": float(item["longitude"])})
        except (KeyError, TypeError, ValueError):
            continue
    return places


def search(text):
    """Towns matching a name or ZIP code. "Springfield, Ohio" puts the Ohio ones first."""
    name, _, area = (part.strip() for part in text.partition(","))
    places = read_places(_get(SEARCH, {"name": name, "count": 50 if area else 12, "language": "en"}))
    wanted = STATES.get(area.upper(), area).lower()
    if wanted:
        places.sort(key=lambda p: wanted not in p["area"].lower())
    return places[:12]


def today(offset, now=None):
    """The date at the chosen town, which may not be the date here."""
    return ((now or datetime.now(timezone.utc)) + timedelta(seconds=offset)).strftime("%Y-%m-%d")


def upcoming(data, now=None):
    """The days from today on, so an old saved forecast never shows yesterday as today."""
    date = today(data["offset"], now)
    return [day for day in data["days"] if day["date"] >= date]
