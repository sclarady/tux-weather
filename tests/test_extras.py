"""Tests for the moon, the weather warnings, and hiding. Nothing here goes online."""
import json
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
from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtWidgets import QApplication

import alerts
import moon
import panel
import tux_weather as tw

app = QApplication.instance() or QApplication(sys.argv)
TOWN = {"name": "Testville", "area": "Ohio, United States", "lat": 40.123456, "lon": -83.987654}


def feature(event, severity, **more):
    item = {"id": event, "event": event, "severity": severity, "status": "Actual", "messageType": "Alert",
            "ends": None, "expires": "2099-01-01T00:00:00-05:00", "headline": "h", "description": "d", "instruction": None, "senderName": "NWS"}
    return {"id": "x", "properties": {**item, **more}}


class MoonTest(unittest.TestCase):
    def test_known_new_and_full_moons(self):
        for start, target, known in (((2000, 1, 1), 0, (2000, 1, 6, 18, 14)), ((2000, 1, 10), 180, (2000, 1, 21, 4, 40)),
                                     ((2024, 4, 1), 0, (2024, 4, 8, 18, 21)), ((2024, 10, 5), 180, (2024, 10, 17, 11, 26))):
            found = moon.following(datetime(*start, tzinfo=timezone.utc), target)
            self.assertLess(abs((found - datetime(*known, tzinfo=timezone.utc)).total_seconds()), 20 * 60)

    def test_each_main_phase_gets_one_day_a_month_in_the_towns_time(self):
        days = [moon.on("2026-12-%02d" % d, -18000)["name"] for d in range(2, 31)]
        for name in moon.NAMES[::2]:
            self.assertEqual(days.count(name), 1, name)
        self.assertEqual(moon.on("2026-12-23", -18000)["name"], "Full moon")       # already the 24th in London
        self.assertEqual(moon.on("2026-12-24", 0)["name"], "Full moon")
        self.assertEqual(moon.on("2026-12-26", -18000)["next"], "New moon Jan 7")


class AlertsTest(unittest.TestCase):
    def test_keeps_what_matters_worst_first(self):
        found = alerts.read_alerts({"features": [
            feature("Wind Advisory", "Moderate"), feature("Flood Watch", "Severe"), feature("Winter Storm Warning", "Severe"),
            feature("Freeze Warning", "Moderate"), feature("Tornado Warning", "Extreme"), feature("Tornado Warning", "Extreme", id="again"),
            feature("Test Warning", "Extreme", status="Test"), feature("Old Warning", "Severe", messageType="Cancel"),
            {"properties": None}, None, feature(None, "Severe")]})
        self.assertEqual([a["event"] for a in found], ["Tornado Warning", "Winter Storm Warning", "Flood Watch", "Freeze Warning"])

    def test_bad_answers_and_quiet_days(self):
        for bad in (None, [], {}, {"features": 3}):
            with self.assertRaises(ValueError):
                alerts.read_alerts(bad)
        self.assertEqual(alerts.read_alerts({"features": []}), [])

    def test_runs_out(self):
        found = alerts.read_alerts({"features": [feature("A Warning", "Severe", ends="2026-01-01T00:00:00-05:00"), feature("B Warning", "Severe", expires=None)]})
        self.assertEqual([a["event"] for a in alerts.current(found)], ["B Warning"])

    def test_us_only(self):
        self.assertTrue(alerts.covers(TOWN))
        for place in (None, {}, {"area": "Ontario, Canada"}, {"area": None}):
            self.assertFalse(alerts.covers(place))

    def test_position_is_rounded_before_sending(self):
        with mock.patch("urllib.request.urlopen") as opened:
            opened.return_value.__enter__.return_value.read.return_value = b'{"features": []}'
            alerts.fetch(TOWN)
        self.assertTrue(opened.call_args[0][0].full_url.endswith("?point=40.12,-83.99"))


class WidgetTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def make(self, **settings):
        tw.write_json(self.folder / "settings.json", {"place": TOWN, **settings})
        w = tw.Weather(self.folder, still=True)
        w.receive(w.turn, tw.sample())
        self.addCleanup(w.deleteLater)
        self.addCleanup(w.hide)
        w.appear()
        return w

    def click(self, w, rect):
        at = (rect.center() * w.scale).toPoint()
        for kind, held in ((QEvent.Type.MouseButtonPress, Qt.MouseButton.LeftButton), (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton)):
            w.event(QMouseEvent(kind, QPointF(at), QPointF(w.mapToGlobal(at)), Qt.MouseButton.LeftButton, held, Qt.KeyboardModifier.NoModifier))

    def test_settings_default_and_damaged(self):
        self.assertEqual((self.make().opt.hide, self.make().opt.seconds), (False, 6))
        for junk in ("x", 0, -5, 1.5, True, 9999, None):
            self.assertEqual(self.make(seconds=junk).opt.seconds, 6)

    def test_hides_after_the_chosen_time_and_comes_back(self):
        w = self.make(hide=True, seconds=9)
        self.assertTrue(w.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        w.time_up()
        self.assertFalse(w.isVisible())
        w.panel.pointed.emit()
        self.assertTrue(w.isVisible())
        self.assertEqual(w.linger.interval(), 9000)

    def test_a_click_starts_the_time_again(self):
        w = self.make(hide=True)
        w.linger.stop()
        self.click(w, tw.tile_rect(2))
        self.assertTrue(w.linger.isActive())
        self.assertEqual(w.linger.interval(), 6000)

    def test_stays_while_in_use(self):
        w = self.make(hide=True)
        w.press = QPoint(1, 1)
        w.time_up()
        self.assertTrue(w.isVisible())
        w.press = None
        w.choose_place()
        w.time_up()
        self.assertTrue(w.isVisible())
        w.dialog.close()
        w.time_up()
        self.assertFalse(w.isVisible())

    def test_never_hides_unless_asked_to(self):
        w = self.make()
        w.stay()
        w.reveal()
        w.time_up()
        self.assertTrue(w.isVisible())
        self.assertFalse(w.linger.isActive())

    def test_turning_it_on_and_off_keeps_its_place(self):
        w = self.make(size=0.7)
        w.move(50, 60)
        w.remember()
        with mock.patch.object(w, "explain"):
            w.set_hide(True)
            w.time_up()
            w.set_hide(False)
        self.assertTrue(w.isVisible())
        self.assertEqual(w.pos(), QPoint(50, 60))
        self.assertTrue(w.windowFlags() & Qt.WindowType.WindowStaysOnBottomHint)
        self.assertFalse(tw.Settings(self.folder).hide)

    def test_a_new_warning_shows_and_brings_it_out_once(self):
        w = self.make(hide=True)
        items = tw.sample_alerts()
        w.hide()
        w.receive_alerts(w.alert_turn, items)
        self.assertTrue(w.isVisible())
        w.grab()
        self.assertEqual(w.panel.applet.state["warning"], "Winter Storm Warning")
        w.hide()
        w.receive_alerts(w.alert_turn, items)
        self.assertFalse(w.isVisible())
        w.show()
        self.click(w, tw.ALERT)
        self.assertIn("flashlight", w.alert_dialog.text.toPlainText())
        self.assertTrue(w.alert_dialog.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)     # or the widget would cover it
        w.alert_dialog.close()
        w.forget_alerts()
        self.assertEqual((w.warned(), w.panel.applet.state["warning"]), ([], ""))

    def test_warning_text_is_not_read_as_a_page(self):
        w = self.make()
        w.receive_alerts(w.alert_turn, [{**tw.sample_alerts()[0], "text": "<img src=x> a < b"}])
        w.show_alerts()
        self.assertIn("<img src=x> a < b", w.alert_dialog.text.toPlainText())
        w.alert_dialog.close()

    def test_failed_and_late_warning_answers(self):
        w = self.make()
        w.receive_alerts(w.alert_turn, tw.sample_alerts())
        w.receive_alerts(w.alert_turn, None)
        self.assertEqual(len(w.warned()), 2)
        w.receive_alerts(w.alert_turn - 1, [])
        self.assertEqual(len(w.warned()), 2)
        w.started = w.alerts_at = time.time() - 3600
        self.assertIn("could not check for warnings", w.status())

    def test_nothing_is_asked_outside_the_us_or_when_off(self):
        w = self.make()
        with mock.patch.object(w, "refresh_alerts") as asked, mock.patch.object(w, "refresh"):
            w.opt.place = {**TOWN, "area": "Ontario, Canada"}
            w.tick()
            w.opt.place = TOWN
            w.opt.warnings = False
            w.tick()
            self.assertFalse(asked.called)
            w.opt.warnings = True
            w.tick()
            self.assertTrue(asked.called)

    def test_about_window(self):
        w = self.make(hide=True)
        w.show_about()
        box = w.about_dialog
        self.addCleanup(box.close)
        self.assertEqual(box.version, tw.VERSION)
        self.assertTrue(box.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        w.time_up()
        self.assertTrue(w.isVisible())          # it does not hide while this window is open
        box.grab()
        with mock.patch.object(w.updates, "look") as look, mock.patch.object(tw.QDesktopServices, "openUrl", return_value=True) as opened:
            for name in ("Check for a new version", "User guide", "Project page", "Buy me a coffee"):
                box.buttons[name].click()
        look.assert_called_once_with(True)
        self.assertEqual([c[0][0].toString().rsplit("/", 1)[1] for c in opened.call_args_list], [tw.GUIDE, "tux-weather", "sclarady"])
        box.buttons["Close"].click()
        self.assertFalse(box.isVisible())

    def test_guide_is_for_this_version(self):
        guide = Path(tw.__file__).parent / "docs" / tw.GUIDE
        self.assertIn(b"Tux Weather %s User Guide" % tw.VERSION.encode(), guide.read_bytes(), "run docs/guide/make.sh")

    def test_guide_opens_from_the_computer_or_else_online(self):
        w = self.make()
        with mock.patch.object(tw.QDesktopServices, "openUrl", side_effect=[True, False, True, True]) as opened:
            w.show_guide()
            self.assertTrue(Path(opened.call_args[0][0].toLocalFile()).is_file())
            w.show_guide()                      # nothing here opens PDF files
            self.assertEqual(opened.call_args[0][0].toString(), tw.GUIDE_ONLINE)
            with mock.patch.object(tw, "HERE", self.folder):
                w.show_guide()
            self.assertEqual(opened.call_args[0][0].toString(), tw.GUIDE_ONLINE)
        self.assertEqual(opened.call_count, 4)

    def test_opening_it_again_shows_it(self):
        w = self.make(hide=True)
        w.hide()
        tw.answer_calls(w, self.folder)
        self.assertTrue(tw.call_running(self.folder))
        end = time.time() + 3
        while not w.isVisible() and time.time() < end:
            app.processEvents()
        self.assertTrue(w.isVisible())


class PanelTest(unittest.TestCase):
    def test_mouse_coming_onto_the_icon_counts_once(self):
        p, seen = panel.Panel(), []
        p.pointed.connect(lambda: seen.append(1))
        with mock.patch.object(p.tray, "isVisible", return_value=True), mock.patch.object(p.tray, "geometry", return_value=QRect(10, 10, 20, 20)), \
                mock.patch.object(panel.QCursor, "pos") as pos:
            for x in (0, 15, 16, 0, 15):
                pos.return_value = QPoint(x, 15)
                p.look()
        self.assertEqual(len(seen), 2)

    def test_ordinary_icon_makes_way_for_the_applet(self):
        p = panel.Panel()
        p.set_on(True)
        p.pick()
        self.assertTrue(p.tray.isVisible())
        self.assertEqual(json.loads(p.applet.State()), {"hide": True, "warning": ""})
        p.pick()
        self.assertFalse(p.tray.isVisible())
        p.set_on(False)
        self.assertFalse(json.loads(p.applet.State())["hide"])


if __name__ == "__main__":
    unittest.main()
