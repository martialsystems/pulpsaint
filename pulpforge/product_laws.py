# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""PulpForge laws discovered by GraphForge ``graphforge-gate``.

States come from pulpforge/probe.py, which reads the real repo, so the gate
judges facts rather than a hand-written happy path."""
from __future__ import annotations

from typing import Any, Dict, List


def laws() -> List[Dict[str, Any]]:
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parent
    sys.path[:0] = [str(root.parent), str(root)]
    from pulpforge import probe
    from graphs.provenance_graph import build_graph as provenance
    from graphs.license_graph import build_graph as licence
    from graphs.release_graph import build_graph as release

    rel = {**probe.determinism_state(), **probe.review_state()}
    return [
        {"id": "pulp.no_ai_provenance", "build": provenance, "state": probe.provenance_state(), "allow_decisions": ["allow"]},
        {"id": "pulp.license_clean", "build": licence, "state": probe.license_state(), "allow_decisions": ["allow"]},
        {"id": "pulp.release_ready", "build": release, "state": rel, "allow_decisions": ["allow"]},
    ]
