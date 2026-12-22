# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Top-level: settings -> scene -> image (and SVG for vector styles)."""
from __future__ import annotations

from typing import Optional, Tuple

from PIL import Image

from .compose import Settings, build, resolve, rng_for
from .palettes import PALETTES


def render(settings: Settings) -> Tuple[Image.Image, Optional[str], Settings]:
    s = resolve(settings)
    scene = build(s)
    pal = PALETTES[s.palette]
    rng = rng_for(s.seed, "render")
    svg = None
    if s.style == "print":
        from .styles import printed
        img = printed.render(scene, s, pal, rng)
    elif s.style == "cartoon":
        from .styles import cartoon
        img, svg = cartoon.render(scene, s, pal, rng)
    elif s.style == "pixel":
        from .styles import pixel
        img = pixel.render(scene, s, pal, rng)
    else:
        raise ValueError(f"unknown style {s.style!r}")
    return img, svg, s
