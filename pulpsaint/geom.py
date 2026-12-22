# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Vector geometry. A Path is a list of closed polygons (float arrays, N x 2).

Fill rule is nonzero winding, so overlapping pieces drawn the same way round
union together and font counters (wound the other way) stay open.
Everything here is plain math: no images, no external art.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, List, Sequence, Tuple

import numpy as np

Pt = Tuple[float, float]
TAU = 2 * math.pi


def _seg_count(r: float, lo: int = 16, hi: int = 240) -> int:
    """Segments for a round shape. Unit-space shapes (r < 4) are scaled up
    later, so they always get a generous fixed count."""
    if abs(r) < 4:
        return 96 if lo >= 16 else 32
    return int(min(hi, max(lo, abs(r) * TAU / 5.0)))


@dataclass
class Path:
    polys: List[np.ndarray] = field(default_factory=list)

    # -- combining -------------------------------------------------------
    def __add__(self, other: "Path") -> "Path":
        return Path(self.polys + other.polys)

    def __bool__(self) -> bool:
        return bool(self.polys)

    @staticmethod
    def join(paths: Iterable["Path"]) -> "Path":
        out: List[np.ndarray] = []
        for p in paths:
            out.extend(p.polys)
        return Path(out)

    # -- transforms ------------------------------------------------------
    def affine(self, m: np.ndarray) -> "Path":
        """m is a 2x3 matrix."""
        a = np.asarray(m, float)
        out = []
        for p in self.polys:
            q = p @ a[:, :2].T + a[:, 2]
            if np.linalg.det(a[:, :2]) < 0:
                q = q[::-1]
            out.append(q)
        return Path(out)

    def translate(self, dx: float, dy: float) -> "Path":
        return Path([p + (dx, dy) for p in self.polys])

    def scale(self, sx: float, sy: float | None = None, cx: float = 0.0, cy: float = 0.0) -> "Path":
        sy = sx if sy is None else sy
        return self.affine(np.array([[sx, 0, cx - sx * cx], [0, sy, cy - sy * cy]]))

    def rotate(self, deg: float, cx: float = 0.0, cy: float = 0.0) -> "Path":
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        return self.affine(np.array([[c, -s, cx - c * cx + s * cy], [s, c, cy - s * cx - c * cy]]))

    def mirror_x(self, cx: float = 0.0) -> "Path":
        return self.affine(np.array([[-1, 0, 2 * cx], [0, 1, 0]]))

    def place(self, cx: float, cy: float, s: float, rot: float = 0.0, flip: bool = False) -> "Path":
        p = self.mirror_x() if flip else self
        if rot:
            p = p.rotate(rot)
        return p.scale(s).translate(cx, cy)

    def oriented(self) -> "Path":
        """Every polygon made counter-clockwise (positive), for unions of pieces."""
        out = []
        for p in self.polys:
            out.append(p if signed_area(p) >= 0 else p[::-1])
        return Path(out)

    def reversed(self) -> "Path":
        return Path([p[::-1] for p in self.polys])

    def bbox(self) -> Tuple[float, float, float, float]:
        if not self.polys:
            return (0.0, 0.0, 0.0, 0.0)
        a = np.concatenate(self.polys)
        return float(a[:, 0].min()), float(a[:, 1].min()), float(a[:, 0].max()), float(a[:, 1].max())

    def svg_d(self, scale: float = 1.0) -> str:
        parts = []
        for p in self.polys:
            q = p * scale
            parts.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in q) + "Z")
        return "".join(parts)


def signed_area(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


# ---------------------------------------------------------------------------
# primitives (all return Path)

def poly(pts: Sequence[Pt]) -> Path:
    return Path([np.asarray(pts, float)])


def rect(x: float, y: float, w: float, h: float) -> Path:
    return poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])


def ellipse(cx: float, cy: float, rx: float, ry: float, rot: float = 0.0, n: int | None = None) -> Path:
    n = n or _seg_count(max(rx, ry))
    t = np.linspace(0, TAU, n, endpoint=False)
    x, y = np.cos(t) * rx, np.sin(t) * ry
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return Path([np.stack([cx + x * c - y * s, cy + x * s + y * c], 1)])


def circle(cx: float, cy: float, r: float) -> Path:
    return ellipse(cx, cy, r, r)


def ring(cx: float, cy: float, r0: float, r1: float) -> Path:
    """Annulus: outer ccw, inner cw (hole under nonzero)."""
    return circle(cx, cy, r1) + circle(cx, cy, r0).reversed()


def round_rect(x: float, y: float, w: float, h: float, r: float) -> Path:
    r = min(r, w / 2, h / 2)
    pts: List[Pt] = []
    for (cx, cy, a0) in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for t in np.linspace(math.radians(a0), math.radians(a0 + 90), 10):
            pts.append((cx + math.cos(t) * r, cy + math.sin(t) * r))
    return poly(pts)


def catmull(pts: Sequence[Pt], closed: bool = True, t: float = 0.5, res: int = 10) -> np.ndarray:
    """Sample a Catmull-Rom style cubic through pts."""
    P = np.asarray(pts, float)
    n = len(P)
    if n < 3:
        return P
    out = []
    rng_ = range(n) if closed else range(n - 1)
    ts = np.linspace(0, 1, res, endpoint=False)[:, None]
    for i in rng_:
        p0 = P[(i - 1) % n] if (closed or i > 0) else P[0]
        p1 = P[i]
        p2 = P[(i + 1) % n]
        p3 = P[(i + 2) % n] if (closed or i + 2 < n) else P[-1]
        c1 = p1 + (p2 - p0) * t / 3
        c2 = p2 - (p3 - p1) * t / 3
        u = 1 - ts
        out.append(u ** 3 * p1 + 3 * u * u * ts * c1 + 3 * u * ts * ts * c2 + ts ** 3 * p2)
    if not closed:
        out.append(P[-1:])
    return np.concatenate(out)


def smooth(pts: Sequence[Pt], t: float = 0.5, res: int = 10) -> Path:
    return Path([catmull(pts, True, t, res)])


def blob_pts(cx, cy, rx, ry, rng, amp=0.15, n=14, rot=0.0) -> List[Pt]:
    ph = rng.uniform(0, TAU, 3)
    fr = (2, 3, 5)
    pts = []
    c, s = math.cos(rot), math.sin(rot)
    for i in range(n):
        a = i / n * TAU
        k = 1 + amp * sum(math.sin(a * fr[j] + ph[j]) / (j + 1) for j in range(3)) + rng.uniform(-amp, amp) * .3
        x, y = math.cos(a) * rx * k, math.sin(a) * ry * k
        pts.append((cx + x * c - y * s, cy + x * s + y * c))
    return pts


def blob(cx, cy, rx, ry, rng, amp=0.15, n=14, rot=0.0) -> Path:
    return smooth(blob_pts(cx, cy, rx, ry, rng, amp, n, rot))


def star(cx, cy, r0, r1, n=5, rot=-90.0) -> Path:
    pts = []
    for i in range(n * 2):
        a = math.radians(rot) + i * math.pi / n
        rr = r0 if i % 2 == 0 else r1
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    return poly(pts)


def sparkle(cx, cy, r, pinch=0.18) -> Path:
    pts = []
    for i in range(4):
        a0 = i * math.pi / 2 - math.pi / 2
        for t in np.linspace(0, 1, 12, endpoint=False):
            # concave edge between two tips
            a = a0 + t * math.pi / 2
            rr = r * (pinch + (1 - pinch) * (abs(1 - 2 * t) ** 2.6))
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    return poly(pts)


def rays(cx, cy, n, r0, r1, rng=None, wob=0.0, phase=0.0, duty=0.5) -> Path:
    out = []
    for i in range(n):
        a0 = (i + phase) / n * TAU
        a1 = (i + phase + duty) / n * TAU
        rr = r1 * (1 + (rng.uniform(-wob, wob) if rng is not None and wob else 0))
        out.append(np.array([(cx + math.cos(a0) * r0, cy + math.sin(a0) * r0),
                             (cx + math.cos(a0) * rr, cy + math.sin(a0) * rr),
                             (cx + math.cos(a1) * rr, cy + math.sin(a1) * rr),
                             (cx + math.cos(a1) * r0, cy + math.sin(a1) * r0)]))
    return Path(out).oriented()


def wave_band(x0, x1, y, h, amp, freq, phase, step=6.0) -> Path:
    xs = np.arange(x0, x1 + step, step)
    top = np.stack([xs, y + amp * np.sin(xs * freq + phase)], 1)
    bot = np.stack([xs[::-1], y + h + amp * np.sin(xs[::-1] * freq + phase + 0.5)], 1)
    return Path([np.concatenate([top, bot])])


def drip(x, y, w, length) -> Path:
    """One paint drip hanging from (x, y), w wide, with a round bulb at the end."""
    pts = [(x - w / 2, y - w * 0.4)]
    for t in np.linspace(0, 1, 10):
        pts.append((x - w / 2 + (w * 0.08) * t, y + length * t))
    bulb = w * 0.62
    for a in np.linspace(math.pi, 0, 14):
        pts.append((x + math.cos(a) * bulb, y + length + math.sin(a) * bulb * 0.95))
    for t in np.linspace(1, 0, 10):
        pts.append((x + w / 2 - (w * 0.08) * t, y + length * t))
    pts.append((x + w / 2, y - w * 0.4))
    return Path([catmull(pts, True, 0.3, 3)]).oriented()


def drips(x0, x1, y, rng, n=9, minl=30.0, maxl=200.0, wmin=10.0, wmax=30.0) -> Path:
    xs = np.sort(rng.uniform(x0, x1, n))
    return Path.join(drip(float(x), y, float(rng.uniform(wmin, wmax)), float(rng.uniform(minl, maxl))) for x in xs)


def stroke(pts: Sequence[Pt], w: float, closed: bool = False, cap_round: bool = True, min_turn: float = 0.0) -> Path:
    """Polyline stroked to a filled outline: segment quads + round joins (union).

    min_turn (radians) skips the round join where the line barely turns; the
    quads already overlap there, so densely sampled curves stay light."""
    P = np.asarray(pts, float)
    if closed:
        P = np.concatenate([P, P[:1]])
    pieces = []
    h = w / 2
    for a, b in zip(P[:-1], P[1:]):
        d = b - a
        L = math.hypot(*d)
        if L < 1e-9:
            continue
        nrm = np.array([-d[1], d[0]]) / L * h
        pieces.append(np.array([a + nrm, b + nrm, b - nrm, a - nrm]))
    nj = 24 if h < 4 else _seg_count(h, 10, 48)
    t = np.linspace(0, TAU, nj, endpoint=False)
    circ = np.stack([np.cos(t), np.sin(t)], 1) * h
    n = len(P)
    for i, p in enumerate(P):
        end = (i == 0 or i == n - 1) and not closed
        if end and not cap_round:
            continue
        if min_turn and not end and 0 < i < n - 1:
            a = P[i] - P[i - 1]
            b = P[i + 1] - P[i]
            na, nb = np.linalg.norm(a), np.linalg.norm(b)
            if na > 1e-9 and nb > 1e-9:
                cosang = float(np.dot(a, b) / (na * nb))
                if cosang > math.cos(min_turn):
                    # gentle turn: a bevel closes the wedge on the outside of the
                    # bend (a round join here would cost a whole circle)
                    n_a = np.array([-a[1], a[0]]) / na * h
                    n_b = np.array([-b[1], b[0]]) / nb * h
                    pieces.append(np.array([p, p + n_a, p + n_b]))
                    pieces.append(np.array([p, p - n_a, p - n_b]))
                    continue
        pieces.append(circ + p)
    return Path(pieces).oriented()


def outline(path: Path, w: float) -> Path:
    """A centred line of width w along every contour of path."""
    out = []
    for poly_ in path.polys:
        if len(poly_) >= 2:
            out.extend(stroke(poly_, w, closed=True, min_turn=0.35).polys)
    return Path(out)


def grow(path: Path, r: float) -> Path:
    """path dilated by r (union of the fill and a 2r line along its edges)."""
    return path + outline(path, 2 * r)


def taper(spine: Sequence[Pt], w0: float, w1: float) -> Path:
    """A filled tapering limb along a spine (tentacles, tails, legs)."""
    S = np.asarray(spine, float)
    n = len(S)
    left, right = [], []
    for i in range(n):
        q = S[min(i + 1, n - 1)] - S[max(i - 1, 0)]
        nn = np.array([-q[1], q[0]])
        nn /= (np.linalg.norm(nn) + 1e-9)
        w = w0 + (w1 - w0) * (i / (n - 1))
        left.append(S[i] + nn * w / 2)
        right.append(S[i] - nn * w / 2)
    tip = S[-1] + (S[-1] - S[-2]) / (np.linalg.norm(S[-1] - S[-2]) + 1e-9) * w1 * 0.5
    pts = left + [tip] + right[::-1]
    return Path([catmull(pts, True, 0.4, 4)]).oriented()


def bezier(p0: Pt, c: Pt, p1: Pt, n: int = 40) -> List[Pt]:
    out = []
    for i in range(n):
        t = i / (n - 1)
        out.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
                    (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1]))
    return out


def wiggle_spine(x, y, ang, L, n, rng, curl=0.0, wig=0.4) -> List[Pt]:
    pts = [(x, y)]
    a = ang
    ph = rng.uniform(0, TAU)
    for i in range(1, n):
        a += curl * 3 * (i / n) ** 2 / n + math.sin(i * 12 / n + ph) * wig * 2 / n
        x += math.cos(a) * L / n
        y += math.sin(a) * L / n
        pts.append((x, y))
    return pts


def arc_pts(cx, cy, r, a0, a1, n=24) -> List[Pt]:
    return [(cx + math.cos(t) * r, cy + math.sin(t) * r) for t in np.linspace(math.radians(a0), math.radians(a1), n)]


def mirror_pts(pts: Sequence[Pt], cx: float = 0.0) -> List[Pt]:
    return [(2 * cx - x, y) for x, y in pts]


def sym(half: Sequence[Pt], cx: float = 0.0) -> Path:
    """Closed symmetric outline from its left half listed top to bottom."""
    right = mirror_pts(half, cx)[::-1]
    return smooth(list(half) + right)
