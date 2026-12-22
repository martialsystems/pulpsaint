# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Build the review gallery: every style, layout and subject, plus one contact
sheet per style.  python tools/make_gallery.py OUTDIR"""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pulpsaint.cli import write  # noqa: E402
from pulpsaint.compose import Settings  # noqa: E402
from pulpsaint.sheet import contact_sheet  # noqa: E402

P = "print"
C = "cartoon"
X = "pixel"
GALLERY = [
    # style, seed, layout, template, subject, palette
    (P, 101, "poster", "headliner", "skull", "sludge"),
    (P, 102, "poster", "horizon", "hotdog", "totality"),
    (P, 103, "poster", "icon", "moth", "bubblegum"),
    (P, 104, "poster", "headliner", "mushroom", "acid"),
    (P, 105, "poster", "horizon", "ufo", "lake"),
    (P, 106, "poster", "icon", "kraken", "creamsicle"),
    (P, 107, "poster", "headliner", "frog", "fen"),
    (P, 108, "poster", "horizon", "eyeball", "rustbelt"),
    (P, 109, "poster", "icon", "possum", "pumpkin"),
    (P, 110, "card", None, "cat", "nightshift"),
    (P, 111, "card", None, "crow", "sludge"),
    (P, 112, "sticker", None, "dog", "creamsicle"),
    (P, 113, "sticker", None, "bomb", "totality"),
    (P, 114, "tile", None, "fish", "lake"),
    (P, 115, "poster", "headliner", "ghost", "nightshift"),
    (P, 116, "poster", "icon", "snake", "acid"),
    (C, 201, "poster", "headliner", "sunface", "pumpkin"),
    (C, 202, "poster", "horizon", "planet", "bubblegum"),
    (C, 203, "sticker", None, "frog", "fen"),
    (C, 204, "sticker", None, "coffee", "sludge"),
    (C, 205, "card", None, "skull", "creamsicle"),
    (C, 206, "tile", None, "cactus", "acid"),
    (C, 207, "poster", "icon", "crow", "lake"),
    (C, 208, "sticker", None, "kraken", "totality"),
    (X, 301, "poster", "headliner", "cat", "totality"),
    (X, 302, "poster", "horizon", "mushroom", "lake"),
    (X, 303, "sticker", None, "ghost", "pumpkin"),
    (X, 304, "sticker", None, "hotdog", "sludge"),
    (X, 305, "card", None, "moth", "fen"),
    (X, 306, "tile", None, "skull", "acid"),
    (X, 307, "poster", "icon", "dog", "creamsicle"),
    (X, 308, "sticker", None, "eyeball", "nightshift"),
]


def main(out):
    os.makedirs(out, exist_ok=True)
    per = {}
    for style, seed, layout, tmpl, subj, pal in GALLERY:
        s = Settings(seed=seed, style=style, layout=layout, template=tmpl, subject=subj, palette=pal,
                     width=1500 if style != "pixel" else 1200)
        info = write(s, outdir=out)
        st = info["settings"]
        label = f"#{seed} {st['layout']} {st['subject']} {st['palette']}"
        per.setdefault(style, []).append((Image.open(info["png"]), label))
        print(info["png"], flush=True)
    for style, items in per.items():
        p = os.path.join(out, f"contact-sheet-{style}.png")
        contact_sheet(items, cols=4, thumb=360, title=f"PULPSAINT  {style.upper()} STYLE").save(p)
        print(p)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "gallery")
