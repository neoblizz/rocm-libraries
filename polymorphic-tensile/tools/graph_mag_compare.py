#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_compare.py --peer-rev <sha of pt/codex-graph-2> [--out graph/eval/graph-mag-vs-codex-graph-2.json]

Session graph-mag: compare the frozen held-out prices of this session (graph/eval/
graph-mag-predictions.csv, sha256-bound, committed at 5f3004ab67b before any peer forecast was
read) with the independent model of pt/codex-graph-2 on THEIR predeclared common roster
(graph/codex-2/common-roster.csv, sha256 0fba287a..., read at --peer-rev with git, never the
working tree).  Identical support: every model is scored on the same roster rows against the
same canonical observation (roster canonical_pct); the abstaining arm is scored with its
abstentions as 0 (and separately on its priced rows against zero on the same rows).

Joins fail closed: a roster MID missing from this session's predictions, a canonical_pct that
differs from this session's meas_pct, a scored_line whose key differs from the roster key, or a
non-finite price stops the comparison (exit 1).

Per panel (historical indexed, historical all 333, option-B 16) and per family: median
|log((100+p)/(100+m))| of every model and of zero, the share within 1 pp, problem-weighted
medians (one vote per problem), and paired row wins of this session's id arm against each peer
model (smaller |log|; ties counted separately).  No fitting.
"""
import argparse
import collections
import csv
import hashlib
import io
import json
import math
import os
import statistics as st
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402

PRED = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag-predictions.csv")
P1 = os.path.join(gc.GRAPH_DIR, "eval", "predictions.csv")
OUT = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag-vs-codex-graph-2.json")
ROSTER = "polymorphic-tensile/graph/codex-2/common-roster.csv"
SCORED = "polymorphic-tensile/graph/codex-2/scored.csv"
ROSTER_SHA = "0fba287aab89eb15aab932b66d2f009048088b82d6daa4a77286ad0d18aa8147"
# codex-review-3 R19: the peer's scored table and the local phase-1 and section-2 prices are
# pinned too, and every roster row must agree with the scored line it names.
SCORED_SHA = "e14e4cfbadd5f8f63a624eabbcf61d3651297baa54df49b1cbdf4e541de7ba56"
P1_SHA = "820e795e63e9418370731c165516122b06ea1b2f0b48099921583d363b9d560c"
PRED_SHA = "d0b00ace74e0b87285b46524435d26d7db0667597fb40dea796d1768eeed1d68"   # 5f3004ab67b
MINE = ("id_anchored", "id_structure", "id_gated_anchored")
PEER = ("prior", "identified", "interval")


class Invalid(Exception):
    pass


def git_blob(rev, path):
    return subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, check=True,
                          cwd=os.path.dirname(gc.PT)).stdout


def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


def load(rev):
    raw = git_blob(rev, ROSTER)
    if hashlib.sha256(raw).hexdigest() != ROSTER_SHA:
        raise Invalid("common roster digest differs from the one codex-graph-2 published")
    roster = list(csv.DictReader(io.StringIO(raw.decode())))
    sraw = git_blob(rev, SCORED)
    if hashlib.sha256(sraw).hexdigest() != SCORED_SHA:
        raise Invalid("peer scored table digest differs from the pinned one")
    scored = list(csv.DictReader(io.StringIO(sraw.decode())))
    side = open(PRED + ".sha256").read().split()[0]
    if hashlib.sha256(open(PRED, "rb").read()).hexdigest() != side or side != PRED_SHA:
        raise Invalid(f"{PRED} is not the frozen section-2 predictions")
    if hashlib.sha256(open(P1, "rb").read()).hexdigest() != P1_SHA:
        raise Invalid(f"{P1} is not the pinned phase-1 predictions")
    mine = {r["mid"]: r for r in csv.DictReader(open(PRED))}
    p1 = {r["mid"]: r for r in csv.DictReader(open(P1))}
    rows = []
    for r in roster:
        mid = r["mid"]
        if mid not in mine:
            raise Invalid(f"roster MID {mid} not in this session's predictions")
        m = float(r["canonical_pct"])
        if abs(m - float(mine[mid]["meas_pct"])) > 1e-9:
            raise Invalid(f"{mid}: canonical {m} != meas_pct {mine[mid]['meas_pct']}")
        i = int(r["scored_line"]) - 2              # 1-based file line, header on line 1
        if not (0 <= i < len(scored)) or scored[i]["key"] != r["key"]:
            raise Invalid(f"{mid}: scored_line {r['scored_line']} does not hold key {r['key']}")
        if scored[i]["family"] != r["family"] or \
                float(scored[i]["identified_pct"]) != float(r["local_prediction"]) or \
                abs(float(scored[i]["observed_pct"]) - float(r["local_pct"])) > 1e-6:
            raise Invalid(f"{mid}: scored line disagrees with the roster (family, identified "
                          f"price or observation)")
        x = {"mid": mid, "panel": r["panel"], "scope": r["scope"], "family": r["family"],
             "problem": mine[mid]["problem"], "meas": m}
        for a in MINE:
            v = float(mine[mid][f"{a}_pct"])
            if a.startswith("id_gated") and mine[mid][f"{a}_abstain"] == "1":
                x[a + "_abstain"] = True
                v = 0.0
            x[a] = v
        x["p1_loco_anchored"] = float(p1[mid]["loco_anchored_pct"])
        for a in PEER:
            x[f"peer_{a}"] = float(scored[i][f"{a}_pct"])
        for k_, v in x.items():
            if isinstance(v, float) and not math.isfinite(v):
                raise Invalid(f"{mid}: non-finite {k_}")
        rows.append(x)
    return rows


MODELS = MINE + ("p1_loco_anchored",) + tuple(f"peer_{a}" for a in PEER)


def summarize(rs):
    if not rs:
        return {"n": 0}
    out = {"n": len(rs), "problems": len({r["problem"] for r in rs}),
           "zero": st.median(mlog(0.0, r["meas"]) for r in rs),
           "zero_within_1pp": sum(abs(r["meas"]) <= 1.0 for r in rs) / len(rs)}
    prob = collections.defaultdict(list)
    for r in rs:
        prob[r["problem"]].append(r)
    out["zero_problem"] = st.median(st.median(mlog(0.0, r["meas"]) for r in v)
                                    for v in prob.values())
    for mdl in MODELS:
        out[mdl] = st.median(mlog(r[mdl], r["meas"]) for r in rs)
        out[mdl + "_within_1pp"] = sum(abs(r[mdl] - r["meas"]) <= 1.0 for r in rs) / len(rs)
        out[mdl + "_problem"] = st.median(st.median(mlog(r[mdl], r["meas"]) for r in v)
                                          for v in prob.values())
    for peer in ("peer_identified", "peer_interval", "peer_prior"):
        w = t = l_ = 0
        for r in rs:
            a, b = mlog(r["id_anchored"], r["meas"]), mlog(r[peer], r["meas"])
            if abs(a - b) <= 1e-12:
                t += 1
            elif a < b:
                w += 1
            else:
                l_ += 1
        out[f"id_anchored_vs_{peer}"] = {"wins": w, "ties": t, "losses": l_}
    pr = [r for r in rs if not r.get("id_gated_anchored_abstain")]
    out["id_gated_priced_n"] = len(pr)
    out["id_gated_priced"] = st.median(mlog(r["id_gated_anchored"], r["meas"]) for r in pr) \
        if pr else None
    out["id_gated_priced_zero"] = st.median(mlog(0.0, r["meas"]) for r in pr) if pr else None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--peer-rev", required=True)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    try:
        rows = load(a.peer_rev)
    except (Invalid, subprocess.CalledProcessError) as ex:
        print(f"REFUSED: {ex}", file=sys.stderr)
        return 1
    panels = {"historical-indexed": [r for r in rows if r["panel"] == "historical" and
                                     r["scope"] == "indexed"],
              "historical-all": [r for r in rows if r["panel"] == "historical"],
              "option-B": [r for r in rows if r["panel"] == "option-B"]}
    res = {"peer_rev": a.peer_rev, "roster_sha256": ROSTER_SHA,
           "predictions": {"path": os.path.relpath(PRED, gc.PT),
                           "sha256": open(PRED + ".sha256").read().split()[0]},
           "panels": {}}
    for name, rs in panels.items():
        res["panels"][name] = {"all": summarize(rs),
                               "families": {f: summarize([r for r in rs if r["family"] == f])
                                            for f in sorted({r["family"] for r in rs})}}
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")

    def f(v):
        return "—" if v is None else f"{v:.4f}"
    print("| panel / family | n | probs | zero | id anch | id struct | id_gated | p1 LOCO anch | "
          "peer prior | peer identified | peer interval | id anch vs peer identified W/T/L |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for name, d in res["panels"].items():
        for fam, s in [("all", d["all"])] + list(d["families"].items()):
            if not s["n"]:
                continue
            wtl = s["id_anchored_vs_peer_identified"]
            print(f"| {name} / {fam} | {s['n']} | {s['problems']} | {f(s['zero'])} | "
                  f"{f(s['id_anchored'])} | {f(s['id_structure'])} | {f(s['id_gated_anchored'])} | "
                  f"{f(s['p1_loco_anchored'])} | {f(s['peer_prior'])} | {f(s['peer_identified'])} | "
                  f"{f(s['peer_interval'])} | {wtl['wins']}/{wtl['ties']}/{wtl['losses']} |")
        s = d["all"]
        print(f"|   problem-weighted ({name}) | | {s['problems']} | {f(s['zero_problem'])} | "
              f"{f(s['id_anchored_problem'])} | {f(s['id_structure_problem'])} | "
              f"{f(s['id_gated_anchored_problem'])} | {f(s['p1_loco_anchored_problem'])} | "
              f"{f(s['peer_prior_problem'])} | {f(s['peer_identified_problem'])} | "
              f"{f(s['peer_interval_problem'])} | |")
    print(f"wrote {os.path.relpath(a.out, gc.PT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
