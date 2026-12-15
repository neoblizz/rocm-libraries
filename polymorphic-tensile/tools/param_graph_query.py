#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: param_graph_query.py <command> [args]   (graph: polymorphic-tensile/graph/param-graph.json)

Query the TensileLite tuning-parameter graph.

  show <param>              Everything about one parameter: definition, default,
                            allowed values, shipped distribution per arch, and
                            every edge grouped by kind.
  touches <param>           "What does changing <param> touch?" -- its neighbours
                            ranked by how hard the coupling is
                            (constraint > derivation > codegen > empirical).
  blast <param> [--depth N] Transitive closure over constraint+derivation edges:
                            the parameters a change can reach, with the path.
  subsystem [name]          List parameters by subsystem, or one subsystem's table.
  pairs [--kind K] [--top N]  Strongest edges of a kind across the whole graph.
  shipped <param>           Per-arch value distribution for one parameter.
  formula <param>           How the generator computes a derived field: the symbolic
                            right-hand side of each assignment site, with its guard.
  reads <param>             Every kernel-generation function that reads the parameter,
                            grouped by file -- the "which codegen functions" view.
  impact <param>=<value>    "If I force <param> to <value>, what does it cost?" Per arch:
                            how many shipped solutions currently disagree and so would
                            change, plus the parameters that must be re-examined with it,
                            ranked by how hard the coupling is.
  stats                     Graph size, coverage and edge-kind counts.

Examples:
  ./param_graph_query.py touches StaggerU
  ./param_graph_query.py blast StaggerU --depth 2
  ./param_graph_query.py pairs --kind empirical --top 20
  ./param_graph_query.py subsystem streamk
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

DEFAULT_GRAPH = Path(__file__).resolve().parents[1] / "graph" / "param-graph.json"

# How hard a coupling is. A constraint can make a solution invalid; an empirical
# edge only says two knobs moved together in the shipped library.
KIND_RANK = {"constraint": 0, "derivation": 1, "codegen": 2, "empirical": 3}


def load(path):
    with open(path) as fh:
        return json.load(fh)


def neighbours(graph):
    adj = defaultdict(list)
    for e in graph["edges"]:
        adj[e["src"]].append((e["dst"], e))
        if not e["directed"]:
            adj[e["dst"]].append((e["src"], e))
        else:
            adj[e["dst"]].append((e["src"], e))  # reverse lookup keeps `touches` symmetric
    return adj


def require(graph, name):
    if name not in graph["nodes"]:
        close = [n for n in graph["nodes"] if name.lower() in n.lower()]
        print(f"no such parameter: {name}", file=sys.stderr)
        if close:
            print("did you mean: " + ", ".join(sorted(close)[:12]), file=sys.stderr)
        sys.exit(2)
    return graph["nodes"][name]


def fmt_values(values):
    if isinstance(values, dict):
        return f"{values['count']} values, e.g. {', '.join(values['sample'][:8])} ..."
    if isinstance(values, list):
        return ", ".join(values)
    return str(values)


def cmd_show(graph, args):
    node = require(graph, args.param)
    print(f"# {node['id']}  [{node['kind']}, subsystem: {node['subsystem']}]")
    print(f"defined at : {node.get('defined_at')}")
    print(f"default    : {node.get('default')}   ({node.get('default_at')})")
    print(f"values     : {fmt_values(node.get('values'))}")
    if node.get("note"):
        import textwrap
        print("NOTE       : " + textwrap.fill(node["note"], 76,
                                               subsequent_indent=" " * 13).lstrip())
    refs = node.get("codegen_refs") or []
    fns = node.get("codegen_functions") or []
    total_fns = node.get("n_codegen_functions", len(fns))
    print(f"codegen    : {len(refs)} file(s), {total_fns} function(s)")
    limit = args.max_functions if getattr(args, "max_functions", None) else 12
    for f in fns[:limit]:
        print(f"             {f}")
    if total_fns > min(len(fns), limit):
        print(f"             ... {total_fns - min(len(fns), limit)} more "
              f"(--max-functions N to show more)")
    if node.get("derived_from"):
        print(f"derived from: {', '.join(node['derived_from'])}")
    if node.get("derives"):
        print(f"derives     : {', '.join(node['derives'])}")
    rules = node.get("rejection_rules") or []
    if rules:
        total = node.get("n_rejection_rules", len(rules))
        print(f"rejected by : {total} rule(s)")
        for r in rules[:8]:
            print(f"             {r['at']}")
            if r["reason"]:
                print(f"               \"{r['reason'][:90]}\"")
        if total > min(len(rules), 8):
            print(f"             ... {total - min(len(rules), 8)} more "
                  f"(param_graph_query.py touches {node['id']} --kind constraint)")
    if node.get("shipped"):
        print("\nshipped logic:")
        for arch, s in sorted(node["shipped"].items()):
            top = ", ".join(f"{v}={c}" for v, c in list(s["top"].items())[:5])
            print(f"  {arch:14s} n={s['n']:7d} distinct={s['distinct']:3d} "
                  f"H={s['entropy_bits']:6.3f} explicit={s['explicit_frac']}  {top}")
    cmd_touches(graph, argparse.Namespace(param=args.param, kind=None, top=200,
                                          quiet=True))


def cmd_reads(graph, args):
    """Every generator function that reads a parameter."""
    node = require(graph, args.param)
    fns = node.get("codegen_functions") or []
    total = node.get("n_codegen_functions", len(fns))
    if not fns:
        print(f"{args.param}: no kernel-generation function reads it")
        return
    print(f"# functions reading {args.param} ({total}"
          + (f", showing {len(fns)}" if total > len(fns) else "") + ")")
    by_file = defaultdict(list)
    for entry in fns:
        loc, _, fn = entry.partition(" ")
        path, _, line = loc.rpartition(":")
        by_file[path].append((int(line), fn))
    for path in sorted(by_file):
        print(f"\n{path}")
        for line, fn in sorted(by_file[path]):
            print(f"  :{line:<6} {fn}")


def cmd_touches(graph, args):
    name = args.param
    require(graph, name)
    by_kind = defaultdict(list)
    for e in graph["edges"]:
        if name not in (e["src"], e["dst"]):
            continue
        if args.kind and e["kind"] != args.kind:
            continue
        other = e["dst"] if e["src"] == name else e["src"]
        by_kind[e["kind"]].append((other, e))
    if not getattr(args, "quiet", False):
        print(f"# what {name} touches")
    for kind in sorted(by_kind, key=lambda k: KIND_RANK.get(k, 9)):
        items = by_kind[kind]
        print(f"\n## {kind} ({len(items)})")
        for other, e in sorted(items, key=lambda it: -it[1]["weight"])[:args.top]:
            ev = e["evidence"][0]
            if kind == "constraint":
                detail = f"{ev.get('at')}  {ev.get('reason', '')[:88]}"
            elif kind == "derivation":
                arrow = "->" if e["src"] == name else "<-"
                detail = f"{arrow} {ev.get('at')}"
                if ev.get("via"):
                    detail += f"  via {ev['via'].split(' defined')[0]}"
            elif kind == "codegen":
                detail = f"{ev.get('count')} shared functions, e.g. {ev['functions'][0]}"
            else:
                # Rank by the conditional figure where we have it: the pooled one
                # is inflated by problem-class structure.
                best = max(e["evidence"],
                           key=lambda x: x.get("nmi_cond", x.get("nmi", 0)))
                detail = f"NMI {best['nmi']:.3f}"
                if "nmi_cond" in best:
                    detail += (f" -> {best['nmi_cond']:.3f} conditional "
                               f"[{best['verdict']}]")
                detail += f" on {best['arch']} (n={best['n']}, {len(e['evidence'])} arch(s))"
            print(f"  {other:34s} {detail}")


def cmd_blast(graph, args):
    """Transitive reach over the hard edges only: what a change can invalidate."""
    hard = defaultdict(set)
    where = {}
    for e in graph["edges"]:
        if e["kind"] not in ("constraint", "derivation"):
            continue
        pairs = [(e["src"], e["dst"])]
        if not e["directed"]:
            pairs.append((e["dst"], e["src"]))
        for a, b in pairs:
            hard[a].add(b)
            where.setdefault((a, b), (e["kind"], e["evidence"][0].get("at")))

    require(graph, args.param)
    seen = {args.param: (0, None)}
    frontier = [args.param]
    for depth in range(1, args.depth + 1):
        nxt = []
        for cur in frontier:
            for nb in sorted(hard.get(cur, ())):
                if nb in seen:
                    continue
                seen[nb] = (depth, (cur, *where[(cur, nb)]))
                nxt.append(nb)
        frontier = nxt
        if not frontier:
            break

    print(f"# parameters reachable from {args.param} over constraint/derivation edges "
          f"(depth <= {args.depth})")
    for depth in range(1, args.depth + 1):
        at_depth = sorted(n for n, (d, _) in seen.items() if d == depth)
        if not at_depth:
            continue
        print(f"\n## depth {depth} ({len(at_depth)})")
        for n in at_depth:
            via, kind, at = seen[n][1]
            print(f"  {n:34s} via {via} [{kind}] {at}")
    print(f"\ntotal reached: {len(seen) - 1}")


def cmd_subsystem(graph, args):
    groups = defaultdict(list)
    for node in graph["nodes"].values():
        if args.name and node["subsystem"] != args.name:
            continue
        groups[node["subsystem"]].append(node)
    if not groups:
        print(f"no such subsystem: {args.name}", file=sys.stderr)
        print("known: " + ", ".join(sorted({n["subsystem"]
                                            for n in graph["nodes"].values()})),
              file=sys.stderr)
        sys.exit(2)
    for sub in sorted(groups):
        nodes = sorted(groups[sub], key=lambda n: (n["kind"] != "tunable", n["id"]))
        print(f"\n## {sub} ({len(nodes)})")
        for n in nodes:
            tag = "" if n["kind"] == "tunable" else " (derived)"
            print(f"  {n['id']:38s} default={str(n.get('default')):>10s}{tag}  "
                  f"{n.get('defined_at') or ''}")


def cmd_pairs(graph, args):
    edges = [e for e in graph["edges"] if not args.kind or e["kind"] == args.kind]
    if args.kind == "empirical":
        edges.sort(key=lambda e: -max(x.get("nmi_cond", x.get("nmi", 0))
                                      for x in e["evidence"]))
    else:
        edges.sort(key=lambda e: -e["weight"])
    print(f"# strongest {args.kind or 'all'} edges")
    for e in edges[:args.top]:
        if e["kind"] == "empirical":
            best = max(e["evidence"], key=lambda x: x.get("nmi_cond", x.get("nmi", 0)))
            extra = f"NMI {best['nmi']:.3f}"
            if "nmi_cond" in best:
                extra += f" -> {best['nmi_cond']:.3f} cond [{best['verdict']}]"
            extra += f" ({best['arch']})"
        elif e["kind"] == "constraint":
            extra = e["evidence"][0].get("reason", "")[:70]
        else:
            extra = f"weight {e['weight']}"
        print(f"  {e['src']:32s} {e['dst']:32s} {e['kind']:11s} {extra}")


def cmd_shipped(graph, args):
    node = require(graph, args.param)
    if not node.get("shipped"):
        print(f"{args.param}: not present in any shipped logic analysed")
        return
    print(f"# {args.param} in shipped logic")
    for arch, s in sorted(node["shipped"].items()):
        print(f"\n## {arch}  (n={s['n']}, distinct={s['distinct']}, "
              f"entropy={s['entropy_bits']} bits, explicitly set in "
              f"{s['explicit_frac']:.1%} of solutions)")
        total = sum(s["top"].values())
        for v, c in s["top"].items():
            print(f"  {v:>22s} {c:8d}  {c / max(total, 1):6.1%}")


def cmd_impact(graph, args):
    """Scope a proposed parameter change against the shipped libraries.

    The graph answers "what does X touch" in parameters; this answers it in
    solutions, which is the number that decides whether a change is a logic edit
    or a retuning campaign.
    """
    if "=" not in args.assignment:
        print("expected <param>=<value>, e.g. StaggerU=0", file=sys.stderr)
        sys.exit(2)
    name, _, want = args.assignment.partition("=")
    node = require(graph, name)
    want = want.strip()

    print(f"# impact of forcing {name} = {want}")
    if node.get("note"):
        # Some parameters cannot be read from their own counts alone -- the
        # execution-policy trio and WorkQueueStealing in particular. Surfacing
        # the node's caveat here is the whole point of having recorded it.
        import textwrap
        print("\n> **Read the caveat first.** "
              + textwrap.fill(node["note"], 76, subsequent_indent="> ").lstrip())
    shipped = node.get("shipped") or {}
    if not shipped:
        print(f"\n{name} does not appear in any shipped logic analysed, so no solution "
              f"changes value; only the code couplings below apply.")
    else:
        print("\n## shipped solutions that would change value\n")
        print("| arch | solutions carrying the key | already at this value | would change | share |")
        print("|---|---:|---:|---:|---:|")
        tot_all = tot_change = 0
        truncated = []
        for arch, s in sorted(shipped.items()):
            n = s["n"]
            at = s["top"].get(want, 0)
            # "top" is capped when a parameter has many values; say so rather
            # than silently reporting an inflated change count.
            if s["distinct"] > len(s["top"]):
                truncated.append(arch)
            change = n - at
            tot_all += n
            tot_change += change
            print(f"| {arch} | {n} | {at} | {change} | {change / n:.1%} |")
        print(f"| **total** | {tot_all} | {tot_all - tot_change} | {tot_change} | "
              f"{tot_change / max(tot_all, 1):.1%} |")
        if want not in {v for s in shipped.values() for v in s["top"]}:
            print(f"\nNote: `{want}` is not among the values any sampled arch ships, so "
                  f"every solution would change. Check it is a legal value: "
                  f"{fmt_values(node.get('values'))}")
        if truncated:
            print(f"\nNote: value lists are capped, so the 'already at this value' column "
                  f"is a lower bound (and 'would change' an upper bound) for: "
                  f"{', '.join(truncated)}.")

    print("\n## parameters to re-examine with it\n")
    print("Ranked by how hard the coupling is. A constraint can invalidate a solution "
          "outright; a derivation means the value is recomputed; an empirical edge only "
          "says the two moved together in a library that was tuned.\n")
    by_kind = defaultdict(list)
    for e in graph["edges"]:
        if name not in (e["src"], e["dst"]):
            continue
        other = e["dst"] if e["src"] == name else e["src"]
        by_kind[e["kind"]].append((other, e))
    for kind in sorted(by_kind, key=lambda k: KIND_RANK.get(k, 9)):
        items = by_kind[kind]
        names = sorted({o for o, _ in items})
        print(f"- **{kind}** ({len(names)}): " + ", ".join(f"`{x}`" for x in names[:18])
              + (" ..." if len(names) > 18 else ""))
    print("\nFor the evidence behind each, run: "
          f"param_graph_query.py touches {name}")


def cmd_formula(graph, args):
    node = require(graph, args.param)
    sites = node.get("derivation_sites")
    if not sites:
        print(f"{args.param}: no recorded assignment site "
              f"(it is {'a tunable input' if node['kind'] == 'tunable' else 'set elsewhere'})")
        return
    total = node.get("n_derivation_sites", len(sites))
    print(f"# how {args.param} is computed  ({total} assignment site(s)"
          + (f", showing {len(sites)}" if total > len(sites) else "") + ")")
    pf = node.get("pure_formula")
    if pf:
        print(f"\nprimary arithmetic form: {pf['expr']}")
        if pf["guard"]:
            print(f"  when: {pf['guard']}")
        print(f"  at: {pf['at']}")
        if pf["exclusive"]:
            print("  this is the field's only assignment site")
    print()
    for s in sites:
        op = s.get("op", "=")
        tag = ("arithmetic" if s["pure"] else
               "mutation  " if op != "=" else "opaque    ")
        print(f"  [{tag}] {s['at']}")
        print(f"      {op} {s['expr']}")
        if s["guard"]:
            print(f"      when {s['guard'][:150]}")


def cmd_stats(graph, args):
    print(json.dumps(graph["counts"], indent=1))
    print("thresholds:", json.dumps(graph["thresholds"]))
    print("shipped stats archs:", ", ".join(graph["sources"]["shipped_stats"]))
    nodes = graph["nodes"].values()
    print(f"nodes with a recorded derivation site: "
          f"{sum(1 for n in nodes if n.get('derivation_sites'))}")
    print(f"  of which an arithmetic formula:      "
          f"{sum(1 for n in nodes if n.get('pure_formula'))}")
    tun = [n for n in graph["nodes"].values() if n["kind"] == "tunable"]
    print(f"tunable parameters: {len(tun)}")
    print(f"  with a definition site: {sum(1 for n in tun if n.get('defined_at'))}")
    print(f"  with a default:         {sum(1 for n in tun if n.get('default') is not None)}")
    print(f"  with codegen refs:      {sum(1 for n in tun if n['codegen_refs'])}")
    print(f"  seen in shipped logic:  {sum(1 for n in tun if n['shipped'])}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("show"); p.add_argument("param")
    p.add_argument("--max-functions", type=int, default=12)
    p.set_defaults(fn=cmd_show)
    p = sub.add_parser("touches"); p.add_argument("param")
    p.add_argument("--kind"); p.add_argument("--top", type=int, default=25)
    p.set_defaults(fn=cmd_touches)
    p = sub.add_parser("blast"); p.add_argument("param")
    p.add_argument("--depth", type=int, default=2); p.set_defaults(fn=cmd_blast)
    p = sub.add_parser("subsystem"); p.add_argument("name", nargs="?")
    p.set_defaults(fn=cmd_subsystem)
    p = sub.add_parser("pairs"); p.add_argument("--kind")
    p.add_argument("--top", type=int, default=30); p.set_defaults(fn=cmd_pairs)
    p = sub.add_parser("shipped"); p.add_argument("param"); p.set_defaults(fn=cmd_shipped)
    p = sub.add_parser("formula"); p.add_argument("param"); p.set_defaults(fn=cmd_formula)
    p = sub.add_parser("reads"); p.add_argument("param"); p.set_defaults(fn=cmd_reads)
    p = sub.add_parser("impact"); p.add_argument("assignment", metavar="param=value")
    p.set_defaults(fn=cmd_impact)
    p = sub.add_parser("stats"); p.set_defaults(fn=cmd_stats)

    args = ap.parse_args()
    args.fn(load(args.graph), args)


if __name__ == "__main__":
    main()
