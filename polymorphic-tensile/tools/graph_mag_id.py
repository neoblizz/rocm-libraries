#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_id.py probe        [--raw DIR] [--out data/graph_mag_probe_gfx1201.csv]
       graph_mag_id.py freeze       [--out graph/edits/graph-mag-id-frozen.json]
       graph_mag_id.py cells        [--raw DIR] [--out data/graph_mag_id_cells_gfx1201.csv]
       graph_mag_id.py score-frozen [--out graph/eval/graph-mag-id-blind.json]
       graph_mag_id.py fit          [--out graph/graph-mag-constants.json]
       graph_mag_id.py selftest     (fail-closed checks of the timing-frame parser, synthetic)

Session graph-mag, deliverable 1 (protocol: notes/graph-mag.md section 1, fixed before any
measurement).  Every step fails closed: a missing, partial or inconsistent record is refused
with its reason, never repaired.

probe   parse the --phase probe files of bench/gfx1201/graph_mag_id.sh (launch CONFIGURATION:
        pinned incumbent, kernel name, resolved stagger triple OFF/ON, WGM, OCCUPANCY, GSU, grid,
        args_only_stagger_differs) into data/graph_mag_probe_gfx1201.csv.  No timing is read.
freeze  BEFORE the timing phase: the graph's predicted delta of add_node(USO,mode=1) on every
        probe-complete cell, under (a) the phase-1 calibration graph/constants-v2.json and
        (b) the priors, each with the primary (phase-1 ingest) and the probe-window inputs.
cells   AFTER timing: per-cell delta, measured floor and fail-closed retention from the raw
        ABBA blocks (section 1.3) into data/graph_mag_id_cells_gfx1201.csv.
score-frozen  join the frozen predictions to the measured cells and score them against zero
        (the blind test of the phase-1 model on new problems, section 1.5).
fit     ONLY kappa_camp, rho0 and I0 on the retained cells (section 1.6): phase 1's objective,
        bounds and starts; identification; leave-one-problem-out (LOPO); the per-rho-band
        identification gate of section 1.7.  Writes graph/graph-mag-constants.json.
"""
import argparse
import collections
import csv
import hashlib
import json
import math
import os
import re
import statistics as st
import subprocess
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_eval as ge  # noqa: E402

PT = gc.PT
RAW = os.path.expanduser("~/pt-data/graph-mag/raw")        # --phase probe files (driver v1)
RAW2 = os.path.expanduser("~/pt-data/graph-mag/raw2")      # --phase time files (driver v2)
DRIVER_TAG = "graph_mag_id.sh/2"
SET = os.path.join(PT, "data", "graph_mag_idset_gfx1201.csv")
PROBE_CSV = os.path.join(PT, "data", "graph_mag_probe_gfx1201.csv")
CELLS_CSV = os.path.join(PT, "data", "graph_mag_id_cells_gfx1201.csv")
FROZEN = os.path.join(PT, "graph", "edits", "graph-mag-id-frozen.json")
BLIND = os.path.join(PT, "graph", "eval", "graph-mag-id-blind.json")
CONST_OUT = os.path.join(PT, "graph", "graph-mag-constants.json")
EDIT = "add_node(USO,mode=1)"
CAMP3 = ("kappa_camp", "rho0", "I0")
ROUNDS = 15
NULL_MAX = 1.0            # % : per-process |median nul_r| and |median pol_r| retention bound
HOST_BOUND = 0.9          # median host-us / gpu-us per launch must stay below this
GATE_MIN_PROBLEMS = 6     # a rho band needs this many ID problems to be identified (1.7)

HDR = re.compile(r"^# cell=(\S+) shape=(\S+) M=(\d+) N=(\d+) K=(\d+) a=(\S+) b=(\S+) d=(\S+) "
                 r"phase=(\S+) rep=(\d+) rounds=(\d+)")
HEUR = re.compile(r"^HEUR off=(-?\d+) on=(-?\d+) same=(\d)")
PIN = re.compile(r"^PIN idx=(\d+) ws=(\d+) name=(\S+)")
SUPP = re.compile(r"^SUPPORTED off=(-?\d+) on=(-?\d+) pol=(-?\d+) nul=(-?\d+)")
TRIPLE = re.compile(r"StaggerUMapping: (\d+), StaggerU: (\d+), StaggerUStrideShift: (\d+)")
WGM = re.compile(r"^WGM: (-?\d+)")
OCC = re.compile(r"^OCCUPANCY: (\d+)")
IARG = re.compile(r"internalArgs: (?:[0-9a-fA-F]{2} ){4}\((\d+)\)")
GRID = re.compile(r"x g\((\d+), (\d+), (\d+)\)")
MT = re.compile(r"_MT(\d+)x(\d+)x(\d+)_")
PGR = re.compile(r"_PGR(\d+)_")
BLK = re.compile(r"^BLK (\d+) (\d+) (OFF|ON|POL|NUL) ([0-9.eE+-]+) ([0-9.eE+-]+)$")
# driver v2 frame (bench/gfx1201/graph_mag_id.sh header comment; codex-review-3 R4)
HDR2 = re.compile(r"^# cell=(\S+) shape=(\S+) M=(\d+) N=(\d+) K=(\d+) a=(\S+) b=(\S+) d=(\S+) "
                  r"phase=(\S+) rep=(\d+) rounds=(\d+) driver=(\S+) ts=(\S+)$")
PROV = re.compile(r"^PROV harness=([0-9a-f]{16}) hipblaslt=([0-9a-f]{16}) tlhost=([0-9a-f]{16}) "
                  r"devlib=([0-9a-f]{16})$")
BUSY_OK = re.compile(r"^BUSY none waited_s=(\d+)$")
HEUR2 = re.compile(r"^HEUR off=(\d+) on=(\d+) same=([01])$")
POLICY = re.compile(r"^POLICY mt_n_min=1073741824 N=(\d+) pol=0$")
SUPP2 = re.compile(r"^SUPPORTED off=0 on=0 pol=0 nul=0$")
PIN2 = re.compile(r"^PIN idx=(\d+) ws=(\d+) name=(\S+)$")
VALID2 = re.compile(r"^VALID uso=([01]) maxerr_rel=(\S+) pass=([01])$")
CAL = re.compile(r"^CAL iters=(\d+) est_us=([0-9.]+)$")
LEAK = re.compile(r"^Warning: Resource leak detected by SharedSignalPool, \d+ Signals leaked\.$")
ORDER = ("OFF", "ON", "POL", "NUL", "NUL", "POL", "ON", "OFF")
# the per-process probe must reproduce the frozen probe row on every field the prediction used
BIND_FIELDS = ("pin", "kernel", "MT0", "MT1", "DU", "PGR", "su_OFF", "shift_OFF", "map_OFF",
               "su_ON", "shift_ON", "map_ON", "wgm", "occupancy", "gsu", "iarg_low16_OFF", "grid",
               "args_only_stagger_differs")


class Refused(Exception):
    pass


def check_header2(line, want, phase, rep):
    """A driver-v2 header must equal the predeclared cell and this invocation's arguments."""
    m = HDR2.match(line)
    if not m:
        raise Refused(f"not a {DRIVER_TAG} header")
    got = (m[1], m[2], int(m[3]), int(m[4]), int(m[5]), m[6], m[7], m[8], m[9], int(m[10]),
           int(m[11]), m[12])
    exp = (want["cell_id"], want["shape"], int(want["M"]), int(want["N"]), int(want["K"]),
           want["a_type"], want["b_type"], want["d_type"], phase, rep, ROUNDS, DRIVER_TAG)
    if got != exp:
        raise Refused(f"header {got} differs from the predeclared {exp}")


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def git_head():
    return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                          cwd=PT, check=True).stdout.strip()


def id_set():
    rows = list(csv.DictReader(open(SET)))
    ids = [r["cell_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise Refused("duplicate cell ids in the ID set")
    return {r["cell_id"]: r for r in rows}


# ---------------------------------------------------------------------------
# probe
# ---------------------------------------------------------------------------
PROBE_COLS = ["cell_id", "complete", "why", "heur_off", "heur_on", "pin", "kernel", "MT0", "MT1",
              "DU", "PGR", "su_OFF", "shift_OFF", "map_OFF", "su_ON", "shift_ON", "map_ON",
              "wgm", "occupancy", "gsu", "iarg_low16_OFF", "grid", "args_only_stagger_differs"]


def parse_probe(path, want, rep=None, prov=None):
    """rep None: a --phase probe file (driver v1, the frozen configuration).  rep 0/1: the
    configuration probe run in the same lock hold just before timing process `rep` (driver v2);
    it must carry the timed process's PROV line and end in EXIT 0."""
    txt = open(path).read().splitlines()
    if not txt:
        raise Refused("empty")
    if rep is None:
        m = HDR.match(txt[0])
        if not m or m[9] != "probe":
            raise Refused("bad header")
        if (m[1], int(m[3]), int(m[4]), int(m[5]), m[6], m[7], m[8]) != (
                want["cell_id"], int(want["M"]), int(want["N"]), int(want["K"]), want["a_type"],
                want["b_type"], want["d_type"]):
            raise Refused("header does not match the predeclared cell")
    else:
        check_header2(txt[0], want, "time", rep)
        if len(txt) < 3 or txt[1] != prov:
            raise Refused("probe PROV line differs from the timed process")
        if txt[-1] != "EXIT 0":
            raise Refused(f"probe exit: {txt[-1][:40]!r}")
        txt = txt[:-1]
    d = {"cell_id": want["cell_id"]}
    blocks = {"OFF": [], "ON": []}
    cur, valid, supp = None, [], None
    for line in txt:
        if line.startswith("ABORT"):
            raise Refused(line.strip())
        h = HEUR.match(line)
        if h:
            d["heur_off"], d["heur_on"] = int(h[1]), int(h[2])
        p = PIN.match(line)
        if p:
            d["pin"], d["kernel"] = int(p[1]), p[3]
        s = SUPP.match(line)
        if s:
            supp = tuple(int(x) for x in s.groups())
        if line.startswith("VALID"):
            valid.append("pass=1" in line)
        if line == "PROBE_OFF":
            cur = "OFF"
        elif line == "PROBE_ON":
            cur = "ON"
        elif line == "DONE":
            cur = None
        elif cur and not line.startswith("Warning"):
            blocks[cur].append(re.sub(r"0x[0-9a-f]{8,}", "PTR", line))
    if txt[-1].strip() != "DONE":
        raise Refused("not DONE")
    if supp != (0, 0, 0, 0):
        raise Refused(f"SUPPORTED {supp}")
    if len(valid) != 2 or not all(valid):
        raise Refused(f"validation {valid}")
    if "pin" not in d or d.get("heur_off") != d["pin"]:
        raise Refused("pinned index is not the OFF heuristic pick")
    for arm in ("OFF", "ON"):
        if not blocks[arm]:
            raise Refused(f"no {arm} argument dump")
        for line in blocks[arm]:
            t = TRIPLE.search(line)
            if t:
                d[f"map_{arm}"], d[f"su_{arm}"], d[f"shift_{arm}"] = (int(x) for x in t.groups())
            w = WGM.match(line)
            if w:
                d.setdefault("wgm_" + arm, int(w[1]))
            o = OCC.match(line)
            if o:
                d.setdefault("occ_" + arm, int(o[1]))
            ia = IARG.search(line)
            if ia:
                d[f"iarg_low16_{arm}"] = int(ia[1]) & 0xFFFF
            g = GRID.search(line)
            if g:
                d[f"grid_{arm}"] = int(g[1]) * int(g[2]) * int(g[3])
    for f in ("map_OFF", "su_OFF", "shift_OFF", "map_ON", "su_ON", "shift_ON", "wgm_OFF",
              "occ_OFF", "iarg_low16_OFF", "iarg_low16_ON", "grid_OFF"):
        if f not in d:
            raise Refused(f"missing {f} in the argument dump")
    if (d["su_ON"], d["shift_ON"], d["map_ON"]) != (0, 0, 0):
        raise Refused("USO=1 did not clear the stagger triple")

    def strip(bl):
        return [x for x in bl if "StaggerU" not in x and "internalArgs:" not in x]
    d["args_only_stagger_differs"] = int(strip(blocks["OFF"]) == strip(blocks["ON"]) and
                                         d["iarg_low16_OFF"] == d["iarg_low16_ON"])
    if not d["args_only_stagger_differs"]:
        raise Refused("OFF and ON launches differ beyond the stagger")
    mt, pg = MT.search(d["kernel"]), PGR.search(d["kernel"])
    if not mt:
        raise Refused("no MT token in the kernel name")
    d["MT0"], d["MT1"], d["DU"] = (int(x) for x in mt.groups())
    d["PGR"] = int(pg[1]) if pg else ""
    d["wgm"], d["occupancy"] = d["wgm_OFF"], d["occ_OFF"]
    d["gsu"] = d["iarg_low16_OFF"] & 0xFF
    d["grid"] = d["grid_OFF"]
    return d


def cmd_probe(a):
    cells = id_set()
    out = []
    for cid, want in cells.items():
        path = os.path.join(a.raw, f"probe_{cid}.txt")
        row = {"cell_id": cid}
        try:
            if not os.path.exists(path):
                raise Refused("no probe file")
            row.update(parse_probe(path, want))
            row["complete"], row["why"] = 1, ""
        except Refused as ex:
            row["complete"], row["why"] = 0, str(ex)
        out.append(row)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=PROBE_COLS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in out:
            w.writerow(r)
    bad = [(r["cell_id"], r["why"]) for r in out if not r["complete"]]
    print(f"wrote {a.out}: {len(out) - len(bad)}/{len(out)} complete")
    for b in bad:
        print("  refused:", *b)
    print("kernels:", dict(collections.Counter(
        f"MT{r['MT0']}x{r['MT1']}x{r['DU']}" for r in out if r["complete"]).most_common()))
    print("gsu:", dict(collections.Counter(r.get("gsu") for r in out if r["complete"])),
          "occupancy:", dict(collections.Counter(r.get("occupancy") for r in out
                                                 if r["complete"])),
          "wgm:", dict(collections.Counter(r.get("wgm") for r in out if r["complete"])))
    return 0


# ---------------------------------------------------------------------------
# cells -> graph inputs
# ---------------------------------------------------------------------------
def load_probe(path=PROBE_CSV):
    out = {}
    for r in csv.DictReader(open(path)):
        if r["complete"] == "1":
            out[r["cell_id"]] = r
    return out


def graph_cell(setrow, pr, window="primary"):
    """The incumbent configuration of an ID cell as a graph_core cell (section 1.4)."""
    c = {"arch": "gfx1201", "dtype": setrow["dtype"], "transA": "T", "transB": "N",
         "layoutA": "natural", "M": int(setrow["M"]), "N": int(setrow["N"]),
         "K": int(setrow["K"]), "batch": int(setrow["batch"]), "MT0": int(pr["MT0"]),
         "MT1": int(pr["MT1"]), "DU": int(pr["DU"]), "SU": int(pr["su_OFF"]),
         "shift": int(pr["shift_OFF"]), "mapping": int(pr["map_OFF"]),
         "bpe_d": int(setrow["bpe_d"])}
    if setrow.get("dtypeB"):
        c["dtypeB"] = setrow["dtypeB"]
    if pr.get("PGR") not in (None, ""):
        c["PGR"] = int(pr["PGR"])
    if window == "probe":
        c["WGM"] = int(pr["wgm"])
        c["resident_wg"] = 32 * int(pr["occupancy"])     # RDNA CUOccupancy is per WGP (2 CUs)
        if int(pr["gsu"]) > 1:
            c["GSU"] = int(pr["gsu"])
            c["GSUC"] = (int(pr["iarg_low16_OFF"]) >> 15) & 1
    elif window != "primary":
        raise ValueError(window)
    return c


def edit_pair(cell):
    base, _, _ = gc.apply_edit(cell, [])
    ed, _, _ = gc.apply_edit(base, gc.parse_edit(EDIT))
    return base, ed


def predict_cell(base, ed, k, sb=None, se=None):
    cb, _ = gc.log_cost(base, k, None, sb)
    ce, _ = gc.log_cost(ed, k, None, se)
    return sum(ce.values()) - sum(cb.values())


def state_brief(st_):
    return {f: st_[f] for f in ("SU_eff", "S_stagger", "S", "D_g", "D_g_B", "reuse_excess",
                                "n_resident", "iters_per_wg")} | {"rho": round(st_["rho"], 4)}


def cmd_freeze(a):
    if os.path.exists(CELLS_CSV) or any(n.startswith("time_") for n in os.listdir(RAW)):
        # the freeze must precede the timing phase (section 1.5)
        timing = [n for n in os.listdir(RAW) if n.startswith("time_")]
        if timing or os.path.exists(CELLS_CSV):
            raise Refused(f"timing data already exist ({len(timing)} raw files): the freeze "
                          f"must come first")
    cells, probe = id_set(), load_probe()
    k_cal = gc.load_constants(gc.CONSTANTS_PATH)
    k_pri = gc.load_constants(None)
    rec = {"schema": "polymorphic-tensile/graph-mag-frozen/1", "session": "graph-mag",
           "edit": EDIT, "model_commit": git_head(),
           "inputs": {"id_set": {"path": os.path.relpath(SET, PT), "sha256": sha256(SET)},
                      "probe": {"path": os.path.relpath(PROBE_CSV, PT),
                                "sha256": sha256(PROBE_CSV)},
                      "constants_v2": {"path": os.path.relpath(gc.CONSTANTS_PATH, PT),
                                       "sha256": sha256(gc.CONSTANTS_PATH)},
                      "graph_core": {"path": "tools/graph_core.py",
                                     "sha256": sha256(os.path.join(HERE, "graph_core.py"))}},
           "constants": {"phase1_calibrated": {n: k_cal[n] for n in sorted(k_cal)},
                         "priors": {n: k_pri[n] for n in sorted(k_pri)}},
           "note": "frozen before the timing phase (notes/graph-mag.md 1.5); camping prices do "
                   "not read a base time, so anchored = structure",
           "cells": []}
    for cid, sr in cells.items():
        if cid not in probe:
            rec["cells"].append({"cell_id": cid, "priced": False, "why": "probe incomplete"})
            continue
        one = {"cell_id": cid, "priced": True, "rho_band": sr["rho_band"],
               "token_band": sr["token_band"], "k_band": sr["k_band"], "pred_pct": {},
               "state": {}}
        for win in ("primary", "probe"):
            base, ed = edit_pair(graph_cell(sr, probe[cid], win))
            sb, se = gc.mechanism_state(base), gc.mechanism_state(ed)
            one["state"][win] = {"base": state_brief(sb), "edited": state_brief(se)}
            for kn, k in (("phase1_calibrated", k_cal), ("priors", k_pri)):
                p = predict_cell(base, ed, k, sb, se)
                one["pred_pct"][f"{kn}/{win}"] = round(100 * math.expm1(p), 6)
        rec["cells"].append(one)
    with open(a.out, "w") as fh:
        json.dump(rec, fh, indent=1)
        fh.write("\n")
    n = sum(c["priced"] for c in rec["cells"])
    print(f"wrote {a.out}: {n} priced cells of {len(rec['cells'])}; model {rec['model_commit'][:11]}")
    print(f"sha256 {sha256(a.out)}")
    return 0


# ---------------------------------------------------------------------------
# cells: timing -> per-cell delta, floor, retention
# ---------------------------------------------------------------------------
CELL_COLS = ["cell_id", "M", "N", "K", "dtype", "rho_band", "token_band", "k_band", "retained",
             "why", "pin", "delta_pct", "d0_pct", "d1_pct", "floor_pct", "nul_med_pct",
             "nul0_pct", "nul1_pct", "pol0_pct", "pol1_pct", "off_us", "host_ratio",
             "rounds0", "rounds1", "prov"]


def parse_time(path, want, rep, probe_row):
    """One driver-v2 timing process.  The whole file must be exactly the frame the driver and
    harness write (header, BUSY none, PROV, HEUR, POLICY, SUPPORTED, PIN, VALID x2, CAL,
    rounds x 8 BLK in ABBA order, DONE, EXIT 0); stderr may hold only the HIP runtime's
    signal-pool leak warning; the probe run in the same lock hold must reproduce the frozen
    probe row on every BIND_FIELDS field.  Anything else is refused, never repaired."""
    txt = open(path).read().splitlines()
    if len(txt) < 3:
        raise Refused("truncated")
    check_header2(txt[0], want, "time", rep)
    if txt[-1] != "EXIT 0":
        raise Refused(f"harness exit: {txt[-1][:40]!r}")
    if txt[-2] != "DONE":
        raise Refused("not DONE")
    body, i = txt[1:-2], 0

    def take(rx, what):
        nonlocal i
        if i >= len(body):
            raise Refused(f"frame ends before {what}")
        mm = rx.match(body[i])
        if not mm:
            raise Refused(f"frame: expected {what}, got {body[i][:60]!r}")
        i += 1
        return mm
    take(BUSY_OK, "BUSY none")
    prov = take(PROV, "PROV")[0]
    heur = take(HEUR2, "HEUR")
    pol = take(POLICY, "POLICY")
    take(SUPP2, "SUPPORTED all 0")
    pin = take(PIN2, "PIN")
    v = [take(VALID2, "VALID"), take(VALID2, "VALID")]
    take(CAL, "CAL")
    if int(pol[1]) != int(want["N"]):
        raise Refused("POLICY N differs from the cell")
    if [(x[1], x[3]) for x in v] != [("0", "1"), ("1", "1")]:
        raise Refused("validation (need uso=0 pass=1 then uso=1 pass=1)")
    if int(heur[1]) != int(pin[1]):
        raise Refused("pinned index is not the OFF heuristic pick")
    blk = collections.defaultdict(dict)
    host = []
    for r in range(ROUNDS):
        for p in range(8):
            b = take(BLK, f"BLK {r} {p}")
            if (int(b[1]), int(b[2]), b[3]) != (r, p, ORDER[p]):
                raise Refused(f"block order: got {b[0][:30]!r}, expected BLK {r} {p} {ORDER[p]}")
            us, hus = float(b[4]), float(b[5])
            if not (us > 0 and math.isfinite(us) and hus >= 0 and math.isfinite(hus)):
                raise Refused("non-positive or non-finite block time")
            blk[r].setdefault(ORDER[p], []).append(us)
            host.append(hus / us)
    if i != len(body):
        raise Refused(f"unexpected line after the last block: {body[i][:60]!r}")
    err = path + ".err"
    if not os.path.exists(err):
        raise Refused("no stderr capture")
    bad = [x for x in open(err).read().splitlines() if not LEAK.match(x)]
    if bad:
        raise Refused(f"stderr: {bad[0][:60]!r}")
    pf = path[:-len(".txt")] + ".probe.txt"
    if not os.path.exists(pf):
        raise Refused("no per-process probe")
    pr = parse_probe(pf, want, rep=rep, prov=prov)
    if (int(pin[1]), pin[3]) != (pr["pin"], pr["kernel"]):
        raise Refused("probe binding: kernel/index of the timed process differs from its probe")
    diff = [f for f in BIND_FIELDS if str(pr.get(f, "")) != str(probe_row.get(f, ""))]
    if diff:
        f = diff[0]
        raise Refused(f"probe binding: {f} {pr.get(f)!r} != frozen {probe_row.get(f)!r}"
                      f" ({len(diff)} field(s))")
    on, nul, pol, off = [], [], [], []
    for r in range(ROUNDS):
        t = {a: st.mean(v) for a, v in blk[r].items()}
        on.append(t["ON"] / t["OFF"] - 1)
        nul.append(t["NUL"] / t["OFF"] - 1)
        pol.append(t["POL"] / t["OFF"] - 1)
        off.append(t["OFF"])
    return {"d": 100 * st.median(on), "nul": 100 * st.median(nul), "pol": 100 * st.median(pol),
            "absnul": [100 * abs(x) for x in nul], "off_us": st.median(off),
            "host": st.median(host), "rounds": len(blk), "pin": int(pin[1]), "prov": prov}


def cmd_cells(a):
    import graph_mag_design as gd
    cells, probe, amend = id_set(), load_probe(), gd.amendments()
    out = []
    for cid, sr in cells.items():
        row = {f: sr[f] for f in ("cell_id", "M", "N", "K", "dtype", "rho_band", "token_band",
                                  "k_band")}
        try:
            if cid in amend:                    # removed before any timing file was parsed
                raise Refused(f"amendment {amend[cid][0]}: {amend[cid][1]}")
            if cid not in probe:
                raise Refused("probe incomplete")
            reps = []
            for rep in (0, 1):
                path = os.path.join(a.raw, f"time_{cid}_rep{rep}.txt")
                if not os.path.exists(path):
                    raise Refused(f"rep {rep} missing")
                reps.append(parse_time(path, sr, rep, probe[cid]))
            if reps[0]["prov"] != reps[1]["prov"]:
                raise Refused("the two processes ran different binaries or libraries (PROV)")
            row["prov"] = reps[0]["prov"]
            for i, r in enumerate(reps):
                row[f"nul{i}_pct"] = round(r["nul"], 4)
                row[f"pol{i}_pct"] = round(r["pol"], 4)
                row[f"d{i}_pct"] = round(r["d"], 4)
                row[f"rounds{i}"] = r["rounds"]
            d0, d1 = reps[0]["d"], reps[1]["d"]
            row["pin"] = reps[0]["pin"]
            row["delta_pct"] = round((d0 + d1) / 2, 4)
            row["nul_med_pct"] = round(st.median(reps[0]["absnul"] + reps[1]["absnul"]), 4)
            row["floor_pct"] = round(max(row["nul_med_pct"], abs(d0 - d1) / math.sqrt(2)), 4)
            row["off_us"] = round(st.mean([r["off_us"] for r in reps]), 3)
            row["host_ratio"] = round(max(r["host"] for r in reps), 3)
            why = []
            for i, r in enumerate(reps):
                if abs(r["nul"]) > NULL_MAX:
                    why.append(f"rep{i} |median nul| {abs(r['nul']):.2f}% > {NULL_MAX}%")
                if abs(r["pol"]) > NULL_MAX:
                    why.append(f"rep{i} |median pol| {abs(r['pol']):.2f}% > {NULL_MAX}%")
                if r["host"] >= HOST_BOUND:
                    why.append(f"rep{i} host-bound ({r['host']:.2f})")
            if why:
                raise Refused("; ".join(why))
            row["retained"], row["why"] = 1, ""
        except Refused as ex:
            row["retained"], row["why"] = 0, str(ex)
        out.append(row)
    provs = collections.Counter(r["prov"] for r in out if r.get("prov"))
    if len(provs) > 1:
        raise Refused(f"cells were timed against {len(provs)} different builds: {dict(provs)}")
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CELL_COLS, lineterminator="\n")
        w.writeheader()
        for r in out:
            w.writerow(r)
    kept = [r for r in out if r["retained"]]
    print(f"wrote {a.out}: {len(kept)}/{len(out)} retained; {next(iter(provs), 'no PROV')}")
    for r in out:
        if not r["retained"]:
            print("  dropped:", r["cell_id"], r["why"])
    return 0


# ---------------------------------------------------------------------------
# measured rows as graph_core_eval-like objects
# ---------------------------------------------------------------------------
class IdRow:
    __slots__ = ("cid", "prob", "y", "noise", "floor", "ok", "band", "tband", "kband", "dtype",
                 "base", "ed", "sb", "se", "meas")


def load_rows(window="primary"):
    cells, probe = id_set(), load_probe()
    out = []
    for r in csv.DictReader(open(CELLS_CSV)):
        if r["retained"] != "1":
            continue
        cid = r["cell_id"]
        if cid not in probe or cid not in cells:
            raise Refused(f"{cid}: retained but not probe-complete")
        x = IdRow()
        x.cid, x.meas = cid, float(r["delta_pct"])
        x.prob = (r["M"], r["N"], r["K"])
        x.y = math.log1p(x.meas / 100)
        x.noise = float(r["floor_pct"]) / 100
        if not (math.isfinite(x.y) and math.isfinite(x.noise) and x.noise >= 0):
            raise Refused(f"{cid}: malformed delta or floor")
        x.floor, x.ok = True, True
        x.band, x.tband, x.kband, x.dtype = r["rho_band"], r["token_band"], r["k_band"], r["dtype"]
        x.base, x.ed = edit_pair(graph_cell(cells[cid], probe[cid], window))
        x.sb, x.se = gc.mechanism_state(x.base), gc.mechanism_state(x.ed)
        out.append(x)
    if not out:
        raise Refused("no retained cells")
    return out


def pred(x, k):
    return predict_cell(x.base, x.ed, k, x.sb, x.se)


def fit3(rows, k0=None):
    """Phase 1's fit (graph_core_eval.fit) restricted to kappa_camp, rho0 and I0; every other
    constant at its prior (the su_removal LOCO fold's values)."""
    k = dict(k0 or ge.untrained())
    s = np.array([math.sqrt(x.noise ** 2 + ge.TAU ** 2) for x in rows])
    y = np.array([x.y for x in rows])

    def unpack(v):
        kk = dict(k)
        for n, val in zip(CAMP3, v):
            kk[n] = math.exp(val) if n in ge.LOG_PARAMS else float(val)
        return kk

    def resid(v):
        kk = unpack(v)
        return (np.array([pred(x, kk) for x in rows]) - y) / s
    x0, lo, hi = [], [], []
    for n in CAMP3:
        b = ge.BOUNDS[n]
        if n in ge.LOG_PARAMS:
            x0.append(math.log(min(max(k[n], b[0] * 1.01), b[1] * 0.99)))
            lo.append(math.log(b[0]))
            hi.append(math.log(b[1]))
        else:
            x0.append(min(max(k[n], b[0] + 1e-6), b[1] - 1e-6))
            lo.append(b[0])
            hi.append(b[1])
    alt = [ge.ALT_START.get(n, v) for n, v in zip(CAMP3, x0)]
    best = None
    for start in (x0, alt):
        res = least_squares(resid, start, bounds=(lo, hi), loss="soft_l1", f_scale=1.0,
                            max_nfev=400)
        if best is None or res.cost < best.cost:
            best = res
    kk = unpack(best.x)
    at = {}
    for n in CAMP3:
        b = ge.BOUNDS[n]
        at[n] = ("lower" if kk[n] <= b[0] * (1.001 if n in ge.LOG_PARAMS else 1) + 1e-9 else
                 "upper" if kk[n] >= b[1] * (0.999 if n in ge.LOG_PARAMS else 1) - 1e-9 else "")
    return kk, float(best.cost), at


def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


def score(rows, preds):
    """Median |log|, Spearman, within one floor, sign on resolved rows; zero alongside."""
    m = np.array([x.meas for x in rows])
    p = np.array([100 * math.expm1(v) for v in preds])
    fl = np.array([100 * x.noise for x in rows])
    res = np.abs(m) > np.maximum(1.0, 3 * fl)
    out = {"n": len(rows), "problems": len({x.prob for x in rows}),
           "med_abs_log": float(np.median([mlog(a, b) for a, b in zip(p, m)])),
           "zero_med_abs_log": float(np.median([mlog(0.0, b) for b in m])),
           "within_one_floor": float(np.mean(np.abs(p - m) <= fl)),
           "zero_within_one_floor": float(np.mean(np.abs(m) <= fl)),
           "n_resolved": int(res.sum()),
           "sign_acc": (float(np.mean(np.sign(p[res]) == np.sign(m[res]))) if res.any()
                        else None),
           "median_signed_log_error": float(np.median(np.log((100 + p) / (100 + m))))}
    out["spearman"] = (float(spearmanr(p, m).correlation) if len(rows) >= 5 and np.std(p) > 0
                       and np.std(m) > 0 else None)
    return out


def by(rows, preds, key):
    g = collections.defaultdict(list)
    for x, p in zip(rows, preds):
        g[key(x)].append((x, p))
    return {k: score([x for x, _ in v], [p for _, p in v]) for k, v in sorted(g.items())}


def cmd_score_frozen(a):
    fz = json.load(open(FROZEN))
    by_id = {c["cell_id"]: c for c in fz["cells"] if c.get("priced")}
    out = {"frozen": {"path": os.path.relpath(FROZEN, PT), "sha256": sha256(FROZEN)},
           "cells": {"path": os.path.relpath(CELLS_CSV, PT), "sha256": sha256(CELLS_CSV)},
           "arms": {}}
    for win in ("primary", "probe"):
        rows = load_rows(win)
        miss = [x.cid for x in rows if x.cid not in by_id]
        if miss:
            raise Refused(f"retained cells without a frozen prediction: {miss}")
        for kn in ("phase1_calibrated", "priors"):
            arm = f"{kn}/{win}"
            preds = [math.log1p(by_id[x.cid]["pred_pct"][arm] / 100) for x in rows]
            out["arms"][arm] = {"all": score(rows, preds),
                                "rho_band": by(rows, preds, lambda x: x.band),
                                "token_band": by(rows, preds, lambda x: x.tband),
                                "dtype": by(rows, preds, lambda x: x.dtype)}
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    for arm, v in out["arms"].items():
        s = v["all"]
        print(f"{arm:28s} n={s['n']} rho={s['spearman'] and round(s['spearman'], 3)} "
              f"|log| {s['med_abs_log']:.4f} vs zero {s['zero_med_abs_log']:.4f} "
              f"floor {s['within_one_floor']:.2f} vs {s['zero_within_one_floor']:.2f} "
              f"sign {s['sign_acc']}")
    return 0


# ---------------------------------------------------------------------------
# fit
# ---------------------------------------------------------------------------
def lopo(rows):
    preds = {}
    for prob in sorted({x.prob for x in rows}):
        tr = [x for x in rows if x.prob != prob]
        k, _, _ = fit3(tr)
        for x in rows:
            if x.prob == prob:
                preds[x.cid] = pred(x, k)
    return [preds[x.cid] for x in rows]


def identification3(rows, k):
    base = [pred(x, k) for x in rows]
    out = {}
    for n in CAMP3:
        v = k[n]
        h = 1e-3 * abs(v) if abs(v) > 1e-6 else 1e-4
        kp = dict(k, **{n: v + h})
        hit = [x for x, b in zip(rows, base) if abs(pred(x, kp) - b) > 1e-7]
        out[n] = {"rows": len(hit), "problems": len({x.prob for x in hit}),
                  "weakly_identified": len({x.prob for x in hit}) < 3}
    return out


def cmd_fit(a):
    res = {"schema": "polymorphic-tensile/graph-mag-constants/1", "model_commit": git_head(),
           "cells": {"path": os.path.relpath(CELLS_CSV, PT), "sha256": sha256(CELLS_CSV)},
           "probe": {"path": os.path.relpath(PROBE_CSV, PT), "sha256": sha256(PROBE_CSV)},
           "fitted": list(CAMP3), "others": "priors (graph_core.PRIOR_CONSTANTS), as the "
           "phase-1 su_removal LOCO fold", "windows": {}}
    for win in ("primary", "probe"):
        rows = load_rows(win)
        k, cost, at = fit3(rows)
        p_fit = [pred(x, k) for x in rows]
        p_lopo = lopo(rows)
        gate = {}
        for b in ("memory", "transition", "compute"):
            sel = [i for i, x in enumerate(rows) if x.band == b]
            probs = {rows[i].prob for i in sel}
            if not sel:
                gate[b] = {"identified": False, "n": 0, "problems": 0, "why": "no ID rows"}
                continue
            g_err = float(np.median([mlog(100 * math.expm1(p_lopo[i]), rows[i].meas)
                                     for i in sel]))
            z_err = float(np.median([mlog(0.0, rows[i].meas) for i in sel]))
            ok = len(probs) >= GATE_MIN_PROBLEMS and g_err < z_err
            gate[b] = {"identified": ok, "n": len(sel), "problems": len(probs),
                       "lopo_med_abs_log": round(g_err, 6), "zero_med_abs_log": round(z_err, 6)}
        res["windows"][win] = {
            "constants": {n: k[n] for n in CAMP3}, "at_bound": at, "cost": cost,
            "n_rows": len(rows), "n_problems": len({x.prob for x in rows}),
            "identification": identification3(rows, k),
            "in_sample": score(rows, p_fit), "lopo": score(rows, p_lopo),
            "lopo_rho_band": by(rows, p_lopo, lambda x: x.band),
            "lopo_token_band": by(rows, p_lopo, lambda x: x.tband),
            "lopo_dtype": by(rows, p_lopo, lambda x: x.dtype),
            "gate": gate,
            "rows": [{"cell_id": x.cid, "meas_pct": x.meas, "floor_pct": round(100 * x.noise, 4),
                      "fit_pct": round(100 * math.expm1(pf), 4),
                      "lopo_pct": round(100 * math.expm1(pl), 4)}
                     for x, pf, pl in zip(rows, p_fit, p_lopo)]}
        w = res["windows"][win]
        print(f"[{win}] n={w['n_rows']} problems={w['n_problems']} "
              f"{ {n: round(v, 4) for n, v in w['constants'].items()} } at_bound={at}")
        print(f"   in-sample |log| {w['in_sample']['med_abs_log']:.4f}  LOPO |log| "
              f"{w['lopo']['med_abs_log']:.4f}  zero {w['lopo']['zero_med_abs_log']:.4f}  "
              f"LOPO rho {w['lopo']['spearman']}")
        for b, g in gate.items():
            print(f"   gate {b:<10} {g}")
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    print(f"wrote {a.out} sha256 {sha256(a.out)}")
    return 0


# ---------------------------------------------------------------------------
# selftest: the v2 frame parser refuses every malformed record (synthetic data only)
# ---------------------------------------------------------------------------
def cmd_selftest(a):
    """Builds one synthetic, well-formed driver-v2 record from a frozen probe file (no timing
    data is read: block times are made up), checks that it parses, then checks that each
    single corruption is refused.  Runs in a temporary directory."""
    import shutil
    import tempfile
    cells, probe = id_set(), load_probe()
    cid = sorted(probe)[0]
    want, prow = cells[cid], probe[cid]
    src = os.path.join(RAW, f"probe_{cid}.txt")
    plines = open(src).read().splitlines()
    hdr = (f"# cell={cid} shape={want['shape']} M={want['M']} N={want['N']} K={want['K']} "
           f"a={want['a_type']} b={want['b_type']} d={want['d_type']} phase=time rep=0 "
           f"rounds={ROUNDS} driver={DRIVER_TAG} ts=2026-12-16T00:00:00-08:00")
    prov = "PROV harness=0123456789abcdef hipblaslt=0123456789abcdef tlhost=0123456789abcdef " \
           "devlib=0123456789abcdef"
    probe_txt = [hdr, prov] + plines[1:] + ["EXIT 0"]
    time_txt = [hdr, "BUSY none waited_s=0", prov,
                f"HEUR off={prow['pin']} on={prow['pin']} same=1",
                f"POLICY mt_n_min=1073741824 N={want['N']} pol=0",
                "SUPPORTED off=0 on=0 pol=0 nul=0",
                f"PIN idx={prow['pin']} ws=0 name={prow['kernel']}",
                "VALID uso=0 maxerr_rel=1.0e-05 pass=1", "VALID uso=1 maxerr_rel=1.0e-05 pass=1",
                "CAL iters=100 est_us=10.000"]
    synth = {"OFF": 10.0, "ON": 10.5, "POL": 10.0, "NUL": 10.0}
    for r in range(ROUNDS):
        for p in range(8):
            time_txt.append(f"BLK {r} {p} {ORDER[p]} {synth[ORDER[p]]:.4f} 1.0000")
    time_txt += ["DONE", "EXIT 0"]
    err_txt = ["Warning: Resource leak detected by SharedSignalPool, 103 Signals leaked."]

    def mut(lines, i, new):
        out = list(lines)
        if new is None:
            del out[i]
        else:
            out[i] = new
        return out
    blk0 = next(i for i, x in enumerate(time_txt) if x.startswith("BLK "))
    off_i, on_i = probe_txt.index("PROBE_OFF"), probe_txt.index("PROBE_ON")
    wgm_i = next(i for i, x in enumerate(probe_txt) if i > off_i and x.startswith("WGM: "))
    wgm_j = next(i for i, x in enumerate(probe_txt) if i > on_i and x.startswith("WGM: "))
    cases = [
        ("well-formed", {}, None),
        ("no EXIT line", {"t": time_txt[:-1]}, "harness exit"),
        ("EXIT 1", {"t": mut(time_txt, -1, "EXIT 1")}, "harness exit"),
        ("busy refusal", {"t": mut(time_txt, 1, "BUSY refused waited_s=900 procs=1 x;")},
         "expected BUSY none"),
        ("no PROV", {"t": mut(time_txt, 2, None)}, "expected PROV"),
        ("rounds 14 header", {"t": mut(time_txt, 0, hdr.replace("rounds=15", "rounds=14"))},
         "differs from the predeclared"),
        ("driver v1 header", {"t": mut(time_txt, 0, hdr.replace(f" driver={DRIVER_TAG}", ""))},
         "header"),
        ("rep mismatch", {"t": mut(time_txt, 0, hdr.replace("rep=0", "rep=1"))},
         "differs from the predeclared"),
        ("validation fail", {"t": mut(time_txt, 8, "VALID uso=1 maxerr_rel=1 pass=0")},
         "validation"),
        ("pin not heuristic", {"t": mut(time_txt, 3, "HEUR off=1 on=1 same=1")},
         "OFF heuristic pick"),
        ("unsupported arm", {"t": mut(time_txt, 5, "SUPPORTED off=0 on=1 pol=0 nul=0")},
         "SUPPORTED"),
        ("blocks swapped", {"t": mut(mut(time_txt, blk0, time_txt[blk0 + 1]), blk0 + 1,
                                     time_txt[blk0])}, "block order"),
        ("block missing", {"t": mut(time_txt, blk0 + 5, None)}, "block order"),
        ("duplicate block", {"t": time_txt[:blk0 + 1] + time_txt[blk0:]}, "block order"),
        ("trailing line", {"t": time_txt[:-2] + ["BLK 15 0 OFF 1.0 1.0"] + time_txt[-2:]},
         "unexpected line"),
        ("nan block", {"t": mut(time_txt, blk0, "BLK 0 0 OFF nan 1.0000")}, "BLK 0 0"),
        ("stderr junk", {"e": err_txt + ["hipErrorIllegalAddress"]}, "stderr"),
        ("no stderr capture", {"e": None}, "no stderr capture"),
        ("no probe", {"p": None}, "no per-process probe"),
        ("probe PROV differs", {"p": mut(probe_txt, 1, prov.replace("0123", "fedc", 1))},
         "PROV line differs"),
        ("probe exit 1", {"p": mut(probe_txt, -1, "EXIT 1")}, "probe exit"),
        ("probe OFF/ON differ", {"p": mut(probe_txt, wgm_i, "WGM: 77")}, "beyond the stagger"),
        ("probe WGM differs", {"p": mut(mut(probe_txt, wgm_i, "WGM: 77"), wgm_j, "WGM: 77")},
         "probe binding: wgm"),
        ("kernel differs", {"t": mut(time_txt, 6, f"PIN idx={prow['pin']} ws=0 name=Cijk_X")},
         "probe binding: kernel"),
        ("index differs", {"t": mut(mut(time_txt, 6, f"PIN idx=1 ws=0 name={prow['kernel']}"),
                                    3, "HEUR off=1 on=1 same=1")}, "probe binding: kernel"),
    ]
    tmp = tempfile.mkdtemp(prefix="graph_mag_selftest_")
    bad = 0
    try:
        for name, over, expect in cases:
            path = os.path.join(tmp, f"time_{cid}_rep0.txt")
            for f in (path, path + ".err", path[:-4] + ".probe.txt"):
                if os.path.exists(f):
                    os.remove(f)
            for key, f in (("t", path), ("e", path + ".err"), ("p", path[:-4] + ".probe.txt")):
                body = over.get(key, {"t": time_txt, "e": err_txt, "p": probe_txt}[key])
                if body is not None:
                    open(f, "w").write("\n".join(body) + "\n")
            try:
                r = parse_time(path, want, 0, prow)
                got = None if abs(r["d"] - 5.0) < 1e-9 else f"wrong delta {r['d']}"
            except Refused as ex:
                got = str(ex)
            ok = (got is None) if expect is None else (got is not None and expect in got)
            bad += not ok
            print(f"  {'ok ' if ok else 'BAD'} {name}: {got or 'parsed (delta 5.000%)'}")
    finally:
        shutil.rmtree(tmp)
    print("selftest:", "all checks passed" if not bad else f"{bad} FAILED")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--raw", default=RAW)
    p.add_argument("--out", default=PROBE_CSV)
    f = sub.add_parser("freeze")
    f.add_argument("--out", default=FROZEN)
    c = sub.add_parser("cells")
    c.add_argument("--raw", default=RAW2)
    c.add_argument("--out", default=CELLS_CSV)
    s = sub.add_parser("score-frozen")
    s.add_argument("--out", default=BLIND)
    sub.add_parser("selftest")
    t = sub.add_parser("fit")
    t.add_argument("--out", default=CONST_OUT)
    a = ap.parse_args()
    try:
        return {"probe": cmd_probe, "freeze": cmd_freeze, "cells": cmd_cells,
                "score-frozen": cmd_score_frozen, "fit": cmd_fit,
                "selftest": cmd_selftest}[a.cmd](a)
    except Refused as ex:
        print(f"REFUSED: {ex}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
