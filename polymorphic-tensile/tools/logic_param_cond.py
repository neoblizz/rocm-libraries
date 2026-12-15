#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: logic_param_cond.py <joint|nmi|default-share|policy> --arch A [--arch B ...] [options]

Conditional analysis of the shipped library logic, on top of logic_param_stats.py.

Motivation. `logic_param_stats.py` pools every solution of an architecture together,
across every problem type and data type. Two parameters can then show high mutual
information only because each is set differently *per data type*, with no interaction
between them at all (notes/param-graph.md 2.4). This splits the two apart.

A "problem class" here is the tuple (DataTypeA, DataTypeB, DestDataType,
ComputeDataType, TransposeA, TransposeB) read from each logic file's ProblemType.
It is the grain at which a tuning campaign is actually run, and it matches the
"logic stem" Origami keys its models by.

Commands:

  joint          Joint distribution of several parameters, overall and (with --by-class)
                 within each problem class. Answers "which combinations actually ship".
  nmi            Pooled NMI vs class-conditional NMI for a pair, or for every pair of a
                 key set. A pair whose NMI collapses once conditioned was family
                 structure, not interaction; one that survives is a real coupling.
  policy         Resolved Stream-K execution policy per arch. A shipped solution spells
                 its policy either with the canonical (TileProcessingStrategy,
                 WorkAssignment) pair or with the legacy StreamK integer, and reading
                 only one of the two badly misstates what ships. Resolves both.
  default-share  For each listed parameter, the share of solutions sitting exactly on
                 the generator default (Common/GlobalParameters.py). A parameter at
                 ~100% default across a library was very likely never swept.

Examples:
  ./logic_param_cond.py joint --arch gfx1201 --keys StaggerU,StaggerUStride,StaggerUMapping
  ./logic_param_cond.py nmi --arch gfx1151 --keys StaggerU,WorkGroupMapping,DepthU
  ./logic_param_cond.py default-share --arch gfx1200 --arch gfx1201 --arch gfx950
"""

import argparse
import json
import math
import os
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import logic_param_stats as lps  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
DEFAULT_LOGIC_ROOT = lps.DEFAULT_LOGIC_ROOT

# rocisa::DataType (projects/hipblaslt/tensilelite/rocisa/rocisa/include/enum.hpp:36-65),
# a plain sequential enum, so the index is the value written into the logic YAML.
DATA_TYPES = [
    "Float", "Double", "ComplexFloat", "ComplexDouble", "Half", "Int8x4", "Int32",
    "BFloat16", "Int8", "Int64", "XFloat32", "Float8_fnuz", "BFloat8_fnuz",
    "Float8BFloat8_fnuz", "BFloat8Float8_fnuz", "Float8", "BFloat8", "Float8BFloat8",
    "BFloat8Float8", "Float6", "BFloat6", "Float4", "E8", "E5M3", "Int4",
]

CLASS_FIELDS = ("DataTypeA", "DataTypeB", "DestDataType", "ComputeDataType",
                "TransposeA", "TransposeB")


def dtype_name(raw):
    try:
        return DATA_TYPES[int(raw)]
    except (TypeError, ValueError, IndexError):
        return str(raw)


def class_label(ptype):
    a, b, d, c = (dtype_name(ptype.get(f)) for f in CLASS_FIELDS[:4])
    ta = "T" if ptype.get("TransposeA") == "true" else "N"
    tb = "T" if ptype.get("TransposeB") == "true" else "N"
    return f"{a}x{b}->{d}/{c} {ta}{tb}"


def collect(arch, logic_root, jobs):
    """[(class_label, Counter over FOCUS_PARAMS tuples)] for one arch, one entry per file."""
    arch_dir = logic_root / arch
    if not arch_dir.is_dir():
        print(f"[skip] {arch}: {arch_dir} not found", file=sys.stderr)
        return []
    files = sorted(str(p) for p in arch_dir.rglob("*.yaml"))
    out = []
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for _path, _n, _counts, rows, ptype, err in pool.map(
            lps.parse_logic_file, files, chunksize=1
        ):
            if err or not rows:
                continue
            ptype.pop("__explicit__", None)
            out.append((class_label(ptype), rows))
    print(f"[{arch}] {len(out)} files, "
          f"{sum(sum(r.values()) for _c, r in out)} solutions", file=sys.stderr)
    return out


def idx(key):
    if key not in lps.FOCUS_INDEX:
        print(f"'{key}' is not tracked. Tracked keys:\n  "
              + ", ".join(lps.FOCUS_PARAMS), file=sys.stderr)
        sys.exit(2)
    return lps.FOCUS_INDEX[key]


def entropy(counter):
    total = sum(counter.values())
    if not total:
        return 0.0
    h = 0.0
    for c in counter.values():
        p = c / total
        if p > 0:
            h -= p * math.log2(p)
    return h


def nmi_from_rows(rows_list, a, b):
    """Symmetric-uncertainty NMI over an iterable of FOCUS-tuple Counters."""
    ia, ib = idx(a), idx(b)
    joint, ca, cb = Counter(), Counter(), Counter()
    n = 0
    for rows in rows_list:
        for row, w in rows.items():
            va, vb = row[ia], row[ib]
            if va is None or vb is None:
                continue
            joint[(va, vb)] += w
            ca[va] += w
            cb[vb] += w
            n += w
    if n == 0:
        return None
    ha, hb = entropy(ca), entropy(cb)
    if ha == 0.0 or hb == 0.0:
        return {"n": n, "nmi": 0.0, "h_a": ha, "h_b": hb}
    mi = 0.0
    for (va, vb), c in joint.items():
        pxy = c / n
        mi += pxy * math.log2(pxy / ((ca[va] / n) * (cb[vb] / n)))
    return {"n": n, "nmi": min(max(2.0 * mi / (ha + hb), 0.0), 1.0),
            "h_a": ha, "h_b": hb}


def cmd_joint(data, args):
    keys = args.keys.split(",")
    ids = [idx(k) for k in keys]
    for arch, files in data.items():
        print(f"\n# {arch}: joint distribution of {' x '.join(keys)}")
        overall = Counter()
        per_class = defaultdict(Counter)
        for label, rows in files:
            for row, w in rows.items():
                combo = tuple(row[i] for i in ids)
                overall[combo] += w
                per_class[label][combo] += w
        total = sum(overall.values())
        print(f"\n## all problem classes (n={total}, {len(overall)} distinct combinations)")
        print("| " + " | ".join(keys) + " | solutions | share |")
        print("|" + "---|" * (len(keys) + 2))
        for combo, c in overall.most_common(args.top):
            cells = " | ".join("(unset)" if v is None else f"`{v}`" for v in combo)
            print(f"| {cells} | {c} | {c / total:.2%} |")
        if not args.by_class:
            continue
        print(f"\n## per problem class (top {args.top_classes} by size)")
        for label, counter in sorted(per_class.items(),
                                     key=lambda kv: -sum(kv[1].values()))[:args.top_classes]:
            sub = sum(counter.values())
            top = counter.most_common(3)
            shown = "; ".join(
                f"({', '.join('unset' if v is None else str(v) for v in cb)}) {c / sub:.0%}"
                for cb, c in top)
            print(f"  {label:34s} n={sub:7d} distinct={len(counter):4d}  {shown}")


def rank_by_entropy(files, top):
    """The highest-entropy FOCUS params in this arch -- the same selection
    logic_param_stats.py uses to pick which pairs are worth crossing."""
    cols = defaultdict(Counter)
    for _label, rows in files:
        for row, w in rows.items():
            for k, i in lps.FOCUS_INDEX.items():
                if row[i] is not None:
                    cols[k][row[i]] += w
    ranked = sorted(((k, entropy(c)) for k, c in cols.items() if len(c) > 1),
                    key=lambda kv: -kv[1])
    return [k for k, _h in ranked[:top]]


def cmd_nmi(data, args):
    if args.keys:
        keys_for = {a: args.keys.split(",") for a in data}
    else:
        keys_for = {a: rank_by_entropy(f, args.top_pairs) for a, f in data.items()}
    out_json = {}
    for arch, files in data.items():
        keys = keys_for[arch]
        pairs = [(keys[i], keys[j])
                 for i in range(len(keys)) for j in range(i + 1, len(keys))]
        print(f"\n# {arch}: pooled vs class-conditional NMI")
        print("\n| pair | pooled NMI | conditional NMI | change | n | classes used |")
        print("|---|---:|---:|---|---:|---:|")
        by_class = defaultdict(list)
        for label, rows in files:
            by_class[label].append(rows)
        for a, b in pairs:
            pooled = nmi_from_rows([r for _l, r in files], a, b)
            if not pooled or pooled["n"] < args.min_n:
                continue
            # Conditional NMI: average within-class NMI, weighted by class size.
            num = 0.0
            den = 0
            used = 0
            for _label, rows_list in by_class.items():
                res = nmi_from_rows(rows_list, a, b)
                if not res or res["n"] < args.min_class_n:
                    continue
                num += res["nmi"] * res["n"]
                den += res["n"]
                used += 1
            if den == 0:
                continue
            cond = num / den
            delta = cond - pooled["nmi"]
            verdict = ("**family structure**" if delta < -0.15 else
                       "**survives**" if delta > -0.05 else "weakened")
            print(f"| {a} / {b} | {pooled['nmi']:.3f} | {cond:.3f} | "
                  f"{delta:+.3f} {verdict} | {pooled['n']} | {used} |")
            out_json.setdefault(arch, {})[f"{a}|{b}"] = {
                "nmi": round(pooled["nmi"], 6),
                "nmi_cond": round(cond, 6),
                "delta": round(delta, 6),
                "n": pooled["n"],
                "classes": used,
            }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.json, "w") as fh:
            json.dump(out_json, fh, indent=1, sort_keys=True)
        print(f"\nwrote {args.json}", file=sys.stderr)


# ExecutionPolicy.normalize_execution_policy_with_defaults
# (tensilelite/ExecutionPolicy.py:172-176) maps the legacy StreamK integer onto the
# canonical selector pair exactly this way.
LEGACY_STREAMK = {
    "0": ("None", "StaticGrid"),
    "3": ("StreamK", "StaticGrid"),
    "4": ("StreamK", "DynamicWorkQueue"),
    "5": ("StreamK", "Hybrid"),
}


def resolve_policy(row):
    """(TileProcessingStrategy, WorkAssignment) for one solution, either spelling.

    The canonical pair wins when present; TileProcessingStrategy=None forces
    StaticGrid (ExecutionPolicy.resolve_policy, tensilelite/ExecutionPolicy.py:56).
    Otherwise the legacy integer decides. A solution that records neither is
    reported as unrecorded rather than silently counted as the default, because
    the refill in logic_param_stats only reaches keys the file's DefaultSolution
    actually lists.
    """
    tps = row[lps.FOCUS_INDEX["TileProcessingStrategy"]]
    wa = row[lps.FOCUS_INDEX["WorkAssignment"]]
    sk = row[lps.FOCUS_INDEX["StreamK"]]
    if tps is not None:
        return (tps, "StaticGrid" if tps == "None" else (wa or "StaticGrid"))
    if sk in LEGACY_STREAMK:
        return LEGACY_STREAMK[sk]
    return ("(unrecorded)", "(unrecorded)")


def cmd_policy(data, args):
    print("\n# Resolved Stream-K execution policy")
    print("\nCanonical (TileProcessingStrategy, WorkAssignment) where the solution records")
    print("it, else the legacy StreamK integer mapped per ExecutionPolicy.py:172-176.")
    print("WorkQueueStealing is valid only for StreamK with DynamicWorkQueue or Hybrid")
    print("(Common/ValidParameters.py:990-997), so that row is the feature's addressable set.\n")
    for arch, files in data.items():
        agg = Counter()
        tot = 0
        for _label, rows in files:
            for row, w in rows.items():
                agg[resolve_policy(row)] += w
                tot += w
        print(f"## {arch} (n={tot})\n")
        print("| TileProcessingStrategy | WorkAssignment | solutions | share |")
        print("|---|---|---:|---:|")
        for (strategy, assign), c in agg.most_common():
            print(f"| {strategy} | {assign} | {c} | {c / tot:.2%} |")
        print()


def cmd_default_share(data, args):
    """Share of solutions sitting exactly on the generator default."""
    sys.path.insert(0, str(REPO / "polymorphic-tensile/tools"))
    import param_graph_build as pgb  # noqa: E402
    defaults = pgb.load_defaults(REPO / "projects/hipblaslt/tensilelite/tensilelite")

    keys = (args.keys.split(",") if args.keys
            else [k for k in lps.FOCUS_PARAMS if k in defaults])
    print("\n# Share of shipped solutions sitting exactly on the generator default")
    print("\nDefault from Common/GlobalParameters.py (defaultBenchmarkCommonParameters).")
    print("A parameter at or near 100% across a whole library is one the tuning run")
    print("almost certainly never forked.\n")
    archs = list(data)
    print("| parameter | default | " + " | ".join(archs) + " |")
    print("|---|---|" + "---|" * len(archs))
    for key in keys:
        d = defaults.get(key, {}).get("default")
        if d is None:
            continue
        want = str(d).strip("'")
        # YAML writes booleans lower-case; the default repr is Python-cased.
        want_alt = want.lower() if want in ("True", "False") else want
        cells = []
        for arch in archs:
            i = idx(key)
            hit = tot = 0
            for _label, rows in data[arch]:
                for row, w in rows.items():
                    v = row[i]
                    if v is None:
                        continue
                    tot += w
                    if v == want or v == want_alt:
                        hit += w
            cells.append(f"{hit / tot:.1%}" if tot else "-")
        print(f"| `{key}` | `{want_alt}` | " + " | ".join(cells) + " |")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["joint", "nmi", "default-share", "policy"])
    ap.add_argument("--arch", action="append", dest="archs", required=True)
    ap.add_argument("--logic-root", type=Path, default=DEFAULT_LOGIC_ROOT)
    ap.add_argument("--keys", default=None)
    ap.add_argument("--jobs", type=int, default=min(10, (os.cpu_count() or 4)))
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--top-classes", type=int, default=12)
    ap.add_argument("--by-class", action="store_true")
    ap.add_argument("--min-n", type=int, default=500)
    ap.add_argument("--min-class-n", type=int, default=200)
    ap.add_argument("--top-pairs", type=int, default=24,
                    help="with no --keys: cross the N highest-entropy tracked params")
    ap.add_argument("--json", type=Path, default=None,
                    help="also write the pooled/conditional NMI table as JSON")
    args = ap.parse_args()

    if args.cmd == "joint" and not args.keys:
        ap.error("--keys is required for joint")

    data = {a: collect(a, args.logic_root, args.jobs) for a in args.archs}
    data = {a: v for a, v in data.items() if v}
    if not data:
        sys.exit("no arch produced data")

    {"joint": cmd_joint, "nmi": cmd_nmi, "default-share": cmd_default_share,
     "policy": cmd_policy}[args.cmd](data, args)


if __name__ == "__main__":
    main()
