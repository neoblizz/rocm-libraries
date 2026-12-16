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
       Each (cell, rep) block is validated before either rule (pt/codex-review-2 round 17). Its
       rows, in file order, must be the drivers' schedule `base a1..ak ak..a1 base nA nB`
       (uso_col_bench.sh SLOTS, uso_col_optb_ab.sh base + arms + reversed + nA nB): every slot
       exactly once, in order, with the same arm list in every block of the file; arm = slot
       label (nA, nB: base); K, N_out, dtype constant in the block and in the cell (shape,
       tokens, index); each slot either failed (every timing field empty or '-': no value, as
       before) or timed with mean_us > 0, min_us > 0, min_us <= mean_us, cv >= 0 and a status.
       A malformed block (a negative cv or minimum, a minimum above the mean, a missing, extra or
       swapped slot, a wrong arm or K) is excluded from both rules and listed on stderr with its
       reason; --out is then not written and the exit is 1. When blocks disagree on the arm list
       or a cell's K/N_out/dtype, the blocks that differ from what most share are malformed (all
       of them when no value has a strict plurality). Well-formed blocks that are noisy or over
       the cv cut are handled by the two rules as before.
gate : per solution and arm, the bitwise verdicts: column clause, row clause, run-to-run, and
       the cross-arm hash identities the predictions name (col == base on mapping-0 launches,
       col == map0 on pinned mapping-1 launches), plus column-0 hash across token counts.
       The run must declare its frame: the cells (a count, or the exact shape:tokens:index list)
       and the arms. Exit 0: every declared (cell, arm, clause) has the exact repeats 1..reps,
       the pinned index and the arm's mode, and no damaged or contradictory record. Exit 1: the
       summary is written but at least one declared triple is incomplete or invalid (listed,
       scored 0/0/0). Exit 2: the CSV's cells, arms or clauses differ from the declaration (a
       whole cell lost, an extra cell or arm), or a record's shape, tokens or index cannot be
       read; nothing is written, so a complete-looking subset is never emitted.
       A triple is invalid (pt/codex-review-2 round 15) when a record of it has: a non-integer
       field; `of` other than the clause's extent (row: N_out, the harness M; col: tokens, the
       harness N); distinct outside 1..of; first_diff -1 without distinct 1 or the reverse;
       first_diff j outside 1..of-1, or distinct > 1+of-j (columns 0..j-1 share one hash); a
       hash, or col0 when the CSV has that column, that is not 16 hex digits; a kernel name
       without _MT<m>x<n>x<k>_. Also when a NO_RUN record (rep 0, empty results) shares its
       triple with launched repeats or another NO_RUN record, or when records disagree on N_out/K
       within a cell, or within a (cell, arm) across both clauses and all repeats on algo/kernel
       or, for an arm with no expected mode, on uso. A disagreement is charged to the triples
       whose records differ from the value most records share, or to all of them when no value
       has a strict plurality.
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

# The drivers write integers with printf / $((...)): no '+', no leading zeros, no spaces.
INT_RE = re.compile(r"0|-?[1-9]\d*")
HEX16 = re.compile(r"[0-9a-f]{16}")  # the harness prints %016llx


def num(text, low):
    """int(text) if it is a canonical decimal integer >= low, else None."""
    return int(text) if text is not None and INT_RE.fullmatch(text) and int(text) >= low else None


def read_rows(path):
    """(header, records, ids of records with too few or too many fields; their gaps read as '')."""
    with open(path) as f:
        reader = csv.DictReader(f)
        header, rows, ragged = list(reader.fieldnames or []), [], set()
        for r in reader:
            if r.pop(None, None) is not None or None in r.values():
                r = {k: "" if v is None else v for k, v in r.items()}
                ragged.add(id(r))
            rows.append(r)
    return header, rows, ragged


def disagreeing(items):
    """items: [(value, owner)] that must agree. Returns (owners charged, the shared value): nobody
    when unanimous; the owners of the other values when one value has a strict plurality; every
    owner when none has (the disagreement cannot be attributed)."""
    counts = collections.Counter(v for v, _o in items).most_common(2)
    if len(counts) < 2:
        return set(), None
    if counts[0][1] == counts[1][1]:
        return {o for _v, o in items}, None
    return {o for v, o in items if v != counts[0][0]}, counts[0][0]


AB_KEY = ("shape", "tokens", "solution_index", "rep")
AB_COLUMNS = AB_KEY + ("K", "N_out", "dtype", "slot", "arm", "mean_us", "min_us", "cv", "status")
TIMING = ("mean_us", "min_us", "cv", "status")
NO_VALUE = ("", "-")  # the drivers write a slot whose launch or parse failed as empty or '-' fields


def ab_schedule(slots):
    """The arms (a1..ak) of the drivers' ABBA order `base a1..ak ak..a1 base nA nB`, k >= 1 and the
    a_i distinct, or None when `slots` is not in that order."""
    head = slots[:-2]
    arms = head[1:len(head) // 2]
    if (len(slots) < 6 or slots[-2:] != ["nA", "nB"] or len(head) % 2 or head != head[::-1]
            or head[0] != "base" or len(set(arms)) != len(arms) or set(arms) & {"", "base", "nA", "nB"}):
        return None
    return tuple(arms)


def ab_timing_defect(r):
    """None for a timed slot with sane values or a failed slot (no value); else what is wrong."""
    if all(r[f] in NO_VALUE for f in TIMING):
        return None
    try:
        mean, low, cv = float(r["mean_us"]), float(r["min_us"]), float(r["cv"])
    except ValueError:
        return f"partial timing {[r[f] for f in TIMING]}"
    if not all(math.isfinite(x) for x in (mean, low, cv)):
        return f"non-finite timing {[r[f] for f in TIMING]}"
    if mean <= 0 or low <= 0:
        return f"mean_us {r['mean_us']} / min_us {r['min_us']} (must be > 0)"
    if low > mean:
        return f"min_us {r['min_us']} above mean_us {r['mean_us']}"
    if cv < 0:
        return f"negative cv {r['cv']}"
    if r["status"] in NO_VALUE:
        return "timed but no status"
    return None


def ab_block_defect(g):
    """Why one (cell, rep) block, its rows in file order, is malformed, or None."""
    r0 = g[0]
    if (not r0["shape"] or num(r0["tokens"], 1) is None or num(r0["solution_index"], -1) is None
            or num(r0["rep"], 1) is None):
        return "key is not shape, tokens >= 1, solution_index >= -1, rep >= 1"
    for f in ("K", "N_out", "dtype"):
        if len({r[f] for r in g}) != 1:
            return f"{f} differs between slots ({', '.join(sorted({r[f] for r in g}))})"
    if num(r0["K"], 1) is None or num(r0["N_out"], 1) is None or not r0["dtype"]:
        return f"K {r0['K']!r}, N_out {r0['N_out']!r}, dtype {r0['dtype']!r}"
    slots = [r["slot"] for r in g]
    if ab_schedule(slots) is None:
        return f"slots [{' '.join(slots)}] are not base, arms, reversed arms, base, nA, nB"
    for i, r in enumerate(g, 1):
        want = "base" if r["slot"] in ("nA", "nB") else r["slot"]
        why = f"arm {r['arm']!r}, the slot needs {want!r}" if r["arm"] != want else ab_timing_defect(r)
        if why:
            return f"slot {i} ({r['slot']}): {why}"
    return None


def ab(path, out, arms, ref="base"):
    header, rows, ragged = read_rows(path)
    lacking = [c for c in AB_COLUMNS if c not in header]
    if lacking:
        print(f"REJECTED: {path} has no column(s) {lacking}", file=sys.stderr)
        return 1
    blocks = collections.OrderedDict()
    for r in rows:
        blocks.setdefault(tuple(r[f] for f in AB_KEY), []).append(r)
    # Validate every block before either rule (pt/codex-review-2 round 17): a strict slot is not a
    # complete block. Then one arm list for the file (each driver run writes one schedule) and one
    # K/N_out/dtype per cell across its reps.
    bad = {}
    for k, g in blocks.items():
        why = "a record has too few or too many fields" if any(id(r) in ragged for r in g) else ab_block_defect(g)
        if why:
            bad[k] = why
    for what, unit, value in (
            ("arm list", lambda k: None, lambda g: ab_schedule([r["slot"] for r in g])),
            ("K/N_out/dtype", lambda k: k[:3], lambda g: tuple(g[0][f] for f in ("K", "N_out", "dtype")))):
        units = collections.defaultdict(list)
        for k, g in blocks.items():
            if k not in bad:
                units[unit(k)].append((value(g), k))
        for items in units.values():
            charged, common = disagreeing(items)
            for k in charged:
                bad[k] = (f"{what} {value(blocks[k])} differs from the other blocks"
                          + (f" ({common})" if common else " (no majority)"))
    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    dims = {}
    for k, g in blocks.items():
        if k in bad:
            continue
        key = (k[0], int(k[1]), k[2], int(k[3]))
        for r in g:
            dims[key[:3]] = (r["N_out"], r["K"])
            v = None if all(r[f] in NO_VALUE for f in TIMING) else (
                float(r["mean_us"]), float(r["min_us"]), float(r["cv"]), r["status"])
            cells[key][r["slot"]].append(v)
    if bad:
        print(f"MALFORMED: {len(bad)} of {len(blocks)} (cell, rep) blocks excluded from STRICT and SLOT; "
              f"{out or 'no summary'} not written (exit 1):", file=sys.stderr)
        for k, why in bad.items():
            print(f"  {k[0]}/{k[1]}/{k[2]} rep {k[3]}: {why}", file=sys.stderr)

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
    if not any(r["null_pct"] is not None for r in recs):
        # Without one usable null pair there is no A/A floor, so no delta can be judged: fail closed.
        print(f"NO_FLOOR: none of {len(recs)} usable rep-cells has a timed null pair (nA, nB); "
              f"{out or 'no summary'} not written (exit 1)", file=sys.stderr)
        return 1
    if out and not bad:
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(recs[0].keys()))
            w.writeheader()
            w.writerows(recs)
        print(f"wrote {out} ({len(recs)} rep-cells)")

    total = len(blocks)  # every (cell, rep) block in the CSV, malformed ones included
    for label, sel in (("STRICT (graph-delta rule)", [r for r in recs if r["strict"]]),
                       ("SLOT (drop bad slots only)", recs)):
        if not sel:
            print(f"\n== {label}: none")
            continue
        nulls = [r["null_pct"] for r in sel if r["null_pct"] is not None]
        if not nulls:
            print(f"\n== {label}: {len(sel)} rep-cells, none with a timed null pair: no floor, not summarised")
            continue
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
        allc = sorted({(k[0], int(k[1]), k[2]) for k in blocks if num(k[1], 1) is not None})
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
    return 1 if bad else 0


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


GATE_COLUMNS = ("shape", "N_out", "tokens", "K", "solution_index", "arm", "uso", "clause", "rep", "algo",
                "distinct", "of", "first_diff", "hash", "kernel")  # col0 is checked when present
KERNEL_RE = re.compile(r"[^\s,]*_MT\d+x\d+x\d+_[^\s,]*")


def gate_key(r):
    return (r["shape"], int(r["tokens"]), r["solution_index"], r["arm"], r["clause"])


def gate_record_defect(r, has_col0):
    """Why one gate record is damaged or impossible, or None. rep 0 is a NO_RUN record (the gate
    scripts write it when a launch printed no ALGO line); rep >= 1 is one launch's ALGO line."""
    if num(r["N_out"], 1) is None or num(r["K"], 1) is None or num(r["uso"], -1) is None:
        return f"N_out {r['N_out']!r}, K {r['K']!r}, uso {r['uso']!r}"
    digests = ("hash", "col0") if has_col0 else ("hash",)
    rep = num(r["rep"], 0)
    if rep == 0:
        if (any(r[f] for f in ("algo", "distinct", "of", "first_diff") + digests)
                or not r["kernel"].startswith("NO_RUN")):
            return "rep 0 is not a NO_RUN record (empty results, kernel NO_RUN ...)"
        return None
    if rep is None:
        return f"rep {r['rep']!r}"
    algo, distinct, of, fd = num(r["algo"], 0), num(r["distinct"], 1), num(r["of"], 1), num(r["first_diff"], -1)
    if None in (algo, distinct, of, fd):
        return f"rep {rep}: algo/distinct/of/first_diff {r['algo']!r}/{r['distinct']!r}/{r['of']!r}/{r['first_diff']!r}"
    # The harness compares the M rows of D in row mode and the N columns in col mode; the gate
    # scripts launch it as M = N_out, N = tokens.
    axis, extent = ("N_out", num(r["N_out"], 1)) if r["clause"] == "row" else ("tokens", int(r["tokens"]))
    if of != extent:
        return f"rep {rep}: of {of}, the {r['clause']} clause spans {axis} {extent}"
    if distinct > of or (distinct == 1) != (fd == -1) or (fd != -1 and not 1 <= fd < of):
        return f"rep {rep}: {distinct} distinct of {of} contradicts first_diff {fd}"
    if fd > 0 and distinct > 1 + of - fd:
        return f"rep {rep}: {distinct} distinct with first_diff {fd} of {of} (at most {1 + of - fd})"
    for f in digests:
        if not HEX16.fullmatch(r[f]):
            return f"rep {rep}: {f} {r[f]!r} is not 16 hex digits"
    if r["kernel"].startswith("NO_RUN") or not KERNEL_RE.fullmatch(r["kernel"]):
        return f"rep {rep}: kernel {r['kernel'][:40]!r} has no _MT<m>x<n>x<k>_"
    return None


def gate(path, out, want_reps, expect_arms, expect_cells):
    header, records, ragged = read_rows(path)
    lacking = [c for c in GATE_COLUMNS if c not in header]
    if lacking:
        print(f"REJECTED: the CSV has no column(s) {lacking}; no summary written")
        return 2
    has_col0 = "col0" in header
    # A record whose cell cannot be read cannot be placed in the declared frame.
    unkeyed = [n for n, r in enumerate(records, 1)
               if not r["shape"] or num(r["tokens"], 1) is None or num(r["solution_index"], -1) is None]
    records = [r for r in records if r["shape"] and num(r["tokens"], 1) is not None
               and num(r["solution_index"], -1) is not None]
    rows = [r for r in records if r["rep"] != "0"]
    norun = [r for r in records if r["rep"] == "0"]
    by = collections.defaultdict(list)
    for r in rows:
        by[gate_key(r)].append(r)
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
    if unkeyed:
        problems.append(f"record(s) {unkeyed[:5]} have no readable shape, tokens or solution_index")
    if problems:
        for p in problems:
            print(f"REJECTED: {p}")
        print("REJECTED: the CSV does not match the declared frame; no summary written")
        return 2
    for c in cells:
        for arm in arms:
            for clause in ("row", "col"):
                by.setdefault(c + (arm, clause), [])
    # Record integrity (pt/codex-review-2 round 15): a triple with a damaged, impossible or
    # contradictory record fails (INVALID, scored 0/0/0), whatever its repeat IDs say.
    invalid = collections.defaultdict(list)
    for r in rows + norun:
        why = "a record has too few or too many fields" if id(r) in ragged else gate_record_defect(r, has_col0)
        if why:
            invalid[gate_key(r)].append(why)
    for k, n in collections.Counter(gate_key(r) for r in norun).items():
        if by.get(k):
            invalid[k].append(f"a NO_RUN record and {len(by[k])} launched repeats")
        if n > 1:
            invalid[k].append(f"{n} NO_RUN records")
    # One N_out/K per cell; one algo and kernel per (cell, arm) over both clauses and every repeat,
    # and one mode there when the arm has no expected mode (one that has is checked per triple below).
    def show(v):  # compared in full; shown short (kernel names share long prefixes)
        return "/".join(next((t for t in x.split("_") if t.startswith("MT")), x[:24]) if len(x) > 24 else x
                        for x in v)

    for what, unit, value, members in (
            ("N_out/K in the cell", lambda k: k[:3], lambda r: (r["N_out"], r["K"]), rows + norun),
            ("algo/kernel in the (cell, arm)", lambda k: k[:4], lambda r: (r["algo"], r["kernel"]), rows),
            ("uso in the (cell, arm)", lambda k: k[:4] if expected_uso(k[3]) is None else None,
             lambda r: (r["uso"],), rows)):
        units = collections.defaultdict(list)
        for r in members:
            if unit(gate_key(r)) is not None:
                units[unit(gate_key(r))].append((value(r), gate_key(r)))
        for items in units.values():
            charged, common = disagreeing(items)
            for k in charged:
                here = ", ".join(sorted({show(v) for v, o in items if o == k}))
                invalid[k].append(f"records disagree on {what}: {here} here, "
                                  + (f"{show(common)} in most records" if common else "no value has a majority"))
    summary, short = [], set()
    for (shape, tok, si, arm, clause), g in sorted(by.items()):
        if not g:
            short.add((shape, tok, si, arm, clause))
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
        complete = (sorted(num(r["rep"], 1) or 0 for r in g) == list(range(1, want_reps + 1))
                    and (si == "-1" or all(r["algo"] == si for r in g))
                    and (modes == {want_uso} if want_uso is not None else len(modes) == 1))
        if not complete:
            short.add((shape, tok, si, arm, clause))
        complete = complete and not invalid.get((shape, tok, si, arm, clause))
        distinct = [d for d in (num(r["distinct"], 1) for r in g) if d is not None]
        summary.append({"shape": shape, "tokens": tok, "solution_index": si, "arm": arm,
                        "clause": clause, "algo": "/".join(sorted(algos)), "reps": len(g),
                        # A (cell, arm, clause) passes only with every expected repeat present:
                        # a dropped repeat must not leave a "2/2" that was never run 3 times.
                        "complete": int(complete),
                        "uniform_all_reps": int(complete and all(r["distinct"] == "1" for r in g)),
                        "max_distinct": max(distinct) if distinct else "",
                        "of": g[0]["of"], "first_diff": g[0]["first_diff"],
                        "run_to_run_identical": int(complete and len(hashes) == 1),
                        "hash": g[0]["hash"], "col0": g[0].get("col0", ""),
                        "kernel_mt": next((t for t in g[0]["kernel"].split("_") if t.startswith("MT")), "")})
    if out:
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
            w.writeheader()
            w.writerows(summary)
        print(f"wrote {out}")
    for s in summary:
        k = (s["shape"], s["tokens"], s["solution_index"], s["arm"], s["clause"])
        if k in short:
            print(f"INCOMPLETE: {s['shape']} {s['tokens']} {s['solution_index']} {s['arm']} {s['clause']} "
                  f"reps={s['reps']} want={want_reps} (counted as fail)")
        if invalid.get(k):
            print(f"INVALID: {s['shape']} {s['tokens']} {s['solution_index']} {s['arm']} {s['clause']}: "
                  + "; ".join(dict.fromkeys(invalid[k])) + " (counted as fail)")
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
    tag = "INCOMPLETE or INVALID" if any(invalid.values()) else "INCOMPLETE"
    print(f"\ndeclared frame: {len(cells)} cells x {len(arms)} arms x 2 clauses = {len(summary)} triples, "
          f"{len(summary) - incomplete} complete" + (f", {incomplete} {tag} (exit 1)" if incomplete else ""))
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
