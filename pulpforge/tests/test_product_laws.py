# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""PulpForge laws: legal states allow, illegal ones fail closed."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PF = REPO / "pulpforge"
sys.path[:0] = [str(REPO), str(PF)]

from pulpforge._bootstrap import ensure_paths  # noqa: E402

ensure_paths()

from graphforge.product_law import LawBlockedError, require_law  # noqa: E402

from graphs.license_graph import build_graph as licence  # noqa: E402
from graphs.provenance_graph import build_graph as provenance  # noqa: E402
from graphs.release_graph import build_graph as release  # noqa: E402
from pulpforge import probe  # noqa: E402

GOOD_PROV = {"scanned": True, "ai_imports": [], "network_imports": [], "foreign_assets": [], "unlicensed_fonts": []}
GOOD_LIC = {"license_mit": True, "copyleft_deps": [], "missing_deps": [], "unvetted_deps": [],
            "dependency_licenses": {"numpy": "BSD-3-Clause"}}
GOOD_REL = {"deterministic": True, "gallery_reviewed": True, "review_images": 32, "open_issues": []}


def allow(g, state, law_id):
    require_law(g, state, allow_decisions=["allow"], law_id=law_id, raise_error=True, audit=False)


def blocked(g, state, law_id):
    with pytest.raises(LawBlockedError):
        allow(g, state, law_id)


def test_good_states_allow():
    allow(provenance(), GOOD_PROV, "t.prov")
    allow(licence(), GOOD_LIC, "t.lic")
    allow(release(), GOOD_REL, "t.rel")


@pytest.mark.parametrize("patch", [{"ai_imports": ["x.py:torch"]}, {"network_imports": ["x.py:requests"]},
                                   {"foreign_assets": ["pulpsaint/stock.jpg"]}, {"unlicensed_fonts": ["A.ttf"]},
                                   {"scanned": False}])
def test_provenance_blocks(patch):
    blocked(provenance(), {**GOOD_PROV, **patch}, "t.prov.block")


@pytest.mark.parametrize("patch", [{"license_mit": False}, {"copyleft_deps": ["foo: LGPL-3.0"]},
                                   {"missing_deps": ["numpy"]}, {"unvetted_deps": ["cairosvg"]},
                                   {"dependency_licenses": {}}])
def test_license_blocks(patch):
    blocked(licence(), {**GOOD_LIC, **patch}, "t.lic.block")


@pytest.mark.parametrize("patch", [{"deterministic": False}, {"gallery_reviewed": False}, {"review_images": 10},
                                   {"open_issues": ["muddy colours on #105"]}])
def test_release_blocks(patch):
    blocked(release(), {**GOOD_REL, **patch}, "t.rel.block")


def test_empty_state_fails_closed():
    for g in (provenance(), licence(), release()):
        blocked(g, {}, "t.empty")


def test_probe_reads_the_real_repo():
    p = probe.provenance_state()
    assert p["scanned"] and not p["ai_imports"] and not p["network_imports"] and not p["foreign_assets"]
    lic = probe.license_state()
    assert lic["license_mit"] and not lic["copyleft_deps"] and set(lic["dependency_licenses"]) == set(probe.RUNTIME_DEPS)


def test_copyleft_detector():
    assert probe.COPYLEFT.search("LGPL-3.0-or-later")
    assert probe.COPYLEFT.search("GNU General Public License v3")
    assert not probe.COPYLEFT.search("BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0")
    assert not probe.COPYLEFT.search("MIT-CMU")
