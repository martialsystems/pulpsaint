# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Procedural textures: value noise, domain warp, paper, grain, halftone, Bayer."""
from __future__ import annotations

import math

import numpy as np
from .npimg import blur, sample, upsample


def vnoise(W: int, H: int, scale: float, rng: np.random.Generator, octaves: int = 4, persist: float = 0.5) -> np.ndarray:
    out = np.zeros((H, W), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cell = max(2.0, scale / (2 ** o))
        gh, gw = int(H / cell) + 3, int(W / cell) + 3
        g = rng.random((gh, gw)).astype(np.float32)
        out += amp * upsample(g, cell, H, W)
        tot += amp
        amp *= persist
    out /= tot
    return (out - out.min()) / (out.max() - out.min() + 1e-6)


def warp(field: np.ndarray, dx: np.ndarray, dy: np.ndarray) -> np.ndarray:
    H, W = field.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    return sample(field, yy + dy, xx + dx, mode="reflect")


def warped_noise(W, H, scale, rng, amt=120.0, octaves=4) -> np.ndarray:
    base = vnoise(W, H, scale, rng, octaves)
    qx = vnoise(W, H, scale * 1.3, rng, 3) - .5
    qy = vnoise(W, H, scale * 1.3, rng, 3) - .5
    return warp(base, qx * amt, qy * amt)


def halftone(cov: np.ndarray, cell: float = 10.0, angle: float = 15.0, soft: float = 0.08) -> np.ndarray:
    H, W = cov.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    a = math.radians(angle)
    u = (xx * math.cos(a) + yy * math.sin(a)) * 2 * math.pi / cell
    v = (-xx * math.sin(a) + yy * math.cos(a)) * 2 * math.pi / cell
    screen = (np.cos(u) + np.cos(v)) * 0.25 + 0.5
    return np.clip((cov - (1 - screen)) / soft + 0.5, 0, 1).astype(np.float32)


def paper(W, H, rng, tone=(246, 238, 220), fiber=0.05) -> np.ndarray:
    n = vnoise(W, H, 6, rng, 2) - .5
    blot = vnoise(W, H, 300, rng, 3) - .5
    base = np.array(tone, np.float32)[None, None, :] / 255.0
    img = base * (1 + n[..., None] * fiber + blot[..., None] * 0.035)
    return np.clip(img, 0, 1).astype(np.float32)


def grain(W, H, rng, amt) -> np.ndarray:
    g = rng.random((H, W)).astype(np.float32)
    g = blur(g, 1)
    g = (g - g.mean()) / (g.std() + 1e-6)
    return np.clip(1 - amt * np.clip(g, 0, 3) * 0.5, 0, 1).astype(np.float32)


BAYER4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) + 0.5) / 16.0


def bayer(H: int, W: int) -> np.ndarray:
    return np.tile(BAYER4, (H // 4 + 1, W // 4 + 1))[:H, :W]
