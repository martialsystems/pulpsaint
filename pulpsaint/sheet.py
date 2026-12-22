# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Contact sheets: thumbnails on a grid with a caption under each."""
from __future__ import annotations

from typing import List, Sequence, Tuple

import numpy as np
from PIL import Image

from .raster import rasterize
from .text import text_path, text_width


def caption(text: str, w: int, h: int = 28, color=(30, 26, 32), bg=(250, 248, 242)) -> Image.Image:
    size = h * 0.55
    tw = text_width("archivo", text, size)
    if tw > w - 8:
        size *= (w - 8) / tw
    p, _, _ = text_path("archivo", text, w / 2, h * 0.68, size, "middle")
    cov = rasterize(p, w, h)
    img = np.ones((h, w, 3), np.float32) * np.array(bg, np.float32) / 255
    img = img * (1 - cov[..., None]) + np.array(color, np.float32)[None, None] / 255 * cov[..., None]
    return Image.fromarray((img * 255).astype(np.uint8))


def contact_sheet(items: Sequence[Tuple[Image.Image, str]], cols: int = 4, thumb: int = 360, pad: int = 16,
                  title: str = "") -> Image.Image:
    thumbs: List[Tuple[Image.Image, str]] = []
    th_max = 0
    for im, label in items:
        im = im.convert("RGBA")
        h = int(round(im.height * thumb / im.width))
        resample = Image.NEAREST if im.width < thumb or _is_pixel(im) else Image.LANCZOS
        t = im.resize((thumb, h), resample)
        bg = Image.new("RGBA", t.size, (255, 255, 255, 255))
        thumbs.append((Image.alpha_composite(bg, t).convert("RGB"), label))
        th_max = max(th_max, h)
    rows = (len(thumbs) + cols - 1) // cols
    cap_h = 28
    head = 60 if title else 0
    W = cols * thumb + (cols + 1) * pad
    H = head + rows * (th_max + cap_h) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (250, 248, 242))
    if title:
        sheet.paste(caption(title, W, 50), (0, 6))
    for i, (t, label) in enumerate(thumbs):
        r, c = divmod(i, cols)
        x = pad + c * (thumb + pad)
        y = head + pad + r * (th_max + cap_h + pad)
        sheet.paste(t, (x, y))
        sheet.paste(caption(label, thumb, cap_h), (x, y + t.height))
    return sheet


def _is_pixel(im: Image.Image) -> bool:
    """Nearest-neighbour upscales have runs of identical pixels; keep them crisp."""
    a = np.asarray(im.convert("RGB"))[:64, :64]
    return bool((a[:, 1:] == a[:, :-1]).all(axis=2).mean() > 0.93)
