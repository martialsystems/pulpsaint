# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""MIT + NO CLAUDE License (MITNC-1.0) with the Martial Games copyright notice, permissive deps only. Catalog id: ``pulp.license_clean``."""
from __future__ import annotations

from graphs._rail import build_rail


def _check(s):
    v = []
    if not s.get("license_mit"):
        v.append("license_not_mit_martial_games")
    if s.get("copyleft_deps"):
        v.append("copyleft_deps:" + ";".join(s["copyleft_deps"]))
    if s.get("missing_deps"):
        v.append("deps_not_checked:" + ",".join(s["missing_deps"]))
    if s.get("unvetted_deps"):
        v.append("unvetted_deps:" + ",".join(s["unvetted_deps"]))
    if not s.get("dependency_licenses"):
        v.append("no_dependency_licenses_read")
    return v


def build_graph(*, simulate: bool = True):
    del simulate
    return build_rail("pulp.license_clean", {"license_mit": False, "copyleft_deps": [], "missing_deps": [],
                                             "unvetted_deps": [], "dependency_licenses": {}}, _check)
