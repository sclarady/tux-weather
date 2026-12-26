"""Tests for the forecast and the widget. Nothing here goes online."""
import copy
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication

import art
import forecast
import tux_weather as tw

app = QApplication.instance() or QApplication(sys.argv)
TOWN = {"name": "Testville", "area": "Ohio", "lat": 40.123456, "lon": -83.987654}


def answer():
    dates = ["2026-12-%d" % d for d in range(25, 32)]
    return {"utc_offset_seconds": -18000,
            "current": {"temperature_2m": -0.4, "apparent_temperature": -4, "relative_humidity_2m": 80, "weather_code": 2, "wind_speed_10m": 10, "is_day": 0},
            "daily": {"time": dates, "weather_code": [51, 61, 3, 3, 0, 71, 95], "temperature_2m_max": [5.0] * 7, "temperature_2m_min": [-2.0] * 7,
                      "precipitation_probability_max": [None] + [40] * 6, "wind_speed_10m_max": [20] * 7, "uv_index_max": [1.0] * 7,
                      "sunrise": [d + "T08:01" for d in dates], "sunset": [d + "T17:06" for d in dates]}}


class ForecastTest(unittest.TestCase):
    def test_reads_answer(self):
        data = forecast.read_forecast(answer())
        self.assertEqual(len(data["days"]), 7)
        self.assertIsNone(data["days"][0]["rain"])

    def test_bad_answers(self):
        broken = answer()
        broken["daily"]["temperature_2m_max"][3] = None
        for bad in ({}, [], None, {"current": {}, "daily": {}}, broken):
            with self.assertRaises(ValueError):
                forecast.read_forecast(bad)

    def test_every_code_has_a_picture(self):
        for code in list(forecast.WORDS) + [12345]:
            self.assertIn(forecast.kind(code), art.SKY)
            self.assertIn(forecast.kind(code), art.TILE)

    def test_old_days_drop_off_in_the_towns_own_time(self):
        data = forecast.read_forecast(answer())
        early = datetime(2026, 12, 27, 3, 0, tzinfo=timezone.utc)       # still the 26th in the town
        self.assertEqual(forecast.upcoming(data, early)[0]["date"], "2026-12-26")
        self.assertEqual(forecast.upcoming(data, datetime(2027, 2, 1, tzinfo=timezone.utc)), [])

    def test_position_is_rounded_before_sending(self):
        with mock.patch.object(forecast, "_get", return_value=answer()) as get:
            forecast.fetch(TOWN)
        self.assertEqual((get.call_args[0][1]["latitude"], get.call_args[0][1]["longitude"]), (40.12, -83.99))

    def test_state_comes_first(self):
        found = {"results": [{"name": "Springfield", "admin1": s, "country": "United States", "latitude": 1, "longitude": 2} for s in ("Missouri", "Ohio")] + [{"name": "x"}]}
        for text in ("Springfield, OH", "springfield, ohio"):
            with mock.patch.object(forecast, "_get", return_value=found):
                self.assertTrue(forecast.search(text)[0]["area"].startswith("Ohio"))
        self.assertEqual(forecast.read_places({}), [])


class WidgetTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def make(self, town=True):
        w = tw.Weather(self.folder, still=True)
        if town:
            w.opt.place = dict(TOWN)
            w.receive(w.turn, tw.sample())
        self.addCleanup(w.deleteLater)
        w.show()
        w.grab()
        return w

    def mouse(self, w, kind, pos, down=True):
        local = QPointF(pos)
        w.event(QMouseEvent(kind, local, QPointF(w.mapToGlobal(pos)), Qt.MouseButton.LeftButton,
                            Qt.MouseButton.LeftButton if down else Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))

    def click(self, w, rect):
        at = (rect.center() * w.scale).toPoint()
        self.mouse(w, QEvent.Type.MouseButtonPress, at)
        self.mouse(w, QEvent.Type.MouseButtonRelease, at, False)

    def test_click_a_day_and_back_at_every_size(self):
        w = self.make()
        for _, size in tw.SIZES:
            w.set_size(size)
            self.click(w, tw.tile_rect(3))
            self.assertEqual(w.day, 3)
            w.grab()
            self.click(w, tw.tile_rect(3))
            self.assertEqual(w.day, 0)

    def test_drag_moves_is_remembered_and_is_not_a_click(self):
        w = self.make()
        w.set_size(0.7)             # the pretend screen is only 800 wide
        w.move(50, 60)
        at = (tw.tile_rect(2).center() * w.scale).toPoint()
        self.mouse(w, QEvent.Type.MouseButtonPress, at)
        self.mouse(w, QEvent.Type.MouseMove, at + QPoint(70, 30))
        self.mouse(w, QEvent.Type.MouseButtonRelease, at, False)
        self.assertEqual(w.pos(), QPoint(120, 90))
        self.assertEqual(w.day, 0)
        again = self.make()
        again.put_back()
        self.assertEqual(again.pos(), QPoint(120, 90))

    def test_shrinks_on_a_narrow_screen_and_grows_back(self):
        w = self.make()
        def screen(width):
            return mock.Mock(geometry=lambda: tw.QRectF(1000, 0, width, 1400).toRect())
        w.move(900, 300)
        w.fit(screen(700))
        self.assertEqual((w.width(), w.x()), (700, 1000))
        w.fit(screen(1920))
        self.assertEqual((w.width(), w.opt.size), (tw.W, 1.0))

    def test_missing_screen_or_silly_spot_stays_reachable(self):
        w = self.make()
        w.opt.screen, w.opt.spot = "GONE-1", [99999, -99999]
        w.put_back()
        self.assertTrue(app.primaryScreen().geometry().intersects(w.geometry()))

    def test_saved_forecast_shows_at_once_but_not_for_another_town(self):
        self.make().opt.save()
        self.assertIsNotNone(tw.Weather(self.folder, still=True).data)
        settings = tw.read_json(self.folder / "settings.json")
        settings["place"]["name"] = "Elsewhere"
        tw.write_json(self.folder / "settings.json", settings)
        self.assertIsNone(tw.Weather(self.folder, still=True).data)

    def test_offline_keeps_the_last_forecast(self):
        w = self.make()
        w.receive(w.turn, None)
        self.assertIsNotNone(w.data)
        self.assertIn("Offline", w.status())
        w.grab()

    def test_late_answer_for_the_old_town_is_ignored(self):
        w = self.make()
        old, w.turn, w.data = w.turn, w.turn + 1, None
        w.receive(old, tw.sample())
        self.assertIsNone(w.data)

    def test_units(self):
        w = self.make()
        self.assertEqual((w.degrees(0), w.degrees(-40), w.speed(100)), ("32°", "-40°", "62 mph"))
        w.set_units(False)
        self.assertEqual((w.degrees(-0.4), w.speed(100), w.speed(None)), ("0°", "100 km/h", "–"))

    def test_missing_facts_damaged_files_and_no_town_still_draw(self):
        w = self.make()
        data = copy.deepcopy(w.data)
        data["now"].update(feels=None, wind=None)
        for day in data["days"]:
            day.update(rain=None, wind=None, uv=None, sunrise="", sunset="")
        w.receive(w.turn, data)
        for day in range(7):
            w.select(day)
            w.grab()
        for junk in ("[]", "nope", '{"size": "x", "spot": ["a", 1], "place": {"name": 4}}'):
            (self.folder / "settings.json").write_text(junk)
            (self.folder / "last.json").write_text(junk)
            fresh = self.make(town=False)
            self.assertIsNone(fresh.opt.place)
            self.assertEqual(fresh.spot(tw.FIND.center()), "find")

    def test_new_version_note(self):
        w = self.make()
        w.show_update("9.9", False, True)
        w.grab()
        with mock.patch.object(tw.QDesktopServices, "openUrl") as opened:
            self.click(w, w.close_rect())
            self.assertFalse(opened.called)
            w.show_update("9.9", False, True)
            self.click(w, w.download_rect())
            self.assertTrue(opened.called)
        self.assertEqual((w.update_tip, w.updates.state["skip"]), ("", "9.9"))


if __name__ == "__main__":
    unittest.main()
