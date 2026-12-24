"""Tests of scripts/launcher.py. Run: python3 -m unittest discover -s scripts"""
import tempfile
import unittest
from pathlib import Path

import launcher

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


if __name__ == "__main__":
    unittest.main()
