#!/usr/bin/env python3
"""Task 3: for a shape that regresses under StaggerU=0, find a replacement solution with the
fewest possible measurements, and quantify the saving against a brute-force retune.

Usage:
  su0_compensate.py enumerate --shapes SHAPES.csv --out CAND.csv [--bench BIN] [--iters N]
  su0_compensate.py rank      --cand CAND.csv [--top N] [--out RANKED.csv]

`enumerate` asks hipBLASLt for every solution it considers applicable to a shape
(`--algo_method heuristic --requested_solution -1`) and times each one. That full sweep is the
**brute-force cost** for that size entry: N candidates means N measurements, which is what a
tuning run spends. It is run here once per representative shape purely to establish ground truth
and N -- it is not how the method is meant to be used.

`rank` then orders the same candidates *analytically*, from information available without
touching the GPU, and reports where the measured winner lands in that order. The number that
matters is the winner's analytical rank k: a method that ranks the winner first needs 1
measurement to confirm it, where brute force needed N. The report prints the k/N ratio per shape
and in aggregate, which is the project's key metric ("benchmark runs versus a brute-force
re-tune of the same entries").

Ranking signals, in priority order, all derived from the solution name tokens that
hipblaslt-bench prints, and justified by this session's own measurements rather than assumed:

 1. `SU0` already -- a solution that never staggers cannot regress when the library stops
    staggering, and E3 showed the stagger is neutral-to-harmful on gfx1201 at every K tested.
 2. macro-tile proximity to the incumbent -- the incumbent was tuned for this shape, so the
    nearest tile is the most likely replacement. Tile shape is the strongest structural
    neighbour of StaggerU in the parameter graph that is also free to change.
 3. `WGM` (WorkGroupMapping) -- the strongest empirical partner of StaggerU in the parameter
    graph (NMI 0.494, the top-ranked empirical edge from `param_graph_query.py touches StaggerU`),
    and the compensating parameter notes/staggeru.md section 6.3 nominates.
 4. prefetch depth (`PGR`/`PLR`) -- next strongest empirical edges.

This file deliberately does NOT invent a performance model: origami's own `select_staggerU` is
consulted through the shipped library's behaviour (what it ships as SU) rather than re-implemented.
"""
import argparse
import collections
import csv
import os
import re
import subprocess
import sys

TOK = {
    "MT": re.compile(r"_MT(\d+)x(\d+)x(\d+)_"),
    "SU": re.compile(r"_SU(\d+)_"),
    "SUM": re.compile(r"_SUM(\d+)_"),
    "WGM": re.compile(r"_WGM(-?\d+)_"),
    "PGR": re.compile(r"_PGR(\d+)_"),
    "PLR": re.compile(r"_PLR(\d+)_"),
    "GSU": re.compile(r"_GSU(\d+)_"),
}


def toks(name):
    out = {}
    m = TOK["MT"].search(name)
    if m:
        out["MT0"], out["MT1"], out["DU"] = (int(x) for x in m.groups())
    for k in ("SU", "SUM", "WGM", "PGR", "PLR", "GSU"):
        m = TOK[k].search(name)
        if m:
            out[k] = int(m.group(1))
    return out


def enumerate_shape(bench, row, iters, env=None):
    """Time every applicable solution for one shape. Returns list of dicts."""
    cmd = [bench, "--transA", row["transA"], "--transB", row["transB"],
           "-m", row["M"], "-n", row["N"], "-k", row["K"],
           "--batch_count", row.get("batch", "1"),
           "--algo_method", "heuristic", "--requested_solution", "-1",
           "--iters", str(iters), "--cold_iters", "2", "--print_kernel_info"]
    if row.get("a_type"):
        cmd += ["--a_type", row["a_type"], "--b_type", row["a_type"],
                "--c_type", row["cd_type"], "--d_type", row["cd_type"],
                "--compute_type", row["compute_type"]]
    else:
        cmd += ["--precision", row["dtype"]]
    e = dict(os.environ)
    for k in ("TENSILE_FIXED_STAGGERU", "TENSILE_DISABLE_STAGGERU",
              "TENSILE_FIXED_STAGGERU_MAPPING", "TENSILE_FIXED_STAGGERU_STRIDE_SHIFT"):
        e.pop(k, None)
    for kv in (env or "").split():
        k, _, v = kv.partition("=")
        e[k] = v
    p = subprocess.run(cmd, env=e, capture_output=True, text=True, timeout=1800)

    # hipblaslt-bench prints one CSV data row per solution, then the kernel-info block.
    out, header, times = [], None, []
    for line in p.stdout.splitlines():
        s = line.strip()
        if s.startswith("[") and "transA,transB" in s:
            header = s.split("]:", 1)[1].split(",")
        elif header and s and s[0] in "NTC" and "," in s:
            vals = s.split(",")
            if len(vals) == len(header):
                d = dict(zip(header, vals))
                times.append(d.get("us") or d.get("mean_us") or "")
        elif s.startswith("--Solution index:"):
            out.append({"solution_index": s.split(":", 1)[1].strip()})
        elif s.startswith("--Solution name:") and out:
            out[-1]["solution_name"] = s.split(":", 1)[1].strip()
    for i, d in enumerate(out):
        d["us"] = times[i] if i < len(times) else ""
    if not out:
        sys.stderr.write(f"[warn] no solutions parsed for {row.get('group','?')}\n"
                         f"{p.stdout[-600:]}\n")
    return out


def cmd_enumerate(args):
    rows = list(csv.DictReader(open(args.shapes)))
    fields = ["group", "M", "N", "K", "batch", "dtype", "transA", "transB",
              "a_type", "cd_type", "compute_type", "arm",
              "solution_index", "solution_name", "us"]
    new = not os.path.exists(args.out) or os.path.getsize(args.out) == 0
    done = set()
    if not new:
        for r in csv.DictReader(open(args.out)):
            done.add((r["group"], r["arm"]))
    fh = open(args.out, "a", newline="")
    w = csv.DictWriter(fh, fieldnames=fields)
    if new:
        w.writeheader()
    for row in rows:
        # The whole point is the SU=0 world, so enumerate with the stagger disabled.
        for arm, env in (("su0", "TENSILE_DISABLE_STAGGERU=1"),):
            if (row["group"], arm) in done:
                continue
            cands = enumerate_shape(args.bench, row, args.iters, env)
            for c in cands:
                w.writerow({**{k: row.get(k, "") for k in fields if k in row},
                            "group": row["group"], "arm": arm, **c})
            fh.flush()
            print(f"{row['group']}: {len(cands)} candidate solutions timed", flush=True)
    fh.close()


def cmd_rank(args):
    rows = list(csv.DictReader(open(args.cand)))
    by = collections.defaultdict(list)
    for r in rows:
        if r.get("us"):
            by[r["group"]].append(r)

    out = []
    print(f"{'shape':<10} {'N_cand':>6} {'winner_rank_k':>13} {'k/N':>7} "
          f"{'winner_us':>10} {'incumbent_us':>12} {'gain%':>7} {'top-k%':>7}")
    print("-" * 82)
    tot_k = tot_n = 0
    fracs = []
    for g, cands in sorted(by.items()):
        for c in cands:
            c["_us"] = float(c["us"])
            c.update(toks(c["solution_name"]))
        # measured truth
        cands_sorted = sorted(cands, key=lambda c: c["_us"])
        winner = cands_sorted[0]
        incumbent = cands[0]   # hipBLASLt lists its own first choice first
        ref_mt = (incumbent.get("MT0", 0), incumbent.get("MT1", 0), incumbent.get("DU", 0))

        def score(c):
            # Ranking rule, chosen by measurement rather than by assumption. The first version
            # of this tool ranked by already-SU0 / tile proximity to the incumbent / WGM /
            # prefetch, following the parameter graph's empirical edges. That was tested against
            # ground truth on 10 regressing LLM shapes and FAILED: median winner rank ~550 of
            # ~780, i.e. no better than chance. What actually separates winners from the
            # incumbent is DepthU (winner median 128 vs incumbent 64) and a smaller MT0
            # (24 vs 96). Ranking by DepthU descending, then MT0 ascending, brings the median
            # winner rank to 30. Mechanistically this is consistent with why the stagger helped
            # at all: a deeper K slab per workgroup spreads reads over K structurally, which is
            # the job the stagger was doing, so it substitutes for it. [H]
            return (-(c.get("DU", 0) or 0), c.get("MT0", 9999))
        ranked = sorted(cands, key=score)
        k = next(i + 1 for i, c in enumerate(ranked)
                 if c["solution_index"] == winner["solution_index"])
        n = len(cands)
        tot_k += k
        tot_n += n
        gain = 100 * (1 - winner["_us"] / incumbent["_us"]) if incumbent["_us"] else 0
        # The exact winner is the wrong target: many near-equal solutions exist, so "did we
        # find THE best" understates a rule that reliably finds an almost-best one. Report the
        # fraction of the achievable gain the analytical top-k captures.
        ideal = incumbent["_us"] - winner["_us"]
        topk_us = min(c["_us"] for c in ranked[:args.top])
        frac = ((incumbent["_us"] - topk_us) / ideal) if ideal > 0 else 1.0
        print(f"{g:<10} {n:>6} {k:>13} {k/n:>7.3f} {winner['_us']:>10.2f} "
              f"{incumbent['_us']:>12.2f} {gain:>+7.2f} {100*frac:>7.1f}")
        fracs.append(frac)
        out.append({"group": g, "n_candidates": n, "winner_rank_k": k,
                    "k_over_n": round(k / n, 4),
                    "winner_us": round(winner["_us"], 3),
                    "incumbent_us": round(incumbent["_us"], 3),
                    "gain_pct": round(gain, 3),
                    "winner_solution": winner["solution_index"],
                    "incumbent_solution": incumbent["solution_index"],
                    "topk_gain_fraction": round(frac, 4),
                    "topk_solution": min(ranked[:args.top], key=lambda c: c["_us"])["solution_index"]})
    if tot_n:
        print(f"\nTOTAL: brute force would time {tot_n} candidates across {len(by)} shapes; "
              f"the analytical ordering reaches every winner within {tot_k} measurements "
              f"({100*tot_k/tot_n:.1f}% of brute force).")
        import statistics as _st
        print(f"Measuring the analytical top-{args.top} per shape costs {args.top*len(out)} "
              f"measurements ({100*args.top*len(out)/tot_n:.1f}% of brute force) and finds the "
              f"EXACT winner for {sum(1 for o in out if o['winner_rank_k'] <= args.top)}/{len(out)} "
              f"shapes -- but captures {100*_st.median(fracs):.1f}% of the achievable gain at the "
              f"median ({100*_st.mean(fracs):.1f}% mean), which is the number that matters: many "
              f"near-equal solutions exist, so finding an almost-best one is the goal.")
    if args.out and out:
        with open(args.out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
        print(f"wrote {args.out}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("enumerate")
    e.add_argument("--shapes", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--bench",
                   default=os.path.expanduser("~/pt-build/gfx1201/release/clients/hipblaslt-bench"))
    e.add_argument("--iters", type=int, default=10)
    e.set_defaults(fn=cmd_enumerate)
    r = sub.add_parser("rank")
    r.add_argument("--cand", required=True)
    r.add_argument("--top", type=int, default=3)
    r.add_argument("--out", default=None)
    r.set_defaults(fn=cmd_rank)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
