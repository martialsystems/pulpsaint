# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Background builders. Each adds items to a Scene inside a region."""
from __future__ import annotations

import math
from typing import Callable, Dict, Tuple

import numpy as np
from .npimg import blur, sample

from .geom import Path, circle, poly, rays, rect, ring, wave_band, star, sparkle
from .scene import Scene

Region = Tuple[float, float, float, float]
BACKGROUNDS: Dict[str, Callable] = {}


def background(fn):
    BACKGROUNDS[fn.__name__[3:]] = fn
    return fn


def _clip_rect(r: Region) -> Path:
    return rect(r[0], r[1], r[2] - r[0], r[3] - r[1])


@background
def bg_rays(sc: Scene, rng, a: str, b: str, region: Region, center=None):
    x0, y0, x1, y1 = region
    cx, cy = center or ((x0 + x1) / 2, (y0 + y1) / 2)
    R = math.hypot(max(cx - x0, x1 - cx), max(cy - y0, y1 - cy)) * 1.05
    n = int(rng.choice([24, 32, 40, 48]))
    sc.shape(rays(cx, cy, n, 0, R, rng, wob=0.0, duty=0.5), a, clip=_clip_rect(region))
    if b:
        sc.shape(rays(cx, cy, n, R * 0.18, R * rng.uniform(.55, .8), rng, wob=.25, phase=.5, duty=.28), b,
                 clip=_clip_rect(region), overprint=True)


@background
def bg_waves(sc: Scene, rng, a: str, b: str, region: Region, center=None):
    x0, y0, x1, y1 = region
    gap = rng.uniform(58, 80)
    h = gap * rng.uniform(.38, .5)
    amp = rng.uniform(6, 14)
    fr = rng.uniform(.008, .014)
    bands = Path.join(wave_band(x0 - 20, x1 + 20, y, h, amp, fr, i * .9) for i, y in enumerate(np.arange(y0 + 10, y1, gap)))
    sc.shape(bands, a, clip=_clip_rect(region))


@background
def bg_target(sc: Scene, rng, a: str, b: str, region: Region, center=None):
    x0, y0, x1, y1 = region
    cx, cy = center or ((x0 + x1) / 2, (y0 + y1) / 2)
    R = math.hypot(max(cx - x0, x1 - cx), max(cy - y0, y1 - cy))
    step = rng.uniform(40, 64)
    ra = Path.join(ring(cx, cy, r, r + step / 2) for r in np.arange(step / 2, R, step))
    sc.shape(ra, a, clip=_clip_rect(region))
    if b:
        rb = Path.join(ring(cx, cy, r, r + step / 5) for r in np.arange(step * .85, R, step * 2))
        sc.shape(rb, b, clip=_clip_rect(region))


@background
def bg_stripes(sc: Scene, rng, a: str, b: str, region: Region, center=None):
    x0, y0, x1, y1 = region
    w = rng.uniform(36, 60)
    ang = rng.choice([-30, 30, -45, 45])
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    L = math.hypot(x1 - x0, y1 - y0)
    st = Path.join(rect(cx - L, cy - L + k, 2 * L, w * .5) for k in np.arange(0, 2 * L, w))
    sc.shape(st.rotate(ang, cx, cy), a, clip=_clip_rect(region))


@background
def bg_checker(sc: Scene, rng, a: str, b: str, region: Region, center=None, horizon=None):
    """Melting perspective checkerboard floor from the horizon down."""
    x0, y0, x1, y1 = region
    hz = horizon if horizon is not None else y0
    cx = (x0 + x1) / 2 + rng.uniform(-80, 80)
    F = (y1 + 40 - hz)
    cw = (x1 - x0) / rng.uniform(5.5, 8) / F
    dz = cw * rng.uniform(1.8, 2.6)
    melt = rng.uniform(.25, .7)
    ph = rng.uniform(0, 6.28)

    def mp(X, z):
        X = X + melt * cw * 1.6 * math.sin(z / dz * .55 + ph)
        y = hz + F / z
        x = cx + X * F / z + melt * 14 * math.sin(X / cw * .7 + ph)
        return (x, y)

    polys = []
    z = 1.0
    j = 0
    while True:
        cell_w = cw * F / z
        if cell_w < 7:
            break
        nx = int(((x1 - x0) / 2 + 300) / cell_w) + 2
        for i in range(-nx, nx + 1):
            if (i + j) % 2:
                continue
            Xa, Xb = i * cw, (i + 1) * cw
            za, zb = z, z + dz
            pts = []
            for t in np.linspace(0, 1, 4, endpoint=False):
                pts.append(mp(Xa + (Xb - Xa) * t, za))
            for t in np.linspace(0, 1, 4, endpoint=False):
                pts.append(mp(Xb, za + (zb - za) * t))
            for t in np.linspace(1, 0, 4, endpoint=False):
                pts.append(mp(Xa + (Xb - Xa) * t, zb))
            for t in np.linspace(1, 0, 4, endpoint=False):
                pts.append(mp(Xa, za + (zb - za) * t))
            polys.append(np.array(pts))
        z += dz
        j += 1
    chk = Path(polys).oriented()
    clip = rect(x0, hz, x1 - x0, y1 - hz)
    sc.shape(chk, a, clip=clip)
    if b:
        sc.shape(chk, b, clip=clip, overprint=True, only="print", misreg=4)


@background
def bg_dots(sc: Scene, rng, a: str, b: str, region: Region, center=None):
    x0, y0, x1, y1 = region
    cx, cy = center or ((x0 + x1) / 2, (y0 + y1) / 2)
    R = math.hypot(x1 - x0, y1 - y0) / 2

    def fld(xx, yy):
        d = np.hypot(xx - cx, yy - cy) / R
        return np.clip(1.05 - d * .9, 0, 1) * ((xx >= x0) & (xx <= x1) & (yy >= y0) & (yy <= y1))

    sc.fieldfn(fld, a, ht=True, cell=16, angle=45, only="print")
    gap = rng.uniform(44, 60)
    dots = []
    for j, y in enumerate(np.arange(y0, y1 + gap, gap)):
        for x in np.arange(x0 + (gap / 2 if j % 2 else 0), x1 + gap, gap):
            d = math.hypot(x - cx, y - cy) / R
            r = gap * .36 * max(0.0, 1.05 - d * .9)
            if r > 2:
                dots.append(circle(x, y, r))
    sc.shape(Path.join(dots), a, clip=_clip_rect(region), only="flat", pixel_alt="dots", region=region)


@background
def bg_sky(sc: Scene, rng, a: str, b: str, region: Region, center=None, horizon=None):
    x0, y0, x1, y1 = region
    hz = horizon if horizon is not None else y1

    def fld(xx, yy):
        t = np.clip((yy - y0) / max(1.0, hz - y0), 0, 1)
        return (0.08 + t * 0.62) * ((yy <= hz) & (yy >= y0) & (xx >= x0) & (xx <= x1))

    sc.fieldfn(fld, a, ht=True, cell=13, angle=30, bands=3)


@background
def bg_contour(sc: Scene, rng, a: str, b: str, region: Region, center=None):
    """Psychedelic warped-noise contour bands (two inks, plus overprint)."""
    x0, y0, x1, y1 = region
    S = 6.0
    gw, gh = int((x1 - x0) / S) + 4, int((y1 - y0) / S) + 4
    from .noise import warped_noise
    f = warped_noise(gw, gh, 60, rng, 30)
    f = blur(f, 1)
    freq = rng.uniform(5, 8)
    if sc.coarse:
        freq *= .4   # a 64-96px grid can't hold fine bands; they turn into blotches

    def band_fn(k, n=3):
        def fld(xx, yy):
            v = sample(f, (yy - y0) / S, (xx - x0) / S)
            idx = np.floor(v * freq * n) % n
            inside = (xx >= x0) & (xx <= x1) & (yy >= y0) & (yy <= y1)
            return ((idx == k) & inside).astype(np.float32)
        return fld

    sc.fieldfn(band_fn(0), a)
    if b:
        sc.fieldfn(band_fn(1), b)


@background
def bg_starfield(sc: Scene, rng, a: str, b: str, region: Region, center=None):
    x0, y0, x1, y1 = region
    sc.shape(_clip_rect(region), a)
    st = []
    for _ in range(int((x1 - x0) * (y1 - y0) / 9000)):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        r = rng.uniform(5, 16)
        st.append(sparkle(x, y, r) if rng.random() < .4 else circle(x, y, r * .3))
    sc.shape(Path.join(st), "cream", clip=_clip_rect(region))


@background
def bg_flat(sc: Scene, rng, a: str, b: str, region: Region, center=None):
    pass


POSTER_BGS = ["rays", "waves", "target", "stripes", "dots", "contour", "starfield"]
