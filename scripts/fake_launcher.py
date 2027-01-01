"""A small launcher repository for the tests: only the files the scripts read, in the modules asked for."""
from pathlib import Path

from fake_folder import FakeFolder

CODE = "java/com/indigobox/flexiblelauncher"
MENU = f"{CODE}/SettingsMenu.kt"
SAFETY = f"{CODE}/SafetyWarnings.kt"
LAYERS = ("ic_launcher_background", "ic_launcher_foreground")


class FakeLauncher(FakeFolder):
    def write(self, module: str, relative: str, text: str = "") -> Path:
        """A file of a module, by its path from the module's src/main."""
        return self.file(f"{module}/src/main/{relative}", text)

    def strings(self, module: str, values: str = "values", **words: str) -> Path:
        items = "".join(f'<string name="{name}">{text}</string>' for name, text in words.items())
        return self.write(module, f"res/{values}/strings.xml", f"<resources>{items}</resources>")

    def layer(self, module: str, name: str, color: str = "#123456", source_set: str = "main") -> Path:
        return self.file(f"{module}/src/{source_set}/res/drawable/{name}.xml",
                         '<vector xmlns:android="http://schemas.android.com/apk/res/android">'
                         f'<path android:fillColor="{color}" android:pathData="M0,0"/></vector>')

    def layer_list(self, module: str, name: str, source_set: str, *names: str) -> Path:
        """A drawable that draws other drawables over each other."""
        items = "".join(f'<item android:drawable="@drawable/{other}"/>' for other in names)
        return self.file(f"{module}/src/{source_set}/res/drawable/{name}.xml",
                         f'<layer-list xmlns:android="http://schemas.android.com/apk/res/android">{items}</layer-list>')

    def editions(self) -> None:
        """The layers of the icons of the free, Pro and APK editions, each in its own color."""
        self.layer("core", LAYERS[0], "#111111")
        self.layer("core", LAYERS[1], "#222222")
        self.layer("core", "ic_launcher_pro_background", "#333333", "store")
        self.layer("core", "ic_launcher_pro_mark", "#444444", "store")
        self.layer_list("core", "ic_launcher_pro_foreground", "store", LAYERS[1], "ic_launcher_pro_mark")
        self.layer("core", LAYERS[0], "#555555", "sideload")
        self.layer("core", "ic_launcher_sideload_mark", "#666666", "sideload")
        self.layer_list("core", "ic_launcher_foreground_sideload", "sideload", LAYERS[1], "ic_launcher_sideload_mark")
