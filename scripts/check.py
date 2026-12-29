#!/usr/bin/env python3
"""Check the site built by Jekyll (_site/): the Indigo Box top page, the contact page and the
pages of each app (apps/<app>/) exist in every language, have the right lang and title, list all
their translations (hreflang in <head>, with x-default, and the language switch), share the same
site navigation as the other pages of their language (and the app pages the same app
navigation), carry the AI translation note when translated, have no broken internal links (also
in subfolders, with their #anchors, and none through a redirect), and no placeholder or
unrendered Liquid is left. The top page links to every app with its icon, which is the
launcher's icon (exported by scripts/app_icon.py), and the app's page the icons of its editions. The top page and the app's page show the app's
screenshots (taken by scripts/screenshots.py) in the page's language, with an alt text in that
language, their real size, and light files. Also checks the redirects from the old URLs
(the pages that moved under apps/, and the old English /en/), the language picker script
(assets/lang.js, tested with Node), that the sources use the layout, and that the site
languages are the launcher's languages (the res/values-*/strings.xml of its modules). The places of the
launcher's settings ("Appearance › Icons") must be real paths of the launcher's settings menu
(its SettingsMenu.kt), in the words of the page's language, and no old menu names may be left.
The APK edition is only for the project's supporters: the app pages must say so wherever they
tell about getting it, and call it support, not a donation.
The file the launcher reads to find a new version and the safety warnings (updates.json) must be
readable by it (scripts/alerts.py checks the warnings), and every warning explained in safety.html.

Build first, then run from anywhere:
  bundle exec jekyll build
  python3 scripts/check.py   (exits 1 and prints problems on failure)
The launcher is the sibling folder flexible-launcher, or the one in INDIGO_LAUNCHER_DIR. Without
it, what could not be compared is printed as "skipped: ..." (that alone is not a failure).
"""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import alerts
import launcher

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"
SITE_URL = "https://www.indigobox.co.nz"
# The apps that have pages under apps/<slug>/ (the same as _data/apps.yml)
APPS = ["indigo-launcher"]
APP_PAGES = ["index.html", "faq.html", "changes.html", "safety.html", "privacy.html", "feedback.html"]
# The pages of the site itself (Indigo Box); their titles name Indigo Box
SITE_PAGES = ["index.html", "contact.html"]
# Every page of a language, by its path from the language's folder
PAGES = SITE_PAGES + [f"apps/{app}/{page}" for app in APPS for page in APP_PAGES]
# Pages that must give the contact email address as a mailto: link
MAIL_PAGES = ["contact.html"] + [f"apps/{app}/{page}" for app in APPS for page in ("privacy.html", "feedback.html")]
# The site navigation of every page: the top, each app and the contact page
SITE_NAV = ["index.html"] + [f"apps/{app}/index.html" for app in APPS] + ["contact.html"]
# The pages that moved from the top of a language's folder to an app (old URLs redirect there)
MOVED = {page: f"apps/indigo-launcher/{page}" for page in ("faq.html", "privacy.html", "feedback.html")}
# The original privacy policy, which the translated ones link to
PRIVACY = "apps/indigo-launcher/privacy.html"
# The file the APK edition of the launcher reads to find a new version (its SiteUpdates.kt)
UPDATES = "apps/indigo-launcher/updates.json"
# The page that explains the safety warnings; the launcher opens it at #<id of the alert>
SAFETY = "apps/indigo-launcher/safety.html"
# Where the launcher opens the page to get the new APK: an id in the page of every language
GET_PAGE, GET_ID = "apps/indigo-launcher/index.html", "get"
# The icon of each app on the top page
APP_ICONS = {"indigo-launcher": "assets/apps/indigo-launcher.svg"}
# The icons of the launcher's editions (free, Pro and APK), in the order of the table of the app's page
EDITION_ICONS = ["assets/apps/indigo-launcher.svg", "assets/apps/indigo-launcher-pro.svg", "assets/apps/indigo-launcher-apk.svg"]
EDITIONS_PAGE = "apps/indigo-launcher/index.html"
# The screenshots of each page, in order: assets/screenshots/<app>/<lang>/<name>.webp
SCREENSHOTS = {
    "index.html": ["home", "widgets", "theme"],
    "apps/indigo-launcher/index.html": [
        "home", "tabs", "workspaces", "widgets", "theme", "drawer", "settings", "search", "landscape", "icons",
    ],
}
SCREENSHOT_DIR = "assets/screenshots/indigo-launcher"
SCREENSHOT_MAX = 100 * 1024  # bytes of one image
SCREENSHOTS_MAX = 700 * 1024  # bytes of all the images of a page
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
# The old English pages (en/), which now only redirect to international/en/
OLD_EN = ("en/", "international/en/")
# The launcher's settings menu: categories → pages → items, with the string resource of each name
LAUNCHER_MENU = "java/com/indigobox/flexiblelauncher/SettingsMenu.kt"
# The launcher's code that reads the safety warnings
LAUNCHER_SAFETY = "java/com/indigobox/flexiblelauncher/SafetyWarnings.kt"
# The words of the settings search, which the FAQ must tell about
SEARCH_HINT = "settings_search_hint"
# The places of the settings each app page must give, by the names in the launcher's menu
SETTINGS_PATHS = {
    "apps/indigo-launcher/index.html": ["ORIENTATION", "SEARCH_SOURCES", "AUTO_PLACE_NEW_APPS"],
    "apps/indigo-launcher/faq.html": [
        "IMPORTED_ICONS", "SNAPSHOTS", "BACKUP", "LIVE_WALLPAPER", "ORIENTATION", "HIDDEN_APPS",
        "SEARCH_HIDDEN_APPS", "LOCK", "SEARCH_SOURCES", "FEEDBACK", "UPDATES",
    ],
    "apps/indigo-launcher/safety.html": ["UPDATES"],
    "apps/indigo-launcher/privacy.html": ["SEARCH_SOURCES", "UPDATES"],
    "apps/indigo-launcher/feedback.html": ["SUPPORT"],
}
# Names of the old settings menu (the "Screens" and "Manage" pages, the "New apps" item)
OLD_SETTINGS = {
    "ja": ["スクリーン", "管理", "新しいアプリ"],
    "en": ["Screens", "Manage", "New apps"],
    "zh-CN": ["屏幕", "管理", "新应用"],
    "ko": ["화면", "관리", "새 앱"],
    "es": ["Pantallas", "Gestionar", "Apps nuevas"],
    "pt": ["Telas", "Gerenciar", "Apps novos"],
    "hi": ["स्क्रीन", "मैनेज करें", "नए ऐप"],
}
# Words the launcher does not use in its strings.xml, and the launcher's word for each
OFF_TERMS = {
    "ko": {"작업 공간": "작업공간"},
    "pt": {"aparelho": "dispositivo"},
    "hi": {"वर्कस्पेस मैनेजर": "वर्कस्पेस प्रबंधन"},
}
# The APK edition is only for the people who support the project regularly. In each language:
# (the word for supporters, "in preparation", the words for a donation, which must not be used)
SUPPORT_WORDS = {
    "ja": ("支援", "準備中", "寄付|寄附|募金"),
    "en": ("supporter", "in preparation", r"\bdonat"),
    "zh-CN": ("支持者", "准备中", "捐"),
    "ko": ("후원", "준비 중", "기부"),
    "es": ("apoya", "en preparación", r"\bdona(?:r|ción|ciones|tivos?|ntes?)\b"),
    "pt": ("apoia", "em preparação", r"\bdoa(?:r|ção|ções|dor|dores)\b"),
    "hi": ("समर्थक", "तैयारी", r"(?<!\S)(?:दान|चंदा)(?!\S)"),
}
# The questions about the APK edition in the FAQ (id of each <details>)
APK_QUESTIONS = ["sideload-support", "sideload-end", "sideload-update", "sideload-protect", "sideload-both"]
QUOTED = re.compile(r"[「“]([^「」“”]*)[」”]")
REFRESH = re.compile(r'<meta http-equiv="refresh" content="0; url=([^"]+)"')
# Files of the repository that must not be published
NOT_PUBLISHED = ["README.md", "Gemfile", "Gemfile.lock", "scripts", "vendor"]
# The HTML elements without an end tag
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
EMAIL = re.compile(r"^mailto:[^@\s]+@[^@\s]+\.[a-z]{2,}$")
PLACEHOLDER = re.compile(
    r"\{\{|\{%|%\}|\}\}"  # Liquid that was not rendered, or an old {{NAME}} placeholder
    r"|<[^>a-zA-Z/!]*[\u3040-\u30ff\u4e00-\u9fff][^>]*>"  # <日本語の仮置き>
    r"|&lt;[^&]*[\u3040-\u30ff\u4e00-\u9fff][^&]*&gt;"  # the same, HTML-escaped
)


def url_of(folder: str, page: str) -> str:
    """The public URL of a page (an index page is its folder)."""
    if page == "index.html" or page.endswith("/index.html"):
        page = page[: -len("index.html")]
    return f"{SITE_URL}/{folder}{page}"


def app_of(page: str) -> str | None:
    """The app a page belongs to (apps/<app>/...), or None for a page of the site itself."""
    parts = page.split("/")
    return parts[1] if len(parts) > 2 and parts[0] == "apps" else None


def target(path: Path, href: str) -> Path:
    """The file a relative link of the page at path opens (a folder opens its index.html)."""
    found = (path.parent / href.split("#")[0]).resolve()
    return found / "index.html" if found.is_dir() else found


def is_redirect(path: Path) -> bool:
    return path.suffix == ".html" and path.is_file() and bool(REFRESH.search(path.read_text(encoding="utf-8")))


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.lang = None
        self.title = ""
        self.alternates = []  # (hreflang, href) of <link rel="alternate">
        self.switch = []  # (hreflang, href) of <a hreflang> (the language switch)
        self.navs = {}  # class of each <nav> → [href, text] of its links
        self.current = []  # href of the nav items marked aria-current="page"
        self.ids = set()  # id of every element (the targets of #anchors)
        self.images = []  # src of <img>
        self.shots = []  # attributes of each <img> of a screenshot
        self.brand = []  # href of the header's brand link
        self.scripts = []  # src of <script>
        self.auto_lang = False  # the page asks assets/lang.js to pick the reader's language
        self.notes = []  # links inside the translation note (one list per note)
        self._in_title = False
        self._nav = None  # the class of the <nav> being read
        self._in_nav_link = False
        self._note_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "data-auto-lang" in attrs:
            self.auto_lang = True
        if not self._note_depth and "translation-note" in (attrs.get("class") or "").split():
            self.notes.append([])
            self._note_depth = int(tag not in VOID)
        elif self._note_depth and tag not in VOID:
            self._note_depth += 1
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "img" and attrs.get("src"):
            self.images.append(attrs["src"])
            if "/screenshots/" in attrs["src"]:
                self.shots.append(attrs)
        if tag == "html":
            self.lang = attrs.get("lang")
        elif tag == "title":
            self._in_title = True
        elif tag == "nav":
            self._nav = attrs.get("class") or ""
            self.navs.setdefault(self._nav, [])
        elif tag == "script" and attrs.get("src"):
            self.scripts.append(attrs["src"])
        elif tag == "link" and attrs.get("rel") == "alternate":
            self.alternates.append((attrs.get("hreflang"), attrs.get("href")))
        elif tag == "a":
            if attrs.get("hreflang"):
                self.switch.append((attrs["hreflang"], attrs.get("href")))
            if "brand" in (attrs.get("class") or "").split():
                self.brand.append(attrs.get("href"))
            if self._nav is not None and not attrs.get("hreflang"):  # the language switch differs per page
                self._in_nav_link = True
                self.navs[self._nav].append([attrs.get("href"), ""])
                if attrs.get("aria-current") == "page":
                    self.current.append(attrs.get("href"))
            if self._note_depth and attrs.get("href"):
                self.notes[-1].append(attrs["href"])
        for key in ("href", "src"):
            if attrs.get(key) is not None and not (tag == "link" and attrs.get("rel") == "alternate"):
                self.links.append(attrs[key])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self._note_depth and tag not in VOID:
            self._note_depth -= 1

    def handle_endtag(self, tag):
        if self._note_depth and tag not in VOID:
            self._note_depth -= 1
        if tag == "title":
            self._in_title = False
        elif tag == "nav":
            self._nav = None
        elif tag == "a":
            self._in_nav_link = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_nav_link:
            self.navs[self._nav][-1][1] += data.strip()


def app_languages(root: Path) -> set[str]:
    """The languages of the launcher, from the values*/strings.xml of its modules (values is English)."""
    langs = set()
    for name in {strings.parent.name for res in launcher.resources(root) for strings in res.glob("values*/strings.xml")}:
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


def check_app_languages(root: Path = launcher.ROOT) -> list[str]:
    if not launcher.resources(root):
        return []  # the launcher is not checked out next to the site; nothing to compare
    site = {lang.lower() for _, lang in LANGS}
    app = {lang.lower() for lang in app_languages(root)}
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
    for name in ("_config.yml", "_layouts/default.html", "Gemfile", "assets/lang.js", "_data/apps.yml"):
        if not (ROOT / name).is_file():
            problems.append(f"missing source: {name}")
    if (ROOT / OLD_EN[0]).exists():
        problems.append(f"{OLD_EN[0]} should be gone (moved to {OLD_EN[1]}; old URLs redirect)")
    for folder, _ in LANGS:
        for old, new in MOVED.items():
            if (ROOT / folder / old).exists():
                problems.append(f"{folder}{old} should be gone (moved to {folder}{new}; the old URL redirects)")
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


def check_app_icons(root: Path = launcher.ROOT) -> list[str]:
    """The icons of the launcher's editions on the site are the launcher's, exported by scripts/app_icon.py."""
    problems = [f"missing icon: {icon} (export it with scripts/app_icon.py)"
                for icon in EDITION_ICONS if not (ROOT / icon).is_file()]
    if not launcher.resources(root):
        return problems  # the launcher is not checked out next to the site; nothing to compare
    script = ROOT / "scripts" / "app_icon.py"
    if not script.is_file():
        return problems + ["missing scripts/app_icon.py (exports the launcher's icon)"]
    spec = importlib.util.spec_from_file_location("app_icon", script)
    app_icon = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app_icon)
    if missing := app_icon.missing(root):
        return problems + [f"the launcher's icon layer {layer} was not found in {root}" for layer in missing]
    for icon in EDITION_ICONS:
        path = ROOT / icon
        if path.is_file() and path.read_text(encoding="utf-8") != app_icon.export(icon, root):
            problems.append(f"{icon} differs from the launcher's icon; export it again with scripts/app_icon.py")
    return problems


def settings_menu(kotlin: str) -> dict[str, list[str]]:
    """The path of each entry of the launcher's settings menu, as string resource names ({} if it cannot be read)."""
    enums = dict(re.findall(r"^enum class (\w+)\((.*?)^}", kotlin, re.S | re.M))
    title = r"^    ([A-Z_]+)\(\s*R\.string\.(\w+)"
    try:
        categories = dict(re.findall(title, enums["SettingsCategory"], re.M))
        pages = {name: [categories[category], text] for name, text, category in
                 re.findall(title + r",\s*SettingsCategory\.(\w+)", enums["SettingsPage"], re.M)}
        items = {name: pages[page] + [text] for name, text, page in
                 re.findall(title + r",\s*SettingsPage\.(\w+)", enums["SettingsItem"], re.M)}
    except KeyError:
        return {}
    return pages | items


def check_settings_paths(root: Path = launcher.ROOT) -> list[str]:
    """The places of the settings in the pages are those of the launcher's settings menu."""
    problems = []
    menu = launcher.main_file(LAUNCHER_MENU, root)
    entries = settings_menu(menu.read_text(encoding="utf-8")) if menu.is_file() else {}
    if menu.is_file() and not entries:
        problems.append(f"the launcher's settings menu cannot be read: {menu}")
    used = {key for keys in entries.values() for key in keys} | {SEARCH_HINT}
    for folder, lang in LANGS:
        strings = launcher.strings(lang, root) if entries else {}
        missing = used - strings.keys() if entries else set()
        if missing:
            problems.append(f"the launcher has no words in {lang} for {', '.join(sorted(missing))}")
        paths = {name: " › ".join(strings[key] for key in keys) for name, keys in entries.items() if missing.isdisjoint(keys)}
        for page in PAGES:
            path = ROOT / folder / page
            if not path.is_file():
                continue  # check_sources() reports it
            quoted = QUOTED.findall(path.read_text(encoding="utf-8"))
            for old in OLD_SETTINGS[lang]:
                if old in quoted:
                    problems.append(f"{folder}{page}: old settings name {old!r}")
            if not entries:
                continue  # the launcher is not checked out next to the site; nothing to compare
            for words in quoted:
                # With words missing, a right place cannot be told from a wrong one
                if " › " in words and words not in paths.values() and not missing:
                    problems.append(f"{folder}{page}: {words!r} is not in the launcher's settings menu")
            for name in SETTINGS_PATHS.get(page, []):
                if name not in entries:
                    problems.append(f"{folder}{page}: the setting {name} of SETTINGS_PATHS is not in the launcher's settings menu")
                elif name in paths and paths[name] not in quoted:
                    problems.append(f"{folder}{page}: should give the settings path {paths[name]!r}")
            if page.endswith("/faq.html") and SEARCH_HINT in strings and strings[SEARCH_HINT] not in quoted:
                problems.append(f"{folder}{page}: should tell about {strings[SEARCH_HINT]!r}")
    return problems


def webp_size(data: bytes) -> tuple[int, int] | None:
    """The width and height of a WebP image, or None if it is not one."""
    if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None
    if data[12:16] == b"VP8 ":
        return int.from_bytes(data[26:28], "little") & 0x3FFF, int.from_bytes(data[28:30], "little") & 0x3FFF
    if data[12:16] == b"VP8L":
        bits = int.from_bytes(data[21:25], "little")
        return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1
    if data[12:16] == b"VP8X":
        return int.from_bytes(data[24:27], "little") + 1, int.from_bytes(data[27:30], "little") + 1
    return None


def check_screenshots(site: Path = SITE) -> list[str]:
    """The pages show the app in their own language, with an alt text, and the images are light."""
    problems = []
    alts = {}  # (page, name of the image) → alt → the first language with it
    used = set()
    for folder, lang in LANGS:
        for page in PAGES:
            path = site / folder / page
            if not path.is_file():
                continue  # check_site() reports it
            parser = Page()
            parser.feed(path.read_text(encoding="utf-8"))
            wanted = [f"{SCREENSHOT_DIR}/{lang.lower()}/{name}.webp" for name in SCREENSHOTS.get(page, [])]
            found = [target(path, shot["src"]) for shot in parser.shots]
            if found != [(site / src).resolve() for src in wanted]:
                problems.append(f"{folder}{page}: should show the screenshots {wanted}, "
                                f"showed {[shot['src'] for shot in parser.shots]}")
            total = 0
            for index, (shot, image) in enumerate(zip(parser.shots, found)):
                name = f"{folder}{page}: {shot['src']}"
                alt = (shot.get("alt") or "").strip()
                if not alt:
                    problems.append(f"{name}: no alt text")
                same = alts.setdefault((page, image.stem), {}).setdefault(alt, lang)
                if alt and same != lang:
                    problems.append(f"{name}: the alt text is the same as in {same}")
                if (shot.get("loading") == "lazy") != (index > 0):
                    problems.append(f"{name}: only the images after the first should have loading=lazy")
                if not image.is_file():
                    problems.append(f"{name}: no such image (take it with scripts/screenshots.py)")
                    continue
                used.add(image)
                data = image.read_bytes()
                size = webp_size(data)
                if size is None or (shot.get("width"), shot.get("height")) != tuple(map(str, size)):
                    problems.append(f"{name}: width and height should be those of the WebP image {size}")
                total += len(data)
                if len(data) > SCREENSHOT_MAX:
                    problems.append(f"{name}: {len(data) // 1024} KB is too heavy (up to {SCREENSHOT_MAX // 1024} KB)")
            if total > SCREENSHOTS_MAX:
                problems.append(f"{folder}{page}: {total // 1024} KB of screenshots (up to {SCREENSHOTS_MAX // 1024} KB)")
    for image in (site / SCREENSHOT_DIR).rglob("*.*"):
        if image.resolve() not in used:
            problems.append(f"{image.relative_to(site)}: no page shows it")
    return problems


def check_terms(site: Path = SITE) -> list[str]:
    """The built pages, with their alt texts, use the launcher's words."""
    problems = []
    for folder, lang in LANGS:
        for page in PAGES:
            path = site / folder / page
            if not path.is_file():
                continue  # check_site() reports it
            text = path.read_text(encoding="utf-8").lower()
            for word, term in OFF_TERMS.get(lang, {}).items():
                if word in text:
                    problems.append(f"{folder}{page}: {word!r} should be {term!r}, as in the launcher")
    return problems


def plain(html: str) -> str:
    """The text of a piece of HTML, without its tags."""
    return re.sub(r"<[^>]+>", "", html)


def check_apk_supporters() -> list[str]:
    """The app pages offer the APK edition only to the project's supporters."""
    problems = []
    for folder, lang in LANGS:
        supporters, preparing, donation = SUPPORT_WORDS[lang]
        index, faq = (f"{folder}apps/indigo-launcher/{page}" for page in ("index.html", "faq.html"))
        texts = {name: (ROOT / name).read_text(encoding="utf-8") for name in (index, faq) if (ROOT / name).is_file()}
        for name, text in texts.items():
            if found := re.search(donation, plain(text), re.I):
                problems.append(f"{name}: says {found.group(0)!r}; the APK edition is for support, not a donation")
        if index in texts:
            parts = re.findall(r"<(?:p|h2|th)\b[^>]*>(.*?)</(?:p|h2|th)>", texts[index], re.S)
            for part in map(plain, parts):
                if "APK" in part and supporters not in part.lower():
                    problems.append(f"{index}: should say the APK is for supporters ({supporters!r}): {part!r}")
            if 'href="faq.html#sideload-support"' not in texts[index]:
                problems.append(f"{index}: should link to faq.html#sideload-support (how to get the APK)")
        if faq in texts:
            heading = re.search(r'<h2 id="sideload">(.*?)</h2>', texts[faq])
            if not heading or supporters not in heading.group(1).lower():
                problems.append(f"{faq}: the heading of the APK edition should name supporters ({supporters!r})")
            for question in APK_QUESTIONS:
                part = re.search(rf'<details id="{question}">(.*?)</details>', texts[faq], re.S)
                answer = part and re.search(r"<p>.*</p>", part.group(1), re.S)
                if not answer:
                    problems.append(f"{faq}: no question about the APK edition with id={question!r}")
                elif supporters not in plain(answer.group(0)).lower():
                    problems.append(f"{faq}: #{question} should name supporters ({supporters!r})")
                elif question == "sideload-support" and preparing not in plain(answer.group(0)).lower():
                    problems.append(f"{faq}: #{question} should say it is {preparing!r} (no support page yet)")
    return problems


def in_folder(base: Path, path: Path) -> str:
    """The path of a built file from a language's folder (to compare links across subfolders)."""
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return "../" + path.as_posix()  # outside the language's folder


def check_page(name: str, path: Path, folder: str, page: str, lang: str) -> tuple[list[str], dict]:
    """Checks one built page; returns the problems and its navigations (class → [(page, text)])."""
    problems = []
    base = (SITE / folder).resolve()
    text = path.read_text(encoding="utf-8")
    parser = Page()
    parser.feed(text)
    if parser.lang != lang:
        problems.append(f"{name}: <html lang> should be {lang!r}, was {parser.lang!r}")
    owner = "Indigo Launcher" if app_of(page) == "indigo-launcher" else "Indigo Box"
    if owner not in parser.title:
        problems.append(f"{name}: <title> should name {owner}, was {parser.title!r}")

    expected = {other: url_of(other_folder, page) for other_folder, other in LANGS}
    expected["x-default"] = url_of("", page)
    found = dict(parser.alternates)
    if found != expected or len(parser.alternates) != len(expected):
        problems.append(f"{name}: <link rel=alternate> should be {expected}, was {parser.alternates}")

    switch = {hreflang: target(path, href or "") for hreflang, href in parser.switch}
    for other_folder, other in LANGS:
        if other == lang:
            continue
        if switch.get(other) != (SITE / other_folder / page).resolve():
            problems.append(f"{name}: no language switch to {other_folder}{page} (hreflang={other})")

    if [in_folder(base, target(path, href or "")) for href in parser.brand] != ["index.html"]:
        problems.append(f"{name}: the brand in the header should link to {folder}index.html, was {parser.brand}")
    navs = {cls: [(in_folder(base, target(path, href or "")), words) for href, words in items]
            for cls, items in parser.navs.items()}
    site_nav = [href for href, _ in navs.get("site-nav", [])]
    if site_nav != SITE_NAV:
        problems.append(f"{name}: <nav class=site-nav> should link to {SITE_NAV}, linked {site_nav}")
    app = app_of(page)
    app_nav = [href for href, _ in navs.get("app-nav", [])]
    wanted_app_nav = [f"apps/{app}/{item}" for item in APP_PAGES] if app else []
    if app_nav != wanted_app_nav:
        problems.append(f"{name}: <nav class=app-nav> should link to {wanted_app_nav}, linked {app_nav}")
    in_nav = [href for items in navs.values() for href, _ in items]
    expected_current = [page] * in_nav.count(page)
    current = [in_folder(base, target(path, href or "")) for href in parser.current]
    if current != expected_current:
        problems.append(f"{name}: aria-current should mark {expected_current}, marked {current}")

    if not any((path.parent / src).resolve() == (SITE / "assets/lang.js").resolve() for src in parser.scripts):
        problems.append(f"{name}: does not load assets/lang.js")
    is_top = folder + page == "index.html"
    if parser.auto_lang != is_top:
        problems.append(f"{name}: data-auto-lang should be {'on' if is_top else 'off'} (only the top page picks a language)")

    if page == "index.html":
        links = {in_folder(base, target(path, href)) for href in parser.links if not re.match(r"^(https?:|mailto:|#)", href)}
        images = {target(path, src) for src in parser.images}
        for app_name, icon in APP_ICONS.items():
            if f"apps/{app_name}/index.html" not in links:
                problems.append(f"{name}: the top page should link to apps/{app_name}/")
            if (SITE / icon).resolve() not in images:
                problems.append(f"{name}: the top page should show the icon of {app_name} ({icon})")

    if page == EDITIONS_PAGE:
        editions = [(SITE / icon).resolve() for icon in EDITION_ICONS]
        # The free edition's icon is also in the navigation of the app
        shown = [image for image in (target(path, src) for src in parser.images) if image in editions]
        if shown[-len(editions):] != editions:
            problems.append(f"{name}: the page should show the icons of the editions, in order")

    if lang == ORIGINAL:
        if parser.notes:
            problems.append(f"{name}: the original has a translation note")
    elif len(parser.notes) != 1:
        problems.append(f"{name}: should have one translation note (AI translation), had {len(parser.notes)}")
    elif page == PRIVACY:
        original = (SITE / PRIVACY).resolve()
        if not any(target(path, href) == original for href in parser.notes[0]):
            problems.append(f"{name}: the translation note should link to the original {PRIVACY}")

    mails = [link for link in parser.links if link.startswith("mailto:")]
    if page in MAIL_PAGES and not mails:
        problems.append(f"{name}: no mailto: link to the contact address")
    for mail in mails:
        if not EMAIL.match(mail):
            problems.append(f"{name}: bad mailto: link {mail!r}")
    for link in parser.links:
        if re.match(r"^(https?:|mailto:)", link):
            continue
        if not link:
            problems.append(f"{name}: empty link")
            continue
        opened = target(path, link) if not link.startswith("#") else path.resolve()
        if not opened.exists():
            problems.append(f"{name}: broken link {link}")
        elif is_redirect(opened):
            problems.append(f"{name}: link {link} goes through a redirect; link to the new URL")
        elif "#" in link and opened.suffix == ".html":
            anchor = link.split("#", 1)[1]
            other = Page()
            other.feed(opened.read_text(encoding="utf-8"))
            if anchor and anchor not in other.ids:
                problems.append(f"{name}: link {link}: no id={anchor!r} there")
    for match in PLACEHOLDER.finditer(text):
        problems.append(f"{name}: leftover placeholder {match.group(0)}")
    return problems, navs


def redirects() -> dict[str, str]:
    """The old URLs (paths in _site/) and the URL each must send the reader to."""
    found = {}
    for folder, _ in LANGS:
        for old, new in MOVED.items():
            found[folder + old] = url_of(folder, new)
    old_en, new_en = OLD_EN
    for page in ("index.html", "contact.html", *MOVED):
        found[old_en + page] = url_of(new_en, MOVED.get(page, page))
    return found


def check_redirects() -> list[str]:
    """The old URLs still work: each sends the reader straight to the page's new URL."""
    problems = []
    for old, new in redirects().items():
        path = SITE / old
        if not path.is_file():
            problems.append(f"missing redirect: _site/{old}")
            continue
        refresh = REFRESH.search(path.read_text(encoding="utf-8"))
        if not refresh or refresh.group(1) != new:
            problems.append(f"{old}: should redirect to {new}, was {refresh and refresh.group(1)}")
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


def check_updates(text: str) -> list[str]:
    """updates.json is what the launcher can read: a broken file means nobody hears of a new version."""
    try:
        file = json.loads(text)
        apk = file["apk"]
        code, name, changes = apk["versionCode"], apk["versionName"], apk["changes"]
    except (ValueError, KeyError, TypeError) as error:
        return [f"{UPDATES}: cannot be read ({error!r})"]
    problems = []
    if file.get("format") != 1:
        problems.append(f"{UPDATES}: format should stay 1 (released launchers read only that; add new keys instead)")
    if type(code) is not int or code < 1:
        problems.append(f"{UPDATES}: versionCode should be a positive integer, was {code!r}")
    if not isinstance(name, str) or not re.fullmatch(r"[0-9A-Za-z.+-]{1,30}", name):
        problems.append(f"{UPDATES}: bad versionName {name!r}")
    for folder, _ in LANGS:
        if changes not in PAGES or not (SITE / folder / changes).is_file():
            problems.append(f"{UPDATES}: changes should be a page of every language, no {folder}{changes}")
        if not (SITE / folder / GET_PAGE).is_file():
            continue  # check_site() reports it
        page = Page()
        page.feed((SITE / folder / GET_PAGE).read_text(encoding="utf-8"))
        if GET_ID not in page.ids:
            problems.append(f"{folder}{GET_PAGE}: no id={GET_ID!r} (the launcher opens it to get the new APK)")
    pages = {lang.lower(): alerts.explained((SITE / folder / SAFETY).read_text(encoding="utf-8"))
             for folder, lang in LANGS if (SITE / folder / SAFETY).is_file()}
    problems += [f"{UPDATES}: {problem}" for problem in alerts.check_alerts(file, [lang.lower() for _, lang in LANGS], pages)]
    safety = launcher.main_file(LAUNCHER_SAFETY)
    if safety.is_file():
        destinations = alerts.launcher_destinations(safety.read_text(encoding="utf-8"))
        if destinations != alerts.DESTINATIONS:
            problems.append(f"scripts/alerts.py: DESTINATIONS should be those of the launcher {destinations}")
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
            found, navs[page] = check_page(folder + page, path, folder, page, lang)
            problems += found
        for page, nav in navs.items():
            top = navs.get("index.html", {})
            if nav.get("site-nav") != top.get("site-nav"):
                problems.append(f"{folder}{page}: <nav class=site-nav> differs from {folder}index.html")
            app = app_of(page)
            first = navs.get(f"apps/{app}/index.html", {})
            if app and nav.get("app-nav") != first.get("app-nav"):
                problems.append(f"{folder}{page}: <nav class=app-nav> differs from {folder}apps/{app}/index.html")
    if (SITE / UPDATES).is_file():
        problems += check_updates((SITE / UPDATES).read_text(encoding="utf-8"))
    else:
        problems.append(f"missing _site/{UPDATES}")
    return problems + check_redirects() + check_lang_js()


def skipped(root: Path = launcher.ROOT) -> list[str]:
    """What the checks could not compare, because a part of the launcher is not there."""
    resources = launcher.resources(root)
    parts = (
        (resources[0] if resources else root / "app" / "src" / "main" / "res", "the languages and the icon"),
        (launcher.main_file(LAUNCHER_MENU, root), "the places of the settings"),
        (launcher.main_file(LAUNCHER_SAFETY, root), "the pages the safety warnings may link to"),
    )
    return [f"skipped: {what} were not compared with the launcher: no {path} "
            f"(give the launcher's folder in {launcher.VARIABLE})" for path, what in parts if not path.exists()]


def check() -> list[str]:
    return (launcher.problems() + check_sources() + check_app_languages() + check_app_icons() + check_settings_paths() + check_apk_supporters()
            + check_site() + check_screenshots(SITE) + check_terms(SITE))


def main() -> int:
    found = check()
    for line in skipped() + found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
