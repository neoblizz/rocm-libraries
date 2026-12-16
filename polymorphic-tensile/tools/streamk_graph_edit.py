#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: streamk_graph_edit.py <policy-edges|dispatch|edit> [--json OUT.json] [--repo DIR]

Graph-edit view of Stream-K / work stealing (case study 2), on top of
graph/param-graph.json. CPU-only: it reads the generator source with `ast` and a
curated host-side table; it never builds or runs anything.

Two gaps in the v1 parameter graph motivate it.

1. Policy-mediated constraints are invisible. param_graph_build.py attributes a
   `reject(...)` to the parameters *named* in its innermost two enclosing tests
   (param_graph_build.py:556-574). The whole persistent / Stream-K validity block
   is guarded by helper predicates -- `isPersistent(state)`, `isStreamK(state)`,
   `hasDynamicAssignment(state)`, ... (ExecutionPolicy.py:74-112) -- which name no
   parameter, so `param_graph_query.py blast WorkAssignment` returns 0 reachable
   parameters even though Solution.py rejects a dozen combinations under them.
   `policy-edges` recovers those edges by treating a predicate call as a reference
   to (TileProcessingStrategy, WorkAssignment).

2. The decisive constraints of this edit are not generator parameters at all.
   Whether a shipped Stream-K solution is ever *reached* is decided by the library
   row's PerfMetric, by an origami arch gate, by an API attribute and by a runtime
   XCD check. `dispatch` adds those as nodes of a dispatch layer.

Commands:
  policy-edges  Recovered constraint/derivation edges for the execution-policy nodes.
  dispatch      The host/dispatch-layer nodes and edges (curated, each with file:line).
  edit          "Enable work stealing on gfx942" as a graph edit: nodes added,
                edges rewired, constraints touched, parameters that co-vary.

Examples:
  ./streamk_graph_edit.py policy-edges
  ./streamk_graph_edit.py edit --json ../graph/streamk-graph-edit.json
"""

import argparse
import ast
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TL = "projects/hipblaslt/tensilelite/tensilelite"

# ExecutionPolicy.py:74-112 - predicates that read the execution policy without
# naming a tuning parameter. Mapping each to the nodes it actually reads is what
# recovers the missing edges.
POLICY_PREDICATES = {
    "isPersistent": ["TileProcessingStrategy"],
    "isPersistentDataParallel": ["TileProcessingStrategy"],
    "isStreamK": ["TileProcessingStrategy"],
    "isStreamKSpatialCluster": ["TileProcessingStrategy", "WorkAssignment", "ClusterDim"],
    "hasStaticAssignment": ["TileProcessingStrategy", "WorkAssignment"],
    "hasDynamicAssignment": ["WorkAssignment"],
    "hasHybridAssignment": ["WorkAssignment"],
    "hasDynamicPath": ["WorkAssignment"],
    "requiresPartialReduction": ["TileProcessingStrategy", "StreamKAtomic"],
    "streamKCluster": ["TileProcessingStrategy", "WorkAssignment", "ClusterDim"],
    "persistentSpatialCluster": ["TileProcessingStrategy", "ClusterDim"],
}

SOURCES = [
    f"{TL}/SolutionStructs/Solution.py",
    f"{TL}/Components/WorkAssignment.py",
    f"{TL}/Components/StreamK.py",
]

# Curated dispatch-layer nodes. Each is a decision that stands between a shipped
# Stream-K solution and a GEMM actually running on it. None of them is a
# TensileLite tuning parameter, so none appears in graph/param-graph.json.
DISPATCH_NODES = [
    {
        "id": "LogicRow.PerfMetric",
        "kind": "library-placement",
        "values": ["DeviceEfficiency", "ExperimentalStreamK", "ExperimentalMLP"],
        "at": "projects/hipblaslt/tensilelite/include/Tensile/ExactLogicLibrary.hpp:88,114,203,309",
        "note": "A library row whose PerfMetric is ExperimentalStreamK is skipped by "
                "ExactLogicLibrary unless TENSILE_SOLUTION_SELECTION_METHOD == 2 "
                "(Debug.cpp:250-252, ContractionProblem.hpp:1250-1262). Every gfx942 "
                "Stream-K logic file carries exactly that PerfMetric.",
    },
    {
        "id": "origami.select_hybrid_mode",
        "kind": "host-heuristic",
        "values": ["static_", "dynamic"],
        "at": "shared/origami/src/origami/streamk.cpp:573-609",
        "note": "Picks the SK3/SK4 sub-path of a Hybrid kernel. Line 579: any arch "
                "other than gfx950 returns static_ unconditionally. Thresholds in "
                "origami/heuristics.hpp:347-351 (MIN_TILES_FOR_DYNAMIC=360, "
                "MAX_OCCUPANCY_FOR_DYNAMIC=3, MIN_TILES_PER_CU_FOR_DYNAMIC=1.9).",
    },
    {
        "id": "api.streamKTileSchedulingMode",
        "kind": "runtime-arg",
        "values": ["OFF(0)", "ON(1)", "AUTO(2)"],
        "at": "projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:6276-6305",
        "note": "ON forces the dynamic sub-mode without consulting origami; OFF uses "
                "the heuristic only when smCountTarget > 0; AUTO always consults it. "
                "TENSILE_PERSISTENT_HYBRID_FORCE_MODE / TENSILE_STREAMK5_FORCE_MODE "
                "override both (Debug.cpp:324-332).",
    },
    {
        "id": "device.NUM_XCD",
        "kind": "device-property",
        "at": "projects/hipblaslt/tensilelite/src/StreamK.cpp:208-217",
        "note": "queueUnsupported(): a dynamic-queue solution is excluded from "
                "selection unless the runtime NUM_XCD is a power of two AND equals the "
                "baked per-XCD queue count (origami get_default_num_xcds: 8 for "
                "gfx942/gfx950, hardware.cpp:229-245). MI300A (6 XCDs) and any "
                "partitioned 8-XCD part fail it.",
    },
    {
        "id": "archCaps.NumXCD",
        "kind": "codegen-cap",
        "at": "projects/hipblaslt/tensilelite/rocisa/rocisa/include/hardware_caps.hpp:621",
        "note": "Baked queue count: 8 on gfx942/gfx950, 1 everywhere else. With one "
                "queue the next-neighbour steal targets the stealer's own queue, so "
                "WorkQueueStealing is structurally inert outside those two archs.",
    },
    {
        "id": "asmCaps.HasSAtomic",
        "kind": "codegen-cap",
        "at": f"{TL}/SolutionStructs/Solution.py:3442-3446",
        "note": "The steal path emits s_atomic_inc with no vector fallback, so work "
                "stealing is rejected at codegen on archs without scalar atomics "
                "(gfx1250). The ordinary dynamic-queue fetch does have a vector "
                "fallback (WorkAssignment.py:366-410).",
    },
    {
        "id": "InternalArgsSupport.arrivalFixup",
        "kind": "kernel-capability",
        "at": "projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:7988-7991",
        "note": "Gates allowSplit in the dynamic decomposition; without it every tile "
                "stays whole and the dynamic queue only rebalances whole tiles.",
    },
]

DISPATCH_EDGES = [
    ("LogicRow.PerfMetric", "TileProcessingStrategy", "reachability",
     "gfx942 ships every Stream-K solution in rows whose PerfMetric is "
     "ExperimentalStreamK; gfx950 ships them under DeviceEfficiency."),
    ("origami.select_hybrid_mode", "WorkAssignment", "reachability",
     "Only reached for WorkAssignment=Hybrid; returns static_ on every arch but gfx950."),
    ("api.streamKTileSchedulingMode", "origami.select_hybrid_mode", "control",
     "ON bypasses the heuristic; OFF+smCountTarget<=0 bypasses it the other way."),
    ("device.NUM_XCD", "WorkAssignment", "validity",
     "DynamicWorkQueue/Hybrid-dynamic solutions are excluded when NUM_XCD != baked count."),
    ("archCaps.NumXCD", "WorkQueueStealing", "codegen",
     "Queue count and the steal topology; 1 queue makes the steal a self-steal."),
    ("asmCaps.HasSAtomic", "WorkQueueStealing", "validity",
     "Rejection at codegen time without scalar atomics."),
    ("InternalArgsSupport.arrivalFixup", "WorkAssignment", "capability",
     "Decides whether the dynamic path may split tiles at all."),
]


def _state_names(node):
    """Parameter names read as state[...] / kernel[...] inside an expression."""
    out = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Subscript) and isinstance(sub.value, ast.Name) \
                and sub.value.id in ("state", "kernel"):
            key = sub.slice
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                out.add(key.value)
    return out


def _predicate_nodes(node):
    """Execution-policy nodes an expression reads through a helper predicate."""
    out = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            fn = getattr(sub.func, "id", None) or getattr(sub.func, "attr", None)
            if fn in POLICY_PREDICATES:
                out.update(POLICY_PREDICATES[fn])
    return out


def _reason(call):
    for arg in call.args[2:]:
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return arg.value
        if isinstance(arg, ast.BinOp) and isinstance(arg.left, ast.Constant):
            return str(arg.left.value)
        if isinstance(arg, ast.JoinedStr):
            return "".join(v.value for v in arg.values if isinstance(v, ast.Constant))
    return ""


def scan(repo):
    """Recovered edges: (policy node, other node, kind, site, reason)."""
    edges = []
    for rel in SOURCES:
        path = Path(repo) / rel
        if not path.is_file():
            print(f"[skip] {rel} not found", file=sys.stderr)
            continue
        tree = ast.parse(path.read_text(), filename=str(path))
        parents = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                parents[child] = node

        def tests_of(node):
            """Every enclosing `if` test, outermost last (no two-test cap)."""
            out = []
            cur = node
            while cur in parents:
                parent = parents[cur]
                if isinstance(parent, ast.If) and cur in parent.body:
                    out.append(parent.test)
                cur = parent
            return out

        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "reject":
                guards = tests_of(node)
                policy = set()
                named = set()
                for t in guards:
                    policy |= _predicate_nodes(t)
                    named |= _state_names(t)
                if not policy:
                    continue
                named -= policy
                reason = _reason(node)[:220]
                site = f"{rel}:{node.lineno}"
                for p in sorted(policy):
                    for other in sorted(named) or ["(policy-only)"]:
                        edges.append((p, other, "constraint", site, reason))
            if isinstance(node, ast.Assign):
                dsts = set()
                for t in node.targets:
                    dsts |= _state_names(t)
                if not dsts:
                    continue
                policy = set()
                for t in tests_of(node):
                    policy |= _predicate_nodes(t)
                if not policy:
                    continue
                site = f"{rel}:{node.lineno}"
                try:
                    val = ast.unparse(node.value)
                except Exception:  # pragma: no cover
                    val = "?"
                for p in sorted(policy):
                    for dst in sorted(dsts):
                        edges.append((p, dst, "derivation", site,
                                      f"forced to {val} under the policy guard"))
    return edges


def cmd_policy_edges(args):
    edges = scan(args.repo)
    by_pair = defaultdict(list)
    for src, dst, kind, site, reason in edges:
        by_pair[(src, dst, kind)].append((site, reason))
    print("# Execution-policy edges the v1 graph build misses\n")
    print("Recovered by treating an ExecutionPolicy predicate call as a read of the")
    print("policy nodes (see this file's docstring). `param_graph_query.py blast")
    print("WorkAssignment` reports 0 reachable parameters without them.\n")
    for kind in ("constraint", "derivation"):
        pairs = sorted(k for k in by_pair if k[2] == kind)
        print(f"## {kind} edges ({len(pairs)})\n")
        print("| policy node | parameter | sites | first reason |")
        print("|---|---|---:|---|")
        for src, dst, _k in pairs:
            ev = by_pair[(src, dst, _k)]
            print(f"| {src} | {dst} | {len(ev)} | {ev[0][1][:110]} ({ev[0][0]}) |")
        print()
    return edges


def cmd_dispatch(args):
    print("# Dispatch-layer nodes (not TensileLite tuning parameters)\n")
    print("| node | kind | where | what it decides |")
    print("|---|---|---|---|")
    for n in DISPATCH_NODES:
        print(f"| `{n['id']}` | {n['kind']} | {n['at']} | {n['note']} |")
    print("\n## Dispatch edges\n")
    print("| from | to | kind | why |")
    print("|---|---|---|---|")
    for src, dst, kind, why in DISPATCH_EDGES:
        print(f"| `{src}` | `{dst}` | {kind} | {why} |")
    print()


def cmd_edit(args):
    edges = scan(args.repo)
    touched = sorted({dst for src, dst, kind, _s, _r in edges
                      if kind == "constraint" and dst != "(policy-only)"})
    forced = sorted({(dst, reason) for src, dst, kind, _s, reason in edges
                     if kind == "derivation"})
    print("# Graph edit: enable work stealing on gfx942\n")
    print("## The edit, in graph terms\n")
    for line in EDIT_STEPS:
        print(f"- {line}")
    print("\n## Constraints the edit touches (recovered policy edges)\n")
    print(", ".join(f"`{t}`" for t in touched) or "(none)")
    print("\n## Parameters the policy guard forces (co-vary by construction)\n")
    for dst, reason in forced:
        print(f"- `{dst}`: {reason}")
    print("\n## Dispatch-layer conditions that must all hold\n")
    for n in DISPATCH_NODES:
        print(f"- `{n['id']}` ({n['at']})")
    if args.json:
        out = {
            "schema": "polymorphic-tensile/streamk-graph-edit/1",
            "generated_by": "polymorphic-tensile/tools/streamk_graph_edit.py",
            "overlay_of": "polymorphic-tensile/graph/param-graph.json",
            "edit": {
                "name": "enable-work-stealing-gfx942",
                "steps": EDIT_STEPS,
            },
            "recovered_policy_edges": [
                {"src": s, "dst": d, "kind": k, "at": site, "reason": r}
                for s, d, k, site, r in edges
            ],
            "dispatch_nodes": DISPATCH_NODES,
            "dispatch_edges": [
                {"src": s, "dst": d, "kind": k, "reason": r}
                for s, d, k, r in DISPATCH_EDGES
            ],
        }
        path = Path(args.json)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
        print(f"\n[wrote] {os.path.relpath(path, REPO)} "
              f"({len(edges)} recovered edges, {len(DISPATCH_NODES)} dispatch nodes)",
              file=sys.stderr)


EDIT_STEPS = [
    "ADD NODE `WorkQueueStealing=1` on the gfx942 solutions that can carry it. The node "
    "already exists in the generator (ValidParameters.py:989-999) and is 0 in every shipped "
    "solution of every arch.",
    "PRECONDITION, not satisfied today: WorkQueueStealing is valid only with "
    "WorkAssignment in {DynamicWorkQueue, Hybrid} (Solution.py:3420-3422). gfx942 ships "
    "StreamK/StaticGrid only, so the edit first has to REWIRE the WorkAssignment edge of "
    "the affected solutions from StaticGrid to Hybrid -- a codegen change, not a runtime one.",
    "KERNEL IDENTITY: WorkAssignment and WorkQueueStealing are part of the kernel name "
    "(Naming.py:234-237), unlike StaggerU (an internal arg, Naming.py:81-91). The edit "
    "therefore creates NEW code objects; it cannot be applied to a shipped library by "
    "flipping a runtime argument.",
    "REWIRE SELECTION: on gfx942 every Stream-K logic row carries PerfMetric "
    "ExperimentalStreamK, so it is skipped unless TENSILE_SOLUTION_SELECTION_METHOD=2 "
    "(ExactLogicLibrary.hpp:88). The edit must either move those rows to DeviceEfficiency "
    "or add the new solutions to the GridBased rows.",
    "REWIRE THE HOST HEURISTIC: a Hybrid kernel only takes its dynamic (queue) sub-path "
    "when origami's select_hybrid_mode returns dynamic, and that function returns static_ "
    "for every arch but gfx950 (streamk.cpp:579-580). Without this edge, a Hybrid gfx942 "
    "kernel would run its SK3 arm and the stealing code would be dead.",
    "GUARD: the runtime excludes dynamic-queue solutions when NUM_XCD != 8 "
    "(StreamK.cpp:208-217), so the edit is valid only on an unpartitioned 8-XCD MI300X.",
]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["policy-edges", "dispatch", "edit"])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--json", default=None)
    args = ap.parse_args()
    {"policy-edges": cmd_policy_edges, "dispatch": cmd_dispatch, "edit": cmd_edit}[
        args.command](args)


if __name__ == "__main__":
    main()
