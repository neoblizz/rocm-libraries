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
ALGO_RE = re.compile(r"^ALGO (\d+) (\d+) of (\d+) first_diff=(-?\d+) hash=([0-9a-f]{16}) name=(\S+)$")
SUM_RE = re.compile(r"^SUMMARY mode=col .* uso=(\d) .* ran=(\d+) uniform=(\d+) nonuniform=(\d+) "
                    r"refused=(\d+) ")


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


def parse_ab(ab_path, ker_path, cells, kern, col="mean_us"):
    ab = read_csv(ab_path, AB_COLS, "M4 timing csv")
    ker = read_csv(ker_path, KER_COLS, "M4 kernel csv")
    by_cell = {c["name"]: c for c in cells}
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
        if r["rep"] not in {str(i) for i in range(1, REPEATS + 1)}:
            raise Refused(f"timing csv: repeat {r['rep']} outside 1..{REPEATS}")
        pos = int(r["slot_pos"]) if r["slot_pos"].isdigit() else -1
        if not 0 <= pos < len(SLOTS) or r["slot"] != SLOTS[pos] or r["arm"] != SLOT_ARMS[pos]:
            raise Refused(f"timing csv: slot {key} is not {SLOTS[pos] if 0 <= pos < 8 else '?'}")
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
            if not present:
                dropped[name].append(f"{rep}: absent")
                continue
            if len(present) != len(SLOTS) or any(t[x][col] in ("", "-") for x in keys):
                dropped[name].append(f"{rep}: partial ({len(present)} slots)")
                continue
            us = [fnum(t[x][col], f"{name} rep {rep} slot {x[2]} {col}") for x in keys]
            for x in keys:
                if k[x]["kernel"] != kern[name]:
                    raise Refused(f"{name} rep {rep} slot {x[2]}: not the args-probe kernel")
                if not re.fullmatch(r"[A-Za-z0-9+/=_-]{6,}", k[x]["uid"]):   # bench prints an encoded UID
                    raise Refused(f"{name} rep {rep} slot {x[2]}: no solution UID")
                uids.setdefault(name, k[x]["uid"])
                if k[x]["uid"] != uids[name]:
                    raise Refused(f"{name}: more than one solution UID across slots")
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
    out = []
    for c in cells:
        name = c["name"]
        for arm in ("OFF", "COL", "E1"):
            p = os.path.join(gdir, f"gate_col_{name}_{arm}.txt")
            if not os.path.exists(p):
                raise Refused(f"gate: {os.path.basename(p)} missing")
            lines = open(p).read().splitlines()
            head = f"# cell={name} arm={arm} "
            if not lines or not lines[0].startswith(head) or f" si={SOLUTION}" not in lines[0]:
                raise Refused(f"gate: {os.path.basename(p)} header")
            algo, nonfin, summ = [], [], []
            for ln in lines[1:]:
                if ln.startswith("ALGO "):
                    m = ALGO_RE.match(ln)
                    if not m or m.group(1) != SOLUTION:
                        raise Refused(f"gate: {os.path.basename(p)}: malformed ALGO line")
                    algo.append(m)
                elif ln.startswith("NONFINITE "):
                    f = ln.split()
                    if len(f) != 3 or f[1] != SOLUTION or not f[2].isdigit():
                        raise Refused(f"gate: {os.path.basename(p)}: malformed NONFINITE line")
                    nonfin.append(int(f[2]))
                elif ln.startswith("SUMMARY "):
                    m = SUM_RE.match(ln)
                    if not m:
                        raise Refused(f"gate: {os.path.basename(p)}: malformed SUMMARY")
                    summ.append(m)
                elif ln.startswith("ALGO_REFUSED"):
                    summ.append(None)
                elif ln.strip():
                    raise Refused(f"gate: {os.path.basename(p)}: unexpected line {ln[:60]!r}")
            if len(summ) != 1 or summ[0] is None or not algo:
                raise Refused(f"gate: {os.path.basename(p)}: needs one SUMMARY and ALGO lines")
            uso, ran, uni, non, ref = (int(x) for x in summ[0].groups())
            if uso != (0 if arm == "OFF" else 2):
                raise Refused(f"gate: {os.path.basename(p)}: uso {uso}")
            hashes = sorted({m.group(5) for m in algo})
            kok = all(m.group(6) == kern[name] for m in algo)
            dmax = max(int(m.group(2)) for m in algo)
            fds = sorted({int(m.group(4)) for m in algo})
            nfm = max(nonfin) if nonfin else 0
            passes = (ran >= 1 and uni == ran and non == 0 and ref == 0 and dmax == 1
                      and fds == [-1] and nfm == 0 and len(hashes) == 1 and kok)
            out.append({"cell": name, "arm": arm, "uso": uso, "ran": ran, "uniform": uni,
                        "nonuniform": non, "refused": ref, "algo_lines": len(algo),
                        "distinct_max": dmax, "first_diffs": ";".join(map(str, fds)),
                        "nonfinite_max": nfm, "hashes": ";".join(hashes), "kernel_ok": int(kok),
                        "passes": int(passes)})
    return out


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


def manifest_sha(name):
    for ln in open(MANIFEST):
        if ln.startswith("#"):
            continue
        h, f = ln.rstrip("\n").split("  ", 1)
        if f == name:
            return h
    raise Refused(f"raw manifest has no {name}")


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
    gate = read_csv(GATE, GATE_COLS, "M4 gate table")
    for c in cells:
        for arm in ("OFF", "COL", "E1"):
            g = [r for r in gate if r["cell"] == c["name"] and r["arm"] == arm]
            if len(g) != 1:
                raise Refused(f"gate table: {c['name']} {arm} not exactly once")
    return rows, gate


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


def score(rec, rows, gate):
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
    rows, gate = load_reduced()
    sc = score(rec, rows, gate)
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
    rows, gate = load_reduced()
    sc = score(rec, rows, gate)
    if dump(sc) != open(SCORE).read():
        raise Refused("the committed M4 score does not reproduce")
    if dump(edit_record(rec, sc)) != open(RECORD).read():
        raise Refused("the committed M4 edit record does not reproduce")
    for p in (CELLS, GATE, AB, KER, MANIFEST, SCORE, RECORD):
        if not gf.committed(p):
            raise Refused(f"{os.path.relpath(p, PT)} is not committed")
    print("M4 check: cells, gate, score and edit record reproduce from the committed inputs")
    return 0


def cmd_selftest(a):
    """Damaged copies of the timing csv must be refused by parse_ab (or change the reduction)."""
    cells = load_set()
    kern = load_args()
    base = open(AB).read().splitlines(keepends=True)
    kbase = open(KER).read()
    reps0 = parse_ab(AB, KER, cells, kern)
    faults = {
        "duplicate slot": base + [base[1]],
        "slot renamed": [base[0], base[1].replace(",0,OFF,OFF,", ",0,COL,OFF,", 1)] + base[2:],
        "arm swapped": [base[0], base[1].replace(",0,OFF,OFF,", ",0,OFF,E1,", 1)] + base[2:],
        "nonfinite time": [base[0], re.sub(r",OFF,OFF,[^,]*,", ",OFF,OFF,nan,", base[1], 1)]
        + base[2:],
        "negative time": [base[0], re.sub(r",OFF,OFF,[^,]*,", ",OFF,OFF,-5,", base[1], 1)]
        + base[2:],
        "short row": [base[0], base[1].rsplit(",", 3)[0] + "\n"] + base[2:],
        "unknown cell": [base[0], base[1].replace("cap", "cop", 1)] + base[2:],
        "repeat 5": [base[0], base[1].replace(",1,0,OFF,", ",5,0,OFF,", 1)] + base[2:],
        "dimension changed": [base[0], base[1].replace(",512,", ",256,", 1)] + base[2:],
    }
    tmp = tempfile.mkdtemp(prefix="m4selftest")
    bad = []
    try:
        kp = os.path.join(tmp, "k.csv")
        with open(kp, "w") as fh:
            fh.write(kbase)
        for what, lines in faults.items():
            if lines == base:
                bad.append(what + " (fault not injected)")
                continue
            p = os.path.join(tmp, "ab.csv")
            with open(p, "w") as fh:
                fh.writelines(lines)
            try:
                got = parse_ab(p, kp, cells, kern)
            except (Refused, ValueError, KeyError, IndexError):
                continue
            if got == reps0:
                bad.append(what)
            else:
                bad.append(what + " (accepted, reduction changed)")
        kl = kbase.splitlines(keepends=True)
        kfaults = {"other kernel": [kl[0], kl[1].replace("MT128x256x32", "MT128x128x32", 1)]
                   + kl[2:],
                   "other uid": [kl[0], re.sub(r",([A-Za-z0-9+/=_-]+),Cijk", r",X\1,Cijk", kl[1], 1)]
                   + kl[2:],
                   "missing slot": kl[:-1]}
        for what, lines in kfaults.items():
            if "".join(lines) == kbase:
                bad.append(what + " (fault not injected)")
                continue
            with open(kp, "w") as fh:
                fh.writelines(lines)
            try:
                parse_ab(AB, kp, cells, kern)
            except Refused:
                continue
            bad.append(what)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if bad:
        print("SELFTEST FAILED: admitted " + ", ".join(bad))
        return 1
    print(f"M4 selftest: all {len(faults) + 3} damaged timing/kernel copies refused")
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
