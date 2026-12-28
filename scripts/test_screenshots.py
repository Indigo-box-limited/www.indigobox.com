"""Tests of scripts/screenshots.py. Run: python3 -m unittest discover -s scripts"""
import importlib.util
import json
import unittest
from datetime import datetime, timezone
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

if importlib.util.find_spec("PIL") is None:
    raise unittest.SkipTest("Pillow is not installed")

import screenshots

PREFS = f"{screenshots.DATA}/shared_prefs"
WORDS = {key: key for key in (
    "home_preset_first_title", "home_preset_home", "home_preset_widgets", "home_preset_theme", "home_preset_next",
    "weather_widget_search_place", "home_preset_first_confirm_ok")}


class FakeDevice(screenshots.Device):
    """Records what is done, on a screen that always shows the same words, with files of its own."""

    def __init__(self, shown=(), files=None):
        super().__init__("fake")
        self.shown = [*WORDS, *shown]
        self.files = files or {}
        self.done = []

    def adb(self, *args, data=None):
        if data is not None:
            self.files[args[-1].split("'")[1]] = data
            return b""
        return self.files[args[-1]]

    def sh(self, command, data=None):
        self.done.append(command)
        return ""

    def texts(self):
        return [(words, (0, 0)) for words in self.shown]

    def tap(self, words, timeout=0):
        self.done.append(f"tap {words}")

    def swipe(self, points, words):
        self.done.append(f"swipe to {words}")

    def prefs(self, name):
        """The strings of a preference file."""
        return {item.get("name"): item.text for item in ElementTree.fromstring(self.files[f"{PREFS}/{name}.xml"]).iter("string")}


def prefs_file(**values) -> bytes:
    root = ElementTree.Element("map")
    for name, value in values.items():
        ElementTree.SubElement(root, "string", name=name).text = value
    ElementTree.SubElement(root, "boolean", name="flag", value="true")
    return ElementTree.tostring(root)


class ChoosePresetTest(unittest.TestCase):
    def test_goes_through_the_first_screens_in_order(self):
        device = FakeDevice()
        screenshots.choose_preset(device, WORDS, "widgets", ("Sao Paulo", "São Paulo, Brasil"))
        self.assertEqual([
            "tap home_preset_widgets", "tap home_preset_next",
            "tap weather_widget_search_place", "input text Sao%sPaulo", "tap São Paulo, Brasil", "tap home_preset_next",
            "tap home_preset_first_confirm_ok"], device.done)

    def test_a_preset_out_of_the_screen_is_swiped_in_first(self):
        device = FakeDevice()
        device.shown.remove("home_preset_theme")
        screenshots.choose_preset(device, WORDS, "theme", ("Tokyo", "東京都, 日本"))
        self.assertEqual(["swipe to home_preset_theme", "tap home_preset_theme"], device.done[:2])


class SettingsTest(unittest.TestCase):
    def test_only_the_given_settings_change(self):
        settings = {"gridColumns": 6, "name": "<A & B>", "homeOrientation": "PORTRAIT"}
        device = FakeDevice(files={f"{PREFS}/launcher.xml": prefs_file(settings=json.dumps(settings), other="<1 & 2>")})
        screenshots.change_settings(device, homeOrientation="FOLLOW_DEVICE")
        prefs = device.prefs("launcher")
        self.assertEqual(settings | {"homeOrientation": "FOLLOW_DEVICE"}, json.loads(prefs["settings"]))
        self.assertEqual("<1 & 2>", prefs["other"])
        self.assertIn(b'<boolean name="flag" value="true"', device.files[f"{PREFS}/launcher.xml"])


class WorkspacesTest(unittest.TestCase):
    def test_adds_two_workspaces_beside_the_preset(self):
        placed = {"id": "a", "key": "b/c", "rect": {"col": 0, "row": 0, "spanX": 1, "spanY": 1}}
        device = FakeDevice(files={
            f"{PREFS}/launcher.xml": prefs_file(settings=json.dumps({"workspaces": [{"id": "main", "name": "", "loopScreens": True}], "gridRows": 11})),
            f"{PREFS}/widgets.xml": prefs_file(placed="[1]", apps=json.dumps([placed]))})
        screenshots.add_workspaces(device, ["ホーム", "仕事", "休日"])
        settings = json.loads(device.prefs("launcher")["settings"])
        self.assertEqual(["ホーム", "仕事", "休日"], [workspace["name"] for workspace in settings["workspaces"]])
        self.assertEqual({"id": "main", "name": "ホーム", "loopScreens": True}, settings["workspaces"][0])
        self.assertEqual(11, settings["gridRows"])
        self.assertEqual("[1]", device.prefs("widgets")["placed"])
        first, *added = json.loads(device.prefs("widgets")["apps"])
        self.assertEqual(placed, first)
        screens = {screen["id"] for workspace in settings["workspaces"][1:] for screen in workspace["screens"]}
        self.assertEqual(screens, {app["workspaceId"] for app in added})
        self.assertEqual(len(added), len({app["id"] for app in added}))


class DateTest(unittest.TestCase):
    def test_the_day_is_the_one_in_the_city_as_in_the_forecast(self):
        now = datetime(2026, 12, 31, 16, 30, tzinfo=timezone.utc)
        self.assertEqual("123110102026", screenshots.date_in("Europe/London", now))
        self.assertEqual("010110102027", screenshots.date_in("Asia/Tokyo", now))


class LanguagesTest(unittest.TestCase):
    def test_every_language_has_its_workspaces_and_a_city_that_can_be_typed(self):
        for lang, (_, workspaces, (typed, found), zone) in screenshots.LANGS.items():
            with self.subTest(lang):
                self.assertEqual(3, len(workspaces))
                self.assertTrue(typed.isascii())
                self.assertNotEqual(typed, found)
                ZoneInfo(zone)  # exists


if __name__ == "__main__":
    unittest.main()
