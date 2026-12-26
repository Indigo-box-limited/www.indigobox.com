"""A small launcher repository for the tests: only the files the scripts read, in the modules asked for."""
import tempfile
import unittest
from pathlib import Path

CODE = "java/com/indigobox/flexiblelauncher"
MENU = f"{CODE}/SettingsMenu.kt"
SAFETY = f"{CODE}/SafetyWarnings.kt"
LAYERS = ("ic_launcher_background", "ic_launcher_foreground")


class FakeLauncher:
    def __init__(self, test: unittest.TestCase):
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def write(self, module: str, relative: str, text: str = "") -> Path:
        """A file of a module, by its path from the module's src/main."""
        path = self.root / module / "src" / "main" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def strings(self, module: str, values: str = "values", **words: str) -> Path:
        items = "".join(f'<string name="{name}">{text}</string>' for name, text in words.items())
        return self.write(module, f"res/{values}/strings.xml", f"<resources>{items}</resources>")

    def layer(self, module: str, name: str, color: str = "#123456") -> Path:
        return self.write(module, f"res/drawable/{name}.xml",
                          '<vector xmlns:android="http://schemas.android.com/apk/res/android">'
                          f'<path android:fillColor="{color}" android:pathData="M0,0"/></vector>')
