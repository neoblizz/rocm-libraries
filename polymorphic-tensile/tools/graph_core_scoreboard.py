#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core_scoreboard.py [--pred graph/eval/predictions.csv] [--prefix loco] [--selective]

Held-out scoreboard for STATUS.md (orchestrator 09:52: report held-out rho AND magnitude error
against the zero predictor, per family and pooled, at every checkpoint).  Reads the per-row
held-out predictions written by graph_core_eval.py and prints a markdown table: for each case
family and pooled over all usable rows, Spearman of prediction vs measurement and the median
|log((100+p)/(100+m))| of the structure-only arm, the anchored arm and the zero predictor.
Pooled rows weight every row once; a second pooled line weights every problem once.  No fitting.
When the evidence-gated arms are present (graph_core_eval.py, `<prefix>_gated_<arm>_pct`), their
rho and median |log| are printed too; the last column lists every graph arm whose error is below
zero's (no arm is selected after the fact; Codex 10:07).  The file is validated against
measurements.csv first (load_validated: unique MIDs, exactly the measured MIDs, the usable flag
recomputed, metadata joined per MID, the exact arm schema, finite prices); any violation stops
the scoreboard with exit 1.  Prices are read at the precision predictions.csv stores (6
decimals in pp), so rho matches folds.json.
--selective prints, for every fold frame, the rows on which the gated arm prices at least one
RETAINED term (`<prefix>_gated_<arm>_active`: |term dlog| > 1e-6, the learn_gates threshold;
never a display cut), with their problem count, against the ordinary arm and zero; and the same
without the baseline-only kernel_substitution rows (Codex 10:25, codex-review-2 10:25/10:26).
"""
import argparse
import collections
import csv
import math
import os
import statistics as st
import sys

import numpy as np
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_eval as ge  # noqa: E402
import graph_core_ingest as gi  # noqa: E402


def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


def rho(ps, ms):
    if len(ps) < 3 or len(set(ps)) < 2 or len(set(ms)) < 2:
        return None
    return float(spearmanr(ps, ms).correlation)


ARMS = ("structure", "anchored", "gated_structure", "gated_anchored")
FRAMES = ("loco", "loso_token_band", "loso_k_band", "loso_fill_band", "loso_rho_band",
          "in_sample")
JOIN = ("case", "edit_id", "N", "dtype", "meas_pct", "noise_pct", "source")


class Invalid(Exception):
    pass


def load_validated(pred, frames):
    """The predictions file, checked against measurements.csv before anything is scored
    (Codex 10:35, codex-review-2 10:42): one row per MID and exactly the measured MIDs; the
    usable flag recomputed from the measurement (valid yes, no exclusion, numeric delta); the
    metadata of every row joined to its MID (case, family, edit, N, dtype, delta, noise,
    source); the exact arm schema of every frame; finite prices above -100% on every usable
    row; activity flags 0/1.  Any violation raises Invalid."""
    meas = {}
    for r in csv.DictReader(open(os.path.join(gc.GRAPH_DIR, "measurements.csv"))):
        if r["mid"] in meas:
            raise Invalid(f"duplicate MID {r['mid']} in measurements.csv")
        meas[r["mid"]] = r
    with open(pred) as fh:
        rd = csv.DictReader(fh)
        header = set(rd.fieldnames or ())
        rows = list(rd)
    for pre in frames:
        need = [f"{pre}_{arm}_pct" for arm in ARMS] + \
            [f"{pre}_gated_{arm}_active" for arm in ("structure", "anchored")]
        lack = [c for c in need if c not in header]
        if lack:
            raise Invalid(f"missing columns {lack}")
    seen = set()
    for r in rows:
        if r["mid"] in seen:
            raise Invalid(f"duplicate MID {r['mid']} in {pred}")
        seen.add(r["mid"])
    if seen != set(meas):
        raise Invalid(f"{len(set(meas) - seen)} measured MIDs absent, "
                      f"{len(seen - set(meas))} unknown MIDs in {pred}")
    usable = []
    for r in rows:
        x = meas[r["mid"]]
        want = int(x["valid"] == "yes" and not x["exclude"] and gi.fnum(x["meas_pct"]) is not None)
        if r["usable"] != str(want):
            raise Invalid(f"{r['mid']}: usable={r['usable']!r}, measurements say {want}")
        bad = [c for c in JOIN if r[c] != x[c]]
        if bad or r["family"] != ge.family(x["case"]):
            raise Invalid(f"{r['mid']}: {bad or ['family']} differ from measurements.csv")
        if not want:
            continue
        for pre in frames:
            for arm in ARMS:
                v = r[f"{pre}_{arm}_pct"]
                try:
                    f = float(v)
                except ValueError:
                    raise Invalid(f"{r['mid']}: {pre}_{arm}_pct={v!r} is not a number")
                if not math.isfinite(f) or f <= -100.0:
                    raise Invalid(f"{r['mid']}: {pre}_{arm}_pct={v!r} is not a finite price")
            for arm in ("structure", "anchored"):
                if r[f"{pre}_gated_{arm}_active"] not in ("0", "1"):
                    raise Invalid(f"{r['mid']}: {pre}_gated_{arm}_active is not 0/1")
        usable.append(r)
    return meas, usable


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pred", default=os.path.join(gc.GRAPH_DIR, "eval", "predictions.csv"))
    ap.add_argument("--prefix", default="loco", choices=FRAMES)
    ap.add_argument("--selective", action="store_true")
    a = ap.parse_args()
    try:
        meas, usable = load_validated(a.pred, FRAMES if a.selective else (a.prefix,))
    except Invalid as ex:
        print(f"ERROR: {ex}; refusing to score", file=sys.stderr)
        return 1
    if a.selective:
        return selective(meas, usable)
    arms = list(ARMS)
    rows = usable
    by = collections.defaultdict(list)
    for r in rows:
        by[r["family"]].append(r)
    fmt = lambda v, nd=4: "—" if v is None else f"{v:.{nd}f}"


    def line(name, rs):
        m = [float(r["meas_pct"]) for r in rs]
        pr = {arm: [float(r[f"{a.prefix}_{arm}_pct"]) for r in rs] for arm in arms}
        err = {arm: st.median(mlog(p, y) for p, y in zip(pr[arm], m)) for arm in arms}
        ez = st.median(mlog(0.0, y) for y in m)
        beat = [arm for arm in arms if err[arm] < ez]
        return (f"| {name} | {len(rs)} | "
                + " | ".join(fmt(rho(pr[arm], m), 3) for arm in arms) + " | "
                + " | ".join(fmt(err[arm]) for arm in arms)
                + f" | {fmt(ez)} | {', '.join(beat) if beat else 'none (zero wins)'} |")
    print(f"| family ({a.prefix.upper()}) | n | "
          + " | ".join(f"rho {arm.replace('_', ' ')}" for arm in arms) + " | "
          + " | ".join(f"med abs log {arm.replace('_', ' ')}" for arm in arms)
          + " | med abs log zero | graph arms below zero |")
    print("|---|---:|" + "---:|" * (2 * len(arms)) + "---:|---|")
    for fam in sorted(by):
        print(line(fam, by[fam]))
    print(line("**pooled (rows)**", rows))
    # problem-weighted: the median over problems of each problem's median error
    prob = collections.defaultdict(list)
    for r in rows:
        x = meas[r["mid"]]
        prob[(x["arch"], x["M"], x["N"], x["K"], x["batch"])].append(r)
    agg = {}
    for key in arms + ["zero"]:
        per = []
        for rs in prob.values():
            col = None if key == "zero" else f"{a.prefix}_{key}_pct"
            per.append(st.median(mlog(0.0 if col is None else float(r[col]),
                                      float(r["meas_pct"])) for r in rs))
        agg[key] = float(np.median(per))
    beat = [arm for arm in arms if agg[arm] < agg["zero"]]
    print(f"| **pooled (problems, n={len(prob)})** | {len(rows)} | " + "| " * len(arms)
          + " | ".join(fmt(agg[arm]) for arm in arms)
          + f" | {fmt(agg['zero'])} | {', '.join(beat) if beat else 'none (zero wins)'} |")
    return 0


def selective(meas, usable):
    print("| frame | arm | subset | rows | problems | med abs log gated | ordinary | zero |")
    print("|---|---|---|---:|---:|---:|---:|---:|")
    for pre in FRAMES:
        for arm in ("anchored", "structure"):
            act = [r for r in usable if r[f"{pre}_gated_{arm}_active"] == "1"]
            for sub, rs in (("all active", act),
                            ("active, no kernel_substitution",
                             [r for r in act if r["family"] != "kernel_substitution"])):
                if not rs:
                    print(f"| {pre} | {arm} | {sub} | 0 | 0 | — | — | — |")
                    continue
                m = [float(r["meas_pct"]) for r in rs]
                g = st.median(mlog(float(r[f"{pre}_gated_{arm}_pct"]), y) for r, y in zip(rs, m))
                o = st.median(mlog(float(r[f"{pre}_{arm}_pct"]), y) for r, y in zip(rs, m))
                z = st.median(mlog(0.0, y) for y in m)
                npb = len({tuple(meas[r["mid"]][c] for c in ("arch", "M", "N", "K", "batch"))
                           for r in rs})
                print(f"| {pre} | {arm} | {sub} | {len(rs)} | {npb} | {g:.5f} | {o:.5f} | "
                      f"{z:.5f} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
