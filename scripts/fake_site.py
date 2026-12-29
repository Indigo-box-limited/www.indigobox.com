"""A small built site (_site/) for the tests: every page in Japanese and English, with nothing for
scripts/check.py to report. What the checks expect (URLs, navigation, redirects) is written out here,
not taken from check.py: a mistake there must not change this site too."""
import json
import unittest
from unittest import mock

import check
from fake_folder import FakeFolder
from fake_launcher import FakeLauncher

URL = "https://www.indigobox.co.nz/"
APP = "apps/indigo-launcher/"
EN = "international/en/"
LANGS = (("", "ja"), (EN, "en"))
SITE_NAV = (("index.html", "Top"), (APP + "index.html", "Launcher"), ("contact.html", "Contact"))
MAIL_PAGES = ("contact.html", APP + "privacy.html", APP + "feedback.html")
# Old URL → where it sends the reader
REDIRECTS = {
    "faq.html": URL + APP + "faq.html",
    "privacy.html": URL + APP + "privacy.html",
    "feedback.html": URL + APP + "feedback.html",
    EN + "faq.html": URL + EN + APP + "faq.html",
    EN + "privacy.html": URL + EN + APP + "privacy.html",
    EN + "feedback.html": URL + EN + APP + "feedback.html",
    "en/index.html": URL + EN,
    "en/contact.html": URL + EN + "contact.html",
    "en/faq.html": URL + EN + APP + "faq.html",
    "en/privacy.html": URL + EN + APP + "privacy.html",
    "en/feedback.html": URL + EN + APP + "feedback.html",
}
UPDATES = {
    "format": 1,
    "apk": {"versionCode": 3, "versionName": "0.1.0", "changes": APP + "changes.html"},
    "alerts": [],
}


def page_html(folder: str, lang: str, page: str) -> str:
    """A page as the layout builds it, one element a line."""
    root = "../" * (folder + page).count("/")  # to the top of the site
    top = "../" * page.count("/")  # to the top of the language's folder
    in_app = page.startswith(APP)
    public = page.removesuffix("index.html")
    current = ' aria-current="page"'

    def nav(name, items):
        links = [f'<a href="{href}"{current if here else ""}>{text}</a>' for href, text, here in items]
        return [f'<nav class="{name}">', *links]

    lines = [
        "<!DOCTYPE html>",
        f'<html lang="{lang}"{" data-auto-lang" if folder + page == "index.html" else ""}>',
        f"<title>{'Indigo Launcher' if in_app else 'Indigo Box'}</title>",
        *(f'<link rel="alternate" hreflang="{other}" href="{URL}{other_folder}{public}">' for other_folder, other in LANGS),
        f'<link rel="alternate" hreflang="x-default" href="{URL}{public}">',
        f'<script src="{root}assets/lang.js"></script>',
        f'<a class="brand" href="{top}index.html">Indigo Box</a>',
        *nav("site-nav", [(top + href, text, href == page) for href, text in SITE_NAV]),
        *(f'<a hreflang="{other}" href="{root}{other_folder}{page}">{other}</a>' for other_folder, other in LANGS),
        "</nav>",
    ]
    if in_app:
        lines += [*nav("app-nav", [(name, f"[{name}]", APP + name == page) for name in check.APP_PAGES]), "</nav>"]
    if lang != "ja":
        original = f' <a href="{root}{APP}privacy.html">Original</a>' if page == APP + "privacy.html" else ""
        lines.append(f'<p class="translation-note">AI translation{original}</p>')
    lines.append('<main id="main">')
    if page == "index.html":
        lines.append(f'<img src="{root}assets/apps/indigo-launcher.svg" alt="">')
    if page == APP + "index.html":
        # The first one is in the navigation of the app
        lines += [f'<img src="{root}{icon}" alt="">' for icon in (check.EDITION_ICONS[0], *check.EDITION_ICONS)]
        lines.append('<h2 id="get">Get it</h2>')
    if page in MAIL_PAGES:
        lines.append('<a href="mailto:someone@example.com">Mail</a>')
    return "\n".join([*lines, "</main>", "</html>", ""])


class FakeSite(FakeFolder):
    """Takes the place of _site/ in check.py during the test, next to a launcher without any file."""

    def __init__(self, test: unittest.TestCase):
        super().__init__(test)
        self.launcher = FakeLauncher(test)
        for folder, lang in LANGS:
            for page in check.PAGES:
                self.file(folder + page, page_html(folder, lang, page))
        for old, new in REDIRECTS.items():
            self.file(old, f'<meta http-equiv="refresh" content="0; url={new}">')
        for name in ("CNAME", "assets/lang.js", *check.EDITION_ICONS):
            self.file(name)
        self.file(APP + "updates.json", json.dumps(UPDATES))
        main_file = check.launcher.main_file
        for patch in (mock.patch.object(check, "SITE", self.root), mock.patch.object(check, "LANGS", LANGS),
                      mock.patch.object(check.launcher, "main_file",
                                        lambda relative, root=self.launcher.root: main_file(relative, root))):
            test.enterContext(patch)
