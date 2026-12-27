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

    def layer(self, module: str, name: str, color: str = "#123456") -> Path:
        return self.write(module, f"res/drawable/{name}.xml",
                          '<vector xmlns:android="http://schemas.android.com/apk/res/android">'
                          f'<path android:fillColor="{color}" android:pathData="M0,0"/></vector>')
