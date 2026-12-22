# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""True pixel art. The scene is drawn straight onto a small grid (32-128 px
wide) with hard-edged masks, a fixed indexed palette, 1px outlines, a cleanup
pass for stray pixels, optional 4x4 Bayer dithering, then a nearest-neighbour
upscale. It never resamples a big image down."""
from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
from PIL import Image
from ..npimg import close4, count_components, dilate4, dilate8, erode4, neighbours4, open4

from ..noise import bayer
from ..palettes import mix, shade, tint
from ..raster import rasterize
from ..text import pixel_text, pixel_text_tiny
from .common import part_size, highlight_geom, shadow_offset, visible

N4 = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)


class _Pal:
    def __init__(self):
        self.cols: List[Tuple[int, int, int]] = []

    def idx(self, c) -> int:
        c = tuple(int(v) for v in c[:3])
        if c not in self.cols:
            self.cols.append(c)
        return self.cols.index(c)


def _clean(m: np.ndarray) -> np.ndarray:
    """Drop lone pixels and fill pinholes so edges read as deliberate."""
    if not m.any():
        return m
    nb = neighbours4(m)
    m = m & ~(nb == 0)
    m = m | (~m & (nb >= 4))
    return m


def _outline(m: np.ndarray) -> np.ndarray:
    return dilate4(m) & ~m


def place_text(scene, gw, gh, k):
    """Pixel bitmaps for every lettering block and where each one goes: {id(item): (bitmap, y0)}.

    Title, band and info all use the 5x7 alphabet (the info line used to use a 3x5 font that
    read too small). The scale is picked first, then the words wrap to that width so a long
    line takes more rows instead of shrinking. If the three blocks would not all fit, the
    largest shrink (never below one 5x7 cell) and the rows inside a block pack tighter; the
    blocks themselves are stacked from the poster's edges so they never land on one another.
    """
    def rows(text, sc, gap):
        cand = _pixel_rows(text, max(5, (gw - 4) // sc), gap=gap)
        if cand is None:
            return None
        if cand.shape[0] * sc > gw * 4 or cand.shape[1] * sc > gw - 4:
            return None
        return np.kron(cand, np.ones((sc, sc), bool))

    named, other = [], []
    for it in scene.items:
        if it.kind != "text" or not visible(it, "pixel"):
            continue
        t = it.text
        text = " ".join(t.text.split())
        info = t.block == "info"
        factor = 0.5 if info else 0.7
        max_h = (0.2 if info else 0.26) * gh
        sc = max(1, int(round(factor * max(t.size, 20) * k / 7)))
        gap, bm = 2, None
        while sc >= 1:
            cand = rows(text, sc, gap)
            if cand is not None and (cand.shape[0] <= max_h or sc == 1):
                bm, used = cand, sc
                break
            sc -= 1
        else:
            continue
        rec = [it, text, bm, used, gap, t.top * k, (t.top + t.max_h) * k, (t.top + t.max_h / 2) > scene.H / 2]
        (named if t.block in ("title", "band", "info") else other).append(rec)

    def total():
        return sum(q[2].shape[0] for q in named) + 2 * max(0, len(named) - 1)

    while named and total() > gh - 4:
        if any(q[3] > 1 for q in named):
            i = max((j for j, q in enumerate(named) if q[3] > 1), key=lambda j: named[j][2].shape[0])
            q = named[i]
            cand = rows(q[1], q[3] - 1, q[4])
            if cand is None:
                q[3] = 1
                continue
            q[2], q[3] = cand, q[3] - 1
            continue
        if any(q[4] > 0 for q in named):
            for q in named:
                if q[4] == 0:
                    continue
                q[4] -= 1
                cand = rows(q[1], q[3], q[4])
                if cand is not None:
                    q[2] = cand
            continue
        break

    tplace = {}
    for it, _text, bm, _sc, _gap, top_e, _bot, _low in other:
        y0 = max(1, min(gh - bm.shape[0] - 1, int(round(top_e))))
        tplace[id(it)] = (bm, y0)
    lim = gh - 2
    for q in sorted((q for q in named if q[7]), key=lambda q: -q[6]):
        it, _text, bm, _sc, _gap, _top, bot_e, _low = q
        bottom = min(int(round(bot_e)), lim)
        y0 = bottom - bm.shape[0]
        tplace[id(it)] = (bm, y0)
        lim = y0 - 2
    floor = lim
    lim = 1
    for q in sorted((q for q in named if not q[7]), key=lambda q: q[5]):
        it, _text, bm, _sc, _gap, top_e, _bot, _low = q
        y0 = max(int(round(top_e)), lim)
        if y0 + bm.shape[0] > floor:
            y0 = max(lim, floor - bm.shape[0])
        tplace[id(it)] = (bm, y0)
        lim = y0 + bm.shape[0] + 2
    return tplace


def render(scene, settings, pal, rng) -> Image.Image:
    gw = int(settings.grid)
    k = gw / scene.W
    gh = int(round(scene.H * k))
    P = _Pal()
    canvas = np.full((gh, gw), P.idx(pal.paper), np.int32)
    alpha = np.zeros((gh, gw), bool) if scene.transparent else np.ones((gh, gw), bool)
    B = bayer(gh, gw)
    key = pal.key

    def mask(path, clip=None, thr=0.5):
        c = rasterize(path, gw, gh, k, 4)
        if clip is not None:
            c *= rasterize(clip, gw, gh, k, 4)
        return c, c >= thr

    def put(m, color):
        nonlocal canvas, alpha
        canvas[m] = P.idx(color)
        alpha |= m

    tplace = place_text(scene, gw, gh, k)

    for it in scene.items:
        if not visible(it, "pixel"):
            continue
        o = it.opts
        if it.kind == "shape" and o.get("pixel_alt") == "dots":
            x0, y0, x1, y1 = o["region"]
            yy, xx = np.mgrid[0:gh, 0:gw]
            cxp, cyp = (x0 + x1) / 2 * k, (y0 + y1) / 2 * k
            ax, ay = xx // 4 * 4, yy // 4 * 4  # whole 2x2 dots in or out, never halves
            d = np.hypot(ax - cxp, ay - cyp) / (np.hypot(x1 - x0, y1 - y0) * k / 2)
            lat = ((xx % 8 < 2) & (yy % 8 < 2)) | (((xx + 4) % 8 < 2) & ((yy + 4) % 8 < 2))
            fall = (1.05 - d * .9) > (0.25 + 0.5 * ((ax // 8 + ay // 8) % 3) / 3)
            inside = (ax >= x0 * k) & (ax + 2 <= x1 * k) & (ay >= y0 * k) & (ay + 2 <= y1 * k)
            put(lat & fall & inside, pal.role(it.role))
            continue
        if it.kind == "shape":
            cov, m = mask(it.path, o.get("clip"))
            if o.get("only_keyline"):
                put(_outline(m) | (m & ~erode4(m)), key)
                continue
            color = pal.role(it.role) if it.role != "paper" else pal.paper
            if o.get("ht"):
                m = (cov * o.get("tone", .5)) > B if settings.dither else (cov * o.get("tone", .5) > .35)
            elif cov.max() > 0 and m.sum() < 3 and it.role in ("cream", "key"):
                m = cov >= 0.3  # keep tiny sparkles visible
            m = _clean(m) if m.sum() > 6 else m
            if o.get("keyline"):
                put(_outline(m), key)
            put(m, color)
        elif it.kind == "field":
            f = np.clip(_field(it.field, gw, gh, k), 0, 1)
            color = pal.role(it.role)
            if o.get("ht"):
                if settings.dither:
                    m = f > B
                else:
                    m = f > 0.35
                put(m, color if settings.dither else mix(pal.paper, color, .5))
            else:
                fm = f >= .5
                fm = close4(open4(fm))
                put(_clean(fm), color)
        elif it.kind == "text":
            t = it.text
            if id(it) not in tplace:
                continue
            bm, y0 = tplace[id(it)]
            th, tw = bm.shape
            scale = th // 7 if th >= 7 else 1
            cx = int(round(t.cx * k))
            x0 = max(1, cx - tw // 2)
            y0 = max(1, min(gh - th - 1, y0))
            m = np.zeros((gh, gw), bool)
            m[y0:y0 + th, x0:x0 + tw] = bm[: max(0, min(th, gh - y0)), : max(0, min(tw, gw - x0))]
            color = pal.role(it.role) if it.role != "paper" else pal.paper
            if not t.small and it.role != "key":
                sh = np.roll(np.roll(m, 1, 0), 1, 1)
                put(_hclose(_outline(m | sh) | sh | m, 2 * scale) & ~m, key)
            put(m, color)
        elif it.kind == "figure":
            fig = it.figure
            fig_size = part_size(fig.silhouette())
            silc, sil = mask(fig.silhouette())
            sil = _clean(sil)
            if o.get("diecut"):
                r = max(1, int(round(o["diecut"] * k)))
                cut = sil.copy()
                for _ in range(r):
                    cut = dilate4(cut) if _ % 2 else dilate8(cut)
                sh = np.roll(np.roll(cut, 1, 0), 1, 1) & ~cut
                put(sh, mix(pal.paper, key, .35))
                put(cut, (255, 255, 255))
                put(_outline(cut), mix(pal.paper, key, .5))
            put(_outline(sil), key)
            sprite_eyes = False
            for p in fig.parts:
                color = pal.role(p.role) if p.role != "paper" else pal.paper
                if p.tag == "eye-detail" and sprite_eyes:
                    continue
                if p.tag == "eye" and p.meta and p.meta[2] * k < 4.5:
                    sprite_eyes = True
                    _eye_sprite(put, p.meta, k, gw, gh, color, key)
                    continue
                if p.tag == "eye":
                    sprite_eyes = False
                cov, m = mask(p.path, p.clip, thr=0.32 if (p.role == "key" and not p.line) else 0.5)
                small = m.sum() < 10
                if small and cov.max() >= 0.2 and not m.any():
                    m = cov >= max(0.2, cov.max() * 0.7)
                elif not small:
                    m = _clean(m)
                m &= sil | (cov > .5)
                if not p.line and p.role not in ("key",) and m.any():
                    n = count_components(m)
                    if n and m.sum() / n < 3.5:
                        continue  # specks (suckers, spines) read as noise at this size
                put(m, color)
                big = m.sum() > 30
                if o.get("shade") and p.shade and part_size(p.path) > fig_size * 0.16 and big and p.role != "key":
                    dx, dy = shadow_offset(p.path)
                    _, moved = mask(p.path.translate(dx, dy), p.clip)
                    cres = m & ~moved
                    put(_clean(cres) if cres.sum() > 4 else cres, shade(color))
                if p.gloss and big:
                    smallp, cut = highlight_geom(p.path)
                    _, a = mask(smallp)
                    _, b = mask(cut)
                    hl = a & ~b & m
                    put(hl if hl.sum() < 3 else _clean(hl), tint(color, .55))
                if p.line and p.role != "key" and m.sum() > 16:
                    edge = m & ~erode4(m)
                    inner_edge = edge & erode4(sil)
                    put(inner_edge, shade(color, .6) if p.role != "cream" else shade(color, .45))
            put(_outline(sil) & ~sil, key)

    # upscale
    target = settings.width or 1200
    f = max(1, int(round(target / gw)))
    pal_cols = P.cols
    rgb = np.array(pal_cols, np.uint8)[canvas]
    if scene.transparent:
        im = Image.fromarray(np.dstack([rgb, (alpha * 255).astype(np.uint8)]), "RGBA")
        return im.resize((gw * f, gh * f), Image.NEAREST)
    im = Image.fromarray(canvas.astype(np.uint8), "P")
    flat = []
    for c in pal_cols:
        flat.extend(c)
    im.putpalette(flat + [0] * (768 - len(flat)))
    return im.resize((gw * f, gh * f), Image.NEAREST)


_EYES = {
    1: ["#"],
    2: [".##.", "####", "####", ".##."],
    3: [".###.", "#####", "#####", "#####", ".###."],
    4: ["..##..", ".####.", "######", "######", ".####.", "..##.."],
}


def _eye_sprite(put, meta, k, gw, gh, white, key):
    """Hand-made pixel eye: a round white with a 2x2 (or 1px) pupil looking the right way."""
    x, y, r, px, py = meta
    rp = max(1, min(4, int(round(r * k))))
    pat = _EYES[rp] if rp > 1 else ["##", "##"]
    h = len(pat)
    w = len(pat[0])
    cx, cy = int(round(x * k - w / 2)), int(round(y * k - h / 2))
    m = np.zeros((gh, gw), bool)
    for j, row in enumerate(pat):
        for i, ch in enumerate(row):
            if ch == "#" and 0 <= cy + j < gh and 0 <= cx + i < gw:
                m[cy + j, cx + i] = True
    if rp > 1:
        put(_outline(m), key)
    put(m, white)
    pm = np.zeros((gh, gw), bool)
    ps = 2 if rp >= 3 else 1
    lx = int(np.sign(round((px - x) / max(r, 1e-6) * 2)))
    ly = int(np.sign(round((py - y) / max(r, 1e-6) * 2)))
    ox = cx + (w - ps) // 2 + (lx if rp >= 3 else 0)
    oy = cy + (h - ps) // 2 + (ly if rp >= 3 else 0)
    pm[max(0, oy):max(0, oy + ps), max(0, ox):max(0, ox + ps)] = True
    put(pm & m if rp > 1 else pm, key)


def _hclose(m, g):
    """Fill horizontal gaps up to g px (so word spaces don't leave slivers)."""
    d = m.copy()
    for i in range(1, g + 1):
        d[:, i:] |= m[:, :-i]
        d[:, :-i] |= m[:, i:]
    e = d.copy()
    for i in range(1, g + 1):
        e[:, i:] &= d[:, :-i]
        e[:, :-i] &= d[:, i:]
    e[:, :g] &= m[:, :g] | d[:, :g]
    return e | m


def _pixel_rows(text, max_w, tiny=False, gap=None):
    """Word-wrap text onto as many rows of letters as it needs, so nothing is dropped.
    The 5x7 alphabet is the default; tiny still has the 3x5 alphabet if a caller wants it.
    A word wider than a row is broken between letters. gap is the number of blank rows
    between lines of the same block (default 2 for 5x7, 1 for 3x5)."""
    ptext = pixel_text_tiny if tiny else pixel_text
    rh = 5 if tiny else 7
    if gap is None:
        gap = 1 if tiny else 2
    if max_w < 5 or not text:
        return None
    rows, cur = [], ""
    for w in text.split(" "):
        trial = (cur + " " + w) if cur else w
        if ptext(trial).shape[1] <= max_w:
            cur = trial
            continue
        if cur:
            rows.append(cur)
            cur = ""
        while w and ptext(w).shape[1] > max_w:
            k = len(w)
            while k > 1 and ptext(w[:k]).shape[1] > max_w:
                k -= 1
            rows.append(w[:k])
            w = w[k:]
        cur = w
    if cur:
        rows.append(cur)
    # balance: shorten the longest rows when the last row is much shorter
    bms = [ptext(r) for r in rows]
    w = max(b.shape[1] for b in bms)
    h = sum(b.shape[0] for b in bms) + gap * (len(bms) - 1)
    out = np.zeros((h, w), bool)
    y = 0
    for b in bms:
        out[y:y + rh, (w - b.shape[1]) // 2:(w - b.shape[1]) // 2 + b.shape[1]] = b
        y += rh + gap
    return out


def _text_block(text, max_w, wrap=True):
    if "\n" in text:
        rows = []
        for line in text.split("\n"):
            piece = _text_block(line, max_w, wrap=wrap) if line else None
            if piece is None and line:
                return None
            if piece is not None:
                rows.append(piece)
        if not rows:
            return None
        w = max(r.shape[1] for r in rows)
        h = sum(r.shape[0] for r in rows) + 2 * (len(rows) - 1)
        out = np.zeros((h, w), bool)
        y = 0
        for r in rows:
            out[y:y + r.shape[0], (w - r.shape[1]) // 2:(w - r.shape[1]) // 2 + r.shape[1]] = r
            y += r.shape[0] + 2
        return out
    bm = pixel_text(text)
    if bm.shape[1] <= max_w:
        return bm
    words = text.split()
    if not wrap or len(words) < 2:
        return None
    half = (len(words) + 1) // 2
    a, b = pixel_text(" ".join(words[:half])), pixel_text(" ".join(words[half:]))
    w = max(a.shape[1], b.shape[1])
    if w > max_w:
        return None
    out = np.zeros((16, w), bool)
    out[:7, (w - a.shape[1]) // 2:(w - a.shape[1]) // 2 + a.shape[1]] = a
    out[9:, (w - b.shape[1]) // 2:(w - b.shape[1]) // 2 + b.shape[1]] = b
    return out


def _field(fn, gw, gh, k):
    yy, xx = np.mgrid[0:gh, 0:gw].astype(np.float32)
    return np.asarray(fn((xx + .5) / k, (yy + .5) / k), np.float32)
