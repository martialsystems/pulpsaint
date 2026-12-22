# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""pulpsaint command line."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from typing import List, Optional

from PIL import Image

from .compose import FINISHES, LAYOUTS, STYLES, TEMPLATES, TITLE_FONTS, VERSION, Settings, random_seed, resolve
from .backgrounds import POSTER_BGS
from .palettes import PALETTES
from .render import render
from .subjects import subject_names


def _seed_arg(text: str):
    if str(text).lower() == "random":
        return "random"
    try:
        return int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid seed: {text}") from exc


def choose_seed(a) -> int:
    """Use --seed N as given. --random-seed or --seed random picks a fresh one and prints it."""
    if getattr(a, "random_seed", False) or getattr(a, "seed", None) == "random":
        seed = random_seed()
        print(f"seed {seed}")
        return seed
    return int(a.seed)


def _add_options(p: argparse.ArgumentParser):
    p.add_argument("--style", choices=STYLES, help="print (riso/screen, default pick), cartoon or pixel")
    p.add_argument("--layout", choices=LAYOUTS)
    p.add_argument("--subject", choices=subject_names())
    p.add_argument("--palette", choices=sorted(PALETTES))
    p.add_argument("--background", choices=POSTER_BGS)
    p.add_argument("--template", choices=TEMPLATES, help="poster layout template")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--title", help="lettering text (default: made up)")
    g.add_argument("--no-title", action="store_true", help="no lettering")
    p.add_argument("--font", choices=TITLE_FONTS)
    p.add_argument("--finish", choices=FINISHES, help="print style: riso (overprint) or screen (opaque)")
    p.add_argument("--width", type=int, help="output width in pixels (default 1200)")
    p.add_argument("--grid", type=int, help="pixel style: art grid width, e.g. 32 48 64 96")
    p.add_argument("--dither", dest="dither", action="store_true", default=None)
    p.add_argument("--no-dither", dest="dither", action="store_false")
    p.add_argument("--keyline", dest="keyline", action="store_true", default=None)
    p.add_argument("--no-keyline", dest="keyline", action="store_false")
    p.add_argument("--transparent", action="store_true", help="sticker: transparent background")
    p.add_argument("--date", help="gig poster date (default: made up)")
    p.add_argument("--venue", help="gig poster location (default: made up)")
    p.add_argument("--price", help="gig poster price (default: made up)")
    p.add_argument("--band", help="gig poster band / act name (default: made up)")
    p.add_argument("--no-band", action="store_true", help="gig poster: leave the band line off")
    p.add_argument("--no-date", action="store_true", help="gig poster: leave the date off")
    p.add_argument("--no-location", dest="no_venue", action="store_true", help="gig poster: leave the location off")
    p.add_argument("--no-price", action="store_true", help="gig poster: leave the price off")
    for part in ("title", "band", "info"):
        p.add_argument(f"--{part}-size", type=float, help=f"{part} text size scale, 0.5 to 2 (default 1)")
        p.add_argument(f"--{part}-color",
                       help=f"{part} text colour: a palette index 0-3, ink0-ink3, ink (the darkest), paper, black or white "
                            "(default: automatic)")
    p.add_argument("--swap", action="store_true", help="gig poster: the band text goes in the title slot and the title text in the band slot")


def _settings(a, seed: int) -> Settings:
    return Settings(seed=seed, style=a.style, layout=a.layout, subject=a.subject, palette=a.palette,
                    background=a.background, template=a.template,
                    title="" if a.no_title else a.title, font=a.font, finish=a.finish, width=a.width,
                    grid=a.grid, dither=a.dither, keyline=a.keyline, transparent=a.transparent,
                    date=a.date, venue=a.venue, price=a.price, band=a.band,
                    no_band=a.no_band, no_date=a.no_date, no_venue=a.no_venue, no_price=a.no_price,
                    title_size=a.title_size, band_size=a.band_size, info_size=a.info_size,
                    title_color=a.title_color, band_color=a.band_color, info_color=a.info_color, swap=a.swap)


def stem_for(s: Settings) -> str:
    return f"pulpsaint-{s.seed}-{s.style}-{s.layout}-{s.subject}"


def write(settings: Settings, out_png: Optional[str] = None, outdir: str = ".", svg: bool = True) -> dict:
    img, svg_doc, s = render(settings)
    if out_png is None:
        out_png = os.path.join(outdir, stem_for(s) + ".png")
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    img.save(out_png, optimize=False)
    with open(out_png, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    side = {"generator": "pulpsaint", "version": VERSION, "settings": s.to_json(), "png": os.path.basename(out_png),
            "png_sha256": digest, "size": list(img.size),
            "note": "Re-create with: pulpsaint again <this file>. Everything is procedural; no AI, no stock art."}
    if svg and svg_doc:
        svg_path = os.path.splitext(out_png)[0] + ".svg"
        with open(svg_path, "w") as fh:
            fh.write(svg_doc)
        side["svg"] = os.path.basename(svg_path)
    with open(os.path.splitext(out_png)[0] + ".json", "w") as fh:
        json.dump(side, fh, indent=2)
    return {**side, "png": out_png}


def _seed_range(text: str) -> List[int]:
    out: List[int] = []
    for part in text.split(","):
        if "-" in part[1:]:
            a, b = part.split("-", 1) if not part.startswith("-") else (part, part)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="pulpsaint", description="Procedural gig-poster, sticker and pixel art. No AI.")
    ap.add_argument("--version", action="version", version=f"pulpsaint {VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("render", help="make one image")
    r.add_argument("--seed", type=_seed_arg, default=1,
                   help="integer seed (same seed + settings = same image). Pass 'random' to pick one")
    r.add_argument("--random-seed", action="store_true",
                   help="pick a fresh seed and print it (same as --seed random)")
    r.add_argument("-o", "--out", help="output PNG path")
    r.add_argument("--no-svg", action="store_true")
    _add_options(r)

    b = sub.add_parser("batch", help="make one image per seed, plus a contact sheet")
    b.add_argument("--seeds", default="1-12", help="e.g. 1-24 or 3,7,9")
    b.add_argument("--out", default="pulpsaint-out", help="output folder")
    b.add_argument("--sheet", default="contact-sheet.png", help="contact sheet file name ('' to skip)")
    b.add_argument("--cols", type=int, default=4)
    b.add_argument("--no-svg", action="store_true")
    _add_options(b)

    g = sub.add_parser("again", help="re-render from a JSON sidecar")
    g.add_argument("sidecar")
    g.add_argument("-o", "--out")

    s = sub.add_parser("sheet", help="contact sheet from existing PNGs")
    s.add_argument("images", nargs="+")
    s.add_argument("-o", "--out", default="contact-sheet.png")
    s.add_argument("--cols", type=int, default=4)
    s.add_argument("--title", default="")

    sub.add_parser("list", help="show subjects, palettes, styles and layouts")

    v = sub.add_parser("serve", help="local web UI (stdlib http.server, no network services)")
    v.add_argument("--port", type=int, default=8765)
    v.add_argument("--host", default="127.0.0.1")

    a = ap.parse_args(argv)
    if a.cmd == "render":
        info = write(_settings(a, choose_seed(a)), a.out, svg=not a.no_svg)
        print(info["png"])
    elif a.cmd == "batch":
        from .sheet import contact_sheet
        items = []
        for sd in _seed_range(a.seeds):
            info = write(_settings(a, sd), outdir=a.out, svg=not a.no_svg)
            st = info["settings"]
            items.append((Image.open(info["png"]), f"#{sd} {st['style']} {st['subject']} {st['palette']}"))
            print(info["png"])
        if a.sheet:
            p = os.path.join(a.out, a.sheet)
            contact_sheet(items, cols=a.cols).save(p)
            print(p)
    elif a.cmd == "again":
        with open(a.sidecar) as fh:
            d = json.load(fh)
        st = Settings.from_json(d.get("settings", d))
        out = a.out or os.path.join(os.path.dirname(a.sidecar) or ".", stem_for(resolve(st)) + "-again.png")
        info = write(st, out)
        same = d.get("png_sha256") == info["png_sha256"]
        print(info["png"], "identical" if same else "differs from the original")
    elif a.cmd == "sheet":
        from .sheet import contact_sheet
        items = [(Image.open(p), os.path.splitext(os.path.basename(p))[0]) for p in a.images]
        contact_sheet(items, cols=a.cols, title=a.title).save(a.out)
        print(a.out)
    elif a.cmd == "list":
        print("styles:     ", " ".join(STYLES))
        print("layouts:    ", " ".join(LAYOUTS))
        print("templates:  ", " ".join(TEMPLATES))
        print("subjects:   ", " ".join(subject_names()))
        print("palettes:   ", " ".join(sorted(PALETTES)))
        print("backgrounds:", " ".join(POSTER_BGS))
        print("fonts:      ", " ".join(TITLE_FONTS))
        print("finishes:   ", " ".join(FINISHES))
    elif a.cmd == "serve":
        from .server import serve
        serve(a.host, a.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
