"""Prints, as JSON, environment details and the SHA-256 of the PNG bytes of 36 small renders.
Run it on two machines and compare the "digests" maps: python tools/paper/crossplatform.py > out.json"""
import hashlib
import io
import json
import platform
import sys

import numpy as np
import PIL
from PIL import Image

from pulpsaint.compose import STYLES, Settings
from pulpsaint.render import render

combos = [(sd, st, ly) for sd in (1, 2, 3, 5, 8, 13) for st in STYLES for ly in ("poster", "sticker")]
digests = {}
for sd, st, ly in combos:
    img = render(Settings(seed=sd, style=st, layout=ly, width=500))[0]
    buf = io.BytesIO()
    img.save(buf, "PNG")
    pix = hashlib.sha256(np.asarray(img).tobytes()).hexdigest()[:16]
    digests[f"{sd}-{st}-{ly}"] = {"png": hashlib.sha256(buf.getvalue()).hexdigest()[:16], "pixels": pix}
import zlib
print(json.dumps({"python": platform.python_version(), "numpy": np.__version__, "pillow": PIL.__version__,
                  "zlib": zlib.ZLIB_VERSION, "platform": platform.platform(), "machine": platform.machine(),
                  "digests": digests}))
