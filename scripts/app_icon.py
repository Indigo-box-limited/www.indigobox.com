#!/usr/bin/env python3
"""Export the launcher's icons (the adaptive icon of each edition: the drawables of its background and
foreground, see scripts/launcher.py) to assets/apps/: indigo-launcher.svg, the free edition's, is also the
icon on the top page. scripts/check.py checks that the files are the same as a fresh export.

Run after the launcher's icons change:
  python3 scripts/app_icon.py
"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import launcher

ROOT = Path(__file__).resolve().parent.parent
ANDROID = "{http://schemas.android.com/apk/res/android}"
# The icon of each edition (free, Pro and APK): the source set of the launcher that has its own drawables,
# and its background and foreground
EDITIONS = {
    "assets/apps/indigo-launcher.svg": ("main", ("ic_launcher_background", "ic_launcher_foreground")),
    "assets/apps/indigo-launcher-pro.svg": ("store", ("ic_launcher_pro_background", "ic_launcher_pro_foreground")),
    "assets/apps/indigo-launcher-apk.svg": ("sideload", ("ic_launcher_background", "ic_launcher_foreground_sideload")),
}
# An adaptive icon is 108dp; launchers show the middle 72dp, cut to their own shape
SIZE = 108
SHOWN = 72
CORNER = 16


def color(argb: str) -> tuple[str, str | None]:
    """An Android color (#RGB, #ARGB, #RRGGBB or #AARRGGBB) as an SVG fill and its opacity (None if opaque)."""
    hex_ = argb.lstrip("#")
    if len(hex_) in (3, 4):
        hex_ = "".join(c * 2 for c in hex_)
    if len(hex_) == 6:
        return "#" + hex_.upper(), None
    alpha = int(hex_[:2], 16)
    return "#" + hex_[2:].upper(), None if alpha == 255 else f"{alpha / 255:.3f}".rstrip("0").rstrip(".")


def paths(vector: Path) -> list[str]:
    """The <path> elements of a vector drawable, as SVG."""
    out = []
    for path in ET.parse(vector).getroot().iter("path"):
        fill, opacity = color(path.get(ANDROID + "fillColor", "#000000"))
        extra = f' fill-opacity="{opacity}"' if opacity else ""
        out.append(f'    <path fill="{fill}"{extra} d="{path.get(ANDROID + "pathData")}"/>')
    return out


def drawable(layer: str, source_set: str, root: Path) -> Path:
    """The file of a layer: the source set's own, or else the one all the editions share."""
    relative = f"res/drawable/{layer}.xml"
    return next(root.glob(f"*/src/{source_set}/{relative}"), launcher.main_file(relative, root))


def vectors(layer: str, source_set: str, root: Path) -> dict[str, Path]:
    """The vector drawables that a layer draws, in order: itself, or the items of a layer-list."""
    path = drawable(layer, source_set, root)
    tree = ET.parse(path).getroot() if path.is_file() else None
    if tree is None or tree.tag != "layer-list":
        return {layer: path}
    names = [item.get(ANDROID + "drawable").removeprefix("@drawable/") for item in tree.iter("item")]
    return {name: drawable(name, source_set, root) for name in names}


def missing(root: Path = launcher.ROOT) -> list[str]:
    """The layers of the icons that no module of the launcher has."""
    found = [name for source_set, layers in EDITIONS.values() for layer in layers
             for name, path in vectors(layer, source_set, root).items() if not path.is_file()]
    return list(dict.fromkeys(found))


def export(icon: str, root: Path = launcher.ROOT) -> str:
    """The icon of an edition as SVG: the layers in order, the middle 72dp with rounded corners."""
    source_set, layers = EDITIONS[icon]
    margin = (SIZE - SHOWN) // 2
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{margin} {margin} {SHOWN} {SHOWN}" '
        f'width="{SHOWN}" height="{SHOWN}">',
        "  <!-- Exported from the launcher's adaptive icon by scripts/app_icon.py; do not edit -->",
        f'  <clipPath id="shape"><rect x="{margin}" y="{margin}" width="{SHOWN}" height="{SHOWN}" rx="{CORNER}"/></clipPath>',
        '  <g clip-path="url(#shape)">',
    ]
    for layer in layers:
        for path in vectors(layer, source_set, root).values():
            lines += paths(path)
    lines += ["  </g>", "</svg>", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    if missing():
        sys.exit(f"no {', '.join(missing())} in the launcher at {launcher.ROOT}")
    for name in EDITIONS:
        (ROOT / name).write_text(export(name), encoding="utf-8")
        print(f"wrote {name}")
