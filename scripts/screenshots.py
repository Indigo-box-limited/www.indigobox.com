#!/usr/bin/env python3
"""Take the screenshots of Indigo Launcher for the site, in every language of the site.

Sets up a demo home (tabs, workspaces, widgets) as a launcher snapshot, restores it in the app and
saves the screens as assets/screenshots/<app>/<lang>/<name>.webp. Only what a fresh emulator has is
shown: no account, contacts, events or notifications.

Needs a rooted (google_apis) emulator with the launcher's store debug APK installed, adb, and
Pillow. Run from anywhere:
  python3 scripts/screenshots.py emulator-5554            (every language)
  python3 scripts/screenshots.py emulator-5554 ja en      (some languages)
"""
import json
import os
import re
import subprocess
import sys
import time
import uuid
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "screenshots" / "indigo-launcher"
RES = ROOT.parent / "flexible-launcher" / "app" / "src" / "main" / "res"
ADB = Path(os.environ.get("ANDROID_HOME", Path.home() / "Android/Sdk")) / "platform-tools" / "adb"
APP = "com.indigobox.flexiblelauncher"
DATA = f"/data/data/{APP}"
WIDTH = 540  # of the saved image (px); half of the emulator's screen
QUALITY = 80
CLOCK = "10:10"  # the time in the screenshots

GOOGLE = "com.google.android"
APPS = {
    "phone": f"{GOOGLE}.dialer/{GOOGLE}.dialer.extensions.GoogleDialtactsActivity",
    "messages": f"{GOOGLE}.apps.messaging/{GOOGLE}.apps.messaging.ui.ConversationListActivity",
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
    "settings": "com.android.settings/com.android.settings.Settings",
}
TABS = [  # id, color, apps
    ("daily", 0xFF3F51B5, ["chrome", "maps", "calendar", "photos", "camera", "clock", "files", "settings"]),
    ("work", 0xFF26A69A, ["mail", "calendar", "drive", "contacts", "chrome", "files"]),
    ("fun", 0xFFE0508A, ["youtube", "music", "photos", "camera", "maps", "chrome", "calendar", "clock"]),
]
DOCK = ["phone", "messages", "chrome", "mail", "camera"]

# lang: folder of the images, Android locale, words of the demo, the weather's city
LANGS = {
    "ja": ("ja-JP", ["毎日", "仕事", "楽しみ"], ["ホーム", "仕事", "休日"], ("東京", 35.6895, 139.6917)),
    "en": ("en-US", ["Daily", "Work", "Fun"], ["Home", "Work", "Weekend"], ("London", 51.5085, -0.1257)),
    "zh-CN": ("zh-Hans-CN", ["日常", "工作", "娱乐"], ["主页", "工作", "周末"], ("上海", 31.2222, 121.4581)),
    "ko": ("ko-KR", ["일상", "업무", "여가"], ["홈", "업무", "주말"], ("서울", 37.566, 126.9784)),
    "es": ("es-ES", ["Diario", "Trabajo", "Ocio"], ["Inicio", "Trabajo", "Finde"], ("Madrid", 40.4165, -3.7026)),
    "pt": ("pt-BR", ["Dia a dia", "Trabalho", "Lazer"], ["Início", "Trabalho", "Folga"], ("São Paulo", -23.5475, -46.6361)),
    "hi": ("hi-IN", ["रोज़ाना", "काम", "मनोरंजन"], ["होम", "काम", "छुट्टी"], ("नई दिल्ली", 28.6358, 77.2245)),
}


def argb(color: int) -> int:
    return color - (1 << 32) if color >= 1 << 31 else color


def rect(col, row, width, height):
    return {"col": col, "row": row, "spanX": width, "spanY": height}


def wallpaper(top, bottom, glows) -> bytes:
    """A soft gradient with blurred lights."""
    small = Image.new("RGB", (108, 240))
    draw = ImageDraw.Draw(small)
    for y in range(240):
        draw.line([(0, y), (108, y)], fill=tuple(round(a + (b - a) * y / 239) for a, b in zip(top, bottom)))
    for x, y, radius, color in glows:
        draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=color)
    image = small.filter(ImageFilter.GaussianBlur(22)).resize((1080, 2400), Image.Resampling.BICUBIC)
    out = BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


WALLPAPERS = {
    "main": wallpaper((92, 107, 192), (40, 53, 147), [(90, 40, 34, (179, 157, 219)), (15, 120, 30, (100, 181, 246)), (80, 200, 36, (126, 87, 194))]),
    "widgets": wallpaper((63, 81, 181), (26, 35, 126), [(20, 40, 36, (77, 182, 172)), (90, 150, 34, (121, 134, 203))]),
    "work": wallpaper((38, 70, 83), (18, 32, 47), [(85, 60, 34, (42, 157, 143)), (20, 180, 34, (38, 100, 130))]),
    "weekend": wallpaper((255, 183, 120), (190, 70, 110), [(80, 40, 34, (255, 224, 150)), (20, 170, 36, (240, 98, 146))]),
}


class Device:
    def __init__(self, serial: str):
        self.serial = serial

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

    def wait(self, words: str, timeout: float = 120):
        end = time.time() + timeout
        while words not in [text for text, _ in self.texts()]:
            if time.time() > end:
                raise SystemExit(f"{words!r} did not appear")
            time.sleep(0.5)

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
        self.sh(f"settings put global auto_time 0; date $(date +%m%d){CLOCK.replace(':', '')} >/dev/null")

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


def strings(lang: str) -> dict[str, str]:
    """The launcher's words in a language, as they are on the screen."""
    folder = "values" if lang == "en" else "values-" + lang.replace("-", "-r")
    root = ElementTree.parse(RES / folder / "strings.xml").getroot()
    return {item.get("name"): "".join(item.itertext()).replace("\\'", "'").replace('\\"', '"') for item in root.iter("string")}


def read_prefs(device: Device, name: str) -> dict[str, str]:
    root = ElementTree.fromstring(device.adb("exec-out", "cat", f"{DATA}/shared_prefs/{name}.xml"))
    return {item.get("name"): item.text for item in root.iter("string")}


def write_prefs(device: Device, name: str, xml: str):
    """Replaces a preference file of the app, with the app stopped."""
    path = f"{DATA}/shared_prefs/{name}.xml"
    device.sh(f"am force-stop {APP}")
    device.write(path, f"<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>{xml}</map>".encode())
    device.sh(f"chown $(stat -c %U:%G {DATA}/files) {path}; chmod 660 {path}; restorecon {path} 2>/dev/null")


def turn_on_pro(device: Device):
    """The debug build's switch for Pro, to show the Pro widgets too."""
    write_prefs(device, "pro", '<boolean name="debug_pro" value="true" />')


def stop_wallpaper_guide(device: Device):
    """Keeps the launcher from suggesting its live wallpaper over the home when the workspace changes."""
    write_prefs(device, "live_wallpaper_prompt", '<boolean name="never" value="true" />')


def change_settings(device: Device, **values):
    """Restarts the home with some of the launcher's settings changed."""
    device.sh(f"am force-stop {APP}")
    settings = json.loads(read_prefs(device, "launcher")["settings"]) | values
    write_prefs(device, "launcher", f'<string name="settings">{escape(json.dumps(settings, ensure_ascii=False))}</string>')
    device.sh("input keyevent HOME")


def fresh_start(device: Device) -> dict:
    """Starts the app as newly installed (with its own light theme) and returns its first settings."""
    device.sh(f"pm clear {APP} >/dev/null; appwidget grantbind --package {APP} --user 0")
    device.sh(f"cmd package set-home-activity {APP}/.MainActivity >/dev/null; input keyevent WAKEUP; wm dismiss-keyguard; input keyevent HOME")
    for _ in range(60):
        time.sleep(1)
        try:
            prefs = read_prefs(device, "launcher")
            if "settings" in prefs and json.loads(prefs["settings"]).get("themeId"):
                turn_on_pro(device)
                stop_wallpaper_guide(device)
                themes = {json.loads(device.sh(f"cat {path}"))["name"]: path.split("/")[-2]
                          for path in device.sh(f"ls {DATA}/files/themes/*/theme.json").split()}
                return {"settings": json.loads(prefs["settings"]), "tabs": read_prefs(device, "tabs"), "themes": themes}
        except (subprocess.CalledProcessError, ElementTree.ParseError):
            pass  # not written yet
    raise SystemExit("the launcher did not start")


class Demo:
    """The demo home, as the launcher's snapshot (see LauncherSnapshots.kt)."""

    def __init__(self, base: dict, lang: str):
        self.base, self.lang = base, lang
        _, self.tab_names, self.workspace_names, (name, latitude, longitude) = LANGS[lang]
        self.place = {"name": name, "latitude": latitude, "longitude": longitude}
        self.id = str(uuid.uuid4())
        self.providers, self.placed, self.widget_prefs = {}, [], {}
        self.apps, self.grids = [], []

    def widget(self, provider: str, prefs: str, screen: str, place: dict, settings: dict | None = None, style: dict | None = None):
        number = len(self.providers) + 1
        self.providers[str(number)] = f"{APP}/{APP}.widget.{provider}"
        self.placed.append({"id": number, "rect": place, "workspaceId": screen})
        values = self.widget_prefs.setdefault(prefs, {})
        look = {"background": argb(0x40FFFFFF), "text": -1, "textSize": 14, "bar": argb(0xFFFFFFFF), "track": argb(0x40FFFFFF), "cornerRadius": 24}
        values[f"style_{number}"] = {"t": "s", "v": json.dumps(look | (style or {}))}
        if settings is not None:
            values[f"settings_{number}"] = {"t": "s", "v": json.dumps(settings)}

    def app(self, name: str, screen: str, col: int, row: int):
        self.apps.append({"id": str(uuid.uuid4()), "key": APPS[name], "rect": rect(col, row, 1, 1), "workspaceId": screen})

    def background(self, name: str) -> dict:
        return {"type": "IMAGE", "color": argb(0xFF3F51B5), "image": f"{DATA}/files/tab_backgrounds/{name}.png", "made": None}

    def grid(self, apps: list[str]) -> str:
        """A tab's grid with its panel of icons."""
        shared = {"rect": None, "workspaceId": None, "columns": 4, "rows": 2, "showLabels": True, "iconScale": 100, "margin": 0, "spacing": 0}
        panel = shared | {"id": str(uuid.uuid4()), "iconPanel": True, "cells": [
            {"rect": rect(i % 4, i // 4, 1, 1), "layer": "MIDDLE", "app": APPS[name]} for i, name in enumerate(apps)]}
        grid = shared | {"id": str(uuid.uuid4()), "cells": [{"rect": rect(0, 0, 4, 2), "layer": "MIDDLE", "panel": panel["id"]}]}
        self.grids += [grid, panel]
        return grid["id"]

    def landscape(self) -> dict:
        """The home in landscape: the clock and the weather on the left, the tabs on the right and the dock at the side."""
        grid = {"columns": 12, "rows": 6}
        places = {"widget/1": rect(0, 0, 6, 2), "widget/2": rect(0, 2, 6, 4), "tabWidget/main": rect(6, 0, 6, 6)}
        return {"gridColumns": 12, "gridRows": 6, "dockPosition": "RIGHT",
                "places": {key: place | {"grid": grid} for key, place in places.items()}}

    def snapshot(self) -> bytes:
        clear = {"background": 0}
        big = {"sizeMode": "FIT", "weight": "BOLD"}
        clock = {"columns": 6, "rows": 4, "parts": {"TIME": rect(0, 0, 6, 3), "DATE": rect(0, 3, 6, 1)},
                 "looks": {"TIME": big, "DATE": {"sizeMode": "FIXED", "textSize": 18}}}
        weather = {"place": self.place, "columns": 6, "rows": 5, "parts": {
            "PLACE": rect(0, 0, 4, 1), "RANGE": rect(3, 1, 3, 1), "ICON": rect(0, 1, 1, 1), "TEMPERATURE": rect(1, 1, 2, 1),
            "CONDITION": rect(4, 0, 2, 1), "WEEK": rect(0, 2, 6, 3)}, "looks": {"TEMPERATURE": {"sizeMode": "FIXED", "textSize": 26}}}
        self.widget("ClockWidget", "clock_widget", "home", rect(0, 0, 6, 2), clock, clear)
        self.widget("WeatherWidget", "weather_widget", "home", rect(0, 2, 6, 3), weather)
        self.widget("CalendarMonthCalWidget", "calendar_part_month_cal", "widgets", rect(0, 0, 6, 5))
        self.widget("WeatherWeekWidget", "weather_part_week", "widgets", rect(0, 5, 6, 2), {"place": self.place})
        self.widget("ResourceMonitorWidget", "resource_monitor", "widgets", rect(0, 7, 3, 4), style={"textSize": 12})
        self.widget("ClockAnalogWidget", "clock_part_analog", "widgets", rect(3, 7, 3, 4))
        self.widget("ClockWidget", "clock_widget", "work", rect(0, 0, 6, 2), clock, clear)
        self.widget("CalendarMonthCalWidget", "calendar_part_month_cal", "work", rect(0, 2, 6, 5))
        self.widget("WeatherWeekWidget", "weather_part_week", "work", rect(0, 7, 6, 2), {"place": self.place})
        for i, name in enumerate(["mail", "calendar", "drive", "contacts", "files", "chrome"]):
            self.app(name, "work", i, 9)
        self.widget("ClockTimeWidget", "clock_part_time", "weekend", rect(0, 0, 6, 2))
        self.widget("WeatherSpeedometerWidget", "weather_part_speedometer", "weekend", rect(0, 2, 6, 4), {"place": self.place})
        for i, name in enumerate(["youtube", "music", "photos", "camera", "maps", "clock"]):
            self.app(name, "weekend", i, 8)

        first = json.loads(self.base["tabs"]["configs"])[0]
        tabs = [first | {"id": key, "title": title, "color": argb(color), "columns": 4, "rows": 2, "gridId": self.grid(apps)}
                for (key, color, apps), title in zip(TABS, self.tab_names)]
        dock = json.loads(self.base["tabs"]["dock"])
        dock[0] |= {"columns": len(DOCK), "rows": 1, "apps": [APPS[name] for name in DOCK]}
        base = self.base["settings"]
        screens = {"main": ["home", "widgets"], "work": ["work"], "weekend": ["weekend"]}
        settings = base | {
            "tabWidgets": [base["tabWidgets"][0] | {"rect": rect(0, 5, 6, 6), "workspaceId": "home"}],
            "workspaces": [{"id": key, "name": name, "screens": [
                {"id": screen, "name": "", "background": self.background("main" if screen == "home" else screen)} for screen in screens[key]]}
                for key, name in zip(screens, self.workspace_names)],
            "folders": [],
            "currentWorkspaceId": "main",
            "background": "IMAGE",
            "backgroundImage": self.background("main")["image"],
            # the launcher deletes the images it thinks unused; it counts those of its made wallpapers, but not of the screens
            "wallpapers": [{"id": name, "name": "", "screen": "HOME", "fills": {"BASE": {"image": self.background(name)["image"]}}, "parts": []}
                           for name in WALLPAPERS],
            "homeOrientation": "FOLLOW_DEVICE",
            "landscapeDesign": self.landscape(),
            "gestures": {"DOCK_HANDLE_UP": {"type": "MANAGE_WORKSPACES"}},
        }
        text = lambda value: {"t": "s", "v": json.dumps(value, ensure_ascii=False)}
        prefs = {
            "tabs": {"configs": text(tabs), "dock": text(dock)},
            "launcher": {"settings": text(settings)},
            "widgets": {"placed": text(self.placed), "grids": text(self.grids), "apps": text(self.apps)},
        }
        return json.dumps({"id": self.id, "name": "Demo", "created": int(time.time() * 1000), "widgetIds": [],
                           "providers": self.providers, "apps": {}, "prefs": prefs, "widgetPrefs": self.widget_prefs}).encode()

    def restore(self, device: Device, words: dict[str, str]):
        """Puts the snapshot in the app and restores it from the settings."""
        folder = f"{DATA}/files/snapshots/{self.id}"
        device.sh(f"rm -rf {DATA}/files/snapshots; mkdir -p {folder}/images {folder}/widget_images")
        device.write(f"{folder}/snapshot.json", self.snapshot())
        for name, image in WALLPAPERS.items():
            device.write(f"{folder}/images/{name}.png", image)
        device.sh(f"chown -R $(stat -c %U:%G {DATA}/files) {DATA}/files/snapshots; restorecon -R {DATA}/files/snapshots 2>/dev/null")
        device.settings("SAVE_AND_RESET")
        time.sleep(5)
        device.tap(words["snapshot_restore"])
        device.wait(words["snapshot_restore_note"])  # the dialog
        device.tap(words["snapshot_restore"])
        time.sleep(4)


def show_home(device: Device, words: str):
    """Goes home and waits until the words are there (the widgets need a little longer)."""
    device.set_clock()
    device.sh("input keyevent HOME")
    device.wait(words)
    time.sleep(5)


def capture(device: Device, base: dict, lang: str):
    words = strings(lang)
    demo = Demo(base, lang)
    device.sh(f"cmd locale set-device-locale {LANGS[lang][0]}")
    demo.restore(device, words)
    device.status_bar()
    tab, _, fun = demo.tab_names

    show_home(device, tab)
    device.wait(demo.place["name"])  # the weather has come
    device.save(lang, "home")
    device.swipe("540 850 540 250", words["search_apps"])  # up from the weather
    device.save(lang, "drawer")
    device.tap(words["search_apps"])
    device.sh("input text ma")
    time.sleep(4)
    device.save(lang, "search")
    show_home(device, tab)
    device.tap(fun)
    time.sleep(3)
    device.save(lang, "tabs")
    device.swipe("900 300 150 300", words["clock_mini_calendar_next_month"])
    device.save(lang, "widgets")
    device.swipe("540 2083 540 1500", words["settings_item_workspace_manager"])  # up from the dock's handle
    time.sleep(5)
    device.save(lang, "workspaces")

    device.settings("COLORS_AND_THEMES")
    device.tap(words["launcher_settings_menu"])
    time.sleep(2)
    device.save(lang, "settings")

    show_home(device, tab)
    device.rotate(True)
    time.sleep(6)
    device.save(lang, "landscape")
    device.rotate(False)

    change_settings(device, generatedIcons={
        "shape": "SQUIRCLE", "style": "SILHOUETTE", "tint": "CUSTOM", "customColor": argb(0xFF3F51B5)},
        customIcons={APPS[name]: {"method": "FOREGROUND"} for name in ("camera", "files")})
    show_home(device, tab)
    device.save(lang, "icons")

    settings = json.loads(read_prefs(device, "launcher")["settings"])
    workspaces = [workspace | {"themeId": base["themes"]["Indigo Dark"] if workspace["id"] == "work" else None} for workspace in settings["workspaces"]]
    change_settings(device, generatedIcons=None, customIcons={}, workspaces=workspaces, currentWorkspaceId="work", mainWorkspaceId="work")
    device.set_clock()
    device.wait(words["clock_mini_calendar_next_month"])
    time.sleep(12)
    device.save(lang, "theme")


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
    base = fresh_start(device)
    for lang in langs or LANGS:
        capture(device, base, lang)


if __name__ == "__main__":
    if len(sys.argv) < 2 or not set(sys.argv[2:]) <= set(LANGS):
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2:])
