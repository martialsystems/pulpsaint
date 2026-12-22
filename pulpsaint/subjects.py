# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""The subject library. Every creature and object is built here from circles,
splines and tapered strokes. Unit space: centred on (0, 0), about 1 unit tall.
Variation comes from the generator passed in, so a seed always gives the same
critter."""
from __future__ import annotations

import math
from typing import Callable, Dict, List

import numpy as np

from .figure import Figure, Part
from .geom import (Path, blob, blob_pts, bezier, circle, ellipse, mirror_pts, poly, rect, ring, round_rect,
                   smooth, sparkle, star, stroke, sym, taper, wiggle_spine, arc_pts, drip)

SUBJECTS: Dict[str, Callable[[np.random.Generator], Figure]] = {}


def subject(fn):
    SUBJECTS[fn.__name__] = fn
    return fn


# ---------------------------------------------------------------------------
# faces

def eye(x, y, r, rng, look=None, lid=False, iris_role=None) -> List[Part]:
    look = look if look is not None else (rng.uniform(-.5, .5), rng.uniform(-.3, .5))
    px, py = x + look[0] * r * 0.38, y + look[1] * r * 0.38
    out = [Part(circle(x, y, r), "cream", line=True, shade=False, tag="eye", meta=(x, y, r, px, py))]
    if iris_role:
        out.append(Part(circle(px, py, r * 0.62), iris_role, line=False, shade=False, tag="eye-detail"))
    out.append(Part(circle(px, py, r * (0.42 if iris_role else 0.55)), "key", line=False, shade=False, tag="eye-detail"))
    out.append(Part(circle(px - r * 0.2, py - r * 0.22, r * 0.17), "cream", line=False, shade=False, tag="eye-detail"))
    if lid:
        out.append(Part(Path([np.array(arc_pts(x, y, r * 1.02, 180, 360, 20) + [(x + r, y - r * 0.05), (x - r, y - r * 0.05)])]),
                        lid if isinstance(lid, str) else "key", line=True, shade=False))
    return out


def mouth(cx, cy, w, rng, kind=None) -> List[Part]:
    kind = kind or rng.choice(["smile", "grin", "o", "tongue", "fangs", "wobble"])
    lw = w * 0.11
    if kind == "smile":
        return [Part(stroke(bezier((cx - w / 2, cy), (cx, cy + w * 0.55), (cx + w / 2, cy), 18), lw), "key", line=False, shade=False)]
    if kind == "wobble":
        pts = [(cx - w / 2 + i * w / 8, cy + (w * 0.08 if i % 2 else -w * 0.06)) for i in range(9)]
        return [Part(stroke(pts, lw * 0.9), "key", line=False, shade=False)]
    if kind == "o":
        return [Part(ellipse(cx, cy + w * 0.1, w * 0.22, w * 0.28), "key", line=False, shade=False)]
    shape = Path([np.array([(cx - w / 2, cy - w * 0.05)] + bezier((cx - w / 2, cy - w * 0.05), (cx, cy + w * 0.95), (cx + w / 2, cy - w * 0.05), 22)[1:])])
    parts = [Part(shape, "key", line=False, shade=False)]
    if kind == "tongue":
        parts.append(Part(ellipse(cx + w * 0.08, cy + w * 0.3, w * 0.2, w * 0.17), "c1", line=False, shade=False, clip=shape))
    if kind == "grin":
        parts.append(Part(rect(cx - w / 2, cy - w * 0.1, w, w * 0.16), "cream", line=False, shade=False, clip=shape))
    if kind == "fangs":
        for sx in (-1, 1):
            parts.append(Part(poly([(cx + sx * w * 0.32, cy - w * 0.03), (cx + sx * w * 0.14, cy - w * 0.03), (cx + sx * w * 0.23, cy + w * 0.2)]),
                              "cream", line=False, shade=False))
    return parts


def face(cx, cy, w, rng, eyes=None, blush=True, look=None) -> List[Part]:
    n = eyes or int(rng.choice([2, 2, 2, 2, 1, 3]))
    look = look if look is not None else (rng.uniform(-.6, .6), rng.uniform(-.2, .5))
    r = w * (0.2 if n == 2 else 0.26 if n == 1 else 0.15)
    out: List[Part] = []
    if n == 1:
        out += eye(cx, cy, r, rng, look)
    elif n == 2:
        for sx in (-1, 1):
            out += eye(cx + sx * w * 0.28, cy, r, rng, look)
    else:
        for i, sx in enumerate((-1, 0, 1)):
            out += eye(cx + sx * w * 0.32, cy + (-w * 0.08 if sx == 0 else 0), r, rng, look)
    out += mouth(cx, cy + w * 0.38, w * 0.42, rng)
    if blush and n != 1:
        for sx in (-1, 1):
            out.append(Part(ellipse(cx + sx * w * 0.42, cy + w * 0.3, w * 0.11, w * 0.065), "c1", line=False, shade=False))
    return out


def U(pts, s=1.0):
    return [(x * s, y * s) for x, y in pts]


# ---------------------------------------------------------------------------
# subjects

@subject
def moth(rng) -> Figure:
    s = 0.52
    f = Figure(name="moth")
    fore = [(-.05, -.05), (-.35, -.42), (-.78, -.5), (-.95, -.32), (-.82, -.05), (-.45, .08)]
    hind = [(-.05, .02), (-.45, .05), (-.72, .28), (-.62, .58), (-.32, .62), (-.1, .35)]
    inner = [(-.14, -.06), (-.38, -.32), (-.68, -.38), (-.76, -.22), (-.64, -.06), (-.4, .0)]
    inner2 = [(-.14, .1), (-.42, .14), (-.58, .3), (-.5, .48), (-.32, .48), (-.17, .3)]
    jit = lambda pts: [(x + rng.uniform(-.02, .02), y + rng.uniform(-.02, .02)) for x, y in pts]
    fore, hind = jit(fore), jit(hind)
    for pts in (hind, fore):
        f.add(smooth(U(pts, s)) + smooth(U(mirror_pts(pts), s)).reversed().reversed(), "c0", gloss=False)
    for pts in (inner, inner2):
        f.add(smooth(U(pts, s)) + smooth(U(mirror_pts(pts), s)), "c1", line=True, shade=False)
    for sx in (-1, 1):
        ex, ey = sx * .56 * s, -.24 * s
        f.add(circle(ex, ey, .13 * s), "key", line=False, shade=False)
        f.add(circle(ex, ey, .085 * s), "c2", line=False, shade=False)
        f.add(circle(ex + sx * .015 * s, ey, .045 * s), "key", line=False, shade=False)
        f.add(circle(sx * .42 * s, .36 * s, .07 * s), "key", line=False, shade=False)
        f.add(circle(sx * .42 * s, .36 * s, .035 * s), "cream", line=False, shade=False)
    for sx in (-1, 1):
        sp = bezier((sx * .03 * s, -.36 * s), (sx * .1 * s, -.66 * s), (sx * .34 * s, -.74 * s), 16)
        f.add(stroke(sp, .028 * s), "key", line=False, shade=False)
        f.add(circle(*sp[-1], .04 * s), "key", line=False, shade=False)
    f.add(smooth(blob_pts(0, .1 * s, .085 * s, .4 * s, rng, .03, 12)), "c2", gloss=True)
    f.add(circle(0, -.3 * s, .1 * s), "c2")
    for i in range(5):
        y = (-.08 + i * .09) * s
        f.add(stroke(bezier((-.07 * s, y), (0, y + .03 * s), (.07 * s, y), 8), .018 * s), "key", line=False, shade=False)
    for sx in (-1, 1):
        f.add(circle(sx * .045 * s, -.32 * s, .028 * s), "cream", line=False, shade=False)
    return f


@subject
def skull(rng) -> Figure:
    f = Figure(name="skull")
    s = 1.0
    cran = smooth(blob_pts(0, -.1, .44, .38, rng, .035, 16))
    jaw = smooth([(-.26, .12), (.26, .12), (.24, .38), (.12, .44), (-.12, .44), (-.24, .38)], .3)
    f.add(jaw, "c0")
    f.add(cran, "c0", gloss=True)
    glow = rng.random() < 0.5
    for sx in (-1, 1):
        sock = smooth(blob_pts(sx * .17, .0, .12, .105, rng, .1))
        f.add(sock, "key", line=False, shade=False)
        if glow:
            f.add(circle(sx * .17 + rng.uniform(-.02, .02), .01, .04), "c2", line=False, shade=False)
    f.add(poly([(0, .1), (-.055, .21), (.055, .21)]), "key", line=False, shade=False)
    for i in range(6):
        x = -.2 + i * .08
        f.add(rect(x + .033, .29, .014, .12), "key", line=False, shade=False)
    f.add(stroke([(-.22, .29), (.22, .29)], .014), "key", line=False, shade=False)
    if rng.random() < .5:  # cracked
        pts = [(.1, -.47), (.13, -.36), (.08, -.3), (.14, -.22)]
        f.add(stroke(pts, .016), "key", line=False, shade=False)
    if rng.random() < .45:  # a rose in the teeth
        f.add(stroke(bezier((.18, .37), (.45, .35), (.6, .5), 12), .03), "c2", line=True, shade=False)
        f.add(smooth(blob_pts(.2, .37, .09, .08, rng, .2)), "c1", gloss=True)
    return f


@subject
def eyeball(rng) -> Figure:
    f = Figure(name="eyeball")
    ball = circle(0, 0, .42)
    f.add(ball, "cream", gloss=True)
    lx, ly = rng.uniform(-.25, .25), rng.uniform(-.2, .2)
    for i in range(int(rng.integers(5, 9))):
        a = rng.uniform(0, 2 * math.pi)
        p = [(math.cos(a) * .42, math.sin(a) * .42)]
        r_ = .42
        aa = a
        for k in range(5):
            r_ -= .045
            aa += rng.uniform(-.25, .25)
            p.append((math.cos(aa) * r_, math.sin(aa) * r_))
        f.add(stroke(p, .014), "c1", line=False, shade=False, clip=ball)
    f.add(circle(lx * .3, ly * .3, .21), "c0", line=True, shade=False)
    f.add(ring(lx * .3, ly * .3, .12, .16), "c2", line=False, shade=False)
    f.add(circle(lx * .3, ly * .3, .1), "key", line=False, shade=False)
    f.add(circle(lx * .3 - .08, ly * .3 - .08, .045), "cream", line=False, shade=False)
    if rng.random() < .6:  # optic nerve tail
        sp = wiggle_spine(.3, .28, .7, .45, 20, rng, curl=1.5, wig=.6)
        f.parts.insert(0, Part(taper(sp, .14, .04), "c1"))
    return f


@subject
def possum(rng) -> Figure:
    f = Figure(name="possum")
    s = 1.0
    tail = wiggle_spine(.22, .4, .1, .55, 30, rng, curl=-2.8, wig=0)
    f.add(taper(tail, .07, .02), "c1")
    body = smooth([(-.24, .48), (-.3, .12), (-.17, -.12), (0, -.18), (.17, -.12), (.3, .12), (.24, .48)])
    f.add(body, "c0")
    f.add(smooth(blob_pts(0, .2, .15, .22, rng, .05, 12)), "cream", shade=False)
    for sx in (-1, 1):
        f.add(circle(sx * .2, -.44, .1), "c0")
        f.add(circle(sx * .2, -.44, .055), "c1", line=False, shade=False)
    head = sym([(0, -.5), (-.18, -.46), (-.21, -.3), (-.12, -.15), (-.03, -.04)])
    f.add(head, "c0", gloss=True)
    f.add(sym([(0, -.42), (-.09, -.36), (-.05, -.12), (0, -.05)]), "cream", line=False, shade=False)
    f.add(ellipse(0, -.04, .045, .033), "c1", line=False, shade=False)
    for sx in (-1, 1):
        f.extend(eye(sx * .095, -.3, .042, rng, (0, .3)))
    for sx in (-1, 1):
        f.add(ellipse(sx * .15, .5, .1, .05), "c1")
        f.add(smooth([(sx * .1, .04), (sx * .02, .0), (sx * -.02, .08), (sx * .08, .1)]), "c1", line=True, shade=False)
    if rng.random() < .55:  # halo
        f.parts.insert(0, Part(ring(0, -.36, .27, .31), "c2", line=True, shade=False))
    return f


@subject
def kraken(rng) -> Figure:
    f = Figure(name="kraken")
    n = int(rng.choice([6, 8]))
    for i in range(n):
        t = (i + .5) / n
        ang = math.pi * (0.05 + 0.9 * t) + rng.uniform(-.1, .1)
        x0 = math.cos(ang) * .14
        curl = (2.6 if t < .5 else -2.6) * rng.uniform(.7, 1.2)
        sp = wiggle_spine(x0, .08, ang, rng.uniform(.38, .5), 34, rng, curl=curl, wig=.6)
        f.add(taper(sp, .1, .015), "c0")
        sk = []
        for k in range(4, 30, 4):
            p = np.array(sp[k]); q = np.array(sp[k + 1]) - np.array(sp[k - 1])
            nrm = np.array([-q[1], q[0]]) / (np.linalg.norm(q) + 1e-9)
            w = .1 + (.015 - .1) * (k / 33)
            c = p + nrm * w * .18 * (1 if curl > 0 else -1)
            sk.append(circle(c[0], c[1], w * .2))
        f.add(Path.join(sk), "c1", line=False, shade=False)
    head = sym([(0, -.48), (-.17, -.45), (-.26, -.3), (-.26, -.1), (-.19, .07), (-.08, .12)])
    f.add(head, "c0", gloss=True)
    for k in range(int(rng.integers(2, 5))):
        f.add(circle(rng.uniform(-.15, .15), rng.uniform(-.42, -.25), rng.uniform(.02, .04)), "c1", line=False, shade=False)
    f.extend(face(0, -.1, .34, rng, blush=True))
    return f


@subject
def hotdog(rng) -> Figure:
    """An upright hot dog in its bun, with little legs."""
    f = Figure(name="hotdog")
    for sx in (-1, 1):
        f.add(stroke([(sx * .1, .34), (sx * .12, .46)], .05) + ellipse(sx * .15, .47, .07, .035), "key", line=False, shade=False)
    dog = smooth([(-.12, -.42), (0, -.5), (.12, -.42), (.13, .3), (0, .4), (-.13, .3)], .45)
    f.add(dog, "c0", gloss=True)
    for sx in (-1, 1):
        half = smooth([(sx * .06, -.26), (sx * .2, -.32), (sx * .26, -.1), (sx * .25, .2), (sx * .18, .34), (sx * .06, .3)], .45)
        f.add(half, "c1", gloss=sx < 0)
        f.add(stroke(bezier((sx * .24, .0), (sx * .38, .02), (sx * .36, -.16), 10), .05), "c1")
    pts = [(.0 + (.045 if i % 2 else -.045), -.14 + i * .055) for i in range(8)]
    f.add(stroke(pts, .022), "c2", line=False, shade=False, clip=dog)
    f.extend(face(0, -.3, .2, rng, eyes=2, blush=False))
    return f


@subject
def cactus(rng) -> Figure:
    f = Figure(name="cactus")
    f.add(round_rect(-.2, .3, .4, .2, .03), "c2")
    f.add(rect(-.24, .28, .48, .07), "c2")
    col = round_rect(-.13, -.42, .26, .78, .13)
    armL_y, armR_y = rng.uniform(-.2, .0), rng.uniform(-.25, -.05)
    armL = stroke([(-.1, armL_y + .12), (-.3, armL_y + .12), (-.3, armL_y - .12)], .13)
    armR = stroke([(.1, armR_y + .1), (.3, armR_y + .1), (.3, armR_y - .16)], .13)
    f.add(armL + armR + col, "c0", gloss=True)
    for x in (-.04, .05):
        f.add(stroke([(x, -.36), (x, .3)], .012), "key", line=False, shade=False)
    for i in range(14):
        x, y = rng.uniform(-.12, .12), rng.uniform(-.38, .3)
        f.add(stroke([(x, y), (x + rng.uniform(-.03, .03), y - .03)], .008), "cream", line=False, shade=False)
    fl = Path.join(circle(math.cos(a) * .06, -.44 + math.sin(a) * .06, .05) for a in np.linspace(0, 2 * math.pi, 6, endpoint=False))
    f.add(fl.oriented(), "c1", shade=False)
    f.add(circle(0, -.44, .035), "c2", line=False, shade=False)
    f.extend(face(0, -.13, .25, rng, blush=True))
    return f


@subject
def mushroom(rng) -> Figure:
    f = Figure(name="mushroom")
    stem = smooth([(-.12, -.02), (.12, -.02), (.15, .3), (.17, .44), (0, .48), (-.17, .44), (-.15, .3)], .4)
    f.add(stem, "cream")
    cap = smooth([(-.48, .02), (-.44, -.22), (-.25, -.42), (0, -.48), (.25, -.42), (.44, -.22), (.48, .02), (0, .08)], .45)
    f.add(smooth([(-.42, .0), (0, .1), (.42, .0), (0, .04)]), "c1", shade=False)
    f.add(cap, "c0", gloss=True)
    for i in range(int(rng.integers(5, 9))):
        a = rng.uniform(-2.8, -.35)
        rr = rng.uniform(.12, .36)
        f.add(circle(math.cos(a) * rr * 1.2, -.08 + math.sin(a) * rr, rng.uniform(.04, .075)), "cream", line=False, shade=False, clip=cap)
    f.extend(face(0, .2, .2, rng, eyes=2))
    return f


@subject
def cat(rng) -> Figure:
    f = Figure(name="cat")
    head = smooth([(-.38, .1), (-.4, -.12), (-.36, -.3), (-.38, -.48), (-.18, -.36), (0, -.38), (.18, -.36),
                   (.38, -.48), (.36, -.3), (.4, -.12), (.38, .1), (.22, .26), (0, .3), (-.22, .26)], .35)
    f.add(head, "c0", gloss=True)
    for sx in (-1, 1):
        f.add(poly([(sx * .33, -.37), (sx * .27, -.32), (sx * .31, -.27)]).scale(1.2, cx=sx * .3, cy=-.33), "c1", line=False, shade=False)
    if rng.random() < .6:  # stripes
        for k in (-1, 0, 1):
            f.add(poly([(k * .07 - .02, -.37), (k * .07 + .02, -.37), (k * .05, -.25)]), "c2", line=False, shade=False, clip=head)
    f.add(smooth([(-.16, .08), (0, .02), (.16, .08), (.12, .22), (0, .26), (-.12, .22)]), "cream", line=False, shade=False)
    look = (rng.uniform(-.5, .5), rng.uniform(-.2, .3))
    for sx in (-1, 1):
        f.add(ellipse(sx * .17, -.1, .1, .11), "c2", line=True, shade=False)
        f.add(ellipse(sx * .17 + look[0] * .03, -.1, .035, .09), "key", line=False, shade=False)
        f.add(circle(sx * .17 - .03, -.15, .022), "cream", line=False, shade=False)
    f.add(poly([(-.05, .05), (.05, .05), (0, .1)]), "c1", line=False, shade=False)
    f.add(stroke(bezier((-.1, .14), (-.05, .19), (0, .13), 8) + bezier((0, .13), (.05, .19), (.1, .14), 8), .016), "key", line=False, shade=False)
    for sx in (-1, 1):
        for k in range(3):
            y = .1 + k * .04
            f.add(stroke([(sx * .2, y), (sx * .48, y - .04 + k * .04)], .01), "key", line=False, shade=False)
    return f


@subject
def frog(rng) -> Figure:
    f = Figure(name="frog")
    for sx in (-1, 1):
        f.add(smooth([(sx * .3, .3), (sx * .48, .38), (sx * .5, .46), (sx * .32, .46), (sx * .22, .4)]), "c0")
    body = smooth([(-.45, .1), (-.4, -.12), (-.2, -.2), (0, -.21), (.2, -.2), (.4, -.12), (.45, .1), (.38, .36), (0, .44), (-.38, .36)], .45)
    f.add(body, "c0", gloss=True)
    f.add(smooth([(-.26, .2), (0, .14), (.26, .2), (.2, .38), (0, .42), (-.2, .38)]), "cream", shade=False)
    for k in range(int(rng.integers(2, 5))):
        f.add(circle(rng.uniform(-.38, .38), rng.uniform(-.14, .05), rng.uniform(.025, .05)), "c2", line=False, shade=False, clip=body)
    for sx in (-1, 1):
        f.add(circle(sx * .22, -.26, .14), "c0")
        f.extend(eye(sx * .22, -.26, .1, rng, (sx * -.3, .2)))
    f.add(stroke(bezier((-.3, .04), (0, .2), (.3, .04), 20), .022), "key", line=False, shade=False)
    for sx in (-1, 1):
        f.add(ellipse(sx * .31, .08, .06, .035), "c1", line=False, shade=False)
        hand = Path.join(ellipse(sx * .22 + sx * k * .045, .44, .03, .03) for k in (-1, 0, 1)) + ellipse(sx * .22, .41, .07, .04)
        f.add(hand.oriented(), "c0")
    if rng.random() < .5:  # crown
        f.add(poly([(-.09, -.3), (-.1, -.44), (-.05, -.37), (0, -.47), (.05, -.37), (.1, -.44), (.09, -.3)]), "c2", gloss=True)
    return f


@subject
def ghost(rng) -> Figure:
    f = Figure(name="ghost")
    pts = [(-.32, .1), (-.3, -.2), (-.18, -.4), (0, -.45), (.18, -.4), (.3, -.2), (.32, .1)]
    n = 5
    hem = []
    for i in range(n * 2 + 1):
        x = .36 - i * .72 / (n * 2)
        hem.append((x, .42 if i % 2 == 0 else .3 + rng.uniform(-.02, .02)))
    body = smooth(pts + [(.36, .3)] + hem + [(-.36, .3)], .5)
    for sx in (-1, 1):
        f.add(stroke(bezier((sx * .28, -.02), (sx * .45, .02), (sx * .46, -.14), 10), .09), "cream")
    f.add(body, "cream", gloss=True)
    look = (rng.uniform(-.5, .5), 0)
    for sx in (-1, 1):
        f.add(ellipse(sx * .11 + look[0] * .02, -.16, .055, .085), "key", line=False, shade=False)
        f.add(circle(sx * .11 - .015, -.19, .02), "cream", line=False, shade=False)
    f.add(ellipse(0, .0, .07, rng.uniform(.05, .1)), "key", line=False, shade=False)
    for sx in (-1, 1):
        f.add(ellipse(sx * .2, -.06, .05, .03), "c1", line=False, shade=False)
    if rng.random() < .5:
        f.add(stroke(arc_pts(0, -.5, .16, 200, 340, 16), .04), "c2", line=True, shade=False)
    return f


@subject
def ufo(rng) -> Figure:
    f = Figure(name="ufo")
    f.add(poly([(-.1, .12), (.1, .12), (.26, .42), (-.26, .42)]), "c2", line=False, shade=False)
    for k in range(3):
        y = .2 + k * .08
        f.add(rect(-.4, y, .8, .025), "cream", line=False, shade=False, clip=poly([(-.1, .12), (.1, .12), (.26, .42), (-.26, .42)]))
    dome = ellipse(0, -.1, .2, .2)
    f.add(dome, "cream", shade=False, gloss=True)
    f.add(ellipse(0, -.06, .07, .08), "c1", line=True, shade=False, clip=dome)
    for sx in (-1, 1):
        f.add(ellipse(sx * .03, -.08, .022, .03), "key", line=False, shade=False)
        f.add(stroke(bezier((sx * .03, -.13), (sx * .08, -.24), (sx * .1, -.22), 8), .012), "c1", line=False, shade=False, clip=dome)
    f.add(ellipse(0, .04, .46, .1), "c0", gloss=True)
    f.add(ellipse(0, -.01, .28, .05), "c1", shade=False)
    for i in range(7):
        x = -.36 + i * .12
        f.add(circle(x, .07 - abs(x) * .05, .026), "c2", line=False, shade=False)
    return f


@subject
def snake(rng) -> Figure:
    f = Figure(name="snake")
    t = np.linspace(0, 1, 60)
    xs = .36 * np.sin(t * math.pi * 2.2 + .3) * (1 - t * .3)
    ys = .45 - t * .8
    sp = list(zip(xs, ys))
    body = taper(sp[::-1], .05, .22)
    f.add(body, "c0")
    for k in range(4, 56, 6):
        x, y = sp[k]
        f.add(star(x, y, .045 * (1 - k / 80), .02, 4, 45), "c1", line=False, shade=False, clip=body)
    hx, hy = sp[-1]
    head = ellipse(hx, hy - .05, .19, .145, rot=-10)
    f.add(stroke([(hx, hy - .12), (hx + .03, hy - .22), (hx - .02, hy - .26)], .015) + stroke([(hx + .03, hy - .22), (hx + .07, hy - .26)], .015), "c1", line=False, shade=False)
    f.add(head, "c0", gloss=True)
    for sx in (-1, 1):
        f.extend(eye(hx + sx * .08, hy - .1, .055, rng, (0, .3)))
    f.add(stroke(bezier((hx - .06, hy - .01), (hx, hy + .03), (hx + .06, hy - .01), 8), .012), "key", line=False, shade=False)
    return f


@subject
def fish(rng) -> Figure:
    f = Figure(name="fish")
    f.add(poly([(.3, 0), (.5, -.2), (.46, 0), (.5, .2)]).scale(1).translate(0, 0), "c1")
    f.add(smooth([(-.1, -.15), (.05, -.32), (.2, -.16)]), "c1")
    body = smooth([(-.45, .0), (-.35, -.16), (-.05, -.2), (.25, -.1), (.36, 0), (.25, .1), (-.05, .18), (-.35, .15)], .5)
    f.add(body, "c0", gloss=True)
    for k in range(int(rng.integers(4, 8))):
        f.add(circle(rng.uniform(-.1, .25), rng.uniform(-.1, .1), rng.uniform(.015, .03)), "c2", line=False, shade=False, clip=body)
    f.add(stroke(arc_pts(-.18, 0, .12, -50, 50, 12), .018), "key", line=False, shade=False)
    f.extend(eye(-.3, -.05, .07, rng, (-.4, 0)))
    f.add(ellipse(-.43, .06, .03, .02), "key", line=False, shade=False)
    for sy in (-1, 1):
        f.add(stroke(bezier((-.42, .07), (-.55, .07 + sy * .05), (-.58, .16 + sy * .08), 10), .012), "key", line=False, shade=False)
    f.add(smooth([(-.05, .12), (.08, .26), (.12, .14)]), "c1")
    return f


@subject
def sunface(rng) -> Figure:
    f = Figure(name="sunface")
    n = int(rng.choice([10, 12, 14]))
    fl = []
    for i in range(n):
        a = i / n * 2 * math.pi
        a0, a1 = a - math.pi / n * .75, a + math.pi / n * .75
        tip = (math.cos(a + .25) * .5, math.sin(a + .25) * .5)
        fl.append(np.array(bezier((math.cos(a0) * .26, math.sin(a0) * .26), (math.cos(a) * .36, math.sin(a) * .36), tip, 10) +
                           bezier(tip, (math.cos(a1) * .32, math.sin(a1) * .32), (math.cos(a1) * .26, math.sin(a1) * .26), 10)))
    f.add(Path(fl).oriented(), "c1")
    f.add(circle(0, 0, .3), "c0", gloss=True)
    f.extend(face(0, -.02, .32, rng))
    return f


@subject
def crow(rng) -> Figure:
    f = Figure(name="crow")
    for sx in (-.06, .06):
        f.add(stroke([(sx, .3), (sx, .44), (sx - .05, .48)], .02) + stroke([(sx, .44), (sx + .05, .48)], .02), "c2", line=False, shade=False)
    f.add(poly([(.15, .2), (.45, .38), (.4, .28), (.48, .26)]), "c0")
    body = smooth([(-.1, -.3), (.1, -.32), (.2, -.1), (.22, .15), (.1, .32), (-.12, .32), (-.22, .1), (-.2, -.15)], .5)
    f.add(body, "c0", gloss=True)
    f.add(smooth([(-.05, -.05), (.18, -.0), (.3, .25), (.05, .22)]), "c1")
    f.add(poly([(-.18, -.22), (-.42, -.16), (-.18, -.1)]), "c2", gloss=True)
    f.extend(eye(-.06, -.2, .07, rng, (-.4, 0)))
    if rng.random() < .6:
        f.add(poly([(-.12, -.31), (-.13, -.45), (-.06, -.37), (0, -.48), (.06, -.37), (.12, -.43), (.1, -.3)]), "c2", gloss=True)
    return f


@subject
def bomb(rng) -> Figure:
    f = Figure(name="bomb")
    f.add(stroke(bezier((.12, -.28), (.25, -.5), (.38, -.36), 14), .03), "cream", line=True, shade=False)
    f.add(round_rect(.02, -.33, .16, .1, .02).rotate(35, .1, -.28), "c1")
    f.add(circle(0, .06, .36), "c0", gloss=True)
    f.add(sparkle(.38, -.36, .14), "c2", line=True, shade=False)
    f.add(sparkle(.38, -.36, .07), "cream", line=False, shade=False)
    for sx in (-1, 1):
        f.extend(eye(sx * .12, .02, .07, rng, (0, .2)))
        f.add(stroke([(sx * .2, -.1), (sx * .05, -.05)], .03), "key", line=False, shade=False)
    f.extend(mouth(0, .2, .16, rng, "fangs" if rng.random() < .5 else "grin"))
    return f


@subject
def dog(rng) -> Figure:
    f = Figure(name="dog")
    head = smooth([(-.26, -.1), (-.2, -.32), (0, -.38), (.2, -.32), (.26, -.1), (.22, .12), (0, .2), (-.22, .12)], .45)
    for sx in (-1, 1):
        f.add(smooth([(sx * .2, -.3), (sx * .4, -.22), (sx * .44, .1), (sx * .34, .22), (sx * .26, .08)], .4), "c1")
    f.add(head, "c0", gloss=True)
    f.add(ellipse(.1, -.18, .1, .09), "c1", line=False, shade=False, clip=head)
    f.add(ellipse(0, .1, .17, .13), "cream")
    f.add(ellipse(0, .02, .07, .05), "key", line=False, shade=False, gloss=True)
    for sx in (-1, 1):
        f.extend(eye(sx * .11, -.12, .055, rng, (0, .3)))
    f.add(stroke(bezier((-.08, .12), (0, .18), (.08, .12), 10), .016), "key", line=False, shade=False)
    if rng.random() < .7:
        tongue = smooth([(-.04, .13), (.04, .13), (.05, .25), (0, .28), (-.05, .25)])
        f.add(tongue, "c2", shade=False)
    if rng.random() < .6:
        hat = poly([(-.13, -.33), (.13, -.33), (0, -.62)])
        f.add(hat, "c2")
        for k in range(3):
            f.add(star(rng.uniform(-.05, .05), -.42 - k * .05, .02, .009), "cream", line=False, shade=False)
        f.add(circle(0, -.63, .035), "cream", shade=False)
    return f


@subject
def coffee(rng) -> Figure:
    f = Figure(name="coffee")
    for k in (-1, 0, 1):
        sp = [(k * .1 + .03 * math.sin(t * 7 + k), -.2 - t * .28) for t in np.linspace(0, 1, 14)]
        f.add(stroke(sp, .035), "cream", line=True, shade=False)
    f.add(ring(.3, .08, .07, .14), "c0")
    mug = smooth([(-.28, -.16), (.28, -.16), (.26, .3), (.2, .36), (-.2, .36), (-.26, .3)], .2)
    f.add(mug, "c0", gloss=True)
    f.add(ellipse(0, -.16, .28, .05), "c1", line=True, shade=False)
    f.add(ellipse(0, -.155, .24, .035), "key", line=False, shade=False)
    f.add(rect(-.3, .08, .6, .06), "c2", line=False, shade=False, clip=mug)
    f.extend(face(0, .0, .22, rng))
    return f


@subject
def planet(rng) -> Figure:
    f = Figure(name="planet")
    tilt = rng.uniform(-22, -8)
    back = Path([np.array(arc_pts(0, 0, 1, 180, 360, 30))]).scale(.5, .12).rotate(tilt)
    ring_back = (ellipse(0, 0, .5, .14, tilt) + ellipse(0, 0, .38, .08, tilt).reversed())
    globe = circle(0, 0, .3)
    f.add(ring_back, "c1", shade=False)
    f.add(globe, "c0", gloss=True)
    for k in range(3):
        y = -.15 + k * .12 + rng.uniform(-.02, .02)
        f.add(rect(-.4, y, .8, rng.uniform(.03, .06)).rotate(tilt), "c2", line=False, shade=False, clip=globe)
    front = (ellipse(0, 0, .5, .14, tilt) + ellipse(0, 0, .38, .08, tilt).reversed())
    half = rect(-.6, 0, 1.2, .3).rotate(tilt)
    f.add(front, "c1", shade=False, clip=half)
    if rng.random() < .6:
        f.extend(face(0, -.03, .22, rng))
    for k in range(3):
        a = rng.uniform(0, 2 * math.pi)
        f.add(sparkle(math.cos(a) * .45, math.sin(a) * .42, .04), "cream", line=False, shade=False)
    return f


@subject
def eightball(rng) -> Figure:
    """A glossy black 8 ball. Sometimes the window shows a face instead of the 8."""
    f = Figure(name="eightball")
    f.add(circle(0, 0, .46), "key", gloss=True)
    f.add(ellipse(.02, .355, .2, .03), "c1", line=False, shade=False)        # a little rim light underneath
    window = (0.0, -.06, .235)
    f.add(circle(window[0], window[1], window[2]), "cream", line=True, shade=False)
    if rng.random() < .3:
        f.extend(face(window[0], window[1] + .02, .24, rng, blush=False))
    else:
        t = np.linspace(0, 2 * math.pi, 49)
        eight = [(.1 * math.sin(2 * a), window[1] - .005 - .145 * math.cos(a)) for a in t]
        f.add(stroke(eight, .07), "key", line=False, shade=False)
    f.add(ellipse(-.2, -.28, .1, .05).rotate(-35, -.2, -.28), "cream", line=False, shade=False)
    f.add(sparkle(.43, -.4, .13), "c2", line=True, shade=False)
    f.add(sparkle(.43, -.4, .06), "cream", line=False, shade=False)
    return f


@subject
def bingo(rng) -> Figure:
    """A lucky bingo ball."""
    f = Figure(name="bingo")
    f.add(circle(0, 0, .45), "c0", gloss=True)
    f.add(circle(0, 0, .3), "cream", shade=False)
    from .text import fit_text
    lab = str(rng.choice(list("BINGO"))) + str(int(rng.integers(1, 76)))
    p, size, base, spans = fit_text("bungee", lab, 0, -.12, .44, .24)
    f.add(p, "key", line=False, shade=False)
    return f


def subject_names() -> List[str]:
    return sorted(SUBJECTS)
