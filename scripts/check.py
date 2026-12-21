#!/usr/bin/env python3
"""Check the site built by Jekyll (_site/): every page exists in every language, has the right
lang and title, lists all its translations (hreflang in <head>, with x-default, and the language
switch), shares the same navigation as the other pages of its language, carries the AI
translation note when translated, has no broken internal links, and no placeholder or
unrendered Liquid is left. Also checks the redirects from the old English URLs (/en/), the
language picker script (assets/lang.js, tested with Node), that the sources use the layout, and
that the site languages are the launcher's languages (its res/values-*/strings.xml).

Build first, then run from anywhere:
  bundle exec jekyll build
  python3 scripts/check.py   (exits 1 and prints problems on failure)
"""
import json
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"
SITE_URL = "https://www.indigobox.co.nz"
PAGES = ["index.html", "faq.html", "privacy.html", "contact.html", "feedback.html"]
# Pages that must give the contact email address as a mailto: link
MAIL_PAGES = ["privacy.html", "contact.html", "feedback.html"]
# (folder, lang) of every language. Japanese is the original at the top; the others are translations.
LANGS = (
    ("", "ja"),
    ("international/en/", "en"),
    ("international/zh-cn/", "zh-CN"),
    ("international/ko/", "ko"),
    ("international/es/", "es"),
    ("international/pt/", "pt"),
    ("international/hi/", "hi"),
)
ORIGINAL = "ja"
# The old English pages, which now only redirect to international/en/
OLD_EN = ("en/", "international/en/")
# The launcher's resources (the sibling repository), to compare the languages with
LAUNCHER_RES = ROOT.parent / "flexible-launcher" / "app" / "src" / "main" / "res"
# Files of the repository that must not be published
NOT_PUBLISHED = ["README.md", "Gemfile", "Gemfile.lock", "scripts", "vendor"]
EMAIL = re.compile(r"^mailto:[^@\s]+@[^@\s]+\.[a-z]{2,}$")
PLACEHOLDER = re.compile(
    r"\{\{|\{%|%\}|\}\}"  # Liquid that was not rendered, or an old {{NAME}} placeholder
    r"|<[^>a-zA-Z/!]*[\u3040-\u30ff\u4e00-\u9fff][^>]*>"  # <日本語の仮置き>
    r"|&lt;[^&]*[\u3040-\u30ff\u4e00-\u9fff][^&]*&gt;"  # the same, HTML-escaped
)


def url_of(folder: str, page: str) -> str:
    """The public URL of a page (an index page is its folder)."""
    return f"{SITE_URL}/{folder}{'' if page == 'index.html' else page}"


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.lang = None
        self.title = ""
        self.alternates = []  # (hreflang, href) of <link rel="alternate">
        self.switch = []  # (hreflang, href) of <a hreflang> (the language switch)
        self.nav = []  # [href, text] inside <nav>
        self.current = []  # href of the nav item marked aria-current="page"
        self.scripts = []  # src of <script>
        self.auto_lang = False  # the page asks assets/lang.js to pick the reader's language
        self.notes = []  # links inside the translation note (one list per note)
        self._in_title = False
        self._in_nav = False
        self._in_nav_link = False
        self._note_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "data-auto-lang" in attrs:
            self.auto_lang = True
        if self._note_depth:
            self._note_depth += 1
        elif "translation-note" in (attrs.get("class") or "").split():
            self._note_depth = 1
            self.notes.append([])
        if tag == "html":
            self.lang = attrs.get("lang")
        elif tag == "title":
            self._in_title = True
        elif tag == "nav":
            self._in_nav = True
        elif tag == "script" and attrs.get("src"):
            self.scripts.append(attrs["src"])
        elif tag == "link" and attrs.get("rel") == "alternate":
            self.alternates.append((attrs.get("hreflang"), attrs.get("href")))
        elif tag == "a":
            if attrs.get("hreflang"):
                self.switch.append((attrs["hreflang"], attrs.get("href")))
            if self._in_nav and not attrs.get("hreflang"):  # the language switch differs per page
                self._in_nav_link = True
                self.nav.append([attrs.get("href"), ""])
                if attrs.get("aria-current") == "page":
                    self.current.append(attrs.get("href"))
            if self._note_depth and attrs.get("href"):
                self.notes[-1].append(attrs["href"])
        for key in ("href", "src"):
            if attrs.get(key) is not None and not (tag == "link" and attrs.get("rel") == "alternate"):
                self.links.append(attrs[key])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self._note_depth:
            self._note_depth -= 1

    def handle_endtag(self, tag):
        if self._note_depth:
            self._note_depth -= 1
        if tag == "title":
            self._in_title = False
        elif tag == "nav":
            self._in_nav = False
        elif tag == "a":
            self._in_nav_link = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_nav_link:
            self.nav[-1][1] += data.strip()


def app_languages(res: Path) -> set[str]:
    """The languages of the launcher, from its values*/strings.xml (values is English)."""
    langs = set()
    for strings in res.glob("values*/strings.xml"):
        name = strings.parent.name
        if name == "values":
            langs.add("en")
            continue
        parts = name.split("-")[1:]
        if not parts or not re.fullmatch(r"[a-z]{2,3}", parts[0]):
            continue  # values-night, values-v31 and the like are not languages
        lang = parts[0]
        if len(parts) > 1 and re.fullmatch(r"r[A-Z]{2}", parts[1]):
            lang += "-" + parts[1][1:]
        langs.add(lang)
    return langs


def check_app_languages(res: Path = LAUNCHER_RES) -> list[str]:
    if not res.is_dir():
        return []  # the launcher is not checked out next to the site; nothing to compare
    site = {lang.lower() for _, lang in LANGS}
    app = {lang.lower() for lang in app_languages(res)}
    problems = []
    for lang in sorted(app - site):
        problems.append(f"the launcher has language {lang!r}, the site does not (add international/{lang}/)")
    for lang in sorted(site - app):
        problems.append(f"the site has language {lang!r}, the launcher does not")
    return problems


def check_sources() -> list[str]:
    """The source pages are front matter and body only; the shared parts come from the layout."""
    problems = []
    if (ROOT / ".nojekyll").exists():
        problems.append(".nojekyll stops Jekyll; remove it")
    for name in ("_config.yml", "_layouts/default.html", "Gemfile", "assets/lang.js"):
        if not (ROOT / name).is_file():
            problems.append(f"missing source: {name}")
    if (ROOT / OLD_EN[0]).exists():
        problems.append(f"{OLD_EN[0]} should be gone (moved to {OLD_EN[1]}; old URLs redirect)")
    for folder, _ in LANGS:
        for page in PAGES:
            path = ROOT / folder / page
            if not path.is_file():
                problems.append(f"missing source: {folder}{page}")
                continue
            text = path.read_text(encoding="utf-8")
            if not text.startswith("---\n"):
                problems.append(f"{folder}{page}: source has no front matter")
            for shared in ("<html", "<head", "<header", "<footer", "<nav"):
                if shared in text:
                    problems.append(f"{folder}{page}: source repeats {shared}> (use the layout)")
    return problems


def check_page(name: str, path: Path, page: str, lang: str) -> tuple[list[str], list]:
    """Checks one built page; returns the problems and its navigation."""
    problems = []
    text = path.read_text(encoding="utf-8")
    parser = Page()
    parser.feed(text)
    if parser.lang != lang:
        problems.append(f"{name}: <html lang> should be {lang!r}, was {parser.lang!r}")
    if "Indigo Launcher" not in parser.title:
        problems.append(f"{name}: <title> should name Indigo Launcher, was {parser.title!r}")

    expected = {other: url_of(folder, page) for folder, other in LANGS}
    expected["x-default"] = url_of("", page)
    found = dict(parser.alternates)
    if found != expected or len(parser.alternates) != len(expected):
        problems.append(f"{name}: <link rel=alternate> should be {expected}, was {parser.alternates}")

    switch = {}
    for hreflang, href in parser.switch:
        switch[hreflang] = (path.parent / (href or "")).resolve()
    for folder, other in LANGS:
        if other == lang:
            continue
        target = (SITE / folder / page).resolve()
        if switch.get(other) != target:
            problems.append(f"{name}: no language switch to {folder}{page} (hreflang={other})")

    nav = [tuple(item) for item in parser.nav]
    if not nav:
        problems.append(f"{name}: no <nav>")
    expected_current = [page] if page in [href for href, _ in nav] else []
    if parser.current != expected_current:
        problems.append(f"{name}: aria-current should mark {expected_current}, marked {parser.current}")

    if not any((path.parent / src).resolve() == (SITE / "assets/lang.js").resolve() for src in parser.scripts):
        problems.append(f"{name}: does not load assets/lang.js")
    is_top = name == "index.html"
    if parser.auto_lang != is_top:
        problems.append(f"{name}: data-auto-lang should be {'on' if is_top else 'off'} (only the top page picks a language)")

    if lang == ORIGINAL:
        if parser.notes:
            problems.append(f"{name}: the original has a translation note")
    elif len(parser.notes) != 1:
        problems.append(f"{name}: should have one translation note (AI translation), had {len(parser.notes)}")
    elif page == "privacy.html":
        original = (SITE / "privacy.html").resolve()
        if not any((path.parent / href).resolve() == original for href in parser.notes[0]):
            problems.append(f"{name}: the translation note should link to the original privacy.html")

    mails = [link for link in parser.links if link.startswith("mailto:")]
    if page in MAIL_PAGES and not mails:
        problems.append(f"{name}: no mailto: link to the contact address")
    for mail in mails:
        if not EMAIL.match(mail):
            problems.append(f"{name}: bad mailto: link {mail!r}")
    for link in parser.links:
        if re.match(r"^(https?:|mailto:|#)", link):
            continue
        if not link:
            problems.append(f"{name}: empty link")
            continue
        if not (path.parent / link.split("#")[0]).resolve().exists():
            problems.append(f"{name}: broken link {link}")
    for match in PLACEHOLDER.finditer(text):
        problems.append(f"{name}: leftover placeholder {match.group(0)}")
    return problems, nav


def check_redirects() -> list[str]:
    """The old English URLs still work: each /en/ page sends the reader to international/en/."""
    old, new = OLD_EN
    problems = []
    for page in PAGES:
        path = SITE / old / page
        if not path.is_file():
            problems.append(f"missing redirect: _site/{old}{page}")
            continue
        text = path.read_text(encoding="utf-8")
        target = url_of(new, page)
        refresh = re.search(r'<meta http-equiv="refresh" content="0; url=([^"]+)"', text)
        if not refresh or refresh.group(1) != target:
            problems.append(f"{old}{page}: should redirect to {target}")
    return problems


LANG_JS_TEST = r"""
const lang = require(process.argv[1]);
const cases = JSON.parse(process.argv[2]);
const out = cases.map(([fn, args]) => lang[fn](...args));
console.log(JSON.stringify({out, langs: lang.LANGS}));
"""

# (function, arguments, expected) for assets/lang.js.
# pick(saved, navigator.languages) gives the language to move to, or null to stay on the top page.
LANG_JS_CASES = [
    ("pick", [None, ["ja-JP", "en-US"]], None),
    ("pick", [None, ["en-US", "ja"]], "en"),
    ("pick", [None, ["fr-FR", "es-ES"]], "es"),
    ("pick", [None, ["fr-FR"]], "en"),
    ("pick", [None, ["zh-CN"]], "zh-CN"),
    ("pick", [None, ["zh-Hans-CN"]], "zh-CN"),
    ("pick", [None, ["zh-TW"]], "zh-CN"),
    ("pick", [None, ["ko-KR"]], "ko"),
    ("pick", [None, ["pt-BR"]], "pt"),
    ("pick", [None, ["hi-IN"]], "hi"),
    ("pick", [None, ["EN"]], "en"),
    ("pick", [None, []], None),
    ("pick", ["ja", ["en-US"]], None),
    ("pick", ["ko", ["ja-JP"]], "ko"),
    ("pick", ["xx", ["es"]], "es"),
    ("bot", ["Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"], True),
    ("bot", ["Mozilla/5.0 (compatible; bingbot/2.0)"], True),
    ("bot", ["Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36"], False),
]


def check_lang_js() -> list[str]:
    """assets/lang.js picks the reader's language on the top page; test it with Node."""
    script = SITE / "assets" / "lang.js"
    if not script.is_file():
        return ["missing _site/assets/lang.js"]
    node = shutil.which("node")
    if not node:
        return ["node is needed to test assets/lang.js"]
    cases = [[fn, args] for fn, args, _ in LANG_JS_CASES]
    run = subprocess.run([node, "-e", LANG_JS_TEST, str(script), json.dumps(cases)],
                         capture_output=True, text=True)
    if run.returncode != 0:
        return [f"assets/lang.js failed: {run.stderr.strip()}"]
    result = json.loads(run.stdout)
    problems = []
    for (fn, args, expected), got in zip(LANG_JS_CASES, result["out"]):
        if got != expected:
            problems.append(f"assets/lang.js: {fn}{tuple(args)} should be {expected!r}, was {got!r}")
    expected_langs = {lang: "/" + folder for folder, lang in LANGS}
    if result["langs"] != expected_langs:
        problems.append(f"assets/lang.js: LANGS should be {expected_langs}, was {result['langs']}")
    return problems


def check_site() -> list[str]:
    if not SITE.is_dir():
        return ["no _site/: build first with `bundle exec jekyll build`"]
    problems = []
    for name in NOT_PUBLISHED:
        if (SITE / name).exists():
            problems.append(f"_site/{name} is published; exclude it in _config.yml")
    if not (SITE / "CNAME").is_file():
        problems.append("_site/CNAME is missing")
    for folder, lang in LANGS:
        navs = {}
        for page in PAGES:
            path = SITE / folder / page
            if not path.is_file():
                problems.append(f"missing page: _site/{folder}{page}")
                continue
            found, navs[page] = check_page(folder + page, path, page, lang)
            problems += found
        for page, nav in navs.items():
            if "index.html" in navs and nav != navs["index.html"]:
                problems.append(f"{folder}{page}: <nav> differs from {folder}index.html")
    return problems + check_redirects() + check_lang_js()


def check() -> list[str]:
    return check_sources() + check_app_languages() + check_site()


if __name__ == "__main__":
    found = check()
    for problem in found:
        print(problem)
    sys.exit(1 if found else 0)
