"""Tests of scripts/app_icon.py. Run: python3 -m unittest discover -s scripts"""
import unittest

import app_icon
from fake_launcher import LAYERS, FakeLauncher


class AppIconTest(unittest.TestCase):
    def icon(self, background: str, foreground: str) -> str:
        """The exported icon, with its layers in the given modules."""
        fake = FakeLauncher(self)
        fake.layer(background, LAYERS[0], "#111111")
        fake.layer(foreground, LAYERS[1], "#80222222")
        return app_icon.export(fake.root)

    def test_the_layers_may_be_in_any_module(self):
        icon = self.icon("app", "app")
        self.assertLess(icon.index('fill="#111111"'), icon.index('fill="#222222" fill-opacity="0.502"'))
        for modules in (("core", "core"), ("app", "core"), ("core", "app")):
            self.assertEqual(icon, self.icon(*modules))

    def test_missing_layers_are_named(self):
        fake = FakeLauncher(self)
        self.assertEqual(list(LAYERS), app_icon.missing(fake.root))
        fake.layer("core", LAYERS[0])
        self.assertEqual([LAYERS[1]], app_icon.missing(fake.root))
        fake.layer("app", LAYERS[1])
        self.assertEqual([], app_icon.missing(fake.root))


if __name__ == "__main__":
    unittest.main()
