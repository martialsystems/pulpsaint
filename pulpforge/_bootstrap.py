# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Put GraphForge + PulpForge roots on sys.path."""
from __future__ import annotations

import os
import sys
from pathlib import Path

PULPFORGE_ROOT = Path(__file__).resolve().parent
REPO = PULPFORGE_ROOT.parent
GRAPHFORGE_CANDIDATES = [Path(os.environ["GRAPHFORGE_ROOT"])] if os.environ.get("GRAPHFORGE_ROOT") else []
GRAPHFORGE_CANDIDATES += [Path.home() / "graphforge", REPO.parent / "graphforge"]


def ensure_paths() -> Path:
    for p in (PULPFORGE_ROOT, REPO):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    for gf in GRAPHFORGE_CANDIDATES:
        src = gf / "src"
        if src.is_dir():
            if str(src) not in sys.path:
                sys.path.insert(0, str(src))
            return gf
    try:
        import graphforge  # noqa: F401
        return Path(graphforge.__file__).resolve().parents[1]
    except ImportError as exc:
        raise FileNotFoundError("GraphForge not found. Install the graphforge package "
                                "or set GRAPHFORGE_ROOT.") from exc
