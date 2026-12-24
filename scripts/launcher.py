"""Where the launcher's repository is: the sibling folder flexible-launcher, or the folder given in
the environment variable INDIGO_LAUNCHER_DIR (its GitHub name is indigo-launcher)."""
import os
from collections.abc import Mapping
from pathlib import Path

VARIABLE = "INDIGO_LAUNCHER_DIR"
SIBLING = Path(__file__).resolve().parent.parent.parent / "flexible-launcher"


def find(env: Mapping[str, str] = os.environ, sibling: Path = SIBLING) -> Path:
    given = env.get(VARIABLE)
    return Path(given) if given else sibling


def problems(env: Mapping[str, str] = os.environ) -> list[str]:
    """A given place that does not exist is a mistake; a missing sibling is not."""
    given = env.get(VARIABLE)
    return [f"{VARIABLE} is not a folder: {given}"] if given and not Path(given).is_dir() else []


# The launcher's resources
RES = find() / "app" / "src" / "main" / "res"
