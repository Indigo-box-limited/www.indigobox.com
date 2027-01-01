"""Tests of scripts/alerts.py. Run: python3 -m unittest discover -s scripts"""
import copy
import datetime
import unittest

import alerts

TODAY = datetime.date(2026, 12, 24)
LANGS = ["ja", "en"]
APK = {"versionCode": 4, "versionName": "1.0.1"}
ALERT = {
    "id": "2026-001",
    "kind": "security",
    "play": {"from": 1, "to": 3, "fixedName": "1.0.1"},
    "apk": {"from": 1, "to": 3, "fixedName": "1.0.1"},
    "harm": {"status": "reported", "checked": "2026-12-23"},
    "links": [{"name": {"ja": "JVN", "en": "JVN"}, "url": "https://jvn.jp/jp/JVN00000000/"}],
    "texts": {"ja": {"risk": "危険", "cause": "原因"}, "en": {"risk": "risk", "cause": "cause"}},
}
PAGES = {lang: {"2026-001": True} for lang in LANGS}


def put(alert, path, value):
    *parents, key = path
    for part in parents:
        alert = alert[part]
    if value is None:
        del alert[key]
    else:
        alert[key] = value


class AlertsTest(unittest.TestCase):
    def check(self, *found, pages=PAGES):
        return alerts.check_alerts({"format": 1, "apk": APK, "alerts": list(found)}, LANGS, pages, TODAY)

    def changed(self, path, value):
        alert = copy.deepcopy(ALERT)
        put(alert, path, value)
        return self.check(alert)

    def test_good_files(self):
        self.assertEqual([], self.check())
        self.assertEqual([], self.check(ALERT))
        self.assertEqual([], self.changed(["harm", "checked"], "2026-12-24"))
        self.assertEqual([], self.changed(["play"], None), "only one distribution is affected")

    def test_the_list_must_exist(self):
        for file in ({}, {"alerts": {}}, {"alerts": ["x"]}):
            self.assertTrue(alerts.check_alerts(file, LANGS, PAGES, TODAY), file)

    def test_broken_alerts(self):
        cases = [
            (["id"], None), (["id"], "../x"), (["id"], "A b"), (["id"], "x" * 65),
            (["kind"], None), (["kind"], "new"),
            (["harm"], None), (["harm", "status"], "maybe"),
            (["harm", "checked"], None), (["harm", "checked"], "2026-12-25"), (["harm", "checked"], "2026/12/23"),
            (["harm", "checked"], "2026-02-30"), (["harm", "checked"], "20261223"), (["harm", "checked"], 5),
            (["play", "from"], 5), (["play", "from"], "1"), (["play", "to"], None), (["play", "from"], 0),
            (["play", "fixedName"], None), (["play", "fixedName"], "a b"),
            (["apk", "to"], 4),
            (["texts", "ja"], None), (["texts", "en", "risk"], None), (["texts", "en", "cause"], " "),
            (["texts", "ja", "risk"], "x" * 601), (["texts", "ja", "risk"], "a\u202eb"), (["texts", "ja", "risk"], "<b>x</b>"),
            (["texts", "fr"], {"risk": "r", "cause": "c"}),
            (["links", 0, "name"], None), (["links", 0, "name", "ja"], "x" * 81), (["links", 0, "url"], None),
            (["typo"], 1),
        ]
        for path, value in cases:
            with self.subTest(path=path, value=value):
                self.assertTrue(self.changed(path, value))

    def test_an_alert_must_affect_something(self):
        alert = copy.deepcopy(ALERT)
        del alert["play"], alert["apk"]
        self.assertTrue(self.check(alert))

    def test_links(self):
        good = [
            "https://jvndb.jvn.jp/ja/contents/2026/JVNDB-2026-000001.html", "https://nvd.nist.gov/vuln/detail/CVE-2026-1",
            "https://www.cve.org/CVERecord?id=CVE-2026-1", "https://source.android.com/docs/security/bulletin/2026-12-01",
            "https://github.com/advisories/GHSA-aaaa-bbbb-cccc",
        ]
        bad = [
            "http://jvn.jp/jp/", "https://jvn.jp.evil.example/", "https://jvn.jp@evil.example/", "https://jvn.jp:1/x",
            "https://github.com/a/b", "https://github.com/advisories/../a/b", "https://jvn.jp/%2e%2e/x", "https://evil.example/",
        ]
        for url in good:
            self.assertEqual([], self.changed(["links", 0, "url"], url), url)
        for url in bad:
            self.assertTrue(self.changed(["links", 0, "url"], url), url)

    def test_length_is_counted_as_the_launcher_does(self):
        """The launcher counts UTF-16 units: an emoji is two."""
        for path, longest in ((["texts", "ja", "risk"], 600), (["links", 0, "name", "ja"], 80)):
            with self.subTest(path):
                self.assertEqual([], self.changed(path, "x" * (longest - 2) + "😀"))
                self.assertTrue(self.changed(path, "x" * (longest - 1) + "😀"))

    def test_half_of_a_surrogate_pair_does_not_crash(self):
        """JSON can hold it ("\\ud800")."""
        self.assertIsNone(alerts.text_problem("\ud800", 1))
        self.assertTrue(alerts.text_problem("\ud800" * 2, 1))

    def test_at_most_three_links(self):
        self.assertEqual([], self.changed(["links"], ALERT["links"] * 3))
        self.assertTrue(self.changed(["links"], ALERT["links"] * 4))

    def test_wrong_types_are_problems(self):
        for links in ("x", "", {}, {"a": 1}, 5, True, False, None):
            with self.subTest(links=links):
                self.assertEqual(["alerts[0] links should be a list"], self.check(ALERT | {"links": links}))
        for link in ("x", None, []):
            with self.subTest(link=link):
                self.assertEqual(["alerts[0] links[0] should be an object"], self.check(ALERT | {"links": [link]}))

    def test_the_links_after_a_wrong_one_are_checked(self):
        found = self.check(ALERT | {"links": [None, ALERT["links"][0] | {"url": "https://evil.example/"}]})
        self.assertEqual(2, len(found), found)
        self.assertIn("links[0] should be an object", found[0])
        self.assertIn("links[1]: the launcher does not link to", found[1])

    def test_a_wrong_version_code_does_not_crash(self):
        """check.py reports the versionCode itself."""
        for code in ("4", None, [], 1.5, True):
            with self.subTest(code=code):
                file = {"format": 1, "apk": {"versionCode": code}, "alerts": [ALERT]}
                self.assertEqual([], alerts.check_alerts(file, LANGS, PAGES, TODAY))

    def test_an_apk_without_a_version_code_offers_nothing_newer(self):
        found = alerts.check_alerts({"format": 1, "apk": {}, "alerts": [ALERT]}, LANGS, PAGES, TODAY)
        self.assertEqual(1, len(found), found)
        self.assertIn("offers no newer one yet", found[0])

    def test_reported_harm_needs_related_information(self):
        """In the dialog, or on the page with the details."""
        for links, on_page, good in ((True, False, True), (False, True, True), (False, False, False)):
            alert = copy.deepcopy(ALERT)
            if not links:
                del alert["links"]
            pages = {lang: {"2026-001": on_page} for lang in LANGS}
            self.assertEqual(good, not self.check(alert, pages=pages), (links, on_page))
        alert["harm"]["status"] = "none"
        self.assertEqual([], self.check(alert, pages=pages))

    def test_the_same_id_twice(self):
        self.assertTrue(self.check(ALERT, ALERT))

    def test_every_language_explains_the_alert(self):
        self.assertTrue(self.check(ALERT, pages={"ja": {"2026-001": True}, "en": {}}))

    def test_details_of_a_page(self):
        html = ('<main><section id="a"><p>x</p><a href="https://example.com/">x</a></section>'
                '<section id="b"><a href="faq.html">x</a></section></main>')
        self.assertEqual({"a": True, "b": False}, alerts.explained(html))

    def test_the_destinations_are_those_of_the_launcher(self):
        kotlin = 'val DESTINATIONS = listOf(\n        "jvn.jp" to "/",\n        "github.com" to "/advisories/",\n    )\n'
        self.assertEqual([("jvn.jp", "/"), ("github.com", "/advisories/")], alerts.launcher_destinations(kotlin))
        self.assertEqual([], alerts.launcher_destinations(""))


if __name__ == "__main__":
    unittest.main()
