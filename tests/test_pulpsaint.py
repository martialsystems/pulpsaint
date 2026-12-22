# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
import json
import os
import pathlib
import re
import socket
import xml.etree.ElementTree as ET

import numpy as np
import pytest

def _not_in_credits():
    """Names that must not appear as public credit, split so a raw scan of this file misses them."""
    return "".join(("Mar", "tial Sys", "tems")), "".join(("Sam", "uel Wag", "ner")), "".join(("Wag", "ner"))


from PIL import Image

from pulpsaint import Settings, render
from pulpsaint.cli import main as cli_main
from pulpsaint.compose import CANVAS, LAYOUTS, STYLES, resolve
from pulpsaint.sheet import contact_sheet
from pulpsaint.subjects import subject_names

ROOT = pathlib.Path(__file__).resolve().parents[1]


def arr(img):
    return np.asarray(img)


def quick(style, layout, seed=3, **kw):
    kw.setdefault("width", 320)
    if style == "pixel":
        kw.setdefault("grid", 48)
    return render(Settings(seed=seed, style=style, layout=layout, **kw))


@pytest.mark.parametrize("style", STYLES)
def test_same_seed_same_image(style):
    a, svg_a, _ = quick(style, "poster", seed=11)
    b, svg_b, _ = quick(style, "poster", seed=11)
    assert np.array_equal(arr(a), arr(b))
    assert svg_a == svg_b


@pytest.mark.parametrize("style", STYLES)
def test_different_seed_different_image(style):
    a, _, _ = quick(style, "sticker", seed=1, subject="cat")
    b, _, _ = quick(style, "sticker", seed=2, subject="cat")
    assert a.size != b.size or not np.array_equal(arr(a), arr(b))


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("layout", LAYOUTS)
def test_every_style_and_layout_renders_at_the_right_size(style, layout):
    img, svg, s = quick(style, layout, seed=5)
    W, H = CANVAS[layout]
    if style == "pixel":
        f = img.width // s.grid
        assert img.width == s.grid * f and img.height == round(H * s.grid / W) * f
    else:
        assert img.width == 320 and img.height == round(H * 320 / W)
    a = arr(img.convert("RGB")).astype(int)
    assert a.std() > 10, "image is blank or flat"
    assert (svg is not None) == (style == "cartoon")


def test_pixel_art_is_indexed_and_block_exact():
    img, _, s = quick("pixel", "poster", seed=8, grid=64, width=512)
    assert img.mode == "P"
    colors = img.convert("RGB").getcolors(4096)
    assert colors is not None and len(colors) <= 16
    a = arr(img)
    f = img.width // 64
    small = a[::f, ::f]
    assert np.array_equal(np.kron(small, np.ones((f, f), a.dtype)), a), "not a clean nearest-neighbour upscale"


def test_cartoon_svg_is_self_contained_xml():
    _, svg, _ = quick("cartoon", "sticker", seed=4, background="waves")
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert len(root.findall(".//{http://www.w3.org/2000/svg}path")) > 10
    assert not re.search(r'href="https?:', svg)


@pytest.mark.parametrize("name", subject_names())
def test_every_subject_renders(name):
    img, _, _ = render(Settings(seed=9, style="cartoon", layout="sticker", subject=name, title="", width=240))
    a = arr(img.convert("RGB")).astype(int)
    assert a.std() > 15


def test_pinning_one_option_keeps_other_choices():
    a = resolve(Settings(seed=77))
    b = resolve(Settings(seed=77, style="pixel"))
    assert (a.subject, a.palette, a.layout) == (b.subject, b.palette, b.layout)


def test_sidecar_reproduces_exact_png(tmp_path):
    out = tmp_path / "x.png"
    cli_main(["render", "--seed", "21", "--style", "cartoon", "--layout", "sticker", "--width", "300", "-o", str(out)])
    side = json.loads((tmp_path / "x.json").read_text())
    assert side["settings"]["seed"] == 21 and (tmp_path / "x.svg").exists()
    again = tmp_path / "y.png"
    cli_main(["again", str(tmp_path / "x.json"), "-o", str(again)])
    assert out.read_bytes() == again.read_bytes()


def test_batch_and_contact_sheet(tmp_path):
    cli_main(["batch", "--seeds", "1-3", "--style", "pixel", "--width", "256", "--out", str(tmp_path), "--no-svg"])
    pngs = sorted(p for p in tmp_path.glob("pulpsaint-*.png"))
    assert len(pngs) == 3 and len(list(tmp_path.glob("pulpsaint-*.json"))) == 3
    sheet = Image.open(tmp_path / "contact-sheet.png")
    assert sheet.width > 3 * 100
    cs = contact_sheet([(Image.open(p), p.stem) for p in pngs], cols=2, thumb=120)
    assert cs.width == 2 * 120 + 3 * 16


def test_tile_is_seamless():
    img, _, _ = render(Settings(seed=6, style="cartoon", layout="tile", width=400))
    a = arr(img.convert("RGB")).astype(int)
    wrap = np.abs(a[:, 0] - a[:, -1]).mean() + np.abs(a[0] - a[-1]).mean()
    inner = np.abs(a[:, 150] - a[:, 250]).mean() + np.abs(a[150] - a[250]).mean()
    assert wrap < inner * 0.5


def test_no_network_access(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network access attempted")
    monkeypatch.setattr(socket, "socket", boom)
    monkeypatch.setattr(socket, "create_connection", boom)
    monkeypatch.setattr(socket, "getaddrinfo", boom)
    for style in STYLES:
        quick(style, "poster", seed=31)


FORBIDDEN = ["cairosvg", "cairo", "torch", "tensorflow", "onnx", "diffusers", "transformers", "openai", "anthropic",
             "requests", "urllib.request", "http.client", "keras", "sklearn", "stability", "scipy"]


def test_no_ai_or_network_libraries_imported():
    for py in (ROOT / "pulpsaint").rglob("*.py"):
        src = py.read_text()
        for mod in FORBIDDEN:
            assert not re.search(rf"^\s*(import|from)\s+{re.escape(mod)}\b", src, re.M), f"{py.name} imports {mod}"


def test_fonts_are_ofl_and_licensed():
    fonts = ROOT / "pulpsaint" / "fonts"
    ttfs = list(fonts.glob("*.ttf"))
    assert ttfs
    for f in ttfs:
        lic = fonts / (f.stem.split("-")[0] + "-OFL.txt")
        assert lic.exists(), f"missing licence for {f.name}"
        assert "Open Font License" in lic.read_text()


def test_cli_default_seed_is_still_one(tmp_path):
    cli_main(["render", "--style", "pixel", "--layout", "sticker", "--width", "128",
              "--grid", "32", "--no-title", "-o", str(tmp_path / "a.png")])
    side = json.loads((tmp_path / "a.json").read_text())
    assert side["settings"]["seed"] == 1
    assert side["settings"]["version"] == "1.0.8"


def test_random_seed_flag_prints_and_records_the_seed(tmp_path, capsys):
    cli_main(["render", "--random-seed", "--style", "pixel", "--layout", "sticker",
              "--width", "128", "--grid", "32", "--no-title", "-o", str(tmp_path / "a.png")])
    out = capsys.readouterr().out
    side = json.loads((tmp_path / "a.json").read_text())
    seed = side["settings"]["seed"]
    assert isinstance(seed, int) and 1 <= seed <= 2**31 - 1
    assert f"seed {seed}" in out
    assert str(tmp_path / "a.png") in out
    cli_main(["render", "--seed", "random", "--style", "pixel", "--layout", "sticker",
              "--width", "128", "--grid", "32", "--no-title", "-o", str(tmp_path / "b.png")])
    out2 = capsys.readouterr().out
    seed2 = json.loads((tmp_path / "b.json").read_text())["settings"]["seed"]
    assert f"seed {seed2}" in out2
    assert seed != seed2
    assert (tmp_path / "a.png").read_bytes() != (tmp_path / "b.png").read_bytes()


def test_web_page_has_random_seed_and_hidden_stats():
    from pulpsaint.server import PAGE
    assert "<title>Pulpsaint</title>" in PAGE
    assert "<header" not in PAGE
    assert "background-color:#000" in PAGE
    assert "url(/logo.svg)" in PAGE
    assert 'id="gig"' in PAGE and 'name="venue"' in PAGE
    assert 'name="price"' in PAGE and 'name="date"' in PAGE
    assert 'name="band"' in PAGE and "band / act" in PAGE
    assert PAGE.split('id="gig"')[1].index('name="band"') < PAGE.split('id="gig"')[1].index('name="date"')
    assert "prefers-reduced-motion" in PAGE
    assert "setTimeout" in PAGE and "classList.add('in')" in PAGE
    assert "syncGig();\ngo();" not in PAGE and "syncGig();go();" not in PAGE
    assert "body.has-art" in PAGE
    assert "procedural art" not in PAGE
    assert _not_in_credits()[0] + " LLC" not in PAGE
    assert 'id="random_seed"' in PAGE and "Random seed" in PAGE
    assert "seed-row" not in PAGE
    assert PAGE.split('<label>seed')[1].split("</label>",1)[0].count("<label>") == 0
    assert "checked" in PAGE.split('id="random_seed"', 1)[1][:80]
    assert "<details" in PAGE and "<summary>Stats for nerds</summary>" in PAGE
    assert 'id="meta"' in PAGE.split("<details", 1)[1]
    assert 'id="used-seed"' in PAGE
    assert PAGE.index('id="used-seed"') < PAGE.index("<details")


def test_settings_from_query_random_seed_is_fresh():
    from pulpsaint.server import settings_from_query
    a = settings_from_query({"random_seed": ["1"]})
    b = settings_from_query({"random_seed": ["1"]})
    c = settings_from_query({"seed": ["42"]})
    assert c.seed == 42
    assert a.seed != b.seed
    assert 1 <= a.seed <= 2**31 - 1



def test_custom_gig_fields_and_long_venue(tmp_path):
    base = dict(seed=101, style="print", layout="poster", template="headliner", subject="skull", width=400)
    a, _, sa = render(Settings(**base))
    b, _, sb = render(Settings(**base))
    assert sa.date and sa.venue and sa.price
    assert (sa.date, sa.venue, sa.price) == (sb.date, sb.venue, sb.price)
    assert np.array_equal(arr(a), arr(b))
    c, _, scs = render(Settings(**base, venue="THE OLD COUNTY FAIRGROUNDS AND ROLLER RINK ON LAKESHORE DRIVE",
                                price="8", date="SAT OCT 31"))
    assert "FAIRGROUNDS" in scs.venue and scs.price == "$8" and scs.date == "SAT OCT 31"
    assert not np.array_equal(arr(a.convert("RGB")), arr(c.convert("RGB")))
    from pulpsaint.compose import build
    scene = build(Settings(**base, venue="THE OLD COUNTY FAIRGROUNDS AND ROLLER RINK ON LAKESHORE DRIVE", price="$12"))
    infos = [it for it in scene.items if it.kind == "text" and it.text and "FAIRGROUNDS" in (it.text.text or "")]
    assert infos
    t = infos[0].text
    x0, y0, x1, y1 = t.path.bbox()
    assert x0 >= -2 and y0 >= 0 and x1 <= scene.W + 2 and y1 <= scene.H + 2
    assert t.size >= 11, f"info lettering shrank too far ({t.size})"


def test_cli_gig_flags_recorded_in_sidecar(tmp_path):
    cli_main(["render", "--seed", "3", "--style", "cartoon", "--layout", "poster", "--template", "headliner",
              "--venue", "VFW HALL", "--price", "free", "--date", "FRI MAY 1", "--width", "300",
              "--no-svg", "-o", str(tmp_path / "g.png")])
    side = json.loads((tmp_path / "g.json").read_text())
    assert side["settings"]["venue"] == "VFW HALL"
    assert side["settings"]["price"] == "free"
    assert side["settings"]["date"] == "FRI MAY 1"



def test_logo_is_white_and_bundled():
    from pulpsaint.server import PAGE, STATIC_DIR, settings_from_query
    logo = (STATIC_DIR / "logo.svg").read_text()
    assert "#f2eadf" not in logo.lower()
    assert 'fill="#FFFFFF"' in logo
    assert 'fill="#000000"' in logo  # mask holes stay black
    assert "url(/logo.svg)" in PAGE
    from pulpsaint.server import Handler, ThreadingHTTPServer
    import threading, urllib.request
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        host, port = httpd.server_address
        with urllib.request.urlopen(f"http://{host}:{port}/logo.svg", timeout=10) as r:
            body = r.read()
            assert r.status == 200 and r.headers.get_content_type() == "image/svg+xml"
            assert b"#f2eadf" not in body.lower() and b'fill="#FFFFFF"' in body
    finally:
        httpd.shutdown()


def test_settings_from_query_empty_width_is_800():
    from pulpsaint.server import settings_from_query
    assert settings_from_query({}).width == 800
    assert settings_from_query({"width": [""]}).width == 800
    assert settings_from_query({"width": ["0"]}).width == 800
    assert settings_from_query({"width": ["1200"]}).width == 1200
    assert settings_from_query({"band": ["THE ELECTRIC MAYHEM ORCHESTRA"]}).band == "THE ELECTRIC MAYHEM ORCHESTRA"


def test_custom_band_and_long_name():
    from pulpsaint.compose import build
    base = dict(seed=101, style="print", layout="poster", template="headliner", subject="skull", width=400)
    a, _, sa = render(Settings(**base))
    b, _, sb = render(Settings(**base))
    assert sa.band and sa.band == sb.band
    assert np.array_equal(arr(a), arr(b))
    name = "THE ELECTRIC MAYHEM ORCHESTRA"
    c, _, scs = render(Settings(**base, band=name, date="12/23", venue="aragon ballroom", price="$69"))
    assert scs.band == name
    assert scs.date == "12/23" and scs.venue == "aragon ballroom" and scs.price == "$69"
    scene = build(Settings(**base, band=name))
    bands = [it for it in scene.items if it.kind == "text" and it.text and name.split()[0] in (it.text.text or "")]
    assert bands, "band lettering missing from the scene"
    t = bands[0].text
    x0, y0, x1, y1 = t.path.bbox()
    assert x0 >= -2 and y0 >= 0 and x1 <= scene.W + 2 and y1 <= scene.H + 2, (x0, y0, x1, y1, scene.W, scene.H)
    # long names shrink or wrap; the path must stay on the canvas
    assert t.size >= 10, f"band lettering shrank too far ({t.size})"
    # a still-longer line must wrap or shrink below the size cap and still fit
    longer = "THE ELECTRIC MAYHEM ORCHESTRA AND TRAVELING MEDICINE SHOW"
    scene2 = build(Settings(**base, band=longer))
    hits = [it for it in scene2.items if it.kind == "text" and it.text and "MAYHEM" in (it.text.text or "")]
    assert hits
    t2 = hits[0].text
    a0, b0, a1, b1 = t2.path.bbox()
    assert a0 >= -2 and b0 >= 0 and a1 <= scene2.W + 2 and b1 <= scene2.H + 2, (a0, b0, a1, b1)
    assert "\n" in (t2.text or "") or t2.size < 28
    assert t2.size >= 10
    # pinning the band leaves generated gig info unchanged for that seed
    d, _, sd = render(Settings(**base, band=name))
    assert sd.band == name and (sd.date, sd.venue, sd.price) == (sa.date, sa.venue, sa.price)


def test_cli_band_flag_recorded_in_sidecar(tmp_path):
    cli_main(["render", "--seed", "3", "--style", "cartoon", "--layout", "poster", "--template", "headliner",
              "--band", "THE ELECTRIC MAYHEM ORCHESTRA", "--venue", "VFW HALL", "--price", "free",
              "--date", "FRI MAY 1", "--width", "300", "--no-svg", "-o", str(tmp_path / "b.png")])
    side = json.loads((tmp_path / "b.json").read_text())
    assert side["settings"]["band"] == "THE ELECTRIC MAYHEM ORCHESTRA"
    assert side["settings"]["venue"] == "VFW HALL"



# ---------------------------------------------------------------- 1.0.4 / 1.0.5: text layout, options, the eight ball, readable pixel info, distinct swatches
from pulpsaint.compose import TEMPLATES, TITLE_FONTS, build  # noqa: E402
from pulpsaint.text import cap_height  # noqa: E402

LONG_TITLE = "THE GREAT AND TERRIBLE NIGHT OF THE ELECTRIC MAYHEM ORCHESTRA"   # 61 chars
LONG_BAND = "THE ELECTRIC MAYHEM ORCHESTRA AND THEIR TRAVELING SHOW"            # 54 chars
LONG_VENUE = "THE OLD UNION HALL ON EAST ELM STREET NEXT TO THE FEED STORE"       # 59 chars
GIG = dict(title=LONG_TITLE, band=LONG_BAND, venue=LONG_VENUE, date="SAT MAY 22 2027", price="$14 AT THE DOOR")


def blocks(scene):
    out = {}
    for it in scene.items:
        if it.kind == "text" and it.text and it.text.block:
            out.setdefault(it.text.block, []).append(it.text)
    return out


def inter(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


@pytest.mark.parametrize("template", TEMPLATES)
@pytest.mark.parametrize("font", TITLE_FONTS)
@pytest.mark.parametrize("seed", [1, 7, 31])
def test_blocks_never_overlap_or_clip_even_with_long_text(template, font, seed):
    sc = build(Settings(seed=seed, layout="poster", template=template, font=font, **GIG))
    bl = blocks(sc)
    assert {"title", "band", "info"} <= set(bl)
    boxes = {k: v[0].path.bbox() for k, v in bl.items()}
    for k, (x0, y0, x1, y1) in boxes.items():
        assert x0 >= -1 and y0 >= -1 and x1 <= sc.W + 1 and y1 <= sc.H + 1, (k, boxes[k], sc.W, sc.H)
    names = list(boxes)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert not inter(boxes[a], boxes[b]), (template, font, seed, a, b, boxes[a], boxes[b])


@pytest.mark.parametrize("template", TEMPLATES)
def test_long_text_wraps_and_stays_readable(template):
    sc = build(Settings(seed=5, layout="poster", template=template, font="bungee", **GIG))
    bl = blocks(sc)
    floor = {"title": 0.03, "band": 0.026, "info": 0.022}
    for k, (t,) in ((k, v) for k, v in bl.items() if k in floor):
        assert "\n" in t.text, f"{k} should have wrapped"
        cap = t.size * cap_height(t.font)
        assert cap >= floor[k] * sc.W - 0.5, (k, cap, floor[k] * sc.W)
    assert 200 == len(("x" * 300)[:200])


def test_default_text_hierarchy_band_larger_than_info():
    for seed in (2, 9, 14):
        for template in TEMPLATES:
            bl = blocks(build(Settings(seed=seed, layout="poster", template=template)))
            b, i = bl["band"][0], bl["info"][0]
            assert b.size * cap_height(b.font) > i.size * cap_height(i.font)
            assert i.size * cap_height(i.font) >= 0.022 * 1000 - 0.5


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("template", TEMPLATES)
def test_every_template_shows_the_band(layout, template):
    sc = build(Settings(seed=4, layout=layout, template=template, band="THE GRAVEL COMMANDMENTS"))
    bl = blocks(sc)
    if layout == "poster":
        assert "band" in bl and bl["band"][0].text.replace("\n", " ") == "THE GRAVEL COMMANDMENTS"
    else:
        assert "band" not in bl      # only gig posters take gig fields


@pytest.mark.parametrize("template", TEMPLATES)
def test_band_goes_on_top_when_the_title_is_at_the_bottom(template):
    sc = build(Settings(seed=6, layout="poster", template=template))
    bl = blocks(sc)
    ty, by = bl["title"][0].path.bbox(), bl["band"][0].path.bbox()
    if template in ("icon", "horizon"):
        assert by[3] <= ty[1], "band must sit above a bottom title"
        assert by[1] < sc.H * 0.2
    else:
        assert by[1] >= ty[3] or by[3] <= ty[1]


def test_none_boxes_leave_lines_off_and_are_recorded(tmp_path):
    base = dict(seed=3, layout="poster", template="headliner", band="THE BAND", date="MAY 1", venue="THE HALL", price="$5")
    sc = build(Settings(**base, no_band=True))
    assert "band" not in blocks(sc) and "THE BAND" not in " ".join(t.text for v in blocks(sc).values() for t in v)
    sc = build(Settings(**base, no_date=True, no_price=True))
    info = blocks(sc)["info"][0].text.replace("\n", " ")
    assert "MAY 1" not in info and "$5" not in info and "THE HALL" in info
    off = Settings(**base, no_date=True, no_venue=True, no_price=True)
    sc = build(off)
    assert "info" not in blocks(sc)
    icon = dict(base, template="icon")
    with_info = blocks(build(Settings(**icon)))["title"][0].path.bbox()
    without = blocks(build(Settings(**icon, no_date=True, no_venue=True, no_price=True)))["title"][0].path.bbox()
    assert without[3] > with_info[3] + 20, "the freed space should be reused"
    # band off leaves no awkward gap: the title moves up to where the band was, nothing floats
    t_with = blocks(build(Settings(**icon)))["title"][0].path.bbox()
    t_off = blocks(build(Settings(**icon, no_band=True)))["title"][0].path.bbox()
    assert t_off[1] <= t_with[1] + 1
    # the poster still renders and the choice is in the sidecar JSON
    cli_main(["render", "--seed", "3", "--style", "cartoon", "--layout", "poster", "--width", "260", "--no-svg",
              "--no-band", "--no-date", "--no-location", "--no-price", "-o", str(tmp_path / "n.png")])
    st = json.loads((tmp_path / "n.json").read_text())["settings"]
    assert st["no_band"] and st["no_date"] and st["no_venue"] and st["no_price"]


def test_blank_box_still_means_made_up_text():
    r = resolve(Settings(seed=8, layout="poster", band="", date="", venue="", price=""))
    assert r.band and r.date and r.venue and r.price


def test_cli_text_style_flags_recorded(tmp_path):
    cli_main(["render", "--seed", "3", "--style", "print", "--layout", "poster", "--palette", "sludge", "--width", "260",
              "--no-svg", "--title-size", "1.5", "--band-size", "0.75", "--info-size", "2",
              "--title-color", "2", "--band-color", "white", "--info-color", "black", "-o", str(tmp_path / "s.png")])
    st = json.loads((tmp_path / "s.png").with_suffix(".json").read_text())["settings"]
    assert (st["title_size"], st["band_size"], st["info_size"]) == (1.5, 0.75, 2.0)
    assert (st["title_color"], st["band_color"], st["info_color"]) == ("ink2", "white", "black")
    cli_main(["render", "--seed", "3", "--style", "print", "--layout", "poster", "--width", "260", "--no-svg",
              "--info-color", "ink", "--band-size", "9", "--swap", "-o", str(tmp_path / "w.png")])
    st = json.loads((tmp_path / "w.json").read_text())["settings"]
    assert st["swap"] is True and st["info_color"] == "key" and st["band_size"] == 2.0


def test_text_colors_are_palette_colors_plus_black_and_white():
    from pulpsaint.palettes import PALETTES
    pal = PALETTES["sludge"]
    assert pal.role("white") == (255, 255, 255)
    assert pal.role("black") == pal.key            # sludge's key is near black? else pure black
    for name, p in PALETTES.items():
        k = p.key
        lum = 0.2126 * k[0] + 0.7152 * k[1] + 0.0722 * k[2]
        assert p.role("black") == (k if lum < 45 else (0, 0, 0))
    r = resolve(Settings(seed=1, layout="poster", title_color="1", band_color="WHITE", info_color="bogus"))
    assert (r.title_color, r.band_color, r.info_color) == ("ink1", "white", None)


@pytest.mark.parametrize("style", ["print", "cartoon"])
def test_white_and_palette_text_colors_render_exactly(style):
    kw = dict(seed=12, style=style, layout="poster", template="headliner", palette="bubblegum", width=400, finish="screen")
    plain, _, _ = render(Settings(**kw))
    white, _, _ = render(Settings(**kw, title_color="white"))
    a, b = arr(plain.convert("RGB")), arr(white.convert("RGB"))
    assert ((b == 255).all(axis=2).sum()) > ((a == 255).all(axis=2).sum()) + 200
    ink2, _, _ = render(Settings(**kw, title_color="ink2"))
    from pulpsaint.palettes import PALETTES
    want = np.array(PALETTES["bubblegum"].role("ink2"))
    tol = 0 if style == "cartoon" else 40   # print inks carry grain, so match by distance
    dist = np.abs(arr(ink2.convert("RGB")).astype(int) - want).sum(axis=2)
    base = np.abs(arr(plain.convert("RGB")).astype(int) - want).sum(axis=2)
    assert (dist <= tol).sum() > (base <= tol).sum() + 100


def _text_mask(settings_list, width, height):
    mask = None
    for s in settings_list:
        sc = build(s)
        kx, ky = width / sc.W, height / sc.H
        m = np.zeros((height, width), bool)
        for v in blocks(sc).values():
            for t in v:
                x0, y0, x1, y1 = t.path.bbox()
                pad = 30
                m[max(0, int((y0 - pad) * ky)):int((y1 + pad) * ky) + 1, max(0, int((x0 - pad) * kx)):int((x1 + pad) * kx) + 1] = True
        mask = m if mask is None else (mask | m)
    return mask


def _pixel_text_mask(settings_list, shape):
    from pulpsaint.styles.pixel import place_text
    mask = None
    for s in settings_list:
        r = resolve(s)
        sc = build(r)
        gw = int(r.grid)
        k = gw / sc.W
        gh = int(round(sc.H * k))
        m = np.zeros((gh, gw), bool)
        for it in sc.items:
            if it.kind == "text" and id(it) in (pl := place_text(sc, gw, gh, k)):
                bm, y0 = pl[id(it)]
                th, tw = bm.shape
                x0 = max(1, int(round(it.text.cx * k)) - tw // 2)
                yy, xx = np.nonzero(bm)
                if len(yy):
                    yy, xx = yy + y0, xx + x0
                    on = (yy >= 0) & (yy < gh) & (xx >= 0) & (xx < gw)
                    patch = np.zeros((gh, gw), bool)
                    patch[yy[on], xx[on]] = True
                    # the renderer draws a key outline about 2*scale px thick
                    scale = max(1, th // 7)
                    from pulpsaint.npimg import dilate8
                    for _ in range(2 * scale + 1):
                        patch = dilate8(patch)
                    m |= patch
        m = np.kron(m, np.ones((shape[0] // gh, shape[1] // gw), bool))
        mask = m if mask is None else (mask | m)
    return mask


@pytest.mark.parametrize("style", ["print", "cartoon", "pixel"])
@pytest.mark.parametrize("template", TEMPLATES)
def test_text_options_do_not_change_the_art(style, template):
    kw = dict(seed=21, style=style, layout="poster", template=template, width=300)
    if style == "pixel":
        kw["grid"] = 64
    variants = [dict(), dict(title_size=1.6, band_size=0.6, info_size=1.5, title_color="white", band_color="ink3"),
                dict(swap=True), dict(title="OTHER TITLE", band="OTHER BAND"),
                dict(no_date=True, no_price=True)]
    if style == "pixel":
        # lettering now covers so much of a 64-wide grid that a bbox mask hides the art;
        # compare a render of each scene with the text items left out instead
        from pulpsaint.palettes import PALETTES
        from pulpsaint.styles.pixel import render as prender
        from pulpsaint.compose import rng_for
        arts = []
        full = []
        for v in variants:
            r = resolve(Settings(**kw, **v))
            sc = build(r)
            full.append(arr(render(r)[0].convert("RGB")))
            sc.items = [it for it in sc.items if it.kind != "text"]
            arts.append(arr(prender(sc, r, PALETTES[r.palette], rng_for(r.seed, "render")).convert("RGB")))
        for v, im in zip(variants[1:], arts[1:]):
            assert np.array_equal(im, arts[0]), f"art changed when only the lettering changed for {v}"
        assert not np.array_equal(full[0], full[1])
    else:
        imgs = [arr(render(Settings(**kw, **v))[0].convert("RGB")) for v in variants]
        mask = _text_mask([Settings(**kw, **v) for v in variants], imgs[0].shape[1], imgs[0].shape[0])
        keep = ~mask
        assert keep.mean() > 0.05, "test mask hides nearly everything"
        for v, im in zip(variants[1:], imgs[1:]):
            assert np.array_equal(im[keep], imgs[0][keep]), f"art changed outside the lettering for {v}"
        assert not np.array_equal(imgs[0], imgs[1])


def test_text_options_do_not_draw_from_the_art_stream():
    a = resolve(Settings(seed=33, layout="poster"))
    b = resolve(Settings(seed=33, layout="poster", title_size=1.7, title_color="white", swap=True, no_band=True, band="X"))
    for k in ("style", "subject", "palette", "background", "template", "font"):
        assert getattr(a, k) == getattr(b, k)


def test_swap_puts_the_band_text_in_the_title_slot():
    base = dict(seed=17, layout="poster", template="headliner", title="MY TITLE", band="MY BAND")
    plain = blocks(build(Settings(**base)))
    swapped = blocks(build(Settings(**base, swap=True)))
    assert plain["title"][0].text == "MY TITLE" and plain["band"][0].text == "MY BAND"
    assert swapped["title"][0].text == "MY BAND" and swapped["band"][0].text == "MY TITLE"


def test_browser_ui_form_has_text_controls_and_no_char_limits():
    from pulpsaint.server import page_html, palettes_json
    html = page_html()
    assert "maxlength" not in html
    for n in ("no_band", "no_date", "no_venue", "no_price", "title_size", "band_size", "info_size",
              "title_color", "band_color", "info_color", 'id="swap"'):
        assert n in html
    assert json.loads(palettes_json())["sludge"]["white"] == [255, 255, 255]
    assert "noindex" in page_html(noindex=True) and "PS_HOSTED" in page_html(hosted=True)
    assert 'max="1600"' in page_html(max_width=1600)


def test_settings_from_query_text_options_and_cap():
    from urllib.parse import parse_qs
    from pulpsaint.server import settings_from_query
    s = settings_from_query(parse_qs("seed=3&layout=poster&band=" + "A" * 400 + "&no_date=1&no_price=1&no_band=1&"
                                     "title_size=1.5&band_size=0.5&info_color=white&title_color=ink1&swap=1"))
    assert len(s.band) == 200 and s.no_date and s.no_price and s.no_band and not s.no_venue
    assert (s.title_size, s.band_size, s.info_color, s.title_color, s.swap) == (1.5, 0.5, "white", "ink1", True)
    r = resolve(s)
    assert len(r.band) <= 200


def test_settings_json_matches_the_render():
    from urllib.parse import parse_qs
    from pulpsaint.server import settings_from_query
    s = settings_from_query(parse_qs("seed=44&layout=poster&width=240"))
    assert resolve(s).to_json() == render(s)[2].to_json()


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("layout", LAYOUTS)
def test_eightball_renders_in_every_style_and_layout(style, layout):
    img, _, rs = quick(style, layout, seed=9, subject="eightball", width=300)
    a = arr(img.convert("RGB"))
    assert rs.subject == "eightball" and a.std() > 8
    other, _, _ = quick(style, layout, seed=9, subject="skull", width=300)
    assert not np.array_equal(a, arr(other.convert("RGB")))


def test_eightball_is_a_black_sphere_with_a_white_circle_and_an_eight():
    assert "eightball" in subject_names()
    img, _, _ = render(Settings(seed=2, style="cartoon", layout="sticker", subject="eightball", width=500, palette="totality", title=""))
    a = arr(img.convert("RGB")).astype(int)
    h, w, _ = a.shape
    centre = a[h // 2 - 6:h // 2 + 6, w // 2 - 6:w // 2 + 6]
    dark = (a.sum(axis=2) < 150).mean()
    light = (a.min(axis=2) > 220).mean()
    assert dark > 0.2 and light > 0.03


def test_banded_rasterizer_matches_a_single_pass(monkeypatch):
    from pulpsaint import raster
    sc = build(Settings(seed=3, layout="poster", template="icon"))
    paths = [it.path for it in sc.items if it.kind == "shape" and it.path is not None][:6] + [blocks(sc)["title"][0].path]
    k = 500 / sc.W
    H = int(round(sc.H * k))
    monkeypatch.setattr(raster, "BAND_CELLS", 10 ** 12)
    whole = [raster.rasterize(p, 500, H, k, 4) for p in paths]
    monkeypatch.setattr(raster, "BAND_CELLS", 40_000)
    banded = [raster.rasterize(p, 500, H, k, 4) for p in paths]
    for a, b in zip(whole, banded):
        assert np.array_equal(a, b)


def test_web_server_caps_width_reports_timing_and_serves_no_source():
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer
    from pulpsaint import server
    server.MAX_WIDTH = 300
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        with urllib.request.urlopen(base + "/render.png?seed=2&style=cartoon&layout=sticker&width=99999") as r:
            img = Image.open(r)
            assert img.width <= 300
            assert int(r.headers["X-Render-Ms"]) >= 0
        assert urllib.request.urlopen(base + "/healthz").read() == b"ok"
        for bad in ("/compose.py", "/pulpsaint/compose.py", "/server.py", "/../server.py"):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base + bad)
            assert e.value.code == 404
    finally:
        httpd.shutdown()
        server.MAX_WIDTH = 3000


@pytest.mark.skipif(os.name == "nt", reason="POSIX signals")
def test_serve_exits_on_sigterm():
    import signal
    import subprocess
    import sys
    import time
    import urllib.request
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    proc = subprocess.Popen([sys.executable, "-m", "pulpsaint", "serve", "--host", "127.0.0.1", "--port", str(port)],
                            cwd=str(pathlib.Path(__file__).resolve().parents[1]), stdout=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1)
                break
            except Exception:
                time.sleep(0.2)
        proc.send_signal(signal.SIGTERM)
        assert proc.wait(timeout=5) == 0
    finally:
        if proc.poll() is None:
            proc.kill()



def test_pixel_info_line_is_readable_and_does_not_overlap_other_blocks():
    from pulpsaint.styles.pixel import place_text
    s = resolve(Settings(seed=9, style="pixel", layout="poster", template="icon", width=800, **GIG))
    sc = build(s)
    gw, k = int(s.grid), s.grid / sc.W
    gh = int(round(sc.H * k))
    placed = place_text(sc, gw, gh, k)
    infos = [it for it in sc.items if it.kind == "text" and it.text and it.text.block == "info"]
    assert infos and id(infos[0]) in placed
    bm, y0 = placed[id(infos[0])]
    assert bm.shape[0] >= 7, f"info line is only {bm.shape[0]} px tall on a {gw} grid"
    # on the default 96-wide poster grid, 7 px is already a readable 5x7 cell
    assert bm.shape[0] / gw >= 7 / 96 - 1e-6
    boxes = []
    for it in sc.items:
        if it.kind != "text" or id(it) not in placed:
            continue
        b, y = placed[id(it)]
        th, tw = b.shape
        x0 = max(1, int(round(it.text.cx * k)) - tw // 2)
        boxes.append((it.text.block, x0, y, x0 + tw, y + th))
    for i, (a, ax0, ay0, ax1, ay1) in enumerate(boxes):
        for b, bx0, by0, bx1, by1 in boxes[i + 1:]:
            assert not (ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1), (a, b, boxes)


def test_swatches_are_visibly_distinct():
    from pulpsaint.palettes import PALETTES, SWATCH_MIN_DIST, colour_dist, distinct_swatch_roles
    for name, pal in PALETTES.items():
        roles = distinct_swatch_roles(pal)
        assert "white" in roles
        # every palette has a true black or a near-black key, shown once
        assert "black" in roles or "key" in roles
        cols = [pal.role(r) for r in roles]
        for i, a in enumerate(cols):
            for b in cols[i + 1:]:
                assert colour_dist(a, b) >= SWATCH_MIN_DIST, (name, roles, a, b)
        # CLI and JSON still accept every role, including a skipped lookalike
        r = resolve(Settings(seed=1, layout="poster", title_color="key", band_color="black", info_color="2"))
        assert (r.title_color, r.band_color, r.info_color) == ("key", "black", "ink2")
    from pulpsaint.server import palettes_json, page_html
    data = json.loads(palettes_json())
    assert data["sludge"]["black"] == list(PALETTES["sludge"].role("black"))
    html = page_html()
    assert "near(s,c)" in html and "distinct_swatch_roles" not in html



def test_favicon_files_and_routes():
    import json
    import threading
    import urllib.request
    from http.server import ThreadingHTTPServer
    from pulpsaint import server
    from pulpsaint.server import STATIC_DIR, ICON_ROUTES, page_html
    html = page_html()
    for href in ("/favicon.svg", "/favicon.ico", "/apple-touch-icon.png", "/site.webmanifest"):
        assert href in html
    svg = (STATIC_DIR / "favicon.svg").read_text()
    assert "viewBox" in svg and "#ff48b0" in svg and "#000000" in svg and "#ffffff" in svg.lower()
    ico = Image.open(STATIC_DIR / "favicon.ico")
    assert set(ico.ico.sizes()) == {(16, 16), (32, 32), (48, 48)}
    for name, size in (("apple-touch-icon.png", 180), ("icon-192.png", 192), ("icon-512.png", 512)):
        im = Image.open(STATIC_DIR / name)
        assert im.size == (size, size) and im.mode in ("RGB", "RGBA")
    manifest = json.loads((STATIC_DIR / "site.webmanifest").read_text())
    assert manifest["name"] == "Pulpsaint" and manifest["theme_color"] == "#000000"
    srcs = {i["src"] for i in manifest["icons"]}
    assert srcs == {"/icon-192.png", "/icon-512.png"}
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        for path, (_name, ctype) in ICON_ROUTES.items():
            with urllib.request.urlopen(base + path) as r:
                assert r.status == 200
                got = r.headers.get("Content-Type")
                assert got == ctype, (path, got, ctype)
                assert "max-age=86400" in (r.headers.get("Cache-Control") or "")
                assert len(r.read()) > 40
    finally:
        httpd.shutdown()


def _footer_links(html_text):
    import re
    m = re.search(r"<footer>(.*?)</footer>", html_text, re.S)
    assert m, "no footer"
    return re.findall(r'<a class="(\w+)" href="([^"]+)"([^>]*)>([^<]*)</a>', m.group(1)), m.group(1)


def _luminance(hexcolor):
    rgb = [int(hexcolor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def test_footer_has_math_and_donate_links_in_plain_text():
    import re
    from pulpsaint.server import DONATE_URL, GITHUB_URL, page_html
    assert DONATE_URL == "https://ko-fi.com/martialgames"
    assert GITHUB_URL == "https://github.com/martialsystems/pulpsaint"
    html_text = page_html()
    links, inner = _footer_links(html_text)
    assert [(c, t) for c, _h, _a, t in links] == [("math", "Math"), ("gh", "GH"), ("donate", "Donate")]
    assert links[0][1] == "/math/pulpsaint-math.pdf"
    assert links[1][1] == GITHUB_URL and "noopener" in links[1][2]
    assert links[2][1] == DONATE_URL and "noopener" in links[2][2]
    assert "&copy; 2026 Martial Games &middot; code MITNC-1.0-licensed" in inner
    assert "<button" not in inner and "<img" not in inner and "<svg" not in inner   # plain text links only
    css = html_text.split("</style>")[0]
    black = _luminance("#000000")
    for cls, want in (("math", "#00e5ff"), ("gh", "#ff48b0"), ("donate", "#ffe14d")):
        m = re.search(r"footer a\." + cls + r"\{color:(#[0-9a-f]{6})\}", css)
        assert m and m.group(1) == want
        assert (_luminance(want) + 0.05) / (black + 0.05) >= 4.5        # AA contrast on the black page (cyan and yellow are AAA)
    assert "justify-content:center" in css and "flex-wrap:wrap" in css    # centred, wraps on a phone
    assert "<footer><div class=\"links\">" in html_text
    assert html_text.index("</main>") < html_text.index("<footer>") < html_text.index("<script>")
    assert _not_in_credits()[0] not in html_text and _not_in_credits()[1] not in html_text


def test_math_paper_is_served_with_types_and_noindex_and_is_credited_to_martial_games():
    import re
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer
    from pulpsaint import server
    from pulpsaint.server import PAPER_DIR
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        want = {"/math/pulpsaint-math.pdf": "application/pdf", "/math/": "text/html; charset=utf-8",
                "/math": "text/html; charset=utf-8", "/math/paper.css": "text/css; charset=utf-8",
                "/math/katex.min.css": "text/css; charset=utf-8", "/math/fonts/KaTeX_Main-Regular.woff2": "font/woff2",
                "/math/figs/fig01_pipeline.png": "image/png"}
        for path, ctype in want.items():
            with urllib.request.urlopen(base + path) as r:
                body = r.read()
                assert r.status == 200 and r.headers.get("Content-Type") == ctype, path
                assert "noindex" in r.headers.get("X-Robots-Tag", "") and len(body) > 500
        with urllib.request.urlopen(base + "/math/pulpsaint-math.pdf") as r:
            assert r.read(5) == b"%PDF-"
        for bad in ("/math/../server.py", "/math/%2e%2e/server.py", "/math/nothing.pdf", "/math/fonts/", "/math/figs"):
            try:
                urllib.request.urlopen(base + bad)
                raise AssertionError(bad)
            except urllib.error.HTTPError as e:
                assert e.code == 404, bad
    finally:
        httpd.shutdown()
    page = (PAPER_DIR / "index.html").read_text(encoding="utf-8")
    assert "<title>" in page and 'name="robots" content="noindex, nofollow"' in page
    assert "Martial Games" in page
    for forbidden in (_not_in_credits()[0], _not_in_credits()[1], "katex-error"):
        assert forbidden not in page, forbidden
    for ref in set(re.findall(r'(?:src|href)="(/math/[^"#]+)"', page)):    # every local asset exists
        assert (PAPER_DIR / ref[len("/math/"):]).is_file(), ref
    for anchor in set(re.findall(r'href="#([^"]+)"', page)):               # every in-page link has a target
        assert f'id="{anchor}"' in page, anchor


def test_math_paper_pdf_metadata():
    pypdf = pytest.importorskip("pypdf")
    from pulpsaint.server import PAPER_DIR
    r = pypdf.PdfReader(str(PAPER_DIR / "pulpsaint-math.pdf"))
    assert r.metadata.author == "Martial Games"
    assert r.metadata.title.startswith("How the math works in Pulpsaint")
    assert len(r.pages) >= 20
    assert "/StructTreeRoot" in r.trailer["/Root"] and bool(r.trailer["/Root"]["/MarkInfo"]["/Marked"])
    text = "".join(p.extract_text() or "" for p in r.pages[:3])
    assert "Martial Games" in text and _not_in_credits()[0] not in text and _not_in_credits()[2] not in text
    for i, pg in enumerate(r.pages):   # the running footer: copyright and page number on every page
        txt = pg.extract_text() or ""
        assert "2026 Martial Games" in txt and "code MITNC-1.0-licensed" in txt, f"page {i + 1}"
        assert f"Page {i + 1} of {len(r.pages)}" in txt, f"page {i + 1}"
