"""Tests of scripts/check.py. Run: python3 -m unittest discover -s scripts"""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check


class SkippedTest(unittest.TestCase):
    """What could not be compared with the launcher is told, not passed silently."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.res, self.menu, self.safety = root / "res", root / "SettingsMenu.kt", root / "SafetyWarnings.kt"
        self.res.mkdir()
        self.menu.touch()
        self.safety.touch()

    def skipped(self):
        return check.skipped(self.res, self.menu, self.safety)

    def test_nothing_is_skipped_with_the_launcher(self):
        self.assertEqual([], self.skipped())

    def test_each_missing_part_is_told(self):
        self.res.rmdir()
        self.menu.unlink()
        self.safety.unlink()
        notes = self.skipped()
        self.assertEqual(3, len(notes))
        for note, place in zip(notes, (self.res, self.menu, self.safety)):
            self.assertTrue(note.startswith("skipped: "), note)
            self.assertIn(str(place), note)
            self.assertIn("INDIGO_LAUNCHER_DIR", note)

    def test_only_the_moved_file_is_told(self):
        self.menu.unlink()
        self.assertEqual(1, len(self.skipped()))
        self.assertIn(str(self.menu), self.skipped()[0])
        self.menu.touch()
        self.safety.unlink()
        self.assertEqual(1, len(self.skipped()))
        self.assertIn(str(self.safety), self.skipped()[0])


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
