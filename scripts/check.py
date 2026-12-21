#!/usr/bin/env python3
"""Check the site built by Jekyll (_site/): every page exists in both languages, has the right
lang and title, links to its other-language twin (in <head> and in the language switch), shares
the same navigation as the other pages of its language, has no broken internal links, and no
placeholder or unrendered Liquid is left. Also checks that the sources use the layout.

Build first, then run from anywhere:
  bundle exec jekyll build
  python3 scripts/check.py   (exits 1 and prints problems on failure)
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"
PAGES = ["index.html", "faq.html", "privacy.html", "contact.html", "feedback.html"]
# Pages that must give the contact email address as a mailto: link
MAIL_PAGES = ["privacy.html", "contact.html", "feedback.html"]
LANGS = (("", "ja"), ("en/", "en"))
# Files of the repository that must not be published
NOT_PUBLISHED = ["README.md", "Gemfile", "Gemfile.lock", "scripts", "vendor"]
EMAIL = re.compile(r"^mailto:[^@\s]+@[^@\s]+\.[a-z]{2,}$")
PLACEHOLDER = re.compile(
    r"\{\{|\{%|%\}|\}\}"  # Liquid that was not rendered, or an old {{NAME}} placeholder
    r"|<[^>a-zA-Z/!]*[\u3040-\u30ff\u4e00-\u9fff][^>]*>"  # <日本語の仮置き>
    r"|&lt;[^&]*[\u3040-\u30ff\u4e00-\u9fff][^&]*&gt;"  # the same, HTML-escaped
)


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
        self._in_title = False
        self._in_nav = False
        self._in_nav_link = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html":
            self.lang = attrs.get("lang")
        elif tag == "title":
            self._in_title = True
        elif tag == "nav":
            self._in_nav = True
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
        for key in ("href", "src"):
            if attrs.get(key) is not None:
                self.links.append(attrs[key])

    def handle_endtag(self, tag):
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


def check_sources() -> list[str]:
    """The source pages are front matter and body only; the shared parts come from the layout."""
    problems = []
    if (ROOT / ".nojekyll").exists():
        problems.append(".nojekyll stops Jekyll; remove it")
    for name in ("_config.yml", "_layouts/default.html", "Gemfile"):
        if not (ROOT / name).is_file():
            problems.append(f"missing source: {name}")
    for lang_dir, _ in LANGS:
        for page in PAGES:
            path = ROOT / lang_dir / page
            if not path.is_file():
                problems.append(f"missing source: {lang_dir}{page}")
                continue
            text = path.read_text(encoding="utf-8")
            if not text.startswith("---\n"):
                problems.append(f"{lang_dir}{page}: source has no front matter")
            for shared in ("<html", "<head", "<header", "<footer", "<nav"):
                if shared in text:
                    problems.append(f"{lang_dir}{page}: source repeats {shared}> (use the layout)")
    return problems


def check_page(name: str, path: Path, page: str, lang: str) -> tuple[list[str], list]:
    """Checks one built page; returns the problems and its navigation."""
    problems = []
    other = "en" if lang == "ja" else "ja"
    text = path.read_text(encoding="utf-8")
    parser = Page()
    parser.feed(text)
    if parser.lang != lang:
        problems.append(f"{name}: <html lang> should be {lang!r}, was {parser.lang!r}")
    if "Indigo Launcher" not in parser.title:
        problems.append(f"{name}: <title> should name Indigo Launcher, was {parser.title!r}")
    twin = ("en/" + page) if lang == "ja" else ("../" + page)
    if (other, twin) not in parser.alternates:
        problems.append(f"{name}: no <link rel=alternate hreflang={other}> to {twin}")
    if (other, twin) not in parser.switch:
        problems.append(f"{name}: no language switch to {twin}")
    nav = [tuple(item) for item in parser.nav]
    if not nav:
        problems.append(f"{name}: no <nav>")
    expected_current = [page] if page in [href for href, _ in nav] else []
    if parser.current != expected_current:
        problems.append(f"{name}: aria-current should mark {expected_current}, marked {parser.current}")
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


def check_site() -> list[str]:
    if not SITE.is_dir():
        return ["no _site/: build first with `bundle exec jekyll build`"]
    problems = []
    for name in NOT_PUBLISHED:
        if (SITE / name).exists():
            problems.append(f"_site/{name} is published; exclude it in _config.yml")
    if not (SITE / "CNAME").is_file():
        problems.append("_site/CNAME is missing")
    for lang_dir, lang in LANGS:
        navs = {}
        for page in PAGES:
            path = SITE / lang_dir / page
            if not path.is_file():
                problems.append(f"missing page: _site/{lang_dir}{page}")
                continue
            found, navs[page] = check_page(lang_dir + page, path, page, lang)
            problems += found
        for page, nav in navs.items():
            if "index.html" in navs and nav != navs["index.html"]:
                problems.append(f"{lang_dir}{page}: <nav> differs from {lang_dir}index.html")
    return problems


def check() -> list[str]:
    return check_sources() + check_site()


if __name__ == "__main__":
    found = check()
    for problem in found:
        print(problem)
    sys.exit(1 if found else 0)
