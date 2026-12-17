#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag2_sk.py selftest
       graph_mag2_sk.py design-data
       graph_mag2_sk.py search
       graph_mag2_sk.py design   [--cells-out ~/pt-data/graph-mag-2/sk/cells_sk2.txt]
       graph_mag2_sk.py probe    --meta RAW/probe1/meta.csv --prov "PROV ..."
       graph_mag2_sk.py freeze
       graph_mag2_sk.py manifest [--raw ~/pt-data/graph-mag-2/sk]
       graph_mag2_sk.py cells    --prov "PROV ..." [--raw ~/pt-data/graph-mag-2/sk]
       graph_mag2_sk.py test
       graph_mag2_sk.py fit
       graph_mag2_sk.py e-freeze

Session graph-mag-2, deliverable 2, mechanism (3): the Stream-K per-split cost on the skinny
k-split stratum S and the partial-tile path ratio on P, as two graph edits over graph_core's
Stream-K structure (graph_core.streamk_structure is wrapped, not edited; the parent ports this
into graph_core when assembling p3).  Protocol, results and verdict: notes/graph-mag2-sk.md.

The two edits (each constant tied to a named graph node or edge):

(a) SPLIT_CHAIN (node, on the k-split edge of add_node(StreamK) when grid > tiles): a tile split
    f = grid/tiles ways along K is finished by a reduction chain of depth ceil(log2 f) (the
    owner's wait on its f-1 partials: tree levels, or the all-partials barrier of the parallel
    reduction, plus the partial write/flag/read round trip across XCDs).  Price: split_us per
    chain level on the Stream-K critical path.  f, hence the depth, is the HOST grid rule's
    (feature_enable.sk_grid), exact for every cell.
(b) DEVICE_SATURATION (edge active-CU count -> per-CU throughput, a correction of TAIL_WAVE_FILL
    and PARTIAL_TILE_FIXUP): a wave with n of the device's `slots` workgroups in flight runs each
    mainloop iteration at max(sat_rho, n/slots) of the full-device iteration time (beyond
    sat_rho*slots active workgroups the shared memory path is saturated and per-CU throughput
    falls as 1/n; below it, each CU runs at its own speed).  The critical-path ratio
    (sk_path + fix)/dp_path becomes
        (sk_path * u(grid) + fix_gamma * fix) / (ceil(I/g) * (full_waves + u(tail)))
    with u(n) = max(sat_rho, min(n, slots)/slots); fix_gamma scales graph_core's c_fix (the
    partial tile priced at mainloop-byte equivalence).  sat_rho = 1, fix_gamma = 1, split_us = 0
    is graph_core.streamk_from_structure exactly (selftest checks it on every row).

Every input is pinned or validated; a missing, partial or inconsistent record is refused with
its reason, never repaired (phase 2's rules, tools/graph_mag_sk.py).
"""
import argparse
import collections
import csv
import hashlib
import io
import json
import math
import os
import re
import statistics as st
import subprocess
import sys
import tempfile

import numpy as np
from scipy.optimize import least_squares

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_eval as ge  # noqa: E402
import graph_mag_sk as g1  # noqa: E402  (phase 2: kernels, structure, run contract, ID cells)

PT = gc.PT
DATA = os.path.join(PT, "data")
SET2 = os.path.join(DATA, "graph_mag2_sk_idset_gfx942.csv")
CELLS2 = os.path.join(DATA, "graph_mag2_sk_cells_gfx942.csv")
RAW_MANIFEST2 = os.path.join(DATA, "graph_mag2_sk_raw_manifest.txt")
FROZEN2 = os.path.join(PT, "graph", "edits", "graph-mag2-sk-frozen.json")
IDPRED = os.path.join(PT, "graph", "eval", "graph-mag2-sk-id-predictions.csv")
CONST2 = os.path.join(PT, "graph", "graph-mag2-sk-constants.json")
EPRED = os.path.join(PT, "graph", "eval", "graph-mag2-sk-e-predictions.csv")
EDIT_REC = os.path.join(PT, "graph", "edits", "graph-mag2-sk-split-chain-saturation.json")
SPLIT = os.path.join(PT, "graph", "eval", "graph-mag2-split.csv")
MEAS = os.path.join(PT, "graph", "measurements.csv")
RAW2 = os.path.expanduser("~/pt-data/graph-mag-2/sk")         # untracked raw copies
CELLS_TXT2 = os.path.join(RAW2, "cells_sk2.txt")
PROBE_META2 = os.path.join(RAW2, "probe1", "meta.csv")
# pins installed after each record is committed (None: not yet written)
FROZEN2_SHA = "54e8d0c82d3a422451dff3f01803c7e1400329c3d2ca4d52429868504209a640"
IDPRED_SHA = "6990d946b324be3b4486bbc9bcedd4b7fefa2b3a5d9a8edf36ba08c295ed8aa2"
RAW_MANIFEST2_SHA = "ff4e8f60624b99a7c81ef7c033d6ac9569a3a37c44a56dfab3b595be6dc5aec3"
CELLS2_SHA = "95bce63d123f983d385577af07f0f57a636dfe2c7a4d28bd39530844e0e42978"
CONST2_SHA = "f8af43bf9200e4d3c5e9d2602d5985f4f549de59169893120590d70b7debf4a3"

CU = g1.CU
Refused = g1.Refused
sha256, pinned, table = g1.sha256, g1.pinned, g1.table

# ---------------------------------------------------------------------------
# the model: graph_core's Stream-K structure + edits (a) and (b)
# ---------------------------------------------------------------------------
NEW = ("sat_rho", "fix_gamma", "split_us", "eta_dram")
FIT = ("t_fixed_us", "sk_fixed_us", "sk_tile_us") + NEW
# Two predeclared variants (declared before the new cells were timed): A without the DRAM
# first-touch floor (eta_dram = 0, off), B with it.  Selection for E (declared): the variant
# with the lower pooled LOPO median |log| on all Stream-K ID rows (phase 2 + new); a tie goes
# to A (fewer constants).  The per-stratum gate then uses the selected variant's LOPO.
VARIANTS = {"A": FIT[:-1], "B": FIT}
NEUTRAL = {"sat_rho": 1.0, "fix_gamma": 1.0, "split_us": 0.0, "eta_dram": 0.0}
BOUNDS2 = {"t_fixed_us": (0.0, 9.0), "sk_fixed_us": (-2.0, 10.0), "sk_tile_us": (-1.0, 5.0),
           "sat_rho": (0.05, 1.0), "fix_gamma": (0.0, 2.0), "split_us": (0.0, 20.0),
           "eta_dram": (0.2, 1.0)}
STARTS = ({"t_fixed_us": 8.5, "sk_fixed_us": 1.0, "sk_tile_us": 0.0, "sat_rho": 0.99,
           "fix_gamma": 1.0, "split_us": 0.1, "eta_dram": 0.95},
          {"t_fixed_us": 3.0, "sk_fixed_us": 0.0, "sk_tile_us": 0.5, "sat_rho": 0.3,
           "fix_gamma": 0.25, "split_us": 1.0, "eta_dram": 0.6},
          {"t_fixed_us": 6.0, "sk_fixed_us": 2.0, "sk_tile_us": -0.5, "sat_rho": 0.6,
           "fix_gamma": 0.5, "split_us": 3.0, "eta_dram": 0.75})
STRATA = ("W", "P", "C", "S")
NODES = {"sat_rho": "DEVICE_SATURATION (edge active workgroups -> per-CU iteration time; "
                    "corrects TAIL_WAVE_FILL)",
         "fix_gamma": "PARTIAL_TILE_FIXUP (c_fix, the partial tile at mainloop-byte "
                      "equivalence, scaled)",
         "split_us": "SPLIT_CHAIN (node on the k-split edge grid > tiles): split_us per unit "
                     "of the PROXY depth ceil(log2 f), a hypothesis for the EXPOSED cost of the "
                     "fixup chain, not the decoded dependency depth (the compiled _SKFTR0_ owner "
                     "consumes its f-1 peer partials serially; see PROXIES)",
         "eta_dram": "DRAM_FIRST_TOUCH (edge compulsory A+B bytes -> DRAM at eta * peak: the "
                     "first touch of every byte under a cold cache, whatever tier re-reads hit)",
         "t_fixed_us": "KERNEL_FIXED_LATENCY", "sk_fixed_us": "SK_SETUP_COST",
         "sk_tile_us": "PERSISTENT_TILE_OVERHEAD"}


def slots_of(cell):
    return gc.arch_of(cell)["cu"] * max(1, int(cell.get("occupancy") or 1))


def split_depth(cell, sk):
    """(a) the reduction chain depth of a k-split tile: ceil(log2 f), f = grid/tiles from the
    host rule (or the explicit queue edit's parts); 0 when no tile is split along K by more
    than the streaming boundary (grid <= tiles, or whole tiles)."""
    if cell.get("sk_grid") and cell.get("WA") == "queue":
        s = int(cell.get("sk_parts") or 1)
        return math.ceil(math.log2(s)) if s > 1 else 0
    T, G = sk["tiles"], sk["grid_used"]
    if sk["whole"] or G <= T:
        return 0
    return math.ceil(math.log2(G / T))


def compulsory_bytes(cell):
    """A + B bytes read once (graph_core.streamk_structure's `ws`)."""
    M, N, K = int(cell["M"]), int(cell["N"]), int(cell["K"])
    B = int(cell.get("batch", 1) or 1)
    bpe = gc.BPE.get(gc.dtype_of(cell), 2)
    bpe_b = gc.BPE.get(cell.get("dtypeB"), bpe) if cell.get("dtypeB") else bpe
    return (M * K * bpe + N * K * bpe_b) * B


def sat_ratio(cell, sk, rho, gamma):
    """(b) the critical-path ratio with per-wave device saturation (see the module doc)."""
    s = slots_of(cell)
    T, I, G = sk["tiles"], sk["iters"], sk["grid_used"]
    g = max(1, int(sk["gsu_eff"]))

    def u(n):
        return max(rho, min(n, s) / s)
    full, tail = divmod(T * g, s)
    dp = math.ceil(I / g) * (full + (u(tail) if tail else 0.0))
    if sk["whole"]:
        skt = sk["sk_path"] * u(min(G, T))
    else:
        skt = sk["sk_path"] * u(G) + gamma * sk["fix"]
    return skt / dp


def delta2(cell, sk, k, base_us=None, wqs=False):
    """Relative time change of add_node(StreamK) under edits (a) and (b); graph_core's
    streamk_from_structure at NEUTRAL."""
    if sk.get("degraded"):
        return 0.0
    t_fixed = k["t_fixed_us"]
    t_base = base_us or (sk["t_est_us"] + t_fixed)
    work = max(0.05 * t_base, t_base - t_fixed)
    if sk["whole"] and sk["dp_path"] == sk["sk_path"]:
        t_sk = work
    else:
        floor = sk["traffic_sk"] / sk["bw_tier_Bpus"]
        if k.get("eta_dram", 0.0) > 0.0:
            floor = max(floor, compulsory_bytes(cell) /
                        (k["eta_dram"] * gc.arch_of(cell)["dram_gbs"] * 1e3))
        t_sk = max(work * sat_ratio(cell, sk, k["sat_rho"], k["fix_gamma"]), floor)
        t_sk += k["split_us"] * split_depth(cell, sk)
    t_sk += k["sk_tile_us"] * sk["segs"]
    if wqs:
        t_sk += k["ws_probe_us"]
    return (t_sk - work + k["sk_fixed_us"]) / t_base


def logp(cell, sk, k, base_us=None, wqs=False):
    return math.log1p(max(-0.99, delta2(cell, sk, k, base_us, wqs)))


def stratum_of(cell, sk):
    """W / P / C / S as phase 2's set assigns them from graph_core's stratum (W: S0c, S2w;
    P: S2; C: S0b and the degraded S0a; S: S1); G: the GSU-incumbent S4/S4w strata, which no
    Stream-K identification set covers.  An explicit work-queue edit is W when whole, else P."""
    h = sk["stratum"]
    if cell.get("sk_grid") and cell.get("WA") == "queue" and not sk.get("degraded"):
        return "W" if sk["whole"] else "P"
    if h.startswith(("S0a", "S0b")):
        return "C"
    if h.startswith(("S0c", "S2w")):
        return "W"
    if h.startswith("S2 "):
        return "P"
    if h.startswith("S1 "):
        return "S"
    if h.startswith("S4"):
        return "G"
    raise Refused(f"unknown Stream-K stratum {h[:30]!r}")


def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


def phase2_k():
    """The unchanged phase-2 model: phase 1's calibration with the phase-2 Stream-K triple, read
    from graph/graph-mag-sk-constants.json as pinned by phase 2's held-out freeze record."""
    pinned(g1.HELD_EDIT, g1.HELD_EDIT_SHA, os.path.relpath(g1.HELD_EDIT, PT))
    rec = json.load(open(g1.HELD_EDIT))["constants"]
    if sha256(g1.CONST_OUT) != rec["sha256"]:
        raise Refused("phase-2 constants are not the held-out freeze's")
    return dict(g1.phase1_k(), **json.load(open(g1.CONST_OUT))["constants"])


def p3_base():
    """Constants of p3 outside FIT: priors (no Stream-K identification data cover them)."""
    k = dict(g1.prior_k())
    k.update(NEUTRAL)
    return k


# ---------------------------------------------------------------------------
# identification rows: phase 2's 30 cells (pinned, validated by graph_mag_sk.load_cells) and
# this session's new cells
# ---------------------------------------------------------------------------
class IdRow:
    __slots__ = ("cid", "kernel", "prob", "y", "meas", "noise", "base_us", "cell", "sk",
                 "stratum", "src", "inc_valid", "sk3_valid", "aa", "sk_null")


STRUCT_FIELDS = ("tiles", "iters", "grid_used", "whole", "segs", "dp_path", "sk_path", "fix",
                 "fix_bytes", "n_inside", "traffic_sk", "bw_tier_Bpus", "tier", "degraded",
                 "stratum")


def phase2_rows():
    """Phase 2's retained cells through graph_mag_sk.load_cells (pinned table, frozen record,
    set roster, UIDs, floors).  graph_core.py has changed since phase 2's freeze (later sessions
    added nodes), so the file-hash check of the frozen inputs is replaced by a CONTENT check:
    every frozen structural field of every cell must be reproduced exactly by the current
    graph_core (the set file's hash is still checked)."""
    keep = g1.check_frozen_inputs

    def set_only(frozen):
        if sha256(g1.SET) != frozen["inputs"]["set"]["sha256"]:
            raise Refused("phase 2's set changed after its freeze")
    g1.check_frozen_inputs = set_only
    try:
        xs = g1.load_cells()
        fz = {c["cell"]: c for c in g1.load_frozen()["cells"]}
    finally:
        g1.check_frozen_inputs = keep
    kern = {d[0]: d[1] for d in g1.DESIGN}
    vs = {int(p["cell"]): p for p in g1.load_set()}
    ct = {int(c["cell"]): c for c in table(g1.CELLS, g1.CELL_COLS)}
    out = []
    for x in xs:
        r = IdRow()
        r.cid, r.kernel, r.prob = x.cid, kern[x.cid], x.prob
        r.y, r.meas, r.noise, r.base_us = x.y, x.meas, x.noise, x.base_us
        r.inc_valid, r.sk3_valid = vs[x.cid]["inc_valid"], vs[x.cid]["sk3_valid"]
        r.aa = g1.number(ct[x.cid], "aa_null_pct", 0.0)
        r.sk_null = g1.number(ct[x.cid], "sk_null_pct", 0.0)
        _, r.cell, r.sk = g1.structure(r.kernel, *r.prob)
        moved = [f for f in STRUCT_FIELDS if r.sk[f] != fz[x.cid]["structure"][f]]
        if moved:
            raise Refused(f"{x.cid}: current graph_core changes the frozen structure: {moved}")
        r.stratum, r.src = x.stratum, "phase-2"
        if stratum_of(r.cell, r.sk) != r.stratum:
            raise Refused(f"{x.cid}: declared stratum {x.stratum} is not the structural one")
        out.append(r)
    return out


def residuals(rows, k, names, v):
    kk = dict(k)
    for n, val in zip(names, v):
        kk[n] = float(val)
    return np.array([(logp(r.cell, r.sk, kk, r.base_us) - r.y) /
                     math.sqrt(r.noise ** 2 + ge.TAU ** 2) for r in rows])


def fit2(rows, k_base, names=FIT):
    lo = [BOUNDS2[n][0] for n in names]
    hi = [BOUNDS2[n][1] for n in names]
    best = None
    for s0 in STARTS:
        x0 = [min(max(s0[n], BOUNDS2[n][0] + 1e-6), BOUNDS2[n][1] - 1e-6) for n in names]
        res = least_squares(lambda v: residuals(rows, k_base, names, v), x0, bounds=(lo, hi),
                            loss="soft_l1", f_scale=1.0, max_nfev=400)
        if best is None or res.cost < best.cost - 1e-12:
            best = res
    k = dict(k_base)
    for n, val in zip(names, best.x):
        k[n] = float(val)
    at = {n: ("lower" if k[n] <= BOUNDS2[n][0] + 1e-6 else
              "upper" if k[n] >= BOUNDS2[n][1] - 1e-6 else "") for n in names}
    return k, float(best.cost), at


def pct(lp):
    return 100.0 * math.expm1(lp)


def scores(rows, preds_pct):
    ms = [r.meas for r in rows]
    return {"n": len(rows), "zero": float(np.median([mlog(0.0, m) for m in ms])),
            "graph": float(np.median([mlog(p, m) for p, m in zip(preds_pct, ms)]))}


def design_constants(rows=None):
    """Each variant identified on the 30 phase-2 cells only (the design data [D])."""
    rows = rows or phase2_rows()
    base = dict(p3_base(), ws_probe_us=g1.prior_k()["ws_probe_us"])
    return {v: fit2(rows, base, names) for v, names in VARIANTS.items()}


def cmd_design_data(a):
    """[D] the phase-2 cells as design data: the phase-2 model against each variant of the
    edits, in-sample and by phase-2 LOPO, per stratum."""
    rows = phase2_rows()
    k2 = dict(phase2_k(), **NEUTRAL)
    base = dict(p3_base(), ws_probe_us=g1.prior_k()["ws_probe_us"])
    out = {}
    for v, names in VARIANTS.items():
        kd, cost, at = fit2(rows, base, names)
        lo = []
        for r in rows:
            kf, _, _ = fit2([z for z in rows if z.prob != r.prob], base, names)
            lo.append(pct(logp(r.cell, r.sk, kf, r.base_us)))
        print(f"variant {v} design fit [D] (30 phase-2 cells):",
              {n: round(kd[n], 4) for n in names}, "at bound", {n: x for n, x in at.items() if x})
        for s_ in STRATA:
            idx = [i for i, r in enumerate(rows) if r.stratum == s_]
            sel = [rows[i] for i in idx]
            print(f"  {s_}: n={len(sel)} zero {scores(sel, [0.0] * len(sel))['zero']:.4f}  "
                  f"phase-2 {scores(sel, [pct(logp(r.cell, r.sk, k2, r.base_us)) for r in sel])['graph']:.4f}"
                  f"  in-sample "
                  f"{scores(sel, [pct(logp(r.cell, r.sk, kd, r.base_us)) for r in sel])['graph']:.4f}"
                  f"  LOPO {scores(sel, [lo[i] for i in idx])['graph']:.4f}")
        print(f"  pooled: zero {scores(rows, [0.0] * len(rows))['zero']:.4f}  LOPO "
              f"{scores(rows, lo)['graph']:.4f}")
        out[v] = (kd, lo)
    for i, r in enumerate(rows):
        print(f"   {r.cid} {r.stratum} meas {r.meas:+8.2f}  p2 "
              f"{pct(logp(r.cell, r.sk, k2, r.base_us)):+8.2f}  "
              + "  ".join(f"{v} {pct(logp(r.cell, r.sk, out[v][0], r.base_us)):+8.2f} (LOPO "
                          f"{out[v][1][i]:+8.2f})" for v in VARIANTS)
              + f"  depth {split_depth(r.cell, r.sk)}")
    return 0


# ---------------------------------------------------------------------------
# design: the new identification cells (S and P on the five phase-2 kernels)
# ---------------------------------------------------------------------------
# (cell id, kernel, M, N, K, stratum, declared).  Chosen on the CPU before any timing
# (configuration only) by `search`: the first candidate, in its fixed enumeration, that is
# disjoint from every recorded problem and weight pair, gives the declared host stratum, and
# whose kernel is not an E kernel.
DESIGN2 = [
    (201, "K19", 16, 1920, 2176, "S", "f=2 tree"),
    (202, "K14", 16, 1536, 4224, "S", "f=4 tree"),
    (203, "K11", 2, 1920, 6144, "S", "f=3 tree"),
    (204, "K14", 16, 512, 12288, "S", "f=12 parallel"),
    (205, "K11", 2, 832, 16384, "S", "f=8 parallel"),
    (206, "K19", 16, 3840, 6272, "S", "f=6 tree"),
    (207, "K8", 3360, 3680, 384, "P", "ratio>1"),
    (208, "K8", 3360, 3680, 2048, "P", "ratio<1"),
    (209, "K26", 4608, 4992, 640, "P", "ratio>1"),
    (210, "K26", 4608, 4992, 2560, "P", "ratio<1"),
]


def check_disjoint2(design):
    keep = (g1.SET, g1.CELLS)
    g1.SET, g1.CELLS = SET2, CELLS2
    try:
        bad, info = g1.check_disjoint(design)
    finally:
        g1.SET, g1.CELLS = keep
    # phase 2's set and cells files are tracked csvs, scanned above; assert it explicitly
    p2 = {(int(r["M"]), int(r["N"]), int(r["K"])) for r in table(g1.SET)}
    for cid, kern, M, N, K, *_ in design:
        for (m, n, kk) in p2:
            if {(M, N, K), (N, M, K)} & {(m, n, kk)} or {(M, K), (N, K)} & {(m, kk), (n, kk)}:
                bad.append(f"{cid}: overlaps phase-2 cell problem {m}x{n}x{kk}")
    return bad, info


def not_e_kernel(kern):
    """Fail closed: graph_mag2_split.Refused propagates (stop), never read as 'not in E'."""
    import graph_mag2_split as gs
    kd = g1.KERNELS[kern]
    if gs.e_kernel("gfx942", kd[1], kd[5], kd[6], kd[7]):
        raise Refused(f"{kern} shares a key with an E row")
    return True


def expect_ok2(row, sk, cell):
    s, dec = row[5], row[6]
    hs = sk["stratum"]
    if s == "S":
        f = int(dec.split()[0].split("=")[1])
        red = dec.split()[1]
        return (hs.startswith("S1 ") and sk["grid_used"] == f * sk["tiles"] and
                sk["reduction"] == red and not sk["degraded"])
    if s == "P":
        want_lt = dec == "ratio<1"
        return (hs.startswith("S2 ") and not sk["whole"] and not sk["degraded"] and
                (sk["path_ratio"] < 1) == want_lt)
    return False


def cmd_search(a):
    """Configuration-only enumeration (no timing) of candidate sizes for the declared targets."""
    targets = [
        # (kernel, stratum, declared, M, N list, K list)
        ("K19", "S", "f=2 tree", 16, [96 * t for t in range(20, 64)], [128 * i for i in range(16, 33)]),
        ("K14", "S", "f=4 tree", 16, [32 * t for t in range(48, 77)], [128 * i for i in range(32, 48)]),
        ("K11", "S", "f=3 tree", 2, [64 * t for t in range(30, 60)], [256 * i for i in range(24, 40)]),
        ("K14", "S", "f=12 parallel", 16, [32 * t for t in range(16, 26)], [128 * i for i in range(96, 128)]),
        ("K11", "S", "f=8 parallel", 2, [64 * t for t in range(12, 38)], [256 * i for i in range(64, 96)]),
        ("K19", "S", "f=6 tree", 16, [96 * t for t in range(40, 51)], [128 * i for i in range(48, 64)]),
        ("K8", "P", "ratio>1", None, [160 * t for t in range(20, 40)], [32 * i for i in range(12, 24)]),
        ("K8", "P", "ratio<1", None, [160 * t for t in range(20, 40)], [32 * i for i in range(64, 96)]),
        ("K26", "P", "ratio>1", None, [192 * t for t in range(18, 36)], [64 * i for i in range(10, 16)]),
        ("K26", "P", "ratio<1", None, [192 * t for t in range(18, 36)], [64 * i for i in range(40, 64)]),
    ]
    info = None
    picked = []
    for ti, (kern, s, dec, M0, Ns, Ks) in enumerate(targets):
        not_e_kernel(kern)
        found = None
        for K in Ks:
            for N in Ns:
                M = M0 if M0 else N - (g1.KERNELS[kern][5] * 2 if s == "P" else 0)
                if M <= 0:
                    continue
                row = (200 + ti + 1, kern, M, N, K, s, dec)
                try:
                    base, ed, sk = g1.structure(kern, M, N, K)
                except Refused:
                    continue
                if not expect_ok2(row, sk, ed):
                    continue
                if sk["t_est_us"] > 400:
                    continue
                bad, info = check_disjoint2(picked + [row])
                if bad:
                    continue
                found = row
                break
            if found:
                break
        print(target_line(found, ti) if found else f"  target {ti} {kern} {s} {dec}: none")
        if found:
            picked.append(found)
    print("DESIGN2 = [")
    for r in picked:
        print(f"    {r},")
    print("]")
    return 0


def target_line(row, ti):
    _, ed, sk = g1.structure(row[1], row[2], row[3], row[4])
    return (f"  target {ti}: {row} T={sk['tiles']} I={sk['iters']} G={sk['grid_used']} "
            f"red={sk['reduction']} segs={sk['segs']} ratio={sk['path_ratio']:.3f} "
            f"t_est={sk['t_est_us']:.1f} {sk['stratum'][:20]}")


SET_COLS = g1.SET_COLS


def cmd_design(a):
    if os.path.exists(CELLS2):
        raise Refused("timing data exist: the design is frozen")
    if not DESIGN2:
        raise Refused("DESIGN2 is empty")
    if not sha256(g1.SRC_CELLS).startswith(g1.SRC_CELLS_SHA):
        raise Refused("source cells file is not the phase-3 cells942.txt")
    src = {}
    for line in open(g1.SRC_CELLS):
        f = line.rstrip("\n").split("|")
        src[int(f[0])] = f
    bad, info = check_disjoint2(DESIGN2)
    if bad:
        raise Refused("not disjoint: " + "; ".join(bad[:6]))
    rows, lines = [], []
    for row in DESIGN2:
        cid, kern, M, N, K, s, dec = row
        not_e_kernel(kern)
        kd = g1.KERNELS[kern]
        f = src[kd[0]]
        if f[4] != f"MT{kd[5]}x{kd[6]}x{kd[7]}":
            raise Refused(f"{cid}: source cell {kd[0]} is {f[4]}, not the declared kernel")
        base, ed, sk = g1.structure(kern, M, N, K)
        if not expect_ok2(row, sk, ed):
            raise Refused(f"{cid}: structure {sk['stratum'][:30]} G={sk['grid_used']} "
                          f"ratio={sk['path_ratio']:.3f} is not the declared {s} {dec}")
        r = {"cell": cid, "kernel": kern, "src_cell": kd[0], "M": M, "N": N, "K": K,
             "dtype": kd[1] + (("/" + kd[2]) if kd[2] else ""), "transA": kd[3],
             "transB": kd[4], "MT0": kd[5], "MT1": kd[6], "DU": kd[7],
             "GSU_inc": base["GSU_inc"], "stratum": s, "declared": dec,
             "tiles": sk["tiles"], "iters": sk["iters"], "grid": sk["grid_used"],
             "whole": int(sk["whole"]), "segs": sk["segs"], "dp_path": sk["dp_path"],
             "sk_path": sk["sk_path"], "path_ratio": round(sk["path_ratio"], 6),
             "fix": round(sk["fix"], 6),
             "floor_us": round(sk["traffic_sk"] / sk["bw_tier_Bpus"], 4),
             "t_est_us": round(sk["t_est_us"], 4), "host_stratum": sk["stratum"].split(":")[0],
             "probe_complete": "", "probe_why": "not probed"}
        rows.append(r)
        args, nsub = re.subn(r"^-m \d+ -n \d+ -k \d+ ", f"-m {M} -n {N} -k {K} ", f[1])
        if nsub != 1 or f"--transA {kd[3]} --transB {kd[4]} {kd[10]}" not in args:
            raise Refused(f"{cid}: source cell {kd[0]} args are not the declared kernel's")
        lines.append("|".join([str(cid), args, "", f[3], f[4], f[5], ""]))
    write_set(rows)
    os.makedirs(os.path.dirname(a.cells_out), exist_ok=True)
    with open(a.cells_out, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"disjoint from {info['problems']} problems / {info['weights']} weights "
          f"({info['base_files']} pinned files + {info['gfx1201_id_rows']} gfx1201 ID rows + "
          f"{info['tree_rows']} rows of {info['tree_files']} current-tree csvs)")
    print(f"wrote {SET2} ({len(rows)} cells) and {a.cells_out} sha256 "
          f"{sha256(a.cells_out)[:16]}")
    for r in rows:
        print(f"  {r['cell']} {r['kernel']:4s} {r['M']}x{r['N']}x{r['K']} {r['stratum']} "
              f"{r['declared']:14s} T={r['tiles']} I={r['iters']} G={r['grid']} "
              f"segs={r['segs']} ratio={r['path_ratio']:.3f} t_est={r['t_est_us']:.1f} "
              f"{r['host_stratum']}")
    return 0


def write_set(rows):
    with open(SET2, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SET_COLS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def load_set2():
    rows = table(SET2, SET_COLS)
    if [int(r["cell"]) for r in rows] != [d[0] for d in DESIGN2]:
        raise Refused("the set file is not the predeclared DESIGN2")
    for r, d in zip(rows, DESIGN2):
        if (r["kernel"], int(r["M"]), int(r["N"]), int(r["K"]), r["stratum"],
                r["declared"]) != (d[1], d[2], d[3], d[4], d[5], d[6]):
            raise Refused(f"{r['cell']}: set row differs from DESIGN2")
    return rows


def cmd_probe(a):
    if not g1.PROV_RX.match(a.prov):
        raise Refused("malformed PROV line")
    rows = load_set2()
    meta = {}
    for m in table(a.meta):
        if m["cell"] in meta:
            raise Refused(f"duplicate meta row for cell {m['cell']}")
        meta[m["cell"]] = m
    if sorted(meta) != sorted(r["cell"] for r in rows):
        raise Refused("probe meta is not the set's roster")
    for r in rows:
        m = meta[r["cell"]]
        why = []
        if not m.get("args", "").startswith(f"-m {r['M']} -n {r['N']} -k {r['K']} "):
            why.append("probe args are not the cell's problem")
        if m.get("status") != g1.PROBE_STATUS:
            why.append(f"status {str(m.get('status'))[:60]}")
        for f, v in (*g1.RUNNER.items(), *g1.LAUNCH_OK.items()):
            if m.get(f) != v:
                why.append(f"{f}={m.get(f)!r}")
        if m.get("sk3_launched") != m.get("sk3_symbol"):
            why.append("the launched kernel is not the edit's")
        if m.get("sk3_final") != r["grid"]:
            why.append(f"launched grid {m.get('sk3_final')} != structural {r['grid']}")
        if m.get("sk3_tiles") != r["tiles"]:
            why.append(f"tiles {m.get('sk3_tiles')} != structural {r['tiles']}")
        for arm in ("inc", "sk3"):
            if m.get(f"{arm}_valid") not in ("pass", "skipped(size)"):
                why.append(f"{arm} validation {m.get(f'{arm}_valid')!r}")
        for f, g in g1.PROBE_COPY:
            r[g] = m.get(f, "")
        r["probe_complete"] = int(not why)
        r["probe_why"] = "; ".join(why)
        r["probe_prov"] = a.prov.split(" ", 1)[1]
    write_set(rows)
    n = sum(int(r["probe_complete"]) for r in rows)
    print(f"probe: {n}/{len(rows)} complete; {a.prov}")
    for r in rows:
        print(f"  {r['cell']} {r['stratum']} {r['declared']:14s} "
              + ("ok " + f"grid {r['probe_final']} tiles {r['probe_tiles']} skTiles "
                 f"{r['probe_skTiles']} split {r['probe_skSplit']} red {r['probe_reduction']} "
                 f"valid {r['inc_valid']}/{r['sk3_valid']}"
                 if int(r["probe_complete"]) else "REFUSED " + r["probe_why"]))
    return 0


# ---------------------------------------------------------------------------
# freeze (BEFORE timing): the new cells priced by the edits (design constants identified on
# the 30 phase-2 cells only) and by the unchanged phase-2 model
# ---------------------------------------------------------------------------
IDPRED_COLS = ["cell", "kernel", "M", "N", "K", "stratum", "declared", "tiles", "iters", "grid",
               "reduction", "depth", "segs", "path_ratio", "t_est_us",
               "editsA_structure_pct", "editsB_structure_pct", "phase2_structure_pct",
               "anchored_rule"]
BASE_GRID = (0.5, 0.75, 1.0, 1.5, 2.0, 3.0)


def git_head():
    return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                          cwd=PT, check=True).stdout.strip()


def cmd_freeze(a):
    if os.path.exists(CELLS2) or os.path.exists(FROZEN2):
        raise Refused("timing data or a freeze exist: the freeze is written once, first")
    rows = load_set2()
    kds = {v: kd for v, (kd, _, _) in design_constants().items()}
    kp2 = dict(phase2_k(), **NEUTRAL)
    out, cells = [], []
    for r in rows:
        if not int(r["probe_complete"] or 0):
            cells.append({"cell": int(r["cell"]), "priced": False, "why": r["probe_why"]})
            continue
        _, ed, sk = g1.structure(r["kernel"], int(r["M"]), int(r["N"]), int(r["K"]))
        grids = {}
        for v, kd in list(kds.items()) + [("phase2", kp2)]:
            t0 = sk["t_est_us"] + kd["t_fixed_us"]
            grids[v] = {f"{m:g}x_t_est_plus_t_fixed": round(pct(logp(ed, sk, kd, m * t0)), 6)
                        for m in BASE_GRID}
        one = {"cell": int(r["cell"]), "kernel": r["kernel"], "M": r["M"], "N": r["N"],
               "K": r["K"], "stratum": r["stratum"], "declared": r["declared"],
               "tiles": sk["tiles"], "iters": sk["iters"], "grid": sk["grid_used"],
               "reduction": sk["reduction"], "depth": split_depth(ed, sk), "segs": sk["segs"],
               "path_ratio": round(sk["path_ratio"], 6), "t_est_us": round(sk["t_est_us"], 4),
               "editsA_structure_pct": round(pct(logp(ed, sk, kds["A"])), 6),
               "editsB_structure_pct": round(pct(logp(ed, sk, kds["B"])), 6),
               "phase2_structure_pct": round(pct(logp(ed, sk, kp2)), 6),
               "anchored_rule": "log1p(max(-0.99, delta2(cell, structure, constants, base_us)))"
                                " at the measured incumbent time; phase 2 = graph_core."
                                "streamk_from_structure"}
        out.append(one)
        cells.append(dict(one, priced=True, anchored_pct_at=grids,
                          structure={f: sk[f] for f in STRUCT_FIELDS}, probe={f: r[f] for f in (
            "inc_uid", "sk3_uid", "probe_final", "probe_tiles", "probe_skTiles",
            "probe_skSplit", "probe_reduction", "inc_valid", "sk3_valid")}))
    with open(IDPRED, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=IDPRED_COLS, lineterminator="\n")
        w.writeheader()
        for o in out:
            w.writerow(o)
    dg = sha256(IDPRED)
    with open(IDPRED + ".sha256", "w") as fh:
        fh.write(f"{dg}  {os.path.basename(IDPRED)}\n")
    rec = {"schema": "polymorphic-tensile/graph-mag2-sk-frozen/1", "session": "graph-mag-2",
           "edit": "add_node(StreamK) priced with SPLIT_CHAIN (a) and DEVICE_SATURATION (b)",
           "model_commit_parent": git_head(),
           "probe_prov": sorted({r["probe_prov"] for r in rows}),
           "cells_file_sha256": sha256(CELLS_TXT2), "probe_meta_sha256": sha256(PROBE_META2),
           "design_constants": {v: {n: kd[n] for n in FIT + ("ws_probe_us",)}
                                for v, kd in kds.items()},
           "design_identified_on": "the 30 phase-2 Stream-K cells only "
                                   "(data/graph_mag_sk_cells_gfx942.csv, pinned) [D]",
           "variants": {v: list(n) for v, n in VARIANTS.items()},
           "selection_rule_for_E": "after timing: both variants refitted on all Stream-K ID "
                                   "rows (phase 2 + new); the lower pooled LOPO median |log| "
                                   "is used for E (tie: A); per-stratum gate from its LOPO",
           "phase2_constants": {n: kp2[n] for n in ("t_fixed_us", "sk_fixed_us", "sk_tile_us")},
           "anchored_rule": "pred_log = log1p(max(-0.99, delta2(...))) with base_us = the cell's "
                            "measured incumbent time (median of its 12 incumbent calls); "
                            "structure and constants frozen here; the phase-2 model's anchored "
                            "price is graph_core.streamk_from_structure at the same base",
           "inputs": {"set": {"path": os.path.relpath(SET2, PT), "sha256": sha256(SET2)},
                      "predictions": {"path": os.path.relpath(IDPRED, PT), "sha256": dg},
                      "graph_core": {"path": "tools/graph_core.py",
                                     "sha256": sha256(os.path.join(HERE, "graph_core.py"))},
                      "feature_enable": {"path": "tools/feature_enable.py",
                                         "sha256": sha256(os.path.join(HERE,
                                                                       "feature_enable.py"))},
                      "graph_mag_sk": {"path": "tools/graph_mag_sk.py",
                                       "sha256": sha256(os.path.join(HERE, "graph_mag_sk.py"))},
                      "this_tool": {"path": "tools/graph_mag2_sk.py",
                                    "sha256": sha256(os.path.abspath(__file__))}},
           "cells": cells}
    with open(FROZEN2, "w") as fh:
        json.dump(rec, fh, indent=1)
        fh.write("\n")
    print(f"wrote {IDPRED} sha256 {dg} and {FROZEN2} sha256 {sha256(FROZEN2)}")
    for o in out:
        print(f"  {o['cell']} {o['stratum']} {o['declared']:14s} structure arm: A "
              f"{o['editsA_structure_pct']:+8.2f}%  B {o['editsB_structure_pct']:+8.2f}%  "
              f"phase-2 {o['phase2_structure_pct']:+8.2f}%")
    for v, kd in kds.items():
        print(f"  design constants {v}: " + ", ".join(f"{n}={kd[n]:.4g}" for n in VARIANTS[v]))
    return 0


# ---------------------------------------------------------------------------
# manifest and cells (AFTER timing): phase 2's contract, slot by slot
# ---------------------------------------------------------------------------
RAW_TOP2 = ("cells_sk2.txt", "probe1.out", "time1.out")


def manifest_text(raw):
    names = list(RAW_TOP2)
    for d in g1.RAW_DIRS:
        for root, _, files in os.walk(os.path.join(raw, d)):
            names += [os.path.relpath(os.path.join(root, f), raw) for f in files]
    return "".join(f"{sha256(os.path.join(raw, n))}  {n}\n" for n in sorted(names))


def cmd_manifest(a):
    if os.path.exists(RAW_MANIFEST2):
        raise Refused(f"{RAW_MANIFEST2} exists: the manifest is written once")
    text = manifest_text(a.raw)
    with open(RAW_MANIFEST2, "w") as fh:
        fh.write(text)
    print(f"wrote {RAW_MANIFEST2}: {text.count(chr(10))} files, sha256 {sha256(RAW_MANIFEST2)}")
    return 0


def load_frozen2():
    if FROZEN2_SHA is None or IDPRED_SHA is None:
        raise Refused("the freeze is not pinned in this tool yet")
    pinned(FROZEN2, FROZEN2_SHA, os.path.relpath(FROZEN2, PT))
    pinned(IDPRED, IDPRED_SHA, os.path.relpath(IDPRED, PT))
    fz = json.load(open(FROZEN2))
    # graph_core.py is edited by concurrent mechanism work of this session: its hash is
    # recorded, and the price inputs are checked by CONTENT (every frozen structural field of
    # every cell, new_rows); the host grid rule and phase 2's kernel table by hash
    for key in ("feature_enable", "graph_mag_sk"):
        rec = fz["inputs"][key]
        if sha256(os.path.join(PT, rec["path"])) != rec["sha256"]:
            raise Refused(f"{rec['path']} changed after the freeze")
    return fz


def cmd_cells(a):
    if not g1.PROV_RX.match(a.prov):
        raise Refused("malformed PROV line")
    prov = a.prov.split(" ", 1)[1]
    fz = load_frozen2()
    rows = load_set2()
    if {r["probe_prov"] for r in rows} != {prov} or fz["probe_prov"] != [prov]:
        raise Refused("timing provenance differs from the probe's")
    if RAW_MANIFEST2_SHA is None:
        raise Refused("raw manifest not pinned")
    pinned(RAW_MANIFEST2, RAW_MANIFEST2_SHA, os.path.relpath(RAW_MANIFEST2, PT))
    if manifest_text(a.raw) != open(RAW_MANIFEST2).read():
        raise Refused("raw files differ from the manifest")
    for name, key in (("cells_sk2.txt", "cells_file_sha256"),
                      (os.path.join("probe1", "meta.csv"), "probe_meta_sha256")):
        if sha256(os.path.join(a.raw, name)) != fz[key]:
            raise Refused(f"{name} is not the frozen record's")
    probe, _ = g1.read_run(a.raw, g1.PROBE_RUN, rows)
    meta, calls = g1.read_run(a.raw, g1.TIME_RUN, rows)
    out = []
    for i, (r, pm, m) in enumerate(zip(rows, probe, meta)):
        cid = r["cell"]
        row = {f: r[f] for f in ("cell", "kernel", "M", "N", "K", "stratum", "declared")}
        row["prov"], row["run"] = prov, g1.TIME_RUN
        try:
            why = g1.probe_problems(r, pm) or g1.timed_problems(pm, m)
            if why:
                raise Refused("; ".join(why))
            row["n_timings"], row["n_expected"] = int(m["n_timings"]), int(m["n_timings_expected"])
            with open(os.path.join(a.raw, g1.TIME_RUN, "logs", f"cell{cid}.log"), "rb") as fh:
                text = fh.read().decode()
            if "## time " not in text or not text.endswith("\n"):
                raise Refused("log has no timing slots or ends in a partial line")
            head, tail = text[:text.index("## time ")], text[text.index("## time "):]
            if not head.startswith(g1.LOG_STAGES[0] + "\n") or \
                    [ln for ln in head.splitlines() if ln.startswith("## ")] != g1.LOG_STAGES:
                raise Refused("log stages before timing are not discover, summary inc, summary "
                              "sk3 with rc=0")
            c = g1.contrast(g1.slots(r, m, calls[g1.N_SLOTS * i:g1.N_SLOTS * (i + 1)],
                                     tail.splitlines()))
            row["base_us"] = round(c["base_us"], 4)
            row["meas_pct"] = round(100 * c["mean_d"], 4)
            row["min_pct"] = round(100 * c["min_d"], 4)
            row["aa_null_pct"] = round(100 * c["ref_null"], 4)
            row["sk_null_pct"] = round(100 * c["edit_null"], 4)
            row["noise_pct"] = round(max(g1.MIN_FLOOR, 100 * c["ref_null"]), 4)
            row["inc_uid"], row["sk3_uid"] = r["inc_uid"], r["sk3_uid"]
            if 100 * c["ref_null"] > g1.AA_MAX:
                raise Refused(f"A/A spread {100 * c['ref_null']:.2f}% > {g1.AA_MAX}%")
            row["retained"], row["why"] = 1, ""
        except (Refused, OSError, UnicodeDecodeError) as ex:
            row["retained"], row["why"] = 0, str(ex)
        out.append(row)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=g1.CELL_COLS, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for r in out:
        w.writerow(r)
    if os.path.exists(CELLS2):
        if open(CELLS2).read() != buf.getvalue():
            raise Refused("the reduction differs from the committed cells table")
        print("reduction reproduces the committed cells table")
    else:
        with open(CELLS2, "w", newline="") as fh:
            fh.write(buf.getvalue())
    kept = [r for r in out if r["retained"]]
    print(f"{CELLS2}: {len(kept)}/{len(out)} retained; sha256 {sha256(CELLS2)}")
    for r in out:
        print(f"  {r['cell']} {r['stratum']} {r['declared']:14s} "
              + (f"base {r['base_us']:9.2f} us  delta {r['meas_pct']:+8.3f}%  A/A "
                 f"{r['aa_null_pct']:.2f}%" if r["retained"] else f"DROPPED {r['why']}"))
    return 0


def new_rows():
    """The retained new cells (pinned table, validated as phase 2's load_cells does)."""
    fz = load_frozen2()
    if CELLS2_SHA is None:
        raise Refused("cells table not pinned")
    pinned(CELLS2, CELLS2_SHA, os.path.relpath(CELLS2, PT))
    rows = table(CELLS2, g1.CELL_COLS)
    plan = load_set2()
    if [r["cell"] for r in rows] != [p["cell"] for p in plan]:
        raise Refused("the cells table is not the DESIGN2 roster in order")
    fzc = {c["cell"]: c for c in fz["cells"]}
    out = []
    for r, p in zip(rows, plan):
        cid = int(r["cell"])
        for f, g in (("kernel", "kernel"), ("M", "M"), ("N", "N"), ("K", "K"),
                     ("stratum", "stratum"), ("declared", "declared"), ("prov", "probe_prov")):
            if r[f] != p[g]:
                raise Refused(f"{cid}: {f}={r[f]!r} is not the set's {p[g]!r}")
        if r["run"] != g1.TIME_RUN or r["retained"] not in ("0", "1") or \
                (r["retained"] == "1") != (r["why"] == ""):
            raise Refused(f"{cid}: run, retention and reason disagree")
        if r["retained"] != "1":
            continue
        if not fzc.get(cid, {}).get("priced"):
            raise Refused(f"{cid}: retained but not frozen")
        if (r["n_timings"], r["n_expected"]) != (str(g1.N_SLOTS), str(g1.N_SLOTS)) or \
                (r["inc_uid"], r["sk3_uid"]) != (p["inc_uid"], p["sk3_uid"]):
            raise Refused(f"{cid}: incomplete timing or not the probe's UIDs")
        aa = g1.number(r, "aa_null_pct", 0.0)
        if aa > g1.AA_MAX or g1.number(r, "noise_pct") != max(g1.MIN_FLOOR, aa) or \
                g1.number(r, "base_us") <= 0:
            raise Refused(f"{cid}: anchor, A/A null or floor breaks the declared rule")
        x = IdRow()
        x.cid, x.kernel = cid, r["kernel"]
        x.inc_valid, x.sk3_valid = p["inc_valid"], p["sk3_valid"]
        x.aa, x.sk_null = aa, g1.number(r, "sk_null_pct", 0.0)
        x.prob = (int(r["M"]), int(r["N"]), int(r["K"]))
        x.meas, x.base_us = g1.number(r, "meas_pct"), float(r["base_us"])
        if x.meas <= -100:
            raise Refused(f"{cid}: delta at or below -100%")
        x.y = math.log1p(x.meas / 100)
        x.noise = float(r["noise_pct"]) / 100
        _, x.cell, x.sk = g1.structure(x.kernel, *x.prob)
        x.stratum, x.src = r["stratum"], "new"
        moved = [f for f in STRUCT_FIELDS if x.sk[f] != fzc[cid]["structure"][f]]
        if moved:
            raise Refused(f"{cid}: structure differs from the frozen record in {moved}")
        out.append(x)
    return out, fz


def cmd_test(a):
    """The frozen predictions of the new cells against zero (no refit): variants A and B at
    their design constants and the unchanged phase-2 model, anchored and structure arms."""
    rows, fz = new_rows()
    ks = {v: dict(p3_base(), **fz["design_constants"][v]) for v in VARIANTS}
    ks["phase2"] = dict(phase2_k(), **NEUTRAL)
    arms = [f"{v}_{arm}" for v in ks for arm in ("anchored", "structure")]
    res = {"rows": []}
    for x in rows:
        one = {"cell": x.cid, "stratum": x.stratum, "meas_pct": x.meas, "base_us": x.base_us}
        for v, k in ks.items():
            one[f"{v}_anchored"] = round(pct(logp(x.cell, x.sk, k, x.base_us)), 4)
            one[f"{v}_structure"] = round(pct(logp(x.cell, x.sk, k)), 4)
        chk = pct(math.log1p(max(-0.99, gc.streamk_from_structure(x.sk, ks["phase2"], False,
                                                                   x.base_us))))
        if abs(chk - one["phase2_anchored"]) > 1e-3:
            raise Refused(f"{x.cid}: phase-2 price is not graph_core's")
        res["rows"].append(one)
    for key in ("all",) + STRATA:
        sel = [r for r in res["rows"] if key == "all" or r["stratum"] == key]
        if not sel:
            continue
        ms = [r["meas_pct"] for r in sel]
        d = {"n": len(sel), "zero": float(np.median([mlog(0, m) for m in ms])),
             "resolved": sum(1 for m in ms if abs(m) > 1.0)}
        for arm in arms:
            d[arm] = float(np.median([mlog(r[arm], r["meas_pct"]) for r in sel]))
            d[arm + "_sign_right"] = sum(1 for r in sel if abs(r["meas_pct"]) > 1.0 and
                                         math.copysign(1, r[arm]) ==
                                         math.copysign(1, r["meas_pct"]))
        res[key] = d
    for r in res["rows"]:
        print(f"  {r['cell']} {r['stratum']} base {r['base_us']:8.2f} meas {r['meas_pct']:+8.2f}%  "
              + "  ".join(f"{v} {r[v + '_anchored']:+8.2f}" for v in ks)
              + "   (structure " + " ".join(f"{r[v + '_structure']:+8.2f}" for v in ks) + ")")
    for key in ("all",) + STRATA:
        if key in res:
            d = res[key]
            print(f"  {key}: n={d['n']} zero {d['zero']:.4f}  " + "  ".join(
                f"{arm} {d[arm]:.4f} (sign {d[arm + '_sign_right']}/{d['resolved']})"
                for arm in arms))
    return res


# ---------------------------------------------------------------------------
# fit (identification on phase-2 + new Stream-K ID data only), LOPO and the stratum gate
# ---------------------------------------------------------------------------
def lopo_fit(rows, base, names):
    k, cost, at = fit2(rows, base, names)
    lopo, folds = [], []
    for r in rows:
        tr = [z for z in rows if z.prob != r.prob]
        kf, cf, af = fit2(tr, base, names)
        lopo.append(pct(logp(r.cell, r.sk, kf, r.base_us)))
        folds.append({"left_out": r.cid, "src": r.src, "stratum": r.stratum,
                      "problem": list(r.prob), "constants": {n: kf[n] for n in names},
                      "at_bound": {n: x for n, x in af.items() if x}, "pred_pct": lopo[-1],
                      "meas_pct": r.meas})
    return k, cost, at, lopo, folds


def cmd_fit(a):
    if os.path.exists(EPRED):
        raise Refused("the E freeze exists: identification is closed")
    p2 = phase2_rows()
    nw, fz = new_rows()
    rows = p2 + nw
    base = dict(p3_base(), ws_probe_us=g1.prior_k()["ws_probe_us"])
    var = {}
    for v, names in VARIANTS.items():
        k, cost, at, lopo, folds = lopo_fit(rows, base, names)
        insample = [pct(logp(r.cell, r.sk, k, r.base_us)) for r in rows]
        gate = {}
        for s_ in STRATA:
            idx = [i for i, r in enumerate(rows) if r.stratum == s_]
            sel = [rows[i] for i in idx]
            sc_l = scores(sel, [lopo[i] for i in idx])
            gate[s_] = {"n": len(sel), "problems": len({r.prob for r in sel}),
                        "new_cells": sum(1 for r in sel if r.src == "new"),
                        "zero": sc_l["zero"], "lopo": sc_l["graph"],
                        "in_sample": scores(sel, [insample[i] for i in idx])["graph"],
                        "priced": bool(sel) and sc_l["graph"] < sc_l["zero"]}
        gate["G"] = {"n": 0, "problems": 0, "priced": False,
                     "why": "no Stream-K identification data in the GSU-incumbent strata S4/S4w"}
        pooled = scores(rows, lopo)
        var[v] = {"fitted": list(names), "constants": {n: k[n] for n in names},
                  "at_bound": {n: x for n, x in at.items() if x}, "cost": cost,
                  "pooled_lopo": pooled["graph"], "pooled_zero": pooled["zero"],
                  "pooled_in_sample": scores(rows, insample)["graph"], "gate": gate,
                  "folds": folds,
                  "rows": [{"cell": r.cid, "src": r.src, "stratum": r.stratum,
                            "meas_pct": r.meas, "base_us": r.base_us, "fit_pct": round(i_, 4),
                            "lopo_pct": round(l_, 4), "depth": split_depth(r.cell, r.sk)}
                           for r, i_, l_ in zip(rows, insample, lopo)]}
    sel = min(VARIANTS, key=lambda v: (var[v]["pooled_lopo"], v != "A"))
    k = dict(base, **var[sel]["constants"])
    res = {"schema": "polymorphic-tensile/graph-mag2-sk-constants/1", "session": "graph-mag-2",
           "model_commit": git_head(),
           "inputs": {"phase2_cells": {"path": os.path.relpath(g1.CELLS, PT),
                                       "sha256": sha256(g1.CELLS)},
                      "new_cells": {"path": os.path.relpath(CELLS2, PT),
                                    "sha256": sha256(CELLS2)},
                      "frozen": {"path": os.path.relpath(FROZEN2, PT),
                                 "sha256": sha256(FROZEN2)},
                      "this_tool": {"path": "tools/graph_mag2_sk.py",
                                    "sha256": sha256(os.path.abspath(__file__))}},
           "nodes": NODES, "bounds": {n: list(BOUNDS2[n]) for n in FIT},
           "objective": "soft_l1 least squares of (pred_log - meas_log)/sqrt(floor^2 + TAU^2), "
                        "anchored arm, three declared starts, max_nfev 400; LOPO = refit "
                        "without the left-out problem",
           "others": "graph_core priors (graph_core.PRIOR_CONSTANTS); ws_probe_us at its prior "
                     "(no Stream-K identification data cover stealing)",
           "n_rows": len(rows), "n_problems": len({r.prob for r in rows}),
           "selection_rule": "lower pooled LOPO median |log| on all ID rows; tie -> A",
           "selected": sel, "constants": {n: k[n] for n in FIT},
           "ws_probe_us": base["ws_probe_us"], "gate": var[sel]["gate"], "variants": var}
    with open(CONST2, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    for v in VARIANTS:
        d = var[v]
        print(f"variant {v}: " + ", ".join(f"{n}={x:.4g}" for n, x in d["constants"].items())
              + f"  at bound {d['at_bound']}  pooled LOPO {d['pooled_lopo']:.4f} (in-sample "
              f"{d['pooled_in_sample']:.4f}, zero {d['pooled_zero']:.4f})")
        for s_, g in d["gate"].items():
            print(f"   gate {s_}: " + (f"n={g['n']} (new {g['new_cells']}) zero {g['zero']:.4f} "
                                       f"LOPO {g['lopo']:.4f} in-sample {g['in_sample']:.4f} -> "
                                       f"{'PRICED' if g['priced'] else 'abstain'}"
                                       if g["n"] else "no ID data -> abstain"))
    print(f"selected variant {sel}; wrote {CONST2} sha256 {sha256(CONST2)}")
    return 0


# ---------------------------------------------------------------------------
# E freeze: held-out p3 Stream-K prices for every streamk+ws row of E (no measured edit value
# of an E row is read: meas_pct, meas_min_pct, noise_pct, noise_kind and note are blanked
# before graph_core_eval.prepare sees the rows)
# ---------------------------------------------------------------------------
EPRED_COLS = ["mid", "arch", "case", "family", "kind", "wqs", "problem", "solution",
              "macro_key", "host_stratum", "stratum", "gate_priced", "depth", "base_us",
              "p3_anchored_pct", "p3_structure_pct", "p3_gated_anchored_pct",
              "p3_gated_structure_pct", "phase2model_anchored_pct", "refused"]
BLANK = {"meas_pct": "0", "meas_min_pct": "", "noise_pct": "", "noise_kind": "", "note": ""}


def e_rows():
    import graph_mag2_split as gs
    erows = gs.load_e()
    sk_e = [r for r in erows if r["family"] == "streamk+ws"]
    want = {r["mid"]: r for r in sk_e}
    src = table(MEAS)
    fd, tmp = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    try:
        with open(tmp, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(src[0].keys()), lineterminator="\n")
            w.writeheader()
            for r in src:
                if r["mid"] in want:
                    w.writerow(dict(r, **BLANK))
        xs, ledger = ge.prepare(tmp)
    finally:
        os.unlink(tmp)
    got = {x.r["mid"]: x for x in xs}
    return sk_e, got, {l[0]["mid"]: l[1] for l in ledger if l[0]["mid"] not in got}


def cmd_efreeze(a):
    if os.path.exists(EPRED):
        raise Refused(f"{EPRED} exists: the E freeze is written once")
    if CONST2_SHA is None:
        raise Refused("constants not pinned")
    pinned(CONST2, CONST2_SHA, os.path.relpath(CONST2, PT))
    cst = json.load(open(CONST2))
    k = dict(p3_base(), **cst["constants"])
    k["ws_probe_us"] = cst["ws_probe_us"]
    kp2 = dict(phase2_k(), **NEUTRAL)
    gate = cst["gate"]
    sk_e, got, ledger = e_rows()
    out = []
    for e in sk_e:
        row = {"mid": e["mid"], "arch": e["arch"], "case": e["case"], "family": e["family"],
               "problem": e["problem"], "solution": e["solution"], "macro_key": e["macro_key"]}
        x = got.get(e["mid"])
        try:
            if x is None:
                raise Refused(ledger.get(e["mid"], "not priced by graph_core_eval.prepare"))
            if x.kind not in ("sk", "ws") or x.sk is None:
                raise Refused(f"kind {x.kind}: no Stream-K structure")
            cell = x.ce if x.kind == "sk" else x.cb
            s_ = stratum_of(cell, x.sk)
            row.update(kind=x.kind, wqs=int(bool(x.wqs)), host_stratum=x.sk["stratum"][:4].strip(),
                       stratum=s_, depth=split_depth(cell, x.sk),
                       base_us=x.base_us if x.base_us is not None else "")
            if x.kind == "sk":
                pa = logp(cell, x.sk, k, x.base_us, x.wqs)
                ps = logp(cell, x.sk, k, None, x.wqs)
                p2 = math.log1p(max(-0.99, gc.streamk_from_structure(x.sk, kp2, x.wqs,
                                                                      x.base_us)))
            else:
                pa = logp(cell, x.sk, k, x.base_us, True) - logp(cell, x.sk, k, x.base_us, False)
                ps = logp(cell, x.sk, k, None, True) - logp(cell, x.sk, k, None, False)
                p2 = (math.log1p(max(-0.99, gc.streamk_from_structure(x.sk, kp2, True, x.base_us)))
                      - math.log1p(max(-0.99, gc.streamk_from_structure(x.sk, kp2, False,
                                                                        x.base_us))))
            if x.base_us is None:
                raise Refused("no anchor (base time) for the anchored arm")
            on = bool(gate.get(s_, {}).get("priced"))
            row.update(gate_priced=int(on), p3_anchored_pct=round(pct(pa), 6),
                       p3_structure_pct=round(pct(ps), 6),
                       p3_gated_anchored_pct=round(pct(pa), 6) if on else 0.0,
                       p3_gated_structure_pct=round(pct(ps), 6) if on else 0.0,
                       phase2model_anchored_pct=round(pct(p2), 6), refused="")
        except Refused as ex:
            row.update(gate_priced=0, p3_anchored_pct="", p3_structure_pct="",
                       p3_gated_anchored_pct=0.0, p3_gated_structure_pct=0.0,
                       phase2model_anchored_pct="", refused=str(ex)[:120])
        out.append(row)
    with open(EPRED, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=EPRED_COLS, lineterminator="\n", restval="")
        w.writeheader()
        for r in out:
            w.writerow(r)
    dg = sha256(EPRED)
    with open(EPRED + ".sha256", "w") as fh:
        fh.write(f"{dg}  {os.path.basename(EPRED)}\n")
    c = collections.Counter((r["arch"], r.get("stratum", "?"), r["gate_priced"]) for r in out)
    print(f"wrote {EPRED} ({len(out)} rows) sha256 {dg}")
    for kk, v in sorted(c.items()):
        print(f"  {kk}: {v}")
    return 0


# ---------------------------------------------------------------------------
# codex-review-4 R14 (with R10): an identification row is ADMISSIBLE for fit, model choice,
# transfer and score only with validation PASS on BOTH arms; the both-arm floor sensitivity
# drops rows whose max(1%, A/A null, edit null) exceeds 5%.  The f2a9605eb73 E freeze (all
# retained rows, the protocol as first run) stays as the protocol-replay diagnostic.
# ---------------------------------------------------------------------------
CONST_PP = os.path.join(PT, "graph", "graph-mag2-sk-constants-passpass.json")
EPRED_PP = os.path.join(PT, "graph", "eval", "graph-mag2-sk-e-predictions-passpass.csv")
CONST_PP_SHA = "b78811f52e94f396b5ffbd0e2f0ee842fc4e86c1f3e43aba5feeaa7d465070ae"
TWOARM_MAX = 5.0
PROXIES = {
    "split_depth": "ceil(log2 f) with f = grid/tiles is a HYPOTHESIS for the exposed cost of "
                   "the k-split fixup, not the decoded dependency depth: the compiled kernels "
                   "carry _SKFTR0_ (StreamKFixupTreeReduction 0), whose owner workgroup waits on "
                   "and consumes its f-1 peer partials one after another (projects/hipblaslt/"
                   "tensilelite/tensilelite/Components/StreamK.py:1475 and the linear branch "
                   "1708-1806); parallel(DP) reduction converts separately (src/StreamK.cpp "
                   "computeParallelReductionSplit). The host's 'tree' is origami's reduction "
                   "choice for the grid ladder, not a tree in the kernel.",
    "interior_cuts": "graph_core.streamk_structure counts cuts at multiples of L = ceil(T*I/G) "
                     "(n_inside, fix_bytes, segs); the launch distributes the remainder either "
                     "globally (first-extra prefix) or per tile (src/StreamK.cpp:443 "
                     "usePerTileSplit, conditional on the solution's capability and the launch). "
                     "Reviewer R14: cells 201/202/206 have 35/160/213 proxy cuts, 37/183/235 "
                     "global, 20/144/200 per tile; peak segments per tile 1, not 2; 207-210 peak "
                     "2, not 3, under either scheme. Not a captured launch packet.",
    "parallel_transfers": "parallel(DP) cells 204/205 have 176/91 internal cuts (the proxy's "
                          "n_inside) but 192/104 partial transfers including the owners "
                          "(reviewer R14).",
    "use": "No frozen price changes: these quantities enter the prices as proxies (segs via "
           "sk_tile_us, fix_bytes via the tier floor, split depth via split_us) and are labelled "
           "as such; their exact values are not claimed as measured or decoded launch bits."}


def passpass(r):
    return r.inc_valid == "pass" and r.sk3_valid == "pass"


def twoarm_floor(r):
    return max(g1.MIN_FLOOR, r.aa, r.sk_null)


def fit_block(rows, base):
    """Both variants on `rows`: full fit, LOPO, per-stratum gate; the declared A/B rule."""
    var = {}
    for v, names in VARIANTS.items():
        k, cost, at, lopo, folds = lopo_fit(rows, base, names)
        insample = [pct(logp(r.cell, r.sk, k, r.base_us)) for r in rows]
        gate = {}
        for s_ in STRATA:
            idx = [i for i, r in enumerate(rows) if r.stratum == s_]
            sel = [rows[i] for i in idx]
            if not sel:
                gate[s_] = {"n": 0, "problems": 0, "priced": False, "why": "no admissible rows"}
                continue
            sc_l = scores(sel, [lopo[i] for i in idx])
            gate[s_] = {"n": len(sel), "problems": len({r.prob for r in sel}),
                        "new_cells": sum(1 for r in sel if r.src == "new"),
                        "cells": [r.cid for r in sel],
                        "zero": sc_l["zero"], "lopo": sc_l["graph"],
                        "in_sample": scores(sel, [insample[i] for i in idx])["graph"],
                        "priced": sc_l["graph"] < sc_l["zero"]}
        gate["G"] = {"n": 0, "problems": 0, "priced": False,
                     "why": "no Stream-K identification data in the GSU-incumbent strata S4/S4w"}
        pooled = scores(rows, lopo)
        var[v] = {"fitted": list(names), "constants": {n: k[n] for n in names},
                  "at_bound": {n: x for n, x in at.items() if x}, "cost": cost,
                  "pooled_lopo": pooled["graph"], "pooled_zero": pooled["zero"],
                  "pooled_in_sample": scores(rows, insample)["graph"], "gate": gate,
                  "folds": folds,
                  "rows": [{"cell": r.cid, "src": r.src, "stratum": r.stratum,
                            "meas_pct": r.meas, "base_us": r.base_us, "fit_pct": round(i_, 4),
                            "lopo_pct": round(l_, 4), "depth": split_depth(r.cell, r.sk),
                            "twoarm_floor_pct": round(twoarm_floor(r), 4)}
                           for r, i_, l_ in zip(rows, insample, lopo)]}
    sel = min(VARIANTS, key=lambda v: (var[v]["pooled_lopo"], v != "A"))
    return sel, var


def test_summary(rows):
    arms = sorted({k_ for r in rows for k_ in r if k_.endswith(("_anchored", "_structure"))})
    out = {}
    for key in ("all",) + STRATA:
        sel = [r for r in rows if key == "all" or r["stratum"] == key]
        if not sel:
            continue
        ms = [r["meas_pct"] for r in sel]
        d = {"n": len(sel), "cells": [r["cell"] for r in sel],
             "zero": float(np.median([mlog(0, m) for m in ms])),
             "resolved": sum(1 for m in ms if abs(m) > 1.0)}
        for arm in arms:
            d[arm] = float(np.median([mlog(r[arm], r["meas_pct"]) for r in sel]))
            d[arm + "_sign_right"] = sum(1 for r in sel if abs(r["meas_pct"]) > 1.0 and
                                         math.copysign(1, r[arm]) ==
                                         math.copysign(1, r["meas_pct"]))
        out[key] = d
    return out


def cmd_fit_pp(a):
    if os.path.exists(EPRED_PP):
        raise Refused("the pass/pass E freeze exists: identification is closed")
    p2 = phase2_rows()
    nw, fz = new_rows()
    allrows = p2 + nw
    adm = [r for r in allrows if passpass(r)]
    sens = [r for r in adm if twoarm_floor(r) <= TWOARM_MAX]
    base = dict(p3_base(), ws_probe_us=g1.prior_k()["ws_probe_us"])
    sel, var = fit_block(adm, base)
    sel_s, var_s = fit_block(sens, base)
    old = sys.stdout
    sys.stdout = open(os.devnull, "w")
    try:
        test = cmd_test(a)
    finally:
        sys.stdout.close()
        sys.stdout = old
    adm_new = {r.cid for r in nw if passpass(r)}
    res = {"schema": "polymorphic-tensile/graph-mag2-sk-constants/2", "session": "graph-mag-2",
           "model_commit": git_head(),
           "why": "codex-review-4 R14 (with R10): validation PASS on BOTH arms is required for "
                  "every admissible identification fit, model choice, transfer and score; "
                  "refitted before E was scored. Supersedes graph/graph-mag2-sk-constants.json "
                  "(kept with the f2a9605eb73 E freeze as the protocol-replay diagnostic).",
           "admissibility": "inc_valid == sk3_valid == 'pass' at the probe (fe2_run "
                            "--verify_strict); skipped(size) rows are geometry only",
           "inputs": {"phase2_cells": {"path": os.path.relpath(g1.CELLS, PT),
                                       "sha256": sha256(g1.CELLS)},
                      "phase2_set": {"path": os.path.relpath(g1.SET, PT),
                                     "sha256": sha256(g1.SET)},
                      "new_cells": {"path": os.path.relpath(CELLS2, PT),
                                    "sha256": sha256(CELLS2)},
                      "new_set": {"path": os.path.relpath(SET2, PT), "sha256": sha256(SET2)},
                      "frozen": {"path": os.path.relpath(FROZEN2, PT),
                                 "sha256": sha256(FROZEN2)},
                      "this_tool": {"path": "tools/graph_mag2_sk.py",
                                    "sha256": sha256(os.path.abspath(__file__))}},
           "rows": {"retained": len(allrows), "admissible_passpass": len(adm),
                    "excluded_not_passpass": sorted(r.cid for r in allrows if not passpass(r)),
                    "by_stratum": {s_: {"retained": sum(1 for r in allrows if r.stratum == s_),
                                        "passpass": sum(1 for r in adm if r.stratum == s_),
                                        "passpass_new": sum(1 for r in adm if r.stratum == s_
                                                            and r.src == "new")}
                                   for s_ in STRATA}},
           "nodes": NODES, "proxies": PROXIES, "bounds": {n: list(BOUNDS2[n]) for n in FIT},
           "objective": "soft_l1 least squares of (pred_log - meas_log)/sqrt(floor^2 + TAU^2) "
                        "with the legacy floor max(1%, A/A null), anchored arm, three declared "
                        "starts, max_nfev 400; LOPO = refit without the left-out problem",
           "others": "graph_core priors; ws_probe_us at its prior (no Stream-K ID data cover "
                     "stealing)",
           "selection_rule": "lower pooled LOPO median |log| on the admissible rows; tie -> A",
           "selected": sel, "constants": dict(base, **var[sel]["constants"]),
           "ws_probe_us": base["ws_probe_us"], "gate": var[sel]["gate"], "variants": var,
           "sensitivity_twoarm": {
               "rule": f"admissible rows with max(1%, A/A null, edit null) <= {TWOARM_MAX}%",
               "dropped": sorted(r.cid for r in adm if twoarm_floor(r) > TWOARM_MAX),
               "n_rows": len(sens), "selected": sel_s,
               "constants": dict(base, **var_s[sel_s]["constants"]),
               "gate": var_s[sel_s]["gate"],
               "variants": {v: {kk: d[kk] for kk in ("constants", "at_bound", "pooled_lopo",
                                                     "pooled_zero", "pooled_in_sample", "gate")}
                            for v, d in var_s.items()}},
           "frozen_test_passpass": {
               "note": "the frozen predictions of 3ad736bf4c1 scored on the admissible new "
                       "cells only (the 10-cell score is the protocol replay)",
               "summary": test_summary([t for t in test["rows"] if t["cell"] in adm_new]),
               "replay_all_retained": test_summary(test["rows"])}}
    for kk in [k_ for k_ in res["constants"] if k_ not in FIT + ("ws_probe_us",)]:
        res["constants"].pop(kk)
    for kk in [k_ for k_ in res["sensitivity_twoarm"]["constants"]
               if k_ not in FIT + ("ws_probe_us",)]:
        res["sensitivity_twoarm"]["constants"].pop(kk)
    with open(CONST_PP, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    rb = res["rows"]["by_stratum"]
    print("admissible (pass/pass) rows:", len(adm), "of", len(allrows), {
        s_: f"{v['passpass']}/{v['retained']} (new {v['passpass_new']})" for s_, v in rb.items()},
        "excluded", res["rows"]["excluded_not_passpass"])
    for tag, vv, ss in (("PRIMARY pass/pass", var, sel), ("SENSITIVITY two-arm <= 5%", var_s,
                                                          sel_s)):
        print(f"== {tag}: selected {ss}")
        for v in VARIANTS:
            d = vv[v]
            print(f"  variant {v}: " + ", ".join(f"{n}={x:.4g}" for n, x in d["constants"].items())
                  + f"  at bound {d['at_bound']}  pooled LOPO {d['pooled_lopo']:.4f} (in-sample "
                  f"{d['pooled_in_sample']:.4f}, zero {d['pooled_zero']:.4f})")
            for s_, g in d["gate"].items():
                print(f"     gate {s_}: " + (f"n={g['n']} (new {g['new_cells']}) zero "
                                             f"{g['zero']:.4f} LOPO {g['lopo']:.4f} in-sample "
                                             f"{g['in_sample']:.4f} -> "
                                             f"{'PRICED' if g['priced'] else 'abstain'}"
                                             if g["n"] else "no rows -> abstain"))
    ft = res["frozen_test_passpass"]["summary"]
    for key, d in ft.items():
        print(f"  frozen test (pass/pass new) {key}: n={d['n']} zero {d['zero']:.4f}  " + "  ".join(
            f"{arm} {d[arm]:.4f}" for arm in sorted(d) if arm.endswith(("_anchored",
                                                                         "_structure"))))
    print(f"wrote {CONST_PP} sha256 {sha256(CONST_PP)}")
    return 0


EPRED_PP_COLS = EPRED_COLS + ["sens_gate_priced", "sens_p3_anchored_pct", "sens_p3_structure_pct",
                              "sens_p3_gated_anchored_pct", "sens_p3_gated_structure_pct"]


def price_e_one(x, cell, k, kp2):
    if x.kind == "sk":
        pa = logp(cell, x.sk, k, x.base_us, x.wqs)
        ps = logp(cell, x.sk, k, None, x.wqs)
        p2 = math.log1p(max(-0.99, gc.streamk_from_structure(x.sk, kp2, x.wqs, x.base_us)))
    else:
        pa = logp(cell, x.sk, k, x.base_us, True) - logp(cell, x.sk, k, x.base_us, False)
        ps = logp(cell, x.sk, k, None, True) - logp(cell, x.sk, k, None, False)
        p2 = (math.log1p(max(-0.99, gc.streamk_from_structure(x.sk, kp2, True, x.base_us)))
              - math.log1p(max(-0.99, gc.streamk_from_structure(x.sk, kp2, False, x.base_us))))
    return pa, ps, p2


def cmd_efreeze_pp(a):
    if os.path.exists(EPRED_PP):
        raise Refused(f"{EPRED_PP} exists: the pass/pass E freeze is written once")
    if CONST_PP_SHA is None:
        raise Refused("pass/pass constants not pinned")
    pinned(CONST_PP, CONST_PP_SHA, os.path.relpath(CONST_PP, PT))
    cst = json.load(open(CONST_PP))
    k = dict(p3_base(), **cst["constants"])
    ks = dict(p3_base(), **cst["sensitivity_twoarm"]["constants"])
    gate, gate_s = cst["gate"], cst["sensitivity_twoarm"]["gate"]
    kp2 = dict(phase2_k(), **NEUTRAL)
    sk_e, got, ledger = e_rows()
    out = []
    for e in sk_e:
        row = {"mid": e["mid"], "arch": e["arch"], "case": e["case"], "family": e["family"],
               "problem": e["problem"], "solution": e["solution"], "macro_key": e["macro_key"]}
        x = got.get(e["mid"])
        try:
            if x is None:
                raise Refused(ledger.get(e["mid"], "not priced by graph_core_eval.prepare"))
            if x.kind not in ("sk", "ws") or x.sk is None:
                raise Refused(f"kind {x.kind}: no Stream-K structure")
            cell = x.ce if x.kind == "sk" else x.cb
            s_ = stratum_of(cell, x.sk)
            row.update(kind=x.kind, wqs=int(bool(x.wqs)),
                       host_stratum=x.sk["stratum"][:4].strip(), stratum=s_,
                       depth=split_depth(cell, x.sk),
                       base_us=x.base_us if x.base_us is not None else "")
            if x.base_us is None:
                raise Refused("no anchor (base time) for the anchored arm")
            pa, ps, p2 = price_e_one(x, cell, k, kp2)
            qa, qs, _ = price_e_one(x, cell, ks, kp2)
            on = bool(gate.get(s_, {}).get("priced"))
            on_s = bool(gate_s.get(s_, {}).get("priced"))
            row.update(gate_priced=int(on), p3_anchored_pct=round(pct(pa), 6),
                       p3_structure_pct=round(pct(ps), 6),
                       p3_gated_anchored_pct=round(pct(pa), 6) if on else 0.0,
                       p3_gated_structure_pct=round(pct(ps), 6) if on else 0.0,
                       phase2model_anchored_pct=round(pct(p2), 6), refused="",
                       sens_gate_priced=int(on_s), sens_p3_anchored_pct=round(pct(qa), 6),
                       sens_p3_structure_pct=round(pct(qs), 6),
                       sens_p3_gated_anchored_pct=round(pct(qa), 6) if on_s else 0.0,
                       sens_p3_gated_structure_pct=round(pct(qs), 6) if on_s else 0.0)
        except Refused as ex:
            row.update(gate_priced=0, p3_anchored_pct="", p3_structure_pct="",
                       p3_gated_anchored_pct=0.0, p3_gated_structure_pct=0.0,
                       phase2model_anchored_pct="", refused=str(ex)[:120], sens_gate_priced=0,
                       sens_p3_anchored_pct="", sens_p3_structure_pct="",
                       sens_p3_gated_anchored_pct=0.0, sens_p3_gated_structure_pct=0.0)
        out.append(row)
    with open(EPRED_PP, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=EPRED_PP_COLS, lineterminator="\n", restval="")
        w.writeheader()
        for r in out:
            w.writerow(r)
    dg = sha256(EPRED_PP)
    with open(EPRED_PP + ".sha256", "w") as fh:
        fh.write(f"{dg}  {os.path.basename(EPRED_PP)}\n")
    c = collections.Counter((r["arch"], r.get("stratum", "?"), r["gate_priced"]) for r in out)
    print(f"wrote {EPRED_PP} ({len(out)} rows) sha256 {dg}")
    for kk, v in sorted(c.items()):
        print(f"  {kk}: {v}")
    return 0


def cmd_compare_replay(a):
    """Price changes of the pass/pass freeze against the protocol replay (f2a9605eb73), per E
    row; no measured value is read."""
    rows = {}
    for path, cols in ((EPRED, EPRED_COLS), (EPRED_PP, EPRED_PP_COLS)):
        dg = sha256(path)
        if open(path + ".sha256").read() != f"{dg}  {os.path.basename(path)}\n":
            raise Refused(f"{path}: sidecar mismatch")
        rows[path] = {r["mid"]: r for r in table(path, cols)}
    old, new = rows[EPRED], rows[EPRED_PP]
    if sorted(old) != sorted(new):
        raise Refused("the two freezes do not cover the same E rows")
    cols = ("gate_priced", "p3_anchored_pct", "p3_structure_pct", "p3_gated_anchored_pct",
            "p3_gated_structure_pct")
    ch = {c: [m for m in old if old[m][c] != new[m][c]] for c in cols}
    anyc = sorted({m for v in ch.values() for m in v})
    gated = sorted(set(ch["p3_gated_anchored_pct"]) | set(ch["p3_gated_structure_pct"]))
    print(f"rows {len(old)}; changed in any price column {len(anyc)}; gated price changed "
          f"{len(gated)}; gate decision changed {len(ch['gate_priced'])}")
    for c in cols:
        print(f"  {c}: {len(ch[c])} rows")
    for m in gated:
        o, n = old[m], new[m]
        print(f"  {m} {o['arch']} {n['stratum']} gate {o['gate_priced']}->{n['gate_priced']} "
              f"gated anchored {float(o['p3_gated_anchored_pct']):+.3f} -> "
              f"{float(n['p3_gated_anchored_pct']):+.3f}")
    return {"changed_any": len(anyc), "changed_gated": len(gated),
            "gate_changed": len(ch["gate_priced"]), "by_column": {c: len(v) for c, v in ch.items()}}


# ---------------------------------------------------------------------------
# R14 [D]: the predeclared FORECAST-ONLY geometry check (frozen parameters, no refit, no
# score).  Declared and committed before it was computed; see R14D_DECL.
# ---------------------------------------------------------------------------
R14D = os.path.join(PT, "graph", "eval", "graph-mag2-sk-r14-forecast.json")
R14_REVIEWER = {   # reviewer R14's counts (codex-review-4 notes), checked against partition()
    201: {"proxy": 35, "global": 37, "pertile": 20}, 202: {"proxy": 160, "global": 183,
                                                           "pertile": 144},
    206: {"proxy": 213, "global": 235, "pertile": 200},
    204: {"proxy_cuts": 176, "transfers": 192}, 205: {"proxy_cuts": 91, "transfers": 104},
    "peak_segs": {201: 1, 202: 1, 206: 1, 207: 2, 208: 2, 209: 2, 210: 2}}
R14D_DECL = {
    "what": "forecast-only: how far the frozen anchored and structure-arm prices of the ten new "
            "cells move when the proxy geometry of graph_core.streamk_structure is replaced by "
            "the launch partition; parameters frozen, no refit, no score, no E price changes",
    "parameter_sets": "design A and design B (graph/edits/graph-mag2-sk-frozen.json), replay A "
                      "(graph/graph-mag2-sk-constants.json), pass/pass primary and two-arm "
                      "sensitivity (graph/graph-mag2-sk-constants-passpass.json)",
    "partition": "global: origami streamk.hpp static_split first-E mapping (TI//G iterations "
                 "per workgroup, the first TI%G one longer); per tile: src/StreamK.cpp:443 "
                 "usePerTileSplit (tree, grid % tiles == 0, f <= I, I % f != 0; conditional on "
                 "the solution's perTileExtraIters capability, not captured), each tile's I "
                 "iterations over its f workgroups, the first I%f one longer; parallel(DP): "
                 "each tile over f workgroups, every workgroup incl. the owner transfers its "
                 "partial. Scenario 'pertile' uses per tile where the rule applies; 'global' "
                 "never does; others are the same in both",
    "changes": "(seg) segs := peak tile segments of any workgroup; (traffic) traffic_sk += "
               "2*MT0*MT1*ws_bpe (8*MT0*MT1 bytes at ws_bpe 4) x (transfers - proxy interior "
               "cuts n_inside), transfers = interior cuts for tree, T*f for parallel; (both) "
               "the two together. Change in pp = 100 x (delta2(changed) - delta2(frozen "
               "geometry)) at the same t_base: 100 x (sk_tile_us x segment difference + change "
               "of max(work x ratio, floors)) / t_base",
    "held": "fix (c_fix), the split-depth proxy, regime, stratum, slots, ratio inputs and every "
            "coefficient",
    "asserted": "the partition reproduces the reviewer's counts; added bytes never decrease "
                "and removed bytes never increase a price; a floor nonbinding before and after "
                "gives exactly 0",
    "reported": "per cell, arm (anchored at the measured T_base; structure), scenario and set: "
                "the three changes in pp; the largest absolute change per set. Not used for "
                "any price, gate, selection or score"}


def partition(T, I, G, scheme):
    """Workgroup iteration ranges [start, end) over T tiles of I iterations each."""
    if scheme in ("pertile", "parallel"):
        f = G // T
        out = []
        for t in range(T):
            b, e = divmod(I, f)
            s0 = t * I
            for j in range(f):
                n = b + (1 if j < e else 0)
                out.append((s0, s0 + n))
                s0 += n
        return out
    b, e = divmod(T * I, G)
    out, s0 = [], 0
    for w in range(G):
        n = b + (1 if w < e else 0)
        if n:
            out.append((s0, s0 + n))
        s0 += n
    return out


def geometry(T, I, G, scheme):
    ws = partition(T, I, G, scheme)
    cuts = sum(1 for s0, _ in ws if s0 % I)
    peak = max((e - 1) // I - s0 // I + 1 for s0, e in ws)
    transfers = T * (G // T) if scheme == "parallel" else cuts
    return {"cuts": cuts, "peak_segs": peak, "transfers": transfers}


def scheme_of(x, scenario):
    T, I, G = x.sk["tiles"], x.sk["iters"], x.sk["grid_used"]
    if x.sk["reduction"] == "parallel":
        return "parallel"
    if scenario == "pertile" and G > T and G % T == 0 and G // T <= I and I % (G // T):
        return "pertile"
    return "global"


def cmd_r14_forecast(a):
    if os.path.exists(R14D):
        raise Refused(f"{R14D} exists: the forecast is computed once")
    rows, fz = new_rows()
    pinned(CONST2, CONST2_SHA, os.path.relpath(CONST2, PT))
    pinned(CONST_PP, CONST_PP_SHA, os.path.relpath(CONST_PP, PT))
    c2, cpp = json.load(open(CONST2)), json.load(open(CONST_PP))
    sets = {"design_A": dict(p3_base(), **fz["design_constants"]["A"]),
            "design_B": dict(p3_base(), **fz["design_constants"]["B"]),
            "replay_A": dict(p3_base(), **c2["constants"]),
            "passpass_" + cpp["selected"]: dict(p3_base(), **cpp["constants"]),
            "sens_" + cpp["sensitivity_twoarm"]["selected"]:
                dict(p3_base(), **cpp["sensitivity_twoarm"]["constants"])}
    geo, bad = {}, []
    for x in rows:
        T, I, G = x.sk["tiles"], x.sk["iters"], x.sk["grid_used"]
        g = {sc: dict(geometry(T, I, G, scheme_of(x, sc)), scheme=scheme_of(x, sc))
             for sc in ("pertile", "global")}
        g["proxy"] = {"cuts": x.sk["n_inside"], "segs": x.sk["segs"]}
        rv = R14_REVIEWER.get(x.cid, {})
        if "pertile" in rv and (rv["proxy"], rv["global"], rv["pertile"]) != (
                g["proxy"]["cuts"], g["global"]["cuts"], g["pertile"]["cuts"]):
            bad.append(f"{x.cid}: cuts {g} vs reviewer {rv}")
        if "transfers" in rv and (rv["proxy_cuts"], rv["transfers"]) != (
                g["proxy"]["cuts"], g["pertile"]["transfers"]):
            bad.append(f"{x.cid}: transfers {g} vs reviewer {rv}")
        pk = R14_REVIEWER["peak_segs"].get(x.cid)
        if pk is not None and pk != g["pertile"]["peak_segs"]:
            bad.append(f"{x.cid}: peak {g['pertile']['peak_segs']} vs reviewer {pk}")
        geo[x.cid] = g
    if bad:
        raise Refused("partition disagrees with the reviewer's counts: " + "; ".join(bad))
    out = {"schema": "polymorphic-tensile/graph-mag2-sk-r14-forecast/1", "label": "[D]",
           "declaration": R14D_DECL, "geometry": {str(c): g for c, g in geo.items()},
           "cells": [], "max_abs_pp": {}}
    for x in rows:
        mt0, mt1 = int(x.cell["MT0"]), int(x.cell["MT1"])
        per = 2.0 * mt0 * mt1 * int(x.cell.get("ws_bpe") or 4)
        one = {"cell": x.cid, "stratum": x.stratum, "passpass": passpass(x),
               "base_us": x.base_us, "MT": [mt0, mt1], "changes_pp": {}}
        for sc in ("pertile", "global"):
            g = geo[x.cid][sc]
            dseg = g["peak_segs"] - x.sk["segs"]
            dbytes = per * (g["transfers"] - x.sk["n_inside"])
            sk_seg = dict(x.sk, segs=g["peak_segs"])
            sk_tr = dict(x.sk, traffic_sk=x.sk["traffic_sk"] + dbytes)
            sk_both = dict(sk_tr, segs=g["peak_segs"])
            for name, k in sets.items():
                for arm, bu in (("anchored", x.base_us), ("structure", None)):
                    d0 = delta2(x.cell, x.sk, k, bu)
                    ch = {lab: 100.0 * (delta2(x.cell, s_, k, bu) - d0)
                          for lab, s_ in (("seg", sk_seg), ("traffic", sk_tr),
                                          ("both", sk_both))}
                    t_base = bu or (x.sk["t_est_us"] + k["t_fixed_us"])
                    if abs(ch["seg"] - 100.0 * k["sk_tile_us"] * dseg / t_base) > 1e-9:
                        raise Refused(f"{x.cid}: segment change is not sk_tile x diff / t_base")
                    if (dbytes > 0 and ch["traffic"] < -1e-12) or \
                            (dbytes < 0 and ch["traffic"] > 1e-12):
                        raise Refused(f"{x.cid}: traffic change against the sign of the bytes")
                    one["changes_pp"].setdefault(sc, {}).setdefault(name, {})[arm] = {
                        lab: round(v, 6) for lab, v in ch.items()}
                    m = out["max_abs_pp"].setdefault(name, {"pp": 0.0})
                    for lab, v in ch.items():
                        if abs(v) > abs(m["pp"]):
                            out["max_abs_pp"][name] = {"pp": round(v, 6), "cell": x.cid,
                                                       "scenario": sc, "arm": arm,
                                                       "change": lab}
            one.setdefault("delta_segs", {})[sc] = dseg
            one.setdefault("delta_bytes", {})[sc] = dbytes
        out["cells"].append(one)
    with open(R14D, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    for c in out["cells"]:
        for sc in ("pertile", "global"):
            print(f"  {c['cell']} {c['stratum']} {sc:7s} dsegs {c['delta_segs'][sc]:+d} dbytes "
                  f"{c['delta_bytes'][sc]:+9.0f}  " + "  ".join(
                      f"{n}: " + "/".join(f"{c['changes_pp'][sc][n][arm]['both']:+.3f}"
                                          for arm in ("anchored", "structure"))
                      for n in sets))
    for n, m in out["max_abs_pp"].items():
        print(f"  max |change| {n}: {m}")
    print(f"wrote {R14D} sha256 {sha256(R14D)}")
    return 0


# ---------------------------------------------------------------------------
# record: the machine-readable graph edit (after the E freeze)
# ---------------------------------------------------------------------------
OPS = {"a": ["add_node(SPLIT_CHAIN)", "add_edge(der:k_split_depth->SPLIT_CHAIN)",
             "add_edge(perf:SPLIT_CHAIN->TIME)"],
       "a_B": ["add_node(DRAM_FIRST_TOUCH)", "add_edge(der:compulsory_bytes->DRAM_FIRST_TOUCH)",
               "add_edge(perf:DRAM_FIRST_TOUCH->BW_SATURATION)"],
       "b": ["add_node(DEVICE_SATURATION)",
             "add_edge(der:active_workgroups->DEVICE_SATURATION)",
             "add_edge(perf:DEVICE_SATURATION->TAIL_WAVE_FILL)",
             "set_const(PARTIAL_TILE_FIXUP.fix_gamma)"]}
GRAPH_PATH = ("add_node(StreamK) -> host grid rule (feature_enable.sk_grid: grid G, split f = "
              "G/tiles) -> [k-split] SPLIT_CHAIN (ceil(log2 f) levels x split_us) -> TIME; "
              "-> TAIL_WAVE_FILL ratio (sk_path*u(G) + fix_gamma*c_fix)/(ceil(I/g)*(full + "
              "u(tail))) with DEVICE_SATURATION u(n) = max(sat_rho, n/slots) -> TIME; "
              "BW_SATURATION floor (tier traffic; variant B also compulsory A+B bytes at "
              "eta_dram*DRAM, DRAM_FIRST_TOUCH) -> TIME")


PROXY_SOURCES = {
    "linear_fixup": "projects/hipblaslt/tensilelite/tensilelite/Components/StreamK.py:1475 "
                    "(StreamKFixupTreeReduction == 1 branch) and 1708-1806 (else: linear "
                    "reduction; the owner loops over its peers' partials, fixupStep per peer)",
    "per_tile_rule": "projects/hipblaslt/tensilelite/src/StreamK.cpp:443-468 usePerTileSplit",
    "parallel_split": "projects/hipblaslt/tensilelite/src/StreamK.cpp:27 "
                      "computeParallelReductionSplit",
    "global_mapping": "shared/origami/include/origami/streamk.hpp static_split (global first-E "
                      "mapping)",
    "proxy_geometry": "tools/graph_core.py streamk_structure (L = ceil(T*I/G), segs, n_inside, "
                      "fix_bytes = n_inside*2*MT0*MT1*ws_bpe)",
    "reviewer": "codex-review-4 R14 (counts), R10 (two-arm floor), R2 (validation skips), R17 "
                "(design-A/B counterfactual)"}


def cmd_record(a):
    if CONST2_SHA is None or CONST_PP_SHA is None or not os.path.exists(EPRED_PP):
        raise Refused("the record follows the pass/pass E freeze")
    pinned(CONST2, CONST2_SHA, os.path.relpath(CONST2, PT))
    pinned(CONST_PP, CONST_PP_SHA, os.path.relpath(CONST_PP, PT))
    cst, cpp = json.load(open(CONST2)), json.load(open(CONST_PP))
    dg = {}
    for path in (EPRED, EPRED_PP):
        dg[path] = sha256(path)
        if open(path + ".sha256").read() != f"{dg[path]}  {os.path.basename(path)}\n":
            raise Refused(f"{path} does not match its sidecar")
    rows, fz = new_rows()
    old = sys.stdout
    sys.stdout = open(os.devnull, "w")
    try:
        test = cmd_test(a)
        cmp = cmd_compare_replay(a)
    finally:
        sys.stdout.close()
        sys.stdout = old
    sel = cpp["selected"]
    e_pp, e_rp = table(EPRED_PP, EPRED_PP_COLS), table(EPRED, EPRED_COLS)
    ops = OPS["a"] + (OPS["a_B"] if sel == "B" else []) + OPS["b"]
    cells = []
    for x, t in zip(rows, test["rows"]):
        cells.append({"cell": x.cid, "kernel": x.kernel, "problem": list(x.prob),
                      "stratum": x.stratum, "admissible_passpass": passpass(x),
                      "validation": {"incumbent": x.inc_valid, "streamk": x.sk3_valid},
                      "regime": {"tiles": x.sk["tiles"], "iters": x.sk["iters"],
                                 "grid": x.sk["grid_used"], "split_f": round(
                                     x.sk["grid_used"] / x.sk["tiles"], 4),
                                 "proxy_depth": split_depth(x.cell, x.sk),
                                 "proxy_segs": x.sk["segs"],
                                 "proxy_interior_cuts": x.sk["n_inside"],
                                 "slots": slots_of(x.cell), "reduction": x.sk["reduction"],
                                 "host_stratum": x.sk["stratum"].split(":")[0]},
                      "base_us": x.base_us,
                      "predicted_frozen_pct": {k_: t[k_] for k_ in t
                                               if k_.endswith(("_anchored", "_structure"))},
                      "measured_pct": x.meas, "noise_pct": round(100 * x.noise, 4),
                      "twoarm_floor_pct": round(twoarm_floor(x), 4)})

    def ident(c, path, digest, commit, role):
        return {"role": role, "path": os.path.relpath(path, PT), "sha256": digest,
                "commit": commit, "selected": c["selected"], "constants": c["constants"],
                "variants": {v: {kk: d[kk] for kk in ("constants", "at_bound", "pooled_lopo",
                                                      "pooled_zero")}
                             for v, d in c["variants"].items()},
                "gate": c["gate"]}

    def counts(e):
        return dict(collections.Counter(
            f"{r['arch']}|{r['stratum'] or 'refused'}|"
            f"{'priced' if r['gate_priced'] == '1' else 'abstain'}" for r in e))
    r14d = None
    if os.path.exists(R14D):
        f = json.load(open(R14D))
        r14d = {"path": os.path.relpath(R14D, PT), "sha256": sha256(R14D), "label": "[D]",
                "declared_in": a.r14d_commit, "max_abs_pp": f["max_abs_pp"],
                "note": "forecast only: no refit, no score, no price of this record changed"}
    rec = {"schema": "polymorphic-tensile/graph-mag2-sk-edit/2", "session": "graph-mag-2",
           "name": "graph-mag2-sk-split-chain-saturation",
           "edit": {"ops": ops, "graph_path": GRAPH_PATH, "variant_used_for_E": sel},
           "nodes": NODES, "proxies": PROXIES, "proxy_sources": PROXY_SOURCES,
           "touched": {"nodes": ["SPLIT_CHAIN", "DEVICE_SATURATION", "PARTIAL_TILE_FIXUP",
                                 "TAIL_WAVE_FILL", "BW_SATURATION"]
                       + (["DRAM_FIRST_TOUCH"] if sel == "B" else []),
                       "edges": [o for o in ops if o.startswith("add_edge")]},
           "regime": "MI300X (gfx942, 304 CUs), Stream-K (sk3 edit of the incumbent, static "
                     "grid from the host rule) on five incumbents of the scoped feature-enable "
                     "p3 build; strata S (S1 k-split, tiles < CU) and P (S2 partial-tile "
                     "streaming) measured new; W and C from phase 2",
           "admissibility": {"rule": cpp["admissibility"], "why": cpp["why"],
                             "rows": cpp["rows"]},
           "frozen_before_measurement": {
               "commit": a.frozen_commit,
               "files": {os.path.relpath(FROZEN2, PT): FROZEN2_SHA,
                         os.path.relpath(IDPRED, PT): IDPRED_SHA},
               "design_constants": fz["design_constants"],
               "note": "the design constants were identified on all 30 phase-2 cells, nine of "
                       "them skipped(size) on both arms; they are frozen predictions and are "
                       "not refitted"},
           "measured": {"cells": {"path": os.path.relpath(CELLS2, PT), "sha256": CELLS2_SHA},
                        "raw_manifest": {"path": os.path.relpath(RAW_MANIFEST2, PT),
                                         "sha256": RAW_MANIFEST2_SHA}},
           "frozen_test_vs_zero": {"primary_passpass": cpp["frozen_test_passpass"]["summary"],
                                   "replay_all_retained": {k_: v for k_, v in test.items()
                                                           if k_ != "rows"}},
           "identified": {"primary": ident(cpp, CONST_PP, CONST_PP_SHA, a.pp_commit,
                                           "primary (pass/pass, reviewer R14)"),
                          "replay": ident(cst, CONST2, CONST2_SHA, a.replay_commit,
                                          "protocol replay (all retained rows)"),
                          "sensitivity_twoarm": cpp["sensitivity_twoarm"] | {
                              "variants": {v: {kk: d[kk] for kk in ("constants", "pooled_lopo",
                                                                    "pooled_zero")}
                                           for v, d in cpp["sensitivity_twoarm"][
                                               "variants"].items()}},
                          "provenance": "the pass/pass constants' inputs.this_tool digest is "
                                        "the tool of the primary freeze commit with "
                                        "CONST_PP_SHA reset to None; model_commit is the HEAD "
                                        "at fit time (the fit code was not yet committed)"},
           "e_predictions": {
               "primary": {"path": os.path.relpath(EPRED_PP, PT), "sha256": dg[EPRED_PP],
                           "rows": len(e_pp), "commit": a.pp_commit, "priced": counts(e_pp),
                           "sensitivity_columns": "sens_*: the two-arm floor sensitivity fit "
                                                  "and its own gate"},
               "replay": {"path": os.path.relpath(EPRED, PT), "sha256": dg[EPRED],
                          "rows": len(e_rp), "commit": a.e_commit, "priced": counts(e_rp)},
               "primary_vs_replay": cmp},
           "r14_forecast": r14d,
           "cells": cells,
           "evidence": "notes/graph-mag2-sk.md"}
    with open(EDIT_REC, "w") as fh:
        json.dump(rec, fh, indent=1)
        fh.write("\n")
    print(f"wrote {EDIT_REC} sha256 {sha256(EDIT_REC)}")
    return 0


# ---------------------------------------------------------------------------
# selftest: the edits at NEUTRAL are graph_core's price, on every phase-2 cell and E row
# ---------------------------------------------------------------------------
def cmd_selftest(a):
    bad = 0
    k = dict(phase2_k(), **NEUTRAL)
    for r in phase2_rows():
        for bu in (None, r.base_us):
            d0 = gc.streamk_from_structure(r.sk, k, False, bu)
            d1 = delta2(r.cell, r.sk, k, bu)
            if abs(d0 - d1) > 1e-12:
                bad += 1
                print("  phase-2 cell", r.cid, d0, d1)
    sk_e, got, _ = e_rows()
    n = 0
    for e in sk_e:
        x = got.get(e["mid"])
        if x is None:
            continue
        cell = x.ce if x.kind == "sk" else x.cb
        for wqs in (False, True):
            for bu in (None, x.base_us):
                d0 = gc.streamk_from_structure(x.sk, k, wqs, bu)
                d1 = delta2(cell, x.sk, k, bu, wqs)
                n += 1
                if abs(d0 - d1) > 1e-12:
                    bad += 1
                    print("  E row", e["mid"], d0, d1)
    # a known-positive E kernel must be refused as an identification kernel
    import graph_mag2_split as gs
    if not gs.e_kernel("gfx942", "fp8", 16, 64, 16):
        bad += 1
        print("  K12 not reported as an E kernel")
    for kern in g1.KERNELS:
        not_e_kernel(kern)
    print(f"selftest: neutral edits == graph_core on 30 phase-2 cells x 2 arms and {n} E "
          f"evaluations; {'FAIL ' + str(bad) if bad else 'ok'}")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("selftest", "design-data", "search", "freeze", "test", "fit", "e-freeze", "fit-pp",
              "e-freeze-pp", "compare-replay", "r14-forecast"):
        sub.add_parser(n)
    p = sub.add_parser("design")
    p.add_argument("--cells-out", default=CELLS_TXT2)
    p = sub.add_parser("probe")
    p.add_argument("--meta", required=True)
    p.add_argument("--prov", required=True)
    p = sub.add_parser("manifest")
    p.add_argument("--raw", default=RAW2)
    p = sub.add_parser("record")
    p.add_argument("--frozen-commit", required=True)
    p.add_argument("--e-commit", required=True, help="the protocol-replay E freeze commit")
    p.add_argument("--replay-commit", required=True, help="the replay constants commit")
    p.add_argument("--pp-commit", required=True, help="the pass/pass E freeze commit")
    p.add_argument("--r14d-commit", required=True, help="the R14 [D] declaration commit")
    p = sub.add_parser("cells")
    p.add_argument("--prov", required=True)
    p.add_argument("--raw", default=RAW2)
    a = ap.parse_args()
    fn = {"selftest": cmd_selftest, "design-data": cmd_design_data, "search": cmd_search,
          "design": cmd_design, "probe": cmd_probe, "freeze": cmd_freeze,
          "manifest": cmd_manifest, "cells": cmd_cells, "test": cmd_test, "fit": cmd_fit,
          "e-freeze": cmd_efreeze, "record": cmd_record, "fit-pp": cmd_fit_pp,
          "e-freeze-pp": cmd_efreeze_pp, "compare-replay": cmd_compare_replay,
          "r14-forecast": cmd_r14_forecast}[a.cmd]
    try:
        r = fn(a)
        return r if isinstance(r, int) else 0
    except Refused as ex:
        print(f"REFUSED: {ex}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
