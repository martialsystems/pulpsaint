# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Lettering. OFL fonts (bundled with their licences) are converted to outline
polygons with fontTools; nothing is rendered by a font engine. The pixel style
uses PIXEL_FONT, a 5x7 bitmap alphabet drawn by hand for this project."""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Dict, List, Tuple

import numpy as np
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

from .geom import Path, drip

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")

DISPLAY_FONTS = {
    "shrikhand": "Shrikhand-Regular.ttf",
    "bungee": "Bungee-Regular.ttf",
    "wetpaint": "RubikWetPaint-Regular.ttf",
    "pirata": "PirataOne-Regular.ttf",
    "archivo": "Archivo-VF.ttf",
}


class _FlatPen(BasePen):
    def __init__(self, glyphset, steps=10):
        super().__init__(glyphset)
        self.polys: List[List[Tuple[float, float]]] = []
        self.cur: List[Tuple[float, float]] = []
        self.steps = steps

    def _moveTo(self, p):
        self._flush()
        self.cur = [p]

    def _lineTo(self, p):
        self.cur.append(p)

    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for i in range(1, self.steps + 1):
            t = i / self.steps
            u = 1 - t
            self.cur.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                             u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))

    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        for i in range(1, self.steps + 1):
            t = i / self.steps
            u = 1 - t
            self.cur.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                             u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))

    def _closePath(self):
        self._flush()

    def _endPath(self):
        self._flush()

    def _flush(self):
        if len(self.cur) >= 3:
            self.polys.append(self.cur)
        self.cur = []


@lru_cache(maxsize=None)
def _font(key: str):
    fn = DISPLAY_FONTS.get(key, key)
    f = TTFont(os.path.join(FONTS, fn))
    if "fvar" in f:  # variable font: pin a heavy instance
        from fontTools.varLib import instancer
        f = instancer.instantiateVariableFont(f, {a.axisTag: (a.maxValue if a.axisTag == "wght" else a.defaultValue)
                                                  for a in f["fvar"].axes})
    gs = f.getGlyphSet()
    return f, gs, f.getBestCmap(), f["head"].unitsPerEm, f["hmtx"]


@lru_cache(maxsize=4096)
def _glyph(key: str, name: str):
    f, gs, cmap, upm, hmtx = _font(key)
    pen = _FlatPen(gs)
    gs[name].draw(pen)
    return [np.asarray(p, float) for p in pen.polys], hmtx[name][0]


def glyph_name(key: str, ch: str) -> str:
    f, gs, cmap, upm, hmtx = _font(key)
    n = cmap.get(ord(ch))
    if n is None:
        n = cmap.get(ord(ch.upper()), ".notdef")
    return n


def text_path(font: str, text: str, x: float, y: float, size: float, anchor: str = "middle",
              track: float = 0.0, sx: float = 1.0) -> Tuple[Path, float, List[Tuple[float, float]]]:
    """Returns (path, width, glyph_spans). x,y = baseline. track in em."""
    f, gs, cmap, upm, hmtx = _font(font)
    s = size / upm
    names = [glyph_name(font, c) for c in text]
    advs = [_glyph(font, n)[1] for n in names]
    total = (sum(advs) + track * upm * (len(text) - 1)) * s * sx
    ox = x - (total if anchor == "end" else total / 2 if anchor == "middle" else 0)
    polys = []
    spans = []
    pos = 0.0
    for ch, n, a in zip(text, names, advs):
        g, _ = _glyph(font, n)
        gx = ox + pos * s * sx
        for p in g:
            q = np.empty_like(p)
            q[:, 0] = gx + p[:, 0] * s * sx
            q[:, 1] = y - p[:, 1] * s
            polys.append(q[::-1])  # y flip reverses winding: restore it
        if ch.strip():
            spans.append((gx, gx + a * s * sx))
        pos += a + track * upm
    return Path(polys), total, spans


def text_width(font: str, text: str, size: float, track: float = 0.0) -> float:
    f, gs, cmap, upm, hmtx = _font(font)
    s = size / upm
    advs = [_glyph(font, glyph_name(font, c))[1] for c in text]
    return (sum(advs) + track * upm * (len(text) - 1)) * s


def cap_height(font: str) -> float:
    """Cap height as a fraction of the em."""
    polys, _ = _glyph(font, glyph_name(font, "H"))
    f, gs, cmap, upm, hmtx = _font(font)
    if not polys:
        return 0.7
    return float(np.concatenate(polys)[:, 1].max()) / upm


def fit_text(font: str, text: str, cx: float, top: float, max_w: float, max_h: float,
             track: float = 0.0) -> Tuple[Path, float, float, List[Tuple[float, float]]]:
    """Largest size that fits the box. Returns (path, size, baseline_y, spans)."""
    ch = cap_height(font)
    w1 = text_width(font, text, 100, track) / 100
    size = min(max_w / max(w1, 1e-6), max_h / ch)
    base = top + size * ch
    p, _, spans = text_path(font, text, cx, base, size, "middle", track)
    return p, size, base, spans


def wrap_lines(font: str, text: str, size: float, max_w: float, track: float = 0.0) -> List[str]:
    """Greedy word wrap at a fixed size so no line is wider than max_w."""
    words = text.split()
    if not words:
        return [""]
    lines, cur = [], words[0]
    for w in words[1:]:
        trial = cur + " " + w
        if text_width(font, trial, size, track) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def fit_wrapped(font: str, text: str, cx: float, top: float, max_w: float, max_h: float,
                track: float = 0.0, size_cap: float = None, max_lines: int = 3, leading: float = 1.25):
    """Wrap and shrink so the block fits the box. size_cap keeps short lines from growing huge.

    Returns (path, size, first_baseline, spans, lines, baselines).
    """
    ch = cap_height(font)
    text = " ".join(text.split()) or " "
    best = None
    nmax = min(max_lines, max(1, len(text.split())))
    for n in range(1, nmax + 1):
        size = max_h / (n * ch * leading)
        if size_cap:
            size = min(size, size_cap)
        lines = wrap_lines(font, text, size, max_w, track)
        if len(lines) > n:
            lo, hi = 2.0, size
            size, lines = lo, wrap_lines(font, text, lo, max_w, track)
            for _ in range(16):
                mid = (lo + hi) / 2
                cand = wrap_lines(font, text, mid, max_w, track)
                if len(cand) <= n:
                    lo = mid
                    size, lines = mid, cand
                else:
                    hi = mid
        longest = max((text_width(font, ln, size, track) for ln in lines), default=0.0)
        if longest > max_w:
            size *= max_w / max(longest, 1e-6)
        used_h = size * ch + max(0, len(lines) - 1) * size * ch * leading
        if used_h > max_h:
            size *= max_h / used_h
        if size_cap:
            size = min(size, size_cap)
        if best is None or size > best[0] + 1e-6 or (abs(size - best[0]) < 1e-6 and len(lines) < len(best[1])):
            best = (size, lines)
        if size >= (size_cap or 18) * 0.9:
            break
    size, lines = best
    line_h = size * ch * leading
    y0 = top + size * ch
    paths, spans_all, bases = [], [], []
    for i, ln in enumerate(lines):
        base = y0 + i * line_h
        pth, _, spans = text_path(font, ln, cx, base, size, "middle", track)
        paths.append(pth)
        spans_all.extend(spans)
        bases.append(base)
    joined = Path.join(paths) if paths else Path([])
    return joined, size, bases[0] if bases else top, spans_all, lines, bases


def _atoms(font: str, text: str, size: float, max_w: float, track: float):
    """Words as (text, glued_to_previous). A word wider than max_w is cut into pieces."""
    out = []
    for w in text.split():
        if text_width(font, w, size, track) <= max_w or len(w) < 2:
            out.append([w, False])
            continue
        cur = ""
        first = True
        for ch in w:
            if cur and text_width(font, cur + ch, size, track) > max_w:
                out.append([cur, not first])
                first = False
                cur = ch
            else:
                cur += ch
        if cur:
            out.append([cur, not first])
    return out


def balanced_wrap(font: str, text: str, size: float, max_w: float, track: float = 0.0,
                  min_lines: int = 1) -> List[str]:
    """Word wrap with the fewest lines, then the most even line widths. Nothing is clipped:
    a single word wider than max_w is broken between letters."""
    atoms = _atoms(font, " ".join(text.split()), size, max_w, track)
    n = len(atoms)
    if n == 0:
        return [""]
    aw = [text_width(font, a[0], size, track) for a in atoms]
    space = text_width(font, " ", size, track) + 2 * track * size
    glue = track * size
    pre = [0.0]
    for i in range(n):
        pre.append(pre[-1] + aw[i])

    def seg(i, j):  # atoms i..j-1 on one line
        w = pre[j] - pre[i]
        for k in range(i + 1, j):
            w += glue if atoms[k][1] else space
        return w

    lines_needed, i = 0, 0
    while i < n:
        j = i + 1
        while j < n and seg(i, j + 1) <= max_w:
            j += 1
        lines_needed += 1
        i = j
    k = min(n, max(lines_needed, min_lines))
    INF = float("inf")
    best = [[INF] * (n + 1) for _ in range(k + 1)]
    cut = [[0] * (n + 1) for _ in range(k + 1)]
    best[0][0] = 0.0
    for r in range(1, k + 1):
        for j in range(r, n + 1):
            for i in range(r - 1, j):
                if best[r - 1][i] == INF:
                    continue
                w = seg(i, j)
                if w > max_w and j - i > 1:
                    continue
                v = max(best[r - 1][i], w)
                if v < best[r][j]:
                    best[r][j], cut[r][j] = v, i
    if best[k][n] == INF:
        k = lines_needed
        best = [[INF] * (n + 1) for _ in range(k + 1)]
        i, out = 0, []
        while i < n:
            j = i + 1
            while j < n and seg(i, j + 1) <= max_w:
                j += 1
            out.append((i, j))
            i = j
        spans = out
    else:
        spans, j = [], n
        for r in range(k, 0, -1):
            i = cut[r][j]
            spans.append((i, j))
            j = i
        spans.reverse()
    lines = []
    for i, j in spans:
        t = atoms[i][0]
        for q in range(i + 1, j):
            t += ("" if atoms[q][1] else " ") + atoms[q][0]
        lines.append(t)
    return lines


def plan_block(font: str, text: str, max_w: float, size_hi: float, size_lo: float, track: float = 0.0,
               soft: float = 1.0, min_lines: int = 1, tries: int = 10):
    """Pick (size, lines) for a block of lettering. One line when it can stay at or above
    size_lo*soft, otherwise balanced lines at the largest size that fits max_w, and never
    below size_lo (more lines instead)."""
    text = " ".join(text.split())
    if not text:
        return size_lo, [""]
    if min_lines <= 1:
        w1 = text_width(font, text, 100, track) / 100
        s1 = min(max_w / max(w1, 1e-6), size_hi)
        if s1 >= size_lo * soft:
            return s1, [text]
    for n in range(max(2, min_lines), tries + 1):
        if len(balanced_wrap(font, text, size_hi, max_w, track, min_lines)) <= n:
            size = size_hi
        else:
            lo, hi = 1.0, size_hi
            for _ in range(14):
                mid = (lo + hi) / 2
                if len(balanced_wrap(font, text, mid, max_w, track, min_lines)) <= n:
                    lo = mid
                else:
                    hi = mid
            size = lo
        if size >= size_lo:
            return size, balanced_wrap(font, text, size, max_w, track, min_lines)
    return size_lo, balanced_wrap(font, text, size_lo, max_w, track, min_lines)


def text_drips(spans, baseline: float, size: float, rng, per_glyph=(0, 2)) -> Path:
    """Paint drips hanging off the baseline of lettering."""
    out = []
    for (a, b) in spans:
        k = int(rng.integers(per_glyph[0], per_glyph[1] + 1))
        for _ in range(k):
            w = size * rng.uniform(0.07, 0.11)
            x = rng.uniform(a + w, max(a + w + 1, b - w))
            out.append(drip(x, baseline - w * 0.2, w, size * rng.uniform(0.12, 0.45)))
    return Path.join(out)


# ---------------------------------------------------------------------------
# 5x7 bitmap alphabet for pixel art (hand drawn, original)
_PF = {
    "A": ".###.|#...#|#...#|#####|#...#|#...#|#...#", "B": "####.|#...#|#...#|####.|#...#|#...#|####.",
    "C": ".###.|#...#|#....|#....|#....|#...#|.###.", "D": "####.|#...#|#...#|#...#|#...#|#...#|####.",
    "E": "#####|#....|#....|####.|#....|#....|#####", "F": "#####|#....|#....|####.|#....|#....|#....",
    "G": ".###.|#...#|#....|#.###|#...#|#...#|.####", "H": "#...#|#...#|#...#|#####|#...#|#...#|#...#",
    "I": "#####|..#..|..#..|..#..|..#..|..#..|#####", "J": "..###|...#.|...#.|...#.|#..#.|#..#.|.##..",
    "K": "#...#|#..#.|#.#..|##...|#.#..|#..#.|#...#", "L": "#....|#....|#....|#....|#....|#....|#####",
    "M": "#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#", "N": "#...#|##..#|#.#.#|#..##|#...#|#...#|#...#",
    "O": ".###.|#...#|#...#|#...#|#...#|#...#|.###.", "P": "####.|#...#|#...#|####.|#....|#....|#....",
    "Q": ".###.|#...#|#...#|#...#|#.#.#|#..#.|.##.#", "R": "####.|#...#|#...#|####.|#.#..|#..#.|#...#",
    "S": ".####|#....|#....|.###.|....#|....#|####.", "T": "#####|..#..|..#..|..#..|..#..|..#..|..#..",
    "U": "#...#|#...#|#...#|#...#|#...#|#...#|.###.", "V": "#...#|#...#|#...#|#...#|#...#|.#.#.|..#..",
    "W": "#...#|#...#|#...#|#.#.#|#.#.#|##.##|#...#", "X": "#...#|#...#|.#.#.|..#..|.#.#.|#...#|#...#",
    "Y": "#...#|#...#|.#.#.|..#..|..#..|..#..|..#..", "Z": "#####|....#|...#.|..#..|.#...|#....|#####",
    "0": ".###.|#...#|#..##|#.#.#|##..#|#...#|.###.", "1": "..#..|.##..|..#..|..#..|..#..|..#..|.###.",
    "2": ".###.|#...#|....#|...#.|..#..|.#...|#####", "3": "####.|....#|....#|.###.|....#|....#|####.",
    "4": "...#.|..##.|.#.#.|#..#.|#####|...#.|...#.", "5": "#####|#....|####.|....#|....#|#...#|.###.",
    "6": ".###.|#....|#....|####.|#...#|#...#|.###.", "7": "#####|....#|...#.|..#..|.#...|.#...|.#...",
    "8": ".###.|#...#|#...#|.###.|#...#|#...#|.###.", "9": ".###.|#...#|#...#|.####|....#|....#|.###.",
    " ": "...|...|...|...|...|...|...", "!": "..#..|..#..|..#..|..#..|..#..|.....|..#..",
    "?": ".###.|#...#|....#|...#.|..#..|.....|..#..", ".": ".....|.....|.....|.....|.....|.....|..#..",
    "-": ".....|.....|.....|.###.|.....|.....|.....", "'": "..#..|..#..|.....|.....|.....|.....|.....",
    "&": ".##..|#..#.|.##..|.#...|#.#.#|#..#.|.##.#", "$": "..#..|.####|#.#..|.###.|..#.#|####.|..#..",
    "/": "....#|....#|...#.|..#..|.#...|#....|#....", ":": ".....|..#..|.....|.....|.....|..#..|.....",
}
PIXEL_FONT: Dict[str, np.ndarray] = {k: np.array([[c == "#" for c in row] for row in v.split("|")], bool)
                                     for k, v in _PF.items()}


def pixel_text(text: str, spacing: int = 1) -> np.ndarray:
    glyphs = [PIXEL_FONT.get(c.upper(), PIXEL_FONT["?"]) for c in text]
    if not glyphs:
        return np.zeros((7, 0), bool)
    w = sum(g.shape[1] for g in glyphs) + spacing * (len(glyphs) - 1)
    out = np.zeros((7, w), bool)
    x = 0
    for g in glyphs:
        out[:, x:x + g.shape[1]] = g
        x += g.shape[1] + spacing
    return out


# 3x5 bitmap alphabet for small print on pixel art (hand drawn, original)
_P3 = {
    "A": ".#.|#.#|###|#.#|#.#", "B": "##.|#.#|##.|#.#|##.", "C": ".##|#..|#..|#..|.##", "D": "##.|#.#|#.#|#.#|##.",
    "E": "###|#..|##.|#..|###", "F": "###|#..|##.|#..|#..", "G": ".##|#..|#.#|#.#|.##", "H": "#.#|#.#|###|#.#|#.#",
    "I": "###|.#.|.#.|.#.|###", "J": "..#|..#|..#|#.#|.#.", "K": "#.#|#.#|##.|#.#|#.#", "L": "#..|#..|#..|#..|###",
    "M": "#.#|###|###|#.#|#.#", "N": "##.|#.#|#.#|#.#|#.#", "O": ".#.|#.#|#.#|#.#|.#.", "P": "##.|#.#|##.|#..|#..",
    "Q": ".#.|#.#|#.#|##.|.##", "R": "##.|#.#|##.|#.#|#.#", "S": ".##|#..|.#.|..#|##.", "T": "###|.#.|.#.|.#.|.#.",
    "U": "#.#|#.#|#.#|#.#|###", "V": "#.#|#.#|#.#|#.#|.#.", "W": "#.#|#.#|###|###|#.#", "X": "#.#|#.#|.#.|#.#|#.#",
    "Y": "#.#|#.#|.#.|.#.|.#.", "Z": "###|..#|.#.|#..|###",
    "0": "###|#.#|#.#|#.#|###", "1": ".#.|##.|.#.|.#.|###", "2": "##.|..#|.#.|#..|###", "3": "##.|..#|.#.|..#|##.",
    "4": "#.#|#.#|###|..#|..#", "5": "###|#..|##.|..#|##.", "6": ".##|#..|###|#.#|###", "7": "###|..#|.#.|.#.|.#.",
    "8": "###|#.#|###|#.#|###", "9": "###|#.#|###|..#|##.",
    " ": "...|...|...|...|...", ".": "...|...|...|...|.#.", ",": "...|...|...|.#.|#..", "-": "...|...|###|...|...",
    "$": ".##|##.|.#.|.##|##.", "/": "..#|..#|.#.|#..|#..", "'": ".#.|.#.|...|...|...", "&": ".#.|#.#|.#.|#.#|.##",
    ":": "...|.#.|...|.#.|...", "!": ".#.|.#.|.#.|...|.#.", "?": "##.|..#|.#.|...|.#.", "#": "#.#|###|#.#|###|#.#",
    "+": "...|.#.|###|.#.|...",
}
PIXEL_FONT_3X5: Dict[str, np.ndarray] = {k: np.array([[c == "#" for c in row] for row in v.split("|")], bool)
                                         for k, v in _P3.items()}


def pixel_text_tiny(text: str, spacing: int = 1) -> np.ndarray:
    glyphs = [PIXEL_FONT_3X5.get(c.upper(), PIXEL_FONT_3X5["?"]) for c in text]
    if not glyphs:
        return np.zeros((5, 0), bool)
    w = sum(g.shape[1] for g in glyphs) + spacing * (len(glyphs) - 1)
    out = np.zeros((5, w), bool)
    x = 0
    for g in glyphs:
        out[:, x:x + g.shape[1]] = g
        x += g.shape[1] + spacing
    return out
