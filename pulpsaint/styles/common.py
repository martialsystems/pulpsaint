# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Shared render helpers: rasterising scene items at a given scale."""
from __future__ import annotations

import numpy as np

from ..geom import Path
from ..raster import rasterize


class Canvas:
    def __init__(self, scene, width: int, ss: int = 4):
        self.scene = scene
        self.k = width / scene.W
        self.W = int(round(scene.W * self.k))
        self.H = int(round(scene.H * self.k))
        self.ss = ss
        self._grid = None

    def cov(self, path: Path, clip: Path | None = None) -> np.ndarray:
        c = rasterize(path, self.W, self.H, self.k, self.ss)
        if clip is not None:
            c *= rasterize(clip, self.W, self.H, self.k, self.ss)
        return c

    def grid(self):
        if self._grid is None:
            yy, xx = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
            self._grid = ((xx + .5) / self.k, (yy + .5) / self.k)
        return self._grid

    def field(self, fn) -> np.ndarray:
        xx, yy = self.grid()
        return np.clip(np.asarray(fn(xx, yy), np.float32), 0, 1)


def part_size(path: Path) -> float:
    x0, y0, x1, y1 = path.bbox()
    return max(x1 - x0, y1 - y0)


def shadow_offset(path: Path, frac: float = 0.09):
    """Light from the upper left: the shadow crescent sits low right."""
    x0, y0, x1, y1 = path.bbox()
    s = (min(x1 - x0, y1 - y0) * 0.7 + max(x1 - x0, y1 - y0) * 0.3) * frac
    return (-s * 0.75, -s)


def highlight_geom(path: Path):
    x0, y0, x1, y1 = path.bbox()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    s = max(x1 - x0, y1 - y0)
    small = path.scale(0.8, cx=cx, cy=cy).translate(-s * 0.03, -s * 0.03)
    cut = small.translate(s * 0.06, s * 0.07)
    return small, cut


def visible(item, style: str) -> bool:
    only = item.opts.get("only")
    if only is None:
        return True
    return (only == "print") == (style == "print")
