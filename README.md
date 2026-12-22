# Pulpsaint

**Gig posters, stickers, tarot cards and pixel sprites from a seed. Made with code, not AI.**

Pulpsaint is a procedural art generator from Martial Games. Every picture comes from hand-written
geometry, colour rules and print simulation. Give it a seed and it builds a whole composition: subject,
palette, backdrop, layout, lettering and finish. The same seed and settings always give the same image,
byte for byte.

![Print-style posters](docs/samples/sheet-print.png)

| Riso gig poster | Screen-printed card | Cartoon sticker | Pixel sprite |
|---|---|---|---|
| ![](docs/samples/print-poster.png) | ![](docs/samples/print-card.png) | ![](docs/samples/cartoon-sticker.png) | ![](docs/samples/pixel-poster.png) |

## What it makes

**Styles**

| Style | Look | Outputs |
|---|---|---|
| `print` (default, chosen about half the time) | Riso or screen-printed gig poster. Flat bold inks, halftone shading, misregistered plates, paper grain, uneven ink density, warped checker floors, sunburst rays, chunky display lettering with drips, bingo-ball circles. | PNG |
| `cartoon` | Sticker-sheet cartoon. Heavy contour that thickens on the shadow side, thinner inner lines, flat fills, cel-shade crescents, highlights, die-cut border. | PNG + SVG |
| `pixel` | True pixel art. Small grid (64-96 px), indexed palette, crisp 1px outlines, hand-made eye sprites, optional 4×4 ordered dither, no stray pixels, nearest-neighbour upscale. Title, band and info all use a 5x7 bitmap alphabet so the info line stays readable. | PNG (indexed) |

**Finishes** (print style): `riso` (inks multiply where they overlap) and `screen` (opaque inks; always used on dark paper).

**Layouts**: `poster` (4:5, templates `headliner`, `horizon`, `icon`), `card` (tarot), `sticker` (die-cut, optional transparent background), `tile` (seamless repeat).

**Subjects** (22, all drawn in code): moth, skull, eyeball, possum, kraken, hotdog, cactus, mushroom, cat, frog,
ghost, ufo, snake, fish, sunface, crow, bomb, dog, coffee, planet, bingo, eightball (glossy black sphere, white window with a bold 8, sometimes a face instead).

**Palettes** (10): sludge, totality, fen, creamsicle, bubblegum, rustbelt, acid, lake, pumpkin, nightshift (dark paper).

**Backgrounds**: rays, waves, target, stripes, dots, contour, starfield.

**Lettering**: titles, band names and gig info are made up from word lists. You can also set your own with `--title`, and on a gig poster, `--band`, `--venue`, `--price` and `--date`.
There is no short character limit (a safety cap of 200 characters per line of text). Long text wraps onto balanced lines and shrinks only as far as a readable minimum
(info lines are at least about 2.2% of the poster width, the band line is larger, the title larger still); past that it takes more lines instead. Text is never clipped, and
the title, band and info blocks never overlap one another (the checks use measured bounding boxes, drips included). Every poster template shows the band; for the templates with the title at the bottom (`icon`, `horizon`) the band goes at the top.
Titles and bands may sit over the artwork (with an outline or shadow) rather than shrinking the art.

Leave a line off entirely with `--no-title`, `--no-band`, `--no-date`, `--no-location`, `--no-price`. A blank text box still means made-up text, a ticked **none** box means no line. If date, location and price are all off the info line is dropped and the space is reused.

Per-line size and colour, for the same seed (the art is pixel-identical outside the lettering): `--title-size`, `--band-size`, `--info-size` (0.5 to 2, default 1) and
`--title-color`, `--band-color`, `--info-color`. Colours are palette colours only: a palette index `0`-`3`, `ink0`-`ink3`, `ink` (the darkest), `paper`, plus `black` and `white`
(white is true #FFFFFF; black is the palette's darkest ink when that is near black, otherwise #000). The web UI shows one swatch for each visibly distinct colour (palette inks, paper, ink, black, white), so two roles that share a colour never appear as a pair of identical dark squares. Omit for the automatic choice. `--swap` puts the band text in the title slot and the title text in the band slot.
All of these are stored in the JSON sidecar (colours as index/role names), so `pulpsaint again` reproduces them.

Fonts: Shrikhand, Bungee, Rubik Wet Paint and Pirata One for display text, Archivo for small print. All are under the SIL Open Font License.
Every glyph is turned into vector outlines and drawn by Pulpsaint's own rasteriser. SVGs never reference a font file.

## Setup

Requires Python 3.10 or newer.

```bash
git clone https://github.com/martialsystems/pulpsaint.git
cd pulpsaint
python3 -m venv .venv && . .venv/bin/activate
pip install -e .            # numpy, Pillow, fonttools
pip install -e '.[dev]'     # + pytest
```

## Usage

```bash
# one image (style, layout, subject... all picked from the seed)
pulpsaint render --seed 42 -o out/42.png

# pick a fresh seed and print it, then use that number to get the same image again
pulpsaint render --random-seed -o out.png
# same as: pulpsaint render --seed random -o out.png

# pin whatever you like; anything you leave out is still picked from the seed
pulpsaint render --seed 7 --style print --layout poster --template horizon \
    --subject hotdog --palette totality --title "TOTALITY" --finish riso --width 2400

pulpsaint render --seed 3 --style cartoon --layout sticker --subject frog --transparent   # PNG + SVG
pulpsaint render --seed 9 --style pixel --subject skull --grid 64 --no-dither

# gig poster: set the band, date, location and price; leave any of them off to keep the generated text
pulpsaint render --seed 7 --style print --layout poster --template headliner \
    --band "THE ELECTRIC MAYHEM ORCHESTRA" --venue "OLD MILL BARN, BRASS CITY" --price 12 --date "SAT MARCH 3"

# the same seed with bigger, recoloured text, the band swapped into the title slot, and some lines left off
pulpsaint render --seed 7 --layout poster --title-size 1.4 --band-size 1.6 --title-color white --info-color ink2 --swap
pulpsaint render --seed 7 --layout poster --no-band --no-price

# a batch over a seed range, plus a contact sheet
pulpsaint batch --seeds 1-24 --style print --out out/batch --sheet out/batch/sheet.png

# rebuild an image exactly from its JSON sidecar (reports identical/differs)
pulpsaint again out/42.json -o out/42-again.png

# contact sheet from any PNGs
pulpsaint sheet out/batch/*.png -o out/sheet.png --cols 6

# list every subject, palette, background, font...
pulpsaint list

# local web UI at http://127.0.0.1:8765 (stdlib only, binds to localhost)
pulpsaint serve
```

In the web UI, leave **Random seed** checked to get a new seed each time you hit Generate.
The seed that was used is shown on the page and filled into the seed field. Uncheck the box
to lock that number and get the same image again. When the layout is set to poster, band / act, date, location and price fields appear;
leave them blank to keep the generated gig text, or tick **none** to leave a line off. Each text line has a size slider (50-200%) and palette swatches (auto, the palette's four inks, ink, paper, black, white);
changing them re-renders the same seed. **swap title / band** exchanges the two lines with their sizes, colours and none boxes. The page opens on just the logo for a
moment, then the controls come in; nothing is generated until you hit Generate or Next
seed. After that, the seed that was used is shown on the page and the resolved settings
JSON sits under **Stats for nerds**, collapsed until you open it. An empty width field
falls back to 800.
The page uses a custom Pulpsaint favicon (a monogram of the wordmark's P). Browsers fetch /favicon.svg, /favicon.ico, /apple-touch-icon.png, /icon-192.png, and /icon-512.png, plus a site.webmanifest.

Every render writes a sidecar `name.json` next to the PNG. It holds the fully resolved settings, the generator
version, the image size and the PNG's SHA-256. That's enough to reproduce or vary the image later.

From Python:

```python
from pulpsaint.compose import Settings
from pulpsaint.render import render

img, svg, resolved = render(Settings(seed=101, style="print", layout="poster", subject="skull"))
img.save("skull.png")
```

### Determinism

Each choice draws from its own random stream, keyed by seed and decision name. Pinning one option, say
`--palette`, leaves every other choice for that seed as it was. Output pixels depend only on the settings and
the generator version.

## Styles gallery

**Print (riso / screen)**: the house style.

![Print contact sheet](docs/samples/sheet-print.png)

**Cartoon**

![Cartoon contact sheet](docs/samples/sheet-cartoon.png)

**Pixel**

![Pixel contact sheet](docs/samples/sheet-pixel.png)

To rebuild the full-size gallery (32 images and one contact sheet per style), run `python3 tools/make_gallery.py <dir>`.

## No AI

Pulpsaint uses no machine learning, AI services, pretrained weights, or stock or third-party artwork. Every
subject, background and effect is code in `pulpsaint/`. The only bundled third-party assets are the five OFL fonts.
`pulpforge/` enforces this as a product law (see below). The tests also fail if the package imports an ML or
network library, or opens a network socket while rendering.

## Dependency licenses

Each license was checked against the project's own LICENSE file at its source repository and against the
installed package metadata.

| Package | Used for | Version checked | License | Source |
|---|---|---|---|---|
| numpy | arrays, rasteriser, noise | 2.5.5 | BSD-3-Clause (wheel metadata: BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0) | https://github.com/numpy/numpy/blob/main/LICENSE.txt |
| Pillow | PNG encode/decode, resampling | 13.0.0 | MIT-CMU (HPND) | https://github.com/python-pillow/Pillow/blob/main/LICENSE |
| fonttools | reading glyph outlines from the OFL fonts | 4.65.0 | MIT | https://github.com/fonttools/fonttools/blob/main/LICENSE |
| pytest *(dev only)* | tests | 9.1.1 | MIT | https://github.com/pytest-dev/pytest/blob/main/LICENSE |
| pluggy, iniconfig *(dev only, via pytest)* | | 1.7.0, 2.3.1 | MIT | PyPI metadata |
| packaging *(dev only, via pytest)* | | 26.4 | Apache-2.0 OR BSD-2-Clause | PyPI metadata |
| Pygments *(dev only, via pytest)* | | 2.21.0 | BSD-2-Clause | PyPI metadata |

There are no GPL, LGPL or AGPL dependencies. Notes on bundled native libraries:

- **SciPy is deliberately not used.** Its Linux wheels bundle libquadmath (LGPL-2.1+). Pulpsaint's image helpers
  (`pulpsaint/npimg.py`) are plain numpy instead.
- **cairosvg is not used** (LGPL-3.0). Pulpsaint rasterises its own vector paths.
- numpy's binary wheels bundle OpenBLAS and LAPACK (BSD) and libgfortran (GPL-3.0-or-later **with the GCC Runtime
  Library Exception 3.1**, which explicitly allows use in programs under any license).
- Pillow's wheels bundle permissively licensed codecs (libpng, zlib, libjpeg-turbo, libwebp, etc.) and public-domain liblzma.
  Pulpsaint never calls Pillow's text-layout path, so the optional FriBiDi runtime library is never loaded.

**Fonts** (bundled in `pulpsaint/fonts/`, each with its license file):

| Font | Copyright | License |
|---|---|---|
| Shrikhand | © 2015 Jonny Pinhorn | SIL OFL 1.1 |
| Bungee | © 2023 The Bungee Project Authors | SIL OFL 1.1 |
| Rubik Wet Paint | © 2020 The Rubik Filtered Project Authors | SIL OFL 1.1 |
| Pirata One | © 2012 Rodrigo Fuenzalida, Nicolas Massi (Reserved Font Name "Pirata") | SIL OFL 1.1 |
| Archivo | © 2020 The Archivo Project Authors | SIL OFL 1.1 |

Under the OFL, artwork made with these fonts is unrestricted. The font files themselves stay under the OFL and are not covered by Pulpsaint's license.

## PulpForge (GraphForge app layer)

`pulpforge/` holds Pulpsaint's product laws, built on the in-house GraphForge engine:

| Law | Blocks when |
|---|---|
| `pulp.no_ai_provenance` | an ML/AI or network import, a non-OFL or unlicensed font, or an unexpected image/model asset shows up in the package |
| `pulp.license_clean` | a runtime dependency declares a copyleft license, an unvetted dependency appears, or LICENSE stops being the MIT + NO CLAUDE License (MITNC-1.0) with the Martial Games notice |
| `pulp.release_ready` | renders stop being deterministic, or the gallery hasn't been visually reviewed (`pulpforge/review.json`) with ≥ 24 images and no open issues |

```bash
python3 pulpforge/scripts/sanity_pulpforge.py   # laws + their tests
python3 pulpforge/scripts/release_check.py      # fail-closed gate before shipping
```

## Hosted version (private)

`https://pulpsaint.martialgames.net` runs the same package server-side. It is `noindex` (meta tag, `X-Robots-Tag`, `robots.txt`), not linked from martialgames.net, and the repo stays private.

- A Worker (`deploy/worker`) serves the page, palettes and logo, applies a per-IP rate limit (24 requests a minute) and a width cap (1200 px), and hands `/render.png` and `/settings.json` to a Cloudflare Container.
- The Container is the real `pulpsaint serve` in a slim Python image (numpy, Pillow, fonttools only), instance type `basic` (1/4 vCPU, 1 GiB), `sleepAfter` 2 minutes, `max_instances` 2, no outbound internet. It scales to zero. The page shows "Warming up the renderer..." while it starts.
- Only fixed routes are served, so no `.py` file is ever reachable.
- `PULPSAINT_MAX_WIDTH` sets the width cap inside the package server; every render returns `X-Render-Ms` and `X-Peak-Rss-Mb` headers.

Deploying (no Docker daemon needed):

```bash
python -m build --wheel --outdir dist .
deploy/build_image.sh dist/pulpsaint-1.0.5-py3-none-any.whl registry.cloudflare.com/<ACCOUNT>/pulpsaint:1.0.5   # needs crane
cd deploy/worker && npm install && PYTHONPATH=../.. python build_page.py 1200 && npx wrangler deploy
```

`deploy/Dockerfile` is the equivalent plain Docker build. Memory in the package was trimmed without changing a pixel: print layers keep only the rows they touch, and the scanline rasteriser works in bands (a 2000 px poster dropped from 1.7 GB to about 0.8 GB).

## Tests

```bash
pytest
```

The tests cover: determinism for every style, all style × layout output sizes, true indexed pixel output,
self-contained SVG, every subject rendering, pinned options leaving other choices alone, sidecar
round trips that reproduce identical PNGs, batch mode and contact sheets, seamless tiles, rendering with sockets
disabled (no network), forbidden imports, OFL font licensing, and the PulpForge laws (allow and block paths).
Their newer parts check that no text blocks overlap or clip across every template and font with long values, the readable minimum size, the band on every template, the none boxes, the size/colour/swap options (and that they leave the art alone), the eight ball in every style and layout, the web form, and a real-Chrome run of the UI (`tests/test_browser.py`, skipped when node, Chrome or puppeteer-core is missing).
`python tools/contact_sheet_text.py out.png` builds the text-layout contact sheet.

## License

Pulpsaint is released under the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE). Copyright © 2026 Martial Games.

MIT + NO CLAUDE License (MITNC-1.0) requires you to keep the copyright and license notice in every copy or substantial portion of the code. Beyond
that requirement, if you use Pulpsaint in something you publish, please credit **Martial Games / Pulpsaint** and link
back to https://github.com/martialsystems/pulpsaint. To cite it in research, use the "Cite this repository" box on
GitHub, which reads [CITATION.cff](CITATION.cff).

The bundled fonts stay under the SIL Open Font License 1.1, each with its license file in `pulpsaint/fonts/`. The
paper in `docs/paper/` (published at `/math/` on the hosted site) is © 2026 Martial Games. Third-party notices are
in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Hosted deploy

The Worker container image path is `registry.cloudflare.com/${CLOUDFLARE_ACCOUNT_ID}/pulpsaint:<version>`.
This repository ships the path with that placeholder. Substitute your Cloudflare account id when you
build and deploy; the id is not stored in this tree.

