#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag2_id.py design                 write the predeclared M1 cell list (set csv)
       graph_mag2_id.py probe [--raw DIR]        parse the probe files, admit non-E incumbents
       graph_mag2_id.py freeze                   frozen M1 predictions (commit BEFORE timing)
       graph_mag2_id.py cells [--raw DIR]        parse the timing files into the cells ledger
       graph_mag2_id.py score                    score the frozen predictions on retained cells
       graph_mag2_id.py check                    re-derive set, probe admission and freeze inputs

Session graph-mag-2, mechanism M1 (notes/graph-mag-2.md section 2): the MALL_RESIDENCY edit of
the USO-clamp camping cost (tools/graph_core.py: r = rho/(rho0*m) when the warm working set fits
the 64 MiB MALL).  New gfx1201 cells, measured with the phase-2 driver unchanged
(bench/gfx1201/graph_mag_id.sh/2, --set data/graph_mag2_m1_set_gfx1201.csv, solution = the
heuristic top-1 under USO=0) and parsed with the phase-2 readers (tools/graph_mag_id.py
parse_probe / parse_time, imported, not copied).

Order (each step refuses unless the previous one's pinned output is in place):
  design -> driver --phase probe -> probe -> freeze (commit) -> driver --phase time --rep 0|1
  -> cells -> score.
Admission: a cell whose incumbent shares a kernel key with the held-out split E
(graph_mag2_split.e_kernel, fail-closed) is dropped at `probe`, before its prediction is frozen,
so E stays kernel-disjoint from every identification set (notes/graph-mag-2.md 1.2).
Frozen arms: `tier` = kappa_camp, rho0, I0 and mall_bw_ratio fitted on the phase-2 retained ID
rows only (phase-2 objective, tools/graph_mag_id.py fit3); `flat` = the phase-2 three-constant
fit on the same rows (mall_bw_ratio = 1).  No E row and no M1 measurement enters either.
"""
import argparse
import collections
import csv
import hashlib
import json
import math
import os
import statistics as st
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from scipy.optimize import least_squares  # noqa: E402

import graph_core as gc  # noqa: E402
import graph_core_eval as ge  # noqa: E402
import graph_mag_id as gm  # noqa: E402
import graph_mag2_split as sp  # noqa: E402

PT = gc.PT
RAW = os.path.expanduser("~/pt-data/graph-mag-2/m1raw")
SET = os.path.join(PT, "data", "graph_mag2_m1_set_gfx1201.csv")
PROBE_CSV = os.path.join(PT, "data", "graph_mag2_m1_probe_gfx1201.csv")
CELLS_CSV = os.path.join(PT, "data", "graph_mag2_m1_cells_gfx1201.csv")
FROZEN = os.path.join(PT, "graph", "edits", "graph-mag2-m1-frozen.json")
SCORE = os.path.join(PT, "graph", "eval", "graph-mag2-m1-score.json")
SET_COLS = ["cell_id", "shape", "M", "N", "K", "batch", "a_type", "b_type", "d_type", "dtype",
            "dtypeB", "bpe_d", "layout", "rho", "rho_band", "token_band", "k_band"]
MALL = 64 * 2 ** 20
FIT4 = ("kappa_camp", "rho0", "I0", "mall_bw_ratio")
M_BOUNDS = (1.0, 20.0)

# ---- the predeclared M1 cells (written before any M1 probe) -------------------------------------
# Tier-crossing pairs: same dtype, N and K (so the same row-phase class K*bpe mod 4 KiB), M chosen
# so that the warm working set batch*(A+B+D) is below (MALL) and above (DRAM) 64 MiB.
# Option-B crossing: (M, K) in {3584, 4096} x {14336, 18944} at N=128 (the two design problems of
# notes/graph-mag-2.md 1.2 are the diagonal; they are not in E).
PAIRS = [  # (dtype, N, K, M_mall, M_dram)
    ("f16", 128, 5632, 4608, 11264), ("f16", 128, 7680, 3072, 9216),
    ("f16", 128, 4096, 6144, 12288), ("f16", 128, 3072, 9728, 15360),
    ("f16", 16, 5632, 4608, 11264), ("f16", 16, 4096, 6144, 12288),
    ("f16", 224, 5632, 4608, 11264), ("f16", 224, 4096, 6144, 12288),
    ("fp8", 128, 8192, 6144, 12288),
]
CROSS = [("f16", 128, 14336, 3584), ("f16", 128, 14336, 4096), ("f16", 128, 18944, 3584),
         ("f16", 128, 18944, 4096)]


class Refused(Exception):
    pass


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def set_row(cid, shape, dt, M, N, K):
    types = {"f16": ("f16", "f16", "f16", 2), "fp8": ("f8", "f8", "f32", 4)}[dt]   # phase-2 types
    cell = {"arch": "gfx1201", "dtype": dt, "M": M, "N": N, "K": K, "batch": 1,
            "bpe_d": types[3]}
    rg = gc.regime(cell)
    return {"cell_id": cid, "shape": shape, "M": M, "N": N, "K": K, "batch": 1,
            "a_type": types[0], "b_type": types[1], "d_type": types[2], "dtype": dt,
            "dtypeB": "", "bpe_d": types[3], "layout": "TN", "rho": f"{rg['rho']:.4f}",
            "rho_band": gc.rho_band(rg["rho"]), "token_band": gc.token_band(N),
            "k_band": gc.k_band(K)}


def design_rows():
    rows = []
    for dt, N, K, mm, md in PAIRS:
        for M, tier in ((mm, "mall"), (md, "dram")):
            rows.append(set_row(f"m1-{dt}-{M}x{N}x{K}", f"tier-{tier}-K{K}", dt, M, N, K))
    for dt, N, K, M in CROSS:
        rows.append(set_row(f"m1-{dt}-{M}x{N}x{K}", f"optb-cross-K{K}", dt, M, N, K))
    return rows


def known_problems():
    """gfx1201 problems already measured: E (structure only) and the phase-2 ID set."""
    e = {(r["M"], r["N"], r["K"]) for r in sp.load_e() if r["arch"] == "gfx1201"}
    p2 = {(r["M"], r["N"], r["K"]) for r in csv.DictReader(open(gm.SET))}
    return e, p2


def cmd_design(a):
    rows = design_rows()
    e, p2 = known_problems()
    for r in rows:
        key = (str(r["M"]), str(r["N"]), str(r["K"]))
        if key in e:
            raise Refused(f"{r['cell_id']}: an E problem")
        if key in p2:
            raise Refused(f"{r['cell_id']}: a phase-2 ID problem")
        ws = gc.regime({"arch": "gfx1201", "dtype": r["dtype"], "M": r["M"], "N": r["N"],
                        "K": r["K"], "bpe_d": r["bpe_d"]})["bytes"]
        want = r["shape"].split("-")[1]
        if want in ("mall", "dram") and (ws <= MALL) != (want == "mall"):
            raise Refused(f"{r['cell_id']}: working set {ws / 2**20:.1f} MiB is not {want}")
    ids = [r["cell_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise Refused("duplicate cell id")
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SET_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {a.out}: {len(rows)} cells")
    return 0


def m1_set():
    rows = list(csv.DictReader(open(SET)))
    if [{k: str(v) for k, v in r.items()} for r in design_rows()] != rows:
        raise Refused(f"{SET} differs from the predeclared design (design_rows)")
    return {r["cell_id"]: r for r in rows}


def parse_probe_v2(path, want):
    """A driver-v2 --phase probe file: header, BUSY none, PROV, the harness's v1 probe grammar,
    EXIT 0.  The v1 reader (graph_mag_id.parse_probe) parses it with the EXIT line removed."""
    txt = open(path).read().splitlines()
    if len(txt) < 4 or txt[-1] != "EXIT 0":
        raise gm.Refused(f"not EXIT 0: {txt[-1][:40] if txt else ''!r}")
    if not gm.HDR2.match(txt[0]) or gm.HDR2.match(txt[0])[12] != gm.DRIVER_TAG:
        raise gm.Refused("not a driver-v2 header")
    if not gm.BUSY_OK.match(txt[1]) or not gm.PROV.match(txt[2]):
        raise gm.Refused("BUSY none / PROV lines missing")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
        fh.write("\n".join(txt[:-1]) + "\n")
        tmp = fh.name
    try:
        d = gm.parse_probe(tmp, want)
    finally:
        os.unlink(tmp)
    d["prov"] = gm.PROV.match(txt[2])[0]
    return d


PROBE_COLS = gm.PROBE_COLS + ["prov", "e_kernel", "admitted"]


def cmd_probe(a):
    cells = m1_set()
    out = []
    for cid, want in cells.items():
        row = {"cell_id": cid}
        try:
            path = os.path.join(a.raw, f"probe_{cid}.txt")
            if not os.path.exists(path):
                raise gm.Refused("no probe file")
            row.update(parse_probe_v2(path, want))
            row["complete"], row["why"] = 1, ""
            ek = sp.e_kernel("gfx1201", want["dtype"], row["MT0"], row["MT1"], row["DU"],
                             row["pin"])
            row["e_kernel"] = int(ek)
            row["admitted"] = int(not ek)
            if ek:
                row["why"] = "incumbent shares a kernel key with E (dropped before the freeze)"
        except gm.Refused as ex:
            row.update({"complete": 0, "why": str(ex), "e_kernel": "", "admitted": 0})
        out.append(row)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=PROBE_COLS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    adm = [r for r in out if r["admitted"]]
    print(f"wrote {a.out}: {sum(1 for r in out if r['complete'])}/{len(out)} complete, "
          f"{len(adm)} admitted")
    for r in out:
        print(f"  {r['cell_id']:24s} pin={r.get('pin', '')!s:6s} "
              f"MT{r.get('MT0', '')}x{r.get('MT1', '')}x{r.get('DU', '')} "
              f"occ={r.get('occupancy', '')} wgm={r.get('wgm', '')} admitted={r['admitted']} "
              f"{r['why']}")
    return 0


def load_probe():
    rows = list(csv.DictReader(open(PROBE_CSV)))
    if [r["cell_id"] for r in rows] != list(m1_set()):
        raise Refused("probe csv: cell list differs from the set")
    return {r["cell_id"]: r for r in rows if r["admitted"] == "1"}


def fit4(rows, k0=None):
    """gm.fit3's objective and bounds with mall_bw_ratio added (log parameter, [1, 20])."""
    k = dict(k0 or ge.untrained())
    k.setdefault("mall_bw_ratio", 1.0)
    s = np.array([math.sqrt(x.noise ** 2 + ge.TAU ** 2) for x in rows])
    y = np.array([x.y for x in rows])
    bounds = dict(ge.BOUNDS, mall_bw_ratio=M_BOUNDS)
    logp = set(ge.LOG_PARAMS) | {"mall_bw_ratio"}

    def unpack(v):
        kk = dict(k)
        for n, val in zip(FIT4, v):
            kk[n] = math.exp(val) if n in logp else float(val)
        return kk

    def resid(v):
        kk = unpack(v)
        return (np.array([gm.pred(x, kk) for x in rows]) - y) / s
    starts = []
    for m0 in (1.5, 4.0):
        x0, lo, hi = [], [], []
        for n in FIT4:
            b = bounds[n]
            v0 = m0 if n == "mall_bw_ratio" else k[n]
            if n in logp:
                x0.append(math.log(min(max(v0, b[0] * 1.01), b[1] * 0.99)))
                lo.append(math.log(b[0]))
                hi.append(math.log(b[1]))
            else:
                x0.append(min(max(v0, b[0] + 1e-6), b[1] - 1e-6))
                lo.append(b[0])
                hi.append(b[1])
        starts.append(x0)
        starts.append([ge.ALT_START.get(n, v) for n, v in zip(FIT4[:3], x0[:3])] + [x0[3]])
    best = None
    for start in starts:
        res = least_squares(resid, start, bounds=(lo, hi), loss="soft_l1", f_scale=1.0,
                            max_nfev=400)
        if best is None or res.cost < best.cost:
            best = res
    kk = unpack(best.x)
    at = {n: ("lower" if kk[n] <= bounds[n][0] * 1.001 + 1e-9 else
              "upper" if kk[n] >= bounds[n][1] * 0.999 - 1e-9 else "") for n in FIT4}
    return kk, float(best.cost), at


def design_constants():
    rows = gm.load_rows()
    flat, cflat, aflat = gm.fit3(rows)
    flat["mall_bw_ratio"] = 1.0
    tier, ctier, atier = fit4(rows)
    keep = ("kappa_camp", "rho0", "I0", "mall_bw_ratio")
    return rows, {"flat": {"constants": {n: flat[n] for n in keep}, "cost": cflat,
                           "at_bound": aflat},
                  "tier": {"constants": {n: tier[n] for n in keep}, "cost": ctier,
                           "at_bound": atier}}, {"flat": flat, "tier": tier}


def cell_pair(setrow, pr):
    base = gm.graph_cell(setrow, pr, "primary")
    return gm.edit_pair(base)


def cmd_freeze(a):
    if os.path.exists(FROZEN):
        raise Refused(f"{FROZEN} exists: a freeze is never regenerated")
    cells, probe = m1_set(), load_probe()
    if not probe:
        raise Refused("no admitted cell")
    p2rows, consts, ks = design_constants()
    out = []
    for cid, sr in cells.items():
        if cid not in probe:
            continue
        b, e = cell_pair(sr, probe[cid])
        sb, se = gc.mechanism_state(b), gc.mechanism_state(e)
        rg = gc.regime(b)
        rec = {"cell_id": cid, "pin": int(probe[cid]["pin"]),
               "kernel_key": f"MT{probe[cid]['MT0']}x{probe[cid]['MT1']}x{probe[cid]['DU']}",
               "ws_mib": round(rg["bytes"] / 2 ** 20, 2), "mall_resident": rg["mall_resident"],
               "rho": round(rg["rho"], 4), "D_g_off": sb["D_g"], "D_g_on": se["D_g"],
               "S_off": sb["S"], "R": sb["R"], "pred_pct": {}}
        for arm, k in ks.items():
            rec["pred_pct"][arm] = round(100 * math.expm1(gm.predict_cell(b, e, k, sb, se)), 4)
        out.append(rec)
    doc = {"schema": "polymorphic-tensile/graph-mag2-m1-frozen/1",
           "edit": {"ops": ["add_node(MALL_RESIDENCY)",
                            "add_edge(der:mall_bytes->MALL_RESIDENCY)",
                            "add_edge(perf:MALL_RESIDENCY->MEMORY_BOUNDNESS)"],
                    "measured_edit": gm.EDIT,
                    "graph_path": "add_node(USO,mode=1) -> clamp:USO1->StaggerU/StaggerUMapping/"
                                  "strideShift -> K_START_SPREAD -> CHANNEL_DIVERSITY -> "
                                  "CHANNEL_CAMPING -> TIME, with MALL_RESIDENCY -> "
                                  "MEMORY_BOUNDNESS -> CHANNEL_CAMPING (r = rho/(rho0*m))"},
           "claims": ["tier pairs (same dtype, N, K): the DRAM member's measured clamp cost "
                      "exceeds the MALL member's (N >= 128: the MALL member within its floor of 0)",
                      "N = 16 MALL members keep a positive cost (r = rho/(rho0*m) still above the "
                      "knee)",
                      "every admitted cell: the tier arm's |log| error <= the flat arm's on the "
                      "median"],
           "inputs": {"set": {"path": os.path.relpath(SET, PT), "sha256": sha256(SET)},
                      "probe": {"path": os.path.relpath(PROBE_CSV, PT),
                                "sha256": sha256(PROBE_CSV)},
                      "phase2_id_ledger": {"path": os.path.relpath(gm.CELLS_CSV, PT),
                                           "sha256": sha256(gm.CELLS_CSV),
                                           "rows": len(p2rows)},
                      "graph_core": {"path": "tools/graph_core.py",
                                     "sha256": sha256(os.path.join(HERE, "graph_core.py"))},
                      "split_E": {"path": os.path.relpath(sp.OUT, PT), "sha256": sp.E_SHA}},
           "constants": consts, "cells": out}
    with open(FROZEN, "w") as fh:
        json.dump(doc, fh, indent=1)
        fh.write("\n")
    print(f"wrote {FROZEN}: {len(out)} cells; tier {consts['tier']['constants']}, "
          f"flat {consts['flat']['constants']}")
    for r in out:
        print(f"  {r['cell_id']:24s} {r['kernel_key']:12s} ws={r['ws_mib']:7.1f} "
              f"mall={int(r['mall_resident'])} D {r['D_g_off']}->{r['D_g_on']} "
              f"tier {r['pred_pct']['tier']:+7.2f}%  flat {r['pred_pct']['flat']:+7.2f}%")
    return 0


def cmd_cells(a):
    cells, probe = m1_set(), load_probe()
    out, lco = [], set()
    for cid, sr in cells.items():
        row = {f: sr[f] for f in ("cell_id", "M", "N", "K", "dtype", "rho_band", "token_band",
                                  "k_band")}
        try:
            if cid not in probe:
                raise gm.Refused("not admitted at probe")
            reps = []
            for rep in (0, 1):
                path = os.path.join(a.raw, f"time_{cid}_rep{rep}.txt")
                if not os.path.exists(path):
                    raise gm.Refused(f"rep {rep} missing")
                reps.append(gm.parse_time(path, sr, rep, probe[cid]))
            if reps[0]["prov"] != reps[1]["prov"]:
                raise gm.Refused("the two processes ran different binaries or libraries (PROV)")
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
                if abs(r["nul"]) > gm.NULL_MAX:
                    why.append(f"rep{i} |median nul| {abs(r['nul']):.2f}% > {gm.NULL_MAX}%")
                if abs(r["pol"]) > gm.NULL_MAX:
                    why.append(f"rep{i} |median pol| {abs(r['pol']):.2f}% > {gm.NULL_MAX}%")
                if r["host"] >= gm.HOST_BOUND:
                    why.append(f"rep{i} host-bound ({r['host']:.2f})")
            if why:
                raise gm.Refused("; ".join(why))
            row["retained"], row["why"] = 1, ""
        except gm.Refused as ex:
            row["retained"], row["why"] = 0, str(ex)
        out.append(row)
    provs = collections.Counter(r["prov"] for r in out if r.get("prov"))
    if len(provs) > 1:
        raise Refused(f"cells were timed against {len(provs)} different builds")
    if len(lco) > 1:
        raise Refused(f"the probes loaded device code from {len(lco)} library directories")
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=gm.CELL_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    kept = [r for r in out if r["retained"]]
    print(f"wrote {a.out}: {len(kept)}/{len(out)} retained")
    for r in out:
        print(f"  {r['cell_id']:24s} {'kept' if r['retained'] else 'DROP'} "
              f"{r.get('delta_pct', '')!s:>9s}% floor {r.get('floor_pct', '')!s:>7s} {r['why']}")
    return 0


def m1_rows():
    """Retained M1 cells as graph_mag_id.IdRow objects (same fields as the phase-2 rows)."""
    cells, probe = m1_set(), load_probe()
    out = []
    for r in csv.DictReader(open(CELLS_CSV)):
        if r["retained"] != "1":
            continue
        cid = r["cell_id"]
        x = gm.IdRow()
        x.cid, x.meas = cid, float(r["delta_pct"])
        x.prob = (r["M"], r["N"], r["K"])
        x.y = math.log1p(x.meas / 100)
        x.noise = float(r["floor_pct"]) / 100
        x.floor, x.ok = True, True
        x.band, x.tband, x.kband, x.dtype = r["rho_band"], r["token_band"], r["k_band"], r["dtype"]
        x.base, x.ed = cell_pair(cells[cid], probe[cid])
        x.sb, x.se = gc.mechanism_state(x.base), gc.mechanism_state(x.ed)
        out.append(x)
    return out


def cmd_score(a):
    fz = json.load(open(FROZEN))
    if fz["inputs"]["set"]["sha256"] != sha256(SET) or \
            fz["inputs"]["probe"]["sha256"] != sha256(PROBE_CSV):
        raise Refused("the freeze was not made on the current set and probe files")
    by_id = {c["cell_id"]: c for c in fz["cells"]}
    rows = m1_rows()
    miss = [x.cid for x in rows if x.cid not in by_id]
    if miss:
        raise Refused(f"retained cells without a frozen prediction: {miss}")
    out = {"frozen": {"path": os.path.relpath(FROZEN, PT), "sha256": sha256(FROZEN)},
           "cells": {"path": os.path.relpath(CELLS_CSV, PT), "sha256": sha256(CELLS_CSV)},
           "arms": {}, "pairs": [], "rows": []}
    for arm in ("tier", "flat"):
        preds = [math.log1p(by_id[x.cid]["pred_pct"][arm] / 100) for x in rows]
        out["arms"][arm] = {"all": gm.score(rows, preds),
                            "tier": gm.by(rows, preds, lambda x: "MALL" if gc.regime(x.base)[
                                "mall_resident"] else "DRAM"),
                            "token_band": gm.by(rows, preds, lambda x: x.tband)}
    meas = {x.cid: x for x in rows}
    for x in rows:
        out["rows"].append({"cell_id": x.cid, "measured_pct": x.meas,
                            "floor_pct": round(100 * x.noise, 4),
                            "tier_pct": by_id[x.cid]["pred_pct"]["tier"],
                            "flat_pct": by_id[x.cid]["pred_pct"]["flat"],
                            "mall_resident": by_id[x.cid]["mall_resident"]})
    for dt, N, K, mm, md in PAIRS:
        a_id, b_id = f"m1-{dt}-{mm}x{N}x{K}", f"m1-{dt}-{md}x{N}x{K}"
        if a_id in meas and b_id in meas:
            xa, xb = meas[a_id], meas[b_id]
            same_kernel = by_id[a_id]["kernel_key"] == by_id[b_id]["kernel_key"]
            gap = xb.meas - xa.meas
            fl = max(100 * xa.noise, 100 * xb.noise)
            out["pairs"].append({"N": N, "K": K, "dtype": dt, "mall": a_id, "dram": b_id,
                                 "same_kernel_key": same_kernel, "mall_pct": xa.meas,
                                 "dram_pct": xb.meas, "gap_pct": round(gap, 4),
                                 "max_floor_pct": round(fl, 4),
                                 "claim_dram_gt_mall": gap > fl})
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    for arm, v in out["arms"].items():
        s = v["all"]
        print(f"{arm:5s} n={s['n']} problems={s['problems']} rho={s['spearman']} "
              f"|log| {s['med_abs_log']:.4f} vs zero {s['zero_med_abs_log']:.4f}")
    for p in out["pairs"]:
        print(f"  pair N={p['N']} K={p['K']} {p['dtype']}: MALL {p['mall_pct']:+.2f}% DRAM "
              f"{p['dram_pct']:+.2f}% gap {p['gap_pct']:+.2f} (floor {p['max_floor_pct']:.2f}) "
              f"same kernel {p['same_kernel_key']} -> claim {p['claim_dram_gt_mall']}")
    return 0


def cmd_check(a):
    m1_set()
    print(f"{SET}: matches the predeclared design ({len(design_rows())} cells)")
    if os.path.exists(PROBE_CSV):
        load_probe()
        print(f"{PROBE_CSV}: cell list matches")
    if os.path.exists(FROZEN):
        fz = json.load(open(FROZEN))
        ok = fz["inputs"]["set"]["sha256"] == sha256(SET) and \
            fz["inputs"]["probe"]["sha256"] == sha256(PROBE_CSV)
        print(f"{FROZEN}: {'inputs match' if ok else 'INPUTS DIFFER'}")
        return 0 if ok else 1
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, out in (("design", SET), ("probe", PROBE_CSV), ("freeze", FROZEN),
                      ("cells", CELLS_CSV), ("score", SCORE), ("check", None)):
        p = sub.add_parser(name)
        if out:
            p.add_argument("--out", default=out)
        if name in ("probe", "cells"):
            p.add_argument("--raw", default=RAW)
    a = ap.parse_args()
    try:
        return {"design": cmd_design, "probe": cmd_probe, "freeze": cmd_freeze,
                "cells": cmd_cells, "score": cmd_score, "check": cmd_check}[a.cmd](a)
    except (Refused, gm.Refused, sp.Refused) as ex:
        print(f"REFUSED: {ex}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
