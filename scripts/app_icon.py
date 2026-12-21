#!/usr/bin/env python3
"""Export the launcher's icon (its adaptive icon: the vector drawables ic_launcher_background and
ic_launcher_foreground of the sibling flexible-launcher) to assets/apps/indigo-launcher.svg, the
icon on the top page. scripts/check.py checks that the file is the same as a fresh export.

Run after the launcher's icon changes:
  python3 scripts/app_icon.py
"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAUNCHER_RES = ROOT.parent / "flexible-launcher" / "app" / "src" / "main" / "res"
OUT = ROOT / "assets" / "apps" / "indigo-launcher.svg"
ANDROID = "{http://schemas.android.com/apk/res/android}"
LAYERS = ("ic_launcher_background", "ic_launcher_foreground")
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


def paths(drawable: Path) -> list[str]:
    """The <path> elements of a vector drawable, as SVG."""
    out = []
    for path in ET.parse(drawable).getroot().iter("path"):
        fill, opacity = color(path.get(ANDROID + "fillColor", "#000000"))
        extra = f' fill-opacity="{opacity}"' if opacity else ""
        out.append(f'    <path fill="{fill}"{extra} d="{path.get(ANDROID + "pathData")}"/>')
    return out


def export(res: Path = LAUNCHER_RES) -> str:
    """The launcher's icon as SVG: the layers in order, the middle 72dp with rounded corners."""
    margin = (SIZE - SHOWN) // 2
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{margin} {margin} {SHOWN} {SHOWN}" '
        f'width="{SHOWN}" height="{SHOWN}">',
        "  <!-- Exported from the launcher's adaptive icon by scripts/app_icon.py; do not edit -->",
        f'  <clipPath id="shape"><rect x="{margin}" y="{margin}" width="{SHOWN}" height="{SHOWN}" rx="{CORNER}"/></clipPath>',
        '  <g clip-path="url(#shape)">',
    ]
    for layer in LAYERS:
        lines += paths(res / "drawable" / f"{layer}.xml")
    lines += ["  </g>", "</svg>", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    if not LAUNCHER_RES.is_dir():
        sys.exit(f"no launcher resources at {LAUNCHER_RES}")
    OUT.write_text(export(), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
