#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_edit.py <command> [args]   (procedure: polymorphic-tensile/notes/graph-edit-procedure.md)

Apply a GRAPH EDIT to a tuned TensileLite kernel stack and predict its effect, instead of
re-tuning. An edit removes a node, clamps it, or adds one; the procedure then answers three
questions per shipped size entry, all without a sweep:

  1. does this entry change at all?          -> strata, from structural (causal) edges
  2. by how much, if we do nothing?          -> predicted delta, from the regime model
  3. if that is too much, what replaces it?  -> a ranked shortlist + an incumbent guard

Commands
  edit-info  --edit clamp:StaggerU=0
      The graph half. Structural closure of the edit over param-graph.json, with every
      incident edge classified causal / trait-coupling / co-occurrence, and the explicit
      verdict on which kinds may be used as a substitution signal.

  predict    --edit clamp:StaggerU=0 --entries ENTRIES.csv [--arch gfx1201]
      Per-entry stratum and predicted delta (percent, positive = the edit costs time),
      with the band the prediction is quoted to and the evidence it rests on.

  shortlist  --pool POOL.csv [--budget 3] [--scores qe_tw,du_mt0]
      Per-entry replacement candidates, ranked from graph structure alone. The shortlist is
      *diversified*: the budget is split across complementary scores rather than spent on the
      top of one. POOL.csv needs group,M,N,K,batch,solution_index,solution_name (+ optional
      us, used only by `backtest`).

  decide     --entries ENTRIES.csv [--pool POOL.csv] [--budget 3] --out DECISIONS.csv
      The deliverable: one row per entry with stratum, predicted delta, the shortlist, the
      guard decision, and what has to be measured to confirm it.

  backtest   --truth TRUTH.csv [--budget 3] [--loso]
      Grade the scores and budgets against a recorded enumeration (same columns as POOL.csv
      plus `us`), reporting the fraction of achievable gain captured, with bootstrap CIs.
      Offline: no GPU.

Every number this tool prints that came from a measurement is sourced in
notes/graph-edit-procedure.md; the model constants live in REGIME_MODEL below with their
provenance attached, so a wrong constant is visible rather than buried.
"""
import argparse
import collections
import csv
import json
import math
import random
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GRAPH = ROOT / "graph" / "param-graph.json"

# ---------------------------------------------------------------------------
# Machine model. Only the arch constants; everything else is derived.
# ---------------------------------------------------------------------------
ARCH = {
    # gfx1201 = RX 9070 XT (RDNA4). CU count read from rocminfo on the local workstation.
    "gfx1201": {"cu": 64, "lds_bytes": 64 * 1024, "max_wg_per_cu": 4},
    "gfx1200": {"cu": 56, "lds_bytes": 64 * 1024, "max_wg_per_cu": 4},
    "gfx942": {"cu": 304, "lds_bytes": 64 * 1024, "max_wg_per_cu": 4},
}

# ---------------------------------------------------------------------------
# Edge semantics. This table is the core claim of the procedure: which edge kinds of the
# parameter graph may be used for which job. See notes/graph-edit-procedure.md section 2.
# ---------------------------------------------------------------------------
EDGE_ROLE = {
    "constraint": dict(
        role="causal/structural",
        propagate=True,
        substitution=False,
        why="A hard validity rule. The edit must satisfy it; it is applied, never searched.",
    ),
    "derivation": dict(
        role="causal/structural",
        propagate=True,
        substitution=False,
        why="X is computed from Y. Clamping Y forces X, so these edges define the edit's "
            "structural closure -- what else necessarily changes.",
    ),
    "codegen": dict(
        role="trait-coupling",
        propagate=False,
        substitution=True,
        why="Both parameters shape the same emitted code, so another parameter in this set "
            "can reproduce the removed node's *effect*. This is the only edge kind that "
            "legitimately nominates a substitute.",
    ),
    "empirical": dict(
        role="co-occurrence",
        propagate=False,
        substitution=False,
        why="NMI over a tuned library: the two knobs moved together when a human tuned. The "
            "edge's EXISTENCE is a lead; its WEIGHT is measured to be worse than uninformative "
            "about substitution value -- on this edit the ordering was inverted. StaggerU's "
            "strongest conditional partner, WorkGroupMapping (NMI_cond 0.410 on gfx1151, 0.264 "
            "on gfx942), ranked replacements at chance: median winner rank ~550 of 780 "
            "(notes/su0-retune.md Task 3 Finding 2). The partners that DID rank them, DepthU "
            "(NMI_cond 0.057/0.031) and MacroTile0 (0.020), sit at the graph's floor. Pick "
            "substitutes by mechanism, never by edge weight.",
    ),
}

# ---------------------------------------------------------------------------
# Edits. An edit declares what it clamps AND what trait the clamped node was providing,
# because the trait -- not the parameter name -- is what a replacement has to reproduce.
# ---------------------------------------------------------------------------
EDITS = {
    "clamp:StaggerU=0": dict(
        kind="remove_node",
        param="StaggerU",
        value=0,
        also_forced=["StaggerUMapping", "StaggerUStride", "_staggerStrideShift"],
        codegen_inert=True,
        codegen_inert_evidence=(
            "StaggerU/StaggerUStride/StaggerUMapping are TensileLite internal args "
            "(SolutionStructs/Naming.py:78-91). Six variants generated byte-identical "
            ".s/.o/.hsaco/.co from four distinct cache keys, and a whole-library rebuild left "
            "152/152 code objects byte-identical (notes/su0-retune.md Task 0a, Task 4a)."),
        trait=("Decorrelates the K-loop start offset across concurrently resident workgroups, "
               "so workgroups streaming the same A rows do not issue the same global-read "
               "addresses at the same time."),
        substitutes=[
            ("DepthU", "A deeper K slab per workgroup spreads reads over K structurally, which "
                       "is the job the stagger was doing. [H] notes/su0-retune.md Task 3 Finding 2."),
            ("MacroTile0/MacroTile1", "A smaller tile makes more workgroups, which changes which "
                                      "workgroups are co-resident and how much A they share."),
        ],
        selection_unchanged=True,
        selection_unchanged_evidence=(
            "The heuristic keys on problem shape, not on the stagger: the converted library "
            "selected the identical solution index in all 332 fairpair groups "
            "(notes/su0-retune.md Task 4b). So compensation cannot be left to the library -- "
            "it must be an explicit per-entry solution change."),
    ),
    # USO-mandatory is the SAME graph edit arriving by a different route: the mode does not
    # exclude staggered solutions, it clamps their StaggerU to 0 at launch.
    "uso:mandatory": dict(
        alias="clamp:StaggerU=0",
        extra_note=(
            "Uniform summation order forces StaggerUMapping = StaggerU = StaggerUStrideShift = 0 "
            "in calculateAutoStaggerU (projects/hipblaslt/tensilelite/src/ContractionSolution.cpp"
            ":1704-1709), after the TENSILE_FIXED_STAGGERU* overrides and below the "
            "staggerUParamsCache write. Its selection gate refuses nothing on gfx1201. So "
            "USO-mandatory is exactly the clamp:StaggerU=0 world: stagger off, selection "
            "unchanged. Cited from notes/uniform-summation-order.md (branch "
            "pt/uniform-summation-order)."),
    ),
}

# ---------------------------------------------------------------------------
# The predicted-delta model for clamp:StaggerU=0 on gfx1201.
#
# Strata are ordered; the FIRST match wins. `delta_pct` is the predicted change in time from
# applying the edit and doing nothing else (positive = slower). `band` is the half-width this
# prediction is honestly quoted to, taken from the spread of the measurements behind it -- not
# from the noise floor, which is much tighter and would overstate confidence.
# ---------------------------------------------------------------------------
REGIME_MODEL = [
    dict(
        name="inert",
        test=lambda e: e["effective_su"] == 0,
        delta_pct=0.0, band=0.7, confidence="high",
        why="The device-side clamp (KernelWriterAssembly.py:8508-8517) already reduces this "
            "entry's stagger to 0, so the edit changes nothing physically.",
        evidence="Null control measured +0.60%/-0.39%, inside the floor "
                 "(notes/su0-retune.md E3c). 26.2% of gfx1201 entries.",
        action="no action",
    ),
    dict(
        name="low-occupancy",
        test=lambda e: e["batch_dim"] < 256,
        delta_pct=+15.0, band=14.0, confidence="medium",
        why="Few workgroups along the batch dimension, many of them streaming the same A rows, "
            "so the K-loop offset really is decorrelating their reads. This is the regime the "
            "stagger was designed for and it dominates every other variable, INCLUDING numMT_K.",
        evidence="n=28 LLM shapes with batch dim < 256: median +14.89%, mean +19.46%, sd 13.98 "
                 "(recomputed here from bench/gfx1201/results/fairpair_llm_envctl_gfx1201.csv; "
                 "consistent with notes/su0-retune.md Task 4b). VALIDATED and UNDER-PREDICTED "
                 "by experiment V1 (results/graph_edit_v1_gfx1201.csv): on the Class-1 subset "
                 "(numMT_K=224) at N<=128 the measured median is +27.3%, above the +15+/-14 "
                 "band. Long K and low occupancy together appear to be worth more than either "
                 "alone; not re-fitted here on n=6. [H]",
        action="compensate",
    ),
    dict(
        name="transition",
        test=lambda e: e["batch_dim"] < 1024,
        delta_pct=+3.4, band=6.8, confidence="medium",
        why="Partially filled machine: the stagger still buys something but much less.",
        evidence="n=14, median +3.43%, mean +4.90%, sd 6.78 (same source).",
        action="compensate if the entry matters",
    ),
    dict(
        name="saturated-longK",
        test=lambda e: e["num_mt_k"] > 64,
        # REVISED DOWN after experiment V1b falsified the original -12.8%. See `evidence`.
        delta_pct=0.0, band=4.0, confidence="medium",
        why="The machine is full of distinct tiles, so the spreading is redundant and only the "
            "address arithmetic and wrap compares remain. Removal is free. A LARGE win appears "
            "only where the stagger collides with an address-alignment pathology, which is a "
            "property of the particular (K, tile) pair and not of this stratum.",
        evidence="ORIGINALLY predicted -12.8% from E3 (K=8192/16384 on a pinned MT96x128x64 at "
                 "M=N=4096: -12.6%/-12.8%, notes/su0-retune.md E3a). Experiment V1b FALSIFIED "
                 "that as a stratum-wide constant (results/graph_edit_v1b_gfx1201.csv, "
                 "MT64x64x64 at N=2048/4096, numMT_K 127-256): K=8128 -0.5..+0.9%, K=14336 "
                 "+0.9..+1.6%, K=16384 +0.3..+3.3% -- all flat. Only K=8192 reproduced a win, "
                 "-3.2..-8.3% over 4 cells with both metrics agreeing. So the win is real but "
                 "K- and tile-specific; this stratum predicts 0% and a win must be measured, "
                 "not assumed.",
        action="apply, expect no change (a win at some K is possible but must be measured)",
    ),
    dict(
        name="saturated",
        test=lambda e: True,
        delta_pct=+0.4, band=0.8, confidence="high",
        why="Machine saturated and K short enough that the stagger has nothing to spread.",
        evidence="E2 over 111 stratified Class 2/3 shapes: geomean +0.42% +/- 0.41%, median "
                 "+0.07%, 24 reproducible wins vs 22 reproducible regressions "
                 "(notes/su0-retune.md Task 2).",
        action="apply, expect no change",
    ),
]

# ---------------------------------------------------------------------------
# Solution-name token parsing. The shipped name is the only per-solution information available
# without a GPU, and it carries the whole tuning identity.
# ---------------------------------------------------------------------------
_MT = re.compile(r"_MT(\d+)x(\d+)x(\d+)_")
_WG = re.compile(r"_WG(\d+)_(\d+)_(\d+)_")
_SCALARS = ("SU", "SUM", "SUS", "WGM", "PGR", "PLR", "GSU", "LDSB", "NLCA", "NLCB",
            "GRVWA", "GRVWB", "SVW", "CLR")
_SRE = {k: re.compile(r"_%s(-?\d+)_" % k) for k in _SCALARS}


def toks(name):
    """Extract tuning parameters from a TensileLite SolutionNameMin."""
    out = {}
    m = _MT.search(name)
    if m:
        out["MT0"], out["MT1"], out["DU"] = (int(x) for x in m.groups())
    m = _WG.search(name)
    if m:
        out["WG0"], out["WG1"], out["WG2"] = (int(x) for x in m.groups())
    for k, r in _SRE.items():
        m = r.search(name)
        if m:
            out[k] = int(m.group(1))
    return out


def geom(c):
    return (c.get("MT0") or 1, c.get("MT1") or 1, c.get("DU") or 64, c.get("PGR") or 1)


# ---------------------------------------------------------------------------
# Candidate scores. Each takes (cand_tokens, problem) and returns a sort key, ascending.
#
# The split matters and is the procedure's second claim: ordering candidates for a SHORTLIST
# and predicting a DELTA are different jobs, and the score that is best at one is not best at
# the other (backtest quantifies this).
# ---------------------------------------------------------------------------
def score_qe_tw(c, p):
    """Tile-quantization then tail-wave fill. Purely structural: no fitted constant, no
    measured input, only the arch CU count. Robust -- never catastrophically wrong."""
    mt0, mt1, _, _ = geom(c)
    t0 = math.ceil(p["M"] / mt0)
    t1 = math.ceil(p["N"] / mt1)
    tiles = t0 * t1 * p["batch"]
    cu = p["cu"]
    qe = (p["M"] * p["N"]) / (t0 * mt0 * t1 * mt1)          # useful / padded work
    tw = tiles / (math.ceil(tiles / cu) * cu)               # fill of the final wave
    return (-round(qe, 3), -tw)


def score_du_mt0(c, p):
    """DepthU descending, then MacroTile0 ascending. The trait-substitution score: it ranks
    by how well a candidate reproduces what the stagger was providing. Fitted on the 10-shape
    corpus in notes/su0-retune.md Task 3 Finding 2 -- sharp, but brittle (see backtest)."""
    return (-(c.get("DU") or 0), c.get("MT0", 9999))


def score_occ_roofline(c, p):
    """Occupancy-limited roofline. The only score that returns an absolute predicted time, so
    it is the one used for candidate-level predicted deltas. Best global rank correlation,
    worst at picking the extreme tail."""
    return (predict_us(c, p),)


def predict_us(c, p):
    """Crude analytical runtime, microseconds. Occupancy from LDS footprint, then
    waves x max(compute, memory) per tile.

    USE FOR RANKING ONLY. Measured against the 7800-candidate ground truth, its predicted
    candidate/incumbent time RATIO is typically 2.6x off (median |log-ratio| error 0.95;
    p90 5.4x), while its rank correlation with measured time is Spearman +0.475. Any column
    derived from it is a rank hint, which is why they carry the _RANKONLY suffix."""
    mt0, mt1, du, pgr = geom(c)
    bpe = p.get("bpe", 2)
    t0 = math.ceil(p["M"] / mt0)
    t1 = math.ceil(p["N"] / mt1)
    tiles = t0 * t1 * p["batch"]
    lds = (mt0 + mt1) * du * bpe * (2 if pgr >= 2 else 1)
    occ = max(1, min(p["max_wg_per_cu"], p["lds_bytes"] // max(lds, 1)))
    waves = math.ceil(tiles / (p["cu"] * occ))
    flops = 2 * mt0 * mt1 * p["K"]
    byts = (mt0 + mt1) * p["K"] * bpe
    per_cu_flops = p["peak_flops"] / p["cu"] / occ
    per_cu_bw = p["bw"] / p["cu"] / occ
    return waves * max(flops / per_cu_flops, byts / per_cu_bw) * 1e6


SCORES = {"qe_tw": score_qe_tw, "du_mt0": score_du_mt0, "occ_roof": score_occ_roofline}
DEFAULT_SCORES = ["qe_tw", "du_mt0"]


def problem_of(row, arch="gfx1201"):
    a = ARCH.get(arch, ARCH["gfx1201"])
    return dict(M=int(row["M"]), N=int(row["N"]), K=int(row["K"]),
                batch=int(row.get("batch") or 1),
                bpe=2, cu=a["cu"], lds_bytes=a["lds_bytes"],
                max_wg_per_cu=a["max_wg_per_cu"],
                # Order-of-magnitude only; both cancel in the candidate ratio.
                peak_flops=a["cu"] * 2 * 512 * 2.97e9, bw=640e9)


def shortlist(cands, p, budget=3, scores=None):
    """Diversified shortlist: take from each score in round-robin rather than spending the
    whole budget on the top of one. Returns indices into `cands`, in measurement order."""
    scores = scores or DEFAULT_SCORES
    orders = []
    for nm in scores:
        f = SCORES[nm]
        orders.append(sorted(range(len(cands)), key=lambda i: (f(cands[i], p), i)))
    picks, depth = [], 0
    while len(picks) < budget and depth < len(cands):
        for o in orders:
            if depth < len(o) and o[depth] not in picks:
                picks.append(o[depth])
                if len(picks) >= budget:
                    break
        depth += 1
    return picks[:budget]


# ---------------------------------------------------------------------------
# Strata
# ---------------------------------------------------------------------------
def classify(entry):
    """Assign an entry to the first matching stratum of REGIME_MODEL."""
    for s in REGIME_MODEL:
        if s["test"](entry):
            return s
    return REGIME_MODEL[-1]


def entry_features(row, arch="gfx1201"):
    """Derive the regime variables an entry is judged on.

    `batch_dim` is the small free dimension -- the one occupancy is short along. For the TN
    LLM projections that is N; taking min(M, N) generalises it without needing to know which
    operand is the weight matrix.
    """
    t = toks(row.get("solution_name", "")) if row.get("solution_name") else {}
    if not t.get("DU") and row.get("MT"):
        # benchset_<arch>.csv carries the tile as a bare "MT0xMT1xDepthU" column.
        m = re.match(r"^(\d+)x(\d+)x(\d+)$", row["MT"].strip())
        if m:
            t["MT0"], t["MT1"], t["DU"] = (int(x) for x in m.groups())
    M, N, K = int(row["M"]), int(row["N"]), int(row["K"])
    du = t.get("DU") or int(row.get("DepthU") or 64)
    eff = row.get("effective_su")
    return dict(
        M=M, N=N, K=K, batch=int(row.get("batch") or 1),
        batch_dim=min(M, N),
        num_mt_k=K / du if du else 0.0,
        DU=du, MT0=t.get("MT0"), MT1=t.get("MT1"),
        effective_su=int(eff) if eff not in (None, "") else int(t.get("SU", 32) or 32),
    )


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
def resolve_edit(name):
    e = EDITS.get(name)
    if e is None:
        sys.exit(f"unknown edit {name!r}; known: {', '.join(EDITS)}")
    if "alias" in e:
        base = dict(EDITS[e["alias"]])
        base["extra_note"] = e.get("extra_note")
        base["arrived_as"] = name
        return base
    return e


def cmd_edit_info(args):
    e = resolve_edit(args.edit)
    g = json.load(open(args.graph))
    p = e["param"]
    print(f"EDIT  {args.edit}   kind={e['kind']}  {p} := {e['value']}")
    if e.get("arrived_as"):
        print(f"      (reached as {e['arrived_as']}; same graph edit)")
    if e.get("extra_note"):
        print("\n" + "\n".join("      " + l for l in e["extra_note"].split("\n")))

    print(f"\nCODE-GENERATION EFFECT: {'INERT' if e['codegen_inert'] else 'CHANGES KERNELS'}")
    print("      " + e["codegen_inert_evidence"].replace("\n", "\n      "))
    print("\n      Consequence for verification order: the CPU assembly A/B that "
          "\n      projects/hipblaslt/harness/ab.md puts first is VACUOUS for this edit. It "
          "\n      reports 'identical' for every kernel, correctly, while telling you nothing "
          "\n      about the risk.")

    inc = [x for x in g["edges"] if x["src"] == p or x["dst"] == p]
    bykind = collections.defaultdict(list)
    for x in inc:
        other = x["dst"] if x["src"] == p else x["src"]
        if other != p:
            bykind[x["kind"]].append((other, x))
    print(f"\nINCIDENT EDGES of {p} ({len(inc)} total), by what they are allowed to be used for:")
    for kind in ("constraint", "derivation", "codegen", "empirical"):
        r = EDGE_ROLE[kind]
        names = sorted({n for n, _ in bykind.get(kind, [])})
        print(f"\n  [{kind}] role={r['role']}  propagate={r['propagate']}  "
              f"usable_as_substitution_signal={r['substitution']}")
        print("      " + r["why"].replace("\n", "\n      "))
        print(f"      n={len(names)}: {', '.join(names) if names else '(none)'}")

    # Structural closure: what the edit necessarily drags with it.
    adj = collections.defaultdict(set)
    for x in g["edges"]:
        if EDGE_ROLE[x["kind"]]["propagate"]:
            adj[x["src"]].add(x["dst"])
            if not x["directed"]:
                adj[x["dst"]].add(x["src"])
    seen, frontier = {p}, {p}
    for d in range(args.depth):
        nxt = set()
        for n in frontier:
            nxt |= adj[n] - seen
        seen |= nxt
        frontier = nxt
        print(f"\nSTRUCTURAL CLOSURE depth {d+1}: {len(seen)-1} parameters reachable over "
              f"causal edges")
        if d == 0:
            print("      " + ", ".join(sorted(seen - {p})))
    print(f"\n      Forced to a fixed value by this edit (applied, not searched): "
          f"{', '.join(e['also_forced'])}")

    print(f"\nTRAIT THE REMOVED NODE PROVIDED\n      {e['trait']}")
    print("\nSUBSTITUTION CANDIDATES (parameters that can reproduce that trait):")
    for nm, why in e["substitutes"]:
        print(f"      {nm:<22} {why}")
    print("\nSELECTION")
    print("      " + e["selection_unchanged_evidence"].replace("\n", "\n      "))


def read_entries(path, arch):
    rows = list(csv.DictReader(open(path)))
    out = []
    for r in rows:
        f = entry_features(r, arch)
        s = classify(f)
        out.append((r, f, s))
    return out


def cmd_scan(args):
    """Walk the shipped logic for an arch and bucket EVERY size entry by regime stratum.

    This is the population-level answer to "what does this edit affect": it covers Class 0
    (which staggeru_classify.py skips by design) as well as the active entries, so the
    percentages add to the whole library rather than to a subset.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import staggeru_effective as _eff

    adir = Path(args.logic_root) / args.arch
    if not adir.is_dir():
        sys.exit(f"no such arch dir: {adir}")
    buckets = collections.Counter()
    ct = collections.Counter()
    by_dtype = collections.defaultdict(collections.Counter)
    files = 0
    for fp in sorted(adir.rglob("*.yaml")):
        sols, pairs = _eff.parse(fp)
        if not pairs:
            continue
        files += 1
        dcode = fp.name.split("_")[3] if len(fp.name.split("_")) > 3 else "?"
        for sizes, idx in pairs:
            if not (0 <= idx < len(sols)):
                continue
            sol = sols[idx]
            M, N, batch, K = sizes[0], sizes[1], sizes[2], sizes[3]
            su = sol.get("StaggerU") or 0
            du = sol.get("DepthU") or 64
            if su == 0:
                eff = 0
            else:
                e, _ = _eff.effective_staggeru(K, sol)
                eff = 0 if (e is None or e <= 1) else e
            f = dict(effective_su=eff, batch_dim=min(M, N),
                     num_mt_k=(K / du if du else 0.0))
            s = classify(f)
            buckets[s["name"]] += 1
            by_dtype[s["name"]][dcode] += 1
            if eff != 0:
                ct[("Class1 (origami refuses: numMT_K>64)" if f["num_mt_k"] > 64
                    else "Class2/3 (origami staggers)", s["name"])] += 1
    total = sum(buckets.values())
    print(f"{args.arch}: {total} size entries over {files} logic files\n")
    if args.crosstab:
        # Cross the occupancy strata against origami's own class, which keys ONLY on numMT_K.
        # This is what surfaced the correction in notes/graph-edit-procedure.md section 6.3.
        cols = [x["name"] for x in REGIME_MODEL if x["name"] != "inert"]
        act = sum(ct.values())
        print(f"{'':<42}" + "".join(f"{c:>18}" for c in cols) + f"{'total':>10}")
        for r in ("Class1 (origami refuses: numMT_K>64)", "Class2/3 (origami staggers)"):
            n = sum(ct[(r, c)] for c in cols)
            print(f"{r:<42}" + "".join(f"{ct[(r, c)]:>18}" for c in cols) + f"{n:>10}")
        c1 = sum(ct[("Class1 (origami refuses: numMT_K>64)", c)] for c in cols)
        bad = sum(ct[("Class1 (origami refuses: numMT_K>64)", c)]
                  for c in ("low-occupancy", "transition"))
        print(f"\nactive (non-inert) entries: {act}")
        print(f"Class 1 total: {c1} ({100*c1/act:.1f}% of active). notes/su0-retune.md E3a called "
              f"ALL of these\n  safe to convert and 'a performance win'.")
        print(f"Of those, in an occupancy regime where removal is predicted to COST: {bad} "
              f"({100*bad/c1:.1f}% of Class 1,\n  {100*bad/act:.1f}% of active entries). "
              f"Experiment V1 confirms the sign flip on hardware.\n")

    print(f"{'stratum':<18}{'entries':>10}{'share':>8}{'pred_delta':>12}{'band':>7}  action")
    print("-" * 78)
    rows = []
    for s in REGIME_MODEL:
        n = buckets[s["name"]]
        if not n:
            continue
        print(f"{s['name']:<18}{n:>10}{100*n/total:>7.1f}%{s['delta_pct']:>+11.1f}%"
              f"{s['band']:>6.1f}  {s['action']}")
        rows.append({"stratum": s["name"], "entries": n,
                     "share_pct": round(100 * n / total, 2),
                     "predicted_delta_pct": s["delta_pct"], "band_pct": s["band"],
                     "confidence": s["confidence"], "action": s["action"],
                     "why": s["why"], "evidence": s["evidence"]})
    # Aggregate predicted effect over the library, weighting each stratum by its entry count.
    wd = sum(buckets[s["name"]] * s["delta_pct"] for s in REGIME_MODEL) / total
    print(f"\nentry-weighted predicted delta over the whole library: {wd:+.2f}%")
    print("  (an entry-count average, NOT a throughput-weighted one: it says nothing about "
          "how much traffic each entry carries.)")
    need = sum(buckets[s["name"]] for s in REGIME_MODEL if s["action"].startswith("compensate"))
    print(f"entries whose stratum calls for compensation: {need} ({100*need/total:.1f}%)")
    if args.out:
        with open(args.out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"\nwrote {args.out}")


def cmd_predict(args):
    e = resolve_edit(args.edit)
    rows = read_entries(args.entries, args.arch)
    print(f"EDIT {args.edit} on {args.arch}: {len(rows)} entries\n")
    print(f"{'entry':<34}{'batchdim':>9}{'numMT_K':>9}{'effSU':>6}  {'stratum':<17}"
          f"{'pred_delta':>11}{'band':>7}  action")
    print("-" * 110)
    for r, f, s in rows:
        g = r.get("group") or r.get("entry") or f"{f['M']}x{f['N']}x{f['K']}"
        print(f"{g[:33]:<34}{f['batch_dim']:>9}{f['num_mt_k']:>9.0f}{f['effective_su']:>6}  "
              f"{s['name']:<17}{s['delta_pct']:>+10.1f}%{s['band']:>6.1f}  {s['action']}")
    print()
    cnt = collections.Counter(s["name"] for _, _, s in rows)
    print("by stratum:")
    for s in REGIME_MODEL:
        if cnt[s["name"]]:
            print(f"  {s['name']:<18} n={cnt[s['name']]:<5} predicted {s['delta_pct']:+.1f}% "
                  f"+/- {s['band']:.1f}  confidence={s['confidence']}")
            print(f"      why: {s['why']}")
            print(f"      evidence: {s['evidence']}")


def load_pool(path, arch):
    pool = collections.defaultdict(list)
    meta = {}
    for r in csv.DictReader(open(path)):
        c = dict(r)
        c.update(toks(r["solution_name"]))
        if r.get("us"):
            try:
                c["_us"] = float(r["us"])
            except ValueError:
                pass
        pool[r["group"]].append(c)
        meta.setdefault(r["group"], r)
    return pool, meta


def cmd_shortlist(args):
    pool, meta = load_pool(args.pool, args.arch)
    scores = args.scores.split(",")
    print(f"budget={args.budget} scores={scores}\n")
    for g, cands in sorted(pool.items()):
        p = problem_of(meta[g], args.arch)
        inc = cands[0]
        picks = shortlist(cands, p, args.budget, scores)
        base = predict_us(inc, p)
        print(f"{g}  ({len(cands)} applicable; incumbent {inc['solution_index']} "
              f"MT{inc.get('MT0')}x{inc.get('MT1')}x{inc.get('DU')})")
        for rank, i in enumerate(picks, 1):
            c = cands[i]
            d = 100 * (predict_us(c, p) / base - 1) if base else 0.0
            print(f"   {rank}. sol {c['solution_index']:<6} "
                  f"MT{c.get('MT0')}x{c.get('MT1')}x{c.get('DU')}  "
                  f"WGM{c.get('WGM')} PGR{c.get('PGR')}  model_delta_vs_incumbent={d:+.1f}%")


def cmd_decide(args):
    e = resolve_edit(args.edit)
    rows = read_entries(args.entries, args.arch)
    pool, meta = (load_pool(args.pool, args.arch) if args.pool else ({}, {}))
    scores = args.scores.split(",")
    fields = ["row_kind", "entry", "M", "N", "K", "batch", "dtype", "batch_dim", "num_mt_k",
              "effective_su", "stratum", "predicted_delta_pct", "band_pct", "confidence",
              "action", "n_applicable", "incumbent_solution", "candidate_1", "candidate_2",
              "candidate_3", "cand1_model_delta_pct_RANKONLY", "guard", "measurement_budget", "basis"]
    out = []
    if args.population:
        for pr in csv.DictReader(open(args.population)):
            out.append({"row_kind": "POPULATION", "entry": pr.get("stratum", ""),
                        "M": "", "N": "", "K": "", "batch": pr.get("entries", ""),
                        "dtype": "", "batch_dim": "", "num_mt_k": "", "effective_su": "",
                        "stratum": pr.get("stratum", ""),
                        "predicted_delta_pct": pr.get("predicted_delta_pct", ""),
                        "band_pct": pr.get("band_pct", ""),
                        "confidence": pr.get("confidence", ""),
                        "action": pr.get("action", ""),
                        "n_applicable": "", "incumbent_solution": "",
                        "candidate_1": "", "candidate_2": "", "candidate_3": "",
                        "cand1_model_delta_pct_RANKONLY": "",
                        "guard": f"share of all gfx1201 size entries: {pr.get('share_pct','')}%",
                        "measurement_budget": "",
                        "basis": pr.get("evidence", "")})
    for r, f, s in rows:
        g = r.get("group") or r.get("entry") or f"{f['M']}x{f['N']}x{f['K']}"
        row = {"row_kind": "ENTRY", "entry": g, "M": f["M"], "N": f["N"], "K": f["K"], "batch": f["batch"],
               "dtype": r.get("dtype", ""), "batch_dim": f["batch_dim"],
               "num_mt_k": round(f["num_mt_k"], 1), "effective_su": f["effective_su"],
               "stratum": s["name"], "predicted_delta_pct": s["delta_pct"],
               "band_pct": s["band"], "confidence": s["confidence"], "action": s["action"],
               "n_applicable": "", "incumbent_solution": "",
               "candidate_1": "", "candidate_2": "", "candidate_3": "",
               "cand1_model_delta_pct_RANKONLY": "",
               # The guard is unconditional and is what caps the downside: su0-retune's guard
               # arm went from +16.09% to +6.28% on the worst-case set.
               "guard": "keep incumbent unless a candidate is MEASURED faster "
                        "(>=4 repeats, ABBA, both mean_us and min_us agreeing in sign)",
               "measurement_budget": 0,
               "basis": ""}
        if s["action"].startswith("compensate") and g in pool:
            cands = pool[g]
            p = problem_of(meta[g], args.arch)
            inc = cands[0]
            picks = shortlist(cands, p, args.budget, scores)
            base = predict_us(inc, p)
            row["n_applicable"] = len(cands)
            row["incumbent_solution"] = inc["solution_index"]
            for n, i in enumerate(picks, 1):
                row[f"candidate_{n}"] = cands[i]["solution_index"]
            if picks:
                row["cand1_model_delta_pct_RANKONLY"] = round(
                    100 * (predict_us(cands[picks[0]], p) / base - 1), 1) if base else ""
            row["measurement_budget"] = len(picks) + 1   # candidates + the incumbent arm
        elif s["action"].startswith("compensate"):
            row["guard"] = ("needs compensation but no candidate pool supplied for this entry; "
                            "keep incumbent")
        out.append(row)
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(out)
    tot = sum(r["measurement_budget"] for r in out if r["row_kind"] == "ENTRY")
    brute = sum(int(r["n_applicable"]) for r in out if r["n_applicable"])
    nent = sum(1 for r in out if r["row_kind"] == "ENTRY")
    print(f"wrote {args.out}: {nent} ENTRY rows"
          + (f" + {len(out)-nent} POPULATION rows" if len(out) > nent else ""))
    cnt = collections.Counter(r["stratum"] for r in out if r["row_kind"] == "ENTRY")
    for s in REGIME_MODEL:
        if cnt[s["name"]]:
            print(f"  {s['name']:<18} n={cnt[s['name']]:<5} predicted {s['delta_pct']:+.1f}% "
                  f"+/- {s['band']:.1f}")
    print(f"  measurement budget: {tot} runs"
          + (f" vs {brute} for a brute-force enumeration of the same entries "
             f"({100*tot/brute:.1f}%)" if brute else ""))


# ---------------------------------------------------------------------------
# backtest
# ---------------------------------------------------------------------------
def _frac_captured(cands, p, picks):
    """Fraction of the achievable gain (incumbent -> measured best) that the shortlist captures."""
    inc = cands[0]
    timed = [c for c in cands if "_us" in c]
    if not timed or "_us" not in inc:
        return None
    best = min(timed, key=lambda c: c["_us"])
    ideal = inc["_us"] - best["_us"]
    if ideal <= 0:
        return 1.0
    got = min(cands[i]["_us"] for i in picks if "_us" in cands[i])
    return (inc["_us"] - got) / ideal


def cmd_backtest(args):
    pool, meta = load_pool(args.truth, args.arch)
    random.seed(args.seed)
    combos = [(["qe_tw"], "qe_tw alone (structural, unfitted)"),
              (["du_mt0"], "du_mt0 alone (su0-retune's fitted rule)"),
              (["occ_roof"], "occ_roof alone (analytical cost model)"),
              (["qe_tw", "du_mt0"], "qe_tw + du_mt0 (diversified)"),
              (["qe_tw", "du_mt0", "occ_roof"], "all three (diversified)")]
    print(f"back-test on {len(pool)} entries, "
          f"{sum(len(v) for v in pool.values())} timed candidates, budget={args.budget}\n")
    print(f"{'shortlist rule':<40}{'median':>9}{'mean':>9}{'mean 95% CI':>18}{'worst':>9}")
    print("-" * 85)
    results = {}
    for names, label in combos:
        fr = []
        for g, cands in sorted(pool.items()):
            p = problem_of(meta[g], args.arch)
            picks = shortlist(cands, p, args.budget, names)
            v = _frac_captured(cands, p, picks)
            if v is not None:
                fr.append(v)
        results[label] = fr
        bs = sorted(st.mean(random.choices(fr, k=len(fr))) for _ in range(args.boot))
        lo, hi = bs[int(.025 * args.boot)], bs[int(.975 * args.boot)]
        print(f"{label:<40}{100*st.median(fr):>8.1f}%{100*st.mean(fr):>8.1f}%"
              f"{'['+format(100*lo,'.0f')+', '+format(100*hi,'.0f')+']':>18}"
              f"{100*min(fr):>8.0f}%")
    # Random control: what does an uninformed shortlist of the same size get?
    fr = []
    for g, cands in sorted(pool.items()):
        p = problem_of(meta[g], args.arch)
        v = [_frac_captured(cands, p, random.sample(range(len(cands)), args.budget))
             for _ in range(200)]
        fr.append(st.mean([x for x in v if x is not None]))
    print(f"{'random shortlist (control, 200 draws)':<40}{100*st.median(fr):>8.1f}%"
          f"{100*st.mean(fr):>8.1f}%{'':>18}{100*min(fr):>8.0f}%")

    print("\nPaired comparison against the fitted rule (positive = the diversified shortlist "
          "captures more):")
    base = results["du_mt0 alone (su0-retune's fitted rule)"]
    for label in ("qe_tw alone (structural, unfitted)", "qe_tw + du_mt0 (diversified)"):
        d = [a - b for a, b in zip(results[label], base)]
        bs = sorted(st.mean(random.choices(d, k=len(d))) for _ in range(args.boot))
        lo, hi = bs[int(.025 * args.boot)], bs[int(.975 * args.boot)]
        n_better = sum(1 for x in d if x > 0.01)
        n_worse = sum(1 for x in d if x < -0.01)
        print(f"  {label:<42} mean {100*st.mean(d):+6.1f}pp  95% CI "
              f"[{100*lo:+.0f}, {100*hi:+.0f}]  better/worse on {n_better}/{n_worse} entries")

    print("\nBudget sweep (diversified qe_tw + du_mt0):")
    for b in (1, 2, 3, 5, 8):
        fr = []
        for g, cands in sorted(pool.items()):
            p = problem_of(meta[g], args.arch)
            v = _frac_captured(cands, p, shortlist(cands, p, b, ["qe_tw", "du_mt0"]))
            if v is not None:
                fr.append(v)
        n = sum(len(v) for v in pool.values())
        print(f"  budget {b}: {b*len(pool):>4} measurements ({100*b*len(pool)/n:4.1f}% of brute "
              f"force) -> median {100*st.median(fr):5.1f}%  mean {100*st.mean(fr):5.1f}%  "
              f"worst {100*min(fr):+5.0f}%")
    print(f"\nCAVEAT: the ground truth here is ONE-SHOT timing per candidate (su0_compensate.py "
          f"enumerate, --iters 10). notes/su0-retune.md Task 3 found a top-3 pick that measured "
          f"+107% against shipped under 4 repeats after looking best at one shot. These "
          f"fractions grade the ORDERING, and are optimistic as an estimate of delivered "
          f"performance. n={len(pool)} entries is also small: read the CIs, not the point "
          f"estimates.")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("edit-info")
    a.add_argument("--edit", default="clamp:StaggerU=0")
    a.add_argument("--graph", default=str(DEFAULT_GRAPH))
    a.add_argument("--depth", type=int, default=2)
    a.set_defaults(fn=cmd_edit_info)

    s = sub.add_parser("scan")
    s.add_argument("--edit", default="uso:mandatory")
    s.add_argument("--arch", default="gfx1201")
    s.add_argument("--logic-root", default=str(
        ROOT.parent / "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full"))
    s.add_argument("--out", default=None)
    s.add_argument("--crosstab", action="store_true",
                   help="also cross the occupancy strata against origami's numMT_K class")
    s.set_defaults(fn=cmd_scan)

    b = sub.add_parser("predict")
    b.add_argument("--edit", default="clamp:StaggerU=0")
    b.add_argument("--entries", required=True)
    b.add_argument("--arch", default="gfx1201")
    b.set_defaults(fn=cmd_predict)

    c = sub.add_parser("shortlist")
    c.add_argument("--pool", required=True)
    c.add_argument("--arch", default="gfx1201")
    c.add_argument("--budget", type=int, default=3)
    c.add_argument("--scores", default=",".join(DEFAULT_SCORES))
    c.set_defaults(fn=cmd_shortlist)

    d = sub.add_parser("decide")
    d.add_argument("--edit", default="uso:mandatory")
    d.add_argument("--entries", required=True)
    d.add_argument("--pool", default=None)
    d.add_argument("--arch", default="gfx1201")
    d.add_argument("--budget", type=int, default=3)
    d.add_argument("--scores", default=",".join(DEFAULT_SCORES))
    d.add_argument("--population", default=None,
                   help="population CSV from `scan --out`; merged in as POPULATION rows")
    d.add_argument("--out", required=True)
    d.set_defaults(fn=cmd_decide)

    e = sub.add_parser("backtest")
    e.add_argument("--truth", required=True)
    e.add_argument("--arch", default="gfx1201")
    e.add_argument("--budget", type=int, default=3)
    e.add_argument("--boot", type=int, default=20000)
    e.add_argument("--seed", type=int, default=7)
    e.set_defaults(fn=cmd_backtest)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
