"""Tests of scripts/check.py. Run: python3 -m unittest discover -s scripts"""
import contextlib
import io
import unittest
from pathlib import Path
from unittest import mock

import app_icon
import check
from fake_launcher import LAYERS, MENU, SAFETY, FakeLauncher


class SkippedTest(unittest.TestCase):
    """What could not be compared with the launcher is told, not passed silently."""

    def setUp(self):
        self.fake = FakeLauncher(self)

    def skipped(self):
        return check.skipped(self.fake.root)

    def test_nothing_is_skipped_with_the_launcher(self):
        for module in ("app", "core"):  # before and after the split into modules
            self.fake = FakeLauncher(self)
            self.fake.strings(module)
            self.fake.write(module, MENU)
            self.fake.write(module, SAFETY)
            self.assertEqual([], self.skipped())

    def test_each_missing_part_is_told(self):
        notes = self.skipped()
        self.assertEqual(3, len(notes))
        for note, place in zip(notes, ("res", "SettingsMenu.kt", "SafetyWarnings.kt")):
            self.assertTrue(note.startswith("skipped: "), note)
            self.assertIn(str(self.fake.root), note)
            self.assertIn(place, note)
            self.assertIn("INDIGO_LAUNCHER_DIR", note)

    def test_only_the_moved_file_is_told(self):
        self.fake.strings("app")
        menu, safety = self.fake.write("core", MENU), self.fake.write("core", SAFETY)
        for gone in (menu, safety):
            gone.unlink()
            notes = self.skipped()
            self.assertEqual(1, len(notes))
            self.assertIn(gone.name, notes[0])
            gone.touch()


class AppLanguagesTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakeLauncher(self)

    def test_the_languages_of_all_modules(self):
        self.fake.strings("app")
        self.fake.strings("app", "values-ja")
        self.fake.strings("app", "values-night")
        self.fake.strings("core", "values-v31")
        self.fake.strings("core", "values-zh-rCN")
        self.assertEqual({"en", "ja", "zh-CN"}, check.app_languages(self.fake.root))

    def test_differences_are_problems(self):
        self.assertEqual([], check.check_app_languages(self.fake.root))  # no launcher
        for _, lang in check.LANGS[:-1]:
            self.fake.strings("app", "values" if lang == "en" else "values-" + lang.replace("-", "-r"))
        self.fake.strings("core", "values-fr")
        found = check.check_app_languages(self.fake.root)
        self.assertEqual(2, len(found))
        self.assertIn("'fr'", found[0])
        self.assertIn("'hi'", found[1])


class AppIconsTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakeLauncher(self)
        site = FakeLauncher(self).root  # an empty folder
        self.icons = [site / icon for icon in check.EDITION_ICONS]
        self.icons[0].parent.mkdir(parents=True)
        for icon in self.icons:
            icon.write_text("old", encoding="utf-8")
        (site / "scripts").mkdir()
        (site / "scripts" / "app_icon.py").write_bytes(Path(app_icon.__file__).read_bytes())
        self.enterContext(mock.patch.object(check, "ROOT", site))

    def check(self):
        return check.check_app_icons(self.fake.root)

    def test_nothing_to_compare_without_the_launcher(self):
        self.assertEqual([], self.check())

    def test_the_icon_of_every_edition_is_compared(self):
        self.fake.editions()
        for path, icon in zip(self.icons, check.EDITION_ICONS):
            found = self.check()
            self.assertIn(f"{icon} differs from the launcher's icon", found[0])
            path.write_text(app_icon.export(icon, self.fake.root), encoding="utf-8")
            self.assertEqual(len(found) - 1, len(self.check()))
        self.assertEqual([], self.check())

    def test_a_missing_icon_is_a_problem(self):
        self.icons[2].unlink()
        self.assertEqual([f"missing icon: {check.EDITION_ICONS[2]} (export it with scripts/app_icon.py)"], self.check())

    def test_a_missing_layer_is_a_problem(self):
        self.fake.editions()
        (self.fake.root / "core/src/main/res/drawable" / f"{LAYERS[1]}.xml").unlink()
        found = self.check()
        self.assertEqual(1, len(found))
        self.assertIn(LAYERS[1], found[0])


MENU_CODE = """
enum class SettingsCategory(val title: Int) {
    LOOK(R.string.look),
}
enum class SettingsPage(val title: Int, val category: SettingsCategory) {
    ICONS(R.string.icons, SettingsCategory.LOOK),
}
enum class SettingsItem(val title: Int, val page: SettingsPage) {
    PACK(R.string.pack, SettingsPage.ICONS),
}
"""


class SettingsPathsTest(unittest.TestCase):
    PAGE = "apps/indigo-launcher/faq.html"

    def setUp(self):
        self.fake = FakeLauncher(self)
        self.fake.write("app", "res/values/colors.xml")
        self.fake.write("core", MENU, MENU_CODE)
        self.words = {"look": "Look", "icons": "Icons", "pack": "Pack", "settings_search_hint": "Search settings"}
        self.fake.strings("core", **self.words)
        self.site = FakeLauncher(self).root
        for name, value in (("ROOT", self.site), ("PAGES", [self.PAGE]), ("LANGS", (("", "en"),)),
                            ("SETTINGS_PATHS", {self.PAGE: ["PACK"]})):
            self.enterContext(mock.patch.object(check, name, value))
        self.page("Look › Icons › Pack", "Search settings")

    def page(self, *quoted):
        path = self.site / self.PAGE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(" ".join(f"“{words}”" for words in quoted), encoding="utf-8")

    def check(self):
        return check.check_settings_paths(self.fake.root)

    def assert_one(self, *words):
        found = self.check()
        self.assertEqual(1, len(found), found)
        for word in words:
            self.assertIn(word, found[0])

    def test_words_only_in_core(self):
        self.assertEqual([], self.check())

    def test_words_in_both_modules(self):
        self.fake.strings("app", look=self.words.pop("look"))
        self.fake.strings("core", **self.words)
        self.assertEqual([], self.check())

    def test_wrong_places_are_problems(self):
        self.page("Look › Pack", "Search settings", "Screens")
        found = "\n".join(self.check())
        self.assertEqual(3, len(self.check()))
        self.assertIn("'Look › Pack' is not in the launcher's settings menu", found)
        self.assertIn("should give the settings path 'Look › Icons › Pack'", found)
        self.assertIn("old settings name 'Screens'", found)

    def test_the_search_must_be_told(self):
        self.page("Look › Icons › Pack")
        self.assert_one("should tell about 'Search settings'")

    def test_missing_words_are_one_problem(self):
        self.fake.strings("core", look="Look", icons="Icons")
        self.assert_one("en", "pack", "settings_search_hint")

    def test_a_setting_that_left_the_menu_is_a_problem(self):
        with mock.patch.object(check, "SETTINGS_PATHS", {self.PAGE: ["PACK", "GONE"]}):
            self.assert_one(self.PAGE, "GONE")

    def test_a_menu_that_cannot_be_read_is_one_problem(self):
        for code in ("", MENU_CODE.replace("SettingsItem(", "Other("), MENU_CODE.replace("    LOOK", "    look"),
                     MENU_CODE.replace("(R.string", "(title = R.string")):
            self.fake.write("core", MENU, code)
            self.assert_one("SettingsMenu.kt")

    def test_old_names_are_found_without_the_menu(self):
        self.page("Look › Pack", "Screens")
        (self.fake.root / "core" / "src" / "main" / MENU).unlink()
        self.assert_one("old settings name 'Screens'")


class MainTest(unittest.TestCase):
    def run_main(self, problems, notes):
        out = io.StringIO()
        with mock.patch.object(check, "check", return_value=problems), mock.patch.object(check, "skipped", return_value=notes), \
                contextlib.redirect_stdout(out):
            return check.main(), out.getvalue().splitlines()

    def test_only_problems_fail(self):
        self.assertEqual((0, []), self.run_main([], []))
        self.assertEqual((0, ["skipped: a"]), self.run_main([], ["skipped: a"]))
        self.assertEqual((1, ["b"]), self.run_main(["b"], []))
        self.assertEqual((1, ["skipped: a", "b"]), self.run_main(["b"], ["skipped: a"]))

    def test_a_wrong_place_of_the_launcher_is_a_problem(self):
        with mock.patch.object(check.launcher, "problems", return_value=["wrong place"]):
            self.assertIn("wrong place", check.check())


class TermsTest(unittest.TestCase):
    def test_korean_writes_workspace_in_one_word(self):
        self.assertEqual("작업공간", check.OFF_TERMS["ko"]["작업 공간"])


if __name__ == "__main__":
    unittest.main()
