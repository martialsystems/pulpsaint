# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Release / push gate. Catalog id: ``pulp.release_ready``.

Laws: output is deterministic; a person (or agent) actually looked at a
gallery of at least 24 images and logged no open issues before samples ship."""
from __future__ import annotations

from graphs._rail import build_rail


def _check(s):
    v = []
    if not s.get("deterministic"):
        v.append("not_deterministic")
    if not s.get("gallery_reviewed"):
        v.append("gallery_not_reviewed")
    if int(s.get("review_images") or 0) < 24:
        v.append("gallery_too_small")
    if s.get("open_issues"):
        v.append("open_issues:" + ";".join(map(str, s["open_issues"])))
    return v


def build_graph(*, simulate: bool = True):
    del simulate
    return build_rail("pulp.release_ready", {"deterministic": False, "gallery_reviewed": False, "review_images": 0,
                                             "open_issues": []}, _check)
