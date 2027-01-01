"""Tests of the checks of scripts/check.py on the built site and its sources: what is right has no
problem, and each single mistake is told. Run: python3 -m unittest discover -s scripts"""
import contextlib
import copy
import io
import json
import shutil
import unittest
from unittest import mock

import check
from fake_folder import FakeFolder
from fake_launcher import SAFETY as LAUNCHER_SAFETY
from fake_site import APP, EN, LANGS, REDIRECTS, UPDATES, URL, FakeSite
from test_alerts import ALERT

MAIN = '<main id="main">'


class CheckTest(unittest.TestCase):
    def assert_problems(self, expected: list[str], found: list[str]):
        """Each problem found has the expected words, in this order, and there is no other one."""
        self.assertEqual(len(expected), len(found), found)
        for words, problem in zip(expected, found):
            self.assertIn(words, problem)

    def patch(self, **values):
        for name, value in values.items():
            self.enterContext(mock.patch.object(check, name, value))


class PageTest(unittest.TestCase):
    """The links of the translation note are those inside it, and only those."""

    def notes(self, html):
        page = check.Page()
        page.feed(html)
        return page.notes

    def test_the_note_ends_at_its_end_tag(self):
        for inside in ("", "<br>", "<br/>", '<img src="a.png">', '<img src="a.png"/>', "</br>", "<wbr><br>",
                       "<svg><path/></svg>", "<b>c</b>"):
            for link in ('<a href="in">b</a>', '<b><i><a href="in">b</a></i></b>'):
                with self.subTest(inside=inside, link=link):
                    self.assertEqual([["in"]], self.notes(
                        f'<p class="translation-note">a{inside}{link}</p><p><a href="after">d</a></p>'))

    def test_an_element_without_an_end_tag_has_no_links_inside(self):
        for note in ('<img class="translation-note">', '<img class="translation-note"/>'):
            with self.subTest(note):
                self.assertEqual([[]], self.notes(f'{note}<a href="after">a</a>'))

    def test_each_note_has_its_own_links(self):
        note = '<p class="wide translation-note"><a href="{}">a</a></p>'
        self.assertEqual([["1"], ["2"]], self.notes(note.format(1) + '<a href="between">b</a>' + note.format(2)))


class PageCheckTest(CheckTest):
    # (page, what to change, what to write there, the problems of that page)
    BREAKS = [
        ("index.html", '<html lang="ja"', '<html lang="en"', ["<html lang> should be 'ja', was 'en'"]),
        ("index.html", "<title>Indigo Box", "<title>Box", ["<title> should name Indigo Box, was 'Box'"]),
        (APP + "faq.html", "<title>Indigo Launcher", "<title>Indigo Box", ["<title> should name Indigo Launcher"]),
        # The translations in <head> and the language switch
        ("contact.html", f'hreflang="en" href="{URL}{EN}contact.html"', f'hreflang="en" href="{URL}en/contact.html"',
         ["<link rel=alternate> should be"]),
        (EN + APP + "index.html", f'<link rel="alternate" hreflang="x-default" href="{URL}{APP}">', "",
         ["<link rel=alternate> should be"]),
        ("contact.html", "<title>", f'<link rel="alternate" hreflang="ja" href="{URL}contact.html"><title>',
         ["<link rel=alternate> should be"]),
        ("index.html", f'<a hreflang="en" href="{EN}index.html">', f'<a hreflang="en" href="{EN}contact.html">',
         [f"no language switch to {EN}index.html (hreflang=en)"]),
        (EN + "contact.html", '<a hreflang="ja" href="../../contact.html">ja</a>', "",
         ["no language switch to contact.html (hreflang=ja)"]),
        # The navigation
        (EN + APP + "faq.html", '<a class="brand" href="../../index.html">', '<a class="brand" href="index.html">',
         [f"the brand in the header should link to {EN}index.html"]),
        ("index.html", '<a class="brand" href="index.html">Indigo Box</a>', "", ["the brand in the header should link to index.html"]),
        ("index.html", '<a href="contact.html">Contact</a>', "", ["<nav class=site-nav> should link to"]),
        (APP + "faq.html", '<a href="changes.html">[changes.html]</a>', "", ["<nav class=app-nav> should link to"]),
        ("contact.html", MAIN, f'<nav class="app-nav"><a href="index.html">a</a></nav>{MAIN}',
         ["<nav class=app-nav> should link to []"]),
        ("contact.html", ' aria-current="page"', "", ["aria-current should mark ['contact.html'], marked []"]),
        ("contact.html", '<a href="index.html">Top', '<a href="index.html" aria-current="page">Top',
         ["aria-current should mark ['contact.html'], marked ['index.html', 'contact.html']"]),
        (APP + "index.html", '<a href="index.html" aria-current="page">', '<a href="index.html">',
         [f"aria-current should mark ['{APP}index.html', '{APP}index.html'], marked ['{APP}index.html']"]),
        # The language picker
        ("contact.html", '<script src="assets/lang.js"></script>', "", ["does not load assets/lang.js"]),
        ("index.html", " data-auto-lang", "", ["data-auto-lang should be on"]),
        (EN + "index.html", '<html lang="en"', '<html lang="en" data-auto-lang', ["data-auto-lang should be off"]),
        ("contact.html", '<html lang="ja"', '<html lang="ja" data-auto-lang', ["data-auto-lang should be off"]),
        # The apps on the top page
        ("index.html", f'<a href="{APP}index.html">Launcher</a>', "",
         ["<nav class=site-nav> should link to", "the top page should link to apps/indigo-launcher/"]),
        (EN + "index.html", '<img src="../../assets/apps/indigo-launcher.svg" alt="">', "",
         ["the top page should show the icon of indigo-launcher"]),
        (EN + APP + "index.html", '<img src="../../../../assets/apps/indigo-launcher-apk.svg" alt="">', "",
         ["the page should show the icons of the editions, in order"]),
        (EN + APP + "index.html", '<img src="../../../../assets/apps/indigo-launcher.svg" alt="">\n' * 2,
         '<img src="../../../../assets/apps/indigo-launcher.svg" alt="">\n', ["the page should show the icons of the editions, in order"]),
        # The translation note
        ("contact.html", MAIN, f'<p class="translation-note">a</p>{MAIN}', ["the original has a translation note"]),
        (EN + "contact.html", '<p class="translation-note">AI translation</p>', "", ["should have one translation note (AI translation), had 0"]),
        (EN + "contact.html", MAIN, f'<p class="translation-note">a</p>{MAIN}', ["should have one translation note (AI translation), had 2"]),
        (EN + APP + "privacy.html", f'<a href="../../../../{APP}privacy.html">Original', '<a href="privacy.html">Original',
         [f"the translation note should link to the original {APP}privacy.html"]),
        (EN + APP + "privacy.html", f'<a href="../../../../{APP}privacy.html">Original</a></p>',
         f'<br></p><p><a href="../../../../{APP}privacy.html">Original</a></p>',
         [f"the translation note should link to the original {APP}privacy.html"]),
        # The contact address
        ("contact.html", "mailto:someone@example.com", "https://example.com/", ["no mailto: link to the contact address"]),
        (EN + APP + "privacy.html", "mailto:someone@example.com", "https://example.com/", ["no mailto: link to the contact address"]),
        ("index.html", MAIN, f'{MAIN}<a href="mailto:someone@localhost">a</a>', ["bad mailto: link 'mailto:someone@localhost'"]),
        # Links
        ("contact.html", MAIN, f'{MAIN}<a href="">a</a>', ["empty link"]),
        ("contact.html", MAIN, f'{MAIN}<a href="gone.html">a</a>', ["broken link gone.html"]),
        ("contact.html", MAIN, f'{MAIN}<img src="gone.png">', ["broken link gone.png"]),
        ("contact.html", MAIN, f'{MAIN}<a href="faq.html">a</a>', ["link faq.html goes through a redirect"]),
        ("contact.html", MAIN, f'{MAIN}<a href="#gone">a</a>', ["link #gone: no id='gone' there"]),
        ("contact.html", MAIN, f'{MAIN}<a href="{APP}#gone">a</a>', [f"link {APP}#gone: no id='gone' there"]),
        # What was left in the text
        ("contact.html", MAIN, MAIN + "{{ page.title", ["leftover placeholder {{"]),
        ("contact.html", MAIN, MAIN + "{% if", ["leftover placeholder {%"]),
        ("contact.html", MAIN, MAIN + "<連絡先>", ["leftover placeholder <連絡先>"]),
        ("contact.html", MAIN, MAIN + "&lt;連絡先&gt;", ["leftover placeholder &lt;連絡先&gt;"]),
    ]

    def check_page(self, site, name):
        folder, lang = next((folder, lang) for folder, lang in reversed(LANGS) if name.startswith(folder))
        return check.check_page(name, site.root / name, folder, name.removeprefix(folder), lang)

    def test_right_pages(self):
        site = FakeSite(self)
        for folder, _ in LANGS:
            for page in check.PAGES:
                with self.subTest(folder + page):
                    self.assertEqual([], self.check_page(site, folder + page)[0])

    def test_right_links(self):
        site = FakeSite(self)
        for link in ("#", "#main", f"{APP}#get", f"{APP}index.html#get", "contact.html#", "https://example.com/#gone",
                     "assets/apps/indigo-launcher.svg#gone"):
            with self.subTest(link):
                site.replace("contact.html", MAIN, f'{MAIN}<a href="{link}">a</a>')
                self.assertEqual([], self.check_page(site, "contact.html")[0])
                site.replace("contact.html", f'<a href="{link}">a</a>', "")

    def test_each_mistake(self):
        for name, old, new, expected in self.BREAKS:
            with self.subTest(name, old=old, new=new):
                site = FakeSite(self)
                site.replace(name, old, new)
                found, _ = self.check_page(site, name)
                self.assert_problems([f"{name}: {words}" for words in expected], found)

    def test_the_navigations_are_returned(self):
        _, navs = self.check_page(FakeSite(self), EN + "contact.html")
        self.assertEqual({"site-nav": [("index.html", "Top"), (APP + "index.html", "Launcher"), ("contact.html", "Contact")]}, navs)


class SiteTest(CheckTest):
    def setUp(self):
        self.site = FakeSite(self)
        self.patch(check_lang_js=lambda: [])  # it needs Node; LangJsTest tests it

    def test_a_right_site(self):
        self.assertEqual([], check.check_site())

    def test_without_a_build(self):
        self.patch(SITE=self.site.root / "none")
        self.assert_problems(["no _site/: build first"], check.check_site())

    def test_files_that_must_not_be_published(self):
        for name in ("README.md", "Gemfile", "Gemfile.lock", "scripts", "vendor"):
            with self.subTest(name):
                path = self.site.file(name)
                self.assert_problems([f"_site/{name} is published"], check.check_site())
                path.unlink()

    def test_missing_files(self):
        for name, expected in (("CNAME", "_site/CNAME is missing"), (APP + "updates.json", f"missing _site/{APP}updates.json")):
            with self.subTest(name):
                path = self.site.root / name
                text = path.read_text(encoding="utf-8")
                path.unlink()
                self.assert_problems([expected], check.check_site())
                self.site.file(name, text)

    def test_a_missing_page_is_told_with_the_other_problems(self):
        (self.site.root / "CNAME").unlink()
        for folder, _ in LANGS:
            for page in check.PAGES:
                with self.subTest(folder + page):
                    path = self.site.root / folder / page
                    text = path.read_text(encoding="utf-8")
                    path.unlink()
                    found = check.check_site()  # the links to the page are broken too
                    self.assertIn(f"missing page: _site/{folder}{page}", found)
                    self.assertIn("_site/CNAME is missing", found)
                    self.site.file(folder + page, text)

    def test_the_pages_have_the_same_words_in_the_navigation(self):
        for name, old, expected in (
                ("contact.html", ">Contact<", "contact.html: <nav class=site-nav> differs from index.html"),
                (EN + APP + "faq.html", ">Launcher<", f"{EN}{APP}faq.html: <nav class=site-nav> differs from {EN}index.html"),
                (APP + "faq.html", ">[privacy.html]<", f"{APP}faq.html: <nav class=app-nav> differs from {APP}index.html")):
            with self.subTest(name):
                self.site.replace(name, old, ">Other<")
                self.assert_problems([expected], check.check_site())
                self.site.replace(name, ">Other<", old)

    def test_the_problems_of_the_other_checks_are_told(self):
        self.site.replace("contact.html", '<html lang="ja"', '<html lang="en"')
        self.site.file(APP + "updates.json", "{")
        (self.site.root / "en/faq.html").unlink()
        self.patch(check_lang_js=lambda: ["lang.js is wrong"])
        self.assert_problems(["contact.html: <html lang>", "updates.json: cannot be read", "missing redirect: _site/en/faq.html",
                              "lang.js is wrong"], check.check_site())


class RedirectsTest(CheckTest):
    def setUp(self):
        self.site = FakeSite(self)

    def test_right_redirects(self):
        self.assertEqual([], check.check_redirects())

    def test_each_old_url(self):
        for old, new in REDIRECTS.items():
            with self.subTest(old):
                path = self.site.root / old
                text = path.read_text(encoding="utf-8")
                path.unlink()
                self.assert_problems([f"missing redirect: _site/{old}"], check.check_redirects())
                self.site.file(old, text.replace(new, URL))
                self.assert_problems([f"{old}: should redirect to {new}, was {URL}"], check.check_redirects())
                self.site.file(old, "<p>moved</p>")
                self.assert_problems([f"{old}: should redirect to {new}, was None"], check.check_redirects())
                self.site.file(old, text)


class UpdatesTest(CheckTest):
    def setUp(self):
        self.site = FakeSite(self)

    def check(self, **apk):
        """Checks the right file with these values of its apk."""
        return check.check_updates(json.dumps(UPDATES | {"apk": UPDATES["apk"] | apk}))

    def test_a_right_file(self):
        self.assertEqual([], self.check())
        self.assertEqual([], self.check(versionCode=1, versionName="1" * 30))

    def test_a_file_that_cannot_be_read(self):
        without_code = copy.deepcopy(UPDATES)
        del without_code["apk"]["versionCode"]
        for text in ("", "{", "[]", "{}", '{"apk": null}', json.dumps(without_code)):
            with self.subTest(text):
                self.assert_problems([f"{APP}updates.json: cannot be read"], check.check_updates(text))

    def test_the_format_stays(self):
        self.assert_problems(["format should stay 1"], check.check_updates(json.dumps(UPDATES | {"format": 2})))

    def test_wrong_versions(self):
        for code in (0, -1, True, "3", 1.5, None):
            with self.subTest(code=code):
                self.assert_problems([f"versionCode should be a positive integer, was {code!r}"], self.check(versionCode=code))
        for name in ("", "0.1 0", "1" * 31, 1, None):
            with self.subTest(name=name):
                self.assert_problems([f"bad versionName {name!r}"], self.check(versionName=name))

    def test_the_changes_are_a_page_of_every_language(self):
        expected = "changes should be a page of every language, no "
        self.assert_problems([expected + "CNAME", expected + EN + "CNAME"], self.check(changes="CNAME"))
        (self.site.root / EN / APP / "changes.html").unlink()
        self.assert_problems([f"{expected}{EN}{APP}changes.html"], self.check())

    def test_the_place_to_get_the_apk(self):
        self.site.replace(EN + APP + "index.html", ' id="get"', "")
        self.assert_problems([f"{EN}{APP}index.html: no id='get'"], self.check())

    def test_a_missing_page_to_get_the_apk_is_left_to_check_site(self):
        for folder, _ in LANGS:
            with self.subTest(folder):
                (self.site.root / folder / APP / "index.html").unlink()
                self.assertEqual([], self.check())
                self.assert_problems(["bad versionName"], self.check(versionName=""))

    def test_the_warnings_are_checked(self):
        self.assert_problems([f"{APP}updates.json: alerts should be a list"], check.check_updates(json.dumps({**UPDATES, "alerts": None})))
        self.site.replace(APP + "safety.html", MAIN, f'{MAIN}<section id="a"></section>')
        (self.site.root / EN / APP / "safety.html").unlink()
        with mock.patch.object(check.alerts, "check_alerts", return_value=["wrong"]) as check_alerts:
            self.assertEqual([f"{APP}updates.json: wrong"], self.check())
        check_alerts.assert_called_once_with(UPDATES, ["ja", "en"], {"ja": {"a": False}})

    def test_wrong_types_do_not_hide_the_other_problems(self):
        file = UPDATES | {"apk": UPDATES["apk"] | {"versionCode": "3"}, "alerts": [ALERT | {"links": ["x"]}]}
        self.assert_problems([
            "versionCode should be a positive integer, was '3'",
            "alerts[0] links[0] should be an object",
            "alerts[0] the ja safety.html has no <section",
            "alerts[0] the en safety.html has no <section",
        ], check.check_updates(json.dumps(file)))

    def test_the_warnings_link_to_the_pages_the_launcher_opens(self):
        def launcher(destinations):
            pairs = "".join(f'    "{host}" to "{path}",\n' for host, path in destinations)
            self.site.launcher.write("core", LAUNCHER_SAFETY, f"val DESTINATIONS = listOf(\n{pairs})\n")

        launcher(check.alerts.DESTINATIONS)
        self.assertEqual([], self.check())
        launcher(check.alerts.DESTINATIONS[1:])
        self.assert_problems(["scripts/alerts.py: DESTINATIONS should be those of the launcher"], self.check())


class LangJsTest(CheckTest):
    RIGHT = 'module.exports = {LANGS: {"ja": "/", "en": "/international/en/"}, pick: (a, b) => a + b, bot: () => false};'
    needs_node = unittest.skipUnless(shutil.which("node"), "node is not installed: assets/lang.js was not run")

    def setUp(self):
        self.site = FakeFolder(self)
        self.patch(SITE=self.site.root, LANGS=LANGS, LANG_JS_CASES=[("pick", ["a", "b"], "ab"), ("bot", ["c"], False)])

    def check(self, script):
        self.site.file("assets/lang.js", script)
        return check.check_lang_js()

    def test_a_missing_script(self):
        self.assert_problems(["missing _site/assets/lang.js"], check.check_lang_js())

    def test_without_node(self):
        with mock.patch.object(check.shutil, "which", return_value=None):
            self.assert_problems(["node is needed"], self.check(self.RIGHT))

    @needs_node
    def test_a_right_script(self):
        self.assertEqual([], self.check(self.RIGHT))

    @needs_node
    def test_a_script_that_cannot_run(self):
        self.assert_problems(["assets/lang.js failed: "], self.check("module.exports = {"))

    @needs_node
    def test_wrong_answers(self):
        self.assert_problems(["pick('a', 'b') should be 'ab', was 'a'"], self.check(self.RIGHT.replace("a + b", "a")))
        self.assert_problems(["bot('c',) should be False, was True"], self.check(self.RIGHT.replace("false", "true")))

    @needs_node
    def test_wrong_languages(self):
        self.assert_problems(["LANGS should be"], self.check(self.RIGHT.replace("/international", "")))


def webp(kind: bytes, data: bytes, size: int = 0) -> bytes:
    """A WebP file with one chunk, with zeros up to the size."""
    chunk = kind + len(data).to_bytes(4, "little") + data
    return (b"RIFF" + (len(chunk) + 4).to_bytes(4, "little") + b"WEBP" + chunk).ljust(size, b"\0")


def extended(width: int, height: int, size: int = 0) -> bytes:
    return webp(b"VP8X", bytes(4) + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little"), size)


class WebpSizeTest(unittest.TestCase):
    def test_each_kind(self):
        scale = 1 << 14  # the two bits above the 14 of the size
        lossy = b"\0\0\0\x9d\x01\x2a" + (300 | scale).to_bytes(2, "little") + (500 | scale).to_bytes(2, "little")
        lossless = b"\x2f" + (299 | 499 << 14 | 1 << 28).to_bytes(4, "little")
        for name, data in (("lossy", webp(b"VP8 ", lossy)), ("lossless", webp(b"VP8L", lossless)), ("extended", extended(300, 500))):
            with self.subTest(name):
                self.assertEqual((300, 500), check.webp_size(data))

    def test_other_files(self):
        right = extended(300, 500)
        for data in (b"", b"RIFX" + right[4:], right[:8] + b"WAVE" + right[12:], right[:12] + b"ALPH" + right[16:]):
            with self.subTest(data[:16]):
                self.assertIsNone(check.webp_size(data))


class ScreenshotsTest(CheckTest):
    IMAGES = "assets/screenshots/indigo-launcher/"

    def setUp(self):
        self.site = FakeFolder(self)
        self.patch(LANGS=LANGS, SCREENSHOTS={"index.html": ["home", "theme"]}, SCREENSHOT_MAX=100, SCREENSHOTS_MAX=150)
        for folder, lang in LANGS:
            images = "../" * folder.count("/") + self.IMAGES + lang
            self.site.file(folder + "index.html", "".join(
                f'<img src="{images}/{name}.webp" alt="{name} {lang}" width="30" height="50"{lazy}>\n'
                for name, lazy in (("home", ""), ("theme", ' loading="lazy"'))))
            for name in ("home", "theme"):
                self.image(lang, name)

    def image(self, lang, name, size=75):
        self.site.file(f"{self.IMAGES}{lang}/{name}.webp", extended(30, 50, size))

    def check(self):
        return check.check_screenshots(self.site.root)

    def test_right_screenshots(self):
        self.assertEqual([], self.check())

    def test_each_mistake_in_a_page(self):
        name = EN + "index.html"
        theme = f"{name}: ../../{self.IMAGES}en/theme.webp"
        for old, new, expected in (
                ('alt="theme en"', 'alt=" "', [f"{theme}: no alt text"]),
                (' alt="theme en"', "", [f"{theme}: no alt text"]),
                ('alt="theme en"', 'alt="theme ja"', [f"{theme}: the alt text is the same as in ja"]),
                (' loading="lazy"', "", [f"{theme}: only the images after the first should have loading=lazy"]),
                ('alt="home en"', 'alt="home en" loading="lazy"', ["home.webp: only the images after the first should have loading=lazy"]),
                ('alt="theme en" width="30"', 'alt="theme en" width="50"', [f"{theme}: width and height should be those of the WebP image (30, 50)"]),
                ("en/theme.webp", "ja/theme.webp", [f"{name}: should show the screenshots", f"{self.IMAGES}en/theme.webp: no page shows it"])):
            with self.subTest(old=old, new=new):
                self.site.replace(name, old, new)
                self.assert_problems(expected, self.check())
                self.setUp()

    def test_the_order(self):
        home, theme = (self.site.root / "index.html").read_text(encoding="utf-8").splitlines()
        lazy = ' loading="lazy"'
        self.site.file("index.html", theme.replace(lazy, "") + home.replace(">", lazy + ">"))
        self.assert_problems(["index.html: should show the screenshots"], self.check())

    def test_a_missing_image(self):
        (self.site.root / self.IMAGES / "ja" / "theme.webp").unlink()
        self.assert_problems(["ja/theme.webp: no such image"], self.check())

    def test_an_image_of_another_kind(self):
        self.site.file(self.IMAGES + "ja/theme.webp", "PNG")
        self.assert_problems(["ja/theme.webp: width and height should be those of the WebP image None"], self.check())

    def test_an_image_no_page_shows(self):
        self.image("ja", "old")
        self.assert_problems([f"{self.IMAGES}ja/old.webp: no page shows it"], self.check())

    def test_the_weight(self):
        for home, theme, expected in ((100, 50, []), (101, 49, ["ja/home.webp: 0 KB is too heavy"]),
                                      (75, 76, ["index.html: 0 KB of screenshots"])):
            with self.subTest(home=home, theme=theme):
                self.image("ja", "home", home)
                self.image("ja", "theme", theme)
                self.assert_problems(expected, self.check())


class SourcesTest(CheckTest):
    FILES = ("_config.yml", "_layouts/default.html", "Gemfile", "assets/lang.js", "_data/apps.yml")

    def setUp(self):
        self.source = FakeFolder(self)
        self.patch(ROOT=self.source.root, LANGS=LANGS)
        for name in self.FILES:
            self.source.file(name)
        for folder, _ in LANGS:
            for page in check.PAGES:
                self.source.file(folder + page, "---\ntitle: a\n---\n<main>a</main>\n")

    def test_right_sources(self):
        self.assertEqual([], check.check_sources())

    def test_missing_files(self):
        for name in (*self.FILES, "contact.html", EN + APP + "faq.html"):
            with self.subTest(name):
                path = self.source.root / name
                text = path.read_text(encoding="utf-8")
                path.unlink()
                self.assert_problems([f"missing source: {name}"], check.check_sources())
                self.source.file(name, text)

    def test_files_that_should_be_gone(self):
        for name, expected in ((".nojekyll", ".nojekyll stops Jekyll"), ("en/index.html", "en/ should be gone"),
                               ("faq.html", f"faq.html should be gone (moved to {APP}faq.html"),
                               (EN + "privacy.html", f"{EN}privacy.html should be gone (moved to {EN}{APP}privacy.html")):
            with self.subTest(name):
                path = self.source.file(name)
                self.assert_problems([expected], check.check_sources())
                path.unlink()
                if name.startswith("en/"):
                    path.parent.rmdir()

    def test_the_layout_is_used(self):
        name = EN + "contact.html"
        self.source.replace(name, "---\ntitle", "title")
        self.assert_problems([f"{name}: source has no front matter"], check.check_sources())
        self.source.replace(name, "title", "---\ntitle")
        for shared in ("<html", "<head", "<header", "<footer", "<nav"):
            with self.subTest(shared):
                self.source.replace(name, "<main>", f"{shared}><main>")
                expected = ["<head", "<header"] if shared == "<header" else [shared]
                self.assert_problems([f"{name}: source repeats {part}>" for part in expected], check.check_sources())
                self.source.replace(name, f"{shared}><main>", "<main>")


class ApkSupportersTest(CheckTest):
    INDEX, FAQ = EN + APP + "index.html", EN + APP + "faq.html"

    def setUp(self):
        self.source = FakeFolder(self)
        self.patch(ROOT=self.source.root, LANGS=LANGS)
        for folder, words, preparing in (("", "支援者", "準備中"), (EN, "Supporters", "In preparation")):
            self.source.file(folder + APP + "index.html", f"""<h2>APK: {words}</h2>
<p>Google Play</p>
<table><tr><th>APK ({words})</th></tr></table>
<p>The <b>APK</b> is for <a href="faq.html#sideload-support">{words}</a></p>""")
            self.source.file(folder + APP + "faq.html", f'<h2 id="sideload">APK: {words}</h2>\n' + "\n".join(
                f'<details id="{name}"><summary>{name}?</summary><p>{words}: {name}.{more}</p></details>'
                for name, more in (("sideload-support", f" {preparing}"), ("sideload-end", ""), ("sideload-update", ""),
                                   ("sideload-protect", ""), ("sideload-both", ""))))

    def test_right_pages(self):
        self.assertEqual([], check.check_apk_supporters())

    def test_missing_pages_are_left_to_check_sources(self):
        for name in (self.INDEX, self.FAQ):
            (self.source.root / name).unlink()
            self.assertEqual([], check.check_apk_supporters())

    def test_each_mistake(self):
        for name, old, new, expected in (
                (self.INDEX, "Google Play", "Donations", "says 'Donat'; the APK edition is for support, not a donation"),
                (self.FAQ, "sideload-end.", "donate", "says 'donat'; the APK edition is for support, not a donation"),
                (self.INDEX, "<h2>APK: Supporters", "<h2>APK", "should say the APK is for supporters ('supporter'): 'APK'"),
                (self.INDEX, "<th>APK (Supporters)", "<th>APK", "should say the APK is for supporters ('supporter'): 'APK'"),
                (self.INDEX, "<p>Google Play", "<p>The <i>APK</i>", "should say the APK is for supporters ('supporter'): 'The APK'"),
                (self.INDEX, "#sideload-support", "", "should link to faq.html#sideload-support"),
                (self.FAQ, '<h2 id="sideload">', "<h2>", "the heading of the APK edition should name supporters"),
                (self.FAQ, "APK: Supporters", "APK", "the heading of the APK edition should name supporters"),
                (self.FAQ, '<details id="sideload-both">', "<details>", "no question about the APK edition with id='sideload-both'"),
                (self.FAQ, "<p>Supporters: sideload-both.</p>", "", "no question about the APK edition with id='sideload-both'"),
                (self.FAQ, "Supporters: sideload-end", "All", "#sideload-end should name supporters"),
                (self.FAQ, "In preparation", "", "#sideload-support should say it is 'in preparation'")):
            with self.subTest(name, old=old, new=new):
                self.source.replace(name, old, new)
                self.assert_problems([f"{name}: {expected}"], check.check_apk_supporters())
                self.setUp()


class TermsTest(CheckTest):
    def test_the_words_of_the_launcher(self):
        site = FakeFolder(self)
        self.patch(LANGS=LANGS, OFF_TERMS={"en": {"gizmo": "widget"}})
        self.assertEqual([], check.check_terms(site.root))  # check_site() reports the missing pages
        site.file("contact.html", "a gizmo")  # not a word of this language
        site.file(EN + "index.html", "a widget")
        self.assertEqual([], check.check_terms(site.root))
        for html in ("<p>Gizmo</p>", '<img alt="A gizmo">'):
            with self.subTest(html):
                site.file(EN + "index.html", html)
                self.assert_problems([f"{EN}index.html: 'gizmo' should be 'widget'"], check.check_terms(site.root))


class MainTest(CheckTest):
    def setUp(self):
        self.site = FakeSite(self)
        self.patch(ROOT=FakeFolder(self).root)

    def run_main(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check.main()
        return code, out.getvalue()

    def test_a_missing_page_does_not_hide_the_other_problems(self):
        (self.site.root / "CNAME").unlink()
        for folder, _ in LANGS:
            with self.subTest(folder):
                (self.site.root / folder / APP / "index.html").unlink()
                code, out = self.run_main()
                self.assertEqual(1, code)
                self.assertIn(f"missing page: _site/{folder}{APP}index.html\n", out)
                self.assertIn("_site/CNAME is missing\n", out)

    def test_every_check_reads_the_same_site(self):
        self.patch(OFF_TERMS={"en": {"gizmo": "widget"}}, SCREENSHOTS={"contact.html": ["home"]})
        self.site.replace(EN + "contact.html", MAIN, MAIN + "gizmo")
        _, out = self.run_main()
        self.assertIn(f"{EN}contact.html: 'gizmo' should be 'widget'", out)
        self.assertIn(f"{EN}contact.html: should show the screenshots", out)


if __name__ == "__main__":
    unittest.main()
