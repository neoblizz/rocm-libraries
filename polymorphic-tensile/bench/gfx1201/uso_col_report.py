#!/usr/bin/env python3
"""Usage: uso_col_report.py ab AB.csv [--out CELLS.csv] [--arms col,uso1[,map0]]
       uso_col_report.py gate GATE.csv --expect-cells N|SHAPE:TOKENS:INDEX,... --expect-arms A,B,...
                         [--reps 3] [--out SUMMARY.csv]
       uso_col_report.py args ARGS.csv

Reduce the uso-column-mode measurements (notes/uso-column-mode.md). Offline, no GPU.

ab   : per (cell, rep) deltas of each arm vs `base` from uso_col_bench.sh ab output. Each arm's
       value is the median of its ABBA slots; base uses its two ABBA slots only; the noise pair
       (nA, nB, both base) gives the null delta 100*(nB-nA)/base. Two retention rules are shown:
       STRICT (every slot status=converged and cv<=0.20, the graph-delta rule) and ALL (cv<=0.20
       only, sensitivity). The floor is reported two ways: median |null| (graph-delta's) and the
       sample SD of the signed null deltas. Per cell (shape, tokens), the rep deltas are averaged
       (geomean); a cell is "at parity" when |mean delta| <= max(floor_med, 2*SE) where SE is the
       standard error of its rep deltas, and mean and min agree in sign when it is called.
gate : per solution and arm, the bitwise verdicts: column clause, row clause, run-to-run, and
       the cross-arm hash identities the predictions name (col == base on mapping-0 launches,
       col == map0 on pinned mapping-1 launches), plus column-0 hash across token counts.
       The run must declare its frame: the cells (a count, or the exact shape:tokens:index list)
       and the arms. Exit 0: every declared (cell, arm, clause) has the exact repeats 1..reps,
       the pinned index and the arm's mode. Exit 1: the summary is written but at least one
       declared triple is incomplete (listed). Exit 2: the CSV's cells, arms or clauses differ
       from the declaration (a whole cell lost, an extra cell or arm); nothing is written, so
       a complete-looking subset is never emitted.
args : decoded internalArg0 per arm; checks that `col` differs from `base` only in the mapping
       bits and selects the same kernel.
"""
import argparse
import collections
import csv
import math
import re
import os
import statistics as st
import sys

# 0.20 is the published frame; USO_COL_CV_MAX=0.05 reproduces the reviewer's sensitivity frame.
CV_MAX = float(os.environ.get("USO_COL_CV_MAX", "0.20"))


def geo(vals):
    vals = list(vals)
    return 100.0 * (math.exp(sum(math.log(1 + v / 100.0) for v in vals) / len(vals)) - 1)


PREDECLARED = {("14336", "128", "4096", "10660"), ("28672", "512", "8192", "10555"),
               ("4096", "512", "4096", "10555")}


def ab(path, out, arms, ref="base"):
    rows = [r for r in csv.DictReader(open(path))]
    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    dims = {}
    for r in rows:
        key = (r["shape"], int(r["tokens"]), r["solution_index"], int(r["rep"]))
        dims[key[:3]] = (r["N_out"], r["K"])
        try:
            v = (float(r["mean_us"]), float(r["min_us"]), float(r["cv"]), r["status"])
        except ValueError:
            v = None
        cells[key][r["slot"]].append(v)

    recs = []
    for key, slots in sorted(cells.items()):
        need = sorted({"base", ref, "nA", "nB"} | set(arms))
        # SLOT rule (sensitivity): drop individual slots with cv > CV_MAX or no value; keep the
        # rep-cell if base and every arm keep at least one slot. CELL rule (graph-delta's): the
        # rep-cell is kept only if every slot is valid, cv <= CV_MAX (and, STRICT, converged).
        ok = {s: [v for v in slots.get(s, []) if v is not None and v[2] <= CV_MAX] for s in need}
        if not all(ok[s] for s in ["base", ref] + arms):
            continue
        whole = all(s in slots and len(ok[s]) == len(slots[s]) for s in need)
        strict = whole and all(v[3] == "converged" for s in need for v in slots[s])
        med = lambda s, i: st.median(v[i] for v in ok[s])
        bm, bn = med(ref, 0), med(ref, 1)
        b0 = med("base", 0)
        null = round(100.0 * (med("nB", 0) - med("nA", 0)) / b0, 3) if ok["nA"] and ok["nB"] else None
        rec = {"shape": key[0], "tokens": key[1], "solution_index": key[2], "rep": key[3],
               "strict": int(strict), "whole": int(whole),
               "base_mean_us": round(bm, 3), "base_min_us": round(bn, 3), "null_pct": null}
        for arm in arms:
            rec[f"{arm}_mean_pct"] = round(100.0 * (med(arm, 0) - bm) / bm, 3)
            rec[f"{arm}_min_pct"] = round(100.0 * (med(arm, 1) - bn) / bn, 3)
        recs.append(rec)
    if not recs:
        print("no usable cells", file=sys.stderr)
        return 1
    if out:
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(recs[0].keys()))
            w.writeheader()
            w.writerows(recs)
        print(f"wrote {out} ({len(recs)} rep-cells)")

    total = len({(r["shape"], r["tokens"], r["solution_index"], r["rep"]) for r in [
        dict(shape=k[0], tokens=k[1], solution_index=k[2], rep=k[3]) for k in cells]})
    for label, sel in (("STRICT (graph-delta rule)", [r for r in recs if r["strict"]]),
                       ("SLOT (drop bad slots only)", recs)):
        if not sel:
            print(f"\n== {label}: none")
            continue
        nulls = [r["null_pct"] for r in sel if r["null_pct"] is not None]
        fmed = st.median(abs(x) for x in nulls)
        fsd = st.stdev(nulls) if len(nulls) > 1 else float("nan")
        print(f"\n== {label} [cv <= {CV_MAX}, arms vs {ref}, null nB vs nA over base]: "
              f"{len(sel)} of {total} rep-cells retained; null delta: median |.| "
              f"{fmed:.2f}%, SD {fsd:.2f}%, mean {st.mean(nulls):+.2f}%")
        bands = collections.defaultdict(list)
        for r in sel:
            bands[r["tokens"]].append(r)
        hdr = "".join(f" {a+' mean':>11} {a+' min':>10}" for a in arms)
        print(f"{'tokens':>7} {'n':>4}{hdr}")
        for tok in sorted(bands) + ["ALL"]:
            g = sel if tok == "ALL" else bands[tok]
            cols = "".join(f" {geo(r[a+'_mean_pct'] for r in g):>+10.2f}% {geo(r[a+'_min_pct'] for r in g):>+9.2f}%"
                           for a in arms)
            print(f"{str(tok):>7} {len(g):>4}{cols}")
        within = {a: sum(abs(r[a + "_mean_pct"]) <= fmed for r in sel) for a in arms}
        print("rep-cells with |delta| <= median floor: "
              + ", ".join(f"{a} {within[a]}/{len(sel)}" for a in arms))
        print("\nper cell (geomean over reps; 'in-noise' = |mean| <= max(floor, 2*SE): a noise diagnostic,"
              " not proof of parity):")
        byc = collections.defaultdict(list)
        for r in sel:
            byc[(r["shape"], r["tokens"], r["solution_index"])].append(r)
        print(f"{'shape':<20}{'tok':>5}{'idx':>7}{'n':>3}" + "".join(
            f" {a:>8} {'+-2SE':>6} {'min':>7} {'verdict':>9}" for a in arms))
        for c, g in sorted(byc.items()):
            line = f"{c[0]:<20}{c[1]:>5}{c[2]:>7}{len(g):>3}"
            for a in arms:
                vals = [r[a + "_mean_pct"] for r in g]
                m, mn = geo(vals), geo(r[a + "_min_pct"] for r in g)
                se = st.stdev(vals) / math.sqrt(len(vals)) if len(vals) > 1 else float("nan")
                band = max(fmed, 2 * se) if not math.isnan(se) else fmed
                if abs(m) <= band:
                    verdict = "in-noise"
                elif (m > 0) != (mn > 0):
                    verdict = "unclear"
                else:
                    verdict = "slower" if m > 0 else "faster"
                line += f" {m:>+7.2f}% {2*se if not math.isnan(se) else 0:>5.2f} {mn:>+6.2f}% {verdict:>9}"
            print(line)
        kept = {(r["shape"], r["tokens"], r["solution_index"]) for r in sel}
        allc = sorted({k[:3] for k in cells})
        gone = [c for c in allc if c not in kept]
        print(f"cells: {len(kept)} of {len(allc)} have >= 1 retained rep"
              + (("; excluded: " + ", ".join(f"{c[0]}/{c[1]}/{c[2]}" for c in gone)) if gone else ""))
        # Reviewer's predeclared checks (M=N_out / N=tokens / K, solution index).
        hits = [(c, g) for c, g in byc.items()
                if (dims[c][0], str(c[1]), dims[c][1], c[2]) in PREDECLARED]
        if hits:
            print("predeclared checks (per rep: mean% / min%; null% of that rep):")
            for c, g in sorted(hits):
                for a in arms:
                    reps = " ".join(f"{r[a+'_mean_pct']:+.2f}/{r[a+'_min_pct']:+.2f}"
                                    f"(n{r['null_pct'] if r['null_pct'] is not None else 'NA'})"
                                    for r in sorted(g, key=lambda r: r["rep"]))
                    ms = {(r[a+"_mean_pct"] > 0) for r in g} | {(r[a+"_min_pct"] > 0) for r in g}
                    sign = ("+" if True in ms else "") + ("-" if False in ms else "")
                    print(f"  {dims[c][0]}/{c[1]}/{dims[c][1]} idx {c[2]} {a}: {reps}  sign(mean,min)={sign}")
    return 0


# The mode each gate arm must have launched with (option B arms b<G>, b<G>c, b<G>rt run under 1).
EXPECTED_USO = {"base": "0", "map0": "0", "col": "2", "uso1": "1"}


def expected_uso(arm):
    if arm in EXPECTED_USO:
        return EXPECTED_USO[arm]
    return "1" if re.fullmatch(r"b\d+(c|rt)?", arm) else None


def declared_cells(spec):
    """--expect-cells: a count, or the exact comma list of shape:tokens:solution_index."""
    if spec.isdigit():
        return int(spec), None
    named = set()
    for item in spec.split(","):
        parts = item.rsplit(":", 2)
        if len(parts) != 3 or not parts[1].isdigit():
            raise SystemExit(f"--expect-cells: {item!r} is not shape:tokens:solution_index")
        named.add((parts[0], int(parts[1]), parts[2]))
    return len(named), named


def gate(path, out, want_reps, expect_arms, expect_cells):
    rows = [r for r in csv.DictReader(open(path)) if r["rep"] != "0"]
    norun = [r for r in csv.DictReader(open(path)) if r["rep"] == "0"]
    by = collections.defaultdict(list)
    for r in rows:
        by[(r["shape"], int(r["tokens"]), r["solution_index"], r["arm"], r["clause"])].append(r)
    # The declared frame: the declared cells x the declared arms x both clauses. A (cell, arm,
    # clause) with no record at all (every repeat deleted) is an incomplete fail, not skipped.
    # A frame that differs from the declaration (a whole cell lost, an extra cell, an undeclared
    # arm or clause) is rejected before anything is written: every surviving triple can be
    # internally valid, so the subset would otherwise look complete (pt/codex-review round 28,
    # pt/codex-review-2 round 3).
    cells = sorted({k[:3] for k in by} | {(r["shape"], int(r["tokens"]), r["solution_index"]) for r in norun})
    arms = expect_arms
    want_cells, named = expect_cells
    problems = []
    if len(cells) != want_cells:
        problems.append(f"{len(cells)} cells in the CSV, {want_cells} declared")
    if named is not None and set(cells) != named:
        problems.append(f"declared cells missing {sorted(named - set(cells))}, "
                        f"undeclared cells present {sorted(set(cells) - named)}")
    seen_arms = {k[3] for k in by} | {r["arm"] for r in norun}
    if seen_arms - set(arms):
        problems.append(f"undeclared arms present {sorted(seen_arms - set(arms))}")
    seen_clauses = {k[4] for k in by} | {r["clause"] for r in norun}
    if seen_clauses - {"row", "col"}:
        problems.append(f"unknown clauses present {sorted(seen_clauses - {'row', 'col'})}")
    if problems:
        for p in problems:
            print(f"REJECTED: {p}")
        print("REJECTED: the CSV does not match the declared frame; no summary written")
        return 2
    for c in cells:
        for arm in arms:
            for clause in ("row", "col"):
                by.setdefault(c + (arm, clause), [])
    summary = []
    for (shape, tok, si, arm, clause), g in sorted(by.items()):
        if not g:
            summary.append({"shape": shape, "tokens": tok, "solution_index": si, "arm": arm,
                            "clause": clause, "algo": "", "reps": 0, "complete": 0,
                            "uniform_all_reps": 0, "max_distinct": "", "of": "", "first_diff": "",
                            "run_to_run_identical": 0, "hash": "", "col0": "", "kernel_mt": ""})
            continue
        algos = {r["algo"] for r in g}
        hashes = {r["hash"] for r in g}
        # Both verdicts need the exact repeat IDs 1..reps, and a pinned row must have run the
        # pinned algo (a stray repeat 4 or algo 730 must not score as a pass).
        # It must also have run under the arm's mode (a row relabelled uso 0 must not count).
        want_uso = expected_uso(arm)
        modes = {r["uso"] for r in g}
        complete = (sorted((r["rep"] for r in g), key=int) == [str(i) for i in range(1, want_reps + 1)]
                    and (si == "-1" or all(r["algo"] == si for r in g))
                    and (modes == {want_uso} if want_uso is not None else len(modes) == 1))
        summary.append({"shape": shape, "tokens": tok, "solution_index": si, "arm": arm,
                        "clause": clause, "algo": "/".join(sorted(algos)), "reps": len(g),
                        # A (cell, arm, clause) passes only with every expected repeat present:
                        # a dropped repeat must not leave a "2/2" that was never run 3 times.
                        "complete": int(complete),
                        "uniform_all_reps": int(complete and all(r["distinct"] == "1" for r in g)),
                        "max_distinct": max(int(r["distinct"]) for r in g),
                        "of": g[0]["of"], "first_diff": g[0]["first_diff"],
                        "run_to_run_identical": int(complete and len(hashes) == 1),
                        "hash": g[0]["hash"], "col0": g[0]["col0"],
                        "kernel_mt": next((t for t in g[0]["kernel"].split("_") if t.startswith("MT")), "")})
    if out:
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
            w.writeheader()
            w.writerows(summary)
        print(f"wrote {out}")
    for s in summary:
        if not s["complete"]:
            print(f"INCOMPLETE: {s['shape']} {s['tokens']} {s['solution_index']} {s['arm']} {s['clause']} "
                  f"reps={s['reps']} want={want_reps} (counted as fail)")
    for r in norun:
        print("NO RUN:", r["shape"], r["tokens"], r["solution_index"], r["arm"], r["clause"], r["kernel"])
    print(f"\n{'arm':>5} {'clause':>6}  uniform/ran  run-to-run identical")
    agg = collections.defaultdict(lambda: [0, 0, 0])
    for s in summary:
        a = agg[(s["arm"], s["clause"])]
        a[0] += s["uniform_all_reps"]; a[1] += 1; a[2] += s["run_to_run_identical"]
    for (arm, clause), (u, n, rr) in sorted(agg.items()):
        print(f"{arm:>5} {clause:>6}  {u:>3}/{n:<3}        {rr}/{n}")
    # cross-arm identities on the column clause
    idx = {(s["shape"], s["tokens"], s["solution_index"], s["arm"], s["clause"]): s for s in summary}
    print("\ncross-arm identity of full D (col clause input):")
    pairs = [("col", "base"), ("col", "map0"), ("col", "uso1")]
    for a1, a2 in pairs:
        same = diff = 0; ex = []
        for (shape, tok, si, arm, clause), s in idx.items():
            if arm != a1 or clause != "col":
                continue
            o = idx.get((shape, tok, si, a2, clause))
            if not o:
                continue
            if o["algo"] != s["algo"]:
                ex.append(f"{shape}/{tok}: algo {s['algo']} vs {o['algo']}")
            if o["hash"] == s["hash"]:
                same += 1
            else:
                diff += 1
        if same + diff:
            print(f"  D({a1}) == D({a2}): {same}/{same+diff}" + (f"   (selection differs: {ex})" if ex else ""))
    # column 0 across token counts (same solution index, same arm)
    print("\ncolumn-0 hash across token counts (col clause; same solution; reported, out of gate scope):")
    xt = collections.defaultdict(dict)
    for s in summary:
        if s["clause"] == "col" and s["solution_index"] != "-1":
            xt[(s["shape"], s["solution_index"], s["arm"])][s["tokens"]] = s["col0"]
    agg2 = collections.defaultdict(lambda: [0, 0])
    for (shape, si, arm), d in xt.items():
        if len(d) > 1:
            agg2[arm][0] += int(len(set(d.values())) == 1); agg2[arm][1] += 1
    for arm, (s_, n) in sorted(agg2.items()):
        print(f"  {arm:>5}: column 0 identical at 128 and 512 tokens on {s_}/{n} (shape, solution)")
    incomplete = sum(not s["complete"] for s in summary)
    print(f"\ndeclared frame: {len(cells)} cells x {len(arms)} arms x 2 clauses = {len(summary)} triples, "
          f"{len(summary) - incomplete} complete" + (f", {incomplete} INCOMPLETE (exit 1)" if incomplete else ""))
    return 1 if incomplete else 0


def args(path):
    rows = list(csv.DictReader(open(path)))
    by = collections.defaultdict(dict)
    for r in rows:
        by[(r["shape"], r["tokens"], r["solution_index"])][r["arm"]] = r
    print(f"{'shape':<20}{'tok':>5}{'idx':>7}  {'base':>11} {'col':>11} {'uso1':>11} {'map0':>11}  same-kernel  only-mapping-bits")
    ok = 0
    for k, d in sorted(by.items()):
        b, c = d.get("base"), d.get("col")
        if not b or not c:
            continue
        samek = b["kernel"] == c["kernel"]
        bits = ""
        if b["internalArg0"] and c["internalArg0"]:
            x = int(b["internalArg0"], 16) ^ int(c["internalArg0"], 16)
            bits = "yes" if (x & ~(0x7 << 29)) == 0 else f"NO (xor {x:#x})"
            ok += int(samek and bits == "yes" and int(c["StaggerUMapping"]) == 0)
        print(f"{k[0]:<20}{k[1]:>5}{k[2]:>7}  " + " ".join(
            f"{d[a]['internalArg0'] if a in d else '':>11}" for a in ("base", "col", "uso1", "map0"))
            + f"  {str(samek):>11}  {bits}   base map={b['StaggerUMapping']} SU={b['StaggerU']} sh={b['strideShift']}"
            + f" MT={next((t for t in b['kernel'].split('_') if t.startswith('MT')), '')}")
    print(f"\ncol = same kernel, only mapping bits changed, mapping 0: {ok}/{len(by)}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["ab", "gate", "args"])
    ap.add_argument("csv")
    ap.add_argument("--out")
    ap.add_argument("--arms", default="col,uso1")
    ap.add_argument("--ref", default="base", help="ab: reference slot the arms are compared with")
    ap.add_argument("--reps", type=int, default=3, help="gate: expected repeats per (cell, arm, clause)")
    ap.add_argument("--expect-arms", help="gate (required): comma list of the arms the run declared")
    ap.add_argument("--expect-cells",
                    help="gate (required): number of cells the run declared, or the exact comma list "
                         "of shape:tokens:solution_index")
    a = ap.parse_args()
    if a.what == "ab":
        return ab(a.csv, a.out, a.arms.split(","), a.ref)
    if a.what == "gate":
        if not a.expect_cells or not a.expect_arms:
            ap.error("gate needs the declared frame: --expect-cells and --expect-arms")
        return gate(a.csv, a.out, a.reps, a.expect_arms.split(","), declared_cells(a.expect_cells))
    return args(a.csv)


if __name__ == "__main__":
    sys.exit(main())
