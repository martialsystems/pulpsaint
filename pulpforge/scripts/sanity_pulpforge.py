#!/usr/bin/env python3
# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Sanity: GraphForge importable, PulpForge laws allow the real repo, unit tests pass."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PF = REPO / "pulpforge"
sys.path[:0] = [str(REPO), str(PF)]


def main() -> int:
    from pulpforge._bootstrap import ensure_paths

    gf = ensure_paths()
    import graphforge
    from graphforge.product_law import require_law

    print(f"graphforge {getattr(graphforge, '__version__', '?')} @ {gf}")
    from pulpforge.product_laws import laws

    bad = 0
    for law in laws():
        res = require_law(law["build"](), dict(law["state"]), allow_decisions=law["allow_decisions"],
                          law_id=law["id"], thread_id=f"sanity_{law['id']}", raise_error=False)
        ok = getattr(res, "ok", bool(res))
        print(f"{law['id']}: {'OK' if ok else 'BLOCKED ' + str(getattr(res, 'violations', ''))}")
        bad += 0 if ok else 1
    if bad:
        return 2
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", str(PF / "tests")], cwd=str(REPO), check=False)
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main())
