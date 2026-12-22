# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Facts about the real repo that the PulpForge laws judge.

Each function returns plain state for a law graph; nothing here decides."""
from __future__ import annotations

import importlib.metadata as md
import json
import re
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[1]
PKG = REPO / "pulpsaint"

AI_MODULES = ["torch", "tensorflow", "keras", "onnx", "onnxruntime", "diffusers", "transformers", "openai",
              "anthropic", "sklearn", "jax", "stability_sdk", "replicate", "huggingface_hub", "safetensors"]
NET_MODULES = ["requests", "urllib.request", "http.client", "httpx", "aiohttp", "socket", "ftplib", "smtplib"]
COPYLEFT = re.compile(r"\b(A?GPL|LGPL|GNU (Lesser |Library |Affero )?General Public|MPL|EUPL|CDDL|EPL|OSL|SSPL)\b", re.I)
RUNTIME_DEPS = ["numpy", "Pillow", "fonttools"]
ASSET_OK = {".py", ".ttf", ".txt"}
PAPER = PKG / "static" / "paper"   # the first-party report, its figures and the KaTeX fonts (MIT, OFL; see NOTICE.txt)
# first-party files that are not code or OFL fonts (owner-supplied Pulpsaint logo and favicon set)
OWN_ASSETS = {
    PKG / "static" / name
    for name in (
        "logo.svg",
        "favicon.svg",
        "favicon.ico",
        "apple-touch-icon.png",
        "icon-192.png",
        "icon-512.png",
        "site.webmanifest",
    )
}


def _imports(src: str, mods: List[str]) -> List[str]:
    return [m for m in mods if re.search(rf"^\s*(import|from)\s+{re.escape(m)}\b", src, re.M)]


def provenance_state() -> Dict[str, Any]:
    ai, net, assets, fonts_unlicensed = [], [], [], []
    for py in PKG.rglob("*.py"):
        src = py.read_text()
        ai += [f"{py.name}:{m}" for m in _imports(src, AI_MODULES)]
        bad = [m for m in _imports(src, NET_MODULES)]
        if py.name == "server.py":  # the local UI may use the stdlib http server, nothing else
            bad = [m for m in bad if m not in ("socket",)]
        net += [f"{py.name}:{m}" for m in bad]
    for f in PKG.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts and f.suffix.lower() not in ASSET_OK and f not in OWN_ASSETS \
                and PAPER not in f.parents:
            assets.append(str(f.relative_to(REPO)))
    for ttf in (PKG / "fonts").glob("*.ttf"):
        lic = ttf.with_name(ttf.stem.split("-")[0] + "-OFL.txt")
        if not lic.exists() or "Open Font License" not in lic.read_text():
            fonts_unlicensed.append(ttf.name)
    return {"ai_imports": ai, "network_imports": net, "foreign_assets": assets,
            "unlicensed_fonts": fonts_unlicensed, "scanned": True}


def _declared_license(dist: str) -> str:
    m = md.metadata(dist)
    if m.get("License-Expression"):
        return m["License-Expression"]
    cls = [c.split("::")[-1].strip() for c in (m.get_all("Classifier") or []) if c.startswith("License ::")]
    if cls:
        return "; ".join(cls)
    return (m.get("License") or "").strip().splitlines()[0] if m.get("License") else "UNKNOWN"


def license_state() -> Dict[str, Any]:
    deps, copyleft, missing = {}, [], []
    for d in RUNTIME_DEPS:
        try:
            lic = _declared_license(d)
        except md.PackageNotFoundError:
            missing.append(d)
            continue
        deps[d] = lic
        if COPYLEFT.search(lic):
            copyleft.append(f"{d}: {lic}")
    pyproject = (REPO / "pyproject.toml").read_text()
    declared = re.findall(r'^\s*"([A-Za-z0-9_.-]+)[<>=!~ ]', pyproject.split("dependencies = [", 1)[1].split("]", 1)[0], re.M)
    undeclared_check = sorted(set(x.lower() for x in declared) - set(x.lower() for x in RUNTIME_DEPS))
    lic_text = (REPO / "LICENSE").read_text()
    return {"dependency_licenses": deps, "copyleft_deps": copyleft, "missing_deps": missing,
            "unvetted_deps": undeclared_check,
            "license_mit": lic_text.startswith("MIT + NO CLAUDE License (MITNC-1.0)") and "Copyright (c) 2026 Martial Games" in lic_text}


def determinism_state(seeds=(3, 4)) -> Dict[str, Any]:
    import sys
    sys.path.insert(0, str(REPO))
    import numpy as np
    from pulpsaint import Settings, render
    ok = True
    for style in ("print", "cartoon", "pixel"):
        for sd in seeds:
            s = Settings(seed=sd, style=style, layout="sticker", width=240, grid=48)
            a = np.asarray(render(s)[0])
            b = np.asarray(render(s)[0])
            ok = ok and bool(np.array_equal(a, b))
    return {"deterministic": ok}


def review_state() -> Dict[str, Any]:
    p = REPO / "pulpforge" / "review.json"
    if not p.exists():
        return {"gallery_reviewed": False, "review_images": 0, "open_issues": ["no review record"]}
    d = json.loads(p.read_text())
    return {"gallery_reviewed": bool(d.get("gallery_reviewed")), "review_images": int(d.get("images", 0)),
            "open_issues": list(d.get("open_issues", []))}
