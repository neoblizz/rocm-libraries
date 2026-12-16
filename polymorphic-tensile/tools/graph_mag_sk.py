#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_sk.py diagnose
       graph_mag_sk.py design   [--cells-out ~/pt-data/graph-mag/sk/cells_sk.txt]
       graph_mag_sk.py probe    --meta RUN/meta.csv --prov "PROV ..."
       graph_mag_sk.py freeze
       graph_mag_sk.py manifest [--raw ~/pt-data/graph-mag/sk]
       graph_mag_sk.py cells    --run RAW/time1 --prov "PROV ..." [--raw RAW]
       graph_mag_sk.py fit
       graph_mag_sk.py lopo-folds
       graph_mag_sk.py disjoint-recheck [--rev REV]
       graph_mag_sk.py heldout-freeze
       graph_mag_sk.py score

Session graph-mag, deliverable 3 (and the "skinny Stream-K" blind spot of deliverable 4):
re-anchor the Stream-K constants t_fixed_us, sk_fixed_us and sk_tile_us on a small, guarded,
DISJOINT identification set measured on an MI300X node, then price the existing gfx942 Stream-K
evaluation rows held out.  Protocol: notes/graph-mag-sk.md (committed with the freeze, before
any timing launch on the set).  Every step fails closed: a missing, partial or inconsistent
record is refused with its reason, never repaired.

diagnose  confounding of the three constants on phase 1's trainable Stream-K rows (Jacobian
          of the anchored price, nominal Fisher correlations, segs distribution).
design    the predeclared set (DESIGN below): structure of every cell from graph_core
          (tiles, iters, host grid, segs, path ratio, fixup, stratum), the stratum and
          disjointness checks, data/graph_mag_sk_idset_gfx942.csv and the fe2_run cells file.
probe     a configuration-only fe2_run pass (--no-time: identity, Stream-K launch summary,
          validation) -> probe columns of the set; the launched grid and tiles must equal the
          structural prediction, Stream-K must run (not dpOnly, not degraded).
freeze    BEFORE timing: the current graph's price of add_node(StreamK) per probe-complete
          cell under phase 1's calibration and under the priors: the structure arm in full
          and the anchored arm as its closed form (graph_core.streamk_from_structure with the
          measured incumbent time as the only input), graph/edits/graph-mag-sk-frozen.json.
cells     AFTER timing: per-cell delta (pooled mean ratio - 1, feature_enable_p2._contrast),
          A/A floor, retention -> data/graph_mag_sk_cells_gfx942.csv.
fit       ONLY t_fixed_us, sk_fixed_us, sk_tile_us on the retained cells (anchored arm, phase 1's
          objective and bounds); identification; leave-one-problem-out -> graph/graph-mag-sk-
          constants.json.
heldout-freeze  the gfx942 (and, as transfer, gfx950) Stream-K evaluation rows priced with the
          ID constants, every other constant at phase 1's calibration ->
          graph/eval/graph-mag-sk-predictions.csv (+ .sha256) and graph/edits/graph-mag-sk-
          heldout-frozen.json.  Commit BEFORE score.
score     rows and problems vs zero on identical support; phase 1's LOCO stream prices and the
          frozen graph-mag held-out prices alongside -> graph/eval/graph-mag-sk-scoreboard.json.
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
DATA = os.path.join(PT, "data")
SET = os.path.join(DATA, "graph_mag_sk_idset_gfx942.csv")
CELLS = os.path.join(DATA, "graph_mag_sk_cells_gfx942.csv")
FROZEN = os.path.join(PT, "graph", "edits", "graph-mag-sk-frozen.json")
CONST_OUT = os.path.join(PT, "graph", "graph-mag-sk-constants.json")
PRED = os.path.join(PT, "graph", "eval", "graph-mag-sk-predictions.csv")
HELD_EDIT = os.path.join(PT, "graph", "edits", "graph-mag-sk-heldout-frozen.json")
BOARD = os.path.join(PT, "graph", "eval", "graph-mag-sk-scoreboard.json")
MEAS = os.path.join(PT, "graph", "measurements.csv")
GM_PRED = os.path.join(PT, "graph", "eval", "graph-mag-predictions.csv")
GM_PRED_SHA = "d0b00ace74e0b87285b46524435d26d7db0667597fb40dea796d1768eeed1d68"
P1_PRED = os.path.join(PT, "graph", "eval", "predictions.csv")
GFX1201_IDSET = os.path.join(DATA, "graph_mag_idset_gfx1201.csv")
SRC_CELLS = os.path.expanduser("~/pt-data/feature-enable-p3/cells942.txt")
SRC_CELLS_SHA = "2f3fe8a32b4f3467"          # prefix; identical to the node's pt-fe3 copy
CELLS_TXT = os.path.expanduser("~/pt-data/graph-mag/sk/cells_sk.txt")   # fe2_run cells file
PROBE_META = os.path.expanduser("~/pt-data/graph-mag/sk/probe1/meta.csv")  # the probe of record
EDIT = "add_node(StreamK)"
SK3 = ("t_fixed_us", "sk_fixed_us", "sk_tile_us")
CU = 304
MIN_FLOOR = 1.0            # % : feature_enable_p2 analyze min_floor (DEFAULT 1% in its rows)
AA_MAX = 5.0               # % : a cell whose A/A spread exceeds this is dropped (unstable)
REPEATS = 6

# The kernels: shipped gfx942 incumbents of feature-enable phase 3 cells, run at NEW sizes
# from the scoped phase-3 build (incumbent + its sk3 Stream-K edit, same tuned parameters).
#   source cell, dtype, dtypeB, transA, transB, MT0, MT1, DU, gsu(logic), bpe_d, bench types
KERNELS = {
    "K8": (8, "bf16", "", "N", "T", 160, 256, 32, -1, 2,
           "--a_type bf16_r --b_type bf16_r --c_type bf16_r --d_type bf16_r --compute_type f32_r"),
    "K26": (26, "fp8", "", "N", "T", 192, 384, 64, -1, 1,
            "--a_type f8_fnuz_r --b_type f8_fnuz_r --c_type f8_fnuz_r --d_type f8_fnuz_r "
            "--compute_type f32_r"),
    "K19": (19, "f32", "", "T", "N", 16, 96, 128, 1, 4,
            "--a_type f32_r --b_type f32_r --c_type f32_r --d_type f32_r --compute_type f32_r"),
    "K11": (11, "fp8", "", "N", "T", 16, 64, 256, 1, 1,
            "--a_type f8_fnuz_r --b_type f8_fnuz_r --c_type f8_fnuz_r --d_type f8_fnuz_r "
            "--compute_type f32_r"),
    "K14": (14, "f32", "", "N", "N", 16, 32, 128, 1, 4,
            "--a_type f32_r --b_type f32_r --c_type f32_r --d_type f32_r --compute_type f32_r"),
}

# The predeclared set: (cell id, kernel, M, N, K, stratum, declared expectation)
#   W  whole-tile ladder: T = n*304 tiles, segs = n, path ratio 1 (overhead only):
#      delta * T_base = sk_fixed_us + n * sk_tile_us; t_fixed_us cancels
#   P  partial-tile streaming (S2): tail-wave fill against the fixup, path ratio != 1:
#      delta * T_base = (T_base - t_fixed_us) * (ratio - 1) + segs * sk_tile_us + sk_fixed_us
#   C  inert controls (S0b): K too short to split, grid == tiles, smallest base time
#   S  skinny k-split (S1): tiles < CU, Stream-K splits K by f (the skinny blind spot of
#      deliverable 4): its own frozen prediction; NOT in the primary fit (declared)
# Sizes: chosen on the CPU before any timing (configuration only) as the first candidates, in
# a fixed enumeration, that are disjoint from every recorded problem and weight pair and give
# the declared host stratum (tools/graph_mag_sk.py design re-checks both).
DESIGN = [
    # W: n*304 whole tiles, K chosen (I >= 8) so that T_base is ~30 us at small n
    (101, "K8", 2560, 4864, 1088, "W", "n=1 S0c"),
    (102, "K8", 5120, 4864, 544, "W", "n=2 S2w"),
    (103, "K8", 5120, 9728, 256, "W", "n=4 S2w"),
    (104, "K8", 10240, 9728, 256, "W", "n=8 S2w"),
    (105, "K8", 12160, 16384, 256, "W", "n=16 S2w"),
    (106, "K26", 3648, 6144, 1216, "W", "n=1 S0c"),
    (107, "K26", 6144, 7296, 640, "W", "n=2 S2w"),
    (108, "K26", 7296, 12288, 512, "W", "n=4 S2w"),
    (109, "K26", 12288, 14592, 512, "W", "n=8 S2w"),
    (110, "K26", 14592, 24576, 512, "W", "n=16 S2w"),
    # P: partial-tile streaming, host grid < tiles, path ratio both sides of 1, T_base 16-600 us
    (111, "K8", 3840, 3840, 512, "P", "ratio>1"),
    (112, "K8", 5440, 5376, 512, "P", "ratio>1"),
    (113, "K8", 4160, 4096, 1536, "P", "ratio<1"),
    (114, "K8", 3840, 3840, 4096, "P", "ratio<1"),
    (115, "K8", 5120, 5120, 8192, "P", "ratio<1"),
    (116, "K26", 5376, 5376, 512, "P", "ratio>1"),
    (117, "K26", 4992, 4992, 768, "P", "ratio>1"),
    (118, "K26", 6912, 6912, 1024, "P", "ratio>1"),
    (119, "K26", 5760, 5760, 4096, "P", "ratio<1"),
    (120, "K26", 4992, 4992, 22528, "P", "ratio<1"),
    # C: inert controls (host S0b: grid == tiles, K too short to split), smallest T_base
    (121, "K14", 8, 9472, 1024, "C", "S0b"),
    (122, "K11", 2, 18944, 1280, "C", "S0b"),
    (123, "K19", 16, 28416, 768, "C", "S0b"),
    # S: skinny k-split (host S1: tiles < CU, grid = f * tiles); own frozen prediction, not fitted
    (124, "K19", 16, 14592, 3840, "S", "f=2"),
    (125, "K19", 16, 7296, 7680, "S", "f=4"),
    (126, "K19", 16, 3648, 15232, "S", "f=8"),
    (127, "K19", 16, 1824, 30208, "S", "f=16"),
    (128, "K11", 2, 9728, 23040, "S", "f=2"),
    (129, "K11", 2, 4864, 45824, "S", "f=4"),
    (130, "K11", 2, 1216, 131072, "S", "f=16"),
]


class Refused(Exception):
    pass


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def git_head():
    return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                          cwd=PT, check=True).stdout.strip()


def base_cell(kern, M, N, K):
    """The incumbent configuration as phase 1 ingests a feature-enable row
    (graph_core_ingest.row_cell): GSU_inc is the RESOLVED split (auto -1 -> host rule)."""
    src, dt, dtb, ta, tb, mt0, mt1, du, gsu, bpe_d, _ = KERNELS[kern]
    tiles = math.ceil(M / mt0) * math.ceil(N / mt1)
    g = gsu
    if gsu == -1:
        import feature_enable as fe
        g = fe.auto_gsu(tiles, M, N, 1, K, mt0, mt1, du, CU)
    c = {"arch": "gfx942", "dtype": dt, "transA": ta, "transB": tb, "layoutA": "natural",
         "M": M, "N": N, "K": K, "batch": 1, "MT0": mt0, "MT1": mt1, "DU": du,
         "GSU_inc": g, "GSU": g, "bpe_d": bpe_d, "ws_bpe": 4}
    if dtb:
        c["dtypeB"] = dtb
    if gsu == 1:
        c["occupancy"] = 1          # as the phase-1 rows of these kernels record it
    return c


def structure(kern, M, N, K):
    base, _, _ = gc.apply_edit(base_cell(kern, M, N, K), [])
    ed, _, _ = gc.apply_edit(base, gc.parse_edit(EDIT))
    sk = gc.streamk_structure(ed)
    if sk is None:
        raise Refused("Stream-K structure undefined")
    return base, ed, sk


def price(sk, k, base_us=None):
    """log price of add_node(StreamK): graph_core_eval.predict_row for kind 'sk'."""
    return math.log1p(max(-0.99, gc.streamk_from_structure(sk, k, False, base_us)))


def phase1_k():
    return gc.load_constants(gc.CONSTANTS_PATH)


def prior_k():
    return gc.load_constants(None)


# ---------------------------------------------------------------------------
# diagnose
# ---------------------------------------------------------------------------
def jac(xs, k, names, pred_fn):
    J = []
    for x in xs:
        s = math.sqrt(x.noise ** 2 + ge.TAU ** 2)
        b = pred_fn(x, k)
        row = []
        for n in names:
            h = 1e-3
            row.append((pred_fn(x, dict(k, **{n: k[n] + h})) - b) / h / s)
        J.append(row)
    return np.array(J)


def ident_report(J, names):
    out = {}
    F = J.T @ J
    try:
        C = np.linalg.inv(F)
    except np.linalg.LinAlgError:
        return {"condition_number": float("inf"), "constants": {}}
    d = np.sqrt(np.abs(np.diag(C)))
    R = C / np.outer(d, d)
    for i, n in enumerate(names):
        others = [(abs(R[i, j]), names[j]) for j in range(len(names)) if j != i]
        mc, partner = max(others) if others else (0.0, "")
        out[n] = {"nominal_se_us": float(d[i]), "max_abs_corr": float(mc),
                  "corr_partner": partner,
                  "corr": {names[j]: float(R[i, j]) for j in range(len(names)) if j != i}}
    return {"condition_number": float(np.linalg.cond(F)), "constants": out,
            "note": "nominal, local Fisher information at one point of a bounded soft-L1 fit "
                    "(curvature, not sampling uncertainty)"}


def cmd_diagnose(a):
    rows, _ = ge.prepare(MEAS)
    k = phase1_k()
    names = list(SK3) + ["ws_probe_us"]
    out = {}
    for arch in ("gfx942", "gfx950", "both"):
        tr = [x for x in rows if x.kind in ("sk", "ws") and ge.trainable(x)
              and (arch == "both" or x.r["arch"] == arch)]
        J = jac(tr, k, names, lambda x, kk: ge.predict_row(x, kk, "anchored"))
        keep = [i for i in range(len(names)) if np.any(J[:, i] != 0)]
        rep = ident_report(J[:, keep], [names[i] for i in keep])
        segs = collections.Counter(x.sk["segs"] for x in tr)
        out[arch] = {"rows": len(tr), "problems": len({x.prob for x in tr}),
                     "segs": dict(sorted(segs.items())), **rep}
        c = rep["constants"].get("sk_fixed_us", {})
        print(f"{arch:7s} rows {len(tr)} problems {out[arch]['problems']} segs "
              f"{dict(sorted(segs.items()))} cond {rep['condition_number']:.3g} "
              f"corr(sk_fixed, sk_tile) {c.get('corr', {}).get('sk_tile_us', float('nan')):+.3f}")
    return out


# ---------------------------------------------------------------------------
# design
# ---------------------------------------------------------------------------
SET_COLS = ["cell", "kernel", "src_cell", "M", "N", "K", "dtype", "transA", "transB", "MT0",
            "MT1", "DU", "GSU_inc", "stratum", "declared", "tiles", "iters", "grid", "whole",
            "segs", "dp_path", "sk_path", "path_ratio", "fix", "floor_us", "t_est_us",
            "host_stratum", "probe_complete", "probe_why", "inc_index", "inc_uid", "sk3_index",
            "sk3_uid", "probe_final", "probe_tiles", "probe_skTiles", "probe_skSplit",
            "inc_valid", "sk3_valid", "probe_reduction", "probe_workspace", "probe_prov"]


def check_disjoint(design):
    import graph_mag_design as gd
    probs, weights, names, cls, msha, nfiles = gd.used_problems()
    if msha != gd.MANIFEST_SHA:
        raise Refused("pinned manifest differs")
    ids = list(csv.DictReader(open(GFX1201_IDSET)))
    for r in ids:
        M, N, K = int(r["M"]), int(r["N"]), int(r["K"])
        probs.update({(M, N, K), (N, M, K)})
        weights.update({(M, K), (N, K)})
    # supplement: every tracked csv of the CURRENT tree with an (M, N, K) triple or a
    # 'problem' key (problems recorded after the pinned base, e.g. later graph-mag sets)
    ls = subprocess.run(["git", "ls-files", "*.csv"], capture_output=True, text=True, cwd=PT,
                        check=True).stdout.split()
    n_tree = 0
    for rel in ls:
        if rel == os.path.relpath(SET, PT) or rel == os.path.relpath(CELLS, PT):
            continue
        try:
            rd = csv.DictReader(open(os.path.join(PT, rel)))
            cols = rd.fieldnames or []
            trip = next((t for t in gd.TRIPLES if all(c in cols for c in t)), None)
            for r in rd:
                if trip:
                    try:
                        M, N, K = (int(float(r[c])) for c in trip)
                    except (TypeError, ValueError):
                        continue
                elif "problem" in cols:
                    f = str(r["problem"]).split("|")
                    if len(f) != 5:
                        continue
                    try:
                        M, N, K = (int(float(v)) for v in f[1:4])
                    except ValueError:
                        continue
                else:
                    break
                probs.update({(M, N, K), (N, M, K)})
                weights.update({(M, K), (N, K)})
                n_tree += 1
        except (OSError, UnicodeDecodeError, csv.Error):
            continue
    bad = []
    for cid, kern, M, N, K, *_ in design:
        if (M, N, K) in probs or (N, M, K) in probs:
            bad.append(f"{cid}: problem {M}x{N}x{K} is used")
        for w in ((M, K), (N, K)):
            if w in weights:
                bad.append(f"{cid}: weight {w} is used")
    return bad, {"base_files": nfiles, "problems": len(probs), "weights": len(weights),
                 "manifest_sha": msha, "gfx1201_id_rows": len(ids), "tree_rows": n_tree,
                 "tree_files": len(ls)}


def expect_ok(row, sk):
    """The declared stratum must be what the host rule and graph_core produce."""
    s, dec = row[5], row[6]
    hs = sk["stratum"]
    if s == "W":
        n = int(dec.split()[0].split("=")[1])
        return (sk["tiles"] == n * CU and sk["grid_used"] == CU and sk["segs"] == n and
                abs(sk["path_ratio"] - 1) < 1e-9 and hs.startswith(dec.split()[1]) and
                not sk["degraded"])
    if s == "P":
        want_lt = dec == "ratio<1"
        return (hs.startswith("S2 ") and not sk["whole"] and not sk["degraded"] and
                (sk["path_ratio"] < 1) == want_lt)
    if s == "S":
        f = int(dec.split("=")[1])
        return hs.startswith("S1 ") and sk["grid_used"] == f * sk["tiles"]
    if s == "C":
        return hs.startswith("S0b") and sk["grid_used"] == sk["tiles"]
    return False


def cmd_design(a):
    if os.path.exists(CELLS):
        raise Refused("timing data exist: the design is frozen")
    src = {}
    if not sha256(SRC_CELLS).startswith(SRC_CELLS_SHA):
        raise Refused("source cells file is not the phase-3 cells942.txt")
    for line in open(SRC_CELLS):
        f = line.rstrip("\n").split("|")
        src[int(f[0])] = f
    bad, info = check_disjoint(DESIGN)
    if bad:
        raise Refused("not disjoint: " + "; ".join(bad[:6]))
    rows, lines = [], []
    for row in DESIGN:
        cid, kern, M, N, K, s, dec = row
        kd = KERNELS[kern]
        f = src[kd[0]]
        if f[4] != f"MT{kd[5]}x{kd[6]}x{kd[7]}":
            raise Refused(f"{cid}: source cell {kd[0]} is {f[4]}, not the declared kernel")
        base, ed, sk = structure(kern, M, N, K)
        if not expect_ok(row, sk):
            raise Refused(f"{cid}: structure {sk['stratum'][:30]} G={sk['grid_used']} "
                          f"segs={sk['segs']} ratio={sk['path_ratio']:.3f} is not the declared "
                          f"{s} {dec}")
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
    print(f"wrote {SET} ({len(rows)} cells) and {a.cells_out} sha256 "
          f"{sha256(a.cells_out)[:16]}")
    for r in rows:
        print(f"  {r['cell']} {r['kernel']:4s} {r['M']}x{r['N']}x{r['K']} {r['stratum']} "
              f"{r['declared']:8s} T={r['tiles']} I={r['iters']} G={r['grid']} segs={r['segs']} "
              f"ratio={r['path_ratio']:.3f} fix={r['fix']:.2f} {r['host_stratum']}")
    return 0


def write_set(rows):
    with open(SET, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=SET_COLS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def load_set():
    rows = list(csv.DictReader(open(SET)))
    ids = [r["cell"] for r in rows]
    if len(set(ids)) != len(ids) or [int(x) for x in ids] != [d[0] for d in DESIGN]:
        raise Refused("the set file is not the predeclared DESIGN")
    for r, d in zip(rows, DESIGN):
        if (r["kernel"], int(r["M"]), int(r["N"]), int(r["K"]), r["stratum"]) != \
                (d[1], d[2], d[3], d[4], d[5]):
            raise Refused(f"{r['cell']}: set row differs from DESIGN")
    return rows


# ---------------------------------------------------------------------------
# probe
# ---------------------------------------------------------------------------
PROV_RX = re.compile(r"^PROV bench=([0-9a-f]{16}) hipblaslt=([0-9a-f]{16}) tlhost=([0-9a-f]{16}) "
                     r"devlib=([0-9a-f]{16}) runner=([0-9a-f]{16})$")


def cmd_probe(a):
    if not PROV_RX.match(a.prov):
        raise Refused("malformed PROV line")
    rows = load_set()
    meta = {}
    for m in csv.DictReader(open(a.meta)):
        if m["cell"] in meta:
            raise Refused(f"duplicate meta row for cell {m['cell']}")
        meta[m["cell"]] = m
    for r in rows:
        m = meta.get(r["cell"])
        why = []
        if m is None:
            why.append("no probe row")
        else:
            want_args = f"-m {r['M']} -n {r['N']} -k {r['K']} "
            if not m.get("args", "").startswith(want_args):
                why.append("probe args are not the cell's problem")
            if not m["status"].startswith("checked"):
                why.append(f"status {m['status'][:60]}")
            for f, v in (("sk3_sk_ran", "1"), ("sk3_summary_ok", "1"), ("sk3_dpOnly", "no"),
                         ("inc_probe_ok", "1"), ("sk3_probe_ok", "1"), ("sk3_launched_ok", "1"),
                         ("sk3_effective", "StaticGrid"), ("sk3_changedBy", "none")):
                if m.get(f) != v:
                    why.append(f"{f}={m.get(f)!r}")
            if m.get("sk3_final") != r["grid"]:
                why.append(f"launched grid {m.get('sk3_final')} != structural {r['grid']}")
            if m.get("sk3_tiles") != r["tiles"]:
                why.append(f"tiles {m.get('sk3_tiles')} != structural {r['tiles']}")
            for arm in ("inc", "sk3"):
                if m.get(f"{arm}_valid") not in ("pass", "skipped(size)"):
                    why.append(f"{arm} validation {m.get(f'{arm}_valid')!r}")
            for f in ("inc_index", "inc_uid", "sk3_index", "sk3_uid", "sk3_final", "sk3_tiles",
                      "sk3_skTiles", "sk3_skSplit", "inc_valid", "sk3_valid"):
                r[f if not f.startswith("sk3_") or f in ("sk3_index", "sk3_uid", "sk3_valid")
                  else "probe_" + f[4:]] = m.get(f, "")
        if m is not None:
            r["probe_reduction"] = m.get("sk3_reduction", "")
            r["probe_workspace"] = m.get("sk3_given", "")
        r["probe_complete"] = int(not why)
        r["probe_why"] = "; ".join(why)
        r["probe_prov"] = a.prov.split(" ", 1)[1]
    write_set(rows)
    n = sum(int(r["probe_complete"]) for r in rows)
    print(f"probe: {n}/{len(rows)} complete; {a.prov}")
    for r in rows:
        if not int(r["probe_complete"]):
            print("  refused", r["cell"], r["probe_why"])
    return 0


# ---------------------------------------------------------------------------
# freeze
# ---------------------------------------------------------------------------
def cmd_freeze(a):
    if os.path.exists(CELLS):
        raise Refused("timing data exist: the freeze must come first")
    rows = load_set()
    k1, k0 = phase1_k(), prior_k()
    rec = {"schema": "polymorphic-tensile/graph-mag-sk-frozen/1", "session": "graph-mag",
           "edit": EDIT, "model_commit_parent": git_head(),
           "probe_prov": sorted({r["probe_prov"] for r in rows}),
           "cells_file_sha256": sha256(CELLS_TXT),
           "probe_meta_sha256": sha256(PROBE_META),
           "inputs": {"set": {"path": os.path.relpath(SET, PT), "sha256": sha256(SET)},
                      "constants_v2": {"path": os.path.relpath(gc.CONSTANTS_PATH, PT),
                                       "sha256": sha256(gc.CONSTANTS_PATH)},
                      "graph_core": {"path": "tools/graph_core.py",
                                     "sha256": sha256(os.path.join(HERE, "graph_core.py"))},
                      "feature_enable": {"path": "tools/feature_enable.py",
                                         "sha256": sha256(os.path.join(HERE,
                                                                       "feature_enable.py"))},
                      "this_tool": {"path": "tools/graph_mag_sk.py",
                                    "sha256": sha256(os.path.abspath(__file__))}},
           "constants": {"phase1_calibrated": {n: k1[n] for n in sorted(k1)},
                         "priors": {n: k0[n] for n in sorted(k0)}},
           "anchored_rule": "pred_log = log1p(max(-0.99, graph_core.streamk_from_structure("
                            "structure, constants, False, base_us))) with base_us = the cell's "
                            "measured incumbent time (median inc call); structure and constants "
                            "frozen here",
           "cells": []}
    for r in rows:
        cid = int(r["cell"])
        if not int(r["probe_complete"] or 0):
            rec["cells"].append({"cell": cid, "priced": False, "why": r["probe_why"]})
            continue
        _, _, sk = structure(r["kernel"], int(r["M"]), int(r["N"]), int(r["K"]))
        one = {"cell": cid, "priced": True, "stratum": r["stratum"], "declared": r["declared"],
               "problem": [int(r["M"]), int(r["N"]), int(r["K"])], "kernel": r["kernel"],
               "probe": {f: r[f] for f in ("inc_uid", "sk3_uid", "probe_final", "probe_tiles",
                                           "probe_skTiles", "probe_skSplit",
                                           "probe_reduction", "inc_valid", "sk3_valid")},
               "structure": {f: sk[f] for f in ("tiles", "iters", "grid_used", "whole", "segs",
                                                 "dp_path", "sk_path", "fix", "fix_bytes",
                                                 "n_inside", "traffic_sk", "bw_tier_Bpus",
                                                 "tier", "t_est_us", "degraded", "stratum")},
               "structure_arm_pct": {}, "anchored_pct_at": {}}
        for kn, k in (("phase1_calibrated", k1), ("priors", k0)):
            one["structure_arm_pct"][kn] = round(100 * math.expm1(price(sk, k)), 6)
            # the anchored closed form at three illustrative base times (x0.5, x1, x2 of the
            # structural estimate); the scored value uses the measured base time
            t0 = sk["t_est_us"] + k["t_fixed_us"]
            one["anchored_pct_at"][kn] = {f"{m:g}x_test": round(
                100 * math.expm1(price(sk, k, m * t0)), 6) for m in (0.5, 1.0, 2.0)}
        rec["cells"].append(one)
    with open(FROZEN, "w") as fh:
        json.dump(rec, fh, indent=1)
        fh.write("\n")
    n = sum(c["priced"] for c in rec["cells"])
    print(f"wrote {FROZEN}: {n} priced of {len(rec['cells'])}; sha256 {sha256(FROZEN)}")
    for c in rec["cells"]:
        if c["priced"]:
            print(f"  {c['cell']} {c['stratum']} {c['declared']:8s} structure arm p1 "
                  f"{c['structure_arm_pct']['phase1_calibrated']:+8.3f}%  priors "
                  f"{c['structure_arm_pct']['priors']:+8.3f}%")
    return 0


# ---------------------------------------------------------------------------
# cells: timing -> per-cell delta, floor, retention
# ---------------------------------------------------------------------------
RAW = os.path.expanduser("~/pt-data/graph-mag/sk")        # untracked raw copies (workstation)
RAW_MANIFEST = os.path.join(DATA, "graph_mag_sk_raw_manifest.txt")
RAW_TOP = ("cells_sk.txt", "probe1.out", "time1.out")
RAW_DIRS = ("probe1", "time1")


def manifest_text(raw):
    """sha256 of every raw file of record: the cells file, the two runs' console output and
    every file under probe1/ and time1/ (meta.csv, timing.csv, logs/cell*.log), sorted."""
    names = [n for n in RAW_TOP]
    for d in RAW_DIRS:
        for root, _, files in os.walk(os.path.join(raw, d)):
            names += [os.path.relpath(os.path.join(root, f), raw) for f in files]
    return "".join(f"{sha256(os.path.join(raw, n))}  {n}\n" for n in sorted(names))


def check_manifest(raw):
    if not os.path.exists(RAW_MANIFEST):
        raise Refused("no committed raw manifest")
    if manifest_text(raw) != open(RAW_MANIFEST).read():
        raise Refused(f"raw files differ from {os.path.relpath(RAW_MANIFEST, PT)}")


def cmd_manifest(a):
    if os.path.exists(RAW_MANIFEST):
        raise Refused(f"{RAW_MANIFEST} exists: the manifest is written once")
    text = manifest_text(a.raw)
    with open(RAW_MANIFEST, "w") as fh:
        fh.write(text)
    print(f"wrote {RAW_MANIFEST}: {text.count(chr(10))} files, sha256 {sha256(RAW_MANIFEST)}")
    return 0


CELL_COLS = ["cell", "kernel", "M", "N", "K", "stratum", "declared", "retained", "why",
             "base_us", "meas_pct", "min_pct", "aa_null_pct", "sk_null_pct", "noise_pct",
             "n_timings", "n_expected", "inc_uid", "sk3_uid", "prov", "run"]
LOG_OK = re.compile(r"^## time (inc|sk3) b(\d+) p(\d+) ok index=(\d+) uid=(\S+) us=(\S+)$")


def read_run(run, want_cells):
    meta = {}
    for m in csv.DictReader(open(os.path.join(run, "meta.csv"))):
        if m["cell"] in meta:
            raise Refused(f"{run}: duplicate meta row {m['cell']}")
        meta[m["cell"]] = m
    tim = collections.defaultdict(list)
    for t in csv.DictReader(open(os.path.join(run, "timing.csv"))):
        tim[t["cell"]].append(t)
    out = {}
    for cid in want_cells:
        if cid not in meta:
            continue
        m = meta[cid]
        logp = os.path.join(run, "logs", f"cell{cid}.log")
        logged = []
        if os.path.exists(logp):
            for line in open(logp):
                mm = LOG_OK.match(line.rstrip("\n"))
                if mm:
                    logged.append(mm.groups())
        out[cid] = (m, tim.get(cid, []), logged)
    return out


def contrast(ts, repeats):
    """feature_enable_p2._contrast on one cell: blocks 0..R-1, two calls per arm per block."""
    ref = collections.defaultdict(list)
    ed = collections.defaultdict(list)
    for t in sorted(ts, key=lambda t: (int(t["block"]), int(t["pos"]))):
        (ref if t["arm"] == "inc" else ed)[int(t["block"])].append(float(t["us"]))
    if set(ref) != set(range(repeats)) or set(ed) != set(range(repeats)) or any(
            len(ref[b]) != 2 or len(ed[b]) != 2 for b in range(repeats)):
        raise Refused("blocks are not exactly 0..R-1 with two calls per arm")
    r = [u for b in range(repeats) for u in ref[b]]
    e = [u for b in range(repeats) for u in ed[b]]
    if min(r + e) <= 0 or not all(math.isfinite(u) for u in r + e):
        raise Refused("non-positive or non-finite time")
    return {"mean_d": st.mean(e) / st.mean(r) - 1.0, "min_d": min(e) / min(r) - 1.0,
            "ref_null": max(abs(ref[b][1] / ref[b][0] - 1.0) for b in range(repeats)),
            "edit_null": max(abs(ed[b][1] / ed[b][0] - 1.0) for b in range(repeats)),
            "base_us": st.median(r)}


def cmd_cells(a):
    if not PROV_RX.match(a.prov):
        raise Refused("malformed PROV line")
    rows = load_set()
    if {r["probe_prov"] for r in rows if r["probe_prov"]} != {a.prov.split(" ", 1)[1]}:
        raise Refused("timing provenance differs from the probe's (not the same build/runner)")
    check_frozen_inputs(json.load(open(FROZEN)))
    for run in a.run:
        if os.path.dirname(os.path.abspath(run)) != os.path.abspath(a.raw) or \
                os.path.basename(os.path.normpath(run)) not in RAW_DIRS:
            raise Refused(f"{run} is not a run of record under {a.raw}")
    check_manifest(a.raw)
    want = [r["cell"] for r in rows]
    seen = {}
    for run in a.run:
        for cid, v in read_run(run, want).items():
            if cid in seen:
                raise Refused(f"cell {cid} appears in two runs")
            seen[cid] = (run, v)
    out = []
    for r in rows:
        cid = r["cell"]
        row = {f: r[f] for f in ("cell", "kernel", "M", "N", "K", "stratum", "declared")}
        row["prov"] = a.prov.split(" ", 1)[1]
        try:
            if not int(r["probe_complete"] or 0):
                raise Refused("not probe-complete (never timed)")
            if cid not in seen:
                raise Refused("no timing run")
            run, (m, ts, logged) = seen[cid]
            row["run"] = os.path.basename(os.path.normpath(run))
            if not m["status"].startswith("measured"):
                raise Refused(f"status {m['status'][:60]}")
            for f in ("inc_uid", "sk3_uid", "inc_index", "sk3_index"):
                if m.get(f) != r[f]:
                    raise Refused(f"{f} {m.get(f)!r} differs from the probe {r[f]!r}")
            if m.get("sk3_final") != r["grid"] or m.get("sk3_sk_ran") != "1":
                raise Refused("timed launch summary differs from the probe")
            if not m.get("args", "").startswith(f"-m {r['M']} -n {r['N']} -k {r['K']} "):
                raise Refused("timed args are not the cell's problem")
            n_ok, n_exp = int(m.get("n_timings") or -1), int(m.get("n_timings_expected") or -2)
            row["n_timings"], row["n_expected"] = n_ok, n_exp
            if n_ok != n_exp or n_exp != 4 * REPEATS or len(ts) != n_exp:
                raise Refused(f"incomplete timing {n_ok}/{n_exp} (rows {len(ts)})")
            # every timing row must be bound to its log line (fe2_run v5+ contract)
            lk = collections.Counter((g[0], g[1], g[2], g[3], g[4], repr(float(g[5])))
                                     for g in logged)
            tk = collections.Counter((t["arm"], t["block"], t["pos"], t["index"], t["uid"],
                                      repr(float(t["us"]))) for t in ts)
            if lk != tk:
                raise Refused("timing.csv rows are not exactly the log's accepted slots")
            for t in ts:
                want_uid = r["inc_uid"] if t["arm"] == "inc" else r["sk3_uid"]
                if t["uid"] != want_uid:
                    raise Refused("a timing row carries another solution's UID")
            c = contrast(ts, REPEATS)
            row["base_us"] = round(c["base_us"], 4)
            row["meas_pct"] = round(100 * c["mean_d"], 4)
            row["min_pct"] = round(100 * c["min_d"], 4)
            row["aa_null_pct"] = round(100 * c["ref_null"], 4)
            row["sk_null_pct"] = round(100 * c["edit_null"], 4)
            row["noise_pct"] = round(max(MIN_FLOOR, 100 * c["ref_null"]), 4)
            row["inc_uid"], row["sk3_uid"] = r["inc_uid"], r["sk3_uid"]
            if 100 * c["ref_null"] > AA_MAX:
                raise Refused(f"A/A spread {100 * c['ref_null']:.2f}% > {AA_MAX}%")
            row["retained"], row["why"] = 1, ""
        except Refused as ex:
            row["retained"], row["why"] = 0, str(ex)
        out.append(row)
    with open(CELLS, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CELL_COLS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in out:
            w.writerow(r)
    kept = [r for r in out if r["retained"]]
    print(f"wrote {CELLS}: {len(kept)}/{len(out)} retained; sha256 {sha256(CELLS)}")
    for r in out:
        print(f"  {r['cell']} {r['stratum']} {r['declared']:8s} "
              + (f"base {r['base_us']:9.2f} us  delta {r['meas_pct']:+8.3f}%  A/A "
                 f"{r['aa_null_pct']:.2f}%" if r["retained"] else f"DROPPED {r['why']}"))
    return 0


# ---------------------------------------------------------------------------
# fit
# ---------------------------------------------------------------------------
class SkRow:
    __slots__ = ("cid", "prob", "y", "noise", "meas", "base_us", "sk", "stratum", "declared",
                 "reduction")


def check_frozen_inputs(frozen):
    """The price function, its constants and the set must be the frozen ones."""
    for key in ("set", "constants_v2", "graph_core", "feature_enable"):
        rec = frozen["inputs"][key]
        if sha256(os.path.join(PT, rec["path"]) if key != "set" else SET) != rec["sha256"]:
            raise Refused(f"{rec['path']} changed after the freeze")


def load_cells():
    frozen = json.load(open(FROZEN))
    check_frozen_inputs(frozen)
    fz = {c["cell"]: c for c in frozen["cells"]}
    out = []
    for r in csv.DictReader(open(CELLS)):
        if r["retained"] != "1":
            continue
        cid = int(r["cell"])
        if not fz.get(cid, {}).get("priced"):
            raise Refused(f"{cid}: retained but not frozen")
        x = SkRow()
        x.cid, x.prob = cid, (int(r["M"]), int(r["N"]), int(r["K"]))
        x.meas, x.base_us = float(r["meas_pct"]), float(r["base_us"])
        x.y = math.log1p(x.meas / 100)
        x.noise = float(r["noise_pct"]) / 100
        x.stratum, x.declared = r["stratum"], r["declared"]
        x.reduction = fz[cid]["probe"]["probe_reduction"]
        _, _, x.sk = structure(r["kernel"], *x.prob)
        if {f: x.sk[f] for f in ("tiles", "grid_used", "segs", "dp_path", "sk_path")} != \
                {f: fz[cid]["structure"][f] for f in ("tiles", "grid_used", "segs", "dp_path",
                                                       "sk_path")}:
            raise Refused(f"{cid}: structure differs from the frozen record")
        out.append(x)
    if not out:
        raise Refused("no retained cells")
    return out


def pred_sk(x, k, arm="anchored"):
    return price(x.sk, k, x.base_us if arm == "anchored" else None)


def fit_sk(rows, k_base, names=SK3):
    k = dict(k_base)
    s = np.array([math.sqrt(x.noise ** 2 + ge.TAU ** 2) for x in rows])
    y = np.array([x.y for x in rows])

    def unpack(v):
        kk = dict(k)
        for n, val in zip(names, v):
            kk[n] = float(val)
        return kk

    def resid(v):
        kk = unpack(v)
        return (np.array([pred_sk(x, kk) for x in rows]) - y) / s
    pri = prior_k()
    x0 = [min(max(pri[n], ge.BOUNDS[n][0] + 1e-6), ge.BOUNDS[n][1] - 1e-6) for n in names]
    alt = [ge.ALT_START.get(n, v) for n, v in zip(names, x0)]
    lo = [ge.BOUNDS[n][0] for n in names]
    hi = [ge.BOUNDS[n][1] for n in names]
    best = None
    for start in (x0, alt):
        res = least_squares(resid, start, bounds=(lo, hi), loss="soft_l1", f_scale=1.0,
                            max_nfev=200)
        if best is None or res.cost < best.cost:
            best = res
    kk = unpack(best.x)
    at = {n: ("lower" if kk[n] <= ge.BOUNDS[n][0] + 1e-9 else
              "upper" if kk[n] >= ge.BOUNDS[n][1] - 1e-9 else "") for n in names}
    return kk, float(best.cost), at


def floors_at(sk, k, base_us):
    """Which floor of graph_core.streamk_from_structure is active at this anchor: 'tier' when
    the bandwidth floor exceeds work * ratio (not on the inert same-decomposition branch),
    'work' when T_base - t_fixed falls below 0.05 * T_base, 'degraded' for S0a."""
    if sk.get("degraded"):
        return "degraded"
    t_base = base_us or (sk["t_est_us"] + k["t_fixed_us"])
    act = []
    if t_base - k["t_fixed_us"] < 0.05 * t_base:
        act.append("work")
    work = max(0.05 * t_base, t_base - k["t_fixed_us"])
    inert = sk["whole"] and sk["dp_path"] == sk["sk_path"]
    if not inert and sk["traffic_sk"] / sk["bw_tier_Bpus"] > work * sk["path_ratio"]:
        act.append("tier")
    return "+".join(act)


def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


def score_rows(ms, ps):
    """ms, ps in percent."""
    out = {"n": len(ms), "zero": float(np.median([mlog(0.0, m) for m in ms])),
           "graph": float(np.median([mlog(p, m) for p, m in zip(ps, ms)]))}
    out["rho"] = (float(spearmanr(ps, ms).correlation)
                  if len(ms) >= 5 and np.std(ps) > 0 and np.std(ms) > 0 else None)
    return out


PRIMARY = ("W", "P", "C")      # the primary fit's strata (declared); S has its own prediction


def lenient(x):
    return max(1.0, 3 * 100 * x.noise)


def row_out(x, preds):
    d = {"cell": x.cid, "stratum": x.stratum, "declared": x.declared, "meas_pct": x.meas,
         "noise_pct": round(100 * x.noise, 4), "lenient_pp": round(lenient(x), 4),
         "base_us": x.base_us, "segs": x.sk["segs"], "path_ratio": round(x.sk["path_ratio"], 6),
         "reduction": x.reduction}
    for n, p in preds.items():
        d[n + "_pct"] = round(100 * math.expm1(p), 4)
    return d


def cmd_fit(a):
    allrows = load_cells()
    rows = [x for x in allrows if x.stratum in PRIMARY]
    if len(rows) < 6:
        raise Refused(f"only {len(rows)} retained primary cells")
    k1, k0 = phase1_k(), prior_k()
    k, cost, at = fit_sk(rows, k1)
    p_fit = [pred_sk(x, k) for x in rows]
    p_p1 = [pred_sk(x, k1) for x in rows]
    p_pri = [pred_sk(x, k0) for x in rows]
    lopo, folds = [], []
    for x in rows:
        tr = [z for z in rows if z.prob != x.prob]
        kf, cf, af = fit_sk(tr, k1)
        lopo.append(pred_sk(x, kf))
        folds.append({"left_out": x.cid, "problem": list(x.prob), "n_train": len(tr),
                      "constants": {n: kf[n] for n in SK3}, "at_bound": af, "cost": cf,
                      "left_out_pred_log": lopo[-1],
                      "left_out_pred_pct": 100 * math.expm1(lopo[-1]),
                      "left_out_meas_pct": x.meas})
    J = jac(rows, k, list(SK3), lambda x, kk: pred_sk(x, kk))
    rep = ident_report(J, list(SK3))
    sv = np.linalg.svd(J, compute_uv=False)
    rep["jacobian_rank"] = int(np.linalg.matrix_rank(J))
    rep["jacobian_singular_values"] = [float(v) for v in sv]
    act = {"fit": collections.Counter(floors_at(x.sk, k, x.base_us) or "none" for x in rows),
           "phase1": collections.Counter(floors_at(x.sk, k1, x.base_us) or "none"
                                         for x in rows)}
    moved = {}
    for i, n in enumerate(SK3):
        hit = [x for x, v in zip(rows, J[:, i]) if abs(v) > 1e-9]
        moved[n] = {"rows": len(hit), "problems": len({x.prob for x in hit}),
                    "strata": dict(collections.Counter(x.stratum for x in hit))}
    ms = [x.meas for x in rows]

    def sc(ps, sel=None):
        idx = range(len(rows)) if sel is None else sel
        return score_rows([ms[i] for i in idx], [100 * math.expm1(ps[i]) for i in idx])
    res = {"schema": "polymorphic-tensile/graph-mag-sk-constants/1", "model_commit": git_head(),
           "cells": {"path": os.path.relpath(CELLS, PT), "sha256": sha256(CELLS)},
           "frozen": {"path": os.path.relpath(FROZEN, PT), "sha256": sha256(FROZEN)},
           "primary_strata": list(PRIMARY), "n_primary": len(rows),
           "n_primary_problems": len({x.prob for x in rows}),
           "fitted": list(SK3), "others": "phase 1 calibration (graph/constants-v2.json)",
           "objective": "graph_core_eval.fit form: soft_l1 least squares of (pred_log - "
                        "meas_log)/sqrt(floor^2 + TAU^2), anchored arm, starts priors and "
                        "ALT_START, max_nfev 200",
           "bounds": {n: list(ge.BOUNDS[n]) for n in SK3},
           "sk_fixed_bounded_at_zero": ge.BOUNDS["sk_fixed_us"][0] >= 0,
           "constants": {n: k[n] for n in SK3}, "at_bound": at, "cost": cost,
           "phase1_values": {n: k1[n] for n in SK3}, "prior_values": {n: k0[n] for n in SK3},
           "identification": {**rep, "moved": moved},
           "active_floors_at_measured_anchors": {kn: dict(v) for kn, v in act.items()},
           "in_sample": sc(p_fit), "lopo": sc(lopo),
           "frozen_phase1_anchored": sc(p_p1), "frozen_priors_anchored": sc(p_pri),
           "by_stratum": {}, "folds": folds,
           "rows": [dict(row_out(x, {"phase1": pp, "priors": pq, "fit": pf, "lopo": pl}),
                         floors_fit=floors_at(x.sk, k, x.base_us),
                         floors_phase1=floors_at(x.sk, k1, x.base_us))
                    for x, pp, pq, pf, pl in zip(rows, p_p1, p_pri, p_fit, lopo)]}
    for s_ in PRIMARY:
        idx = [i for i, x in enumerate(rows) if x.stratum == s_]
        if idx:
            res["by_stratum"][s_] = {"n": len(idx), "lopo": sc(lopo, idx),
                                     "phase1": sc(p_p1, idx), "fit": sc(p_fit, idx)}
    # declared secondaries (never used for the held-out freeze)
    sec = {}
    ka, ca, aa = fit_sk(allrows, k1)
    sec["all_strata"] = {"n": len(allrows), "constants": {n: ka[n] for n in SK3},
                         "at_bound": aa}
    wc = [x for x in rows if x.stratum in ("W", "C")]
    if len(wc) >= 4:
        n2 = ("sk_fixed_us", "sk_tile_us")
        kw, cw, aw = fit_sk(wc, k1, names=n2)
        Jw = jac(wc, kw, list(n2), lambda x, kk: pred_sk(x, kk))
        sec["W+C_t_fixed_at_phase1"] = {"n": len(wc), "constants": {n: kw[n] for n in n2},
                                        "at_bound": aw, "identification": ident_report(
                                            Jw, list(n2))}
    res["secondary"] = sec
    # the skinny stratum: its own frozen prediction (phase 1, priors) and the primary fit
    sk_rows = [x for x in allrows if x.stratum == "S"]
    if sk_rows:
        sp = {"phase1": [pred_sk(x, k1) for x in sk_rows],
              "priors": [pred_sk(x, k0) for x in sk_rows],
              "fit": [pred_sk(x, k) for x in sk_rows],
              "structure_phase1": [pred_sk(x, k1, "structure") for x in sk_rows]}
        ms_s = [x.meas for x in sk_rows]
        resolved = [i for i, x in enumerate(sk_rows) if abs(x.meas) > lenient(x)]
        res["skinny"] = {
            "n": len(sk_rows), "n_resolved": len(resolved),
            "scores": {n: score_rows(ms_s, [100 * math.expm1(p) for p in v])
                       for n, v in sp.items()},
            "sign_wrong_phase1": sum(1 for i in resolved
                                     if math.copysign(1, sp["phase1"][i]) !=
                                     math.copysign(1, sk_rows[i].meas)),
            "rows": [row_out(x, {n: v[i] for n, v in sp.items()})
                     for i, x in enumerate(sk_rows)]}
    with open(CONST_OUT, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    print(f"primary fit on {len(rows)} cells ({res['n_primary_problems']} problems): "
          + ", ".join(f"{n}={k[n]:.4g}{'(' + at[n] + ')' if at[n] else ''}" for n in SK3))
    print(f"   condition {rep['condition_number']:.3g}  Jacobian rank {rep['jacobian_rank']} "
          f"singular values {[round(v, 3) for v in rep['jacobian_singular_values']]}")
    print(f"   active floors at the measured anchors: {res['active_floors_at_measured_anchors']}")
    for n, v in rep["constants"].items():
        print(f"   {n:12s} nominal SE {v['nominal_se_us']:.4g} us  max|corr| "
              f"{v['max_abs_corr']:.3f} ({v['corr_partner']})  moved {moved[n]}")
    for kname in ("in_sample", "lopo", "frozen_phase1_anchored", "frozen_priors_anchored"):
        v = res[kname]
        print(f"   {kname:24s} |log| {v['graph']:.4f} vs zero {v['zero']:.4f}  rho {v['rho']}")
    for s_, v in res["by_stratum"].items():
        print(f"   stratum {s_}: n={v['n']} LOPO {v['lopo']['graph']:.4f} fit "
              f"{v['fit']['graph']:.4f} phase1 {v['phase1']['graph']:.4f} zero "
              f"{v['lopo']['zero']:.4f}")
    for n, v in sec.items():
        print(f"   secondary {n}: {v['constants']} at_bound {v['at_bound']}")
    if "skinny" in res:
        v = res["skinny"]
        print(f"   skinny n={v['n']} resolved {v['n_resolved']} phase-1 sign wrong "
              f"{v['sign_wrong_phase1']}; " + ", ".join(
                  f"{n} {d['graph']:.4f}" for n, d in v["scores"].items())
              + f" zero {v['scores']['phase1']['zero']:.4f}")
        for r in v["rows"]:
            print(f"      {r['cell']} {r['declared']:5s} meas {r['meas_pct']:+8.2f}%  phase1 "
                  f"{r['phase1_pct']:+8.2f}%  fit {r['fit_pct']:+8.2f}%  structure "
                  f"{r['structure_phase1_pct']:+8.2f}%")
    print(f"wrote {CONST_OUT} sha256 {sha256(CONST_OUT)}")
    return 0


FOLDS_OUT = os.path.join(PT, "graph", "eval", "graph-mag-sk-lopo-folds.json")


def cmd_lopo_folds(a):
    """codex-review-3 R43: publish the LOPO fold vectors.  Re-runs the primary fit and refuses
    unless every published field reproduces exactly (except model_commit)."""
    pub = json.load(open(CONST_OUT))
    if sha256(CELLS) != pub["cells"]["sha256"] or sha256(FROZEN) != pub["frozen"]["sha256"]:
        raise Refused("published fit inputs changed")
    keep = CONST_OUT
    tmp = CONST_OUT + ".reproduce"
    globals()["CONST_OUT"] = tmp
    try:
        with open(os.devnull, "w") as dn:
            old = sys.stdout
            sys.stdout = dn
            try:
                cmd_fit(a)
            finally:
                sys.stdout = old
        rep = json.load(open(tmp))
    finally:
        globals()["CONST_OUT"] = keep
        if os.path.exists(tmp):
            os.remove(tmp)
    rep["model_commit"] = pub["model_commit"]
    if rep != pub:
        raise Refused("re-running the fit does not reproduce the published constants")
    out = {"schema": "polymorphic-tensile/graph-mag-sk-lopo-folds/1",
           "reproduces": {"path": os.path.relpath(CONST_OUT, PT), "sha256": sha256(CONST_OUT)},
           "unit": "problem (every primary cell is its own problem; the folds are not weight- "
                   "or kernel-disjoint)",
           "fitted": list(SK3), "code_commit": git_head(), "folds": pub["folds"]}
    with open(FOLDS_OUT, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    for f in pub["folds"]:
        print(f"  hold {f['left_out']} {f['problem']} "
              f"{ {n: round(v, 4) for n, v in f['constants'].items()} } bound {f['at_bound']} "
              f"pred {f['left_out_pred_pct']:+.2f}% meas {f['left_out_meas_pct']:+.2f}%")
    print(f"wrote {FOLDS_OUT}")
    return 0


# ---------------------------------------------------------------------------
# strict disjointness recheck (codex-review-3 R43)
# ---------------------------------------------------------------------------
RECHECK_OUT = os.path.join(PT, "graph", "eval", "graph-mag-sk-disjoint-recheck.json")


def cmd_disjoint_recheck(a):
    """The design's supplemental working-tree scan skipped unreadable files and unparseable
    rows silently.  Re-run it at a given commit (blobs via git show, never the working tree),
    count and list every skip, and re-test the committed set; refuse on any collision."""
    import graph_mag_design as gd
    import io
    probs, weights, _, _, msha, nfiles = gd.used_problems()
    if msha != gd.MANIFEST_SHA:
        raise Refused("pinned manifest differs")
    for r in csv.DictReader(open(GFX1201_IDSET)):
        M, N, K = int(r["M"]), int(r["N"]), int(r["K"])
        probs.update({(M, N, K), (N, M, K)})
        weights.update({(M, K), (N, K)})
    ls = subprocess.run(["git", "ls-tree", "-r", "--name-only", a.rev, "--", "."],
                        capture_output=True, text=True, cwd=PT, check=True).stdout.split()
    own = {os.path.relpath(SET, PT), os.path.relpath(CELLS, PT)}
    skipped, n_rows, n_files = [], 0, 0
    for rel in sorted(x for x in ls if x.endswith(".csv")):
        if rel in own:
            continue
        txt = subprocess.run(["git", "show", f"{a.rev}:./{rel}"], capture_output=True,
                             cwd=PT).stdout
        try:
            rd = csv.DictReader(io.StringIO(txt.decode()))
            cols = rd.fieldnames or []
        except (UnicodeDecodeError, csv.Error) as ex:
            skipped.append([rel, 0, f"unreadable: {type(ex).__name__}"])
            continue
        trip = next((t for t in gd.TRIPLES if all(c in cols for c in t)), None)
        if not trip and "problem" not in cols:
            continue
        n_files += 1
        for i, r in enumerate(rd, start=2):
            try:
                if trip:
                    M, N, K = (int(float(r[c])) for c in trip)
                else:
                    f = str(r["problem"]).split("|")
                    if len(f) != 5:
                        raise ValueError("problem key is not arch|M|N|K|batch")
                    M, N, K = (int(float(v)) for v in f[1:4])
            except (TypeError, ValueError, KeyError) as ex:
                skipped.append([rel, i, f"{type(ex).__name__}: {str(ex)[:60]}"])
                continue
            probs.update({(M, N, K), (N, M, K)})
            weights.update({(M, K), (N, K)})
            n_rows += 1
    bad = []
    for r in load_set():
        M, N, K = int(r["M"]), int(r["N"]), int(r["K"])
        if (M, N, K) in probs:
            bad.append(f"{r['cell']}: problem")
        if (M, K) in weights or (N, K) in weights:
            bad.append(f"{r['cell']}: weight pair")
    by_file = collections.Counter(x[0] for x in skipped)
    out = {"rev": subprocess.run(["git", "rev-parse", a.rev], capture_output=True, text=True,
                                 cwd=PT, check=True).stdout.strip(),
           "pinned_base_files": nfiles, "tree_files_with_dimensions": n_files,
           "tree_rows": n_rows, "problems_both_orders": len(probs), "weight_pairs": len(weights),
           "skipped_rows": len(skipped), "skipped_by_file": dict(by_file),
           "skipped_examples": skipped[:20], "collisions": bad,
           "set": {"path": os.path.relpath(SET, PT), "sha256": sha256(SET)}}
    with open(RECHECK_OUT, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(f"rev {out['rev'][:11]}: {n_files} csv files with dimensions, {n_rows} rows, "
          f"{len(probs)} problems, {len(weights)} weight pairs; skipped rows {len(skipped)} "
          f"{dict(by_file)}; collisions {bad or 'none'}")
    if bad:
        raise Refused("collision: " + "; ".join(bad))
    return 0


# ---------------------------------------------------------------------------
# held-out: freeze, then score
# ---------------------------------------------------------------------------
PRED_COLS = ["mid", "arch", "panel", "family", "kind", "pure_sk", "problem", "meas_pct",
             "noise_pct", "sk_anchored_pct", "sk_structure_pct", "sk_anchored_ws0_pct",
             "sk_structure_ws0_pct", "p1cal_anchored_pct"]


def heldout_rows():
    """(rows, panel): the 893-row evaluation's Stream-K family (gfx942 primary, gfx950
    transfer) and the gfx942 phase-3 'held-out only' rows (never calibrated)."""
    rows, _ = ge.prepare(MEAS)
    out = []
    for x in rows:
        if x.kind not in ("sk", "ws"):
            continue
        if ge.trainable(x):
            panel = "eval_" + x.r["arch"]
        elif x.r["arch"] == "gfx942" and x.r["exclude"].startswith("held-out only") and \
                x.r["valid"] == "yes":
            panel = "p3_heldout_gfx942"
        else:
            continue
        out.append((x, panel))
    return out


def cmd_heldout_freeze(a):
    if os.path.exists(PRED):
        raise Refused(f"{PRED} exists: the held-out freeze is written once")
    cst = json.load(open(CONST_OUT))
    if sha256(CELLS) != cst["cells"]["sha256"] or sha256(FROZEN) != cst["frozen"]["sha256"]:
        raise Refused("the ID constants were not fitted on the committed cells")
    k1 = phase1_k()
    k = dict(k1, **cst["constants"])
    # codex-review-3 R43 sensitivity: ws_probe_us at its prior instead of phase 1's value,
    # which was fitted on the historical rows (stealing paths only; pure Stream-K unaffected)
    k_ws0 = dict(k, ws_probe_us=prior_k()["ws_probe_us"])

    def pct(x, kk, arm):
        return round(100 * math.expm1(ge.predict_row(x, kk, arm)), 6)
    out = []
    for x, panel in heldout_rows():
        out.append({"mid": x.r["mid"], "arch": x.r["arch"], "panel": panel, "family": x.fam,
                    "kind": x.kind, "pure_sk": int(x.kind == "sk" and not x.wqs),
                    "problem": x.prob, "meas_pct": x.r["meas_pct"],
                    "noise_pct": x.r["noise_pct"],
                    "sk_anchored_pct": pct(x, k, "anchored"),
                    "sk_structure_pct": pct(x, k, "structure"),
                    "sk_anchored_ws0_pct": pct(x, k_ws0, "anchored"),
                    "sk_structure_ws0_pct": pct(x, k_ws0, "structure"),
                    "p1cal_anchored_pct": pct(x, k1, "anchored")})
    with open(PRED, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=PRED_COLS, lineterminator="\n")
        w.writeheader()
        for r in out:
            w.writerow(r)
    dg = sha256(PRED)
    with open(PRED + ".sha256", "w") as fh:
        fh.write(f"{dg}  {os.path.basename(PRED)}\n")
    rec = {"schema": "polymorphic-tensile/graph-edit/1", "session": "graph-mag",
           "name": "graph-mag-sk-heldout", "edit": "re-anchor(t_fixed_us, sk_fixed_us, "
           "sk_tile_us) on the disjoint MI300X Stream-K ID set",
           "constants": {"path": os.path.relpath(CONST_OUT, PT), "sha256": sha256(CONST_OUT),
                         "values": cst["constants"]},
           "predictions": {"path": os.path.relpath(PRED, PT), "sha256": dg, "rows": len(out),
                           "panels": dict(collections.Counter(r["panel"] for r in out))},
           "ws_probe_us": {"primary": k["ws_probe_us"], "sensitivity_ws0": k_ws0["ws_probe_us"],
                           "note": "primary carries phase 1's ws_probe_us, fitted on the "
                                   "historical rows themselves: the mixed (stealing) rows are "
                                   "not fully held out under it; *_ws0 columns are the declared "
                                   "prior sensitivity; pure_sk rows do not use ws_probe_us"},
           "inputs": {"measurements": {"path": os.path.relpath(MEAS, PT), "sha256": sha256(MEAS)},
                      "constants_v2": {"path": os.path.relpath(gc.CONSTANTS_PATH, PT),
                                       "sha256": sha256(gc.CONSTANTS_PATH)},
                      "graph_core": {"path": "tools/graph_core.py",
                                     "sha256": sha256(os.path.join(HERE, "graph_core.py"))},
                      "graph_core_eval": {"path": "tools/graph_core_eval.py",
                                          "sha256": sha256(os.path.join(HERE,
                                                                        "graph_core_eval.py"))},
                      "this_tool": {"path": "tools/graph_mag_sk.py",
                                    "sha256": sha256(os.path.abspath(__file__))}},
           "note": "frozen before score. The prices are computed from each row's structure, the "
                   "constants above and the row's recorded base time (anchored arm) only. The "
                   "file also copies each row's meas_pct and noise_pct from "
                   "graph/measurements.csv for the scorer: those labels are read and written "
                   "here, but not used for pricing."}
    with open(HELD_EDIT, "w") as fh:
        json.dump(rec, fh, indent=1)
        fh.write("\n")
    print(f"wrote {PRED} ({len(out)} rows, {rec['predictions']['panels']}) sha256 {dg}")
    print(f"wrote {HELD_EDIT}")
    return 0


def by_problem(sel, col):
    """One vote per problem: median |log| within a problem, then the median over problems;
    col None is the zero predictor."""
    byp = collections.defaultdict(list)
    for r, p in sel:
        byp[r["problem"]].append(mlog(0.0 if p is None else p, float(r["meas_pct"])))
    return float(np.median([st.median(v) for v in byp.values()]))


def panel_scores(sel, arms):
    """sel: [(pred row, {arm: pred pct})] on identical support."""
    ms = [float(r["meas_pct"]) for r, _ in sel]
    d = {"n": len(sel), "problems": len({r["problem"] for r, _ in sel}),
         "rows": {"zero": float(np.median([mlog(0.0, m) for m in ms]))},
         "problems_vote": {"zero": by_problem([(r, None) for r, _ in sel], None)}, "rho": {}}
    for an in arms:
        ps = [pp[an] for _, pp in sel]
        sc = score_rows(ms, ps)
        d["rows"][an] = sc["graph"]
        d["rho"][an] = sc["rho"]
        d["problems_vote"][an] = by_problem([(r, pp[an]) for r, pp in sel], an)
    return d


def cmd_score(a):
    side = open(PRED + ".sha256").read().split()[0]
    rec = json.load(open(HELD_EDIT))
    if not (sha256(PRED) == side == rec["predictions"]["sha256"]):
        raise Refused("held-out predictions do not match their frozen digest")
    if sha256(GM_PRED) != GM_PRED_SHA:
        raise Refused("graph-mag held-out predictions are not the frozen ones")
    gm = {r["mid"]: r for r in csv.DictReader(open(GM_PRED))}
    p1 = {r["mid"]: r for r in csv.DictReader(open(P1_PRED))}
    rows = list(csv.DictReader(open(PRED)))
    own = ("sk_anchored", "sk_structure", "sk_anchored_ws0", "sk_structure_ws0",
           "p1cal_anchored")
    out = {"pred": {"path": os.path.relpath(PRED, PT), "sha256": side},
           "graph_mag_pred": {"path": os.path.relpath(GM_PRED, PT), "sha256": GM_PRED_SHA},
           "phase1_pred": {"path": os.path.relpath(P1_PRED, PT), "sha256": sha256(P1_PRED)},
           "metric": "median |log((100 + pred) / (100 + meas))| by rows, and by problems "
                     "(median within a problem, then over problems); zero = predict 0",
           "panels": {}}
    groups = {p: [r for r in rows if r["panel"] == p] for p in sorted({r["panel"] for r in rows})}
    # the parent's streamk+ws family pools both archs (notes/graph-mag.md 2.4): same support
    groups["eval_pooled_gfx942_gfx950"] = [r for r in rows if r["panel"].startswith("eval_")]
    # codex-review-3 R43: the pure Stream-K rows (no stealing path, no ws_probe_us) separately
    for g in list(groups):
        groups[g + "__pure_sk"] = [r for r in groups[g] if r["pure_sk"] == "1"]
    for panel, rs in groups.items():
        if not rs:
            continue
        res = {"all": panel_scores([(r, {an: float(r[an + "_pct"]) for an in own})
                                    for r in rs], own)}
        if not rs:
            continue
        for name, src, col in (("vs_graph_mag_frozen", gm, "id_anchored_pct"),
                               ("vs_phase1_loco", p1, "loco_anchored_pct")):
            sel = [(r, {"sk_anchored": float(r["sk_anchored_pct"]),
                        "sk_anchored_ws0": float(r["sk_anchored_ws0_pct"]),
                        "other": float(src[r["mid"]][col])}) for r in rs if r["mid"] in src]
            if sel:
                res[name] = panel_scores(sel, ("sk_anchored", "sk_anchored_ws0", "other"))
        out["panels"][panel] = res
        al = res["all"]
        print(f"{panel:18s} n={al['n']} problems={al['problems']}")
        print(f"   rows    : zero {al['rows']['zero']:.4f}  ID-anchored {al['rows']['sk_anchored']:.4f}"
              f"  ID-structure {al['rows']['sk_structure']:.4f}  ID-anchored ws0 "
              f"{al['rows']['sk_anchored_ws0']:.4f}  phase-1 cal (in-sample) "
              f"{al['rows']['p1cal_anchored']:.4f}")
        print(f"   problems: zero {al['problems_vote']['zero']:.4f}  ID-anchored "
              f"{al['problems_vote']['sk_anchored']:.4f}  ID-structure "
              f"{al['problems_vote']['sk_structure']:.4f}")
        for name in ("vs_graph_mag_frozen", "vs_phase1_loco"):
            if name in res:
                v = res[name]
                print(f"   {name:20s} n={v['n']}: rows ID {v['rows']['sk_anchored']:.4f} other "
                      f"{v['rows']['other']:.4f} zero {v['rows']['zero']:.4f} | problems ID "
                      f"{v['problems_vote']['sk_anchored']:.4f} other "
                      f"{v['problems_vote']['other']:.4f} zero {v['problems_vote']['zero']:.4f}")
    with open(BOARD, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(f"wrote {BOARD}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("diagnose")
    p = sub.add_parser("design")
    p.add_argument("--cells-out", default=CELLS_TXT)
    p = sub.add_parser("probe")
    p.add_argument("--meta", required=True)
    p.add_argument("--prov", required=True)
    sub.add_parser("freeze")
    p = sub.add_parser("cells")
    p.add_argument("--run", action="append", required=True)
    p.add_argument("--prov", required=True)
    p.add_argument("--raw", default=RAW)
    p = sub.add_parser("manifest")
    p.add_argument("--raw", default=RAW)
    sub.add_parser("lopo-folds")
    p = sub.add_parser("disjoint-recheck")
    p.add_argument("--rev", default="HEAD")
    sub.add_parser("fit")
    sub.add_parser("heldout-freeze")
    sub.add_parser("score")
    a = ap.parse_args()
    try:
        return {"diagnose": lambda: (cmd_diagnose(a), 0)[1], "design": lambda: cmd_design(a),
                "probe": lambda: cmd_probe(a), "freeze": lambda: cmd_freeze(a),
                "cells": lambda: cmd_cells(a), "fit": lambda: cmd_fit(a),
                "manifest": lambda: cmd_manifest(a), "lopo-folds": lambda: cmd_lopo_folds(a),
                "disjoint-recheck": lambda: cmd_disjoint_recheck(a),
                "heldout-freeze": lambda: cmd_heldout_freeze(a),
                "score": lambda: cmd_score(a)}[a.cmd]()
    except Refused as ex:
        print(f"REFUSED: {ex}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
