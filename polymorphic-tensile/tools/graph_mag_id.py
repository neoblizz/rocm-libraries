#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_id.py probe        [--raw DIR] [--out data/graph_mag_probe_gfx1201.csv]
       graph_mag_id.py freeze       [--out graph/edits/graph-mag-id-frozen.json]
       graph_mag_id.py cells        [--raw DIR] [--out data/graph_mag_id_cells_gfx1201.csv]
       graph_mag_id.py score-frozen [--out graph/eval/graph-mag-id-blind.json]
       graph_mag_id.py fit          [--out graph/graph-mag-constants.json]
       graph_mag_id.py selftest     (fail-closed checks of the timing and ledger readers on
                                     temporary copies; synthetic damage only)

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
        ABBA blocks (section 1.3) into data/graph_mag_id_cells_gfx1201.csv.  Each process is
        read whole (parse_time: exact frame and printf grammar, per-process probe with four
        bound packets; codex-review-3 R6); the amendments must be the pinned, exact mechanical
        set (graph_mag_design.verified_amendments; R8).
score-frozen  join the frozen predictions to the measured cells and score them against zero
        (the blind test of the phase-1 model on new problems, section 1.5).
fit     ONLY kappa_camp, rho0 and I0 on the retained cells (section 1.6): phase 1's objective,
        bounds and starts; identification; leave-one-problem-out (LOPO); the per-rho-band
        identification gate of section 1.7.  Writes graph/graph-mag-constants.json.
Every reader of the ID set, frozen probe, cells ledger and ID freeze checks the pinned sha256
first (IDSET_SHA, PROBE_SHA, CELLS_SHA, FROZEN_SHA); the ledger is then rechecked as a complete
set (check_cells_ledger; codex-review-3 R12/R13).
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
import struct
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
               "args_only_stagger_differs", "heur_off", "heur_on")

# ---- pinned inputs (codex-review-3 R12/R13): every reader checks these digests before use ----
IDSET_SHA = "db90561d74c93cafe3d6b7624a8f9c3eb639eca77ecf8d686605567ab37ef3ec"   # FROZEN id_set
PROBE_SHA = "5afe98bb640fe6cc5935a24f762e521641600b5f9b5c868d124fc9f40d99c423"   # FROZEN probe
CELLS_SHA = "cd8db31749c87407a27c22bada710b1365cd6c6a50a2fc3a80173305e05b5fde"   # 1cd187f13c2
FROZEN_SHA = "d6ae55fd911618444ca7abc812b4f2077fbebf5a857c8dc6f2f61d9f3abc6c2b"  # d2d1e99a1d7
N_RETAINED, N_RETAINED_PROBLEMS = 92, 67                     # the published ledger (R12)

# ---- driver-v2 per-process probe: one exact record, four bound packets (codex-review-3 R6) ----
# All 216 v2 probe files share this grammar: header and PROV (copied by the driver from the
# timing file, bench/gfx1201/graph_mag_id.sh cellrun), the device-library load notice, HEUR,
# POLICY, SUPPORTED, PIN, then the harness's four TENSILE_DB=0x40 launch packets
# (bench/gfx1201/uso_timing_harness.cpp:553-617): the validation OFF launch + VALID uso=0, the
# validation ON launch + VALID uso=1, PROBE_OFF + packet, PROBE_ON + packet; then the HIP
# runtime's signal-pool warning, DONE and EXIT 0.  Nothing else is admitted.
LCO_HSACO = re.compile(r"^loaded code object (/\S+/Tensile/library/gfx1201/)"
                       r"Kernels\.so-000-gfx1201\.hsaco$")
LCO_CO = re.compile(r"^loaded code object (/\S+/Tensile/library/gfx1201/)"
                    r"TensileLibrary_\S+_gfx1201\.co$")
OCC2 = re.compile(r"^OCCUPANCY: (\d+)$")
WGM2 = re.compile(r"^WGM: (\d+), WGMXCC: (\d+), WGMXCCCHUNK: (\d+), WGMXCCSPLITK: (\d+)$")
TRIPLE2 = re.compile(r"^StaggerUMapping: (\d+), StaggerU: (\d+), StaggerUStrideShift: (\d+)$")
PUREGEMM = "PureGemmArgBit: 0 (capability 0)"
KERNEL2 = re.compile(r"^Kernel (\S+)$")
GEOM2 = re.compile(r"^ l\((\d+), (\d+), (\d+)\) x g\((\d+), (\d+), (\d+)\) = "
                   r"\((\d+), (\d+), (\d+)\)$")
PKT = re.compile(r"^\[(\d+)\.\.(\d+)\] (\w+): ((?:[0-9a-f]{2} )+)\((\S+)\)$")
# validation, calibration and block grammar of the harness printfs (:591, :637, :656)
VALID3 = re.compile(r"^VALID uso=([01]) maxerr_rel=(\d\.\d{3}e[+-]\d{2,3}) pass=1$")
CAL2 = re.compile(r"^CAL iters=(\d+) est_us=(\d+\.\d{3})$")
BLK2 = re.compile(r"^BLK (\d+) (\d+) (OFF|ON|POL|NUL) (\d+\.\d{4}) (\d+\.\d{4})$")
# (name, bytes) of every argument field, in order; kernels without the ESM field omit it
PKT_FIELDS = (("gemm_count", 4), ("internalArgs", 4), ("internalArgs1", 4), ("numWorkGroups", 4),
              ("size_0", 4), ("size_1", 4), ("size_2", 4), ("size_3", 4), ("a", 8), ("b", 8),
              ("strideA1", 4), ("strideA2", 4), ("strideB1", 4), ("strideB2", 4), ("alpha", 4),
              ("beta", 4), ("d", 8), ("c", 8), ("strideD1", 4), ("strideD2", 4),
              ("strideC1", 4), ("strideC2", 4), ("ESMRuntimeSupported", 4), ("scaleA", 8),
              ("scaleB", 8), ("scaleC", 8), ("scaleD", 8), ("scaleAlphaVec", 8), ("bias", 8),
              ("bias_type", 4), ("strideBias", 4), ("activation_0", 4), ("activation_1", 4),
              ("activationType", 4), ("batchOffsetD", 8), ("batchOffsetC", 8),
              ("batchOffsetA", 8), ("batchOffsetB", 8))
PKT_LAYOUTS = (PKT_FIELDS, tuple(f for f in PKT_FIELDS if f[0] != "ESMRuntimeSupported"))
POINTERS = ("a", "b", "c", "d")
DERIVED_WORDS = ("internalArgs", "internalArgs1", "numWorkGroups")
ALPHA_BITS = 0x3A800000          # float32 2^-10 (uso_timing_harness.cpp:447); beta = 0


def stagger_half(mapping, su, shift):
    """internalArg0 bits 31:16 (projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:
    2150-2163, include/Tensile/ContractionSolution.hpp:904-905): StaggerU in 7:0, the stride
    shift in 12:8, the mapping in 15:13.  Bits 15:0 of the word hold GSU and the split flags
    (ContractionSolution.cpp:2144-2147) and do not depend on the stagger."""
    return (su & 0xFF) | ((shift << 8) & 0x1F00) | ((mapping & 0x7) << 13)


def maxerr_bound(d_type):
    """Largest maxerr_rel a passing harness validation can print: a sample passes iff
    err <= 1e-4*mag + 2*outEps*|ref| (+1e-30) with |ref| <= mag (uso_timing_harness.cpp:
    569-591), so max err/mag <= 1e-4 + 2*outEps; 5e-4 relative allowance for the %.3e print."""
    oe = {"f32": 2.0 ** -23, "f16": 2.0 ** -10}.get(d_type, 2.0 ** -7)
    return (1e-4 + 2 * oe) * (1 + 5e-4)


def cal_consistent(iters, est_us):
    """uso_timing_harness.cpp:634-636 with the default --block-ms 10 (the driver passes none):
    iters = clamp(ceil(10000 / max(est_us, 0.5)), 3, 5000); est_us is printed to 3 decimals."""
    def f(e):
        return max(3, min(math.ceil(10000.0 / max(e, 0.5)), 5000))
    return est_us > 0 and f(est_us + 0.0005) <= iters <= f(max(est_us - 0.0005, 0.0))


class Refused(Exception):
    pass


def pinned(path, want, what):
    """Refuse a pinned input whose sha256 is not the published one (no regenerated sidecar
    or rewritten ledger is trusted)."""
    if not os.path.exists(path):
        raise Refused(f"{what}: {os.path.basename(path)} missing")
    got = sha256(path)
    if got != want:
        raise Refused(f"{what}: {os.path.basename(path)} sha256 {got[:16]} is not the pinned "
                      f"{want[:16]}")


class Cursor:
    """Consumes one record line by line; every line must match the expected grammar."""

    def __init__(self, lines, what):
        self.L, self.i, self.what = lines, 0, what

    def take(self, rx, what):
        if self.i >= len(self.L):
            raise Refused(f"{self.what}: record ends before {what}")
        line = self.L[self.i]
        m = rx.match(line) if hasattr(rx, "match") else (line if line == rx else None)
        if not m:
            shown = re.sub(r"/\S*/", ".../", line[:60])        # no local paths in messages
            raise Refused(f"{self.what}: expected {what}, got {shown!r}")
        self.i += 1
        return m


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
    pinned(SET, IDSET_SHA, "ID set")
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


def parse_probe(path, want):
    """A --phase probe file (driver v1): the frozen configuration behind
    data/graph_mag_probe_gfx1201.csv, kept exactly as it was parsed for the freeze.  The v2
    per-process probes of the timing phase are parsed by parse_probe2 (exact grammar, four
    bound packets) from parse_time only."""
    txt = open(path).read().splitlines()
    if not txt:
        raise Refused("empty")
    m = HDR.match(txt[0])
    if not m or m[9] != "probe":
        raise Refused("bad header")
    if (m[1], int(m[3]), int(m[4]), int(m[5]), m[6], m[7], m[8]) != (
            want["cell_id"], int(want["M"]), int(want["N"]), int(want["K"]), want["a_type"],
            want["b_type"], want["d_type"]):
        raise Refused("header does not match the predeclared cell")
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


def read_packet(cur, first):
    """One TENSILE_DB=0x40 launch packet: OCCUPANCY, WGM, stagger triple, PureGemmArgBit,
    (the first launch only: the kernel code-object load notice), Kernel, geometry, then every
    argument field of PKT_LAYOUTS with contiguous offsets, byte counts equal to the field width
    and the printed value equal to the little-endian bytes."""
    occ = int(cur.take(OCC2, "OCCUPANCY")[1])
    w = cur.take(WGM2, "WGM line")
    trip = tuple(int(x) for x in cur.take(TRIPLE2, "stagger triple").groups())
    cur.take(PUREGEMM, PUREGEMM)
    lco = cur.take(LCO_CO, "kernel code-object load notice")[1] if first else None
    kern = cur.take(KERNEL2, "Kernel line")[1]
    geo = [int(x) for x in cur.take(GEOM2, "launch geometry").groups()]
    fields = []
    while cur.i < len(cur.L) and cur.L[cur.i].startswith("["):
        fields.append(cur.take(PKT, "argument field"))
    layout = tuple((m[3], len(m[4].split())) for m in fields)
    if layout not in PKT_LAYOUTS:
        raise Refused("packet: argument fields or widths differ from the harness layout")
    vals, off = {}, 0
    for m in fields:
        lo, hi, name, nb = int(m[1]), int(m[2]), m[3], len(m[4].split())
        if lo != off or hi - lo + 1 != nb:
            raise Refused(f"packet: field {name} [{lo}..{hi}] is not contiguous with {nb} bytes")
        off = hi + 1
        v = int.from_bytes(bytes(int(x, 16) for x in m[4].split()), "little")
        if name in POINTERS:
            shown = hex(v)
        elif name in ("alpha", "beta"):
            shown = "%g" % struct.unpack("<f", v.to_bytes(4, "little"))[0]
        else:
            shown = str(v)
        if m[5] != shown:
            raise Refused(f"packet: field {name} bytes decode to {shown}, printed {m[5]}")
        vals[name] = v
    if any(geo[k] * geo[3 + k] != geo[6 + k] for k in range(3)):
        raise Refused("packet: launch geometry l x g differs from the printed total")
    return {"occ": occ, "wgm": tuple(int(x) for x in w.groups()), "trip": trip, "lco": lco,
            "kernel": kern, "l": tuple(geo[:3]), "g": tuple(geo[3:6]), "vals": vals,
            "layout": layout}


def check_packets(pk, want):
    """The four packets of one process are ONE launch configuration: OFF (validation, probe)
    and ON (validation, probe) differ only in the stagger half of internalArg0 and the printed
    triple; every field is bound to the cell (shape, TN strides, alpha/beta, zero epilogue)."""
    M, N, K, B = (int(want[f]) for f in ("M", "N", "K", "batch"))
    exp = {"gemm_count": 1, "size_0": M, "size_1": N, "size_2": B, "size_3": K,
           # TN layouts of uso_timing_harness.cpp:418-422 (lda = ldb = K, ldc = ldd = M), batch 1
           "strideA1": K, "strideA2": 0, "strideB1": K, "strideB2": 0, "strideD1": M,
           "strideD2": 0, "strideC1": M, "strideC2": 0, "alpha": ALPHA_BITS, "beta": 0}
    for p in pk:
        v = p["vals"]
        for f, x in exp.items():
            if v[f] != x:
                raise Refused(f"packet: {f} = {v[f]}, the cell needs {x}")
        for f, x in v.items():
            if f not in exp and f not in POINTERS and f not in DERIVED_WORDS and x != 0:
                raise Refused(f"packet: {f} = {x}, expected 0 (no epilogue, scale or offset)")
        if not (v["a"] and v["b"] and v["d"] and v["c"] == v["d"] and
                len({v["a"], v["b"], v["d"]}) == 3):
            raise Refused("packet: A/B/C/D pointers are not three distinct buffers with C = D")
        if v["numWorkGroups"] != p["g"][0] * p["g"][1] * p["g"][2]:
            raise Refused("packet: numWorkGroups differs from the launch grid")
        ia1 = v["internalArgs1"]        # ContractionSolution.cpp:2109-2110 (old bit layout)
        if (ia1 & 0xFFFF, (ia1 >> 16) & 0x3F) != p["wgm"][:2]:
            raise Refused("packet: internalArgs1 does not encode the printed WGM/WGMXCC")
        if v["internalArgs"] >> 16 != stagger_half(*p["trip"]):
            raise Refused("packet: the stagger half of internalArgs does not encode the printed "
                          "stagger triple")
    same = ("occ", "wgm", "kernel", "l", "g", "layout")
    if any(p[f] != pk[0][f] for p in pk for f in same) or any(
            p["vals"][f] != pk[0]["vals"][f] for p in pk for f in pk[0]["vals"]
            if f != "internalArgs"):
        raise Refused("packet: the four launches differ beyond the stagger")
    off, on = (pk[0], pk[2]), (pk[1], pk[3])
    if off[0]["vals"]["internalArgs"] != off[1]["vals"]["internalArgs"] or \
            on[0]["vals"]["internalArgs"] != on[1]["vals"]["internalArgs"]:
        raise Refused("packet: validation and probe launches carry different internalArgs words")
    if on[0]["trip"] != (0, 0, 0) or on[1]["trip"] != (0, 0, 0) or \
            on[0]["vals"]["internalArgs"] >> 16:
        raise Refused("packet: the USO=1 launch still carries a stagger")
    if off[0]["trip"] != off[1]["trip"] or (off[0]["vals"]["internalArgs"] & 0xFFFF) != (
            on[0]["vals"]["internalArgs"] & 0xFFFF):
        raise Refused("packet: OFF and ON differ beyond the stagger half of internalArgs")


def parse_probe2(path, want, rep, thdr, tprov, probe_row):
    """The configuration probe run in the same lock hold just before timing process `rep`
    (driver v2), as ONE exact record: header and PROV identical to the timed process's (the
    driver copies both), the grammar above, two validations (uso=0 then uso=1, pass=1, a finite
    error within the harness tolerance), four packets bound by check_packets, the pinned index
    = the OFF heuristic pick, HEUR same= consistent, the workspace 0, EXIT 0.  Returns the
    probe-row fields (BIND_FIELDS) and the raw HEUR/POLICY/SUPPORTED/PIN/VALID lines."""
    txt = open(path).read().splitlines()
    if not txt or txt[0] != thdr:
        raise Refused("probe header differs from the timed process's header (cell, rep or ts)")
    check_header2(txt[0], want, "time", rep)
    cur = Cursor(txt[1:], "probe")
    if cur.take(PROV, "PROV")[0] != tprov:
        raise Refused("probe PROV line differs from the timed process")
    lco0 = cur.take(LCO_HSACO, "device-library load notice")[1]
    heur = cur.take(HEUR2, "HEUR")
    pol = cur.take(POLICY, "POLICY")
    supp = cur.take(SUPP2, "SUPPORTED all 0")
    pin = cur.take(PIN2, "PIN")
    pk = [read_packet(cur, True)]
    v0 = cur.take(VALID3, "VALID uso=0 ... pass=1")
    pk.append(read_packet(cur, False))
    v1 = cur.take(VALID3, "VALID uso=1 ... pass=1")
    cur.take("PROBE_OFF", "PROBE_OFF")
    pk.append(read_packet(cur, False))
    cur.take("PROBE_ON", "PROBE_ON")
    pk.append(read_packet(cur, False))
    cur.take(LEAK, "the HIP signal-pool warning")
    cur.take("DONE", "DONE")
    cur.take("EXIT 0", "EXIT 0")
    if cur.i != len(cur.L):
        raise Refused("probe: unexpected line after EXIT 0")
    check_valid((v0, v1), want, "probe")
    if pk[0]["lco"] != lco0:
        raise Refused("probe: code objects loaded from two library directories")
    name = pin[3]
    if any(p["kernel"] != name for p in pk):
        raise Refused("probe packet: kernel symbol differs from the PIN name")
    check_heur(heur, pin, probe_row)
    check_ws(pin)
    if int(pol[1]) != int(want["N"]):
        raise Refused("probe POLICY N differs from the cell")
    check_packets(pk, want)
    o, n = pk[2], pk[3]                      # PROBE_OFF / PROBE_ON, as in the frozen probe
    d = {"cell_id": want["cell_id"], "heur_off": int(heur[1]), "heur_on": int(heur[2]),
         "pin": int(pin[1]), "kernel": name, "wgm": o["wgm"][0], "occupancy": o["occ"],
         "iarg_low16_OFF": o["vals"]["internalArgs"] & 0xFFFF,
         "grid": o["g"][0] * o["g"][1] * o["g"][2], "args_only_stagger_differs": 1,
         "lines": (heur[0], pol[0], supp[0], pin[0], v0[0], v1[0]), "lco_dir": lco0}
    d["map_OFF"], d["su_OFF"], d["shift_OFF"] = o["trip"]
    d["map_ON"], d["su_ON"], d["shift_ON"] = n["trip"]
    d["gsu"] = d["iarg_low16_OFF"] & 0xFF
    mt, pg = MT.search(name), PGR.search(name)
    if not mt:
        raise Refused("no MT token in the kernel name")
    d["MT0"], d["MT1"], d["DU"] = (int(x) for x in mt.groups())
    d["PGR"] = int(pg[1]) if pg else ""
    return d


def check_valid(vs, want, where):
    """Exactly uso=0 then uso=1, each pass=1 with a finite maxerr_rel no larger than the
    harness tolerance can produce for the cell's D type (maxerr_bound)."""
    if tuple(v[1] for v in vs) != ("0", "1"):
        raise Refused(f"{where} validation: need uso=0 then uso=1")
    lim = maxerr_bound(want["d_type"])
    for v in vs:
        e = float(v[2])
        if not (math.isfinite(e) and 0.0 <= e <= lim):
            raise Refused(f"{where} validation: maxerr_rel {v[2]} outside [0, {lim:.3e}] "
                          f"(d={want['d_type']})")


def check_heur(heur, pin, probe_row):
    off, on, same = int(heur[1]), int(heur[2]), int(heur[3])
    if same != int(off == on):
        raise Refused("HEUR same= contradicts its off/on indices")
    if off != int(pin[1]):
        raise Refused("pinned index is not the OFF heuristic pick")
    if (str(off), str(on)) != (str(probe_row["heur_off"]), str(probe_row["heur_on"])):
        raise Refused("HEUR picks differ from the frozen probe row")


def check_ws(pin):
    """The harness's PIN ws= is the largest workspace any arm needs (uso_timing_harness.cpp:
    506-519).  Every frozen launch has GSU 1 and no reduction, so it must be 0."""
    if int(pin[2]) != 0:
        raise Refused(f"PIN workspace {pin[2]} != 0 (the frozen launches use no workspace)")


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
def load_probe(path=None):
    """The frozen probe rows (complete only), from the PINNED probe csv."""
    path = path or PROBE_CSV
    pinned(path, PROBE_SHA, "frozen probe")
    out, seen = {}, set()
    for r in csv.DictReader(open(path)):
        if r["cell_id"] in seen:
            raise Refused(f"frozen probe: duplicate row {r['cell_id']}")
        seen.add(r["cell_id"])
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
    rounds x 8 BLK in ABBA order, DONE, EXIT 0) with the harness's printf grammar: validations
    uso=0 then uso=1, pass=1, finite errors within the tolerance (check_valid); CAL iters within
    [3, 5000] and consistent with est_us (cal_consistent); HEUR same= consistent and equal to
    the frozen picks; workspace 0 (check_ws).  stderr may hold only the HIP runtime's
    signal-pool leak warning.  The per-process probe (parse_probe2) must carry the identical
    header (timestamp included) and PROV, the identical HEUR/POLICY/SUPPORTED/PIN/VALID lines,
    four packets bound to the cell, and reproduce the frozen probe row on every BIND_FIELDS
    field.  Anything else is refused, never repaired (codex-review-3 R4, R6)."""
    txt = open(path).read().splitlines()
    if len(txt) < 3:
        raise Refused("truncated")
    check_header2(txt[0], want, "time", rep)
    if txt[-1] != "EXIT 0":
        raise Refused(f"harness exit: {txt[-1][:40]!r}")
    if txt[-2] != "DONE":
        raise Refused("not DONE")
    cur = Cursor(txt[1:-2], "frame")
    cur.take(BUSY_OK, "BUSY none")
    prov = cur.take(PROV, "PROV")[0]
    heur = cur.take(HEUR2, "HEUR")
    pol = cur.take(POLICY, "POLICY")
    supp = cur.take(SUPP2, "SUPPORTED all 0")
    pin = cur.take(PIN2, "PIN")
    v = (cur.take(VALID3, "VALID uso=0 ... pass=1"), cur.take(VALID3, "VALID uso=1 ... pass=1"))
    cal = cur.take(CAL2, "CAL")
    if int(pol[1]) != int(want["N"]):
        raise Refused("POLICY N differs from the cell")
    check_valid(v, want, "timing")
    check_heur(heur, pin, probe_row)
    check_ws(pin)
    if not cal_consistent(int(cal[1]), float(cal[2])):
        raise Refused(f"CAL iters={cal[1]} est_us={cal[2]}: not the harness's 10 ms budget "
                      f"clipped to [3, 5000]")
    blk = collections.defaultdict(dict)
    host = []
    for r in range(ROUNDS):
        for p in range(8):
            b = cur.take(BLK2, f"BLK {r} {p}")
            if (int(b[1]), int(b[2]), b[3]) != (r, p, ORDER[p]):
                raise Refused(f"block order: got {b[0][:30]!r}, expected BLK {r} {p} {ORDER[p]}")
            us, hus = float(b[4]), float(b[5])
            if not (us > 0 and math.isfinite(us) and hus >= 0 and math.isfinite(hus)):
                raise Refused("non-positive or non-finite block time")
            blk[r].setdefault(ORDER[p], []).append(us)
            host.append(hus / us)
    if cur.i != len(cur.L):
        raise Refused(f"unexpected line after the last block: {cur.L[cur.i][:60]!r}")
    err = path + ".err"
    if not os.path.exists(err):
        raise Refused("no stderr capture")
    bad = [x for x in open(err).read().splitlines() if not LEAK.match(x)]
    if bad:
        raise Refused(f"stderr: {bad[0][:60]!r}")
    pf = path[:-len(".txt")] + ".probe.txt"
    if not os.path.exists(pf):
        raise Refused("no per-process probe")
    pr = parse_probe2(pf, want, rep, txt[0], prov, probe_row)
    if pr["lines"] != (heur[0], pol[0], supp[0], pin[0], v[0][0], v[1][0]):
        raise Refused("probe binding: HEUR/POLICY/SUPPORTED/PIN/VALID lines of the timed "
                      "process differ from its probe")
    if (int(pin[1]), pin[3]) != (pr["pin"], pr["kernel"]):
        raise Refused("probe binding: kernel/index of the timed process differs from its probe")
    diff = [f for f in BIND_FIELDS if str(pr.get(f, "")) != str(probe_row.get(f, ""))]
    if diff:
        f = diff[0]
        raise Refused(f"probe binding: {f} {str(pr.get(f))[-40:]!r} != frozen "
                      f"{str(probe_row.get(f))[-40:]!r} ({len(diff)} field(s))")
    on, nul, pol, off = [], [], [], []
    for r in range(ROUNDS):
        t = {a: st.mean(v) for a, v in blk[r].items()}
        on.append(t["ON"] / t["OFF"] - 1)
        nul.append(t["NUL"] / t["OFF"] - 1)
        pol.append(t["POL"] / t["OFF"] - 1)
        off.append(t["OFF"])
    return {"d": 100 * st.median(on), "nul": 100 * st.median(nul), "pol": 100 * st.median(pol),
            "absnul": [100 * abs(x) for x in nul], "off_us": st.median(off),
            "host": st.median(host), "rounds": len(blk), "pin": int(pin[1]), "prov": prov,
            "lco_dir": pr["lco_dir"]}


def cmd_cells(a):
    import graph_mag_design as gd
    try:            # pinned digest AND the exact mechanical set (codex-review-3 R8)
        amend = gd.verified_amendments()
    except gd.AmendmentRefused as ex:
        raise Refused(f"amendments: {ex}")
    cells, probe = id_set(), load_probe()
    out, lco = [], set()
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
            lco.update(r["lco_dir"] for r in reps)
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
    if len(lco) > 1:
        raise Refused(f"the probes loaded device code from {len(lco)} library directories")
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


LEDGER_NUM = ("delta_pct", "d0_pct", "d1_pct", "floor_pct", "nul_med_pct", "nul0_pct",
              "nul1_pct", "pol0_pct", "pol1_pct", "off_us", "host_ratio")
ROUND_TOL = 1.0001e-4           # the ledger stores 4 decimals; derived fields may differ by 1 ulp


def check_cells_ledger(cells, probe):
    """The PINNED cells ledger (CELLS_SHA), rechecked as a complete set before use (codex-review-3
    R12/R13): one row per ID-set cell in design order; M/N/K/dtype/bands equal to the ID set;
    amended and probe-incomplete cells excluded and unparsed; every parsed cell complete,
    finite, 15 rounds per process, pinned to the frozen index, one PROV; delta and floor equal
    to their definitions (section 1.3) at the stored rounding; the retention flag and reason
    re-derived from the stored nulls and host ratio; N_RETAINED rows on N_RETAINED_PROBLEMS
    problems.  Returns the ledger rows in file order."""
    import graph_mag_design as gd
    pinned(CELLS_CSV, CELLS_SHA, "cells ledger")
    try:
        amend = gd.amendments()             # pinned digest (R8); no git needed here
    except gd.AmendmentRefused as ex:
        raise Refused(f"amendments: {ex}")
    with open(CELLS_CSV, newline="") as fh:
        rd = csv.DictReader(fh, strict=True)
        if rd.fieldnames != CELL_COLS:
            raise Refused(f"cells ledger: header {rd.fieldnames} != {CELL_COLS}")
        led = list(rd)
    ids = [r["cell_id"] for r in led]
    if len(set(ids)) != len(ids):
        raise Refused("cells ledger: duplicate cell id")
    if ids != list(cells):
        raise Refused("cells ledger: cell list or order differs from the ID set")
    provs = set()
    for r in led:
        cid = r["cell_id"]
        if None in r or None in r.values():
            raise Refused(f"{cid}: malformed ledger row")
        sr = cells[cid]
        for f in ("M", "N", "K", "dtype", "rho_band", "token_band", "k_band"):
            if r[f] != sr[f]:
                raise Refused(f"{cid}: {f} {r[f]!r} differs from the ID set {sr[f]!r}")
        unparsed = (f"amendment {amend[cid][0]}: {amend[cid][1]}" if cid in amend else
                    "probe incomplete" if cid not in probe else None)
        if unparsed is not None:
            if r["retained"] != "0" or r["why"] != unparsed or any(r[c] for c in CELL_COLS[10:]):
                raise Refused(f"{cid}: an excluded cell must be recorded unparsed ({unparsed})")
            continue
        try:
            v = {c: float(r[c]) for c in LEDGER_NUM}
        except ValueError:
            raise Refused(f"{cid}: a parsed cell has a missing or non-numeric field")
        if not all(math.isfinite(x) for x in v.values()):
            raise Refused(f"{cid}: non-finite ledger value")
        if (r["rounds0"], r["rounds1"]) != (str(ROUNDS), str(ROUNDS)):
            raise Refused(f"{cid}: rounds {r['rounds0']}/{r['rounds1']} != {ROUNDS}")
        if r["pin"] != probe[cid]["pin"]:
            raise Refused(f"{cid}: pin {r['pin']} differs from the frozen probe")
        if not PROV.match(r["prov"]):
            raise Refused(f"{cid}: malformed PROV")
        provs.add(r["prov"])
        if abs(v["delta_pct"] - (v["d0_pct"] + v["d1_pct"]) / 2) > ROUND_TOL:
            raise Refused(f"{cid}: delta_pct is not the mean of the two processes")
        if abs(v["floor_pct"] - max(v["nul_med_pct"], abs(v["d0_pct"] - v["d1_pct"]) /
                                    math.sqrt(2))) > ROUND_TOL:
            raise Refused(f"{cid}: floor_pct is not max(null median, |d0-d1|/sqrt 2)")
        if v["nul_med_pct"] < 0 or v["off_us"] <= 0 or v["host_ratio"] < 0:
            raise Refused(f"{cid}: impossible null median, OFF time or host ratio")
        why = []
        for i in (0, 1):
            if abs(v[f"nul{i}_pct"]) > NULL_MAX:
                why.append(f"rep{i} |median nul| {abs(v[f'nul{i}_pct']):.2f}% > {NULL_MAX}%")
            if abs(v[f"pol{i}_pct"]) > NULL_MAX:
                why.append(f"rep{i} |median pol| {abs(v[f'pol{i}_pct']):.2f}% > {NULL_MAX}%")
        host_bound = v["host_ratio"] >= HOST_BOUND
        keep = not why and not host_bound
        if r["retained"] != ("1" if keep else "0"):
            raise Refused(f"{cid}: retention flag {r['retained']} contradicts the null/host rule")
        if keep and r["why"] != "":
            raise Refused(f"{cid}: retained with a reason")
        if not keep and not host_bound and r["why"] != "; ".join(why):
            raise Refused(f"{cid}: dropped with reason {r['why']!r}, the rule gives "
                          f"{'; '.join(why)!r}")
        if host_bound and "host-bound" not in r["why"]:
            raise Refused(f"{cid}: host-bound but not recorded so")
    if len(provs) != 1:
        raise Refused(f"cells ledger: {len(provs)} PROV values (one build required)")
    kept = [r for r in led if r["retained"] == "1"]
    if (len(kept), len({(r["M"], r["N"], r["K"]) for r in kept})) != (N_RETAINED,
                                                                      N_RETAINED_PROBLEMS):
        raise Refused(f"cells ledger: {len(kept)} retained rows / "
                      f"{len({(r['M'], r['N'], r['K']) for r in kept})} problems, published "
                      f"{N_RETAINED} / {N_RETAINED_PROBLEMS}")
    return led


def load_rows(window="primary"):
    """The retained ID cells as fit rows, from the pinned and rechecked ledger only."""
    cells, probe = id_set(), load_probe()
    out = []
    for r in check_cells_ledger(cells, probe):
        if r["retained"] != "1":
            continue
        cid = r["cell_id"]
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
    pinned(FROZEN, FROZEN_SHA, "ID freeze")         # the pre-timing prices, never regenerated
    fz = json.load(open(FROZEN))
    if (fz["inputs"]["id_set"]["sha256"], fz["inputs"]["probe"]["sha256"]) != (IDSET_SHA,
                                                                                PROBE_SHA):
        raise Refused("the ID freeze was not made on the pinned ID set and probe")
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
# selftest: the readers refuse every damaged record (temporary copies, synthetic damage)
# ---------------------------------------------------------------------------
SELF_CELL = "id-f16-8960x16x1536"          # the cell codex-review-3's R6 challenge used


def _sub(text, pat, rep, count):
    out, n = re.subn(pat, rep, text, flags=re.M)
    if n != count:
        raise Refused(f"selftest mutation {pat!r} hit {n} times, expected {count}")
    return out


def _bump_pointer(text):
    """Move the first packet's A pointer by 4 KiB, bytes and printed value consistently."""
    m = re.search(r"^\[32\.\.39\] a: ((?:[0-9a-f]{2} ){8})\((0x[0-9a-f]+)\)$", text, flags=re.M)
    v = int(m[2], 16) + 4096
    line = "[32..39] a: " + "".join(f"{x:02x} " for x in v.to_bytes(8, "little")) + f"({hex(v)})"
    return text[:m.start()] + line + text[m.end():]


def selftest_timing(tmp):
    """parse_time on one intact record: the REAL v2 per-process probe of SELF_CELL rep 0
    (configuration only, read-only, copied) plus a synthetic timing frame consistent with it
    (block times made up, delta 5%; no timing file is read).  It must parse; each single fault
    must be refused for its own reason."""
    cells, probe = id_set(), load_probe()
    want, prow = cells[SELF_CELL], probe[SELF_CELL]
    src = os.path.join(RAW2, f"time_{SELF_CELL}_rep0.probe.txt")
    if not os.path.exists(src):
        raise Refused(f"selftest needs the archived v2 probe {os.path.basename(src)}")
    P = open(src).read()
    pl = P.splitlines()
    synth = {"OFF": 10.0, "ON": 10.5, "POL": 10.0, "NUL": 10.0}
    T = "\n".join([pl[0], "BUSY none waited_s=0", pl[1], pl[3], pl[4], pl[5], pl[6]] +
                  [x for x in pl if x.startswith("VALID ")] + ["CAL iters=1000 est_us=10.000"] +
                  [f"BLK {r} {p} {ORDER[p]} {synth[ORDER[p]]:.4f} 1.0000"
                   for r in range(ROUNDS) for p in range(8)] + ["DONE", "EXIT 0"]) + "\n"
    E = "Warning: Resource leak detected by SharedSignalPool, 103 Signals leaked.\n"
    blk0 = next(x for x in T.splitlines() if x.startswith("BLK 0 0 "))
    blk1 = next(x for x in T.splitlines() if x.startswith("BLK 0 1 "))
    kern = re.escape(prow["kernel"])
    t_ = lambda f: (lambda t, p, e: (f(t), p, e))         # noqa: E731  timing-file fault
    p_ = lambda f: (lambda t, p, e: (t, f(p), e))         # noqa: E731  probe-file fault
    b_ = lambda f: (lambda t, p, e: (f(t), f(p), e))      # noqa: E731  both files
    cases = [
        ("well-formed", lambda t, p, e: (t, p, e), None),
        # timing frame and harness grammar
        ("no EXIT line", t_(lambda t: t.replace("EXIT 0\n", "")), "harness exit"),
        ("EXIT 1", t_(lambda t: _sub(t, r"^EXIT 0$", "EXIT 1", 1)), "harness exit"),
        ("busy refusal", t_(lambda t: _sub(t, r"^BUSY none waited_s=0$",
                                           "BUSY refused waited_s=900 procs=1 x;", 1)),
         "expected BUSY none"),
        ("no PROV", t_(lambda t: _sub(t, r"^PROV .*\n", "", 1)), "expected PROV"),
        ("rounds 14 header", b_(lambda x: _sub(x, r" rounds=15 ", " rounds=14 ", 1)),
         "differs from the predeclared"),
        ("driver v1 header", b_(lambda x: _sub(x, r" driver=\S+", "", 1)), "header"),
        ("rep mismatch", b_(lambda x: _sub(x, r" rep=0 ", " rep=1 ", 1)),
         "differs from the predeclared"),
        ("validation failed", t_(lambda t: _sub(t, r"^VALID uso=1 .*$",
                                                "VALID uso=1 maxerr_rel=1 pass=0", 1)),
         "expected VALID uso=1"),
        ("pass=10", t_(lambda t: _sub(t, r"^(VALID uso=1 .*) pass=1$", r"\1 pass=10", 1)),
         "expected VALID uso=1"),
        ("two OFF validations", t_(lambda t: _sub(t, r"^VALID uso=1 ", "VALID uso=0 ", 1)),
         "need uso=0 then uso=1"),
        ("NaN maxerr", t_(lambda t: _sub(t, r"^VALID uso=1 maxerr_rel=\S+",
                                         "VALID uso=1 maxerr_rel=nan", 1)),
         "expected VALID uso=1"),
        ("impossible maxerr", t_(lambda t: _sub(t, r"^VALID uso=1 maxerr_rel=\S+",
                                                "VALID uso=1 maxerr_rel=9.000e+02", 1)),
         "outside [0"),
        ("CAL iters=0", t_(lambda t: _sub(t, r"^CAL iters=1000 ", "CAL iters=0 ", 1)),
         "not the harness"),
        ("CAL est grammar", t_(lambda t: _sub(t, r"est_us=10\.000$", "est_us=..", 1)),
         "expected CAL"),
        ("CAL est conflict", t_(lambda t: _sub(t, r"est_us=10\.000$", "est_us=1.000", 1)),
         "not the harness"),
        ("pin not the heuristic pick", t_(lambda t: _sub(t, r"^HEUR off=\d+ on=\d+ same=1$",
                                                         "HEUR off=1 on=1 same=1", 1)),
         "OFF heuristic pick"),
        ("HEUR same contradiction", t_(lambda t: _sub(t, r" same=1$", " same=0", 1)),
         "contradicts"),
        ("HEUR on changed (both)", b_(lambda x: _sub(x, r"^HEUR off=(\d+) on=\d+ same=1$",
                                                     r"HEUR off=\1 on=1 same=0", 1)),
         "differ from the frozen probe row"),
        ("workspace (timing)", t_(lambda t: _sub(t, r"^PIN idx=(\d+) ws=0 ", r"PIN idx=\1 ws=4096 ",
                                                 1)), "PIN workspace"),
        ("workspace (both)", b_(lambda x: _sub(x, r"^PIN idx=(\d+) ws=0 ", r"PIN idx=\1 ws=4096 ",
                                               1)), "PIN workspace"),
        ("unsupported arm", t_(lambda t: _sub(t, r"^SUPPORTED .*$",
                                              "SUPPORTED off=0 on=1 pol=0 nul=0", 1)),
         "expected SUPPORTED all 0"),
        ("blocks swapped", t_(lambda t: t.replace(blk0 + "\n" + blk1, blk1 + "\n" + blk0)),
         "block order"),
        ("block missing", t_(lambda t: t.replace(blk1 + "\n", "")), "block order"),
        ("duplicate block", t_(lambda t: t.replace(blk0 + "\n", blk0 + "\n" + blk0 + "\n")),
         "block order"),
        ("trailing line", t_(lambda t: t.replace("DONE\n", "BLK 15 0 OFF 1.0000 1.0000\nDONE\n")),
         "unexpected line"),
        ("nan block", t_(lambda t: t.replace(blk0, "BLK 0 0 OFF nan 1.0000")), "expected BLK 0 0"),
        ("block precision", t_(lambda t: t.replace(blk0, "BLK 0 0 OFF 10.0 1.0000")),
         "expected BLK 0 0"),
        ("stderr junk", lambda t, p, e: (t, p, e + "hipErrorIllegalAddress\n"), "stderr"),
        ("no stderr capture", lambda t, p, e: (t, p, None), "no stderr capture"),
        ("no probe", lambda t, p, e: (t, None, e), "no per-process probe"),
        ("timing VALID differs from probe", t_(lambda t: _sub(
            t, r"^VALID uso=0 maxerr_rel=\S+", "VALID uso=0 maxerr_rel=1.000e-05", 1)),
         "lines of the timed process differ"),
        # per-process probe: header, provenance, grammar
        ("probe PROV differs", p_(lambda p: _sub(p, r"devlib=[0-9a-f]{16}$",
                                                 "devlib=1000000000000000", 1)),
         "PROV line differs"),
        ("probe EXIT 1", p_(lambda p: _sub(p, r"^EXIT 0$", "EXIT 1", 1)), "expected EXIT 0"),
        ("probe stale timestamp", p_(lambda p: _sub(p, r" ts=\S+$",
                                                    " ts=2000-01-01T00:00:00-08:00", 1)),
         "probe header differs"),
        ("probe pass=10", p_(lambda p: _sub(p, r"^(VALID uso=1 .*) pass=1$", r"\1 pass=10", 1)),
         "expected VALID uso=1"),
        ("probe two OFF validations", p_(lambda p: _sub(p, r"^VALID uso=1 ", "VALID uso=0 ", 1)),
         "need uso=0 then uso=1"),
        ("probe NaN maxerr", p_(lambda p: _sub(p, r"^VALID uso=1 maxerr_rel=\S+",
                                               "VALID uso=1 maxerr_rel=nan", 1)), "expected VALID"),
        ("probe extra SUPPORTED", p_(lambda p: _sub(p, r"^SUPPORTED ",
                                                    "SUPPORTED off=1 on=1 pol=1 nul=1\nSUPPORTED ",
                                                    1)), "expected SUPPORTED all 0"),
        ("probe spare PIN", p_(lambda p: _sub(p, r"^PIN ", "PIN idx=1 ws=0 name=wrong\nPIN ", 1)),
         "expected OCCUPANCY"),
        ("probe extra Kernel line", p_(lambda p: _sub(p, r"^PROBE_OFF$", "Kernel wrong\nPROBE_OFF",
                                                      1)), "expected PROBE_OFF"),
        ("probe extra line before DONE", p_(lambda p: _sub(p, r"^DONE$", "junk\nDONE", 1)),
         "expected DONE"),
        ("probe missing packet", p_(lambda p: re.sub(r"(?ms)^PROBE_ON\n.*?^(Warning: )",
                                                     r"PROBE_ON\n\1", p)), "expected OCCUPANCY"),
        ("probe second library dir", p_(lambda p: _sub(p, r"^loaded code object /(\S+)/(Tensile/"
                                                          r"library/gfx1201/TensileLibrary_)",
                                                       r"loaded code object /\1x/\2", 1)),
         "two library directories"),
        ("probe heuristic on (probe only)", p_(lambda p: _sub(p, r"^HEUR off=(\d+) on=\d+ same=1$",
                                                              r"HEUR off=\1 on=1 same=0", 1)),
         "differ from the frozen probe row"),
        ("probe workspace (probe only)", p_(lambda p: _sub(p, r"^PIN idx=(\d+) ws=0 ",
                                                           r"PIN idx=\1 ws=4096 ", 1)),
         "PIN workspace"),
        # per-process probe: the four packets
        ("split bytes (all 4)", p_(lambda p: _sub(p, r"internalArgs: 01 ", "internalArgs: 08 ", 4)),
         "decode to"),
        ("ON word carries the stagger (both ON)",
         p_(lambda p: _sub(p, r"internalArgs: 01 00 00 00 \(1\)",
                           "internalArgs: 01 00 20 01 (18874369)", 2)), "stagger"),
        ("K 2048 throughout (all 4)", p_(lambda p: _sub(p, r"size_3: 00 06 00 00 \(1536\)",
                                                        "size_3: 00 08 00 00 (2048)", 4)),
         "size_3 = 2048"),
        ("bytes vs printed value", p_(lambda p: _sub(p, r"^(\[16\.\.19\] size_0: (?:[0-9a-f]{2} )+)"
                                                        r"\(8960\)", r"\g<1>(8961)", 4)),
         "decode to"),
        ("non-contiguous offset", p_(lambda p: re.sub(r"^\[28\.\.31\] size_3", "[29..32] size_3",
                                                      p, count=1, flags=re.M)), "not contiguous"),
        ("kernel symbol in one packet", p_(lambda p: re.sub(r"^Kernel Cijk_", "Kernel wrong_", p,
                                                            count=1, flags=re.M)),
         "kernel symbol differs"),
        ("kernel symbol (all 4)", p_(lambda p: _sub(p, r"^Kernel Cijk_", "Kernel wrong_", 4)),
         "kernel symbol differs"),
        ("missing field (all 4)", p_(lambda p: _sub(p, r"^\[28\.\.31\] size_3: .*\n", "", 4)),
         "argument fields or widths"),
        ("grid transposed (all 4)", p_(lambda p: _sub(p, r"x g\(140, 1, 1\)", "x g(1, 140, 1)", 4)),
         "geometry"),
        ("grid 141 (all 4)", p_(lambda p: _sub(p, r"x g\(140, 1, 1\)", "x g(141, 1, 1)", 4)),
         "geometry"),
        ("stride (all 4)", p_(lambda p: _sub(p, r"strideA1: 00 06 00 00 \(1536\)",
                                             "strideA1: 00 08 00 00 (2048)", 4)),
         "strideA1 = 2048"),
        ("validation packet without stagger", p_(lambda p: re.sub(r"StaggerU: 32,", "StaggerU: 0,",
                                                                  p, count=1)), "stagger"),
        ("WGM line (all 4)", p_(lambda p: _sub(p, r"^WGM: 8, ", "WGM: 4, ", 4)),
         "internalArgs1 does not encode"),
        ("pointer in one packet", p_(_bump_pointer), "differ beyond the stagger"),
        ("kernel name not frozen (both)", b_(lambda x: re.sub(kern, prow["kernel"] + "X", x)),
         "probe binding: kernel"),
    ]
    path = os.path.join(tmp, f"time_{SELF_CELL}_rep0.txt")
    bad = 0
    for name, fault, expect in cases:
        try:
            t, p, e = fault(T, P, E)
        except Refused as ex:                   # the mutation itself did not apply
            print(f"  BAD {name}: {ex}")
            bad += 1
            continue
        for f, body in ((path, t), (path + ".err", e), (path[:-4] + ".probe.txt", p)):
            if os.path.exists(f):
                os.remove(f)
            if body is not None:
                with open(f, "w") as fh:
                    fh.write(body)
        try:
            r = parse_time(path, want, 0, prow)
            got = None if abs(r["d"] - 5.0) < 1e-9 else f"wrong delta {r['d']}"
        except Refused as ex:
            got = str(ex)
        ok = (got is None) if expect is None else (got is not None and expect in got)
        bad += not ok
        print(f"  {'ok ' if ok else 'BAD'} {name}: {got or 'parsed (delta 5.000%)'}")
    return bad, len(cases)


def selftest_ledger(tmp):
    """check_cells_ledger / load_rows on temporary copies of the pinned cells ledger: each
    fault is refused by the digest pin AND, with the pin lifted, by the structural recheck."""
    import io
    global CELLS_CSV, CELLS_SHA
    cells, probe = id_set(), load_probe()
    text = open(CELLS_CSV).read()
    recs = list(csv.DictReader(io.StringIO(text)))

    def ser(rs):
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=CELL_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rs)
        return buf.getvalue()
    if ser(recs) != text:
        raise Refused("selftest: cannot re-serialize the cells ledger")
    keep = next(r for r in recs if r["retained"] == "1")
    drop = next(r for r in recs if r["retained"] == "0" and r["delta_pct"])
    amd = next(r for r in recs if r["why"].startswith("amendment"))

    def edit(r, **kw):
        return [dict(x, **kw) if x is r else x for x in recs]
    other_band = next(b for b in ("memory", "transition", "compute") if b != keep["rho_band"])
    cases = [
        ("duplicate retained row", recs + [keep]),
        ("missing row", [x for x in recs if x is not keep]),
        ("extra row", recs + [dict(keep, cell_id="id-f16-1x1x1")]),
        ("rows reordered", [recs[1], recs[0]] + recs[2:]),
        ("reinstated failed null", edit(drop, retained="1", why="")),
        ("omitted amendments", [x for x in recs if not x["why"].startswith("amendment")]),
        ("amended cell parsed", edit(amd, retained="1", why="",
                                     **{c: keep[c] for c in CELL_COLS[10:]})),
        ("M drift", edit(keep, M="8192")),
        ("rho_band drift", edit(keep, rho_band=other_band)),
        ("token_band drift", edit(keep, token_band="t2048")),
        ("dtype drift", edit(keep, dtype="bf16")),
        ("pin drift", edit(keep, pin="10613")),
        ("prov drift", edit(keep, prov=keep["prov"].replace("devlib=", "devlib=0", 1)[:-1])),
        ("rounds drift", edit(keep, rounds0="14")),
        ("delta drift", edit(keep, delta_pct=f"{float(keep['delta_pct']) + 1:.4f}")),
        ("floor drift", edit(keep, floor_pct="0")),
        ("null failure on a retained row", edit(keep, nul0_pct="4")),
        ("host-bound retained row", edit(keep, host_ratio="1")),
        ("non-finite delta", edit(keep, delta_pct="nan")),
        ("retained row dropped", edit(keep, retained="0", why="manual")),
        ("drop reason changed", edit(drop, why="rep0 |median nul| 9.99% > 1.0%")),
    ]
    real = (CELLS_CSV, CELLS_SHA)
    bad = 0
    try:
        CELLS_CSV = os.path.join(tmp, "graph_mag_id_cells_gfx1201.csv")
        with open(CELLS_CSV, "w") as fh:
            fh.write(text)
        n = len(load_rows())
        ok = n == N_RETAINED
        bad += not ok
        print(f"  {'ok ' if ok else 'BAD'} ledger intact copy: {n} retained rows loaded")
        for name, rs in cases:
            body = ser(rs)
            with open(CELLS_CSV, "w") as fh:
                fh.write(body)
            for lift in (False, True):
                CELLS_SHA = hashlib.sha256(body.encode()).hexdigest() if lift else real[1]
                try:
                    check_cells_ledger(cells, probe)
                    got = None
                except Refused as ex:
                    got = str(ex)
                ok = got is not None and (("is not the pinned" in got) != lift)
                bad += not ok
                print(f"  {'ok ' if ok else 'BAD'} ledger {name} "
                      f"({'pin lifted' if lift else 'pinned'}): {got or 'ACCEPTED'}")
            CELLS_SHA = real[1]
    finally:
        CELLS_CSV, CELLS_SHA = real
    return bad, 1 + 2 * len(cases)


def cmd_selftest(a):
    """Fail-closed checks of the timing and ledger readers on temporary copies only (synthetic
    damage; codex-review-3 R6, R12, R13).  The real files are never written."""
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix="graph_mag_selftest_")
    try:
        b1, n1 = selftest_timing(tmp)
        b2, n2 = selftest_ledger(tmp)
    finally:
        shutil.rmtree(tmp)
    bad = b1 + b2
    print(f"selftest: {n1} timing-reader and {n2} ledger checks;",
          "all checks passed" if not bad else f"{bad} FAILED")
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
