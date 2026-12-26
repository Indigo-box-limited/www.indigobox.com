"""Where the launcher's repository is: the sibling folder flexible-launcher, or the folder given in
the environment variable INDIGO_LAUNCHER_DIR (its GitHub name is indigo-launcher). Also finds its files
and words, in whichever of its modules (app, core and so on) they are."""
import os
from collections.abc import Mapping
from pathlib import Path
from xml.etree import ElementTree

VARIABLE = "INDIGO_LAUNCHER_DIR"
SIBLING = Path(__file__).resolve().parent.parent.parent / "flexible-launcher"


def find(env: Mapping[str, str] = os.environ, sibling: Path = SIBLING) -> Path:
    given = env.get(VARIABLE)
    return Path(given) if given else sibling


def problems(env: Mapping[str, str] = os.environ) -> list[str]:
    """A given place that does not exist is a mistake; a missing sibling is not."""
    given = env.get(VARIABLE)
    return [f"{VARIABLE} is not a folder: {given}"] if given and not Path(given).is_dir() else []


ROOT = find()


def modules(root: Path = ROOT) -> list[Path]:
    """The src/main of every module of the launcher: the app first, whose files win as in its build."""
    return sorted(root.glob("*/src/main"), key=lambda main: (main.parts[-3] != "app", main))


def resources(root: Path = ROOT) -> list[Path]:
    """The res folder of every module that has one."""
    return [main / "res" for main in modules(root) if (main / "res").is_dir()]


def main_file(relative: str, root: Path = ROOT) -> Path:
    """A file by its path from src/main, in the module that has it (its place in the app if none has)."""
    places = [main / relative for main in modules(root)]
    return next((place for place in places if place.is_file()), root / "app" / "src" / "main" / relative)


def strings(lang: str, root: Path = ROOT) -> dict[str, str]:
    """The launcher's words in a language of the site, as they are on the screen ({} if it has none)."""
    folder = "values" if lang == "en" else "values-" + lang.replace("-", "-r")
    words = {}
    for res in reversed(resources(root)):
        path = res / folder / "strings.xml"
        if path.is_file():
            words |= {item.get("name"): "".join(item.itertext()).replace("\\'", "'").replace('\\"', '"')
                      for item in ElementTree.parse(path).getroot().iter("string")}
    return words
