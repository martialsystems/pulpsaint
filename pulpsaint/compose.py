# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Settings, seeded choices, and the layout templates that build a Scene."""
from __future__ import annotations

import math
import secrets
import zlib
from dataclasses import asdict, dataclass, field, fields, replace
from typing import Any, Dict, List, Optional

import numpy as np

from . import words
from .backgrounds import BACKGROUNDS, POSTER_BGS
from .figure import Figure, Part
from .geom import Path, circle, drips, poly, rect, ring, round_rect, sparkle, star, stroke, smooth, drip
from .palettes import PALETTES, lum
from .scene import Scene, TextSpec
from .subjects import SUBJECTS, subject_names
from .text import balanced_wrap, cap_height, fit_text, fit_wrapped, plan_block, text_drips, text_path

STYLES = ["print", "cartoon", "pixel"]
LAYOUTS = ["poster", "card", "sticker", "tile"]
TEMPLATES = ["headliner", "horizon", "icon"]
FINISHES = ["riso", "screen"]
TITLE_FONTS = ["shrikhand", "bungee", "wetpaint", "pirata"]
CANVAS = {"poster": (1000, 1250), "card": (1000, 1700), "sticker": (1000, 1000), "tile": (1000, 1000)}
VERSION = "1.0.8"


def random_seed() -> int:
    """A fresh seed for --random-seed and the web checkbox. Deterministic renders never call this."""
    return secrets.randbelow(2**31 - 1) + 1


@dataclass
class Settings:
    seed: int = 1
    style: Optional[str] = None
    layout: Optional[str] = None
    subject: Optional[str] = None
    palette: Optional[str] = None
    background: Optional[str] = None
    template: Optional[str] = None
    title: Optional[str] = None      # "" = no lettering, None = make one up
    font: Optional[str] = None
    finish: Optional[str] = None     # print style only
    width: Optional[int] = None      # output pixels
    grid: Optional[int] = None       # pixel style: art grid width
    dither: Optional[bool] = None    # pixel style
    keyline: Optional[bool] = None   # print style: tight key outlines
    transparent: bool = False        # sticker: transparent background
    date: Optional[str] = None       # gig poster; None or blank = made up
    venue: Optional[str] = None
    price: Optional[str] = None
    band: Optional[str] = None       # gig poster act name; None or blank = made up
    no_band: bool = False            # leave a line off the poster entirely
    no_date: bool = False
    no_venue: bool = False
    no_price: bool = False
    title_size: Optional[float] = None   # text size scale, 0.5 to 2 (None = 1)
    band_size: Optional[float] = None
    info_size: Optional[float] = None
    title_color: Optional[str] = None    # palette role: ink0-ink3, key, paper, black, white (None = auto)
    band_color: Optional[str] = None
    info_color: Optional[str] = None
    swap: bool = False               # poster: the band text takes the title slot and the title text the band slot
    version: str = VERSION

    def to_json(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, d: Dict[str, Any]) -> "Settings":
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})


def rng_for(seed: int, key: str) -> np.random.Generator:
    """Independent stream per decision so pinning one option never reshuffles the rest."""
    return np.random.default_rng([int(seed) & 0xFFFFFFFF, zlib.crc32(key.encode())])


TEXT_CAP = 200
COLOR_ROLES = ["ink0", "ink1", "ink2", "ink3", "key", "paper", "black", "white"]


def color_role(v) -> Optional[str]:
    """None / "auto" -> None. A palette index (0-3), role name or "black"/"white" -> role name."""
    if v is None:
        return None
    t = str(v).strip().lower()
    if t in ("", "auto"):
        return None
    if t == "ink":
        return "key"
    if t.isdigit():
        i = int(t)
        return COLOR_ROLES[i] if i < len(COLOR_ROLES) else None
    return t if t in COLOR_ROLES else None


def size_scale(v) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    x = max(0.5, min(2.0, x))
    return None if abs(x - 1.0) < 1e-6 else round(x, 3)


def resolve(s: Settings) -> Settings:
    r = lambda k: rng_for(s.seed, k)
    o = Settings(**asdict(s))
    if o.style is None:
        o.style = str(r("style").choice(STYLES, p=[.5, .25, .25]))
    if o.layout is None:
        o.layout = str(r("layout").choice(LAYOUTS, p=[.5, .17, .2, .13]))
    if o.subject is None:
        o.subject = str(r("subject").choice([n for n in subject_names() if n != "bingo"]))
    if o.palette is None:
        names = [n for n in PALETTES if not (PALETTES[n].dark_paper and o.style == "print" and o.finish == "riso")]
        o.palette = str(r("palette").choice(names))
    if o.template is None:
        o.template = str(r("template").choice(TEMPLATES))
    if o.background is None:
        if o.layout == "poster" and o.template == "horizon":
            o.background = "rays"
        else:
            o.background = str(r("background").choice(POSTER_BGS))
            if o.style == "pixel" and o.background == "contour":
                o.background = "waves"   # warped bands turn to blotches on a tiny grid
    if o.font is None:
        o.font = str(r("font").choice(TITLE_FONTS))
    if o.title is None:
        if o.layout in ("poster",):
            o.title = words.title(r("title"))
        elif o.layout == "card":
            o.title = words.CARD_NAMES.get(o.subject, "THE FOOL")
        elif o.layout == "sticker":
            o.title = words.title(r("title")) if r("title-on").random() < .45 else ""
            if o.style == "pixel":
                o.title = ""   # a 64-80px sprite has no room for a readable ribbon
        else:
            o.title = ""
    for f_ in ("title", "band", "date", "venue", "price"):
        v_ = getattr(o, f_)
        if v_ is not None:
            setattr(o, f_, " ".join(str(v_).split())[:TEXT_CAP])
    for f_ in ("title_color", "band_color", "info_color"):
        setattr(o, f_, color_role(getattr(o, f_)))
    for f_ in ("title_size", "band_size", "info_size"):
        setattr(o, f_, size_scale(getattr(o, f_)))
    if o.layout == "poster":
        off = tuple(n for n, flag in (("date", o.no_date), ("venue", o.no_venue), ("price", o.no_price)) if flag)
        b = words.band(rng_for(o.seed, "band"), o.band)
        _, d, v, pr = words.info(rng_for(o.seed, "gig"), o.date, o.venue, o.price, off)
        o.band = b
        if d is not None:
            o.date = d
        if v is not None:
            o.venue = v
        if pr is not None:
            o.price = pr
    if o.finish is None:
        o.finish = "screen" if PALETTES[o.palette].dark_paper else str(r("finish").choice(FINISHES, p=[.75, .25]))
    if PALETTES[o.palette].dark_paper and o.style == "print":
        o.finish = "screen"
    if o.width is None:
        o.width = 1200 if o.style != "pixel" else 0
    if o.grid is None:
        o.grid = {"poster": 96, "card": 72, "sticker": 80, "tile": 64}[o.layout]
    if o.dither is None:
        o.dither = bool(r("dither").random() < .7)
    if o.keyline is None:
        o.keyline = bool(r("keyline").random() < .6)
    return o


# ---------------------------------------------------------------------------

def _roles(rng, pal) -> Dict[str, str]:
    """Shuffle the four inks into jobs: A = backdrop, B = second backdrop,
    C/D = figure colours, T = title."""
    order = [f"ink{i}" for i in rng.permutation(4)]
    return {"A": order[0], "B": order[1], "C": order[2], "D": order[3]}


def map_figure(fig: Figure, cmap: Dict[str, str]) -> Figure:
    return Figure([replace(p, role=cmap.get(p.role, p.role)) for p in fig.parts], fig.name)


def make_figure(name: str, rng, cx, cy, size, cmap, rot=0.0, flip=False) -> Figure:
    fig = SUBJECTS[name](rng)
    x0, y0, x1, y1 = fig.bbox()
    s = size / max(x1 - x0, y1 - y0)
    ox, oy = (x0 + x1) / 2, (y0 + y1) / 2
    fig = Figure([p.map(lambda q: q.translate(-ox, -oy)) for p in fig.parts], fig.name)
    return map_figure(fig.place(cx, cy, s, rot, flip), cmap)


LEAD = 1.12            # line spacing, in cap heights; tight on purpose, lines may touch
GAP = 22               # space between different blocks of lettering
SIZES = {              # font size range in canvas units (a poster is 1000 wide): (smallest, largest)
    "title": (70.0, 400.0), "band": (50.0, 76.0), "info": (32.0, 42.0), "card": (60.0, 150.0),
}


def _slots(s: Settings):
    """(title text, band text) after the optional swap. "" means that slot is off."""
    t = s.title or ""
    b = "" if (s.no_band or s.layout != "poster") else (s.band or "")
    if s.swap and s.layout == "poster":
        t, b = b, t
    return t, b


def _info_line(s: Settings) -> str:
    parts = []
    for val, off in ((s.date, s.no_date), (s.venue, s.no_venue), (s.price, s.no_price)):
        if val and not off:
            parts.append(val)
    return "  ".join(parts)


def _block(font, text, max_w, hi, lo, scale, track=0.0, soft=1.0, min_lines=1, drip_rng=None):
    """Plan and draw a block of lettering around x=0, first baseline at y=0.

    Returns a dict with the ink path (drips included) and its measured bounding box."""
    size, lines = plan_block(font, text, max_w, hi, lo, track, soft, min_lines)
    if scale and abs(scale - 1.0) > 1e-6:
        size *= scale
        lines = balanced_wrap(font, " ".join(text.split()), size, max_w, track, min_lines)
    lh = size * cap_height(font) * LEAD
    paths, spans = [], []
    for i, ln in enumerate(lines):
        p, _, spans = text_path(font, ln, 0.0, i * lh, size, "middle", track)
        paths.append(p)
    if drip_rng is not None and font != "wetpaint":
        paths.append(text_drips(spans, (len(lines) - 1) * lh, size, drip_rng, (0, 1)))
    path = Path.join(paths)
    return {"font": font, "lines": lines, "size": size, "path": path, "bbox": path.bbox(), "max_w": max_w}


def _height(b) -> float:
    return b["bbox"][3] - b["bbox"][1]


def _put(sc: Scene, kind, b, cx, top, role, shadow=None, keyline=0.0, small=False):
    x0, y0, x1, y1 = b["bbox"]
    dy = top - y0
    sc.textitem(TextSpec("\n".join(b["lines"]), b["font"], cx, top, b["max_w"], y1 - y0,
                         b["path"].translate(cx, dy), b["size"], dy, shadow=shadow, keyline=keyline,
                         small=small, block=kind), role)


def _stack(sc: Scene, items, edge, cx, from_top=True, limit=None):
    """Lay blocks out one under another with a gap. items = [(kind, block, role, opts)].
    from_top: edge is the top of the first block; otherwise edge is the bottom of the last."""
    if not items:
        return
    hs = [_height(b) for _, b, _, _ in items]
    total = sum(hs) + GAP * (len(items) - 1)
    y = edge if from_top else edge - total
    y = max(6.0, y)
    for (kind, b, role, opts), h in zip(items, hs):
        _put(sc, kind, b, cx, y, role, **opts)
        y += h + GAP


def _drip_rng(s, key):
    return rng_for(s.seed, "drip-" + key)


def _lines(text: str) -> List[str]:
    w = text.split()
    if len(w) >= 2 and len(text) > 9:
        k = max(1, len(w) // 2)
        return [" ".join(w[:k]), " ".join(w[k:])]
    return [text]


def build(s: Settings) -> Scene:
    s = resolve(s)
    W, H = CANVAS[s.layout]
    sc = Scene(W, H, meta={"settings": s.to_json()}, coarse=s.style == "pixel")
    pal = PALETTES[s.palette]
    rng = rng_for(s.seed, "compose")
    R = _roles(rng, pal)
    if s.layout == "poster":
        {"headliner": _headliner, "horizon": _horizon, "icon": _icon}[s.template](sc, s, rng, R, pal)
    elif s.layout == "card":
        _card(sc, s, rng, R, pal)
    elif s.layout == "sticker":
        _sticker(sc, s, rng, R, pal)
    else:
        _tile(sc, s, rng, R, pal)
    return sc


def contrast_role(pal, bg_role: str, candidates) -> str:
    """The candidate ink that stands out most against the colour behind it."""
    bg = lum(pal.role(bg_role))
    return max(candidates, key=lambda r: abs(lum(pal.role(r)) - bg))


def _kl(s: Settings, w: float) -> float:
    return w if s.keyline else 0.0


def _fig_cmap(R, rng, *avoid: str):
    """Figure colours: the two main ones never match what sits right behind the figure."""
    inks = [R["C"], R["D"], R["B"], R["A"]]
    ok = [i for i in inks if i not in avoid]
    rest = [i for i in inks if i in avoid]
    order = ok + rest
    if len(ok) < 2:
        order = ok + [i for i in inks if i not in ok]
    return {"c0": order[0], "c1": order[1], "c2": order[2]}


def _headliner(sc, s, rng, R, pal):
    W, H = sc.W, sc.H
    title, band = _slots(s)
    top_h = 330 if title else 60
    info_on = bool(_info_line(s))
    bottom = 40 + (70 if band else 0) + (60 if info_on else 0)     # room kept for the band and info lines
    BACKGROUNDS[s.background](sc, rng, R["B"], R["D"] if s.background in ("rays", "target", "contour") else "", (0, top_h + 10, W, H - bottom))
    cx, cy, Rr = W / 2, top_h + 360, 300
    disc_role, inner_role = R["A"], R["D"]
    sc.shape(circle(cx, cy, Rr), disc_role, keyline=_kl(s, 6))
    sc.shape(circle(cx, cy, Rr * .8), inner_role)
    if rng.random() < .55:
        sc.shape(drips(cx - Rr * .7, cx + Rr * .7, cy + Rr * .82, rng, 7, 50, 170, 18, 34), disc_role)
    fig = make_figure(s.subject, rng_for(s.seed, "figure"), cx, cy, Rr * 1.42, _fig_cmap(R, rng, inner_role, disc_role), rot=rng.uniform(-8, 8))
    sc.figure(fig, keyline=_kl(s, 6), shade=True)
    # bingo balls
    spots = [(150, top_h + 90, 88), (W - 150, top_h + 110, 96), (130, top_h + 520, 74), (W - 130, top_h + 540, 82),
             (260, H - 260, 56), (W - 260, H - 250, 60)]
    for i, (x, y, r) in enumerate(spots[: int(rng.integers(4, 7))]):
        _ball(sc, s, rng, x, y, r, R["C"], pal)
    ink = contrast_role(pal, "paper", ["key", "cream"])
    ch = cap_height(s.font)
    if title:
        auto = contrast_role(pal, "paper", [R["C"], R["D"], R["A"]]) if not s.keyline else R["C"]
        tshadow = [r for r in (R["A"], R["B"], R["D"]) if r != auto][0]
        two = len(title.split()) >= 2 and len(title) > 9
        blk = _block(s.font, title, W - 120, (118 if two else 258) / ch, SIZES["title"][0], s.title_size,
                     track=0.02 if s.font == "bungee" else 0.0, min_lines=2 if two else 1,
                     drip_rng=_drip_rng(s, "title") if _drip_rng(s, "title-on").random() < .5 else None)
        _stack(sc, [("title", blk, s.title_color or auto,
                     dict(keyline=6 if s.keyline else 0, shadow=None if s.keyline else tshadow))], 40, W / 2)
    items = []
    if band:
        items.append(("band", _block("bungee", band, W - 140, SIZES["band"][1], SIZES["band"][0], s.band_size,
                                     track=0.02, soft=1.15), s.band_color or ink, dict(small=True)))
    info = _info_line(s)
    if info:
        items.append(("info", _block("bungee", info, W - 120, SIZES["info"][1], SIZES["info"][0], s.info_size,
                                     track=0.02, soft=1.15), s.info_color or ink, dict(small=True)))
    _stack(sc, items, H - 36, W / 2, from_top=False)


def _ball(sc, s, rng, x, y, r, role, pal):
    sc.shape(circle(x, y, r), role, keyline=_kl(s, 4))
    sc.shape(circle(x, y, r * .66), "cream")
    if rng.random() < .3:
        sc.shape(star(x, y, r * .45, r * .2), "key")
    else:
        lab = str(rng.choice(list("BINGO"))) + str(int(rng.integers(1, 76)))
        p, size, base, spans = fit_text("bungee", lab, x, y - r * .26, r * 1.05, r * .5)
        sc.textitem(TextSpec(lab, "bungee", x, y - r * .26, r * 1.05, r * .5, p, size, base, small=True), "key")


def _horizon(sc, s, rng, R, pal):
    W, H = sc.W, sc.H
    title, band = _slots(s)
    info = _info_line(s)
    extra = 64 if info else 0
    band_h = (190 if title else 0) + extra
    if extra and not title:
        band_h = 90
    hz = rng.uniform(640, 720)
    sun = (W / 2 + rng.uniform(-60, 60), rng.uniform(360, 420))
    BACKGROUNDS["sky"](sc, rng, R["C"], "", (0, 0, W, hz), horizon=hz)
    bgname = s.background if s.background in ("rays", "target", "dots") else "rays"
    BACKGROUNDS[bgname](sc, rng, R["A"], R["B"], (0, 0, W, hz), center=sun)
    disc_role = "key" if rng.random() < .5 else R["D"]
    sc.shape(circle(sun[0], sun[1], 230), disc_role, keyline=0)
    sc.shape(rect(0, hz - 14, W, 30), R["B"])
    BACKGROUNDS["checker"](sc, rng, R["A"], R["C"], (0, hz + 16, W, H - band_h), horizon=hz + 16)
    # props on the floor
    prop = str(rng.choice(["cactus", "mushroom", "ghost", "skull", "eyeball"]))
    for i, (x, sz) in enumerate([(130, 230), (W - 140, 260), (330, 130), (W - 330, 150)]):
        f = make_figure(prop, rng_for(s.seed, f"prop{i}"), x, hz + 40 + sz * .2, sz, {"c0": "key", "c1": "key", "c2": "key", "cream": "key"})
        sc.figure(Figure([Part(f.silhouette(), "key", line=False, shade=False)]), keyline=0, shade=False)
    fig = make_figure(s.subject, rng_for(s.seed, "figure"), sun[0], sun[1], 560, _fig_cmap(R, rng, disc_role, R["A"]), rot=rng.uniform(-18, 18))
    sc.figure(fig, keyline=_kl(s, 7), shade=True)
    if band_h:
        sc.shape(rect(0, H - band_h, W, band_h + 10), "key")
    trole = contrast_role(pal, "key", [R["A"], R["B"], R["C"], R["D"], "cream"])
    tsh = contrast_role(pal, "key", [r for r in (R["A"], R["B"], R["C"], R["D"]) if r != trole])
    bottom = []
    if title:
        ch = cap_height(s.font)
        bottom.append(("title", _block(s.font, title, W - 120, (band_h - 70 - (56 if info else 0)) / ch,
                                       SIZES["title"][0], s.title_size, track=0.02 if s.font == "bungee" else 0.0,
                                       drip_rng=_drip_rng(s, "title") if _drip_rng(s, "title-on").random() < .4 else None),
                       s.title_color or trole, dict(shadow=tsh)))
    if info:
        bottom.append(("info", _block("bungee", info, W - 140, SIZES["info"][1], SIZES["info"][0], s.info_size,
                                      track=0.02, soft=1.15), s.info_color or trole, dict(small=True)))
    _stack(sc, bottom, H - 26, W / 2, from_top=False)
    if band:   # the act name sits over the sky at the top, outlined so it reads over any art
        _stack(sc, [("band", _block("bungee", band, W - 120, SIZES["band"][1], SIZES["band"][0], s.band_size,
                                    track=0.02, soft=1.15), s.band_color or "cream", dict(keyline=7))], 34, W / 2)


def _icon(sc, s, rng, R, pal):
    W, H = sc.W, sc.H
    title, band = _slots(s)
    info = _info_line(s)
    m = 46
    sc.shape(rect(0, 0, W, H), R["A"])
    bottom = 230 if title else m
    if info:
        bottom = 280 if title else 140
    inner = (m, m, W - m, H - bottom)
    sc.shape(rect(inner[0], inner[1], inner[2] - inner[0], inner[3] - inner[1]), "paper")
    BACKGROUNDS[s.background](sc, rng, R["B"], R["D"] if s.background in ("rays", "target", "contour") else "", inner)
    cx, cy = W / 2, (inner[1] + inner[3]) / 2
    sc.shape(ring(cx, cy, 330, 372), R["C"], keyline=_kl(s, 5))
    for k in range(int(rng.integers(5, 10))):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(390, 440)
        sc.shape(sparkle(cx + math.cos(a) * rr, cy + math.sin(a) * rr, rng.uniform(16, 34)), "cream" if not pal.dark_paper else R["D"])
    fig = make_figure(s.subject, rng_for(s.seed, "figure"), cx, cy, 600, _fig_cmap(R, rng, R["B"], R["C"]), rot=rng.uniform(-6, 6))
    sc.figure(fig, keyline=_kl(s, 6), shade=True)
    trole = contrast_role(pal, R["A"], ["cream", "key", R["B"], R["C"], R["D"]])
    ch = cap_height(s.font)
    bot = []
    if title:
        bot.append(("title", _block(s.font, title, W - 140, (100 if info else 130) / ch, SIZES["title"][0],
                                    s.title_size, track=0.02 if s.font == "bungee" else 0.0,
                                    drip_rng=_drip_rng(s, "title") if _drip_rng(s, "title-on").random() < .4 else None),
                    s.title_color or trole, dict(shadow="key" if trole != "key" else None)))
    if info:
        bot.append(("info", _block("bungee", info, W - 140, SIZES["info"][1], SIZES["info"][0], s.info_size,
                                   track=0.02, soft=1.15), s.info_color or trole, dict(small=True)))
    _stack(sc, bot, H - 34, W / 2, from_top=False)
    if band:   # over the top of the art panel, outlined
        _stack(sc, [("band", _block("bungee", band, W - 120, SIZES["band"][1], SIZES["band"][0], s.band_size,
                                    track=0.02, soft=1.15), s.band_color or "cream", dict(keyline=7))], 22, W / 2)


def _card(sc, s, rng, R, pal):
    W, H = sc.W, sc.H
    sc.shape(rect(0, 0, W, H), "key")
    sc.shape(round_rect(34, 34, W - 68, H - 68, 26), "cream")
    panel = (80, 190, W - 80, H - 280)
    sc.shape(rect(panel[0], panel[1], panel[2] - panel[0], panel[3] - panel[1]), R["A"])
    BACKGROUNDS[s.background if s.background != "starfield" else "rays"](sc, rng, R["B"], "", panel)
    sc.shape(rect(panel[0], panel[1], panel[2] - panel[0], panel[3] - panel[1]), "key", keyline=8, only_keyline=True)
    cx, cy = W / 2, (panel[1] + panel[3]) / 2
    fig = make_figure(s.subject, rng_for(s.seed, "figure"), cx, cy, 700, _fig_cmap(R, rng, R["A"], R["B"]), rot=0)
    sc.figure(fig, keyline=_kl(s, 7) or 6, shade=True)
    num = words.ROMAN[int(rng.integers(0, len(words.ROMAN)))]
    p_, size_, base_, _ = fit_text("pirata", num, W / 2, 70, 400, 90)
    sc.textitem(TextSpec(num, "pirata", W / 2, 70, 400, 90, p_, size_, base_, block="numeral"), "key")
    if s.title:
        font = "pirata" if rng_for(s.seed, "card-font").random() < .5 else "bungee"
        ch = cap_height(font)
        blk = _block(font, s.title, W - 200, 120 / ch, SIZES["card"][0], s.title_size,
                     track=0.02 if font == "bungee" else 0.0)
        _stack(sc, [("title", blk, s.title_color or "key", {})], H - 100, W / 2, from_top=False)


def _sticker(sc, s, rng, R, pal):
    W, H = sc.W, sc.H
    sc.transparent = s.transparent
    title = s.title or ""
    cy = H / 2 - (40 if title else 0)
    if not s.transparent:
        sc.shape(rect(0, 0, W, H), "paper")
        BACKGROUNDS["dots" if rng.random() < .5 else "flat"](sc, rng, R["A"], "", (0, 0, W, H))
    fig = make_figure(s.subject, rng_for(s.seed, "figure"), W / 2, cy, 700, _fig_cmap(R, rng), rot=rng.uniform(-10, 10))
    sc.figure(fig, keyline=_kl(s, 7) or 7, shade=True, diecut=34)
    if title:
        tall = 60 if s.style == "pixel" else 0
        font = "bungee" if s.font == "pirata" else s.font
        ch = cap_height(font)
        blk = _block(font, title, W - 300, (72 + tall) / ch, 40.0, s.title_size,
                     track=0.02 if font == "bungee" else 0.0)
        yb = H - 230 - tall + 120 + tall          # bottom of the ribbon stays where it was
        rh = max(120 + tall, _height(blk) + 56)   # a long title makes the ribbon taller, not smaller
        y = yb - rh
        rib = smooth([(110, y), (W / 2, y - 26), (W - 110, y), (W - 110, yb), (W / 2, yb - 26), (110, yb)], .2)
        sc.shape(rib, R["B"], keyline=6)
        _stack(sc, [("title", blk, s.title_color or "cream", dict(shadow="key"))],
               y + (rh - _height(blk)) / 2 + 4, W / 2)


def _tile(sc, s, rng, R, pal):
    W, H = sc.W, sc.H
    sc.shape(rect(0, 0, W, H), R["A"])
    n = 2 if s.style == "pixel" else int(rng.choice([2, 3]))
    cell = W / n
    figs = []
    for j in range(n):
        for i in range(n):
            x = (i + .5) * cell + ((cell / 2) if j % 2 else 0)
            y = (j + .5) * cell
            sz = cell * rng.uniform(.62, .74)
            f = make_figure(s.subject, rng_for(s.seed, f"tile{i}-{j}"), x, y, sz,
                            _fig_cmap(R, rng, R["A"]), rot=rng.uniform(-25, 25), flip=bool(rng.random() < .5))
            figs.append(f)
    # filler sparkles in the gaps
    for k in range(n * n * 2):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        _wrap_shape(sc, sparkle(x, y, rng.uniform(10, 22)), "cream", W, H)
    for f in figs:
        x0, y0, x1, y1 = f.bbox()
        for dx in (-W, 0, W):
            for dy in (-H, 0, H):
                if x1 + dx < -20 or x0 + dx > W + 20 or y1 + dy < -20 or y0 + dy > H + 20:
                    continue
                g = Figure([p.map(lambda q: q.translate(dx, dy)) for p in f.parts], f.name)
                sc.figure(g, keyline=_kl(s, 5) or 5, shade=True)
    sc.meta["seamless"] = True


def _wrap_shape(sc, p: Path, role, W, H):
    x0, y0, x1, y1 = p.bbox()
    for dx in (-W, 0, W):
        for dy in (-H, 0, H):
            if x1 + dx < 0 or x0 + dx > W or y1 + dy < 0 or y0 + dy > H:
                continue
            sc.shape(p.translate(dx, dy), role)
