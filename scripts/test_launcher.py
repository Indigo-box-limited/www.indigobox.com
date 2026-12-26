"""Tests of scripts/launcher.py. Run: python3 -m unittest discover -s scripts"""
import tempfile
import unittest
from pathlib import Path

import launcher
from fake_launcher import FakeLauncher

SIBLING = Path("/sites/flexible-launcher")


class LauncherTest(unittest.TestCase):
    def test_the_sibling_unless_a_place_is_given(self):
        self.assertEqual(SIBLING, launcher.find({}, SIBLING))
        self.assertEqual(SIBLING, launcher.find({"INDIGO_LAUNCHER_DIR": ""}, SIBLING))
        self.assertEqual(Path("/src/indigo-launcher"), launcher.find({"INDIGO_LAUNCHER_DIR": "/src/indigo-launcher"}, SIBLING))

    def test_a_given_place_must_exist(self):
        with tempfile.TemporaryDirectory() as folder:
            gone = str(Path(folder) / "gone")
            self.assertEqual([], launcher.problems({"INDIGO_LAUNCHER_DIR": folder}))
            found = launcher.problems({"INDIGO_LAUNCHER_DIR": gone})
        self.assertEqual(1, len(found))
        self.assertIn(gone, found[0])
        self.assertIn("INDIGO_LAUNCHER_DIR", found[0])

    def test_no_sibling_is_not_a_problem(self):
        self.assertEqual([], launcher.problems({}))
        self.assertEqual([], launcher.problems({"INDIGO_LAUNCHER_DIR": ""}))


class ModulesTest(unittest.TestCase):
    """The launcher's files are found in whichever module they are."""

    def setUp(self):
        self.fake = FakeLauncher(self)
        self.root = self.fake.root

    def main(self, module):
        return self.root / module / "src" / "main"

    def test_the_app_alone(self):
        self.fake.strings("app")
        self.assertEqual([self.main("app")], launcher.modules(self.root))

    def test_every_module_with_the_app_first(self):
        for module in ("widget", "core", "app", "aaa"):
            self.fake.strings(module)
        self.assertEqual([self.main(name) for name in ("app", "aaa", "core", "widget")], launcher.modules(self.root))

    def test_no_launcher_has_no_modules(self):
        self.assertEqual([], launcher.modules(self.root))
        self.assertEqual([], launcher.modules(self.root / "gone"))

    def test_resources_only_of_the_modules_that_have_them(self):
        self.fake.strings("app")
        self.fake.write("health", "java/Health.kt")
        self.fake.strings("core")
        self.assertEqual([self.main("app") / "res", self.main("core") / "res"], launcher.resources(self.root))

    def test_a_file_is_found_in_any_module_and_the_app_wins(self):
        self.fake.strings("app")
        in_core = self.fake.write("core", "java/A.kt")
        self.assertEqual(in_core, launcher.main_file("java/A.kt", self.root))
        in_app = self.fake.write("app", "java/A.kt")
        self.assertEqual(in_app, launcher.main_file("java/A.kt", self.root))

    def test_a_file_that_is_nowhere_is_told_by_its_place_in_the_app(self):
        self.fake.strings("core")
        self.assertEqual(self.main("app") / "java/A.kt", launcher.main_file("java/A.kt", self.root))


class StringsTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakeLauncher(self)
        self.root = self.fake.root

    def test_words_only_in_core(self):
        self.fake.write("app", "java/A.kt")
        self.fake.strings("core", look="Appearance")
        self.assertEqual({"look": "Appearance"}, launcher.strings("en", self.root))

    def test_words_of_all_modules_together_and_the_app_wins(self):
        self.fake.strings("app", both="app", a="1")
        self.fake.strings("core", both="core", b="2")
        self.assertEqual({"both": "app", "a": "1", "b": "2"}, launcher.strings("en", self.root))

    def test_the_folder_of_each_language(self):
        self.fake.strings("app", a="en")
        self.fake.strings("app", "values-ja", a="ja")
        self.fake.strings("core", "values-zh-rCN", a="zh")
        self.assertEqual(["en", "ja", "zh"], [launcher.strings(lang, self.root)["a"] for lang in ("en", "ja", "zh-CN")])
        self.assertEqual({}, launcher.strings("ko", self.root))

    def test_words_are_as_on_the_screen(self):
        self.fake.strings("app", a="It\\'s \\\"<b>new</b>\\\"")
        self.assertEqual({"a": "It's \"new\""}, launcher.strings("en", self.root))


if __name__ == "__main__":
    unittest.main()
