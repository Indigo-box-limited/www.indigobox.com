"""A temporary folder for the tests, deleted after the test."""
import tempfile
import unittest
from pathlib import Path


class FakeFolder:
    def __init__(self, test: unittest.TestCase):
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()

    def file(self, relative: str, content: str | bytes = "") -> Path:
        """Writes a file, by its path from the folder."""
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
        return path

    def replace(self, relative: str, old: str, new: str) -> None:
        """Changes one place of a file. The place must be there once, or the test would break nothing."""
        path = self.root / relative
        text = path.read_text(encoding="utf-8")
        if text.count(old) != 1:
            raise AssertionError(f"{relative} has {old!r} {text.count(old)} times, not once")
        path.write_text(text.replace(old, new), encoding="utf-8")
