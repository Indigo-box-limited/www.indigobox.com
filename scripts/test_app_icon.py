"""Tests of scripts/app_icon.py. Run: python3 -m unittest discover -s scripts"""
import re
import unittest

import app_icon
from fake_launcher import LAYERS, FakeLauncher

FREE, PRO, APK = app_icon.EDITIONS


class AppIconTest(unittest.TestCase):
    def icon(self, background: str, foreground: str) -> str:
        """The exported icon of the free edition, with its layers in the given modules."""
        fake = FakeLauncher(self)
        fake.layer(background, LAYERS[0], "#111111")
        fake.layer(foreground, LAYERS[1], "#80222222")
        return app_icon.export(FREE, fake.root)

    def test_the_layers_may_be_in_any_module(self):
        icon = self.icon("app", "app")
        self.assertLess(icon.index('fill="#111111"'), icon.index('fill="#222222" fill-opacity="0.502"'))
        for modules in (("core", "core"), ("app", "core"), ("core", "app")):
            self.assertEqual(icon, self.icon(*modules))

    def test_each_edition_has_its_own_layers(self):
        fake = FakeLauncher(self)
        fake.editions()
        self.assertEqual([], app_icon.missing(fake.root))
        for edition, colors in ((FREE, ["#111111", "#222222"]), (PRO, ["#333333", "#222222", "#444444"]),
                                (APK, ["#555555", "#222222", "#666666"])):
            self.assertEqual(colors, re.findall(r'fill="(.*?)"', app_icon.export(edition, fake.root)))

    def test_missing_layers_are_named(self):
        fake = FakeLauncher(self)
        self.assertEqual([*LAYERS, "ic_launcher_pro_background", "ic_launcher_pro_foreground", "ic_launcher_foreground_sideload"],
                         app_icon.missing(fake.root))
        fake.editions()
        (fake.root / "core/src/store/res/drawable/ic_launcher_pro_mark.xml").unlink()
        self.assertEqual(["ic_launcher_pro_mark"], app_icon.missing(fake.root))


if __name__ == "__main__":
    unittest.main()
