# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Text-layout contact sheet: every template with a custom band, the icon template with band, title
and info all filled in, the same seed with default / bigger and recoloured / swapped text, the none
boxes, long text and the eight ball. Usage: python tools/contact_sheet_text.py OUT.png [width]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pulpsaint import Settings, render
from pulpsaint.compose import TEMPLATES
from pulpsaint.sheet import contact_sheet

out = sys.argv[1]
W = int(sys.argv[2]) if len(sys.argv) > 2 else 420
items = []


def add(label, **kw):
    kw.setdefault("width", W)
    items.append((render(Settings(**kw))[0], label))


band = "THE ELECTRIC MAYHEM ORCHESTRA"
for tpl in TEMPLATES:
    add(f"{tpl} + custom band", seed=14, style="print", layout="poster", template=tpl, band=band, subject="skull")
add("icon: band + title + info", seed=22, style="cartoon", layout="poster", template="icon", subject="moth",
    title="NIGHT OF THE LONG KNIVES", band="JUNIOR VARSITY SWAMP", date="SAT MAY 22", venue="THE OLD UNION HALL", price="$12")
same = dict(seed=5, style="print", layout="poster", template="icon", subject="eightball", palette="bubblegum")
add("same seed: default text", **same)
add("same seed: bigger + recoloured", **same, title_size=1.5, band_size=1.4, info_size=1.6,
    title_color="white", band_color="ink2", info_color="black")
add("same seed: swapped title/band", **same, swap=True)
long = dict(title="THE GREAT AND TERRIBLE NIGHT OF THE ELECTRIC MAYHEM ORCHESTRA",
            band="THE ELECTRIC MAYHEM ORCHESTRA AND THEIR TRAVELING SHOW",
            venue="THE OLD UNION HALL ON EAST ELM STREET NEXT TO THE FEED STORE", date="SAT MAY 22 2027", price="$14 AT THE DOOR")
for tpl in TEMPLATES:
    add(f"long text, {tpl}", seed=9, style="cartoon", layout="poster", template=tpl, subject="frog", font="bungee", **long)
add("long text, blackletter + drips", seed=9, style="print", layout="poster", template="icon", subject="skull", font="pirata", **long)
add("pixel, long text", seed=9, style="pixel", layout="poster", template="icon", subject="skull", **long)
base = dict(seed=3, style="cartoon", layout="poster", template="headliner", subject="ufo", band="THE BAND", date="MAY 1", venue="THE HALL", price="$5")
add("none: band off", **base, no_band=True)
add("none: date + price off", **base, no_date=True, no_price=True)
add("none: all info off", **base, no_date=True, no_venue=True, no_price=True)
add("none: band + info off", **base, no_band=True, no_date=True, no_venue=True, no_price=True)
for style in ("print", "cartoon", "pixel"):
    add(f"eightball, {style}", seed=11, style=style, layout="sticker", subject="eightball", title="")
for lay in ("poster", "card", "tile"):
    add(f"eightball, {lay}", seed=6, style="cartoon", layout=lay, subject="eightball")
contact_sheet(items, cols=4, thumb=W, title="Pulpsaint 1.0.4 text layout").save(out)
print(out, len(items))
