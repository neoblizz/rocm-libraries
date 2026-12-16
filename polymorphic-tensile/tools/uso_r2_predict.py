#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage: uso_r2_predict.py [--probe-dir DIR] [--out CSV] [--summary]

Graph predictions for session uso-fp8-r2 (Tasks 1, 2, 4), computed from the --phase probe output
of bench/gfx1201/uso_r2_timing.sh BEFORE any timing is run. Probe data is launch CONFIGURATION
(pinned solution, resolved stagger triple), not a performance measurement.

THE EDIT. USO = cut the StaggerU -> K_START_SPREAD edge (graph/graph-delta.json, notes/graph-delta.md):
the host clamp at tensilelite/src/ContractionSolution.cpp (the `uniformSummationOrder() != 0`
block after the TENSILE_FIXED_STAGGERU* overrides) forces (mapping, StaggerU, shift) = 0 and
changes NOTHING else in the launch -- verified per cell by diffing the full TENSILE_DB=0x40
argument dump OFF vs ON (`args_only_stagger_differs` below).

THE STRUCTURAL PREDICTION (frozen model: tools/graph_delta.py, unchanged, no refit):

  su_eff  = device clamp of the resolved StaggerU (graph_delta.effective_su, with the resolved
            stride shift and the kernel's DepthU = MT_K)
  n_drv   = macro-tiles along the axis the resolved mapping indexes (graph_delta.tiles_along)
  S_now   = spread(su_eff, n_drv)            -- distinct K-start offsets in flight
  pred_uso_pct = 0                           if S_now < 2  (stagger already inert: cutting it is free)
               = SPREAD_VALUE_PCT(tokens)    otherwise     (graph_delta.spread_value_pct)

  The ONLY dtype edge in the graph is bpe -> StaggerUStrideShift / device clamp, captured through
  the resolved shift and su_eff. So the model predicts the fp8/bf8 strata cost what f16 costs in
  the same (token band, S class): DTYPE-NEUTRAL. That is the headline testable claim.

COLUMN-ONLY MODE (Task 4, pt/uso-column-mode: pin mapping 0, keep the stagger):
  if mapping already 0 -> identical launch -> pred 0 exactly
  if mapping 1         -> spread S_now -> S_map0 = spread(su_eff, tiles_free0); graph_delta option A:
                          0 if S_map0 >= S_now, else V(tokens) * (1 - (S_map0-1)/(S_now-1))

POLICY (column rule, tokens > MT_N_min=16): pred_pol_pct = pred_uso_pct if POL=1 else 0.
"""
import argparse
import csv
import glob
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import graph_delta as gd  # noqa: E402  (frozen model, reused verbatim)

HDR = re.compile(r"^# shape=(\S+) K=(\d+) N_out=(\d+) tokens=(\d+) a=(\S+) b=(\S+) d=(\S+) pol=(\d)")
HEUR = re.compile(r"^HEUR off=(-?\d+) on=(-?\d+) same=(\d)")
PIN = re.compile(r"^PIN idx=(\d+) ws=(\d+) name=(\S+)")
TRIPLE = re.compile(r"StaggerUMapping: (\d+), StaggerU: (\d+), StaggerUStrideShift: (\d+)")
WGM = re.compile(r"^WGM: (-?\d+)")
IARG = re.compile(r"internalArgs: (?:[0-9a-fA-F]{2} ){4}\((\d+)\)")
GRID = re.compile(r"x g\((\d+), (\d+), (\d+)\)")
MT = re.compile(r"_MT(\d+)x(\d+)x(\d+)_")


def parse_probe(path):
    txt = open(path).read().splitlines()
    d = {}
    m = HDR.match(txt[0])
    if not m:
        return None
    d.update(shape=m[1], K=int(m[2]), N_out=int(m[3]), tokens=int(m[4]), a=m[5], b=m[6], dt=m[7],
             pol=int(m[8]))
    blocks = {"OFF": [], "ON": []}
    cur = None
    for line in txt:
        if line.startswith("HEUR"):
            h = HEUR.match(line)
            d.update(heur_off=int(h[1]), heur_on=int(h[2]), heur_same=int(h[3]))
        elif line.startswith("PIN"):
            p = PIN.match(line)
            d.update(pin=int(p[1]), kernel=p[3])
        elif line.startswith("VALID"):
            d.setdefault("valid", []).append("pass=1" in line)
        elif line == "PROBE_OFF":
            cur = "OFF"
        elif line == "PROBE_ON":
            cur = "ON"
        elif line == "DONE":
            cur = None
        elif cur and not line.startswith("Warning"):
            blocks[cur].append(re.sub(r"0x[0-9a-f]{8,}", "PTR", line))
    d["complete"] = bool(blocks["OFF"]) and bool(blocks["ON"]) and all(d.get("valid", [False]))
    for arm in ("OFF", "ON"):
        for line in blocks[arm]:
            t = TRIPLE.search(line)
            if t:
                d[f"map_{arm}"], d[f"su_{arm}"], d[f"shift_{arm}"] = int(t[1]), int(t[2]), int(t[3])
            w = WGM.match(line)
            if w:
                d[f"wgm_{arm}"] = int(w[1])
            ia = IARG.search(line)
            if ia:
                v = int(ia[1])
                # internalArg0: bits [31:16] stagger group; bits [15:0] GSU (gsuMask) plus the
                # GSUC/GSUWGMRR/NTA/NTB/scalar-alpha flags (ContractionSolution.cpp, the
                # `internalArg0 | (gsuc << 15) | ...` statement in calculateInternalArgs).
                d[f"iarg_low16_{arm}"] = v & 0xFFFF
                d[f"gsu_{arm}"] = v & 0xFF
            g = GRID.search(line)
            if g:
                d[f"grid_{arm}"] = int(g[1]) * int(g[2]) * int(g[3])
    # Everything except the stagger print and the internalArgs word must be identical.
    def strip(bl):
        return [x for x in bl if "StaggerU" not in x and "internalArgs:" not in x]
    # ...and the low 16 bits of internalArg0 (GSU and flags) must match too (reviewer round 4:
    # stripping the whole word would hide a GSU/flag change).
    d["args_only_stagger_differs"] = int(strip(blocks["OFF"]) == strip(blocks["ON"])
                                         and d.get("iarg_low16_OFF") == d.get("iarg_low16_ON")
                                         and "iarg_low16_OFF" in d)
    return d


def predict(d):
    mt = MT.search(d.get("kernel", ""))
    mt_m, mt_n, mt_k = (int(x) for x in mt.groups())
    M, N, K = d["N_out"], d["tokens"], d["K"]
    t0, t1 = -(-M // mt_m), -(-N // mt_n)
    su, sh, mp = d["su_OFF"], d["shift_OFF"], d["map_OFF"]
    # Resolve GSU BEFORE the device clamp: the clamp counts K-loop iterations per split.
    su_eff = gd.effective_su(su, sh, K, mt_k, gsu=max(1, d.get("gsu_OFF", 1))) if su else 0
    s_now = gd.spread(su_eff, gd.tiles_along(mp, t0, t1, 1))
    s_map0 = gd.spread(su_eff, gd.tiles_along(0, t0, t1, 1))
    v = gd.spread_value_pct(N)
    pred_uso = v if s_now >= 2 else 0.0
    if mp == 0 or s_now < 2:
        pred_col = 0.0
    elif s_map0 >= s_now:
        pred_col = 0.0
    else:
        pred_col = round(v * (1 - (s_map0 - 1) / max(1.0, s_now - 1)), 2)
    # Axis the shipped launch can break (graph_delta.classify logic).
    broken = "none"
    if s_now >= 2:
        broken = "row" if mp == 0 else ("col" if mp == 1 else "other")
    return dict(gsu=d.get("gsu_OFF", ""), mt=f"{mt_m}x{mt_n}x{mt_k}", tiles_m=t0, tiles_n=t1, su_eff=su_eff, s_now=s_now,
                s_map0=s_map0, axis_at_risk=broken, band_value_pct=v,
                pred_uso_pct=pred_uso, pred_pol_pct=pred_uso if d["pol"] else 0.0,
                pred_colmode_pct=pred_col,
                # mapping 1 on an axis with one tile is inert (S=1); pinning mapping 0 then ADDS
                # spread 1 -> S_map0. graph_delta prices that 0 (no loss, option A); a gain of up to
                # -V/(1+V) is possible and the reuse term can flip its sign (graph-delta 3.1).
                colmode_adds_spread=int(mp == 1 and s_now < 2 and s_map0 >= 2))


def gm(vals):
    return (math.exp(sum(math.log1p(x / 100) for x in vals) / len(vals)) - 1) * 100 if vals else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe-dir", default=os.path.expanduser("~/pt-data/uso-fp8-r2/timing"))
    ap.add_argument("--out", default="")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    rows = []
    for p in sorted(glob.glob(os.path.join(a.probe_dir, "probe_*.txt"))):
        d = parse_probe(p)
        if not d or not d["complete"] or "su_OFF" not in d:
            print(f"incomplete: {os.path.basename(p)}", file=sys.stderr)
            continue
        d.update(predict(d))
        d["stratum"] = f"{d['a']}/{d['b']}->{d['dt']}"
        rows.append(d)
    cols = ["stratum", "shape", "K", "N_out", "tokens", "pol", "heur_off", "heur_on", "heur_same", "pin",
            "gsu", "mt", "tiles_m", "tiles_n", "map_OFF", "su_OFF", "shift_OFF", "su_eff", "s_now", "s_map0",
            "map_ON", "su_ON", "args_only_stagger_differs", "axis_at_risk", "band_value_pct",
            "pred_uso_pct", "pred_pol_pct", "pred_colmode_pct", "colmode_adds_spread"]
    out = open(a.out, "w") if a.out else sys.stdout
    w = csv.DictWriter(out, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow(r)
    if a.summary:
        f = sys.stderr if not a.out else sys.stdout
        print("\nstratum,tokens,n,pred_uso_geomean,inert(S<2),map1,pred_colmode_geomean", file=f)
        for s in sorted({r["stratum"] for r in rows}):
            for t in sorted({r["tokens"] for r in rows}):
                sel = [r for r in rows if r["stratum"] == s and r["tokens"] == t]
                if sel:
                    print(f"{s},{t},{len(sel)},{gm([r['pred_uso_pct'] for r in sel]):+.2f},"
                          f"{sum(r['s_now'] < 2 for r in sel)},{sum(r['map_OFF'] == 1 for r in sel)},"
                          f"{gm([r['pred_colmode_pct'] for r in sel]):+.2f}", file=f)
            sel = [r for r in rows if r["stratum"] == s]
            print(f"{s},ALL,{len(sel)},{gm([r['pred_uso_pct'] for r in sel]):+.2f},"
                  f"{sum(r['s_now'] < 2 for r in sel)},{sum(r['map_OFF'] == 1 for r in sel)},"
                  f"{gm([r['pred_colmode_pct'] for r in sel]):+.2f}  pol={gm([r['pred_pol_pct'] for r in sel]):+.2f}",
                  file=f)


if __name__ == "__main__":
    main()
