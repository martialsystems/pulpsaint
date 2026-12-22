# Third-party notices

Pulpsaint's own code is under the MIT + NO CLAUDE License (MITNC-1.0) (see LICENSE). Everything below keeps its own license, and each
notice is kept with the files it covers.

## Bundled in this repository

| Material | Where | License | Notice kept in |
|---|---|---|---|
| Shrikhand, Bungee, Rubik Wet Paint, Pirata One, Archivo (font files) | `pulpsaint/fonts/` | SIL Open Font License 1.1 | the `*-OFL.txt` file beside each font |
| KaTeX 0.16.47 stylesheet and its woff2 fonts | `pulpsaint/static/paper/` | KaTeX: MIT. Fonts: SIL OFL 1.1 (Design Science, Inc. and Khan Academy) | `pulpsaint/static/paper/NOTICE.txt` |
| Pulpsaint logo and favicon set | `pulpsaint/static/` | Original artwork supplied by Martial Games, under the repository's MIT + NO CLAUDE License (MITNC-1.0) | this file |
| Sample renders and paper figures | `docs/`, `pulpsaint/static/paper/figs/` | Produced by Pulpsaint itself (no stock or generated imagery); fonts used are the OFL fonts above | this file |

## Embedded in the paper PDF (not stored in the repository)

The PDF `pulpsaint/static/paper/pulpsaint-math.pdf` embeds subsets of Liberation Serif (SIL OFL 1.1), DejaVu Sans
Mono (Bitstream Vera and DejaVu license, which allows embedding) and the KaTeX fonts above. Liberation Serif is the
metric-compatible stand-in for Times New Roman. Times New Roman itself is not redistributed.

## Used at runtime, installed by pip, not redistributed here

numpy (BSD-3-Clause, with bundled BSD, MIT, Zlib, 0BSD and CC0 components), Pillow (MIT-CMU) and fontTools (MIT).
See the "Dependencies and licenses" section of README.md for the checks. All are compatible with MITNC-1.0.

## Used only to build the paper (development tools)

KaTeX (MIT), puppeteer-core (Apache-2.0), pypdf (BSD-3-Clause) and matplotlib (matplotlib license, a PSF-style
license). None of them is shipped with Pulpsaint.
