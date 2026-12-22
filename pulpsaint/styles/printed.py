# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Riso / screen-print finish (the default style).

Every item becomes ink coverage. Later inks knock earlier ones out (with a 1px
trap), except deliberate overprints. Coverage is then gathered into one plate
per ink; each plate gets its own misregistration, grain and uneven density and
is printed onto procedural paper (multiply for riso, opaque for screen).
Keylines are drawn from the shape's own geometry, so they hug it exactly, and
they live on the key plate, so they shift with that plate like a real
separation instead of floating as a separate wobbly contour."""
from __future__ import annotations

from typing import Dict, List

import numpy as np
from PIL import Image

from ..compose import rng_for
from ..geom import grow, outline
from ..noise import grain, halftone, paper, vnoise
from ..npimg import min3, shift
from .common import Canvas, highlight_geom, part_size, shadow_offset, visible


class _Layers:
    """Ink coverage layers. Each layer keeps only the rows/columns it touches, so a poster with
    forty layers holds a few canvases of memory instead of forty."""

    def __init__(self):
        self.items: List[list] = []  # [crop, y0, x0, role]

    def knock(self, cov: np.ndarray):
        if not self.items:
            return
        keep = 1 - min3(cov)
        for it in self.items:
            h, w = it[0].shape
            it[0] = it[0] * keep[it[1]:it[1] + h, it[2]:it[2] + w]

    def add(self, cov, role, knock=True):
        if knock:
            self.knock(cov)
        if role == "paper":
            return
        rows = np.flatnonzero(cov.any(axis=1))
        if not len(rows):
            return
        cols = np.flatnonzero(cov.any(axis=0))
        y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
        self.items.append([np.ascontiguousarray(cov[y0:y1, x0:x1]), int(y0), int(x0), role])


def render(scene, settings, pal, rng) -> Image.Image:
    cv = Canvas(scene, settings.width)
    k = cv.k
    riso = settings.finish != "screen"
    L = _Layers()

    def keyline(path, w, outside_only=None):
        """Centred keyline from geometry; outside_only=coverage keeps it off the fill."""
        if w <= 0 or not path:
            return
        c = cv.cov(outline(path, w))
        if outside_only is not None:
            c = c * (1 - outside_only)
            c = np.maximum(c, cv.cov(outline(path, w * 0.5)) * outside_only)
        L.add(c, "key", knock=False)

    for it in scene.items:
        if not visible(it, "print"):
            continue
        o = it.opts
        if it.kind == "shape":
            cov = cv.cov(it.path, o.get("clip"))
            if o.get("only_keyline"):
                keyline(it.path, o.get("keyline", 6))
                continue
            if o.get("ht"):
                cov = halftone(cov * o.get("tone", .5), o.get("cell", 11) * k, o.get("angle", 30))
            L.add(cov, it.role, knock=not o.get("overprint"))
            keyline(it.path, o.get("keyline", 0))
        elif it.kind == "field":
            cov = cv.field(it.field)
            if o.get("ht"):
                cov = halftone(cov, o.get("cell", 12) * k, o.get("angle", 30))
            L.add(cov, it.role, knock=not o.get("overprint"))
        elif it.kind == "text":
            t = it.text
            cov = cv.cov(t.path)
            if t.shadow:
                off = max(3.0, t.size * 0.045)
                L.add(cv.cov(t.path.translate(off * 0.6, off)), t.shadow)
            L.add(cov, it.role)
            keyline(t.path, t.keyline)
        elif it.kind == "figure":
            fig = it.figure
            fig_size = part_size(fig.silhouette())
            kl = o.get("keyline", 0)
            sil_path = fig.silhouette()
            sil = cv.cov(sil_path)
            if o.get("diecut"):
                cut_path = grow(sil_path, o["diecut"])
                cut = cv.cov(cut_path)
                shadow = cv.cov(cut_path.translate(10, 6))
                L.add(halftone(shadow * .45, 9 * k, 45), "key")
                L.add(cut, "paper" if not pal.dark_paper else "cream")
                if not pal.dark_paper:
                    # edge of the die-cut only (outline() of the grown path would
                    # also trace every internal piece of the union)
                    edge = cv.cov(grow(sil_path, o["diecut"] + 1.25)) * (1 - cv.cov(grow(sil_path, o["diecut"] - 1.25)))
                    L.add(edge, "key", knock=False)
            shades = []
            for p in fig.parts:
                cov = cv.cov(p.path, p.clip)
                if p.role == "paper":
                    L.add(cov, "paper")
                    continue
                L.add(cov, p.role)
                if o.get("shade") and p.shade and part_size(p.path) > fig_size * 0.16 and p.role != "key":
                    dx, dy = shadow_offset(p.path)
                    shades.append(cov * (1 - cv.cov(p.path.translate(dx, dy))))
                if p.gloss and p.role != "cream":
                    small, cut = highlight_geom(p.path)
                    hl = cv.cov(small, p.clip) * (1 - cv.cov(cut)) * cov
                    L.add(hl, "paper" if not pal.dark_paper else "cream")
                if kl and p.line and p.clip is None and p.role != "key":
                    keyline(p.path, kl * 0.55)
            if shades:
                sh = np.clip(np.sum(shades, axis=0), 0, 1) * sil
                L.add(halftone(sh * .42, 7 * k, 45), "key", knock=False)
            if kl:
                L.add(cv.cov(grow(sil_path, kl * 0.6)) * (1 - min3(sil)), "key", knock=False)

    # ---- plates
    order: List[str] = []
    plates: Dict[str, np.ndarray] = {}
    for crop, y0, x0, role in L.items:
        if role not in plates:
            plates[role] = np.zeros((cv.H, cv.W), np.float32)
            order.append(role)
        h, w = crop.shape
        pl = plates[role][y0:y0 + h, x0:x0 + w]
        pl[...] = 1 - (1 - pl) * (1 - np.clip(crop, 0, 1))
    if "key" in order:  # key prints last on a real press
        order.remove("key")
        order.append("key")
    img = paper(cv.W, cv.H, rng, pal.paper)
    ms = (5 if riso else 2) * k
    for role in order:
        cov = plates[role]
        m = ms * (0.5 if role == "key" else 1.0)
        pr = rng_for(settings.seed, "plate-" + role)   # one stream per plate: text colour never reshuffles the others
        dx, dy = pr.uniform(-m, m), pr.uniform(-m, m)
        cov = shift(cov, dx, dy, mode="nearest")
        if role != "white":     # white is solid #FFFFFF: no grain, no thin spots
            g = grain(cv.W, cv.H, pr, 0.34 if riso else 0.16)
            cov = cov * (0.95 if riso else 0.98) * g
            cov *= (0.9 + 0.1 * vnoise(cv.W, cv.H, 400 * k, pr, 2))
        c = np.array(pal.role(role), np.float32) / 255.0
        a = np.clip(cov, 0, 1)[..., None]
        if riso and not pal.dark_paper and role != "white":   # white ink is opaque
            img = img * (1 - a * (1 - c[None, None, :]))
        else:
            img = img * (1 - a) + c[None, None, :] * a
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
