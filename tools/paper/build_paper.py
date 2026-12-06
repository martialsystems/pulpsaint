"""Builds the Pulpsaint math paper from docs/paper/pulpsaint-math.src.html.

 - numbers sections, figures, tables, equations and algorithms, resolves [[sec:x]] style references
 - fills {{m:path|fmt}} placeholders from docs/paper/measurements.json (so quoted numbers are the measured ones)
 - typesets equations with KaTeX (node), renders palette and measurement tables
 - writes docs/paper/build/paper-print.html (for headless Chrome) and pulpsaint/static/paper/index.html (web)
Dev tool; needs node and a KaTeX install (KATEX_DIST or node_modules/katex/dist). Run from the repo root."""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.getcwd())
from pulpsaint import palettes

def _katex_dist():
    env = os.environ.get("KATEX_DIST")
    if env:
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(os.getcwd(), "node_modules", "katex", "dist"),
              os.path.join(os.path.dirname(here), "node_modules", "katex", "dist")):
        if os.path.isdir(p):
            return p
    return os.path.join("node_modules", "katex", "dist")



SRC = "docs/paper/pulpsaint-math.src.html"
M = json.load(open("docs/paper/measurements.json"))
KATEX = _katex_dist()
STATIC = "pulpsaint/static/paper"
BUILD = "docs/paper/build"
FONTS_KEEP = ["Main-Regular", "Main-Bold", "Main-Italic", "Main-BoldItalic", "Math-Italic", "Math-BoldItalic", "AMS-Regular",
              "Size1-Regular", "Size2-Regular", "Size3-Regular", "Size4-Regular", "Caligraphic-Regular", "Typewriter-Regular",
              "SansSerif-Regular"]


def getm(path):
    cur = M
    for part in path.split("."):
        if part == "len":
            cur = len(cur)
        else:
            cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def fmt_m(mo):
    path, _, spec = mo.group(1).partition("|")
    v = getm(path)
    return format(v, spec) if spec else str(v)


def _rss_row(style, width):
    return next(r for r in M["rss_by_width"] if r["style"] == style and r["width"] == int(width))


def fmt_c(mo):
    body, _, spec = mo.group(1).partition("|")
    name, *args = body.split(",")
    if name == "us_per_px":
        r = _rss_row(*args)
        v = r["ms"] * 1000 / (r["size"][0] * r["size"][1])
    elif name == "rss_slope":     # MB per megapixel between two widths
        a, b = _rss_row(args[0], args[1]), _rss_row(args[0], args[2])
        v = (b["peak_mb"] - a["peak_mb"]) / ((b["size"][0] * b["size"][1] - a["size"][0] * a["size"][1]) / 1e6)
    elif name == "sec":
        v = getm(args[0]) / 1000
    elif name == "mpx":
        r = _rss_row(*args)
        v = r["size"][0] * r["size"][1] / 1e6
    else:
        raise KeyError(name)
    return format(v, spec) if spec else str(v)


def esc(s):
    return html.escape(str(s), quote=False)


def table_timing():
    rows = M["timing_grid"]
    out = ['<table id="tab-timing"><caption>Median render time in milliseconds, seed 7, three repeats, width 1200 (the pixel style draws on a 64 to 96 px grid and upscales by an integer factor, so its output is 1152 px wide at the default grid width).</caption>'
           '<tr><th>layout</th><th class="n">print</th><th class="n">cartoon</th><th class="n">pixel</th><th>output size (print)</th></tr>']
    for layout in ("poster", "card", "sticker", "tile"):
        cells = [next(r for r in rows if r["style"] == st and r["layout"] == layout) for st in ("print", "cartoon", "pixel")]
        out.append(f'<tr><td>{layout}</td>' + "".join(f'<td class="n">{c["median_ms"]:,.0f}</td>' for c in cells) +
                   f'<td>{cells[0]["size"][0]} × {cells[0]["size"][1]}</td></tr>')
    out.append("</table>")
    return "".join(out)


def table_defaults():
    d = M["timing_default_seeds_1_30"]
    out = ['<table id="tab-defaults"><caption>Render time at width 1200 for the unpinned default pick of seeds 1 to 30, grouped by the style each seed resolved to.</caption>'
           '<tr><th>style</th><th class="n">seeds</th><th class="n">median (ms)</th><th class="n">min (ms)</th><th class="n">max (ms)</th></tr>']
    for st in ("print", "cartoon", "pixel"):
        if st in d:
            r = d[st]
            out.append(f'<tr><td>{st}</td><td class="n">{r["n"]}</td><td class="n">{r["median_ms"]:,.0f}</td><td class="n">{r["min_ms"]:,.0f}</td><td class="n">{r["max_ms"]:,.0f}</td></tr>')
    out.append("</table>")
    return "".join(out)


def table_rss():
    out = ['<table id="tab-rss"><caption>Peak resident set size and wall time for one poster render in a fresh Python process (seed 7). The baseline after importing the package and fonts is subtracted nowhere; it is listed so the growth can be read off.</caption>'
           '<tr><th>style</th><th class="n">width (px)</th><th class="n">baseline RSS (MB)</th><th class="n">peak RSS (MB)</th><th class="n">time (ms)</th></tr>']
    for r in M["rss_by_width"]:
        out.append(f'<tr><td>{r["style"]}</td><td class="n">{r["width"]}</td><td class="n">{r["base_mb"]}</td><td class="n">{r["peak_mb"]}</td><td class="n">{r["ms"]:,}</td></tr>')
    out.append("</table>")
    return "".join(out)


def table_band():
    out = ['<table id="tab-band"><caption>Effect of the rasteriser band size (BAND_CELLS) on a 2000 px print poster, fresh process each.</caption>'
           '<tr><th>BAND_CELLS</th><th class="n">peak RSS (MB)</th><th class="n">time (ms)</th></tr>']
    for r in M["rss_band_cells_print_2000"]:
        out.append(f'<tr><td>{esc(r["band_cells"])}</td><td class="n">{r["peak_mb"]}</td><td class="n">{r["ms"]:,}</td></tr>')
    out.append("</table>")
    return "".join(out)


def table_rasterband():
    out = ['<table id="tab-rasterband"><caption>Peak resident memory of one <code>rasterize</code> call on a rectangle that covers a whole canvas of the given width (4:5 aspect, 4 × 4 supersampling), in a fresh process, with the default band size and with a single band.</caption>'
           '<tr><th class="n">width (px)</th><th>BAND_CELLS</th><th class="n">peak RSS (MB)</th><th class="n">time (ms)</th></tr>']
    for r in M["rasterband_full_canvas_rect"]:
        bc = "default (6 000 000)" if str(r["band_cells"]).startswith("default") else "one band (10<sup>9</sup>)"
        out.append(f'<tr><td class="n">{r["width"]}</td><td>{bc}</td><td class="n">{r["peak_mb"]}</td><td class="n">{r["ms"]:,}</td></tr>')
    out.append("</table>")
    return "".join(out)


def table_raster():
    out = ['<table id="tab-raster"><caption>Area error of the rasteriser on a disc of radius 40 drawn as an n-gon, over ten sub-pixel offsets. The first error column compares with the polygon&rsquo;s own area (the sampling error alone); the second compares with the true disc, so it also contains the polygon error.</caption>'
           '<tr><th class="n">ss</th><th class="n">samples per pixel</th><th class="n">max |error| vs polygon</th><th class="n">max |error| vs disc</th><th class="n">time (ms)</th></tr>']
    for r in M["raster_circle_r40"]:
        out.append(f'<tr><td class="n">{r["ss"]}</td><td class="n">{r["ss"] ** 2}</td><td class="n">{100 * r["max_abs_rel_err_vs_polygon"]:.3f}%</td>'
                   f'<td class="n">{100 * r["max_abs_rel_err_vs_disc"]:.3f}%</td><td class="n">{r["ms"]}</td></tr>')
    out.append("</table>")
    return "".join(out)


def table_noise():
    out = ['<table id="tab-noise"><caption>Statistics of <code>vnoise</code> on a 256 × 256 field with scale 48, averaged over 20 seeds. The output is min-max normalised, so the mean and spread describe the shape of the distribution, not an amplitude.</caption>'
           '<tr><th class="n">octaves</th><th class="n">mean</th><th class="n">std</th><th class="n">mean |∂f/∂x| per pixel</th></tr>']
    for r in M["vnoise_stats_256_scale48"]:
        out.append(f'<tr><td class="n">{r["octaves"]}</td><td class="n">{r["mean"]:.3f}</td><td class="n">{r["std"]:.3f}</td><td class="n">{r["mean_abs_x_gradient"]:.4f}</td></tr>')
    out.append("</table>")
    return "".join(out)


def table_dist():
    d = M["seeding_distribution"]
    rows = [("style", "print", .5), ("style", "cartoon", .25), ("style", "pixel", .25), ("layout", "poster", .5), ("layout", "card", .17),
            ("layout", "sticker", .2), ("layout", "tile", .13)]
    out = [f'<table id="tab-dist"><caption>Nominal probabilities in <code>resolve</code> against the observed frequencies over seeds 1 to {d["n"]:,} (nothing pinned). With n = {d["n"]:,} the standard error of a share p is √(p(1−p)/n) ≤ {100 * (0.25 / d["n"]) ** 0.5:.2f} percentage points.</caption>'
           '<tr><th>option</th><th>value</th><th class="n">nominal</th><th class="n">observed</th></tr>']
    for k, v, p in rows:
        out.append(f'<tr><td>{k}</td><td>{v}</td><td class="n">{p:.2f}</td><td class="n">{d[k][v]:.4f}</td></tr>')
    f = d["finish_among_light_print"]
    out.append(f'<tr><td>finish (print, light paper)</td><td>riso</td><td class="n">0.75</td><td class="n">{f["riso"]:.4f}</td></tr>')
    out.append(f'<tr><td>dither</td><td>true</td><td class="n">0.70</td><td class="n">{d["dither_true"]:.4f}</td></tr>')
    out.append(f'<tr><td>keyline</td><td>true</td><td class="n">0.60</td><td class="n">{d["keyline_true"]:.4f}</td></tr>')
    out.append("</table>")
    return "".join(out)


def table_palettes():
    def sw(c):
        return f'<span class="sw" style="background:rgb({c[0]},{c[1]},{c[2]})"></span>'
    out = ['<table id="tab-palettes"><caption>The ten ink sets. Each palette is a paper colour, a key (darkest ink) and four inks, as RGB triples; L is <code>lum(key)</code>, the weighted sum of Eq. [[eq:lum]] on the 0 to 255 scale.</caption>'
           '<tr><th>name</th><th>paper</th><th>key</th><th>ink0 … ink3</th><th class="n">L(key)</th><th>dark paper</th></tr>']
    for p in palettes.PALETTES.values():
        out.append(f'<tr><td>{p.name}</td><td>{sw(p.paper)}{p.paper}</td><td>{sw(p.key)}{p.key}</td><td>{"".join(sw(c) for c in p.inks)}</td>'
                   f'<td class="n">{palettes.lum(p.key):.1f}</td><td>{"yes" if p.dark_paper else "no"}</td></tr>')
    out.append("</table>")
    return "".join(out)


def table_wrapms():
    out = ['<table id="tab-wrapms"><caption>Time of <code>balanced_wrap</code> for strings of 4 to 32 atoms (words), Bungee at size 100, width 900, mean of 5 calls.</caption>'
           '<tr><th class="n">atoms</th><th class="n">time (ms)</th></tr>']
    for r in M["balanced_wrap_ms"]:
        out.append(f'<tr><td class="n">{r["atoms"]}</td><td class="n">{r["ms"]:.2f}</td></tr>')
    out.append("</table>")
    return "".join(out)


TABLES = {"rasterband": table_rasterband, "wrapms": table_wrapms, "timing": table_timing, "defaults": table_defaults, "rss": table_rss, "band": table_band, "raster": table_raster,
          "noise": table_noise, "dist": table_dist, "palettes": table_palettes}


def build(output_mode, web):
    s = open(SRC, encoding="utf-8").read()
    s = re.sub(r"\{\{m:([^}]+)\}\}", fmt_m, s)
    s = re.sub(r"\{\{c:([^}]+)\}\}", fmt_c, s)
    s = re.sub(r"\[\[table:(\w+)\]\]", lambda m: TABLES[m.group(1)](), s)

    # references: pull definitions, order by first citation
    defs = dict(re.findall(r'<li id="ref-([\w-]+)">(.*?)</li>', s, re.S))
    s = re.sub(r'<ol class="refs-src">.*?</ol>', "", s, flags=re.S)
    cites = []
    for mo in re.finditer(r"\[\[cite:([\w,-]+)\]\]", s):
        for k in mo.group(1).split(","):
            if k not in cites:
                cites.append(k)
    missing = [k for k in cites if k not in defs]
    unused = [k for k in defs if k not in cites]
    if missing or unused:
        raise SystemExit(f"references: missing {missing}, unused {unused}")
    num = {k: i + 1 for i, k in enumerate(cites)}
    s = re.sub(r"\[\[cite:([\w,-]+)\]\]", lambda m: "[" + ", ".join(f'<a href="#ref-{k}">{num[k]}</a>' for k in m.group(1).split(",")) + "]", s)
    reflist = '<ol class="refs">' + "".join(f'<li id="ref-{k}">{defs[k]}</li>' for k in cites) + "</ol>"
    s = s.replace("[[refs]]", reflist)

    # section numbering and TOC
    toc, sec_no, c2, c3 = [], {}, 0, 0

    def head(mo):
        nonlocal c2, c3
        tag, ident, body = mo.group(1), mo.group(2), mo.group(3)
        if tag == "h2":
            c2 += 1; c3 = 0; n = str(c2)
        else:
            c3 += 1; n = f"{c2}.{c3}"
        sec_no[ident] = n
        toc.append((tag, ident, n, re.sub(r"<[^>]+>", "", body)))
        return f'<{tag} id="{ident}"><span class="num">{n}</span>{body}</{tag}>'
    s = re.sub(r'<(h[23]) id="(sec-[\w-]+)">(.*?)</\1>', head, s)
    tocs = '<nav class="toc"><ol>' + "".join(
        f'<li class="{"l3" if t == "h3" else "l2"}"><a href="#{i}">{n}&ensp;{esc(txt)}</a></li>' for t, i, n, txt in toc) + "</ol></nav>"
    s = s.replace("[[toc]]", tocs)

    # figures, tables, algorithms
    counters = {"fig": 0, "tab": 0, "alg": 0, "eq": 0}
    numbers = {}

    def numbered(kind, ident):
        counters[kind] += 1
        numbers[ident] = counters[kind]
        return counters[kind]
    s = re.sub(r'<figure id="(fig-[\w-]+)">(.*?)<figcaption>',
               lambda m: f'<figure id="{m.group(1)}">{m.group(2)}<figcaption><b>Figure {numbered("fig", m.group(1))}.</b> ', s, flags=re.S)
    s = re.sub(r'<table id="(tab-[\w-]+)">\s*<caption>',
               lambda m: f'<table id="{m.group(1)}"><caption>Table {numbered("tab", m.group(1))}. ', s)
    s = re.sub(r'<div class="algo" id="(alg-[\w-]+)">\s*<div class="algo-title">',
               lambda m: f'<div class="algo" id="{m.group(1)}"><div class="algo-title">Algorithm {numbered("alg", m.group(1))}. ', s)

    # equations (assign numbers first so tags and references agree)
    eqs = re.findall(r'<div class="eq" id="(eq-[\w-]+)">', s)
    for e in eqs:
        numbered("eq", e)

    # math jobs
    jobs = []

    def job(tex, display):
        jobs.append({"tex": html.unescape(tex.strip()), "display": display})
        return f"@@MATH{len(jobs) - 1}@@"
    s = re.sub(r'<div class="eq" id="(eq-[\w-]+)">\s*\$\$(.*?)\$\$\s*</div>',
               lambda m: f'<div class="eq" id="{m.group(1)}"><div class="body">{job(m.group(2), True)}</div><div class="no">({numbers[m.group(1)]})</div></div>',
               s, flags=re.S)
    s = re.sub(r"\\\((.*?)\\\)", lambda m: job(m.group(1), False), s, flags=re.S)

    # cross references
    def xref(mo):
        kind, ident = mo.group(1), mo.group(2)
        if kind == "sec":
            return f'<a href="#sec-{ident}">{sec_no["sec-" + ident]}</a>'
        full = f"{kind}-{ident}"
        n = numbers[full]
        return {"fig": f'<a href="#{full}">Figure {n}</a>', "tab": f'<a href="#{full}">Table {n}</a>',
                "alg": f'<a href="#{full}">Algorithm {n}</a>', "eq": f'<a href="#{full}">({n})</a>'}[kind]
    s = re.sub(r"\[\[(sec|fig|tab|alg|eq):([\w-]+)\]\]", xref, s)

    with tempfile.TemporaryDirectory() as td:
        jin, jout = f"{td}/in.json", f"{td}/out.json"
        json.dump(jobs, open(jin, "w"))
        subprocess.run(["node", "tools/paper/render_math.mjs", jin, jout, output_mode], check=True)
        rendered = json.load(open(jout))
    s = re.sub(r"@@MATH(\d+)@@", lambda m: rendered[int(m.group(1))], s)

    assert "[[" not in s and "{{" not in s and "@@MATH" not in s, re.findall(r"\[\[[^\]]*\]\]|\{\{[^}]*\}\}", s)[:5]
    if web:
        s = s.replace("<!--WEBNOTE-->", '<div class="webnote">Web version of the paper. The PDF is the same text with the same figures: '
                                         '<a href="/math/pulpsaint-math.pdf">pulpsaint-math.pdf</a>.</div>')
        s = s.replace('src="figs/', 'src="/math/figs/')
        head_links = ('<link rel="stylesheet" href="/math/katex.min.css"><link rel="stylesheet" href="/math/paper.css">')
    else:
        s = s.replace("<!--WEBNOTE-->", "")
        head_links = (f'<link rel="stylesheet" href="file://{KATEX}/katex.min.css"><link rel="stylesheet" href="file://{os.getcwd()}/docs/paper/paper.css">')
    s = s.replace("<!--HEADLINKS-->", head_links)
    return s


def main():
    os.makedirs(BUILD, exist_ok=True)
    os.makedirs(f"{STATIC}/fonts", exist_ok=True)
    os.makedirs(f"{STATIC}/figs", exist_ok=True)
    # print build (figures by absolute path on disk so Chrome can load them)
    pr = build("html", False)
    pr = pr.replace('src="figs/', f'src="file://{os.getcwd()}/docs/paper/figs/')
    open(f"{BUILD}/paper-print.html", "w", encoding="utf-8").write(pr)
    web = build("htmlAndMathml", True)
    open(f"{STATIC}/index.html", "w", encoding="utf-8").write(web)
    # assets for the web version
    shutil.copy("docs/paper/paper.css", f"{STATIC}/paper.css")
    css = open(f"{KATEX}/katex.min.css", encoding="utf-8").read()
    css = re.sub(r"url\(fonts/[^)]+\.woff2\) format\(\"woff2\"\)", lambda m: "@@" + m.group(0) + "@@", css)
    css = re.sub(r",url\(fonts/[^)]+\.(woff|ttf)\) format\(\"(woff|truetype)\"\)", "", css)
    css = css.replace("@@", "")
    # drop @font-face blocks for fonts not kept
    def keep(mo):
        return mo.group(0) if any(f"KaTeX_{k}.woff2" in mo.group(0) for k in FONTS_KEEP) else ""
    css = re.sub(r"@font-face\{[^}]*\}", keep, css)
    css = css.replace("url(fonts/", "url(/math/fonts/")
    open(f"{STATIC}/katex.min.css", "w", encoding="utf-8").write(css)
    for k in FONTS_KEEP:
        shutil.copy(f"{KATEX}/fonts/KaTeX_{k}.woff2", f"{STATIC}/fonts/KaTeX_{k}.woff2")
    for f in os.listdir("docs/paper/figs"):
        shutil.copy(f"docs/paper/figs/{f}", f"{STATIC}/figs/{f}")
    print("built", f"{BUILD}/paper-print.html", f"{STATIC}/index.html")


if __name__ == "__main__":
    main()
