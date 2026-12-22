# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Cartoon sticker style: flat opaque fills, cel shading, heavy outer contour
that thickens on the shadow side, thinner inner lines, glossy highlights.
Produces a PNG and a matching SVG (vector geometry, same rules)."""
from __future__ import annotations

import base64
import io
from typing import List, Tuple

import numpy as np
from PIL import Image

from ..palettes import mix, shade, tint
from ..geom import grow as ggrow, outline
from ..raster import over
from .common import part_size, Canvas, highlight_geom, shadow_offset, visible

SHADOW_DIR = (0.55, 0.8)  # outline weight leans to the lower right


def _hex(c) -> str:
    return "#%02x%02x%02x" % tuple(int(v) for v in c[:3])


def _flat_tone(pal, role, tone):
    return mix(pal.paper, pal.role(role), min(1.0, tone * 1.2))


def render(scene, settings, pal, rng) -> Tuple[Image.Image, str]:
    cv = Canvas(scene, settings.width)
    k = cv.k
    W, H = cv.W, cv.H
    transparent = scene.transparent
    img = np.ones((H, W, 3), np.float32) * (np.array(pal.paper, np.float32) / 255)
    alpha = np.zeros((H, W), np.float32) if transparent else np.ones((H, W), np.float32)
    svg: List[str] = []
    defs: List[str] = []
    cid = [0]
    sw = lambda w: f"{w:.2f}"

    def paint(cov, color):
        nonlocal img, alpha
        img = over(img, cov, color)
        alpha = np.maximum(alpha, cov)

    def svg_path(path, color, extra=""):
        svg.append(f'<path d="{path.svg_d()}" fill="{_hex(color)}" {extra}/>')

    def clip_open(path):
        cid[0] += 1
        defs.append(f'<clipPath id="c{cid[0]}"><path d="{path.svg_d()}"/></clipPath>')
        svg.append(f'<g clip-path="url(#c{cid[0]})">')

    key = pal.key
    for it in scene.items:
        if not visible(it, "cartoon"):
            continue
        o = it.opts
        if it.kind == "shape":
            clip = o.get("clip")
            cov = cv.cov(it.path, clip)
            if o.get("only_keyline"):
                w = o.get("keyline", 6)
                paint(cv.cov(outline(it.path, w)), key)
                svg.append(f'<path d="{it.path.svg_d()}" fill="none" stroke="{_hex(key)}" stroke-width="{sw(w)}"/>')
                continue
            color = pal.role(it.role) if it.role != "paper" else pal.paper
            if o.get("ht"):
                color = _flat_tone(pal, it.role, o.get("tone", .5))
            kl = o.get("keyline", 0)
            if kl:
                paint(cv.cov(ggrow(it.path, kl * .6), clip), key)
            paint(cov, color)
            if clip is not None:
                clip_open(clip)
            ex = f'stroke="{_hex(key)}" stroke-width="{sw(kl * 1.2)}" paint-order="stroke" stroke-linejoin="round"' if kl else ""
            svg_path(it.path, color, ex)
            if clip is not None:
                svg.append("</g>")
        elif it.kind == "field":
            f = cv.field(it.field)
            steps = o.get("bands", 1)
            if o.get("ht"):
                levels = np.linspace(0, 1, steps + 2)[1:-1]
                for i, lv in enumerate(levels):
                    m = (f > lv * 0.75).astype(np.float32)
                    paint(m, _flat_tone(pal, it.role, (i + 1) / (steps + 1)))
                emb = None
            else:
                paint(f, pal.role(it.role))
            # embed the raster field in the SVG so it stays complete
            a = np.zeros((H, W, 4), np.uint8)
            a[..., :3] = (img * 255).astype(np.uint8)
            a[..., 3] = (np.clip(f > 0.01, 0, 1) * 255).astype(np.uint8)
            buf = io.BytesIO()
            Image.fromarray(a).resize((max(1, W // 2), max(1, H // 2)), Image.NEAREST).save(buf, "PNG")
            svg.append(f'<image x="0" y="0" width="{scene.W}" height="{scene.H}" preserveAspectRatio="none" '
                       f'href="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"/>')
        elif it.kind == "text":
            t = it.text
            cov = cv.cov(t.path)
            color = pal.role(it.role) if it.role != "paper" else pal.paper
            w = max(2.5, t.size * 0.05)
            if not t.small and it.role != "key":
                off = t.size * 0.06
                paint(cv.cov(ggrow(t.path.translate(off * .6, off), w)), key)
                paint(cv.cov(ggrow(t.path, w)), key)
                svg_path(t.path.translate(off * .6, off), key, f'stroke="{_hex(key)}" stroke-width="{sw(2 * w)}" stroke-linejoin="round"')
                svg_path(t.path, color, f'stroke="{_hex(key)}" stroke-width="{sw(2 * w)}" paint-order="stroke" stroke-linejoin="round"')
            else:
                svg_path(t.path, color)
            paint(cov, color)
        elif it.kind == "figure":
            fig = it.figure
            fig_size = part_size(fig.silhouette())
            sil_path = fig.silhouette()
            sil = cv.cov(sil_path)
            x0, y0, x1, y1 = sil_path.bbox()
            size = max(x1 - x0, y1 - y0)
            lw = max(3.0, size * 0.016)
            if o.get("diecut"):
                dc = o["diecut"]
                cut_path = ggrow(sil_path, dc)
                cut = cv.cov(cut_path)
                sh = cv.cov(cut_path.translate(8, 12))
                paint(sh * 0.3, (0, 0, 0)) if transparent else paint(sh, mix(pal.paper, key, .35))
                paint(cut, (255, 255, 255))
                svg.append(f'<g fill="{_hex(mix(pal.paper, key, .35))}" stroke="{_hex(mix(pal.paper, key, .35))}" '
                           f'stroke-width="{sw(2 * dc)}" stroke-linejoin="round" transform="translate(8 12)">'
                           f'<path d="{sil_path.svg_d()}"/></g>')
                svg.append(f'<g fill="#ffffff" stroke="#ffffff" stroke-width="{sw(2 * dc)}" stroke-linejoin="round">'
                           f'<path d="{sil_path.svg_d()}"/></g>')
            # heavy contour: uniform base plus a heavier copy pushed to the shadow side
            ddx, ddy = SHADOW_DIR[0] * lw * .7, SHADOW_DIR[1] * lw * .7
            contour = np.maximum(cv.cov(ggrow(sil_path, lw)), cv.cov(ggrow(sil_path.translate(ddx, ddy), lw * 1.15)))
            paint(contour, key)
            svg.append(f'<g fill="{_hex(key)}" stroke="{_hex(key)}" stroke-linejoin="round">'
                       f'<path d="{sil_path.svg_d()}" stroke-width="{sw(2 * lw)}"/>'
                       f'<path d="{sil_path.svg_d()}" stroke-width="{sw(2.3 * lw)}" transform="translate({ddx:.2f} {ddy:.2f})"/></g>')
            for p in fig.parts:
                color = pal.role(p.role) if p.role != "paper" else pal.paper
                cov = cv.cov(p.path, p.clip)
                if p.clip is not None:
                    clip_open(p.clip)
                inner = lw * 0.45
                if p.line and p.role != "key":
                    paint(cv.cov(ggrow(p.path, inner), p.clip), key)
                    svg_path(p.path, color, f'stroke="{_hex(key)}" stroke-width="{sw(2 * inner)}" paint-order="stroke" stroke-linejoin="round"')
                else:
                    svg_path(p.path, color)
                paint(cov, color)
                if o.get("shade") and p.shade and part_size(p.path) > fig_size * 0.16 and p.role not in ("key",):
                    dx, dy = shadow_offset(p.path)
                    moved = p.path.translate(dx, dy)
                    cres = cov * (1 - cv.cov(moved))
                    paint(cres, shade(color))
                    clip_open(p.path)
                    svg_path(p.path, shade(color))
                    svg_path(moved, color)
                    svg.append("</g>")
                if p.gloss:
                    small, cut = highlight_geom(p.path)
                    hl = cv.cov(small) * (1 - cv.cov(cut)) * cov
                    paint(hl, tint(color, .6))
                    clip_open(p.path)
                    cid[0] += 1
                    defs.append(f'<mask id="m{cid[0]}"><path d="{small.svg_d()}" fill="#fff"/>'
                                f'<path d="{cut.svg_d()}" fill="#000"/></mask>')
                    svg.append(f'<path d="{small.svg_d()}" fill="{_hex(tint(color, .6))}" mask="url(#m{cid[0]})"/>')
                    svg.append("</g>")
                if p.clip is not None:
                    svg.append("</g>")

    out = (np.clip(img, 0, 1) * 255).astype(np.uint8)
    if transparent:
        im = Image.fromarray(np.dstack([out, (np.clip(alpha, 0, 1) * 255).astype(np.uint8)]), "RGBA")
    else:
        im = Image.fromarray(out)
    bg = "" if transparent else f'<rect width="{scene.W}" height="{scene.H}" fill="{_hex(pal.paper)}"/>'
    svg_doc = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {scene.W} {scene.H}">'
               f'<!-- Made with Pulpsaint by Martial Games (MITNC-1.0) -->'
               f'<defs>{"".join(defs)}</defs>{bg}{"".join(svg)}</svg>')
    return im, svg_doc
