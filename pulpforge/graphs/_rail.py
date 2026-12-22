# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""One shape for every PulpForge law: evaluate -> allow | block (fail closed)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Callable, Dict, List

_PF = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_PF.parent), str(_PF)]

from pulpforge._bootstrap import ensure_paths  # noqa: E402

ensure_paths()

from graphforge import END, START, StateGraph, last_value, operator_add  # noqa: E402
from graphforge.state import ChannelSpec, StateSchema  # noqa: E402


def build_rail(name: str, channels: Dict[str, Any], check: Callable[[Dict[str, Any]], List[str]]) -> StateGraph:
    specs = [ChannelSpec(k, last_value, default=v) for k, v in channels.items()]
    specs += [ChannelSpec("rails_ok", last_value, default=False), ChannelSpec("violations", last_value, default=[]),
              ChannelSpec("decision", last_value, default=None), ChannelSpec("events", operator_add, default=[])]
    g = StateGraph(StateSchema.from_specs(specs), name=name)

    def evaluate(state):
        try:
            v = check(state)
        except Exception as exc:  # malformed state fails closed
            v = [f"evaluate_error:{type(exc).__name__}"]
        return {"rails_ok": not v, "violations": v, "events": [{"node": "evaluate", "violations": v}]}

    g.add_node("evaluate", evaluate)
    g.add_node("allow", lambda s: {"decision": "allow", "events": [{"node": "allow"}]})
    g.add_node("block", lambda s: {"decision": "block", "events": [{"node": "block", "violations": s.get("violations")}]})
    g.add_edge(START, "evaluate")
    g.add_conditional_edges("evaluate", lambda s: "ok" if s.get("rails_ok") else "bad", {"ok": "allow", "bad": "block"})
    g.add_edge("allow", END)
    g.add_edge("block", END)
    return g
