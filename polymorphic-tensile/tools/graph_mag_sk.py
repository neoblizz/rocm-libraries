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
          A/A floor, retention -> data/graph_mag_sk_cells_gfx942.csv (written only when it is
          the pinned table byte for byte).
fit       ONLY t_fixed_us, sk_fixed_us, sk_tile_us on the retained cells (anchored arm, phase 1's
          objective and bounds); identification; leave-one-problem-out -> graph/graph-mag-sk-
          constants.json.
heldout-freeze  the gfx942 (and, as transfer, gfx950) Stream-K evaluation rows priced with the
          ID constants, every other constant at phase 1's calibration ->
          graph/eval/graph-mag-sk-predictions.csv (+ .sha256) and graph/edits/graph-mag-sk-
          heldout-frozen.json.  Commit BEFORE score.
score     rows and problems vs zero on identical support; phase 1's LOCO stream prices and the
          frozen graph-mag held-out prices alongside -> graph/eval/graph-mag-sk-scoreboard.json.

Pins (codex-review-3 R52): the raw manifest, the reduced cells table, the frozen ID record,
phase 1's predictions and the held-out freeze record are pinned by full sha256 in this file,
outside any receipt a local rerun could refresh.  cells, fit (load_cells) and score refuse
anything else, and they validate content and joins as well (see each function).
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
# codex-review-3 R52: full sha256 of the committed records, pinned here (not in a receipt)
RAW_MANIFEST_SHA = "72df02bc5029ec96fc8f5ea1a1f624d9a3ea0d8a72605b852bd610ce1744edde"
CELLS_SHA = "bd0719a2d1cfe51e55b98695e457440f61a21e568265c79879623c5658c6c2b7"
FROZEN_SHA = "9cb3e4f1b7feb3e711583e9d1edef898fae1be59558b9603ec038a881f87381a"
P1_PRED_SHA = "820e795e63e9418370731c165516122b06ea1b2f0b48099921583d363b9d560c"
HELD_EDIT_SHA = "230e3ae3ab5cda48eba2b424fe77913e9256994d46ebc094a2571810bb4d76d7"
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


def pinned(path, digest, what):
    """Refuse unless the file holds exactly the pinned bytes."""
    if not os.path.isfile(path) or sha256(path) != digest:
        raise Refused(f"{what} is not the pinned one (sha256 {digest[:16]}...)")


def table(path, cols=None, what=None):
    """A CSV read strictly: a header of unique names (exactly cols when given) and every row
    exactly as wide as the header."""
    what = what or os.path.basename(path)
    if not os.path.isfile(path):
        raise Refused(f"{what}: missing")
    with open(path, newline="") as fh:
        rd = csv.DictReader(fh, strict=True)
        try:
            rows = list(rd)
        except csv.Error as ex:
            raise Refused(f"{what}: {ex}")
        head = rd.fieldnames or []
    if not head or len(set(head)) != len(head) or (cols is not None and head != list(cols)):
        raise Refused(f"{what}: unexpected header")
    if any(None in r or None in r.values() for r in rows):
        raise Refused(f"{what}: a row is not as wide as the header")
    return rows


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
    """The raw files must be the manifest's and the manifest the pinned one (codex-review-3 R52:
    a manifest refreshed next to changed raw files is refused)."""
    if not os.path.exists(RAW_MANIFEST):
        raise Refused("no committed raw manifest")
    pinned(RAW_MANIFEST, RAW_MANIFEST_SHA, os.path.relpath(RAW_MANIFEST, PT))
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
# The runs of record and fe2_run's contract for them (bench/remote/fe2_run.py:960-1004), checked
# slot by slot after tools/codex_review_sktime3.py:slots (codex-review-3 R52)
PROBE_RUN, TIME_RUN = RAW_DIRS
TIME_COLS = ["cell", "arm", "block", "pos", "us", "iters", "index", "uid"]
ABBA = (("inc", "sk3", "sk3", "inc"), ("sk3", "inc", "inc", "sk3"))   # even, odd blocks
N_SLOTS = 4 * REPEATS                    # two arms, two calls per arm per block
ITERS = (10, 2000)                       # fe2_run clamps every call's iterations to this range
PROBE_STATUS = "checked (see *_valid per arm)"
LOG_STAGES = ["## discover rc=0", "## summary inc rc=0", "## summary sk3 rc=0"]
RUNNER = {"common": "--rotating 512 --workspace 134217728", "parser": "paren-aware-v2",
          "guard": "fail-closed-v6", "env": ""}           # the runner settings of record
# the only meta fields a timing run may change from its probe; the rest (args, identity, launch
# summary, fallbacks, environment) must be the probe's.  These take exactly these values
# (validation skipped: timed with --max-validate 0), and iters lies in ITERS.
TIMED_EXACT = {"status": "measured", "arms": "inc sk3", "repeats": str(REPEATS),
               "n_timings": str(N_SLOTS), "n_timings_expected": str(N_SLOTS),
               "inc_valid": "skipped(size)", "sk3_valid": "skipped(size)",
               "inc_norm_error": None, "sk3_norm_error": None}
TIMED = set(TIMED_EXACT) | {"iters"}
# launch, process and fallback flags of a clean Stream-K probe (no failure or fallback indicator)
LAUNCH_OK = {"inc_rc": "0", "sk3_rc": "0", "inc_probe_ok": "1", "sk3_probe_ok": "1",
             "inc_n_summaries": "0", "sk3_n_summaries": "1", "sk3_sk_ran": "1",
             "sk3_summary_ok": "1", "sk3_launched_ok": "1", "sk3_dpOnly": "no",
             "sk3_forceDPOnly": "no", "sk3_source": "none", "sk3_effective": "StaticGrid",
             "sk3_changedBy": "none", "sk3_fixedGrid": "no", "sk3_workspaceDPFallback": "no",
             "sk3_treeBoundsFallback": "no", "sk3_clusterDPMulticast": "no"}
# probe meta field -> the set column cmd_probe copied it to
PROBE_COPY = (("inc_index", "inc_index"), ("inc_uid", "inc_uid"), ("sk3_index", "sk3_index"),
              ("sk3_uid", "sk3_uid"), ("sk3_final", "probe_final"), ("sk3_tiles", "probe_tiles"),
              ("sk3_skTiles", "probe_skTiles"), ("sk3_skSplit", "probe_skSplit"),
              ("sk3_reduction", "probe_reduction"), ("sk3_given", "probe_workspace"),
              ("inc_valid", "inc_valid"), ("sk3_valid", "sk3_valid"))


def read_run(raw, run, plan):
    """One run of record, read strictly: meta.csv is the DESIGN roster in order (one row per
    cell); timing.csv is N_SLOTS rows per cell in roster order (none for the probe run, which
    timed nothing); logs/ holds exactly one log per cell.  Returns (meta rows, timing rows)."""
    meta = table(os.path.join(raw, run, "meta.csv"), what=f"{run}/meta.csv")
    if [m["cell"] for m in meta] != [p["cell"] for p in plan]:
        raise Refused(f"{run}/meta.csv is not the DESIGN roster in order, one row per cell")
    calls = table(os.path.join(raw, run, "timing.csv"), TIME_COLS, f"{run}/timing.csv")
    want = [p["cell"] for p in plan for _ in range(N_SLOTS)] if run == TIME_RUN else []
    if [t["cell"] for t in calls] != want:
        raise Refused(f"{run}/timing.csv is not {len(want)} rows, {N_SLOTS if want else 0} per "
                      "cell in roster order")
    logs = os.path.join(raw, run, "logs")
    if not os.path.isdir(logs) or \
            sorted(os.listdir(logs)) != sorted(f"cell{p['cell']}.log" for p in plan):
        raise Refused(f"{run}/logs/ is not one log per cell")
    return meta, calls


def probe_problems(p, pm):
    """The probe row of record against the set's probe columns (cmd_probe copied them from it)
    and a clean Stream-K launch; [] for a complete probe."""
    why = []
    if pm.get("status") != PROBE_STATUS:
        why.append(f"probe status {str(pm.get('status'))[:60]!r}")
    if not pm.get("args", "").startswith(f"-m {p['M']} -n {p['N']} -k {p['K']} "):
        why.append("probe args are not the cell's problem")
    for f, v in (*RUNNER.items(), *LAUNCH_OK.items()):
        if pm.get(f) != v:
            why.append(f"probe {f}={pm.get(f)!r}")
    if pm.get("sk3_launched") != pm.get("sk3_symbol"):
        why.append("the launched kernel is not the edit's")
    for f, g in PROBE_COPY:
        if pm.get(f) != p[g]:
            why.append(f"probe {f}={pm.get(f)!r} is not the set's {g}={p[g]!r}")
    for arm in ("inc", "sk3"):
        if pm.get(f"{arm}_valid") not in ("pass", "skipped(size)"):
            why.append(f"probe {arm} validation {pm.get(f'{arm}_valid')!r}")
    if p["probe_final"] != p["grid"] or p["probe_tiles"] != p["tiles"]:
        why.append("the probed grid or tiles are not the structure's")
    if p["probe_complete"] != "1" or p["probe_why"]:
        why.append("not probe-complete (never timed)")
    return why


def timed_problems(pm, m):
    """The timing run's meta row against its probe: only TIMED fields may differ, with exactly
    TIMED_EXACT's values and iters in ITERS; [] when it is."""
    moved = sorted(f for f in set(pm) | set(m) if pm.get(f) != m.get(f) and f not in TIMED)
    why = [f"timing record differs from the probe's in {', '.join(moved)}"] if moved else []
    why += [f"timing {f}={m.get(f)!r}, not {v!r}" for f, v in TIMED_EXACT.items()
            if m.get(f) != v]
    it = m.get("iters") or ""
    if not re.fullmatch(r"[1-9][0-9]{0,5}", it) or not ITERS[0] <= int(it) <= ITERS[1]:
        why.append(f"iterations {it!r} outside {list(ITERS)}")
    return why


def slots(p, m, calls, tail):
    """One cell's timing rows (file order) and log lines from the first '## time ': exactly the
    N_SLOTS ABBA slots, block b position q arm ABBA[b % 2][q], each with the probe's index and
    UID, the run's iterations, a canonical positive time, and its exact log echo; no rejected
    call, no repeated or missing position.  Returns each arm's times in slot order."""
    if len(calls) != N_SLOTS or len(tail) != N_SLOTS:
        raise Refused(f"{len(calls)} timing rows and {len(tail)} log slot lines, not {N_SLOTS}")
    series = {"inc": [], "sk3": []}
    for i, (t, line) in enumerate(zip(calls, tail)):
        b, q = divmod(i, 4)
        arm = ABBA[b % 2][q]
        try:
            us = float(t["us"])
        except ValueError:
            raise Refused(f"slot b{b} p{q}: time {t['us']!r}")
        if not (math.isfinite(us) and us > 0):
            raise Refused(f"slot b{b} p{q}: time {t['us']!r}")
        want = {"cell": p["cell"], "arm": arm, "block": str(b), "pos": str(q), "us": repr(us),
                "iters": m["iters"], "index": p[arm + "_index"], "uid": p[arm + "_uid"]}
        if t != want:
            raise Refused(f"slot b{b} p{q}: timing row is not the {arm} slot of the probed "
                          "kernel at the run's iterations")
        if line != (f"## time {arm} b{b} p{q} ok index={want['index']} uid={want['uid']} "
                    f"us={want['us']}"):
            raise Refused(f"slot b{b} p{q}: log line is not the slot's echo")
        series[arm].append(us)
    return series


def contrast(series):
    """feature_enable_p2._contrast on one cell's validated slots: each arm's 2 * REPEATS times
    in slot order, two per block (A/A and edit nulls pair the two calls of a block)."""
    r, e = series["inc"], series["sk3"]
    if len(r) != 2 * REPEATS or len(e) != 2 * REPEATS:
        raise Refused("not two calls per arm in each of the REPEATS blocks")
    if min(r + e) <= 0 or not all(math.isfinite(u) for u in r + e):
        raise Refused("non-positive or non-finite time")
    return {"mean_d": st.mean(e) / st.mean(r) - 1.0, "min_d": min(e) / min(r) - 1.0,
            "ref_null": max(abs(r[2 * b + 1] / r[2 * b] - 1.0) for b in range(REPEATS)),
            "edit_null": max(abs(e[2 * b + 1] / e[2 * b] - 1.0) for b in range(REPEATS)),
            "base_us": st.median(r)}


def cmd_cells(a):
    """Reduce the run of record (codex-review-3 R52).  Refused unless the raw files are the
    pinned manifest's, the cells file and probe meta are the frozen record's, and both runs
    have the full roster; a cell is dropped with its reason when its probe, its timing record
    or any of its slots breaks fe2_run's contract, or its A/A null exceeds AA_MAX.  The table
    is written only when it is the pinned one byte for byte."""
    if not PROV_RX.match(a.prov):
        raise Refused("malformed PROV line")
    prov = a.prov.split(" ", 1)[1]
    frozen = load_frozen()
    rows = load_set()
    if {r["probe_prov"] for r in rows} != {prov} or frozen["probe_prov"] != [prov]:
        raise Refused("timing provenance differs from the probe's (not the same build/runner)")
    if [os.path.abspath(run) for run in a.run] != [os.path.join(os.path.abspath(a.raw),
                                                                 TIME_RUN)]:
        raise Refused(f"the run of record is {TIME_RUN} under {a.raw}, alone")
    check_manifest(a.raw)
    for name, key in (("cells_sk.txt", "cells_file_sha256"),
                      (os.path.join(PROBE_RUN, "meta.csv"), "probe_meta_sha256")):
        if sha256(os.path.join(a.raw, name)) != frozen[key]:
            raise Refused(f"{name} is not the frozen record's")
    probe, _ = read_run(a.raw, PROBE_RUN, rows)
    meta, calls = read_run(a.raw, TIME_RUN, rows)
    out = []
    for i, (r, pm, m) in enumerate(zip(rows, probe, meta)):
        cid = r["cell"]
        row = {f: r[f] for f in ("cell", "kernel", "M", "N", "K", "stratum", "declared")}
        row["prov"], row["run"] = prov, TIME_RUN
        try:
            why = probe_problems(r, pm) or timed_problems(pm, m)
            if why:
                raise Refused("; ".join(why))
            row["n_timings"], row["n_expected"] = int(m["n_timings"]), int(m["n_timings_expected"])
            try:
                with open(os.path.join(a.raw, TIME_RUN, "logs", f"cell{cid}.log"), "rb") as fh:
                    text = fh.read().decode()
            except UnicodeDecodeError:
                raise Refused("log is not text")
            if "## time " not in text or not text.endswith("\n"):
                raise Refused("log has no timing slots or ends in a partial line")
            head, tail = text[:text.index("## time ")], text[text.index("## time "):]
            if not head.startswith(LOG_STAGES[0] + "\n") or \
                    [ln for ln in head.splitlines() if ln.startswith("## ")] != LOG_STAGES:
                raise Refused("log stages before timing are not discover, summary inc, summary "
                              "sk3 with rc=0")
            c = contrast(slots(r, m, calls[N_SLOTS * i:N_SLOTS * (i + 1)], tail.splitlines()))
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
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CELL_COLS, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for r in out:
        w.writerow(r)
    dg = hashlib.sha256(buf.getvalue().encode()).hexdigest()
    if dg != CELLS_SHA:
        dropped = "; ".join(f"{r['cell']} {r['why']}" for r in out if not r["retained"])
        raise Refused(f"the reduction is not the pinned cells table (sha256 {dg[:16]}...), not "
                      f"written; dropped: {dropped or 'none'}")
    with open(CELLS, "w", newline="") as fh:
        fh.write(buf.getvalue())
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


def load_frozen():
    """The frozen ID record (pinned) and the inputs it froze: the set, the constants and the
    price code."""
    pinned(FROZEN, FROZEN_SHA, os.path.relpath(FROZEN, PT))
    frozen = json.load(open(FROZEN))
    check_frozen_inputs(frozen)
    return frozen


def number(r, f, lo=-math.inf):
    """A finite float field of the cells table, at least lo."""
    try:
        v = float(r[f])
    except ValueError:
        v = math.nan
    if not (math.isfinite(v) and v >= lo):
        raise Refused(f"{r['cell']}: {f}={r[f]!r}")
    return v


def load_cells():
    """The retained cells for training (codex-review-3 R52): only the pinned table, read with
    its full schema and the DESIGN roster in order; every row is the set's cell with the
    probe's UIDs and provenance, and every retained row has complete timing, no reason, a
    positive anchor and the declared floor and A/A rule."""
    frozen = load_frozen()
    pinned(CELLS, CELLS_SHA, os.path.relpath(CELLS, PT))
    rows = table(CELLS, CELL_COLS, os.path.relpath(CELLS, PT))
    plan = load_set()
    if [r["cell"] for r in rows] != [p["cell"] for p in plan]:
        raise Refused("the cells table is not the DESIGN roster in order, one row per cell")
    fz = {c["cell"]: c for c in frozen["cells"]}
    out = []
    for r, p in zip(rows, plan):
        cid = int(r["cell"])
        for f, g in (("kernel", "kernel"), ("M", "M"), ("N", "N"), ("K", "K"),
                     ("stratum", "stratum"), ("declared", "declared"), ("prov", "probe_prov")):
            if r[f] != p[g]:
                raise Refused(f"{cid}: {f}={r[f]!r} is not the set's {p[g]!r}")
        if r["run"] != TIME_RUN or r["retained"] not in ("0", "1") or \
                (r["retained"] == "1") != (r["why"] == ""):
            raise Refused(f"{cid}: run, retention and reason disagree")
        if r["retained"] != "1":
            continue
        if not fz.get(cid, {}).get("priced"):
            raise Refused(f"{cid}: retained but not frozen")
        if (r["n_timings"], r["n_expected"]) != (str(N_SLOTS), str(N_SLOTS)) or \
                (r["inc_uid"], r["sk3_uid"]) != (p["inc_uid"], p["sk3_uid"]):
            raise Refused(f"{cid}: incomplete timing or not the probe's UIDs")
        aa = number(r, "aa_null_pct", 0.0)
        number(r, "sk_null_pct", 0.0)
        if aa > AA_MAX or number(r, "noise_pct") != max(MIN_FLOOR, aa) or \
                number(r, "base_us") <= 0:
            raise Refused(f"{cid}: anchor, A/A null or floor breaks the declared rule")
        x = SkRow()
        x.cid, x.prob = cid, (int(r["M"]), int(r["N"]), int(r["K"]))
        x.meas, x.base_us = number(r, "meas_pct"), float(r["base_us"])
        if x.meas <= -100 or number(r, "min_pct") <= -100:
            raise Refused(f"{cid}: a delta at or below -100%")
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


def score_inputs():
    """The scorer's inputs, validated before any lookup is built (codex-review-3 R52): the
    pinned held-out freeze record, its predictions (digest, sidecar, schema, unique mids, the
    frozen row count and panels), the pinned graph-mag and phase-1 predictions, and every
    joined row's arch, problem, shape and labels against graph/measurements.csv and the
    comparators.  graph-mag support must be exactly the evaluation panels; phase 1 must cover
    every row.  Returns (rows, graph-mag by mid, phase 1 by mid)."""
    pinned(HELD_EDIT, HELD_EDIT_SHA, os.path.relpath(HELD_EDIT, PT))
    pinned(GM_PRED, GM_PRED_SHA, os.path.relpath(GM_PRED, PT))
    pinned(P1_PRED, P1_PRED_SHA, os.path.relpath(P1_PRED, PT))
    rec = json.load(open(HELD_EDIT))
    dg = rec["predictions"]["sha256"]
    side = open(PRED + ".sha256").read() if os.path.isfile(PRED + ".sha256") else ""
    if not os.path.isfile(PRED) or sha256(PRED) != dg or \
            side != f"{dg}  {os.path.basename(PRED)}\n":
        raise Refused("held-out predictions do not match their frozen digest")
    rows = table(PRED, PRED_COLS, os.path.relpath(PRED, PT))
    tables = {"pred": rows, "graph_mag": table(GM_PRED), "phase1": table(P1_PRED),
              "meas": table(MEAS)}
    for name, rs in tables.items():
        if not rs or "mid" not in rs[0] or len({r["mid"] for r in rs}) != len(rs):
            raise Refused(f"{name}: mids are not unique")
    if len(rows) != rec["predictions"]["rows"] or \
            dict(collections.Counter(r["panel"] for r in rows)) != rec["predictions"]["panels"]:
        raise Refused("held-out predictions are not the frozen rows and panels")
    meas, gm, p1 = ({r["mid"]: r for r in tables[n]} for n in ("meas", "graph_mag", "phase1"))
    try:
        for r in rows:
            join_row(r, meas.get(r["mid"]), gm.get(r["mid"]), p1.get(r["mid"]))
    except KeyError as ex:
        raise Refused(f"a joined table lacks column {ex}")
    return rows, gm, p1


def join_row(r, x, g, q):
    """One held-out row against its measurement (x), graph-mag row (g) and phase-1 row (q):
    the same arch, problem (shape), family, kind and labels in every table."""
    own = (r["family"], r["kind"], r["meas_pct"], r["noise_pct"])
    if x is None or (r["arch"], r["problem"], r["meas_pct"], r["noise_pct"]) != (
            x["arch"], "|".join(x[f] for f in ("arch", "M", "N", "K", "batch")),
            x["meas_pct"], x["noise_pct"]):
        raise Refused(f"{r['mid']}: arch, problem or label is not the measurement's")
    if q is None or (q["family"], q["kind"], q["meas_pct"], q["noise_pct"]) != own or \
            tuple(q[f] for f in ("case", "edit_id", "shape", "N", "dtype")) != \
            tuple(x[f] for f in ("case", "edit_id", "shape", "N", "dtype")):
        raise Refused(f"{r['mid']}: phase-1 row is not the same measurement")
    if (g is not None) != r["panel"].startswith("eval_") or g is not None and (
            g["problem"], g["family"], g["kind"], g["meas_pct"], g["noise_pct"]) != (
            r["problem"], *own):
        raise Refused(f"{r['mid']}: graph-mag row is not the same measurement, or graph-mag "
                      "support is not exactly the evaluation panels")


def cmd_score(a):
    rows, gm, p1 = score_inputs()
    side = sha256(PRED)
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
        print(f"   rows    : zero {al['rows']['zero']:.4f}  ID-anchored "
              f"{al['rows']['sk_anchored']:.4f}"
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
