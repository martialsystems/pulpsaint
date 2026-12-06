"""Measurements quoted in docs/paper. Every number in the paper's results sections comes from here.
Dev tool: needs only the pulpsaint package. Run from the repo root:  python3 tools/paper/measure.py
Writes docs/paper/measurements.json."""
import hashlib
import io
import itertools
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time

import numpy as np

sys.path.insert(0, os.getcwd())
import pulpsaint
from pulpsaint import compose, noise, palettes, raster, text
from pulpsaint.compose import Settings, resolve, rng_for, STYLES, LAYOUTS
from pulpsaint.geom import circle
from pulpsaint.render import render

OUT = {"env": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform(),
               "cpus": os.cpu_count(), "loadavg_at_start": os.getloadavg(), "version": compose.VERSION}}
which = set(sys.argv[1:]) or {"timing", "rss", "raster", "bayer", "wrap", "determinism", "seeding", "noise", "halftone", "counts", "extra", "extra2", "rasterband"}


def sha(img):
    b = io.BytesIO()
    img.save(b, "PNG")
    return hashlib.sha256(b.getvalue()).hexdigest()


# ---------------------------------------------------------------- timing
if "timing" in which:
    render(Settings(seed=1, style="print", layout="sticker", width=300))   # warm font and import caches
    rows = []
    for style in STYLES:
        for layout in LAYOUTS:
            ts = []
            for rep in range(3):
                t = time.perf_counter()
                img, _, s = render(Settings(seed=7, style=style, layout=layout, width=1200))
                ts.append(time.perf_counter() - t)
            rows.append({"style": style, "layout": layout, "size": list(img.size), "ms": [round(x * 1000, 1) for x in ts],
                         "median_ms": round(statistics.median(ts) * 1000, 1)})
    OUT["timing_grid"] = rows
    # random sample: the default pick for seeds 1..30
    samp = {"print": [], "cartoon": [], "pixel": []}
    for sd in range(1, 31):
        t = time.perf_counter()
        img, _, s = render(Settings(seed=sd, width=1200))
        samp[s.style].append(time.perf_counter() - t)
    OUT["timing_default_seeds_1_30"] = {k: {"n": len(v), "median_ms": round(statistics.median(v) * 1000, 1),
                                            "min_ms": round(min(v) * 1000, 1), "max_ms": round(max(v) * 1000, 1)}
                                        for k, v in samp.items() if v}
    OUT["loadavg_after_timing"] = os.getloadavg()

# ---------------------------------------------------------------- peak RSS in fresh processes
RSS_CODE = r"""
import sys, json, time
sys.path.insert(0, '.')
def status(key):
    for line in open('/proc/self/status'):
        if line.startswith(key + ':'):
            return int(line.split()[1]) / 1024
from pulpsaint import raster
BAND = int(sys.argv[3])
if BAND: raster.BAND_CELLS = BAND
from pulpsaint.compose import Settings
from pulpsaint.render import render
base = status('VmHWM')
t = time.perf_counter()
img, _, s = render(Settings(seed=7, style=sys.argv[1], layout='poster', width=int(sys.argv[2])))
dt = time.perf_counter() - t
print(json.dumps({'base_mb': round(base), 'peak_mb': round(status('VmHWM')), 'ms': round(dt*1000), 'size': list(img.size)}))
"""
if "rss" in which:
    res = []
    for style in ("print", "cartoon"):
        for w in (600, 1200, 2000, 3000):
            r = json.loads(subprocess.check_output([sys.executable, "-c", RSS_CODE, style, str(w), "0"], text=True))
            res.append({"style": style, "width": w, **r})
    OUT["rss_by_width"] = res
    band = []
    for label, b in (("default 6e6", 0), ("1e9 (one band)", 10**9), ("5e5", 500_000)):
        r = json.loads(subprocess.check_output([sys.executable, "-c", RSS_CODE, "print", "2000", str(b)], text=True))
        band.append({"band_cells": label, **r})
    OUT["rss_band_cells_print_2000"] = band
    # layer cropping: stored cells vs a full-canvas layer per item
    from pulpsaint.styles import printed
    log = []
    orig = printed._Layers.add

    def spy(self, cov, role, knock=True):
        n0 = len(self.items)
        orig(self, cov, role, knock)
        if len(self.items) > n0:
            log.append((self.items[-1][0].size, cov.size))
    printed._Layers.add = spy
    render(Settings(seed=7, style="print", layout="poster", width=1200))
    printed._Layers.add = orig
    OUT["layer_cropping_print_poster_1200_seed7"] = {
        "layers": len(log), "stored_cells": int(sum(a for a, _ in log)), "full_canvas_cells": int(sum(b for _, b in log)),
        "ratio": round(sum(a for a, _ in log) / sum(b for _, b in log), 4)}

# ---------------------------------------------------------------- rasteriser accuracy
if "raster" in which:
    out = []
    r = 40.0
    for ss in (1, 2, 4, 8):
        errs, errs_poly, ts = [], [], []
        for off in np.linspace(0, 0.9, 10):
            P = circle(60 + off, 60 + off * 0.7, r)
            n = len(P.polys[0])
            exact_poly = 0.5 * n * r * r * math.sin(2 * math.pi / n)
            t = time.perf_counter()
            for _ in range(5):
                c = raster.rasterize(P, 120, 120, 1.0, ss)
            ts.append((time.perf_counter() - t) / 5)
            errs.append((float(c.sum()) - math.pi * r * r) / (math.pi * r * r))
            errs_poly.append((float(c.sum()) - exact_poly) / exact_poly)
        out.append({"ss": ss, "segments": n, "mean_rel_err_vs_disc": float(np.mean(errs)), "max_abs_rel_err_vs_disc": float(np.max(np.abs(errs))),
                    "max_abs_rel_err_vs_polygon": float(np.max(np.abs(errs_poly))), "ms": round(statistics.median(ts) * 1000, 2)})
    OUT["raster_circle_r40"] = out
    # distinct coverage levels at ss=4
    c = raster.rasterize(circle(60.3, 60.1, 40), 120, 120, 1.0, 4)
    OUT["raster_levels_ss4"] = sorted({round(float(v) * 16) for v in np.unique(c)})

# ---------------------------------------------------------------- Bayer
if "bayer" in which:
    B16 = np.round(noise.BAYER4 * 16 - 0.5).astype(int)
    levels = []
    for c in np.linspace(0, 1, 129):
        frac = float((c > noise.bayer(64, 64)).mean())
        levels.append({"c": round(float(c), 4), "fill": round(frac, 4)})
    OUT["bayer"] = {"is_permutation_of_0_15": sorted(B16.ravel().tolist()) == list(range(16)),
                    "matrix": B16.tolist(), "fill_vs_c": levels,
                    "max_abs_dev": max(abs(l["fill"] - l["c"]) for l in levels)}

# ---------------------------------------------------------------- balanced wrap vs brute force
if "wrap" in which:
    rng = np.random.default_rng(12345)
    vocab = ["SLUDGE", "HOLY", "FERAL", "MOLTEN", "BINGO", "MASS", "PARADE", "REVIVAL", "OH", "NO", "HEX", "TOLLROAD",
             "FUNERAL", "CHOIR", "A", "GHOSTFOLK", "THE", "RUSTY", "SPUR", "DRIVE-IN"]
    n_ok = n_tot = n_cut = 0
    rag_g, rag_b = [], []
    for _ in range(400):
        k = int(rng.integers(3, 9))
        words = [str(rng.choice(vocab)) for _ in range(k)]
        txt = " ".join(words)
        size, max_w = 100.0, float(rng.uniform(450, 1500))
        w = lambda s_: text.text_width("bungee", s_, size)
        if any(w(x) > max_w for x in words):   # a word wider than the line is cut between letters; whole-word brute force does not apply
            n_cut += 1
            continue
        lines = text.balanced_wrap("bungee", txt, size, max_w)
        used = len(lines)
        got = max(w(l) for l in lines)
        # brute force: every split of the word list into exactly `used` non-empty lines
        best = float("inf")
        for cuts in itertools.combinations(range(1, k), used - 1):
            idx = (0,) + cuts + (k,)
            best = min(best, max(w(" ".join(words[a:b])) for a, b in zip(idx[:-1], idx[1:])))
        n_tot += 1
        n_ok += abs(got - best) < 1e-6
        g = text.wrap_lines("bungee", txt, size, max_w)
        if len(g) == used and used > 1:
            rag_g.append(max(w(l) for l in g) - min(w(l) for l in g))
            rag_b.append(max(w(l) for l in lines) - min(w(l) for l in lines))
    OUT["wrap_vs_bruteforce"] = {"trials": n_tot, "dp_matches_optimum": int(n_ok), "texts_with_a_cut_word_skipped": n_cut,
                                 "same_line_count_trials": len(rag_g),
                                 "mean_spread_greedy_units": round(float(np.mean(rag_g)), 1),
                                 "mean_spread_balanced_units": round(float(np.mean(rag_b)), 1)}
    # timing of balanced_wrap by atoms
    tm = []
    for n in (4, 8, 16, 32):
        txt = " ".join(["MOLTEN", "BINGO", "OH", "NO"] * (n // 4))
        t = time.perf_counter()
        for _ in range(5):
            text.balanced_wrap("bungee", txt, 100.0, 900.0)
        tm.append({"atoms": n, "ms": round((time.perf_counter() - t) / 5 * 1000, 2)})
    OUT["balanced_wrap_ms"] = tm

# ---------------------------------------------------------------- determinism
if "determinism" in which:
    combos = [(sd, st, ly) for sd in (1, 2, 3, 5, 8, 13) for st in STYLES for ly in ("poster", "sticker")]
    a = {f"{sd}-{st}-{ly}": sha(render(Settings(seed=sd, style=st, layout=ly, width=500))[0]) for sd, st, ly in combos}
    b = {f"{sd}-{st}-{ly}": sha(render(Settings(seed=sd, style=st, layout=ly, width=500))[0]) for sd, st, ly in combos}
    CODE = r"""
import sys, json, io, hashlib
sys.path.insert(0, '.')
from pulpsaint.compose import Settings
from pulpsaint.render import render
out = {}
for sd in (1, 2, 3, 5, 8, 13):
    for st in ('print', 'cartoon', 'pixel'):
        for ly in ('poster', 'sticker'):
            img = render(Settings(seed=sd, style=st, layout=ly, width=500))[0]
            b = io.BytesIO(); img.save(b, 'PNG')
            out[f'{sd}-{st}-{ly}'] = hashlib.sha256(b.getvalue()).hexdigest()
print(json.dumps(out))
"""
    env = dict(os.environ, PYTHONHASHSEED="12345")
    c = json.loads(subprocess.check_output([sys.executable, "-c", CODE], text=True, env=env))
    OUT["determinism"] = {"renders": len(a), "same_process_identical": sum(a[k] == b[k] for k in a),
                          "fresh_process_other_hashseed_identical": sum(a[k] == c[k] for k in a),
                          "digests_seed1_poster": {k: v[:16] for k, v in a.items() if k.startswith("1-") and k.endswith("poster")}}

# ---------------------------------------------------------------- seeding: option independence and distributions
if "seeding" in which:
    N = 20000
    cnt_style = {s: 0 for s in STYLES}
    cnt_layout = {s: 0 for s in LAYOUTS}
    cnt_finish = {"riso": 0, "screen": 0}
    dither = keyl = 0
    for sd in range(1, N + 1):
        o = resolve(Settings(seed=sd))
        cnt_style[o.style] += 1
        cnt_layout[o.layout] += 1
        if o.style == "print" and not compose.PALETTES[o.palette].dark_paper:
            cnt_finish[o.finish] += 1
        dither += bool(o.dither)
        keyl += bool(o.keyline)
    OUT["seeding_distribution"] = {"n": N, "style": {k: v / N for k, v in cnt_style.items()},
                                   "layout": {k: v / N for k, v in cnt_layout.items()},
                                   "finish_among_light_print": {k: v / sum(cnt_finish.values()) for k, v in cnt_finish.items()},
                                   "dither_true": dither / N, "keyline_true": keyl / N}
    # pin one option; what share of the other resolved options keep their value?
    fields = ["style", "layout", "subject", "palette", "background", "template", "font", "title", "finish", "dither", "keyline",
              "band", "date", "venue", "price"]
    pins = {"style": "pixel", "layout": "sticker", "subject": "moth", "palette": "fen", "background": "waves", "template": "icon", "font": "bungee",
            "finish": "riso"}
    res = {}
    S = 2000
    for pk, pv in pins.items():
        same = {f: 0 for f in fields if f != pk}
        for sd in range(1, S + 1):
            base = resolve(Settings(seed=sd))
            pinned = resolve(Settings(seed=sd, **{pk: pv}))
            for f in same:
                same[f] += getattr(base, f) == getattr(pinned, f)
        res[pk] = {f: round(v / S, 4) for f, v in same.items()}
    OUT["seeding_pin_independence"] = {"seeds": S, "pins": pins, "unchanged_share": res}

# ---------------------------------------------------------------- noise statistics
if "noise" in which:
    out = []
    for octv in (1, 2, 3, 4):
        m, sd_, g = [], [], []
        for seed in range(20):
            f = noise.vnoise(256, 256, 48, np.random.default_rng(seed), octv)
            m.append(f.mean()); sd_.append(f.std())
            g.append(np.abs(np.diff(f, axis=1)).mean())
        out.append({"octaves": octv, "mean": round(float(np.mean(m)), 4), "std": round(float(np.mean(sd_)), 4),
                    "mean_abs_x_gradient": round(float(np.mean(g)), 5)})
    OUT["vnoise_stats_256_scale48"] = out
    f = noise.vnoise(256, 256, 48, np.random.default_rng(3), 4)
    OUT["vnoise_range"] = [float(f.min()), float(f.max())]
    t = time.perf_counter()
    for _ in range(3):
        noise.warped_noise(512, 512, 60, np.random.default_rng(1), 30)
    OUT["warped_noise_512_ms"] = round((time.perf_counter() - t) / 3 * 1000, 1)

# ---------------------------------------------------------------- halftone tone curve
if "halftone" in which:
    rows = []
    for c in np.linspace(0.05, 0.95, 19):
        cov = np.full((300, 300), c, np.float32)
        ht = noise.halftone(cov, cell=10.0, angle=15.0, soft=0.08)
        rows.append({"c": round(float(c), 3), "mean": round(float(ht.mean()), 4)})
    OUT["halftone_tone_curve"] = rows


# ---------------------------------------------------------------- extra checks quoted in the paper
if "extra" in which:
    import zlib
    from pulpsaint.compose import build
    from pulpsaint.subjects import SUBJECTS
    X = {}
    # (a) Generator.choice(p=...) is inverse-CDF on one uniform; unweighted choice is integers(0, n)
    ok = ok2 = 0
    N = 3000
    p = np.array([.5, .25, .25])
    for sd in range(N):
        a = np.random.default_rng([sd, 12345]).choice(3, p=p)
        u = np.random.default_rng([sd, 12345]).random()
        ok += int(a) == int(np.searchsorted(np.cumsum(p) / np.cumsum(p)[-1], u, side="right"))
        b = np.random.default_rng([sd, 777]).choice(list("abcdefg"))
        c = list("abcdefg")[int(np.random.default_rng([sd, 777]).integers(0, 7))]
        ok2 += b == c
    X["choice_weighted_matches_cdf"] = [ok, N]
    X["choice_uniform_matches_integers"] = [ok2, N]
    # (b) CRC32 of every stream key used is distinct
    keys = ["style", "layout", "subject", "palette", "template", "background", "font", "title", "title-on", "finish", "dither", "keyline",
            "band", "gig", "compose", "figure", "render", "card-font", "drip-title", "drip-title-on"]
    keys += [f"plate-{r}" for r in ("ink0", "ink1", "ink2", "ink3", "key", "paper", "cream", "white", "black")]
    keys += [f"prop{i}" for i in range(4)] + [f"tile{i}-{j}" for i in range(3) for j in range(3)]
    crcs = [zlib.crc32(k.encode()) for k in keys]
    X["stream_keys"] = {"count": len(keys), "distinct_crc32": len(set(crcs))}
    # (c) figure placement after pinning background (shared compose stream) versus pinning palette
    def fig_bbox(**kw):
        sc = build(Settings(layout="poster", template="headliner", style="print", **kw))
        f = next(it for it in sc.items if it.kind == "figure")
        return tuple(round(v, 3) for v in f.figure.bbox())
    same_bg = same_pal = same_ctrl = 0
    S = 150
    for sd in range(1, S + 1):
        base = fig_bbox(seed=sd, background="rays")
        same_ctrl += base == fig_bbox(seed=sd, background="rays")
        same_bg += base == fig_bbox(seed=sd, background="waves")
        same_pal += fig_bbox(seed=sd, palette="fen") == fig_bbox(seed=sd, palette="acid")
    X["compose_stream_coupling"] = {"seeds": S, "same_when_background_rays_vs_waves": same_bg,
                                    "same_when_palette_fen_vs_acid": same_pal, "same_control": same_ctrl}
    # (d) distinct colours in pixel renders
    cols = []
    for sd in range(1, 41):
        im = render(Settings(seed=sd, style="pixel"))[0]
        cols.append(len(im.getcolors(65536)))
    X["pixel_distinct_colours_seeds_1_40"] = {"min": min(cols), "median": int(statistics.median(cols)), "max": max(cols)}
    # (e) Bayer matrix equals the recursive construction
    U = np.array([[0, 2], [3, 1]])
    U4 = np.block([[4 * U, 4 * U + 2], [4 * U + 3, 4 * U + 1]])
    X["bayer_matches_recursion"] = bool((np.round(noise.BAYER4 * 16 - 0.5).astype(int) == U4).all())
    # (f) same creature in every layout: figure stream is keyed only by the seed
    a = SUBJECTS["moth"](rng_for(9, "figure")).bbox()
    b = SUBJECTS["moth"](rng_for(9, "figure")).bbox()
    X["figure_stream_repeatable"] = a == b
    # (g) chord sagitta of the circle polygons
    import pulpsaint.geom as G
    X["circle_segments"] = {str(r): G._seg_count(r) for r in (2, 10, 20, 50, 100, 190, 300, 500)}
    X["circle_sagitta_units"] = {str(r): round(r * (1 - math.cos(math.pi / G._seg_count(r))), 4) for r in (10, 20, 50, 100, 300, 500)}
    OUT["extra"] = X

if "counts" in which:
    from pulpsaint import words, subjects, backgrounds
    from pulpsaint.text import PIXEL_FONT, PIXEL_FONT_3X5
    opt = {"styles": len(STYLES), "layouts": len(LAYOUTS), "subjects_random": len([n for n in subjects.subject_names() if n != "bingo"]),
           "palettes": len(palettes.PALETTES), "backgrounds": len(backgrounds.POSTER_BGS), "templates": len(compose.TEMPLATES),
           "fonts": len(compose.TITLE_FONTS), "finishes": len(compose.FINISHES)}
    prod = 1
    for v in opt.values():
        prod *= v
    OUT["counts"] = {**opt, "option_tuples_upper_bound": prod * 2 * 2,
                     "titles": len(words.SOLO) + len(words.ADJ) * len(words.NOUN), "bands": len(words.BAND_A) * len(words.BAND_B),
                     "venues": len(words.VENUES) * len(words.TOWNS), "dates": len(words.DAYS) * len(words.MONTHS) * 28,
                     "prices": 13, "solo": len(words.SOLO), "adj": len(words.ADJ), "noun": len(words.NOUN), "adj_noun": len(words.ADJ) * len(words.NOUN), "subjects_total": len(subjects.subject_names()), "inks": len(palettes.INK),
                     "pixel_glyphs_5x7": len(PIXEL_FONT), "pixel_glyphs_3x5": len(PIXEL_FONT_3X5)}
    import glob
    n = 0
    for f in glob.glob("pulpsaint/**/*.py", recursive=True):
        n += sum(1 for _ in open(f))
    OUT["counts"]["python_lines_in_package"] = n

# ---------------------------------------------------------------- monotonicity of balanced_wrap line count; tile seam
if "extra2" in which:
    rng = np.random.default_rng(777)
    vocab = ["SLUDGE", "HOLY", "FERAL", "MOLTEN", "BINGO", "MASS", "PARADE", "REVIVAL", "OH", "NO", "HEX", "TOLLROAD",
             "FUNERAL", "CHOIR", "A", "GHOSTFOLK", "THE", "RUSTY", "SPUR", "DRIVE-IN"]
    viol = tot = 0
    for _ in range(300):
        txt = " ".join(str(rng.choice(vocab)) for _ in range(int(rng.integers(2, 9))))
        prev = 0
        for z in np.linspace(20, 400, 77):
            n = len(text.balanced_wrap("bungee", txt, float(z), 880.0))
            tot += 1
            viol += n < prev
            prev = max(prev, n)
    X2 = {"balanced_wrap_monotone": {"strings": 300, "sizes_each": 77, "decreases_with_size": int(viol)}}
    seam = []
    for sd in range(1, 11):
        im = np.asarray(render(Settings(seed=sd, style="cartoon", layout="tile", width=400))[0]).astype(float)
        H_, W_ = im.shape[:2]
        rc = np.roll(im, W_ // 2, axis=1)       # original wrap-around column pair now sits in the middle
        rr = np.roll(im, H_ // 2, axis=0)
        sc_ = np.abs(np.diff(rc, axis=1)).mean(axis=(0, 2))
        sr_ = np.abs(np.diff(rr, axis=0)).mean(axis=(1, 2))
        ic, ir = W_ // 2 - 1, H_ // 2 - 1
        loc_c = np.mean([sc_[ic + d] for d in (-3, -2, -1, 1, 2, 3)])
        loc_r = np.mean([sr_[ir + d] for d in (-3, -2, -1, 1, 2, 3)])
        seam.append({"seed": sd, "col_ratio": round(float(sc_[ic] / max(loc_c, 1e-9)), 3), "row_ratio": round(float(sr_[ir] / max(loc_r, 1e-9)), 3)})
    X2["tile_seam_cartoon_400px"] = {"per_seed": seam, "max_ratio": max(max(r["col_ratio"], r["row_ratio"]) for r in seam), "mean_ratio": round(float(np.mean([[r["col_ratio"], r["row_ratio"]] for r in seam])), 3)}
    OUT.setdefault("extra2", {}).update(X2)

# ---------------------------------------------------------------- rasteriser banding in isolation (full-canvas rectangle)
if "rasterband" in which:
    BANDCODE = r"""
import sys, json, time
sys.path.insert(0, '.')
def status(key):
    for line in open('/proc/self/status'):
        if line.startswith(key + ':'):
            return int(line.split()[1]) / 1024
from pulpsaint import raster
from pulpsaint.geom import rect
B = int(sys.argv[2]); raster.BAND_CELLS = B if B else raster.BAND_CELLS
w = int(sys.argv[1]); h = w * 5 // 4
base = status('VmHWM')
t = time.perf_counter()
c = raster.rasterize(rect(0, 0, 1000, 1250), w, h, w / 1000, 4)
dt = time.perf_counter() - t
print(json.dumps({'width': w, 'band_cells': B or 'default 6e6', 'base_mb': round(base), 'peak_mb': round(status('VmHWM')), 'ms': round(dt * 1000), 'mean_cov': float(c.mean())}))
"""
    rows = []
    for w in (1200, 2000, 3000):
        for b in (0, 1_000_000_000):
            rows.append(json.loads(subprocess.check_output([sys.executable, "-c", BANDCODE, str(w), str(b)], text=True)))
    OUT["rasterband_full_canvas_rect"] = rows

_old = {}
if os.path.exists("docs/paper/measurements.json"):
    _old = json.load(open("docs/paper/measurements.json"))
_old.update(OUT)
OUT = _old
json.dump(OUT, open("docs/paper/measurements.json", "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
print("wrote docs/paper/measurements.json", sorted(OUT))
