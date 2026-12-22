# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Figures: a subject is an ordered list of Parts with colour roles.

Roles: c0 c1 c2 (the figure's three colours, picked from the palette at
composition time), key (darkest ink), cream (light ink), paper (knock-out).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import List, Optional

import numpy as np

from .geom import Path


@dataclass
class Part:
    path: Path
    role: str
    line: bool = True       # gets an outline (cartoon) / keyline (print)
    shade: bool = True      # receives cel shading
    gloss: bool = False     # receives a highlight
    clip: Optional[Path] = None  # intersect with this shape
    tag: str = ""                 # e.g. eye parts, so pixel art can use a tidy sprite
    meta: tuple = ()

    def map(self, fn) -> "Part":
        meta = self.meta
        if meta:
            x, y, r, px, py = meta
            q = fn(Path([np.array([[x, y], [px, py], [x + r, y]], float)])).polys[0]
            meta = (float(q[0, 0]), float(q[0, 1]), float(np.hypot(*(q[2] - q[0]))), float(q[1, 0]), float(q[1, 1]))
        return replace(self, path=fn(self.path), clip=fn(self.clip) if self.clip is not None else None, meta=meta)


@dataclass
class Figure:
    parts: List[Part] = field(default_factory=list)
    name: str = ""

    def add(self, path: Path, role: str, **kw) -> "Figure":
        if path:
            self.parts.append(Part(path, role, **kw))
        return self

    def extend(self, parts: List[Part]) -> "Figure":
        self.parts.extend(parts)
        return self

    def place(self, cx: float, cy: float, s: float, rot: float = 0.0, flip: bool = False) -> "Figure":
        return Figure([p.map(lambda q: q.place(cx, cy, s, rot, flip)) for p in self.parts], self.name)

    def silhouette(self) -> Path:
        # every polygon made positive: parts drawn in mirrored point order would
        # otherwise cancel where they overlap (nonzero winding) and punch holes
        return Path.join(p.path for p in self.parts if p.role != "paper" and p.clip is None).oriented()

    def bbox(self):
        return self.silhouette().bbox()
