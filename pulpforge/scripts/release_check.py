#!/usr/bin/env python3
# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Run before pushing or shipping samples: every PulpForge law must allow,
or this exits non-zero (fail closed). Usage: python3 pulpforge/scripts/release_check.py"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "pulpforge")]


def main() -> int:
    from pulpforge._bootstrap import ensure_paths
    ensure_paths()
    from graphforge.product_law import LawBlockedError, require_law
    from pulpforge.product_laws import laws
    try:
        for law in laws():
            require_law(law["build"](), dict(law["state"]), allow_decisions=law["allow_decisions"],
                        law_id=law["id"], thread_id=f"release_{law['id']}", raise_error=True)
            print(f"allow  {law['id']}")
    except LawBlockedError as exc:
        print(f"BLOCK  {exc}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
