# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""No AI, no network, no foreign art. Catalog id: ``pulp.no_ai_provenance``.

Laws: no ML/AI or network-client imports in the package; the only non-code
files are bundled fonts; every font ships its OFL licence; a scan really ran."""
from __future__ import annotations

from graphs._rail import build_rail


def _check(s):
    v = []
    if not s.get("scanned"):
        v.append("provenance_not_scanned")
    if s.get("ai_imports"):
        v.append("ai_imports:" + ",".join(s["ai_imports"]))
    if s.get("network_imports"):
        v.append("network_imports:" + ",".join(s["network_imports"]))
    if s.get("foreign_assets"):
        v.append("foreign_assets:" + ",".join(s["foreign_assets"]))
    if s.get("unlicensed_fonts"):
        v.append("unlicensed_fonts:" + ",".join(s["unlicensed_fonts"]))
    return v


def build_graph(*, simulate: bool = True):
    del simulate
    return build_rail("pulp.no_ai_provenance", {"scanned": False, "ai_imports": [], "network_imports": [],
                                                "foreign_assets": [], "unlicensed_fonts": []}, _check)
