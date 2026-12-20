#!/usr/bin/env python3
"""Check the static site: every page exists in both languages, internal links resolve,
each page links to its other-language twin, and no unexpected placeholder text is left.

Run from anywhere: python3 scripts/check.py  (exits 1 and prints problems on failure)
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["index.html", "faq.html", "privacy.html", "contact.html"]
# Placeholders that are allowed until the owner decides them (see README.md)
ALLOWED_PLACEHOLDERS = {"CONTACT_EMAIL", "FEEDBACK_FORM_URL"}
PLACEHOLDER = re.compile(
    r"\{\{([A-Z_]+)\}\}"  # {{NAME}}
    r"|<[^>a-zA-Z/!]*[\u3040-\u30ff\u4e00-\u9fff][^>]*>"  # <日本語の仮置き>
    r"|&lt;[^&]*[\u3040-\u30ff\u4e00-\u9fff][^&]*&gt;"  # the same, HTML-escaped
)


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.lang = None
        self.has_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html":
            self.lang = attrs.get("lang")
        if tag == "title":
            self.has_title = True
        for key in ("href", "src"):
            if attrs.get(key):
                self.links.append(attrs[key])


def check(release: bool = False) -> list[str]:
    """[release] のときは、決まっていない仮置き (ALLOWED_PLACEHOLDERS) も残っていれば問題にする (公開する前の検査)"""
    allowed = set() if release else ALLOWED_PLACEHOLDERS
    problems = []
    for lang_dir, lang in (("", "ja"), ("en/", "en")):
        for page in PAGES:
            path = ROOT / lang_dir / page
            if not path.is_file():
                problems.append(f"missing page: {lang_dir}{page}")
                continue
            text = path.read_text(encoding="utf-8")
            parser = Links()
            parser.feed(text)
            if parser.lang != lang:
                problems.append(f"{lang_dir}{page}: <html lang> should be {lang!r}, was {parser.lang!r}")
            if not parser.has_title:
                problems.append(f"{lang_dir}{page}: no <title>")
            twin = ("en/" + page) if lang == "ja" else ("../" + page)
            if twin not in parser.links:
                problems.append(f"{lang_dir}{page}: no link to the other language ({twin})")
            for link in parser.links:
                if re.match(r"^(https?:|mailto:|#|\{\{)", link):
                    continue
                target = (path.parent / link.split("#")[0]).resolve()
                if not target.exists():
                    problems.append(f"{lang_dir}{page}: broken link {link}")
            for match in PLACEHOLDER.finditer(text):
                name = match.group(1)
                if name not in allowed:
                    problems.append(f"{lang_dir}{page}: leftover placeholder {match.group(0)}")
    return problems


if __name__ == "__main__":
    found = check(release="--release" in sys.argv[1:])
    for problem in found:
        print(problem)
    sys.exit(1 if found else 0)
