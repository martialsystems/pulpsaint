"""Figures for docs/paper, all produced by real Pulpsaint calls (plus matplotlib for plots and layout).
Dev tool. Run from the repo root after tools/paper/measure.py:  python3 tools/paper/make_figures.py"""
import json
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.text
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from PIL import Image

sys.path.insert(0, os.getcwd())
from pulpsaint import noise, raster, text, palettes
from pulpsaint.compose import Settings, resolve
from pulpsaint.geom import circle
from pulpsaint.render import render
from pulpsaint.sheet import contact_sheet
from pulpsaint.subjects import subject_names
from pulpsaint.npimg import blur, sample

OUT = "docs/paper/figs"
os.makedirs(OUT, exist_ok=True)
M = json.load(open("docs/paper/measurements.json"))
plt.rcParams.update({"font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9, "figure.dpi": 130,
                     "axes.spines.top": False, "axes.spines.right": False, "font.family": "Liberation Serif",
                     "mathtext.fontset": "stix"})
INK, PINK, TEAL, GOLD, GREY = "#1a161c", "#d6217f", "#007c85", "#c28e00", "#8a8690"


def overlaps(fig, name):
    """Report every pair of visible text labels whose boxes intersect (real layout check, run before saving)."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    items = []
    for t in fig.findobj(matplotlib.text.Text):
        if t.get_visible() and t.get_text().strip() and t.get_window_extent(r).width > 0:
            items.append((t.get_text().replace("\n", " / ")[:34], t.get_window_extent(r).padded(-0.5), t.get_rotation()))
    # rotated labels of one axis (same angle) have overlapping bounding boxes without touching: skip those pairs
    bad = [(a[0], b[0]) for i, a in enumerate(items) for b in items[i + 1:]
           if a[1].overlaps(b[1]) and not (a[2] == b[2] and a[2] % 90)]
    for a, b in bad:
        print(f"  OVERLAP in {name}: {a!r} x {b!r}")
    return bad


def save(fig, name):
    p = f"{OUT}/{name}.png"
    overlaps(fig, name)
    fig.savefig(p, dpi=220, bbox_inches="tight", pad_inches=0.08, facecolor="white")
    plt.close(fig)
    im = Image.open(p).convert("RGB")
    im.save(p, optimize=True)
    print(name, im.size, os.path.getsize(p) // 1024, "KB")


def art(**kw):
    return np.asarray(render(Settings(**kw))[0].convert("RGB"))


# 1 pipeline ---------------------------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.2, 2.5))
fig.subplots_adjust(0.005, 0.02, 0.995, 0.98)
ax.set_xlim(0, 100); ax.set_ylim(4, 35); ax.axis("off")
BW, BG, BY, BH = 17.2, 2.9, 12.0, 15.0   # box width, gap, bottom, height (axes units; 100 units = 7.2 in)
labels = ["Settings\nseed and\npinned options", "resolve()\nseeded streams\nrng_for(seed, key)",
          "build()\ntemplate, figure,\nbackground, text\n→ Scene", "style renderer\nprint, cartoon\nor pixel",
          "PNG (+ SVG)\nand JSON sidecar\nwith SHA-256"]
xs = [0.9 + i * (BW + BG) for i in range(5)]
for x, t in zip(xs, labels):
    ax.add_patch(FancyBboxPatch((x, BY), BW, BH, boxstyle="round,pad=0.3,rounding_size=1.0", fc="#f6f1ea", ec=INK, lw=0.9))
    ax.text(x + BW / 2, BY + BH / 2, t, ha="center", va="center", fontsize=8.6, linespacing=1.25)
for x in xs[:-1]:
    ax.add_patch(FancyArrowPatch((x + BW + 0.6, BY + BH / 2), (x + BW + BG - 0.6, BY + BH / 2), arrowstyle="-|>", mutation_scale=8, color=INK, lw=0.9))
ax.text(50, 33, "shared tools: Path polygons with nonzero winding, font outlines as polygons, value noise, halftone, Bayer",
        ha="center", va="center", fontsize=8.2, color=GREY)
ax.text(xs[3] + BW / 2, BY - 2.0, "raster.rasterize (ss × ss), plates, flat fills,\nor hard masks on a small grid", ha="center", va="top",
        fontsize=8.2, color=TEAL, linespacing=1.25)
fig.canvas.draw()
rd = fig.canvas.get_renderer()
for t in ax.texts[:5]:   # every box label must sit inside its box
    bb = t.get_window_extent(rd).transformed(ax.transData.inverted())
    x0 = xs[ax.texts.index(t)]
    assert bb.x0 > x0 + 0.5 and bb.x1 < x0 + BW - 0.5, ("label too wide", t.get_text(), bb.x0, bb.x1, x0)
save(fig, "fig01_pipeline")

# 2 styles -----------------------------------------------------------------------------------------------------------
fig, axs = plt.subplots(1, 3, figsize=(7.2, 3.0))
for ax, st in zip(axs, ("print", "cartoon", "pixel")):
    ax.imshow(art(seed=21, style=st, layout="poster", template="headliner", palette="bubblegum", width=576, no_band=True, no_date=True, no_venue=True, no_price=True)); ax.axis("off")
    ax.set_title(st)
save(fig, "fig02_styles")

# 3 layouts and templates ----------------------------------------------------------------------------------------------
cfg = [dict(layout="poster", template="headliner"), dict(layout="poster", template="horizon"), dict(layout="poster", template="icon"),
       dict(layout="card"), dict(layout="sticker"), dict(layout="tile")]
fig, axs = plt.subplots(2, 3, figsize=(7.2, 6.0))
for ax, c in zip(axs.ravel(), cfg):
    ax.imshow(art(seed=11, style="print", palette="creamsicle", finish="screen", width=360, **c)); ax.axis("off")
    ax.set_title(", ".join(f"{v}" for v in c.values()))
save(fig, "fig03_layouts")

# 4 noise ------------------------------------------------------------------------------------------------------------
fig, axs = plt.subplots(2, 4, figsize=(7.2, 3.8))
for i in range(4):
    axs[0, i].imshow(noise.vnoise(256, 256, 48, np.random.default_rng(3), i + 1), cmap="gray", vmin=0, vmax=1)
    axs[0, i].set_title(f"vnoise, {i + 1} octave" + ("s" if i else ""))
w = noise.warped_noise(256, 256, 60, np.random.default_rng(1), 30)
axs[1, 0].imshow(w, cmap="gray", vmin=0, vmax=1); axs[1, 0].set_title("warped_noise, amt 30", fontsize=8.5)
f = blur(noise.warped_noise(200, 200, 60, np.random.default_rng(1), 30), 1)
band = np.floor(sample(f, *np.mgrid[0:256, 0:256].astype(np.float32) * 200 / 256) * 6 * 3) % 3
axs[1, 1].imshow(band, cmap="gray"); axs[1, 1].set_title("contour bands", fontsize=8.5)
axs[1, 2].imshow(noise.paper(256, 256, np.random.default_rng(2), fiber=0.05)); axs[1, 2].set_title("paper")
axs[1, 3].imshow(noise.grain(256, 256, np.random.default_rng(4), 0.34), cmap="gray", vmin=0, vmax=1); axs[1, 3].set_title("grain (a = 0.34)")
for a in axs.ravel():
    a.axis("off")
save(fig, "fig04_noise")

# 5 rasteriser -------------------------------------------------------------------------------------------------------
fig = plt.figure(figsize=(7.2, 2.4))
gs = fig.add_gridspec(1, 6, width_ratios=[1, 1, 1, 1, 0.25, 2.3], wspace=0.15)
P, _, _ = text.text_path("bungee", "R", 20.0, 33.0, 36.0, "middle")
for k, ss in enumerate((1, 2, 4, 8)):
    ax = fig.add_subplot(gs[0, k])
    ax.imshow(raster.rasterize(P, 40, 40, 1.0, ss), cmap="gray_r", vmin=0, vmax=1, interpolation="nearest")
    ax.set_title(f"s = {ss}"); ax.axis("off")
ss_ = [r["ss"] for r in M["raster_circle_r40"]]
ax = fig.add_subplot(gs[0, 5])
ax.plot(ss_, [100 * r["max_abs_rel_err_vs_polygon"] for r in M["raster_circle_r40"]], "o-", color=PINK, label="vs the polygon's own area")
ax.plot(ss_, [100 * r["max_abs_rel_err_vs_disc"] for r in M["raster_circle_r40"]], "s--", color=TEAL, label="vs the true disc")
ax.set_xscale("log", base=2); ax.set_yscale("log"); ax.set_xticks(ss_); ax.set_xticklabels(ss_)
ax.set_ylim(0.005, 1.2)
ax.set_xlabel("supersampling s"); ax.set_ylabel("max |area error| (%)"); ax.legend(fontsize=7.5, frameon=False, loc="lower left")
save(fig, "fig05_raster")

# 6 tone: Bayer, halftone ------------------------------------------------------------------------------------------------
fig = plt.figure(figsize=(7.2, 2.5))
gs = fig.add_gridspec(2, 3, width_ratios=[0.8, 1.5, 1.4], height_ratios=[1, 1], wspace=0.45, hspace=0.5)
B = np.array(M["bayer"]["matrix"])
ax = fig.add_subplot(gs[:, 0])
ax.imshow(B, cmap="Greys", vmin=-3, vmax=18)
for (i, j), v in np.ndenumerate(B):
    ax.text(j, i, str(v), ha="center", va="center", color="white" if v > 9 else INK, fontsize=8)
ax.set_title("4 × 4 Bayer index", fontsize=8.5); ax.axis("off")
ax = fig.add_subplot(gs[0, 1])
ramp = np.tile(np.linspace(0, 1, 64)[None, :], (16, 1))
ax.imshow(ramp > noise.bayer(16, 64), cmap="gray", interpolation="nearest"); ax.set_title("ramp > B", fontsize=8.5); ax.axis("off")
ax = fig.add_subplot(gs[1, 1])
dots = [noise.halftone(np.full((50, 50), c, np.float32), 10.0, 15.0, 0.08) for c in (0.2, 0.5, 0.8)]
ax.imshow(np.concatenate([np.pad(d, ((0, 0), (0, 4)), constant_values=1) for d in dots], axis=1), cmap="gray_r", vmin=0, vmax=1)
ax.set_title("halftone, c = 0.2, 0.5, 0.8", fontsize=8.5); ax.axis("off")
ax = fig.add_subplot(gs[:, 2])
cs = np.array([r["c"] for r in M["bayer"]["fill_vs_c"]]); fl = np.array([r["fill"] for r in M["bayer"]["fill_vs_c"]])
ax.plot([0, 1], [0, 1], color=GREY, lw=0.8, label="identity")
ax.step(cs, fl, where="mid", color=PINK, label="Bayer fill")
ht = M["halftone_tone_curve"]
ax.plot([r["c"] for r in ht], [r["mean"] for r in ht], "o-", ms=2.5, color=TEAL, label="halftone")
ax.set_xlabel("input tone c"); ax.set_ylabel("share of area inked"); ax.legend(fontsize=7, frameon=False, loc="lower right")
save(fig, "fig06_tone")

# 7 text ---------------------------------------------------------------------------------------------------------------
import itertools
vocab = ["FUNERAL", "CHOIR", "OF", "THE", "RUSTY", "SPUR", "MOLTEN", "BINGO", "HOLY", "FERAL", "PARADE", "OH", "NO"]
size, max_w = 70.0, 520.0
best = None
for k in (4, 5, 6):
    for combo in itertools.islice(itertools.permutations(vocab, k), 0, 4000):
        t_ = " ".join(combo)
        g_ = text.wrap_lines("bungee", t_, size, max_w); b_ = text.balanced_wrap("bungee", t_, size, max_w)
        if len(g_) == len(b_) and len(g_) >= 2:
            sp = lambda L: max(text.text_width("bungee", l, size) for l in L) - min(text.text_width("bungee", l, size) for l in L)
            d_ = sp(g_) - sp(b_)
            if best is None or d_ > best[0]:
                best = (d_, t_)
txt = best[1]
fig = plt.figure(figsize=(7.2, 3.5))
gs = fig.add_gridspec(2, 2, height_ratios=[1.35, 1], hspace=0.4)
for col, (name, lines) in enumerate((("greedy wrap_lines", text.wrap_lines("bungee", txt, size, max_w)),
                                     ("balanced_wrap (minimax DP)", text.balanced_wrap("bungee", txt, size, max_w)))):
    ax = fig.add_subplot(gs[0, col])
    img = np.zeros((int(len(lines) * size * 0.95 + 20), 560))
    for i, ln in enumerate(lines):
        p, _, _ = text.text_path("bungee", ln, 280.0, 18 + size * 0.72 * (i + 1) + i * 10, size, "middle")
        img = np.maximum(img, raster.rasterize(p, img.shape[1], img.shape[0], 1.0, 2))
    ax.imshow(img, cmap="gray_r", vmin=0, vmax=1)
    ax.axvline(280 - max_w / 2, color=TEAL, lw=0.5); ax.axvline(280 + max_w / 2, color=TEAL, lw=0.5)
    ax.set_title(name, fontsize=9); ax.axis("off")
ax = fig.add_subplot(gs[1, :])
sample_txt = "PULPSAINT 0123456789 $&?!/:-'"
a = text.pixel_text(sample_txt)
b = text.pixel_text_tiny(sample_txt)
sheet = np.ones((7 + 2 + 5, max(a.shape[1], b.shape[1]) + 2))
sheet[:7, 1:a.shape[1] + 1] = 1 - a; sheet[9:, 1:b.shape[1] + 1] = 1 - b
ax.imshow(sheet, cmap="gray", vmin=0, vmax=1, interpolation="nearest"); ax.axis("off")
ax.set_title("5 × 7 alphabet (top) and 3 × 5 alphabet (bottom), one cell per pixel", fontsize=9)
save(fig, "fig07_text")
print("fig07 text:", txt)

# 8 performance --------------------------------------------------------------------------------------------------------
fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.5), gridspec_kw={"width_ratios": [1.5, 1.2, 1.2]})
rows = M["timing_grid"]
layouts = ["poster", "card", "sticker", "tile"]
x = np.arange(len(layouts)); wdt = 0.27
for i, (st, col) in enumerate((("print", PINK), ("cartoon", TEAL), ("pixel", GOLD))):
    v = [next(r["median_ms"] for r in rows if r["style"] == st and r["layout"] == l) / 1000 for l in layouts]
    axs[0].bar(x + (i - 1) * wdt, v, wdt, color=col, label=st)
axs[0].set_yscale("log"); axs[0].set_xticks(x); axs[0].set_xticklabels(layouts); axs[0].set_ylabel("median render time (s, log)")
axs[0].set_ylim(0.01, 120); axs[0].legend(fontsize=7.5, frameon=False, loc="upper left", ncol=3, columnspacing=0.8, handlelength=1.2); axs[0].set_title("seed 7, width 1200", fontsize=9)
for st, col in (("print", PINK), ("cartoon", TEAL)):
    r = [q for q in M["rss_by_width"] if q["style"] == st]
    axs[1].plot([q["size"][0] * q["size"][1] / 1e6 for q in r], [q["peak_mb"] for q in r], "o-", color=col, label=st)
axs[1].set_xlabel("output megapixels"); axs[1].set_ylabel("peak RSS (MB)"); axs[1].set_title("poster, fresh process", fontsize=9); axs[1].legend(fontsize=7.5, frameon=False)
rb = M["rasterband_full_canvas_rect"]
for key, col, lab in (("default", PINK, "default band (6e6)"), ("one", GREY, "one band (1e9)")):
    r = [q for q in rb if (str(q["band_cells"]).startswith("default") == (key == "default"))]
    axs[2].plot([q["width"] for q in r], [q["peak_mb"] for q in r], "o-", color=col, label=lab)
axs[2].set_xlabel("output width (px)"); axs[2].set_ylabel("peak RSS (MB)"); axs[2].set_title("one full-canvas fill", fontsize=9); axs[2].legend(fontsize=7.5, frameon=False)
fig.tight_layout()
save(fig, "fig08_performance")

# 9 seeding -----------------------------------------------------------------------------------------------------------
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.6), gridspec_kw={"width_ratios": [1, 1.75], "wspace": 0.62})
d = M["seeding_distribution"]
labels = ["print", "cartoon", "pixel", "poster", "card", "sticker", "tile"]
nominal = [.5, .25, .25, .5, .17, .2, .13]
emp = [d["style"][k] for k in labels[:3]] + [d["layout"][k] for k in labels[3:]]
xx = np.arange(7)
axs[0].bar(xx - 0.2, nominal, 0.4, color=GREY, label="nominal p"); axs[0].bar(xx + 0.2, emp, 0.4, color=PINK, label=f"observed, {d['n']} seeds")
axs[0].set_xticks(xx); axs[0].set_xticklabels(labels, rotation=45, ha="right", rotation_mode="anchor"); axs[0].set_ylim(0, 0.62); axs[0].legend(fontsize=8.5, frameon=False, ncol=1, loc="upper right")
axs[0].set_ylabel("share of seeds")
pins = M["seeding_pin_independence"]["unchanged_share"]
fields = ["style", "layout", "subject", "palette", "background", "template", "font", "title", "finish", "dither", "keyline", "band", "date", "venue", "price"]
Z = np.array([[pins[p].get(f, np.nan) for f in fields] for p in pins])
im = axs[1].imshow(Z, cmap="RdYlGn", vmin=0.3, vmax=1, aspect="auto")
axs[1].set_xticks(range(len(fields))); axs[1].set_xticklabels(fields, rotation=55, ha="right", rotation_mode="anchor", fontsize=8.5)
axs[1].set_yticks(range(len(pins))); axs[1].set_yticklabels([f"pin {p}" for p in pins], fontsize=8.5)
for (i, j), v in np.ndenumerate(Z):
    if not np.isnan(v):
        axs[1].text(j, i, f"{v:.2f}".lstrip("0") if v < 1 else "1", ha="center", va="center", fontsize=6)
axs[1].spines[:].set_visible(False)
axs[1].set_title("share of the other options\nunchanged when one is pinned", fontsize=9)
save(fig, "fig09_seeding")

# 10 close-ups ------------------------------------------------------------------------------------------------------------
fig, axs = plt.subplots(1, 4, figsize=(7.2, 2.1))
shots = [("riso", dict(style="print", finish="riso")), ("screen", dict(style="print", finish="screen")),
         ("cartoon", dict(style="cartoon")), ("pixel", dict(style="pixel"))]
for ax, (name, kw) in zip(axs, shots):
    im = art(seed=5, layout="sticker", subject="frog", palette="totality", title="", width=480, **kw)
    h, w = im.shape[:2]
    ax.imshow(im[int(h * .25):int(h * .5), int(w * .25):int(w * .55)], interpolation="nearest"); ax.set_title(name); ax.axis("off")
save(fig, "fig10_closeups")

# 11 subjects ------------------------------------------------------------------------------------------------------------------
items = []
for n in subject_names():
    img = render(Settings(seed=1, style="cartoon", layout="sticker", subject=n, palette="creamsicle", title="", width=240, transparent=False))[0]
    items.append((img, n))
sheet = contact_sheet(items, cols=6, thumb=190, pad=8)
sheet.save(f"{OUT}/fig11_subjects.png", optimize=True)
print("fig11_subjects", sheet.size, os.path.getsize(f"{OUT}/fig11_subjects.png") // 1024, "KB")

# 12 size: the larger figures of rendered art are stored as 256-colour PNGs, which keeps the served bundle small ---------------
for fn in sorted(os.listdir(OUT)):
    pth = os.path.join(OUT, fn)
    if fn.endswith(".png") and os.path.getsize(pth) > 150 * 1024:
        before = os.path.getsize(pth)
        im = Image.open(pth).convert("RGB")
        im.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).save(pth, optimize=True)
        print("quantised", fn, before // 1024, "->", os.path.getsize(pth) // 1024, "KB")
