#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag2_cap.py freeze               frozen M4 predictions and claims (commit BEFORE timing)
       graph_mag2_cap.py reduce [--raw DIR]    validate the harness output, copy it to data/, write
                                               the M4 cells and the raw manifest
       graph_mag2_cap.py score                 score the frozen claims; write the score and the
                                               graph edit record
       graph_mag2_cap.py check                 re-derive cells, score and record from data/ and
                                               compare byte for byte
       graph_mag2_cap.py selftest              damaged copies of the timing inputs are refused

Session graph-mag-2, mechanism M4 (notes/graph-mag-2.md section 6, amendment A2): measurements on
the col-band-cap pins (kernel 10555; the three cap problems of handoff/col-band-cap.md) so the
cap/reuse edit has data. A TEST ONLY: the predictions are the p3 prices frozen on E at 8bf40fa2e9a
(tools/graph_mag2_p3.py FROZEN_P3_SHA). No constant is fitted on M4 data and none enters any price.

Arms (bench/gfx1201/uso_col_parity_ab.sh: one hipblaslt-bench binary, one libhipblaslt and one set
of code objects; arms differ only in libtensilelite-host and the USO request):
  A = OFF   capped host, uso 0   the shipped launch (StaggerU on), word 0x22200001
  C = COL   pre-cap host, uso 2  add_node(USO,mode=2): column mode, 32 K starts, word 0x02200001
  F = E1    capped host, uso 2   add_node(USO,mode=2);set(StaggerU=2): the cap, word 0x02020001
  N = OFFc  pre-cap host, uso 0  the A/A partner of A across the two host libraries
Per repeat the harness times OFF COL E1 E1 COL OFF nA(OFF) nB(OFFc), one process per slot.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import shutil
import statistics as st
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_eval as ge  # noqa: E402
import graph_mag2_fill as gf  # noqa: E402
import graph_mag2_p3 as gp  # noqa: E402

PT = gc.PT
RAW = os.path.expanduser("~/pt-data/graph-mag-2/m4/out")
DATA = os.path.join(PT, "data")
SET = os.path.join(DATA, "graph_mag2_m4_set_gfx1201.csv")
ARGS = os.path.join(DATA, "graph_mag2_m4_args_gfx1201.csv")
AB = os.path.join(DATA, "graph_mag2_m4_ab_gfx1201.csv")
KER = os.path.join(DATA, "graph_mag2_m4_ab_kernels_gfx1201.csv")
GATE = os.path.join(DATA, "graph_mag2_m4_gate_gfx1201.csv")
MANIFEST = os.path.join(DATA, "graph_mag2_m4_raw_manifest.txt")
CELLS = os.path.join(DATA, "graph_mag2_m4_cells_gfx1201.csv")
FROZEN = os.path.join(gc.GRAPH_DIR, "edits", "graph-mag2-m4-frozen.json")
SCORE = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag2-m4-score.json")
RECORD = os.path.join(gc.GRAPH_DIR, "edits", "graph-mag2-m4-cap.json")
HARNESS = os.path.join(PT, "bench", "gfx1201", "uso_col_parity_ab.sh")

FROZEN_SHA = "7341bed1ff15da6da2ba68820e9450bf82ef944dbd49ae50efe1ad2dbe678922"   # the M4 freeze commit
# R38: the raw manifest as first published with the measurements (78550a77c99)
MANIFEST_SHA = "eb0d553be8a3071d32704138357d40df694c068e2a5134010d81cf790c82ce68"

SCHEMA = "polymorphic-tensile/graph-mag2-m4-frozen/1"
SOLUTION = "10555"
SET_COLS = ["name", "a_type", "b_type", "d_type", "N_out", "tokens", "K", "solution_index"]
ARGS_COLS = ["cell", "solution_index", "arm", "internalArg0", "StaggerU", "strideShift",
             "StaggerUMapping", "kernel"]
AB_COLS = ["cell", "a_type", "b_type", "d_type", "N_out", "tokens", "K", "solution_index", "rep",
           "slot_pos", "slot", "arm", "mean_us", "min_us", "cv", "status"]
KER_COLS = ["cell", "solution_index", "rep", "slot_pos", "slot", "arm", "uid", "kernel"]
SLOTS = ["OFF", "COL", "E1", "E1", "COL", "OFF", "nA", "nB"]
SLOT_ARMS = ["OFF", "COL", "E1", "E1", "COL", "OFF", "OFF", "OFFc"]
WORDS = {"OFF": "0x22200001", "COL": "0x02200001", "E1": "0x02020001", "OFFc": "0x22200001"}
EDITS = {"C/A": "add_node(USO,mode=2)", "F/A": "add_node(USO,mode=2);set(StaggerU=2)"}
CONTRASTS = ("C/A", "F/A", "F/C")
REPEATS = 4
MIN_REPS = 3
FLOOR_MIN_PP = 0.5
# handoff/col-band-cap.md:24-26: forced-packet F/A medians and sign intervals (>= 95%), read at
# 16:06 (disclosed in amendment A1) - the reference of claim C3, not a prediction.
FORCED = {"cap14336x512x4096": (-1.480, -2.045, -1.062),
          "cap8192x512x8192": (-1.297, -1.676, -1.123),
          "cap28672x512x8192": (0.034, -0.695, 0.435)}
HOSTS = {"capped": {"sha256": "6f2eb8050f6532874ffca9318b2ca944c30f674d7e7d7ee6431253ac97584d96",
                    "text_bytes": 4747288},
         "pre_cap": {"sha256": "5dbd7832e890c1a101639f3788a5b25e274a474fe8d383a5c30b70bbaf5c30a1",
                     "text_bytes": 4746616}}
LIBHIPBLASLT_SHA = "e43d5817eaba90464346c90409660c6c8f9d671ca4bd36c2b9b406e2c4e237be"
BENCH_SHA = "054cbf4d48288d1910db6018ed8540e08f2ebf109d0be9166696872a8f2f2b8d"
GATE_SHA = "3cd504b6f57832e3e6be35630b2e06f5e4c4d3e0314f0a2351587b0b39e76a3d"
# handoff/col-band-cap.md:13: exact UID of the capped pin; the bench prints it as "0u" + base62
# (projects/hipblaslt/clients/common/include/argument_model.hpp:format_solution_uid)
EXPECTED_UID = 366143595390346780
B62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
STATUSES = ("converged", "stable", "noisy")        # adaptive timer outcomes; anything else refused
GATE_LIB = {"OFF": "e1", "COL": "merged", "E1": "e1"}  # uso_col_parity_ab.sh gate header labels
GATE_USO = {"OFF": 0, "COL": 2, "E1": 2}
GATE_REPEATS = 3
ERR_RE = re.compile(r"Warning: Resource leak detected by SharedSignalPool, \d+ Signals leaked\.")
GATE_DATA = os.path.join(DATA, "graph_mag2_m4_gate")


class Refused(Exception):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


def read_csv(path, cols, what):
    with open(path, newline="") as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != cols:
            raise Refused(f"{what}: unexpected columns {rd.fieldnames}")
        rows = list(rd)
    for r in rows:
        if None in r or any(v is None for v in r.values()):
            raise Refused(f"{what}: short or long row {r}")
    return rows


def load_set():
    rows = read_csv(SET, SET_COLS, "M4 set")
    names = [r["name"] for r in rows]
    if names != list(FORCED) or any(r["solution_index"] != SOLUTION for r in rows):
        raise Refused("M4 set: not the three predeclared cap cells on kernel 10555")
    for r in rows:
        if (r["a_type"], r["b_type"], r["d_type"]) != ("f16_r",) * 3:
            raise Refused(f"{r['name']}: dtype")
        if r["name"] != f"cap{r['N_out']}x{r['tokens']}x{r['K']}":
            raise Refused(f"{r['name']}: name does not match its dimensions")
    return rows


def problem_of(r):
    return f"gfx1201|{r['N_out']}|{r['tokens']}|{r['K']}|1"


def load_args():
    rows = read_csv(ARGS, ARGS_COLS, "M4 args")
    got = {}
    for r in rows:
        key = (r["cell"], r["arm"])
        if key in got:
            raise Refused(f"M4 args: duplicate {key}")
        got[key] = r
    kern = {}
    for c in FORCED:
        for arm, word in WORDS.items():
            r = got.get((c, arm))
            if r is None or r["internalArg0"] != word or r["solution_index"] != SOLUTION:
                raise Refused(f"M4 args: {c} {arm} is not word {word} on {SOLUTION}")
            kern.setdefault(c, r["kernel"])
            if r["kernel"] != kern[c] or "MT128x256x32" not in r["kernel"]:
                raise Refused(f"M4 args: {c} {arm} launched another kernel")
    if len(got) != len(FORCED) * len(WORDS):
        raise Refused("M4 args: extra rows")
    return kern


def frozen_prices():
    """The p3 rows of the committed E freeze for the cap edits on 10555, one price per problem x
    edit (every E row with that problem, solution and edit must carry the same frozen price)."""
    rows = gp.load_p3()
    meas = {r["mid"]: r for r in csv.DictReader(open(gp.MEAS))}
    out = {}
    for c in load_set():
        prob = problem_of(c)
        per = {}
        for r in rows:
            m = meas[r["mid"]]
            if r["problem"] != prob or r["solution"] != SOLUTION:
                continue
            for con, edit in EDITS.items():
                if m["edit"] == edit:
                    per.setdefault(con, []).append(r)
        cell = {"problem": prob}
        for con in EDITS:
            got = per.get(con, [])
            if not got:
                raise Refused(f"{c['name']}: no frozen {con} row in the p3 E freeze")
            vals = {(r["p3_anchored_pct"], r["p3_structure_pct"], r["p3_gated_anchored_pct"],
                     r["p3_gated_abstain"]) for r in got}
            if len(vals) != 1:
                raise Refused(f"{c['name']} {con}: E rows disagree on the frozen price")
            a, s, g, ab = vals.pop()
            cell[con] = {"mids": [r["mid"] for r in got], "p3_anchored_pct": float(a),
                         "p3_structure_pct": float(s), "p3_gated_pct": float(g),
                         "p3_gated_abstain": int(ab), "gate_reason": got[0]["p3_gate_reason"]}
        ca, fa = cell["C/A"]["p3_anchored_pct"], cell["F/A"]["p3_anchored_pct"]
        cell["F/C"] = {"derived": "100*((1+F/A/100)/(1+C/A/100)-1) from the two frozen prices",
                       "p3_anchored_pct": round(100 * ((1 + fa / 100) / (1 + ca / 100) - 1), 6)}
        out[c["name"]] = cell
    return out


def mechanism_paths(prices):
    """graph_core.predict on the blind E rows (meas_pct zeroed) with the p3 constants: the edge
    ids and terms that carry each frozen price. Must reproduce the frozen price."""
    cons = json.load(open(gp.CONSTS))
    k3 = dict(ge.untrained(), **cons["p3_constants"])
    _, by, _ = gp.blind_rows()
    out = {}
    for name, cell in prices.items():
        out[name] = {}
        for con in EDITS:
            x = by[cell[con]["mids"][0]]
            res = gc.predict(x.cb, gc.parse_edit(x.r["edit"]), k=k3)
            if abs(res["delta_pct"] - cell[con]["p3_anchored_pct"]) > 1e-5:
                raise Refused(f"{name} {con}: predict does not reproduce the frozen price")
            s = res["structured"]
            out[name][con] = {"state_base": {"S": x.sb["S"], "D_g": x.sb["D_g"]},
                              "state_edit": {"S": x.se["S"], "D_g": x.se["D_g"]},
                              "priced_terms": [{"mechanism": t["mechanism"],
                                                "dlog": round(t["dlog"], 8)}
                                               for t in s["priced_terms"]],
                              "mechanism_edge_ids": s["mechanism_edge_ids"],
                              "partial": s["partial"], "unpriced": s["unpriced"]}
    return out


def cmd_freeze(a):
    if os.path.exists(FROZEN):
        raise Refused(f"{FROZEN} exists: the M4 freeze is never regenerated")
    for p in (SET, ARGS, HARNESS):
        if not gf.committed(p):
            raise Refused(f"{os.path.relpath(p, PT)} is not committed")
    if os.path.exists(AB) or os.path.exists(os.path.join(RAW, "uso_col_parity_ab.csv")):
        raise Refused("an M4 timing csv already exists: the freeze must precede the timing")
    load_set()
    kern = load_args()
    prices = frozen_prices()
    paths = mechanism_paths(prices)
    rec = {
        "schema": SCHEMA,
        "session": "graph-mag-2",
        "mechanism": "M4: measurements on the col-band-cap pins (cap/reuse edit), test only (A2)",
        "freeze_ts": subprocess.run(["date", "-Is"], capture_output=True, text=True).stdout.strip(),
        "inputs": {
            "p3_E_freeze": {"path": os.path.relpath(gp.OUT, PT), "sha256": gp.FROZEN_P3_SHA,
                            "commit": "8bf40fa2e9a"},
            "set": {"path": os.path.relpath(SET, PT), "sha256": sha256(SET)},
            "args_probe": {"path": os.path.relpath(ARGS, PT), "sha256": sha256(ARGS),
                           "kernel_by_cell": kern},
            "harness": {"path": os.path.relpath(HARNESS, PT), "sha256": sha256(HARNESS),
                        "mode": "ab", "repeats": REPEATS, "slots": SLOTS, "slot_arms": SLOT_ARMS,
                        "adaptive_measure_ms": [150, 800]},
            "host_libraries": {
                "capped": dict(HOSTS["capped"], role="A (uso 0) and F (uso 2)",
                               provenance="pt/handoff-col-band-cap c2208e89851 host build; "
                                          "tools/col_ring/hostcheck.py HOST_SHA"),
                "pre_cap": dict(HOSTS["pre_cap"], role="C (uso 2) and N (uso 0)",
                                provenance="the pre-cap host of the same handoff build tree, the "
                                           "one handoff/col-band-cap.md:47 sizes (.text "
                                           "4,746,616 -> 4,747,288 bytes)")},
            "libhipblaslt_sha256": LIBHIPBLASLT_SHA, "hipblaslt_bench_sha256": BENCH_SHA,
            "gate_harness_sha256": GATE_SHA,
            "code_objects": "one Tensile library directory for every arm"},
        "arms": {"A": {"harness_arm": "OFF", "word": WORDS["OFF"], "edit": "base"},
                 "C": {"harness_arm": "COL", "word": WORDS["COL"], "edit": EDITS["C/A"]},
                 "F": {"harness_arm": "E1", "word": WORDS["E1"], "edit": EDITS["F/A"]},
                 "N": {"harness_arm": "OFFc", "word": WORDS["OFFc"], "edit": "null (A/A)"}},
        "predictions": prices,
        "mechanism_paths": paths,
        "reduction": {
            "per_repeat": "a = geomean(OFF slot 0, OFF slot 5); c = geomean(COL 1, COL 4); "
                          "f = geomean(E1 2, E1 3); C/A = 100(c/a-1); F/A = 100(f/a-1); "
                          "F/C = 100(f/c-1); N = 100(nB/nA-1); O = 100(OFF5/OFF0-1); "
                          "time = mean_us",
            "complete_repeat": "all 8 slots present once, finite positive mean_us, every slot of "
                               "the cell on one UID and the args-probe kernel name",
            "measured": "median over the complete repeats; a cell needs >= 3 complete repeats, "
                        "else it is reported as incomplete and not scored",
            "floor": f"max({FLOOR_MIN_PP} pp, median |N|, median |O|) per cell",
            "resolved": "|measured| > floor"},
        "claims": {
            "C1_cap_direction": "p3's frozen F/C is positive on every cell (the cap slightly "
                                "slower than uncapped column mode: F keeps A's S=2, D_g=2; C "
                                "spreads to S=32, D_g=16 and saves camping). Per cell: right if "
                                "F/C > floor, wrong if F/C < -floor, else unresolved. C1 holds "
                                "iff right on >= 2 of 3 cells.",
            "C2_magnitude": "Per cell |log((100+p)/(100+m))| of p3 and of zero on C/A, F/A, F/C. "
                            "C2 holds iff the median over the six direct contrasts (C/A and F/A "
                            "on three cells) is lower for p3 than for zero. F/A ties zero by "
                            "construction (p3 prices it 0), so C2 is decided by C/A.",
            "C3_path_transfer": "The real-host API F/A reproduces the forced-packet F/A of "
                                "handoff/col-band-cap.md:24-26 iff the API median lies inside "
                                "the forced-packet sign interval widened by the API floor on "
                                "each side. C3 holds iff it reproduces on all three cells.",
            "C4_parity": "The case-study target: the capped column-only mode is at parity with "
                         "StaggerU on within noise iff F/A <= +floor; C4 holds iff on all three "
                         "cells.",
            "C5_bitwise": "Column clause of bench/gfx1201/uso_r2_gate_harness.cpp on exactly the "
                          "timed solution (harness gate mode, fill wide, 3 repeats): F (E1) and "
                          "C (COL) pass iff every ALGO line has 1 distinct column, first_diff=-1, "
                          "no nonfinite output, one hash over the repeats, the timed kernel, and "
                          "SUMMARY ran>=1, uniform=ran, nonuniform=0, refused=0. C5 holds iff F "
                          "passes on all three cells. A (uso 0) is reported, not claimed."},
        "gated_arm": "p3_gated abstains on every M4 contrast (transition band: camping-type "
                     "terms cut and nothing else is active); it is scored as zero and reported.",
        "disclosure": "Not blind to history. The p3 prices were frozen at 8bf40fa2e9a before E "
                      "was scored. Measured values of these pins exist in graph/measurements.csv "
                      "(ccp_* forced-packet rows, ucp_* in-process rows, uso_col_* rows; all in "
                      "E) and were read when E was scored at 5fa30ac79d8, and the forced-packet "
                      "F/A medians were read at 16:06 (A1). No constant is fitted on any of "
                      "them or on M4.",
    }
    os.makedirs(os.path.dirname(FROZEN), exist_ok=True)
    with open(FROZEN, "w") as fh:
        json.dump(rec, fh, indent=1)
        fh.write("\n")
    print(f"wrote {os.path.relpath(FROZEN, PT)}: sha256 {sha256(FROZEN)}")
    for name, cell in prices.items():
        print(f"  {name}: C/A {cell['C/A']['p3_anchored_pct']:+.4f}  F/A "
              f"{cell['F/A']['p3_anchored_pct']:+.4f}  F/C {cell['F/C']['p3_anchored_pct']:+.4f}"
              f"  gated abstain {cell['C/A']['p3_gated_abstain']}/{cell['F/A']['p3_gated_abstain']}")
    return 0


def load_frozen():
    if FROZEN_SHA is None:
        raise Refused("no committed M4 freeze is pinned (FROZEN_SHA)")
    if sha256(FROZEN) != FROZEN_SHA:
        raise Refused("the M4 freeze record is not the pinned file")
    if not gf.committed(FROZEN):
        raise Refused("the M4 freeze record is not committed")
    rec = json.load(open(FROZEN))
    if rec.get("schema") != SCHEMA:
        raise Refused("M4 freeze: schema")
    for key, path in (("set", SET), ("args_probe", ARGS), ("harness", HARNESS)):
        if sha256(path) != rec["inputs"][key]["sha256"]:
            raise Refused(f"M4 freeze: {key} changed since the freeze")
    if rec["inputs"]["p3_E_freeze"]["sha256"] != gp.FROZEN_P3_SHA:
        raise Refused("M4 freeze: not priced from the pinned p3 E freeze")
    return rec


# ---------------------------------------------------------------------------
# reduce
# ---------------------------------------------------------------------------
def fnum(s, what):
    try:
        v = float(s)
    except ValueError:
        raise Refused(f"{what}: not a number: {s!r}")
    if not math.isfinite(v) or v <= 0:
        raise Refused(f"{what}: not finite and positive: {s!r}")
    return v


def uid_value(text):
    if not re.fullmatch(r"0u[0-9A-Za-z]{1,11}", text):
        raise Refused(f"solution UID {text!r} is not the bench's 0u+base62 form")
    v = 0
    for ch in text[2:]:
        v = v * 62 + B62.index(ch)
    return v


def check_slot(r, what):
    """Adaptive-timer fields of one timed slot (R34): positive finite mean and min, min <= mean,
    finite non-negative CV, a known status."""
    mean = fnum(r["mean_us"], f"{what} mean_us")
    mn = fnum(r["min_us"], f"{what} min_us")
    try:
        cv = float(r["cv"])
    except ValueError:
        raise Refused(f"{what}: cv {r['cv']!r}")
    if mn > mean or not math.isfinite(cv) or cv < 0 or r["status"] not in STATUSES:
        raise Refused(f"{what}: inconsistent adaptive fields (min {mn}, mean {mean}, cv {r['cv']},"
                      f" status {r['status']!r})")


def parse_ab(ab_path, ker_path, cells, kern, col="mean_us"):
    ab = read_csv(ab_path, AB_COLS, "M4 timing csv")
    ker = read_csv(ker_path, KER_COLS, "M4 kernel csv")
    by_cell = {c["name"]: c for c in cells}
    reps_ok = [str(i) for i in range(1, REPEATS + 1)]
    pos_ok = [str(i) for i in range(len(SLOTS))]
    t, k = {}, {}
    for r in ab:
        c = by_cell.get(r["cell"])
        if c is None:
            raise Refused(f"timing csv: unknown cell {r['cell']}")
        for f in SET_COLS[1:]:
            if r[f] != c[f]:
                raise Refused(f"timing csv: {r['cell']} {f} differs from the set")
        key = (r["cell"], r["rep"], r["slot_pos"])
        if key in t:
            raise Refused(f"timing csv: duplicate slot {key}")
        if r["rep"] not in reps_ok:
            raise Refused(f"timing csv: repeat {r['rep']!r} is not one of {reps_ok}")
        if r["slot_pos"] not in pos_ok:        # canonical positions only ("00" is not "0")
            raise Refused(f"timing csv: slot position {r['slot_pos']!r}")
        pos = int(r["slot_pos"])
        if r["slot"] != SLOTS[pos] or r["arm"] != SLOT_ARMS[pos]:
            raise Refused(f"timing csv: slot {key} is not {SLOTS[pos]}/{SLOT_ARMS[pos]}")
        if r["mean_us"] not in ("", "-"):
            check_slot(r, f"{r['cell']} rep {r['rep']} slot {r['slot_pos']}")
        t[key] = r
    for r in ker:
        key = (r["cell"], r["rep"], r["slot_pos"])
        if key in k:
            raise Refused(f"kernel csv: duplicate slot {key}")
        if key not in t or r["slot"] != t[key]["slot"] or r["arm"] != t[key]["arm"] \
                or r["solution_index"] != SOLUTION:
            raise Refused(f"kernel csv: slot {key} does not match the timing csv")
        k[key] = r
    if set(k) != set(t):
        raise Refused("kernel csv and timing csv cover different slots")
    reps, dropped, uids = {}, {}, {}
    for name in by_cell:
        reps[name], dropped[name] = [], []
        for rep in range(1, REPEATS + 1):
            keys = [(name, str(rep), str(i)) for i in range(len(SLOTS))]
            present = [x for x in keys if x in t]
            # R38: the archived evidence must hold every repeat complete; the frozen rule's
            # ">= 3 complete repeats" fallback is refused rather than exercised.
            if len(present) != len(SLOTS) or any(t[x][col] in ("", "-") for x in keys):
                raise Refused(f"{name} rep {rep}: {len(present)} of {len(SLOTS)} slots timed "
                              "(partial or absent repeat)")
            us = [fnum(t[x][col], f"{name} rep {rep} slot {x[2]} {col}") for x in keys]
            for x in keys:
                if k[x]["kernel"] != kern[name]:
                    raise Refused(f"{name} rep {rep} slot {x[2]}: not the args-probe kernel")
                if uid_value(k[x]["uid"]) != EXPECTED_UID:
                    raise Refused(f"{name} rep {rep} slot {x[2]}: UID {k[x]['uid']} is not the "
                                  f"pin's UID {EXPECTED_UID}")
                uids.setdefault(name, k[x]["uid"])
            reps[name].append((rep, us))
    return reps, dropped, uids


def per_rep(us):
    off = math.sqrt(us[0] * us[5])
    col = math.sqrt(us[1] * us[4])
    e1 = math.sqrt(us[2] * us[3])
    return {"C/A": 100 * (col / off - 1), "F/A": 100 * (e1 / off - 1), "F/C": 100 * (e1 / col - 1),
            "N": 100 * (us[7] / us[6] - 1), "O": 100 * (us[5] / us[0] - 1), "a_us": off}


CELL_COLS = ["cell", "problem", "solution", "uid", "reps_complete", "reps_dropped", "a_us",
             "CA_pct", "FA_pct", "FC_pct", "N_pct", "O_pct", "floor_pct",
             "CA_reps", "FA_reps", "FC_reps", "N_reps", "O_reps", "scored"]


def reduce_cells(reps, dropped, uids, cells):
    out = []
    for c in cells:
        name = c["name"]
        rs = [per_rep(us) for _, us in reps[name]]
        row = {"cell": name, "problem": problem_of(c), "solution": SOLUTION,
               "uid": uids.get(name, ""), "reps_complete": len(rs),
               "reps_dropped": "; ".join(dropped[name])}
        if len(rs) < MIN_REPS:
            row.update({x: "" for x in CELL_COLS[6:-1]})
            row["scored"] = 0
            out.append(row)
            continue
        med = {x: st.median(r[x] for r in rs) for x in ("C/A", "F/A", "F/C", "N", "O", "a_us")}
        floor = max(FLOOR_MIN_PP, st.median(abs(r["N"]) for r in rs),
                    st.median(abs(r["O"]) for r in rs))
        row.update({"a_us": f"{med['a_us']:.3f}", "CA_pct": f"{med['C/A']:.4f}",
                    "FA_pct": f"{med['F/A']:.4f}", "FC_pct": f"{med['F/C']:.4f}",
                    "N_pct": f"{med['N']:.4f}", "O_pct": f"{med['O']:.4f}",
                    "floor_pct": f"{floor:.4f}", "scored": 1})
        for x, col in (("C/A", "CA_reps"), ("F/A", "FA_reps"), ("F/C", "FC_reps"), ("N", "N_reps"),
                       ("O", "O_reps")):
            row[col] = ";".join(f"{r[x]:.4f}" for r in rs)
        out.append(row)
    return out


GATE_COLS = ["cell", "arm", "uso", "ran", "uniform", "nonuniform", "refused", "algo_lines",
             "distinct_max", "first_diffs", "nonfinite_max", "hashes", "kernel_ok", "passes"]


def parse_gate(gdir, cells, kern):
    """Exact grammar of one uso_r2_gate_harness column-clause file per cell x arm (R33/R34):
    the harness header, then GATE_REPEATS ordered NONFINITE/ALGO pairs for the pin, then one
    SUMMARY with the cell's geometry. The clause is equality of the 512 per-column FNV-1a 64-bit
    hashes and one whole-output hash over the repeats: a hash comparison, not a byte compare."""
    out = []
    for c in cells:
        name, tok = c["name"], c["tokens"]
        for arm in ("OFF", "COL", "E1"):
            base = f"gate_col_{name}_{arm}.txt"
            p = os.path.join(gdir, base)
            if not os.path.exists(p) or not os.path.exists(p + ".err"):
                raise Refused(f"gate: {base} or its .err missing")
            for ln in open(p + ".err").read().splitlines():
                if not ERR_RE.fullmatch(ln):
                    raise Refused(f"gate: {base}.err: unexpected stderr {ln[:60]!r}")
            lines = open(p).read().split("\n")
            if lines[-1] != "":
                raise Refused(f"gate: {base}: no final newline")
            lines = lines[:-1]
            uso = GATE_USO[arm]
            want_head = f"# cell={name} arm={arm} lib={GATE_LIB[arm]} uso={uso} si={SOLUTION}"
            if len(lines) != 2 + 2 * GATE_REPEATS or lines[0] != want_head:
                raise Refused(f"gate: {base}: not one header, {GATE_REPEATS} pairs, one SUMMARY")
            algo, nonfin = [], []
            for i in range(GATE_REPEATS):
                nf = re.fullmatch(rf"NONFINITE {SOLUTION} (\d+)", lines[1 + 2 * i])
                m = re.fullmatch(rf"ALGO {SOLUTION} (\d+) of {tok} first_diff=(-1|\d+) "
                                 rf"hash=([0-9a-f]{{16}}) name=(\S+)", lines[2 + 2 * i])
                if not nf or not m:
                    raise Refused(f"gate: {base}: repeat {i} is not a NONFINITE/ALGO pair")
                nonfin.append(int(nf.group(1)))
                algo.append(m)
            sm = re.fullmatch(rf"SUMMARY mode=col dtype=f16/f16/f16 layout=TN uso={uso} fill=wide "
                              rf"M={c['N_out']} K={c['K']} N={tok} ran=(\d+) uniform=(\d+) "
                              rf"nonuniform=(\d+) refused=(\d+) alpha=0\.0009765625", lines[-1])
            if not sm:
                raise Refused(f"gate: {base}: SUMMARY is not this cell's geometry and options")
            ran, uni, non, ref = (int(x) for x in sm.groups())
            if ran != 1 or uni + non != 1 or ref != 0:
                raise Refused(f"gate: {base}: SUMMARY counts (ran {ran}, uniform {uni}, "
                              f"nonuniform {non}, refused {ref})")
            d = [int(m.group(1)) for m in algo]
            if any(x < 1 or x > int(tok) for x in d) or (uni == 1) != (d[0] == 1) \
                    or any((m.group(2) == "-1") != (int(m.group(1)) == 1) for m in algo):
                raise Refused(f"gate: {base}: ALGO lines disagree with the SUMMARY")
            hashes = sorted({m.group(3) for m in algo})
            kok = all(m.group(4) == kern[name] for m in algo)
            if not kok:
                raise Refused(f"gate: {base}: ALGO ran another kernel than the timed one")
            fds = sorted({int(m.group(2)) for m in algo})
            passes = (uni == 1 and max(d) == 1 and fds == [-1] and max(nonfin) == 0
                      and len(hashes) == 1 and kok)
            out.append({"cell": name, "arm": arm, "uso": uso, "ran": ran, "uniform": uni,
                        "nonuniform": non, "refused": ref, "algo_lines": len(algo),
                        "distinct_max": max(d), "first_diffs": ";".join(map(str, fds)),
                        "nonfinite_max": max(nonfin), "hashes": ";".join(hashes),
                        "kernel_ok": int(kok), "passes": int(passes)})
    return out


def gate_files(cells):
    return [f"gate_col_{c['name']}_{arm}.txt{x}" for c in cells for arm in ("OFF", "COL", "E1")
            for x in ("", ".err")]


def write_csv(path, cols, rows):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def cmd_reduce(a):
    load_frozen()
    cells = load_set()
    kern = load_args()
    raw = a.raw
    src_ab = os.path.join(raw, "uso_col_parity_ab.csv")
    src_ker = os.path.join(raw, "uso_col_parity_ab.kernels.csv")
    reps, dropped, uids = parse_ab(src_ab, src_ker, cells, kern)
    gate = parse_gate(os.path.join(raw, "gate"), cells, kern)
    shutil.copyfile(src_ab, AB)
    shutil.copyfile(src_ker, KER)
    os.makedirs(GATE_DATA, exist_ok=True)
    for f in gate_files(cells):
        shutil.copyfile(os.path.join(raw, "gate", f), os.path.join(GATE_DATA, f))
    write_csv(GATE, GATE_COLS, gate)
    write_csv(CELLS, CELL_COLS, reduce_cells(reps, dropped, uids, cells))
    files = sorted(os.path.relpath(os.path.join(d, f), raw)
                   for d, _, fs in os.walk(raw) for f in fs)
    with open(MANIFEST, "w") as fh:
        fh.write("# graph-mag-2 M4 raw files (~/pt-data/graph-mag-2/m4/out), sha256\n")
        for f in files:
            fh.write(f"{sha256(os.path.join(raw, f))}  {f}\n")
    for p in (AB, KER, GATE, CELLS, MANIFEST):
        print(f"wrote {os.path.relpath(p, PT)}: sha256 {sha256(p)}")
    return 0


def manifest_entries():
    """The pinned raw manifest (R38): its bytes equal the first publication's, each file once."""
    if sha256(MANIFEST) != MANIFEST_SHA:
        raise Refused("the raw manifest is not the pinned 78550a77c99 file")
    out = {}
    for ln in open(MANIFEST):
        if ln.startswith("#"):
            continue
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)\n", ln)
        if not m or m.group(2) in out:
            raise Refused(f"raw manifest: malformed or duplicate line {ln[:80]!r}")
        out[m.group(2)] = m.group(1)
    return out


def manifest_sha(name):
    got = manifest_entries().get(name)
    if got is None:
        raise Refused(f"raw manifest has no {name}")
    return got


def load_reduced():
    """Re-derive the cells and the gate table from the committed copies; both must equal the
    committed reductions and the copies must equal the manifest's raw digests."""
    cells = load_set()
    kern = load_args()
    for p, raw in ((AB, "uso_col_parity_ab.csv"), (KER, "uso_col_parity_ab.kernels.csv")):
        if sha256(p) != manifest_sha(raw):
            raise Refused(f"{os.path.relpath(p, PT)} is not the raw file of the manifest")
    reps, dropped, uids = parse_ab(AB, KER, cells, kern)
    rows = reduce_cells(reps, dropped, uids, cells)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CELL_COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    if buf.getvalue() != open(CELLS).read():
        raise Refused("the committed M4 cells are not the reduction of the committed timing csv")
    for f in gate_files(cells):         # the committed gate copies are the manifest's raw files
        if sha256(os.path.join(GATE_DATA, f)) != manifest_sha("gate/" + f):
            raise Refused(f"gate copy {f} is not the raw file of the manifest")
    extra = set(os.listdir(GATE_DATA)) - set(gate_files(cells))
    if extra:
        raise Refused(f"unexpected files in the gate copies: {sorted(extra)}")
    regen = parse_gate(GATE_DATA, cells, kern)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=GATE_COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(regen)
    if buf.getvalue() != open(GATE).read():
        raise Refused("the committed gate table is not the reduction of the committed gate files")
    gate = read_csv(GATE, GATE_COLS, "M4 gate table")
    full = all(len(reps[c["name"]]) == REPEATS for c in cells)
    if not full:      # R38: the archived evidence must hold every repeat, or no claim is made
        raise Refused("the archived M4 timing does not hold all four complete repeats per cell")
    return rows, gate, full


# ---------------------------------------------------------------------------
# score
# ---------------------------------------------------------------------------
def min_us_sensitivity(rec):
    """POST HOC (chosen after the frozen result was seen, not a claim): the same reduction on
    min_us, which is less exposed to process-to-process clock drift than mean_us."""
    cells = load_set()
    reps, dropped, uids = parse_ab(AB, KER, cells, load_args(), col="min_us")
    out = {}
    for r in reduce_cells(reps, dropped, uids, cells):
        if str(r["scored"]) != "1":
            continue
        fl = float(r["floor_pct"])
        m = {"C/A": float(r["CA_pct"]), "F/A": float(r["FA_pct"]), "F/C": float(r["FC_pct"])}
        p = {x: rec["predictions"][r["cell"]][x]["p3_anchored_pct"] for x in CONTRASTS}
        out[r["cell"]] = {"floor_pct": fl, "measured_pct": m,
                          "resolved": {x: abs(m[x]) > fl for x in CONTRASTS},
                          "p3_sign_right": {x: ((m[x] > 0) == (p[x] > 0)) if abs(m[x]) > fl
                                            and p[x] != 0 else None for x in CONTRASTS}}
    return out


def score(rec, rows, gate, full):
    pred = rec["predictions"]
    per, c1, mags = {}, {}, {"p3": [], "zero": []}
    for r in rows:
        name = r["cell"]
        if str(r["scored"]) != "1":
            per[name] = {"scored": False, "why": f"{r['reps_complete']} complete repeats"}
            continue
        fl = float(r["floor_pct"])
        m = {"C/A": float(r["CA_pct"]), "F/A": float(r["FA_pct"]), "F/C": float(r["FC_pct"])}
        p = {x: pred[name][x]["p3_anchored_pct"] for x in CONTRASTS}
        cell = {"scored": True, "floor_pct": fl, "measured_pct": m, "p3_pct": p,
                "p3_gated": "abstains (scored as zero)", "contrasts": {}}
        for x in CONTRASTS:
            res = abs(m[x]) > fl
            sign_ok = (m[x] > 0) == (p[x] > 0) if res and p[x] != 0 else None
            cell["contrasts"][x] = {"measured": m[x], "p3": p[x], "resolved": res,
                                    "p3_sign_right": sign_ok,
                                    "abs_log_p3": round(mlog(p[x], m[x]), 6),
                                    "abs_log_zero": round(mlog(0.0, m[x]), 6)}
            if x != "F/C":
                mags["p3"].append(mlog(p[x], m[x]))
                mags["zero"].append(mlog(0.0, m[x]))
        fc = m["F/C"]
        c1[name] = "right" if fc > fl else "wrong" if fc < -fl else "unresolved"
        lo, hi = FORCED[name][1] - fl, FORCED[name][2] + fl
        cell["C3_forced_packet"] = {"forced_median": FORCED[name][0],
                                    "forced_interval": list(FORCED[name][1:]),
                                    "widened": [round(lo, 4), round(hi, 4)],
                                    "reproduces": lo <= m["F/A"] <= hi}
        cell["C4_parity"] = m["F/A"] <= fl
        g = {x["arm"]: x for x in gate if x["cell"] == name}
        cell["C5_gate"] = {arm: {"passes": g[arm]["passes"] == "1", "hashes": g[arm]["hashes"],
                                 "distinct_max": int(g[arm]["distinct_max"])}
                           for arm in ("OFF", "COL", "E1")}
        per[name] = cell
    scored = [n for n in per if per[n]["scored"]]
    claims = {
        "C1_cap_direction": {"per_cell": c1,
                             "holds": sum(v == "right" for v in c1.values()) >= 2},
        "C2_magnitude": {"median_abs_log_p3": round(st.median(mags["p3"]), 6) if mags["p3"] else None,
                         "median_abs_log_zero": round(st.median(mags["zero"]), 6) if mags["zero"] else None,
                         "n_contrasts": len(mags["p3"])},
        "C3_path_transfer": {"per_cell": {n: per[n]["C3_forced_packet"]["reproduces"] for n in scored},
                             "holds": len(scored) == 3 and all(per[n]["C3_forced_packet"]["reproduces"] for n in scored)},
        "C4_parity": {"per_cell": {n: per[n]["C4_parity"] for n in scored},
                      "holds": len(scored) == 3 and all(per[n]["C4_parity"] for n in scored)},
        "C5_bitwise": {"per_cell": {n: per[n]["C5_gate"]["E1"]["passes"] for n in scored},
                       "holds": len(scored) == 3 and all(per[n]["C5_gate"]["E1"]["passes"] for n in scored)},
    }
    c2 = claims["C2_magnitude"]
    c2["holds"] = (c2["median_abs_log_p3"] is not None
                   and c2["median_abs_log_p3"] < c2["median_abs_log_zero"])
    return {"schema": "polymorphic-tensile/graph-mag2-m4-score/1",
            "frozen": {"path": os.path.relpath(FROZEN, PT), "sha256": FROZEN_SHA},
            "cells": {"path": os.path.relpath(CELLS, PT), "sha256": sha256(CELLS)},
            "gate": {"path": os.path.relpath(GATE, PT), "sha256": sha256(GATE)},
            "full_coverage": {"all_repeats_complete": full, "uid": EXPECTED_UID},
            "caveats": {
                "predictions_inside_floor": "every frozen |prediction| (<= 0.25 pp) is inside "
                                            "the 0.5 pp minimum floor: C1 can only be 'right' if "
                                            "the response is larger than predicted (R33)",
                "C4": "one-sided no-slowdown check (F/A <= +floor), not an equivalence interval",
                "C5": "equality of 512 per-column FNV-1a 64-bit hashes and of the whole-output "
                      "hash over 3 repeats, not a collision-free byte comparison",
                "state": "F keeping the graph state S=2, D_g=2 is the model's view; it does not "
                         "show the absence of a reuse cost"},
            "per_cell": per, "claims": claims,
            "post_hoc_sensitivity_min_us": min_us_sensitivity(rec)}


def edit_record(rec, sc):
    """graph/edits record of the cap edit: ops, path, frozen prediction, measured, verdict."""
    out = {"schema": "polymorphic-tensile/graph-edit-record/1", "session": "graph-mag-2",
           "name": "m4-col-band-cap",
           "pattern": "remove the N-tile StaggerU driver for column-only determinism "
                      "(add_node(USO,mode=2), which re-aims the stagger on M tiles and spreads "
                      "two K starts to 32) => modify StaggerU (set(StaggerU=2)): the cap restores "
                      "two starts inside the WGM band",
           "evidence_scope": "one-sided: no slowdown against StaggerU on beyond the floor "
                             "(C4); within one launch, 512 equal column hashes at the gate's "
                             "alpha 2^-10 with replicated columns (C5). Not equivalence at "
                             "every alpha, across launches, or between arms (R36/R40).",
           "edits": {}, "frozen": {"path": os.path.relpath(FROZEN, PT), "sha256": FROZEN_SHA},
           "score": {"path": os.path.relpath(SCORE, PT)}}
    for con, ops in (("C/A", EDITS["C/A"]), ("F/A", EDITS["F/A"]), ("F/C", None)):
        e = {"ops": ops or "set(StaggerU=2) on top of add_node(USO,mode=2) (F against C)",
             "cells": {}}
        for name, cell in sc["per_cell"].items():
            pth = rec["mechanism_paths"][name]
            ent = {"predicted_p3_pct": rec["predictions"][name][con]["p3_anchored_pct"]}
            if con in pth:
                ent["mechanism_edge_ids"] = pth[con]["mechanism_edge_ids"]
                ent["priced_terms"] = pth[con]["priced_terms"]
                ent["state"] = {"base": pth[con]["state_base"], "edit": pth[con]["state_edit"]}
            if cell["scored"]:
                c = cell["contrasts"][con]
                ent.update({"measured_pct": c["measured"], "floor_pct": cell["floor_pct"],
                            "resolved": c["resolved"], "p3_sign_right": c["p3_sign_right"],
                            "abs_log_p3": c["abs_log_p3"], "abs_log_zero": c["abs_log_zero"]})
            e["cells"][name] = ent
        out["edits"][con] = e
    out["verdict"] = {k: v["holds"] for k, v in sc["claims"].items()}
    return out


def dump(obj):
    return json.dumps(obj, indent=1) + "\n"


def cmd_score(a):
    rec = load_frozen()
    rows, gate, full = load_reduced()
    sc = score(rec, rows, gate, full)
    with open(SCORE, "w") as fh:
        fh.write(dump(sc))
    with open(RECORD, "w") as fh:
        fh.write(dump(edit_record(rec, sc)))
    print(f"wrote {os.path.relpath(SCORE, PT)} and {os.path.relpath(RECORD, PT)}")
    for k, v in sc["claims"].items():
        print(f"  {k}: holds={v['holds']}  "
              + json.dumps({x: y for x, y in v.items() if x != 'holds'}))
    return 0


def cmd_check(a):
    rec = load_frozen()
    rows, gate, full = load_reduced()
    sc = score(rec, rows, gate, full)
    if dump(sc) != open(SCORE).read():
        raise Refused("the committed M4 score does not reproduce")
    if dump(edit_record(rec, sc)) != open(RECORD).read():
        raise Refused("the committed M4 edit record does not reproduce")
    for p in [CELLS, GATE, AB, KER, MANIFEST, SCORE, RECORD] + \
            [os.path.join(GATE_DATA, f) for f in gate_files(load_set())]:
        if not gf.committed(p):
            raise Refused(f"{os.path.relpath(p, PT)} is not committed")
    print("M4 check: cells, gate, score and edit record reproduce from the committed inputs")
    return 0


def _sub_first(lines, pat, rep):
    """lines with the first data row matching pat rewritten (header untouched)."""
    out, done = list(lines), False
    for i in range(1, len(out)):
        if not done and re.search(pat, out[i]):
            out[i] = re.sub(pat, rep, out[i], count=1)
            done = True
    return out


def cmd_selftest(a):
    """Damaged copies of every consumed M4 input must be refused (R33/R34): timing rows, kernel
    rows and gate files. A fault that does not change its input is itself a failure."""
    cells = load_set()
    kern = load_args()
    base = open(AB).read().splitlines(keepends=True)
    kbase = open(KER).read().splitlines(keepends=True)
    cell0 = cells[0]["name"]
    faults = {
        "duplicate slot": base + [base[1]],
        "slot renamed": _sub_first(base, r",0,OFF,OFF,", ",0,COL,OFF,"),
        "arm swapped": _sub_first(base, r",0,OFF,OFF,", ",0,OFF,E1,"),
        "nonfinite time": _sub_first(base, r",OFF,OFF,[^,]*,", ",OFF,OFF,nan,"),
        "negative time": _sub_first(base, r",OFF,OFF,[^,]*,", ",OFF,OFF,-5,"),
        "short row": [base[0], base[1].rsplit(",", 3)[0] + "\n"] + base[2:],
        "unknown cell": _sub_first(base, r"^cap", "cop"),
        "repeat 5": _sub_first(base, r",1,0,OFF,", ",5,0,OFF,"),
        "dimension changed": _sub_first(base, r",512,", ",256,"),
        "min above mean": _sub_first(base, r",OFF,OFF,([0-9.]+),([0-9.]+),",
                                     r",OFF,OFF,\1,99999,"),
        "nan cv": _sub_first(base, r",OFF,OFF,([0-9.]+),([0-9.]+),([^,]*),",
                             r",OFF,OFF,\1,\2,nan,"),
        "failed status": _sub_first(base, r",(converged|stable|noisy)$", ",failed"),
        "position 00": _sub_first(base, r",1,0,OFF,OFF,", ",1,00,OFF,OFF,"),
        "failed slot": _sub_first(base, r",4,3,E1,E1,[^,]*,[^,]*,[^,]*,[^,\n]*",
                                  ",4,3,E1,E1,-,-,-,-"),
    }

    def drop(rows, field_rep, pos=None):
        """rows minus cell0's repeat 4 (one slot if pos), header kept; field_rep: column of rep."""
        out = [rows[0]]
        for x in rows[1:]:
            f = x.split(",")
            if f[0] == cell0 and f[field_rep] == "4" and (pos is None or f[field_rep + 1] == pos):
                continue
            out.append(x)
        return out
    pairs = {"partial repeat (both csv)": (drop(base, 8, "7"), drop(kbase, 2, "7")),
             "absent repeat (both csv)": (drop(base, 8), drop(kbase, 2))}
    kfaults = {
        "other kernel": _sub_first(kbase, r"MT128x256x32", "MT128x128x32"),
        "one foreign uid": _sub_first(kbase, r",0u[0-9A-Za-z]+,Cijk", ",0u3E,Cijk"),
        "missing slot": kbase[:-1],
        "uid not base62": _sub_first(kbase, r",0u([0-9A-Za-z]+),Cijk", r",\1,Cijk"),
        "consistent foreign uid in a cell": [kbase[0]] + [
            re.sub(r",0u[0-9A-Za-z]+,Cijk", ",0uR2wNK3i2jV,Cijk", x) if x.startswith(cell0)
            else x for x in kbase[1:]],
    }
    gate0 = {f: open(os.path.join(GATE_DATA, f)).read() for f in gate_files(cells)}
    e1 = f"gate_col_{cell0}_E1.txt"
    g = gate0[e1]
    pair = "\n".join(g.split("\n")[1:3]) + "\n"
    gfaults = {
        "one pair": {e1: g.replace(pair, "", 2)},
        "four pairs": {e1: g.replace(pair, pair + pair, 1)},
        "missing ALGO": {e1: re.sub(r"ALGO [^\n]*\n", "", g, count=1)},
        "missing NONFINITE": {e1: re.sub(r"NONFINITE [^\n]*\n", "", g, count=1)},
        "header index": {e1: g.replace("si=10555", "si=10556", 1)},
        "header uso": {e1: g.replace(" uso=2 si=", " uso=0 si=", 1)},
        "header arm": {e1: g.replace("arm=E1", "arm=COL", 1)},
        "axis count": {e1: g.replace(" of 512 ", " of 256 ")},
        "summary M": {e1: re.sub(r" M=\d+ ", " M=1024 ", g)},
        "summary dtype": {e1: g.replace("dtype=f16/f16/f16", "dtype=f16/f16/f32")},
        "summary layout": {e1: g.replace("layout=TN", "layout=NN")},
        "summary fill": {e1: g.replace("fill=wide", "fill=ones")},
        "summary alpha": {e1: g.replace("alpha=0.0009765625", "alpha=1")},
        "ran=uniform=3": {e1: g.replace("ran=1 uniform=1", "ran=3 uniform=3")},
        "summary says nonuniform": {e1: g.replace("uniform=1 nonuniform=0",
                                                  "uniform=0 nonuniform=1")},
        "kernel name": {e1: g.replace("MT128x256x32", "MT128x128x32", 1)},
        "trailing line": {e1: g + "ALGO_REFUSED 10555 status=3\n"},
        "stderr changed": {e1 + ".err": "HIP error: out of memory\n"},
        "file missing": {e1: None},
    }
    tmp = tempfile.mkdtemp(prefix="m4selftest")
    bad = []
    try:
        ap_, kp = os.path.join(tmp, "ab.csv"), os.path.join(tmp, "k.csv")
        for what, lines in faults.items():
            if lines == base:
                bad.append(what + " (fault not injected)")
                continue
            with open(ap_, "w") as fh:
                fh.writelines(lines)
            try:
                parse_ab(ap_, KER, cells, kern)
                bad.append(what)
            except (Refused, ValueError, KeyError, IndexError):
                pass
        for what, lines in kfaults.items():
            if lines == kbase:
                bad.append(what + " (fault not injected)")
                continue
            with open(kp, "w") as fh:
                fh.writelines(lines)
            try:
                parse_ab(AB, kp, cells, kern)
                bad.append(what)
            except Refused:
                pass
        for what, (al, kl_) in pairs.items():
            if al == base or kl_ == kbase:
                bad.append(what + " (fault not injected)")
                continue
            with open(ap_, "w") as fh:
                fh.writelines(al)
            with open(kp, "w") as fh:
                fh.writelines(kl_)
            try:
                parse_ab(ap_, kp, cells, kern)
                bad.append(what)
            except Refused as e:
                if "partial or absent repeat" not in str(e):
                    bad.append(what + f" (refused for another reason: {e})")
        gd = os.path.join(tmp, "gate")
        for what, change in gfaults.items():
            shutil.rmtree(gd, ignore_errors=True)
            os.makedirs(gd)
            for f, text in gate0.items():
                text = change.get(f, text)
                if f in change and text == gate0[f]:
                    bad.append(what + " (fault not injected)")
                if text is not None:
                    with open(os.path.join(gd, f), "w") as fh:
                        fh.write(text)
            try:
                parse_gate(gd, cells, kern)
                bad.append(what)
            except Refused:
                pass
        # legitimate but failing data must flip the clause, not pass and not be refused
        shutil.rmtree(gd, ignore_errors=True)
        os.makedirs(gd)
        for f, text in gate0.items():
            if f == e1:
                text = text.replace("NONFINITE 10555 0", "NONFINITE 10555 4", 1)
            with open(os.path.join(gd, f), "w") as fh:
                fh.write(text)
        got = {(r["cell"], r["arm"]): r["passes"] for r in parse_gate(gd, cells, kern)}
        if got[(cell0, "E1")] != 0:
            bad.append("nonfinite output did not fail the clause")
        # positive control: the untouched copies parse to the committed reduction
        shutil.rmtree(gd, ignore_errors=True)
        os.makedirs(gd)
        for f, text in gate0.items():
            with open(os.path.join(gd, f), "w") as fh:
                fh.write(text)
        if parse_gate(gd, cells, kern) != parse_gate(GATE_DATA, cells, kern):
            bad.append("positive control")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    n = len(faults) + len(kfaults) + len(gfaults) + len(pairs) + 1
    if bad:
        print(f"SELFTEST FAILED: admitted {len(bad)} of {n}: " + ", ".join(bad))
        return 1
    print(f"M4 selftest: all {n} damaged timing, kernel and gate copies refused; clean copies "
          "reproduce the committed reduction")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["freeze", "reduce", "score", "check", "selftest"])
    ap.add_argument("--raw", default=RAW)
    a = ap.parse_args()
    try:
        return {"freeze": cmd_freeze, "reduce": cmd_reduce, "score": cmd_score,
                "check": cmd_check, "selftest": cmd_selftest}[a.cmd](a)
    except (Refused, gp.Refused, gf.Refused) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
