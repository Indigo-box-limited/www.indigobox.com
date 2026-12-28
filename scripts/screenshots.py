#!/usr/bin/env python3
"""Take the screenshots of Indigo Launcher for the site, in every language of the site.

Starts the app as newly installed (the free version), chooses its home presets as a new user does and
saves the screens as assets/screenshots/<app>/<lang>/<name>.webp. Only what a fresh emulator has is
shown: no account, contacts, events or notifications.

Needs a rooted (google_apis) emulator with the launcher's store debug APK installed and a network (the
weather), adb, and Pillow. Run from anywhere:
  python3 scripts/screenshots.py emulator-5554            (every language)
  python3 scripts/screenshots.py emulator-5554 ja en      (some languages)
"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from PIL import Image, ImageChops, ImageStat

import launcher

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "screenshots" / "indigo-launcher"
ADB = Path(os.environ.get("ANDROID_HOME", Path.home() / "Android/Sdk")) / "platform-tools" / "adb"
APP = "com.indigobox.flexiblelauncher"
DATA = f"/data/data/{APP}"
WIDTH = 540  # of the saved image (px); half of the emulator's screen
QUALITY = 80
CLOCK = "10:10"  # the time in the screenshots

GOOGLE = "com.google.android"
APPS = {
    "mail": f"{GOOGLE}.gm/{GOOGLE}.gm.ConversationListActivityGmail",
    "contacts": f"{GOOGLE}.contacts/com.android.contacts.activities.PeopleActivity",
    "chrome": "com.android.chrome/com.google.android.apps.chrome.Main",
    "calendar": f"{GOOGLE}.calendar/com.android.calendar.AllInOneActivity",
    "camera": "com.android.camera2/com.android.camera.CameraLauncher",
    "photos": f"{GOOGLE}.apps.photos/{GOOGLE}.apps.photos.home.HomeActivity",
    "maps": f"{GOOGLE}.apps.maps/{GOOGLE}.maps.MapsActivity",
    "music": f"{GOOGLE}.apps.youtube.music/{GOOGLE}.apps.youtube.music.activities.MusicActivity",
    "youtube": f"{GOOGLE}.youtube/{GOOGLE}.youtube.app.honeycomb.Shell$HomeActivity",
    "drive": f"{GOOGLE}.apps.docs/{GOOGLE}.apps.docs.app.NewMainProxyActivity",
    "clock": f"{GOOGLE}.deskclock/com.android.deskclock.DeskClock",
    "files": f"{GOOGLE}.documentsui/com.android.documentsui.LauncherActivity",
}
ADDED_WORKSPACES = [  # id, built-in wallpaper, apps
    ("work", "PAPER", ["mail", "calendar", "drive", "contacts", "files", "chrome"]),
    ("weekend", "GEOMETRY", ["youtube", "music", "photos", "camera", "maps", "clock"]),
]

# lang (the folder of the images): Android locale, names of the workspaces, the weather's city (as typed, as found) and its time zone
LANGS = {
    "ja": ("ja-JP", ["ホーム", "仕事", "休日"], ("Tokyo", "東京都, 日本"), "Asia/Tokyo"),
    "en": ("en-US", ["Home", "Work", "Weekend"], ("London", "London, England, United Kingdom"), "Europe/London"),
    "zh-CN": ("zh-Hans-CN", ["主页", "工作", "周末"], ("Shanghai", "上海, 上海市, 中国"), "Asia/Shanghai"),
    "ko": ("ko-KR", ["홈", "업무", "주말"], ("Seoul", "서울특별시, 대한민국"), "Asia/Seoul"),
    "es": ("es-ES", ["Inicio", "Trabajo", "Finde"], ("Madrid", "Madrid, Comunidad Autónoma de Madrid, España"), "Europe/Madrid"),
    "pt": ("pt-BR", ["Início", "Trabalho", "Folga"], ("Sao Paulo", "São Paulo, Brasil"), "America/Sao_Paulo"),
    "hi": ("hi-IN", ["होम", "काम", "छुट्टी"], ("New Delhi", "नई दिल्ली, दिल्ली, भारत"), "Asia/Kolkata"),
}


def date_in(zone: str, now: datetime) -> str:
    """The day in a time zone at the time of the screenshots, as the date command takes it."""
    return f"{now.astimezone(ZoneInfo(zone)):%m%d{CLOCK.replace(':', '')}%Y}"


def argb(color: int) -> int:
    return color - (1 << 32) if color >= 1 << 31 else color


class Device:
    def __init__(self, serial: str):
        self.serial = serial
        self.zone = "UTC"  # of the weather's city, whose days the forecast has

    def adb(self, *args, data: bytes | None = None) -> bytes:
        return subprocess.run([ADB, "-s", self.serial, *args], input=data, check=True, stdout=subprocess.PIPE).stdout

    def sh(self, command: str, data: bytes | None = None) -> str:
        return self.adb("shell", command, data=data).decode()

    def write(self, path: str, data: bytes):
        self.adb("exec-in", f"cat > '{path}'", data=data)

    def texts(self) -> list[tuple[str, tuple[int, int]]]:
        """The words on the screen (text or description) and the middle of each."""
        xml = self.sh("rm -f /data/local/tmp/ui.xml; uiautomator dump /data/local/tmp/ui.xml >/dev/null 2>&1; cat /data/local/tmp/ui.xml 2>/dev/null; true")
        if not xml:
            return []  # the screen is still moving
        root = ElementTree.fromstring(xml)
        found = []
        for node in root.iter("node"):
            left, top, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
            if node.get("resource-id") == "android:id/aerr_wait":  # "not responding" on a busy computer: wait
                self.sh(f"input tap {(left + right) // 2} {(top + bottom) // 2}")
                return []
            for words in {node.get("text"), node.get("content-desc")} - {""}:
                found.append((words, ((left + right) // 2, (top + bottom) // 2)))
        return found

    def tap(self, words: str, timeout: float = 120):
        end = time.time() + timeout
        while time.time() < end:
            places = [place for text, place in self.texts() if text == words]
            if places:
                x, y = places[0]
                self.sh(f"input tap {x} {y}")
                return
            time.sleep(0.5)
        raise SystemExit(f"{words!r} is not on the screen: {[text for text, _ in self.texts()]}")

    def wait(self, words: str, timeout: float = 120) -> list[str]:
        """Waits for the words (or a part of them) and returns all the words on the screen then."""
        end = time.time() + timeout
        while time.time() < end:
            texts = [text for text, _ in self.texts()]
            if any(words in text for text in texts):
                return texts
            time.sleep(0.5)
        raise SystemExit(f"{words!r} did not appear")

    def swipe(self, points: str, words: str):
        """Swipes until the words are on the screen; a busy emulator misses some swipes, or takes them for a tap."""
        for _ in range(8):
            if APP not in self.sh("dumpsys window | grep mCurrentFocus"):
                self.sh("input keyevent BACK")  # out of the app that the tap opened
                time.sleep(4)
            self.sh(f"input swipe {points} 300")
            for _ in range(5):  # one swipe too many would move what has come up
                time.sleep(4)
                texts = [text for text, _ in self.texts()]
                if words in texts:
                    return
        raise SystemExit(f"swiping {points} did not show {words!r}")

    def set_clock(self):
        self.sh(f"settings put global auto_time 0; settings put global auto_time_zone 0; cmd alarm set-timezone {self.zone} >/dev/null")
        self.sh(f"date {date_in(self.zone, datetime.now(timezone.utc))} >/dev/null")

    def status_bar(self):
        """A calm status bar: the time of the screenshots, full battery and no notifications."""
        self.sh("settings put global sysui_demo_allowed 1")
        for command in ("enter", f"clock -e hhmm {CLOCK.replace(':', '')}", "battery -e level 100 -e plugged false",
                        "network -e wifi show -e level 4 -e fully true", "network -e mobile hide",
                        "notifications -e visible false"):
            self.sh(f"am broadcast -a com.android.systemui.demo -e command {command} >/dev/null")
        self.sh("cmd statusbar send-disable-flag notification-icons")

    def rotate(self, landscape: bool):
        self.sh(f"settings put system accelerometer_rotation 0; settings put system user_rotation {int(landscape)}")

    def settings(self, page: str):
        self.sh(f"am start -S -n {APP}/.SettingsActivity --es settings_page {page} >/dev/null")

    def screen(self) -> Image.Image:
        """The screen once it has stopped moving (and is not a window that is not drawn yet)."""
        before = None
        for _ in range(30):
            image = Image.open(BytesIO(self.adb("exec-out", "screencap", "-p"))).convert("RGB")
            # small changes, such as the network speed, do not matter
            same = before is not None and before.size == image.size and max(ImageStat.Stat(ImageChops.difference(before, image)).mean) < 0.3
            if same and max(high for _, high in image.resize((54, 54)).crop((0, 5, 54, 50)).getextrema()) > 60:
                return image
            before = image
            time.sleep(1.5)
        raise SystemExit("the screen does not settle")

    def save(self, lang: str, name: str):
        for _ in range(5):
            self.set_clock()
            time.sleep(5)
            image = self.screen()
            if self.sh("date +%H:%M").strip() == CLOCK:
                break
        else:
            raise SystemExit("the minute passed before the screen settled")
        width = WIDTH if image.width < image.height else WIDTH * image.width // image.height
        path = OUT / lang.lower() / f"{name}.webp"
        path.parent.mkdir(parents=True, exist_ok=True)
        image.resize((width, image.height * width // image.width), Image.Resampling.LANCZOS).save(path, "WEBP", quality=QUALITY, method=6)
        print(f"{path.relative_to(ROOT)}: {path.stat().st_size // 1024} KB", flush=True)


def write_prefs(device: Device, name: str, data: bytes):
    """Replaces a preference file of the app, with the app stopped."""
    path = f"{DATA}/shared_prefs/{name}.xml"
    device.sh(f"am force-stop {APP}")
    device.write(path, data)
    device.sh(f"chown $(stat -c %U:%G {DATA}/files) {path}; chmod 660 {path}; restorecon {path} 2>/dev/null")


def change_json(device: Device, name: str, key: str, change):
    """Changes the JSON of one entry of a preference file; the other entries stay as they are."""
    device.sh(f"am force-stop {APP}")  # it must not save between the reading and the writing
    root = ElementTree.fromstring(device.adb("exec-out", "cat", f"{DATA}/shared_prefs/{name}.xml"))
    entry = root.find(f"string[@name='{key}']")
    entry.text = json.dumps(change(json.loads(entry.text)), ensure_ascii=False)
    write_prefs(device, name, ElementTree.tostring(root, encoding="utf-8", xml_declaration=True))


def change_settings(device: Device, **values):
    """Changes some of the launcher's settings, which the home shows when it starts again."""
    change_json(device, "launcher", "settings", lambda settings: settings | values)


def stop_wallpaper_guide(device: Device):
    """Keeps the launcher from suggesting its live wallpaper over the home when the workspace changes."""
    write_prefs(device, "live_wallpaper_prompt", b'<map><boolean name="never" value="true" /></map>')


def add_workspaces(device: Device, names: list[str]):
    """Names the workspace of the preset and adds the others, with apps on a built-in wallpaper."""
    added = [{"id": key, "name": name, "screens": [{"id": key, "background": {"type": "BUILT_IN", "builtIn": wallpaper}}]}
             for (key, wallpaper, _), name in zip(ADDED_WORKSPACES, names[1:])]
    apps = [{"id": f"{key}-{name}", "key": APPS[name], "rect": {"col": col, "row": 9, "spanX": 1, "spanY": 1}, "workspaceId": key}
            for key, _, names_of_apps in ADDED_WORKSPACES for col, name in enumerate(names_of_apps)]
    change_json(device, "launcher", "settings",
                lambda settings: settings | {"workspaces": [settings["workspaces"][0] | {"name": names[0]}, *added]})
    change_json(device, "widgets", "apps", lambda placed: placed + apps)


def fresh_start(device: Device):
    """Starts the app as newly installed, allowed to place widgets and with nothing to ask about the location."""
    device.sh(f"pm clear {APP} >/dev/null; appwidget grantbind --package {APP} --user 0")
    device.sh(f"pm grant {APP} android.permission.ACCESS_COARSE_LOCATION")
    device.sh(f"cmd package set-home-activity {APP}/.MainActivity >/dev/null; input keyevent WAKEUP; wm dismiss-keyguard; input keyevent HOME")


def choose_preset(device: Device, words: dict[str, str], preset: str, city: tuple[str, str]):
    """Goes through the screens of the first start: the preset, the weather's city and the confirmation."""
    name = words[f"home_preset_{preset}"]
    typed, found = city
    if name not in device.wait(words["home_preset_first_title"]):
        device.swipe("900 1100 150 1100", name)
    device.tap(name)
    device.tap(words["home_preset_next"])
    device.tap(words["weather_widget_search_place"])
    device.sh(f"input text {typed.replace(' ', '%s')}")
    device.tap(found)
    device.tap(words["home_preset_next"])
    device.tap(words["home_preset_first_confirm_ok"])


def show_home(device: Device):
    """Goes home and waits until the weather has come (the other widgets need a little longer)."""
    device.set_clock()
    device.sh("input keyevent HOME")
    device.wait("°/")  # the highest and the lowest temperature of a day
    time.sleep(5)


def capture(device: Device, lang: str):
    words = launcher.strings(lang)
    locale, workspaces, city, device.zone = LANGS[lang]
    device.sh(f"cmd locale set-device-locale {locale}")
    device.status_bar()

    for preset in ("widgets", "theme", "home"):  # the other screens are of the last one
        fresh_start(device)
        choose_preset(device, words, preset, city)
        show_home(device)
        device.save(lang, preset)

    device.swipe("540 850 540 250", words["search_apps"])  # up from the weather
    device.save(lang, "drawer")
    device.tap(words["search_apps"])
    device.sh("input text ma")
    time.sleep(4)
    device.save(lang, "search")
    show_home(device)
    device.tap(words["home_preset_tab_fun"])
    time.sleep(3)
    device.save(lang, "tabs")

    device.settings("COLORS_AND_THEMES")
    device.tap(words["launcher_settings_menu"])
    time.sleep(2)
    device.save(lang, "settings")

    change_settings(device, homeOrientation="FOLLOW_DEVICE", generatedIcons={
        "shape": "SQUIRCLE", "style": "SILHOUETTE", "tint": "CUSTOM", "customColor": argb(0xFF3F51B5)},
        customIcons={APPS[name]: {"method": "FOREGROUND"} for name in ("camera", "files")})
    show_home(device)
    device.save(lang, "icons")

    change_settings(device, generatedIcons=None, customIcons={}, gestures={"DOCK_HANDLE_UP": {"type": "MANAGE_WORKSPACES"}})
    show_home(device)
    device.rotate(True)
    time.sleep(6)
    device.save(lang, "landscape")
    device.rotate(False)

    add_workspaces(device, workspaces)
    stop_wallpaper_guide(device)
    show_home(device)
    device.swipe("540 2083 540 1500", words["settings_item_workspace_manager"])  # up from the dock's handle
    time.sleep(5)
    device.save(lang, "workspaces")


def prepare(device: Device):
    """Makes the emulator patient (a busy computer must not stop the apps) and quiet."""
    while device.sh("id -u").strip() != "0":
        subprocess.run([ADB, "-s", device.serial, "root"], stdout=subprocess.DEVNULL)  # fails now and then right after the start
        time.sleep(5)
        device.adb("wait-for-device")
    if not device.sh("getprop ro.hw_timeout_multiplier").strip():
        device.sh("setprop ro.hw_timeout_multiplier 20; setprop sys.boot_completed 0; stop; start")
        while device.sh("getprop sys.boot_completed").strip() != "1":
            time.sleep(2)
        time.sleep(10)
    device.sh(f"svc power stayon true; cmd package compile -m speed -f {APP} >/dev/null")
    device.sh("pm disable-user com.google.android.inputmethod.latin >/dev/null")  # types the search as it is
    device.sh("cmd locale set-device-locale en-US")


def main(serial: str, langs: list[str]):
    device = Device(serial)
    prepare(device)
    for lang in langs or LANGS:
        capture(device, lang)


if __name__ == "__main__":
    if len(sys.argv) < 2 or not set(sys.argv[2:]) <= set(LANGS):
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2:])
