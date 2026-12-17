#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag2_fill.py design                 write the predeclared M2 problem list
       graph_mag2_fill.py probe [--raw DIR]        parse the split-driver probes, admit non-E pins
       graph_mag2_fill.py constants                identify the M2 constants on the phase-2 split ID
                                                   cells (writes graph/graph-mag2-fill-constants.json)
       graph_mag2_fill.py freeze                   frozen M2 predictions (commit BEFORE timing)
       graph_mag2_fill.py manifest [--raw DIR]     digest of every raw file, written once after timing
       graph_mag2_fill.py cells [--raw DIR]        the phase-2 reduction of every problem x arm
       graph_mag2_fill.py score                    score the frozen predictions

Session graph-mag-2, mechanism M2 (notes/graph-mag-2.md section 4): GRID_FILL, the fill gain of a
runtime K-split on an UNDER-FILLED grid (tools/graph_core.py: W = min(tiles x GSU, resident
window); compute fill f_c = min(1, W/CUs), memory fill f_m = min(1, W*fill_bw_frac/CUs)).
Measured with the phase-2 split driver unchanged (bench/gfx1201/graph_mag_split.sh/1: arms base
uso1 s2 s4 s8 on the heuristic top-1 pinned by index, 12 mirrored slots, 4 repeats) and parsed
with the phase-2 split readers (tools/graph_mag_split.py, imported; this module only points them
at this experiment's files, its own freeze time, PROV and pins, each read from this experiment's
own committed probe table).
Admission: a problem whose pin shares a kernel key with the held-out split E
(graph_mag2_split.e_kernel, fail closed) is dropped at `probe`, before the freeze.
Arms frozen per problem x arm (each against base, structure: no measured time enters):
  nofill   = graph_core with GRID_FILL off (fill_bw_frac 0); split constants (split_wg_cost,
             reduce_eff, launch_us) identified on the phase-2 split cells;
  fill_cu  = GRID_FILL with compute fill on CUs (f_c = min(1, W/64)); fill_bw_frac identified
             jointly with the split constants on the same cells;
  fill_wgp = GRID_FILL with compute fill on WGPs (WGP mode: f_c = min(1, W*cover/32)); same fit.
Camping constants in every arm: the M1 `flat` arm (the phase-2 ID triple, mall_bw_ratio 1), the
basis the phase-2 split constants were identified on; M1 found no tier magnitude gain (R15).
No E row and no M2 measurement enters any arm.
"""
import argparse
import contextlib
import csv
import hashlib
import json
import math
import os
import re
import statistics as st
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from scipy.optimize import least_squares  # noqa: E402

import graph_core as gc  # noqa: E402
import graph_core_eval as ge  # noqa: E402
import graph_mag_split as gs  # noqa: E402
import graph_mag2_split as sp  # noqa: E402

PT = gc.PT
RAW = os.path.expanduser("~/pt-data/graph-mag-2/m2raw")
SET = os.path.join(PT, "data", "graph_mag2_m2_set_gfx1201.csv")
PROBE_CSV = os.path.join(PT, "data", "graph_mag2_m2_probe_gfx1201.csv")
MANIFEST = os.path.join(PT, "data", "graph_mag2_m2_raw_manifest.txt")
CELLS_CSV = os.path.join(PT, "data", "graph_mag2_m2_cells_gfx1201.csv")
CONST_OUT = os.path.join(PT, "graph", "graph-mag2-fill-constants.json")
FROZEN = os.path.join(PT, "graph", "edits", "graph-mag2-m2-frozen.json")
SCORE = os.path.join(PT, "graph", "eval", "graph-mag2-m2-score.json")
M1_FROZEN = os.path.join(PT, "graph", "edits", "graph-mag2-m1-frozen.json")
M1_FROZEN_SHA = None        # read from git at use: the committed M1 freeze (c7fa8405e8d)
PROBLEMS = [(1024, 128, 16384), (1536, 128, 14336), (2048, 128, 11008), (1280, 64, 16384),
            (1024, 256, 12288), (1024, 128, 40960), (2048, 128, 24576), (3584, 128, 8192),
            # batch 2, predeclared after the batch-1 probe admitted 5/8 (3 pins share an E kernel
            # key) and before any M2 timing: more under-filled problems on other incumbents
            (768, 128, 16384), (1280, 128, 12288), (1792, 64, 14336), (2560, 128, 10240),
            (1536, 256, 8192), (2048, 64, 16384), (1024, 192, 14336), (512, 256, 24576)]
SET_COLS = ["cell_id", "M", "N", "K", "dtype", "layout", "ws_g2_mib", "ws_g4_mib", "ws_g8_mib",
            "l2_onset_g"]
FIT = ("split_wg_cost", "reduce_eff", "launch_us", "fill_bw_frac")
ARMS = {"nofill": (FIT[:3], 0.0), "fill_cu": (FIT, 0.0), "fill_wgp": (FIT, 1.0)}
WG_RE = re.compile(r"_WG(\d+)_(\d+)_(\d+)_")
WS_RE = re.compile(r"_WS(32|64)_")
FILL_BOUNDS = (0.25, 16.0)
UID_RE = re.compile(r"^    --Solution UID:   (\S+)$")
NAME_RE = re.compile(r"^    --Solution name:  (\S+?)( \(Custom tuning: GSU: (\d+)\))?$")
IDX_RE = re.compile(r"^    --Solution index: (\d+)$")


class Refused(Exception):
    pass


def cid(p):
    return f"m2-f16-{p[0]}x{p[1]}x{p[2]}"


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def committed(path):
    """The file is tracked and identical to HEAD (a pin by git, not by a constant)."""
    rel = os.path.relpath(path, os.path.dirname(PT))
    try:
        subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=os.path.dirname(PT),
                       check=True, capture_output=True)
        d = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel],
                           cwd=os.path.dirname(PT))
    except subprocess.CalledProcessError:
        return False
    return d.returncode == 0


def point_phase2_readers(freeze_ts=None, prov=None, pins=None):
    """Aim the imported phase-2 split readers at this experiment (see `aimed` to restore)."""
    gs.RAW, gs.SET, gs.PROBE_CSV, gs.PROBLEMS, gs.cid = RAW, SET, PROBE_CSV, PROBLEMS, cid
    gs.MANIFEST = MANIFEST
    if freeze_ts:
        gs.FREEZE_TS = freeze_ts
    if prov:
        gs.PROV_PIN = prov
    if pins:
        gs.PIN_UID = {int(i): u for i, (u, _) in pins.items()}
        gs.SOLNAME_SHA = {int(i): h for i, (_, h) in pins.items()}


GS_STATE = ("RAW", "SET", "PROBE_CSV", "PROBLEMS", "cid", "MANIFEST", "MANIFEST_SHA",
            "FREEZE_TS", "PROV_PIN", "PIN_UID", "SOLNAME_SHA", "set_rows", "load_probe")


@contextlib.contextmanager
def aimed(manifest_sha):
    """The phase-2 split readers aimed at the ADMITTED M2 problems, this experiment's freeze
    time, PROV, pins and raw manifest; every reader global is restored on exit, so phase-2
    split reads before or after are unaffected."""
    saved = {n: getattr(gs, n) for n in GS_STATE}
    try:
        fz = frozen()
        keep = load_probe()
        provs = {r["prov"] for r in keep.values()}
        if len(provs) != 1:
            raise Refused("probe table holds more than one PROV")
        point_phase2_readers(freeze_ts=fz["freeze_ts"], prov=provs.pop(),
                             pins=pins_from_probe())
        gs.MANIFEST_SHA = manifest_sha
        cells = gs.set_rows()                           # checks the full predeclared list
        gs.PROBLEMS = [p for p in PROBLEMS if cid(p) in keep]
        gs.load_probe = lambda path=None: keep          # admitted problems only
        gs.set_rows = lambda: {c: r for c, r in cells.items() if c in keep}
        yield
    finally:
        for n, v in saved.items():
            setattr(gs, n, v)


def cmd_design(a):
    e = {(r["M"], r["N"], r["K"]) for r in sp.load_e() if r["arch"] == "gfx1201"}
    old = {(r["M"], r["N"], r["K"]) for r in csv.DictReader(open(gs.SET))}
    rows = []
    for p in PROBLEMS:
        key = tuple(str(x) for x in p)
        if key in e or key in old:
            raise Refused(f"{p}: an E or phase-2 split problem")
        M, N, K = p
        rows.append({"cell_id": cid(p), "M": M, "N": N, "K": K, "dtype": "f16", "layout": "TN",
                     **{f"ws_g{g}_mib": round(gs.workspace(M, N, g) / 2 ** 20, 2)
                        for g in gs.GS},
                     "l2_onset_g": gs.tier_onset(M, N)})
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SET_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {a.out}: {len(rows)} problems")
    return 0


def heur_pin(lines):
    """Index, compiled UID and name digest the probe's HEUR call listed (trusted on first use;
    every later call must repeat them: graph_mag_split.call_check)."""
    blk = lines[lines.index("== HEUR"):]
    blk = blk[:next(i for i, x in enumerate(blk) if x.startswith("RC "))]
    ix = [IDX_RE.match(x) for x in blk if IDX_RE.match(x)]
    ud = [UID_RE.match(x) for x in blk if UID_RE.match(x)]
    nm = [NAME_RE.match(x) for x in blk if NAME_RE.match(x)]
    if len(ix) != 1 or len(ud) != 1 or len(nm) != 1:
        raise gs.Refused("HEUR listing: not exactly one solution")
    return int(ix[0][1]), ud[0][1], hashlib.sha256(nm[0][1].encode()).hexdigest()


PROBE_EXTRA = ["uid", "solname_sha", "e_kernel", "admitted"]


def cmd_probe(a):
    import datetime
    point_phase2_readers(freeze_ts=datetime.datetime.now().astimezone().isoformat(
        timespec="seconds"))
    cells = gs.set_rows()
    out, provs, pins = [], set(), {}
    for c, want in cells.items():
        row = {"cell_id": c}
        try:
            path = os.path.join(a.raw, f"probe_{c}.txt")
            if not os.path.exists(path):
                raise gs.Refused("no probe file")
            lines = open(path).read().splitlines()
            idx, uid, nsha = heur_pin(lines)
            pins[idx] = (uid, nsha)
            gs.PROV_PIN = lines[2]
            point_phase2_readers(pins=pins)
            row.update(gs.parse_probe(path, want))
            provs.add(row["prov"])
            ek = sp.e_kernel("gfx1201", "f16", row["MT0"], row["MT1"], row["DU"], row["pin"])
            row.update({"uid": uid, "solname_sha": nsha, "e_kernel": int(ek),
                        "admitted": int(not ek), "complete": 1,
                        "why": "pin shares a kernel key with E" if ek else ""})
        except gs.Refused as ex:
            row.update({"complete": 0, "why": str(ex), "admitted": 0})
        out.append(row)
    if len(provs) > 1:
        raise Refused(f"probe files ran against {len(provs)} builds")
    cols = gs.PROBE_COLS + PROBE_EXTRA
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print(f"wrote {a.out}: {sum(r['complete'] for r in out)}/{len(out)} complete, "
          f"{sum(r['admitted'] for r in out)} admitted")
    for r in out:
        print(f"  {r['cell_id']:22s} pin={r.get('pin', '')!s:6s} MT{r.get('MT0', '')}x"
              f"{r.get('MT1', '')}x{r.get('DU', '')} occ={r.get('occupancy', '')} "
              f"grid={r.get('base_grid', '')} admitted={r['admitted']} {r['why']}")
    return 0


def load_probe():
    rows = list(csv.DictReader(open(PROBE_CSV)))
    if [r["cell_id"] for r in rows] != [cid(p) for p in PROBLEMS]:
        raise Refused("probe table: problem list differs from the design")
    return {r["cell_id"]: r for r in rows if r["admitted"] == "1"}


def wg_waves(kernel):
    """Waves per workgroup from the compiled kernel name (WG<x>_<y>_<z>, WS<32|64>)."""
    wg, ws = WG_RE.search(kernel), WS_RE.search(kernel)
    if not wg or not ws:
        raise Refused(f"kernel name without WG/WS fields: {kernel[:60]}")
    return int(wg[1]) * int(wg[2]) * int(wg[3]) // int(ws[1])


def graph_cell(sr, pr):
    c = gs.graph_cell(sr, pr)
    c["resident_wg"] = 32 * int(pr["occupancy"])      # RDNA occupancy metadata is per WGP
    c["wg_waves"] = wg_waves(pr["kernel"])
    return c


def pair(sr, pr, arm):
    base, _, _ = gc.apply_edit(graph_cell(sr, pr), [])
    ed, _, _ = gc.apply_edit(base, gc.parse_edit(gs.EDITS[arm]))
    return base, ed


def m1_flat():
    if not committed(M1_FROZEN):
        raise Refused("the M1 freeze is not the committed file")
    return json.load(open(M1_FROZEN))["constants"]["flat"]["constants"]


def phase2_split_rows():
    """The phase-2 split ID cells (retained, split arms and uso1) as fit rows, structure arm."""
    rows, opts = gs.load_cells(gs.CELLS_CSV, gs.RAW)
    if opts != gs.PRIMARY_OPTS:
        raise Refused("phase-2 split cells are not the primary panel")
    cells, probe = gs.set_rows(), gs.load_probe()
    out = []
    for r in rows:
        if r["retained"] != "1":
            continue
        sr, pr = cells[r["cell_id"]], probe[r["cell_id"]]
        base, _, _ = gc.apply_edit(graph_cell(sr, pr), [])
        ed, _, _ = gc.apply_edit(base, gc.parse_edit(gs.EDITS[r["arm"]]))
        out.append({"cid": r["cell_id"], "arm": r["arm"], "prob": r["cell_id"], "cb": base,
                    "ce": ed, "y": math.log1p(float(r["delta_pct"]) / 100),
                    "s": math.sqrt((float(r["floor_pct"]) / 100) ** 2 + gs.TAU ** 2),
                    "meas": float(r["delta_pct"])})
    return out


def pred(x, k):
    tb, _ = gc.log_cost(x["cb"], k)
    te, _ = gc.log_cost(x["ce"], k)
    return sum(te.values()) - sum(tb.values())


def fit(rows, k0, names):
    bounds = dict(gs.SPLIT_BOUNDS, fill_bw_frac=FILL_BOUNDS)
    y = np.array([x["y"] for x in rows])
    sd = np.array([x["s"] for x in rows])

    def kk(v):
        return dict(k0, **dict(zip(names, (float(t) for t in v))))

    def resid(v):
        return (np.array([pred(x, kk(v)) for x in rows]) - y) / sd
    lo = [bounds[n][0] for n in names]
    hi = [bounds[n][1] for n in names]
    best = None
    for start in ([0.05, 0.4, 1.0, 1.5], [0.2, 2.0, 10.0, 4.0], [0.01, 0.1, 0.0, 0.5]):
        s0 = [min(max(v, l_ + 1e-6), h - 1e-6) for v, l_, h in
              zip([dict(zip(FIT, start))[n] for n in names], lo, hi)]
        r = least_squares(resid, s0, bounds=(lo, hi), loss="soft_l1", f_scale=1.0,
                          max_nfev=600)
        if best is None or r.cost < best.cost:
            best = r
    return kk(best.x), float(best.cost)


def summarize(pairs):
    p = [a for a, _ in pairs]
    m = [b for _, b in pairs]
    err = [abs(math.log((100 + a) / (100 + b))) for a, b in pairs]
    zero = [abs(math.log(100 / (100 + b))) for b in m]
    return {"n": len(pairs), "med_abs_log": st.median(err), "zero": st.median(zero),
            "spearman": gs.spearman(p, m) if len(pairs) >= 5 else None}


def cmd_constants(a):
    flat = m1_flat()
    k0 = dict(ge.untrained(), **flat)
    rows = phase2_split_rows()
    out = {"schema": "polymorphic-tensile/graph-mag2-fill-constants/1",
           "inputs": {"phase2_split_cells": {"path": os.path.relpath(gs.CELLS_CSV, PT),
                                             "sha256": sha256(gs.CELLS_CSV)},
                      "m1_flat_constants": flat,
                      "graph_core": {"sha256": sha256(os.path.join(HERE, "graph_core.py"))}},
           "rows": len(rows), "problems": len({x["prob"] for x in rows}), "arms": {}}
    for arm, (names, wgp) in ARMS.items():
        k0a = dict(k0, fill_bw_frac=0.0, fill_wgp=wgp)
        k, cost = fit(rows, k0a, names)
        ins = summarize([(100 * math.expm1(pred(x, k)), x["meas"]) for x in rows])
        lopo = []
        for prob in sorted({x["prob"] for x in rows}):
            kf, _ = fit([x for x in rows if x["prob"] != prob], k0a, names)
            lopo += [(100 * math.expm1(pred(x, kf)), x["meas"]) for x in rows if x["prob"] == prob]
        out["arms"][arm] = {"fitted": list(names),
                            "constants": dict({n: k[n] for n in FIT}, fill_wgp=wgp),
                            "cost": cost, "in_sample": ins, "lopo": summarize(lopo)}
        print(f"{arm:6s} {({n: round(k[n], 4) for n in FIT})} in-sample "
              f"{ins['med_abs_log']:.4f} LOPO {out['arms'][arm]['lopo']['med_abs_log']:.4f} "
              f"zero {ins['zero']:.4f} (n={ins['n']})")
        for x in rows:
            print(f"     {x['cid']:24s} {x['arm']:4s} meas {x['meas']:+7.2f}% "
                  f"pred {100 * math.expm1(pred(x, k)):+7.2f}%")
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(f"wrote {a.out}")
    return 0


def cmd_freeze(a):
    import datetime
    if os.path.exists(FROZEN):
        raise Refused(f"{FROZEN} exists: a freeze is never regenerated")
    if os.path.isdir(RAW) and any(n.startswith("time_") for n in os.listdir(RAW)):
        raise Refused("timing files already exist: the freeze must come first")
    for f in (SET, PROBE_CSV, CONST_OUT):
        if not committed(f):
            raise Refused(f"{os.path.relpath(f, PT)} is not committed")
    point_phase2_readers()
    cells, probe = gs.set_rows(), load_probe()
    cons = json.load(open(CONST_OUT))
    flat = cons["inputs"]["m1_flat_constants"]
    ks = {arm: dict(ge.untrained(), **flat, **cons["arms"][arm]["constants"]) for arm in ARMS}
    ks["nofill"]["fill_bw_frac"] = 0.0
    out = []
    for c, sr in cells.items():
        if c not in probe:
            continue
        pr = probe[c]
        one = {"cell_id": c, "pin": int(pr["pin"]),
               "kernel_key": f"MT{pr['MT0']}x{pr['MT1']}x{pr['DU']}",
               "base_grid": int(pr["base_grid"]), "resident": 32 * int(pr["occupancy"]),
               "arms": {}}
        one["wg_waves"] = graph_cell(sr, pr)["wg_waves"]
        one["paths"] = {}
        for arm in gs.ARMS:
            b, e = pair(sr, pr, arm)
            one["arms"][arm] = {m: round(100 * math.expm1(pred({"cb": b, "ce": e}, k)), 4)
                                for m, k in ks.items()}
            res = gc.predict(b, gc.parse_edit(gs.EDITS[arm]), ks["fill_wgp"])
            if abs(res["delta_pct"] - 100 * math.expm1(pred({"cb": b, "ce": e},
                                                            ks["fill_wgp"]))) > 1e-6:
                raise Refused(f"{c} {arm}: graph_core.predict disagrees with the term sum")
            one["paths"][arm] = [{"mechanism": t["mechanism"], "dlog": round(t["dlog"], 6),
                                  "edge_ids": t["edge_ids"]}
                                 for t in res["structured"]["priced_terms"] if t["dlog"]]
        out.append(one)
    ts = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    doc = {"schema": "polymorphic-tensile/graph-mag2-m2-frozen/1", "freeze_ts": ts,
           "edit": {"ops": ["add_node(GRID_FILL)", "add_edge(perf:SummationSplit->GRID_FILL)",
                            "add_edge(perf:GRID_FILL->TIME)",
                            "add_edge(der:CONCURRENCY_WINDOW->GRID_FILL)",
                            "add_edge(der:archCaps.CUCount->GRID_FILL)"],
                    "measured_edits": gs.EDITS,
                    "graph_path": "add_node(SummationSplit,g) -> GRID_FILL (W -> g*W, f_c, f_m) "
                                  "-> TIME, against REDUCTION_TRAFFIC + EXTRA_LAUNCH + "
                                  "SPLIT_OVERHEAD; the USO=1 clamp via CHANNEL_CAMPING"},
           "primary": "fill_wgp",
           "camping": "M1 flat arm constants (phase-2 ID triple, mall_bw_ratio 1)",
           "claims": ["C1: on the split arms (s2, s4, s8) the primary's median |log| is below "
                      "nofill's and below zero's",
                      "C2: every problem whose base grid fills at most a quarter of the WGPs "
                      "(fill_wgp f_c <= 0.25) has a split arm faster than base by more than its "
                      "floor",
                      "C3: on problems the two fill forms separate (base W between 32 and 63: "
                      "under-filled on CUs, full on WGPs), fill_wgp's |log| on the split arms is "
                      "below fill_cu's"],
           "inputs": {n: {"path": os.path.relpath(p, PT), "sha256": sha256(p)} for n, p in (
               ("set", SET), ("probe", PROBE_CSV), ("constants", CONST_OUT),
               ("graph_core", os.path.join(HERE, "graph_core.py")))},
           "cells": out}
    with open(FROZEN, "w") as fh:
        json.dump(doc, fh, indent=1)
        fh.write("\n")
    print(f"wrote {FROZEN} at {ts}: {len(out)} problems")
    for o in out:
        print(f"  {o['cell_id']:22s} {o['kernel_key']:12s} grid {o['base_grid']:4d} "
              + " ".join(f"{arm} " + "/".join(f"{v[m]:+6.1f}" for m in ARMS)
                         for arm, v in o["arms"].items()))
    return 0


def frozen():
    if not committed(FROZEN):
        raise Refused("the M2 freeze is not committed")
    return json.load(open(FROZEN))


def pins_from_probe():
    return {r["pin"]: (r["uid"], r["solname_sha"]) for r in load_probe().values()}


def cmd_manifest(a):
    with aimed(None):
        return gs.cmd_manifest(a)


# The M2 ledger exactly as committed (set when the cells are committed; the reader below refuses
# until then). `cells` re-reduces the manifest-pinned raw files; load_cells checks that the
# committed file is byte for byte what the reader regenerates.
MANIFEST_SHA = "0eb32833e30411f496800b48dcf2c4b4543abe720bf9f8ccd609ceec94619d3f"   # c3dcf2c46d1
CELLS_SHA = "1fd251c0af04e2096e7f2320c76f39c1308abd98097ba5e1d697c98b42bbe8a6"


def m2_cells():
    """(retained-or-not cell rows, set rows, probe rows) of the M2 ledger, fail closed."""
    if MANIFEST_SHA is None or CELLS_SHA is None:
        raise Refused("the M2 ledger is not pinned yet")
    for path, want in ((MANIFEST, MANIFEST_SHA), (CELLS_CSV, CELLS_SHA)):
        if not os.path.isfile(path) or sha256(path) != want:
            raise Refused(f"{os.path.relpath(path, PT)}: missing or not the pinned file")
        if not committed(path):
            raise Refused(f"{os.path.relpath(path, PT)}: not committed")
    with aimed(MANIFEST_SHA):
        rows, opts = gs.load_cells(CELLS_CSV, RAW)
        if opts != gs.PRIMARY_OPTS:
            raise Refused("M2 cells are not the primary panel")
        cells, probe = gs.set_rows(), gs.load_probe()
    return rows, cells, probe


def m2_split_rows():
    """Retained M2 cells (every arm) as fit rows, probe window (as the M2 freeze)."""
    rows, cells, probe = m2_cells()
    out = []
    for r in rows:
        if r["retained"] != "1":
            continue
        sr, pr = cells[r["cell_id"]], probe[r["cell_id"]]
        base, _, _ = gc.apply_edit(graph_cell(sr, pr), [])
        ed, _, _ = gc.apply_edit(base, gc.parse_edit(gs.EDITS[r["arm"]]))
        out.append({"cid": r["cell_id"], "arm": r["arm"], "prob": r["cell_id"], "cb": base,
                    "ce": ed, "y": math.log1p(float(r["delta_pct"]) / 100),
                    "s": math.sqrt((float(r["floor_pct"]) / 100) ** 2 + gs.TAU ** 2),
                    "meas": float(r["delta_pct"])})
    return out


def cmd_cells(a):
    if not committed(MANIFEST):
        raise Refused("the raw manifest is not committed")
    with aimed(sha256(MANIFEST)):
        o = gs.PRIMARY_OPTS
        rows = gs.cells_table(a.raw, o["stat"], o["s2"], o["reduction"])
        with open(a.out, "w") as fh:
            fh.write(gs.cells_text(rows))
        side = {"options": dict(o),
                "manifest": {"path": os.path.relpath(MANIFEST, PT), "sha256": sha256(MANIFEST)},
                "cells": {"path": os.path.relpath(a.out, PT), "sha256": sha256(a.out)}}
        with open(a.out + ".json", "w") as fh:
            json.dump(side, fh, indent=1)
            fh.write("\n")
    print(f"wrote {a.out} (+ .json)")
    for r in rows:
        print(f"  {r['cell_id']:22s} {r['arm']:4s} {'kept' if r['retained'] else 'DROP'} "
              f"{r.get('delta_pct', '')!s:>9s}% floor {r.get('floor_pct', '')!s:>7s} {r['why']}")
    return 0


def cmd_score(a):
    fz = frozen()
    if fz["inputs"]["probe"]["sha256"] != sha256(PROBE_CSV):
        raise Refused("the freeze was not made on the committed probe table")
    by = {c["cell_id"]: c for c in fz["cells"]}
    # R25: the pinned, committed ledger regenerated from the raw manifest (m2_cells), never the
    # csv bytes alone; its retained rows are the scored rows.
    rows = [r for r in m2_cells()[0] if r["retained"] == "1"]
    if {r["cell_id"] for r in rows} - set(by):
        raise Refused("a retained ledger cell has no frozen prediction")
    out = {"frozen": {"path": os.path.relpath(FROZEN, PT), "sha256": sha256(FROZEN)},
           "cells": {"path": os.path.relpath(CELLS_CSV, PT), "sha256": sha256(CELLS_CSV)},
           "arms": {}, "rows": [], "claims": {}}
    for m in ARMS:
        for sel, name in ((lambda r: True, "all"), (lambda r: r["arm"] != "uso1", "split"),
                          (lambda r: r["arm"] != "uso1" and by[r["cell_id"]]["base_grid"] < 64,
                           "split_underfilled")):
            pairs = [(by[r["cell_id"]]["arms"][r["arm"]][m], float(r["delta_pct"]))
                     for r in rows if sel(r)]
            if pairs:
                out["arms"].setdefault(m, {})[name] = summarize(pairs)
    for r in rows:
        out["rows"].append({"cell_id": r["cell_id"], "arm": r["arm"],
                            "measured_pct": float(r["delta_pct"]),
                            "floor_pct": float(r["floor_pct"]),
                            **{f"{m}_pct": by[r["cell_id"]]["arms"][r["arm"]][m] for m in ARMS},
                            "base_grid": by[r["cell_id"]]["base_grid"]})
    per = {}
    for r in out["rows"]:
        per.setdefault(r["cell_id"], {})[r["arm"]] = r
    split = [r for r in out["rows"] if r["arm"] != "uso1"]

    def med(rows_, m):
        return st.median(abs(math.log((100 + r[f"{m}_pct"]) / (100 + r["measured_pct"])))
                         for r in rows_) if rows_ else None
    zero = st.median(abs(math.log(100 / (100 + r["measured_pct"]))) for r in split)
    c1 = {"fill_wgp": med(split, "fill_wgp"), "nofill": med(split, "nofill"), "zero": zero}
    c1["holds"] = c1["fill_wgp"] < c1["nofill"] and c1["fill_wgp"] < zero
    quarter = [c for c in per if min(by[c]["base_grid"], by[c]["resident"]) *
               min(1.0, by[c]["wg_waves"] / 4) / 32 <= 0.25]
    c2 = {c: {"best_split_pct": min(v[a]["measured_pct"] for a in ("s2", "s4", "s8") if a in v),
              "floor_pct": max(v[a]["floor_pct"] for a in ("s2", "s4", "s8") if a in v)}
          for c, v in per.items() if c in quarter}
    for v in c2.values():
        v["holds"] = v["best_split_pct"] < -v["floor_pct"]
    sep = [r for r in split if 32 <= min(by[r["cell_id"]]["base_grid"],
                                         by[r["cell_id"]]["resident"]) <= 63]
    c3 = {"problems": sorted({r["cell_id"] for r in sep}), "rows": len(sep),
          "fill_wgp": med(sep, "fill_wgp"), "fill_cu": med(sep, "fill_cu")}
    c3["holds"] = (c3["fill_wgp"] < c3["fill_cu"]) if sep else None
    out["claims"] = {"C1": c1, "C2": {"problems": c2, "holds": all(v["holds"] for v in c2.values())
                                      if c2 else None}, "C3": c3}
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    for m, v in out["arms"].items():
        for name, s in v.items():
            print(f"{m:6s} {name:18s} n={s['n']:3d} |log| {s['med_abs_log']:.4f} zero "
                  f"{s['zero']:.4f} rho {s['spearman']}")
    print("claims:", out["claims"])
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, outp in (("design", SET), ("probe", PROBE_CSV), ("constants", CONST_OUT),
                       ("freeze", FROZEN), ("manifest", MANIFEST), ("cells", CELLS_CSV),
                       ("score", SCORE)):
        p = sub.add_parser(name)
        p.add_argument("--out", default=outp)
        if name in ("probe", "manifest", "cells"):
            p.add_argument("--raw", default=RAW)
    a = ap.parse_args()
    try:
        return {"design": cmd_design, "probe": cmd_probe, "constants": cmd_constants,
                "freeze": cmd_freeze, "manifest": cmd_manifest, "cells": cmd_cells,
                "score": cmd_score}[a.cmd](a)
    except (Refused, gs.Refused, sp.Refused) as ex:
        print(f"REFUSED: {ex}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
