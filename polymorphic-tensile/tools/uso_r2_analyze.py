#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage: uso_r2_analyze.py [--timing-dir DIR] [--pred CSV] [--cells-out CSV] [--seed S] [--boot B]

Analysis of bench/gfx1201/uso_r2_timing.sh --phase time (session uso-fp8-r2, Tasks 1-2).
THE STATISTICS BELOW WERE FIXED BEFORE THE TIMING RUN (notes/uso-fp8-r2.md, "Pre-declared
analysis"); changing them after seeing data would be an analysis-path fork and must be reported.

Per round r of a cell, from the ABBA order OFF ON POL NUL NUL POL ON OFF (positions 0..7):
    OFF_r = mean(pos0, pos7)  ON_r = mean(pos1, pos6)  POL_r = mean(pos2, pos5)  NUL_r = mean(pos3, pos4)
    on_r = ON_r/OFF_r - 1     pol_r = POL_r/OFF_r - 1  nul_r = NUL_r/OFF_r - 1
All four arm pairs share the same midpoint, so linear drift cancels in every ratio.

Per cell:  delta_on = median_r(on_r), delta_pol = median_r(pol_r), null = median_r(nul_r),
           floor = median_r(|nul_r|)   (the cell's measured noise floor).
Retention (pre-declared): all ROUNDS present, both VALID pass, all four SUPPORTED == 0,
           and |null| <= 1.0%. Dropped cells are listed, never averaged in.

Aggregates (per stratum, and per stratum x token band): geomean of (1 + delta) over retained cells.
95% CI: two-stage bootstrap (resample cells; within each resampled cell resample rounds, recompute
the median), B reps, fixed seed.

Policy cost difference (Task 2): D = geomean(1+delta_on) - geomean(1+delta_pol), in percentage
points, PAIRED over the same retained cells, CI from the same bootstrap. "Resolved" iff the 95% CI
of D excludes 0. The policy geomean is reported as a result only if D is resolved.

Correction round (reviewer rounds 12/16), FAIL-CLOSED input checks (exit 1, nothing reported):
  * the run MODE comes from the header: `colmode=2` -> COL run, absent -> POL run, anything else
    is an error; a timing dir mixing COL and POL logs is an error;
  * every X slot (positions 2, 5) of every round must carry exactly the mode's label (COL or POL;
    one COL slot relabelled POL is an error, not a tolerated alias);
  * a POL log must have exactly VALID uso=0 and uso=1, a COL log exactly uso=0, 1 and 2, all pass;
  * the header pin= (COL logs) must equal the PIN line;
  * two logs with the same (stratum, shape, tokens) key are an error (not "retained one");
  * the planned frame is the timing dir's cells.txt if present (COL: 24 cells), else --pred;
    every planned cell must have a log, and every log must be in the frame.
In COL runs the "POL" columns hold the COL arm and are printed as COL.

Null checks reported (all expected 0): geomean(1+null); POL vs its matched arm (ON where POL=1,
OFF where POL=0) using per-round POL_r/ON_r - 1 or POL_r/OFF_r - 1.
"""
import argparse
import csv
import glob
import math
import os
import random
import re
import statistics as st
import sys
from collections import defaultdict

HDR = re.compile(r"^# shape=(\S+) K=(\d+) N_out=(\d+) tokens=(\d+) a=(\S+) b=(\S+) d=(\S+) pol=(\d)(.*)$")
FATAL = []
MAX_NULL_PCT = 1.0
SLOT = {0: "OFF", 1: "ON", 2: "X", 3: "NUL", 4: "NUL", 5: "X", 6: "ON", 7: "OFF"}


def load_cell(path):
    lines = open(path).read().splitlines()
    m = HDR.match(lines[0])
    if not m:
        return None
    c = dict(shape=m[1], K=int(m[2]), N_out=int(m[3]), tokens=int(m[4]),
             stratum=f"{m[5]}/{m[6]}->{m[7]}", pol=int(m[8]), file=os.path.basename(path))
    extra = dict(t.split("=", 1) for t in m[9].split() if "=" in t)
    if "colmode" in extra and extra["colmode"] != "2":
        FATAL.append(f"{c['file']}: unknown colmode={extra['colmode']}")
    c["mode"] = "COL" if extra.get("colmode") == "2" else "POL"
    c["hdr_pin"] = int(extra["pin"]) if "pin" in extra else None
    want_x = c["mode"]
    blk = defaultdict(dict)
    valid, sup, done = [], None, False
    bad = []
    for ln in lines:
        if ln.startswith("BLK"):
            f = ln.split()
            r, p, arm, us = int(f[1]), int(f[2]), f[3], f[4]
            # Slot discipline: the label must match the palindrome OFF ON X NUL NUL X ON OFF.
            want = SLOT[p] if p in SLOT else None
            if want is None or arm != (want_x if want == "X" else want):
                FATAL.append(f"{c['file']}: round {r} slot {p} labelled {arm} (mode {c['mode']})")
            if p in blk[r]:
                FATAL.append(f"{c['file']}: duplicate round {r} slot {p}")
            blk[r][p] = float(us)
            if len(f) > 5:  # host enqueue us/launch (later harness builds)
                c["host_ratio"] = max(c.get("host_ratio", 0.0), float(f[5]) / float(us))
        elif ln.startswith("VALID"):
            vm = re.match(r"VALID uso=(\d+) .*pass=(\d)", ln)
            valid.append((vm[1], vm[2] == "1") if vm else ("?", False))
        elif ln.startswith("SUPPORTED"):
            sup = all(x.split("=")[1] == "0" for x in ln.split()[1:])
        elif ln.startswith("PIN"):
            c["pin"] = int(ln.split()[1].split("=")[1])
            c["kernel"] = ln.split("name=", 1)[1] if "name=" in ln else ""
        elif ln.startswith("HEUR"):
            c["heur_same"] = int(ln.split()[3].split("=")[1])
        elif ln.startswith("CAL"):
            c["est_us"] = float(ln.split()[2].split("=")[1])
        elif ln == "DONE":
            done = True
    rounds = []
    for r in sorted(blk):
        b = blk[r]
        if len(b) != 8:
            bad.append(f"round {r} has {len(b)} slots")
            continue
        off, on = (b[0] + b[7]) / 2, (b[1] + b[6]) / 2
        pol, nul = (b[2] + b[5]) / 2, (b[3] + b[4]) / 2
        rounds.append(dict(off=off, on=on, pol=pol, nul=nul))
    c["rounds"] = rounds
    c["bad"] = bad
    c["nvalid"] = len(valid)
    want_valid = ["0", "1", "2"] if c["mode"] == "COL" else ["0", "1"]
    if sorted(u for u, _ in valid) != want_valid:
        FATAL.append(f"{c['file']}: VALID records {sorted(u for u, _ in valid)} != {want_valid} (mode {c['mode']})")
    if c["hdr_pin"] is not None and c["hdr_pin"] != c.get("pin"):
        FATAL.append(f"{c['file']}: header pin {c['hdr_pin']} != PIN {c.get('pin')}")
    c["ok_meta"] = done and all(ok for _, ok in valid) and bool(sup) and not bad
    return c


def cell_stats(rounds, pol):
    on = [x["on"] / x["off"] - 1 for x in rounds]
    po = [x["pol"] / x["off"] - 1 for x in rounds]
    nu = [x["nul"] / x["off"] - 1 for x in rounds]
    match = [x["pol"] / (x["on"] if pol else x["off"]) - 1 for x in rounds]
    return dict(delta_on=st.median(on) * 100, delta_pol=st.median(po) * 100,
                null=st.median(nu) * 100, floor=st.median(abs(v) for v in nu) * 100,
                pol_vs_match=st.median(match) * 100,
                off_us=st.median(x["off"] for x in rounds))


def gm(vals):
    return (math.exp(sum(math.log1p(v / 100) for v in vals) / len(vals)) - 1) * 100


def boot(cells, key_fns, B, rng):
    """Two-stage bootstrap; key_fns maps name -> f(list of per-cell stat dicts) -> float."""
    out = {k: [] for k in key_fns}
    n = len(cells)
    for _ in range(B):
        sample = []
        for _ in range(n):
            c = cells[rng.randrange(n)]
            rr = [c["rounds"][rng.randrange(len(c["rounds"]))] for _ in c["rounds"]]
            sample.append(cell_stats(rr, c["pol"]))
        for k, f in key_fns.items():
            out[k].append(f(sample))
    ci = {}
    for k, v in out.items():
        v.sort()
        ci[k] = (v[int(0.025 * B)], v[int(0.975 * B) - 1])
    return ci


def boot_shapes(cells, key_fns, B, rng):
    """Cluster bootstrap: resample the SHAPES (all cells of a drawn shape come along), keeping
    per-cell medians fixed. Sensitivity to the 7 shared projection shapes (reviewer round 4)."""
    shapes = sorted({c["shape"] for c in cells})
    by = {s: [c for c in cells if c["shape"] == s] for s in shapes}
    out = {k: [] for k in key_fns}
    for _ in range(B):
        sample = []
        for _ in shapes:
            sample.extend(by[shapes[rng.randrange(len(shapes))]])
        for k, f in key_fns.items():
            out[k].append(f(sample))
    ci = {}
    for k, v in out.items():
        v.sort()
        ci[k] = (v[int(0.025 * B)], v[int(0.975 * B) - 1])
    return ci


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timing-dir", default=os.path.expanduser("~/pt-data/uso-fp8-r2/timing"))
    # The prediction frame is REQUIRED (fail closed): without it pins/kernels cannot be matched to
    # the probe and no frame coverage can be checked (reviewer round 5: all-OFF synthetic log).
    ap.add_argument("--pred", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                                   "data", "uso_r2_predictions_gfx1201.csv"))
    ap.add_argument("--cells-out", default="")
    ap.add_argument("--rounds", type=int, default=15)
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261216)
    a = ap.parse_args()
    rng = random.Random(a.seed)

    pred = {}
    if not a.pred or not os.path.isfile(a.pred):
        sys.exit(f"FAIL CLOSED: prediction frame {a.pred!r} not found")
    if a.pred:
        for r in csv.DictReader(open(a.pred)):
            pred[(r["stratum"], r["shape"], int(r["tokens"]))] = r

    frame = None
    cf = os.path.join(a.timing_dir, "cells.txt")
    if os.path.isfile(cf):
        frame = set()
        for ln in open(cf):
            f = ln.split()
            frame.add((f"{f[4]}/{f[5]}->{f[6]}", f[0], int(f[3])))
    elif pred:
        frame = set(pred)
    kept, dropped, seen, modes = [], [], {}, set()
    null_dropped = []  # complete, validated cells dropped only by the |null| rule (sensitivity use)
    for p in sorted(glob.glob(os.path.join(a.timing_dir, "time_*.txt"))):
        c = load_cell(p)
        if c is None:
            FATAL.append(f"{os.path.basename(p)}: unparseable header")
            continue
        key = (c["stratum"], c["shape"], c["tokens"])
        if key in seen:
            FATAL.append(f"duplicate key {key}: {seen[key]} and {c['file']}")
        seen[key] = c["file"]
        modes.add(c["mode"])
        if frame is not None and key not in frame:
            FATAL.append(f"{c['file']}: key {key} not in the planned frame")
        if not c["ok_meta"] or len(c["rounds"]) != a.rounds:
            why = "; ".join(c["bad"][:3]) or f"rounds={len(c['rounds'])} valid={c['nvalid']} (incomplete/validation/support)"
            dropped.append((c["file"], why))
            continue
        c.update(cell_stats(c["rounds"], c["pol"]))
        if abs(c["null"]) > MAX_NULL_PCT:
            dropped.append((c["file"], f"null {c['null']:+.2f}%"))
            c["key"] = (c["stratum"], c["shape"], c["tokens"])
            null_dropped.append(c)
            continue
        pr = pred.get((c["stratum"], c["shape"], c["tokens"]))
        if pr:
            c["pred_uso_pct"] = float(pr["pred_uso_pct"])
            c["s_now"] = int(pr["s_now"])
            c["map_OFF"] = int(pr["map_OFF"])
            c["pred_colmode_pct"] = float(pr["pred_colmode_pct"])
            c["pin_probe"] = int(pr["pin"])
            if c["pin_probe"] != c.get("pin") or ("_MT" + pr["mt"] + "_") not in c.get("kernel", ""):
                dropped.append((c["file"], f"pin/kernel {c.get('pin')} != probe {pr['pin']} MT{pr['mt']}"))
                continue
        elif pred:
            dropped.append((c["file"], "not in the planned frame (no prediction row)"))
            continue
        kept.append(c)
    if len(modes) > 1:
        FATAL.append(f"timing dir mixes modes {sorted(modes)}")
    if frame is not None:
        for k in sorted(frame - set(seen)):
            FATAL.append(f"planned cell {k} has no log")
    if FATAL:
        print(f"FAIL: {len(FATAL)} input errors (showing up to 20)")
        for e in FATAL[:20]:
            print("  " + e)
        sys.exit(1)
    X = modes.pop() if modes else "POL"
    if frame is not None:
        print(f"mode {X}; planned frame {len(frame)} cells; logs {len(seen)}; retained {len(kept)}; "
              f"not retained {len(frame) - len(kept)}")

    if a.cells_out:
        cols = ["stratum", "shape", "K", "N_out", "tokens", "pol", "pin", "heur_same", "est_us",
                "off_us", "delta_on", "delta_pol", "null", "floor", "pol_vs_match", "pred_uso_pct",
                "s_now", "map_OFF", "pred_colmode_pct"]
        with open(a.cells_out, "w") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for c in kept:
                w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in c.items()})

    print(f"retained {len(kept)} cells, dropped {len(dropped)}")
    for f, why in dropped:
        print(f"  dropped {f}: {why}")

    def section(title, sel):
        if not sel:
            return
        fns = {"on": lambda s: gm([x["delta_on"] for x in s]),
               "pol": lambda s: gm([x["delta_pol"] for x in s]),
               "D": lambda s: gm([x["delta_on"] for x in s]) - gm([x["delta_pol"] for x in s]),
               "null": lambda s: gm([x["null"] for x in s])}
        ci = boot(sel, fns, a.boot, rng)
        cs = boot_shapes(sel, fns, a.boot, rng) if len({c["shape"] for c in sel}) > 2 else None
        on, pol = gm([c["delta_on"] for c in sel]), gm([c["delta_pol"] for c in sel])
        nul = gm([c["null"] for c in sel])
        print(f"{title:34s} n={len(sel):3d}  ON {on:+7.2f}% [{ci['on'][0]:+.2f},{ci['on'][1]:+.2f}]"
              f"  {X} {pol:+7.2f}%  D {on - pol:+6.2f}pt [{ci['D'][0]:+.2f},{ci['D'][1]:+.2f}]"
              f"  null {nul:+.2f}% [{ci['null'][0]:+.2f},{ci['null'][1]:+.2f}]"
              f"  floor_med {st.median(c['floor'] for c in sel):.2f}%"
              + (f"  | shape-cluster CI: ON [{cs['on'][0]:+.2f},{cs['on'][1]:+.2f}] D [{cs['D'][0]:+.2f},{cs['D'][1]:+.2f}]"
                 if cs else ""))

    strata = sorted({c["stratum"] for c in kept})
    toks = sorted({c["tokens"] for c in kept})
    print("\n== USO cost by stratum x token band (geomean, 95% two-stage bootstrap CI) ==")
    for s in strata:
        for t in toks:
            section(f"{s} t={t}", [c for c in kept if c["stratum"] == s and c["tokens"] == t])
        section(f"{s} ALL", [c for c in kept if c["stratum"] == s])
    section("ALL STRATA", kept)

    print("\n== Null checks (median over cells of per-cell medians) ==")
    print(f"NUL vs OFF: median {st.median(c['null'] for c in kept):+.3f}%  "
          f"median |.| {st.median(abs(c['null']) for c in kept):.3f}%  max |.| {max(abs(c['null']) for c in kept):.3f}%")
    for pv in (0, 1):
        sel = [c["pol_vs_match"] for c in kept if c["pol"] == pv]
        if sel:
            print(f"POL vs {'ON ' if pv else 'OFF'} (pol={pv}): n={len(sel)} median {st.median(sel):+.3f}%  "
                  f"median |.| {st.median(abs(x) for x in sel):.3f}%  max |.| {max(abs(x) for x in sel):.3f}%")
    # Literal per-cell P5 falsifier, reported apart from the aggregate.
    lit = [c for c in kept if abs(c["pol_vs_match"]) > max(1.0, 3 * c["floor"])]
    gt_floor = [c for c in kept if abs(c["pol_vs_match"]) > c["floor"]]
    print(f"POL-vs-match per cell: > max(1%, 3*floor): {len(lit)}/{len(kept)};  > own floor: {len(gt_floor)}/{len(kept)}")
    for s_ in sorted({c["stratum"] for c in kept}):
        hr = [c["host_ratio"] for c in kept if "host_ratio" in c and c["stratum"] == s_]
        n_ = sum(1 for c in kept if c["stratum"] == s_)
        print(f"host enqueue / GPU time per launch, {s_}: measured on {len(hr)}/{n_} cells"
              + (f", max {max(hr):.3f}" if hr else " (harness build without the host column)"))
    print(f"heuristic pick identical OFF vs ON: {sum(c.get('heur_same', 0) for c in kept)}/{len(kept)}")
    if pred:
        print(f"pinned solution + macro-tile identical probe vs timing: {sum(1 for c in kept if 'pin_probe' in c)}/{len(kept)} (mismatches are dropped above)")

    if pred:
        print("\n== Prediction check ==")
        inert = [c for c in kept if c.get("s_now", 2) < 2]
        if inert:
            print(f"inert cells (S_now<2, predicted 0): n={len(inert)}  measured median {st.median(c['delta_on'] for c in inert):+.2f}%  "
                  f"max |.| {max(abs(c['delta_on']) for c in inert):.2f}%")
        for s in strata:
            for t in toks:
                sel = [c for c in kept if c["stratum"] == s and c["tokens"] == t and "pred_uso_pct" in c]
                if sel:
                    print(f"{s:16s} t={t:5d} pred {gm([c['pred_uso_pct'] for c in sel]):+6.2f}%  "
                          f"meas {gm([c['delta_on'] for c in sel]):+6.2f}%  "
                          f"MAE {st.mean(abs(c['delta_on'] - c['pred_uso_pct']) for c in sel):5.2f}pt")
        # Dtype neutrality: paired fp8 vs f16 at the same (shape, tokens).
        # P3 as stated: matched (shape, tokens) with S_now >= 2 in BOTH strata (active-active).
        f16 = {(c["shape"], c["tokens"]): c for c in kept if c["stratum"].startswith("f16")}
        print("\n== Dtype neutrality (P3): matched ACTIVE pairs, ratio (1+d_fp8)/(1+d_f16) - 1 ==")
        for s in strata:
            if s.startswith("f16"):
                continue
            pairs = [(c, f16[(c["shape"], c["tokens"])]) for c in kept if c["stratum"] == s
                     and (c["shape"], c["tokens"]) in f16 and c.get("s_now", 0) >= 2
                     and f16[(c["shape"], c["tokens"])].get("s_now", 0) >= 2]
            if not pairs:
                continue
            ratio = lambda q: gm([((1 + x["delta_on"] / 100) / (1 + y["delta_on"] / 100) - 1) * 100 for x, y in q])
            shapes = sorted({x["shape"] for x, _ in pairs})
            draws = []
            for _ in range(a.boot):
                q = []
                for _ in shapes:
                    sh = shapes[rng.randrange(len(shapes))]
                    q.extend(pp for pp in pairs if pp[0]["shape"] == sh)
                draws.append(ratio(q))
            draws.sort()
            rr = [((1 + x["delta_on"] / 100) / (1 + y["delta_on"] / 100) - 1) * 100 for x, y in pairs]
            print(f"{s:16s} n={len(pairs)} geomean {ratio(pairs):+.2f}%  shape-cluster 95% CI "
                  f"[{draws[int(0.025 * a.boot)]:+.2f},{draws[int(0.975 * a.boot) - 1]:+.2f}]  "
                  f"median {st.median(rr):+.2f}%")

    if X == "COL" and pred:
        colmode_report(kept, null_dropped, pred)


def colmode_report(kept, null_dropped, pred):
    """Column-only mode (uso=2): classes kept separate; the 168-cell figure is a PROJECTION."""
    def cls(c):
        if c["map_OFF"] == 0:
            return "map0 control"
        return "inert flip (S<2)" if c["s_now"] < 2 else "active repair (S>=2)"
    print("\n== Column-only mode by class (measured, retained cells; paired GMs) ==")
    for k in ("map0 control", "inert flip (S<2)", "active repair (S>=2)"):
        sel = [c for c in kept if cls(c) == k]
        if not sel:
            continue
        col = gm([c["delta_pol"] for c in sel]); on = gm([c["delta_on"] for c in sel])
        # paired per round: median_r(COL_r / ON_r - 1) per cell, then GM (the reviewer's estimand)
        col_on = gm([st.median(x["pol"] / x["on"] - 1 for x in c["rounds"]) * 100 for c in sel])
        slower = sum(1 for c in sel if c["delta_pol"] > 0)
        print(f"{k:22s} n={len(sel):2d}  COL/OFF {col:+7.3f}%  ON/OFF {on:+7.3f}%  COL/ON(paired) {col_on:+7.3f}%  "
              f"COL slower than OFF in {slower}/{len(sel)}")
    print(f"selected {len(kept)} retained cells (NOT representative of 168): COL/OFF GM "
          f"{gm([c['delta_pol'] for c in kept]):+.3f}%")
    # Projection: every planned (168) cell not measured with mapping 1 is IMPUTED as 0.
    meas = {(c["stratum"], c["shape"], c["tokens"]): c["delta_pol"] for c in kept if c["map_OFF"] == 1}
    ctrl = {(c["stratum"], c["shape"], c["tokens"]): c["delta_pol"] for c in kept if c["map_OFF"] == 0}
    drop = {c["key"]: c["delta_pol"] for c in null_dropped}
    def proj(variant, strat=None):
        vals = []
        for k in pred:
            if strat and k[0] != strat:
                continue
            if k in drop:
                if variant == "exclude":
                    continue
                vals.append(drop[k] if variant == "drop-measured" else 0.0)
            elif k in meas:
                vals.append(meas[k])
            elif k in ctrl and variant == "controls-measured":
                vals.append(ctrl[k])
            else:
                vals.append(0.0)
        return len(vals), gm(vals)
    print("PROJECTION over the 168-cell frame (NOT a measurement: unmeasured mapping-0 cells imputed 0):")
    for v, txt in (("exclude", "drop excluded (as first published)"), ("drop-zero", "drop imputed 0"),
                   ("drop-measured", "drop at its measured (null-failing) value"),
                   ("controls-measured", "drop 0, the 7 controls at measured values")):
        n, g = proj(v)
        per = "  ".join(f"{s_.split('->')[0]} {proj(v, s_)[1]:+.3f}%" for s_ in sorted({k[0] for k in pred}))
        print(f"  {txt:44s} n={n}  {g:+.4f}%   [{per}]  measured cells {len(meas) + (1 if v == 'drop-measured' else 0) + (len(ctrl) if v == 'controls-measured' else 0)}")


if __name__ == "__main__":
    main()
