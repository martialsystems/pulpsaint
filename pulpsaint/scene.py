# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Scene model shared by every style. Coordinates are canonical canvas units;
each renderer scales them to its own resolution."""
from __future__ import annotations

from dataclasses import dataclass, field as dfield
from typing import Any, Callable, Dict, List, Optional

import numpy as np

from .figure import Figure
from .geom import Path


@dataclass
class TextSpec:
    text: str
    font: str
    cx: float
    top: float
    max_w: float
    max_h: float
    path: Path
    size: float
    baseline: float
    shadow: Optional[str] = None      # role of the offset shadow
    keyline: float = 0.0              # outline width in canvas units
    small: bool = False               # info/lineup text (smaller treatment, no outline)
    block: str = ""                   # which block of lettering this belongs to: title | band | info | ...


@dataclass
class Item:
    kind: str                      # shape | field | figure | text
    role: str = "key"
    path: Optional[Path] = None
    field: Optional[Callable[[np.ndarray, np.ndarray], np.ndarray]] = None
    figure: Optional[Figure] = None
    text: Optional[TextSpec] = None
    opts: Dict[str, Any] = dfield(default_factory=dict)
    # opts: ht (bool), tone, cell, angle, knock (default True), keyline (canvas units),
    #       overprint (no knock), bands (cartoon/pixel tone steps), vector (bool)


@dataclass
class Scene:
    W: float
    H: float
    items: List[Item] = dfield(default_factory=list)
    meta: Dict[str, Any] = dfield(default_factory=dict)
    transparent: bool = False
    coarse: bool = False   # pixel style: backgrounds should use bigger features

    def add(self, item: Item) -> "Scene":
        self.items.append(item)
        return self

    def shape(self, path: Path, role: str, **opts) -> "Scene":
        if path:
            self.items.append(Item("shape", role, path=path, opts=opts))
        return self

    def fieldfn(self, fn, role: str, **opts) -> "Scene":
        self.items.append(Item("field", role, field=fn, opts=opts))
        return self

    def figure(self, fig: Figure, **opts) -> "Scene":
        self.items.append(Item("figure", figure=fig, opts=opts))
        return self

    def textitem(self, spec: TextSpec, role: str, **opts) -> "Scene":
        self.items.append(Item("text", role, text=spec, opts=opts))
        return self
