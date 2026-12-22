# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Small numpy-only image helpers (so the project needs no SciPy)."""
from __future__ import annotations

import numpy as np


def _smooth(t):
    return t * t * (3 - 2 * t)


def upsample(g: np.ndarray, cell: float, H: int, W: int) -> np.ndarray:
    """Smooth (smoothstep-bilinear) interpolation of a coarse grid onto H x W."""
    ys = np.arange(H, dtype=np.float32) / cell
    xs = np.arange(W, dtype=np.float32) / cell
    y0 = np.floor(ys).astype(int)
    x0 = np.floor(xs).astype(int)
    ty = _smooth(ys - y0)[:, None]
    tx = _smooth(xs - x0)[None, :]
    y1 = np.minimum(y0 + 1, g.shape[0] - 1)
    x1 = np.minimum(x0 + 1, g.shape[1] - 1)
    y0 = np.minimum(y0, g.shape[0] - 1)
    x0 = np.minimum(x0, g.shape[1] - 1)
    a = g[y0][:, x0]
    b = g[y0][:, x1]
    c = g[y1][:, x0]
    d = g[y1][:, x1]
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def sample(field: np.ndarray, yy: np.ndarray, xx: np.ndarray, mode: str = "nearest") -> np.ndarray:
    """Bilinear lookup of field at fractional coordinates."""
    H, W = field.shape
    if mode == "reflect":
        yy = np.abs(yy)
        xx = np.abs(xx)
        yy = np.where(yy > H - 1, 2 * (H - 1) - yy, yy)
        xx = np.where(xx > W - 1, 2 * (W - 1) - xx, xx)
    yy = np.clip(yy, 0, H - 1)
    xx = np.clip(xx, 0, W - 1)
    y0 = np.floor(yy).astype(int)
    x0 = np.floor(xx).astype(int)
    y1 = np.minimum(y0 + 1, H - 1)
    x1 = np.minimum(x0 + 1, W - 1)
    ty = yy - y0
    tx = xx - x0
    return ((field[y0, x0] * (1 - tx) + field[y0, x1] * tx) * (1 - ty) +
            (field[y1, x0] * (1 - tx) + field[y1, x1] * tx) * ty)


def blur(a: np.ndarray, passes: int = 1) -> np.ndarray:
    """Binomial 3x3 blur, repeated (approximates a small Gaussian)."""
    out = a.astype(np.float32)
    for _ in range(passes):
        p = np.pad(out, ((1, 1), (0, 0)), mode="edge")
        out = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
        p = np.pad(out, ((0, 0), (1, 1)), mode="edge")
        out = (p[:, :-2] + 2 * p[:, 1:-1] + p[:, 2:]) / 4
    return out


def min3(a: np.ndarray) -> np.ndarray:
    p = np.pad(a, 1, mode="edge")
    out = a.copy()
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            np.minimum(out, p[dy:dy + a.shape[0], dx:dx + a.shape[1]], out=out)
    return out


def shift(a: np.ndarray, dx: float, dy: float, mode: str = "constant") -> np.ndarray:
    """Move an image by (dx, dy) pixels with bilinear resampling."""
    H, W = a.shape
    ix, iy = int(np.floor(dx)), int(np.floor(dy))
    fx, fy = dx - ix, dy - iy
    pad = max(abs(ix), abs(iy)) + 2
    p = np.pad(a, pad, mode="edge" if mode == "nearest" else "constant")

    def win(ox, oy):
        return p[pad - oy: pad - oy + H, pad - ox: pad - ox + W]

    return ((win(ix, iy) * (1 - fx) + win(ix + 1, iy) * fx) * (1 - fy) +
            (win(ix, iy + 1) * (1 - fx) + win(ix + 1, iy + 1) * fx) * fy).astype(a.dtype)


def neighbours4(m: np.ndarray) -> np.ndarray:
    p = np.pad(m.astype(np.int16), 1)
    return p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]


def dilate4(m: np.ndarray) -> np.ndarray:
    return m | (neighbours4(m) > 0)


def dilate8(m: np.ndarray) -> np.ndarray:
    p = np.pad(m, 1)
    out = m.copy()
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            out |= p[dy:dy + m.shape[0], dx:dx + m.shape[1]]
    return out


def erode4(m: np.ndarray) -> np.ndarray:
    return m & (neighbours4(m) == 4)


def open4(m):
    return dilate4(erode4(m))


def close4(m):
    return erode4(dilate4(m))


def count_components(m: np.ndarray) -> int:
    """4-connected component count (flood fill; meant for small pixel grids)."""
    seen = np.zeros_like(m, bool)
    H, W = m.shape
    n = 0
    ys, xs = np.nonzero(m)
    for y, x in zip(ys.tolist(), xs.tolist()):
        if seen[y, x]:
            continue
        n += 1
        stack = [(y, x)]
        seen[y, x] = True
        while stack:
            cy, cx = stack.pop()
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < H and 0 <= nx < W and m[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
    return n
