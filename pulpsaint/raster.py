# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Our own nonzero-winding scanline rasteriser (numpy only) plus mask tools.

A Path in canvas units is scaled by `k` to pixels and sampled ss x ss per
pixel, then box-filtered down. No SVG library, no external renderer.
"""
from __future__ import annotations

import math

import numpy as np

from .geom import Path

BAND_CELLS = 6_000_000   # sample cells per band of the scanline rasteriser


def rasterize(path: Path, W: int, H: int, k: float = 1.0, ss: int = 4) -> np.ndarray:
    """Coverage in [0, 1], shape (H, W)."""
    out = np.zeros((H, W), np.float32)
    if not path.polys:
        return out
    edges = []
    for p in path.polys:
        if len(p) < 3:
            continue
        q = p * (k * ss)
        edges.append(np.concatenate([q, np.roll(q, -1, 0)], 1))
    if not edges:
        return out
    E = np.concatenate(edges)  # x0 y0 x1 y1 in subpixels
    E = E[E[:, 1] != E[:, 3]]
    if not len(E):
        return out
    ymin = np.minimum(E[:, 1], E[:, 3])
    ymax = np.maximum(E[:, 1], E[:, 3])
    WS, HS = W * ss, H * ss
    by0 = max(0, int(math.floor(ymin.min() / ss)) * ss)
    by1 = min(HS, int(math.ceil(ymax.max() / ss + 1)) * ss)
    allx = np.concatenate([E[:, 0], E[:, 2]])
    bx0 = max(0, int(math.floor(allx.min() / ss)) * ss)
    bx1 = min(WS, int(math.ceil(allx.max() / ss + 1)) * ss)
    if by1 <= by0 or bx1 <= bx0:
        return out
    wb = bx1 - bx0
    # rows sampled at j + 0.5
    r0 = np.ceil(ymin - 0.5).astype(np.int64)
    r1 = np.ceil(ymax - 0.5).astype(np.int64)  # exclusive
    r0 = np.clip(r0, by0, by1)
    r1 = np.clip(r1, by0, by1)
    # work in horizontal bands of sample rows so the big temporaries stay small
    # (a 2000 px wide poster would otherwise need over a gigabyte at 4x sampling)
    step = max(ss, (BAND_CELLS // max(wb, 1)) // ss * ss)
    for bs in range(by0, by1, step):
        be = min(by1, bs + step)
        rb0, rb1 = np.clip(r0, bs, be), np.clip(r1, bs, be)
        cnt = rb1 - rb0
        keep = cnt > 0
        if not keep.any():
            continue
        Eb, rb0, cnt = E[keep], rb0[keep], cnt[keep]
        idx = np.repeat(np.arange(len(Eb)), cnt)
        offs = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        rows = rb0[idx] + offs
        x0, y0, x1, y1 = Eb[idx, 0], Eb[idx, 1], Eb[idx, 2], Eb[idx, 3]
        yc = rows + 0.5
        xc = x0 + (yc - y0) * (x1 - x0) / (y1 - y0)
        wind = np.where(y1 > y0, 1, -1).astype(np.int32)
        col = np.clip(np.ceil(xc - 0.5).astype(np.int64) - bx0, 0, wb)
        hbb = be - bs
        flat = (rows - bs) * (wb + 1) + col
        acc = np.bincount(flat, weights=wind, minlength=hbb * (wb + 1)).astype(np.int32)
        acc = acc.reshape(hbb, wb + 1)[:, :wb]
        m = (np.cumsum(acc, axis=1, dtype=np.int32) != 0).astype(np.float32)
        cov = m.reshape(hbb // ss, ss, wb // ss, ss).mean(axis=(1, 3))
        out[bs // ss: be // ss, bx0 // ss: bx1 // ss] = cov
    return out


def hard(path: Path, W: int, H: int, k: float = 1.0) -> np.ndarray:
    """Binary mask with pixel-centre sampling (for pixel art grids)."""
    return rasterize(path, W, H, k, ss=1) > 0.5


def over(img: np.ndarray, cov: np.ndarray, color) -> np.ndarray:
    c = np.asarray(color, np.float32)
    if c.max() > 1.0:
        c = c / 255.0
    a = np.clip(cov, 0, 1)[..., None]
    return img * (1 - a) + c[None, None, :] * a
