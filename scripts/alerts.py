#!/usr/bin/env python3
"""Check the safety warnings ("alerts") of apps/indigo-launcher/updates.json, which the launcher
reads to warn the people who use a version with a security risk (its SafetyWarnings.kt). The
launcher silently skips what it cannot use, so a mistake here means nobody is warned.
README.md tells how to write an alert. scripts/check.py runs this on the built site.
"""
import datetime
import re
from html.parser import HTMLParser

KINDS = ("security", "dataLoss", "defect")
HARMS = ("none", "reported", "unknown")
KEYS = {"id", "kind", "play", "apk", "harm", "links", "texts"}
MAX_TEXT, MAX_NAME, MAX_LINKS = 600, 80, 3
# The only pages the dialog links to (host, start of the path): the same as the launcher's list
DESTINATIONS = [
    ("jvn.jp", "/"),
    ("jvndb.jvn.jp", "/"),
    ("nvd.nist.gov", "/vuln/detail/"),
    ("www.cve.org", "/CVERecord"),
    ("source.android.com", "/docs/security/"),
    ("github.com", "/advisories/"),
]
URL = re.compile(r"https://([a-z0-9.-]+)(/[A-Za-z0-9/._~-]*)(\?[A-Za-z0-9=&._-]*)?")
UNUSABLE = re.compile(r"[\u0000-\u0009\u000b-\u001f\u007f-\u009f\u200e\u200f\u202a-\u202e\u2066-\u2069]")


def allowed(url) -> bool:
    match = URL.fullmatch(url) if isinstance(url, str) else None
    if not match or {".", ".."} & set(match[2].split("/")):
        return False
    return any(match[1] == host and match[2].startswith(path) for host, path in DESTINATIONS)


def utf16_length(text: str) -> int:
    """The length as the launcher (Kotlin) counts it: characters outside the BMP, such as emoji, are two."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def text_problem(text, longest: int) -> str | None:
    if not isinstance(text, str) or not text.strip():
        return "is missing"
    if utf16_length(text) > longest:
        return f"is longer than {longest} characters (an emoji counts as two)"
    if UNUSABLE.search(text) or re.search(r"</?[a-zA-Z]", text):
        return "has control characters or HTML (it is shown as plain text)"
    return None


def check_range(key: str, value, apk) -> list[str]:
    if not isinstance(value, dict):
        return [f"{key} should be an object"]
    problems = []
    first, last, name = value.get("from"), value.get("to"), value.get("fixedName")
    offered = apk.get("versionCode", 0)
    if type(first) is not int or type(last) is not int or not 1 <= first <= last:
        problems.append(f"{key}: from and to should be versionCodes, was {first!r}..{last!r}")
    elif key == "apk" and type(offered) is int and last >= offered:  # check.py reports a wrong type
        problems.append(f"apk: version {last} is affected, but apk.versionCode offers no newer one yet")
    if not isinstance(name, str) or not re.fullmatch(r"[0-9A-Za-z.+-]{1,30}", name):
        problems.append(f"{key}: bad fixedName {name!r}")
    return problems


def check_harm(harm, today: datetime.date) -> list[str]:
    if not isinstance(harm, dict):
        return ["harm is missing"]
    problems = []
    if harm.get("status") not in HARMS:
        problems.append(f"harm.status should be one of {HARMS}, was {harm.get('status')!r}")
    checked = harm.get("checked")
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", checked):
            raise ValueError
        if datetime.date.fromisoformat(checked) > today:
            problems.append(f"harm.checked is in the future: {checked}")
    except (TypeError, ValueError):
        problems.append(f"harm.checked should be the date it was checked (YYYY-MM-DD), was {checked!r}")
    return problems


def check_texts(name: str, texts, parts: dict[str, int], langs: list[str]) -> list[str]:
    """texts gives each of the parts in every language; parts are the keys and their longest length."""
    if not isinstance(texts, dict):
        return [f"{name} is missing"]
    problems = [f"{name}: unknown language {lang!r}" for lang in texts if lang not in langs]
    for lang in langs:
        for part, longest in parts.items():
            text = texts.get(lang)
            if part:
                text = text.get(part) if isinstance(text, dict) else None
            if problem := text_problem(text, longest):
                problems.append(f"{name}.{lang}{'.' + part if part else ''} {problem}")
    return problems


def check_alert(alert: dict, langs: list[str], pages: dict[str, dict[str, bool]], apk: dict, today) -> list[str]:
    problems = [f"unknown key {key!r}" for key in alert if key not in KEYS]
    name = alert.get("id")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", name):
        return problems + [f"bad id {name!r} (lower-case letters, digits and -)"]
    if alert.get("kind") not in KINDS:
        problems.append(f"kind should be one of {KINDS}, was {alert.get('kind')!r}")
    ranges = [key for key in ("play", "apk") if key in alert]
    if not ranges:
        problems.append("affects no version (play or apk)")
    for key in ranges:
        problems += check_range(key, alert[key], apk)
    problems += check_harm(alert.get("harm"), today)
    problems += check_texts("texts", alert.get("texts"), {"risk": MAX_TEXT, "cause": MAX_TEXT}, langs)
    links = alert.get("links", [])
    if not isinstance(links, list):
        problems.append("links should be a list")
        links = []
    if len(links) > MAX_LINKS:
        problems.append(f"has {len(links)} links (up to {MAX_LINKS}; put the others on the page)")
    for index, link in enumerate(links):
        if not isinstance(link, dict):
            problems.append(f"links[{index}] should be an object")
            continue
        if not allowed(link.get("url")):
            problems.append(f"links[{index}]: the launcher does not link to {link.get('url')!r} (put it on the page)")
        problems += check_texts(f"links[{index}].name", link.get("name"), {"": MAX_NAME}, langs)
    for lang in langs:
        if name not in pages.get(lang, {}):
            problems.append(f"the {lang} safety.html has no <section id={name!r}>")
        elif isinstance(alert.get("harm"), dict) and alert["harm"].get("status") == "reported" \
                and not links and not pages[lang][name]:
            problems.append(f"harm is reported, but neither links nor the {lang} safety.html has related information")
    return problems


def check_alerts(file: dict, langs: list[str], pages: dict[str, dict[str, bool]],
                 today: datetime.date | None = None) -> list[str]:
    """file is updates.json; langs are the keys of the texts (the languages in lower case); pages
    gives explained() of the safety.html of each language."""
    today = today or datetime.date.today()
    alerts = file.get("alerts")
    if not isinstance(alerts, list) or not all(isinstance(alert, dict) for alert in alerts):
        return ["alerts should be a list of alerts ([] if there is none)"]
    problems = []
    for index, alert in enumerate(alerts):
        problems += [f"alerts[{index}] {problem}" for problem in check_alert(alert, langs, pages, file.get("apk", {}), today)]
    ids = [str(alert.get("id")) for alert in alerts]
    problems += [f"alerts: id {name!r} is used twice" for name in sorted(set(ids)) if ids.count(name) > 1]
    return problems


class _Sections(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = {}
        self._section = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "section" and attrs.get("id"):
            self._section = attrs["id"]
            self.found[self._section] = False
        elif tag == "a" and self._section and (attrs.get("href") or "").startswith("https://"):
            self.found[self._section] = True

    def handle_endtag(self, tag):
        if tag == "section":
            self._section = None


def explained(html: str) -> dict[str, bool]:
    """The alerts a safety.html explains (<section id>), and whether each links to another site."""
    parser = _Sections()
    parser.feed(html)
    return parser.found


def launcher_destinations(kotlin: str) -> list[tuple[str, str]]:
    """The destinations in the launcher's SafetyWarnings.kt ([] if there is none)."""
    found = re.search(r"DESTINATIONS = listOf\((.*?)^\s*\)", kotlin, re.S | re.M)
    return re.findall(r'"([^"]+)" to "([^"]+)"', found[1]) if found else []
