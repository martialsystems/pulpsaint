# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Ink sets. Each palette is a paper colour, a key (darkest ink) and four inks.

Riso/screen inks are named after the real spot colours they imitate."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

RGB = Tuple[int, int, int]

INK: Dict[str, RGB] = {
    "black": (26, 22, 28), "fpink": (255, 72, 176), "yellow": (255, 222, 0), "blue": (0, 120, 191),
    "teal": (0, 157, 165), "red": (238, 48, 52), "green": (0, 160, 90), "purple": (118, 70, 190),
    "orange": (255, 108, 47), "lime": (178, 228, 20), "violet": (92, 44, 230), "cream": (255, 244, 214),
    "burgundy": (112, 24, 52), "navy": (30, 40, 92), "mustard": (226, 166, 28), "slate": (66, 108, 140),
    "brick": (186, 62, 40), "mint": (110, 210, 170), "plum": (70, 26, 70), "aqua": (40, 200, 220),
    "bubble": (255, 140, 200), "forest": (20, 70, 50), "sunflower": (255, 196, 30), "kelly": (40, 170, 70),
}


@dataclass(frozen=True)
class Palette:
    name: str
    paper: RGB
    key: RGB
    inks: Tuple[RGB, RGB, RGB, RGB]
    dark_paper: bool = False

    def role(self, r: str) -> RGB:
        if r == "paper":
            return self.paper
        if r == "key":
            return self.key
        if r == "cream":
            return INK["cream"] if not self.dark_paper else (250, 240, 220)
        if r == "white":
            return (255, 255, 255)
        if r == "black":
            k = self.key
            return k if (0.2126 * k[0] + 0.7152 * k[1] + 0.0722 * k[2]) < 45 else (0, 0, 0)
        if r.startswith("ink"):
            return self.inks[int(r[3:]) % 4]
        raise KeyError(r)


def _p(name, paper, key, inks, dark=False):
    return Palette(name, paper, INK[key] if isinstance(key, str) else key,
                   tuple(INK[i] if isinstance(i, str) else i for i in inks), dark)  # type: ignore[arg-type]


PALETTES: Dict[str, Palette] = {p.name: p for p in [
    _p("sludge", (240, 236, 226), "plum", ["fpink", "teal", "yellow", "orange"]),
    _p("totality", (244, 236, 218), "black", ["yellow", "red", "blue", "green"]),
    _p("fen", (236, 232, 214), "forest", ["kelly", "purple", "lime", "orange"]),
    _p("creamsicle", (246, 238, 222), "navy", ["orange", "blue", "sunflower", "bubble"]),
    _p("bubblegum", (244, 240, 236), "black", ["fpink", "aqua", "yellow", "violet"]),
    _p("rustbelt", (228, 210, 176), (44, 30, 26), ["brick", "mustard", "slate", (58, 120, 100)]),
    _p("acid", (238, 238, 228), "black", ["lime", "violet", "fpink", "yellow"]),
    _p("lake", (236, 238, 232), "navy", ["blue", "teal", "sunflower", "red"]),
    _p("pumpkin", (240, 230, 210), "black", ["orange", "purple", "kelly", "yellow"]),
    _p("nightshift", (34, 28, 46), (14, 10, 20), ["fpink", "aqua", "sunflower", "lime"], dark=True),
]}


def mix(a, b, t: float):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def shade(c, t: float = 0.28):
    """Darker, slightly hue-shifted toward violet (reads as a cartoon shadow)."""
    d = mix(c, (40, 20, 70), t)
    return d


def tint(c, t: float = 0.45):
    return mix(c, (255, 252, 240), t)


def lum(c) -> float:
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


# Swatches shown in the UI, in this order. Roles whose colour is nearly identical to one
# already listed are left off, so "key" and "black" do not appear as two of the same dark square.
SWATCH_ROLES = ["ink0", "ink1", "ink2", "ink3", "paper", "black", "key", "white"]
SWATCH_MIN_DIST = 16


def colour_dist(a: RGB, b: RGB) -> float:
    return float(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5)


def distinct_swatch_roles(pal: Palette) -> List[str]:
    """Palette inks, paper, key, black and white, skipping any swatch that would look the same."""
    out: List[str] = []
    shown: List[RGB] = []
    for r in SWATCH_ROLES:
        c = pal.role(r)
        if any(colour_dist(c, s) < SWATCH_MIN_DIST for s in shown):
            continue
        out.append(r)
        shown.append(c)
    return out
