# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Rasterise pulpsaint/static/favicon.svg into the ICO and PNG sizes the web UI serves.

Needs cairosvg (dev only, not a package dependency). Usage:
    python tools/build_favicon.py
"""
from __future__ import annotations

import sys
import io
import struct
from pathlib import Path

try:
    import cairosvg
except ImportError:
    sys.exit("cairosvg is required to rebuild the favicon rasters (pip install cairosvg)")

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "pulpsaint" / "static"
SVG = (STATIC / "favicon.svg").read_bytes()


def png(size: int) -> Image.Image:
    dest = STATIC / f"_tmp_{size}.png"
    cairosvg.svg2png(bytestring=SVG, write_to=str(dest), output_width=size, output_height=size)
    im = Image.open(dest).convert("RGBA")
    dest.unlink()
    return im


def main() -> None:
    sizes = {16: None, 32: None, 48: None, 180: STATIC / "apple-touch-icon.png",
             192: STATIC / "icon-192.png", 512: STATIC / "icon-512.png"}
    rendered = {n: png(n) for n in sizes}
    for n, path in sizes.items():
        if path is not None:
            rendered[n].save(path, "PNG")
            print(path.name, rendered[n].size)
    ico = STATIC / "favicon.ico"
    write_ico(ico, [rendered[16], rendered[32], rendered[48]])
    print(ico.name, "16/32/48", ico.stat().st_size, "bytes")


def write_ico(path: Path, images: list) -> None:
    """Write a multi-size ICO whose entries are PNG images (supported since Windows Vista)."""
    blobs = []
    for im in images:
        buf = io.BytesIO()
        im.convert("RGBA").save(buf, "PNG")
        blobs.append(buf.getvalue())
    count = len(images)
    offset = 6 + 16 * count
    out = bytearray(struct.pack("<HHH", 0, 1, count))
    data = bytearray()
    for im, blob in zip(images, blobs):
        w, h = im.size
        out += struct.pack("<BBBBHHII", w if w < 256 else 0, h if h < 256 else 0,
                           0, 0, 1, 32, len(blob), offset)
        data += blob
        offset += len(blob)
    path.write_bytes(bytes(out) + bytes(data))


if __name__ == "__main__":
    main()
