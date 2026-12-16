#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_split.py design [--out data/graph_mag_split_set_gfx1201.csv]
       graph_mag_split.py probe  [--raw DIR] [--out data/graph_mag_split_probe_gfx1201.csv]
       graph_mag_split.py freeze [--out graph/edits/graph-mag-split-frozen.json]
       graph_mag_split.py cells  [--raw DIR] [--out data/graph_mag_split_cells_gfx1201.csv]
       graph_mag_split.py score  [--out graph/eval/graph-mag-split-score.json]

Session graph-mag, deliverable 4: the option-B reduction-tier blind spot (notes/graph-mag.md
section 5; protocol fixed there before any timing).  Option B = add_node(USO,mode=1) plus
add_node(SummationSplit,g=G,GSUC=0,GA=2), realised as a RUNTIME split-K (GemmTuning splitK) on
each problem's own incumbent, on a predeclared set of problems disjoint from every recorded
problem.  Measured by bench/gfx1201/graph_mag_split.sh.  Every step fails closed.

design  the split set (problems, workspace per G, the L2 crossing) with the disjointness check.
probe   parse the --phase probe files (pin, kernels and launch words per arm, CPU verification).
freeze  BEFORE timing: the graph's price of every arm (E0 = graph-v2 as is; E1 = the
        reduction-tier edit) under the phase-1 calibration and with the ID triple, plus the
        predeclared cliff hypotheses.
cells   AFTER timing: per-cell deltas, null floors and retention from the raw slots.
score   frozen prices against zero on the measured cells; the cliff test.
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402

PT = gc.PT
RAW = os.path.expanduser("~/pt-data/graph-mag/split")
SET = os.path.join(PT, "data", "graph_mag_split_set_gfx1201.csv")
PROBE_CSV = os.path.join(PT, "data", "graph_mag_split_probe_gfx1201.csv")
CELLS_CSV = os.path.join(PT, "data", "graph_mag_split_cells_gfx1201.csv")
FROZEN = os.path.join(PT, "graph", "edits", "graph-mag-split-frozen.json")
SCORE = os.path.join(PT, "graph", "eval", "graph-mag-split-score.json")
DRIVER_TAG = "graph_mag_split.sh/1"
ARMS = ("uso1", "s2", "s4", "s8")             # priced against base
GS = (2, 4, 8)
ACC_BPE = 4                                   # fp32 partials (MultipleBuffer)
L2_BYTES = 8 * 2 ** 20                        # gfx1201 L2 (graph-v2 arch table l2_mb = 8)
# Predeclared problems (M = output rows, N = tokens, K), f16 TN, gfx1201.  Chosen so that the
# split workspace G*M*N*4 B first exceeds the L2 at a different G per problem (none, 8, 4, 4, 4,
# 2), with one K doubling at fixed M, N (4608) and one N halving at fixed M, K (6144).
PROBLEMS = [(1792, 128, 12800), (3072, 128, 15360), (4608, 128, 9216), (4608, 128, 18432),
            (6144, 128, 10752), (9216, 128, 12800), (6144, 64, 10752)]


class Refused(Exception):
    pass


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def git_head():
    return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=PT,
                          check=True).stdout.strip()


def cid(p):
    return f"sp-f16-{p[0]}x{p[1]}x{p[2]}"


def workspace(M, N, g):
    return g * M * N * ACC_BPE


def tier_onset(M, N):
    """First G in GS whose workspace exceeds the L2, or 0 (none)."""
    return next((g for g in GS if workspace(M, N, g) > L2_BYTES), 0)


# ---------------------------------------------------------------------------
# design
# ---------------------------------------------------------------------------
def reserved():
    """Every problem and weight pair this set must avoid: the pinned project tree
    (graph_mag_design.used_problems, both axis orders), the ID set, and the problems the
    independent peer measured (its archived BIND lines)."""
    import graph_mag_design as gd
    probs, weights, _, _, msha, nfiles = gd.used_problems()
    for r in csv.DictReader(open(os.path.join(PT, "data", "graph_mag_idset_gfx1201.csv"))):
        M, N, K = int(r["M"]), int(r["N"]), int(r["K"])
        probs |= {(M, N, K), (N, M, K)}
        weights |= {(M, K), (N, K)}
    peer = set()
    for f in ("measure.txt", "service.txt", "gate.txt"):
        txt = subprocess.run(["git", "show", f"origin/pt/codex-graph-2:polymorphic-tensile/graph/"
                              f"codex-2/{f}"], capture_output=True, text=True,
                             cwd=os.path.dirname(PT)).stdout
        for line in txt.splitlines():
            w = line.split()
            if w and w[0] == "BIND":
                peer.add((int(w[3]), int(w[4]), int(w[5])))
    for (M, N, K) in peer:
        probs |= {(M, N, K), (N, M, K)}
        weights |= {(M, K), (N, K)}
    return probs, weights, msha, nfiles, sorted(peer)


def cmd_design(a):
    probs, weights, msha, nfiles, peer = reserved()
    if not peer:
        raise Refused("the peer's measured problems could not be read (fetch origin first)")
    rows = []
    for (M, N, K) in PROBLEMS:
        if (M, N, K) in probs or (M, K) in weights:
            raise Refused(f"{M}x{N}x{K} collides with a recorded problem or weight")
        r = {"cell_id": cid((M, N, K)), "M": M, "N": N, "K": K, "dtype": "f16", "layout": "TN"}
        for g in GS:
            r[f"ws_g{g}_mib"] = round(workspace(M, N, g) / 2 ** 20, 3)
        r["l2_onset_g"] = tier_onset(M, N)
        rows.append(r)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {a.out}: {len(rows)} problems, disjoint from {len(probs)} problems / "
          f"{len(weights)} weights ({nfiles} pinned csv files, manifest {msha[:12]}; ID set; "
          f"peer {peer})")
    for r in rows:
        print("  ", r)
    return 0


# ---------------------------------------------------------------------------
# probe (configuration only)
# ---------------------------------------------------------------------------
HDR = re.compile(r"^# cell=(\S+) M=(\d+) N=(\d+) K=(\d+) phase=(probe|time) rep=(\d+) slots=12 "
                 r"driver=(\S+) ts=(\S+)$")
PROV = re.compile(r"^PROV bench=([0-9a-f]{16}) hipblaslt=([0-9a-f]{16}) tlhost=([0-9a-f]{16}) "
                  r"devlib=([0-9a-f]{16})$")
BUSY_OK = re.compile(r"^BUSY none waited_s=(\d+)$")
TRIPLE = re.compile(r"^StaggerUMapping: (\d+), StaggerU: (\d+), StaggerUStrideShift: (\d+)$")
WGM = re.compile(r"^WGM: (-?\d+),")
OCC = re.compile(r"^OCCUPANCY: (\d+)$")
KERN = re.compile(r"^Kernel (\S+)$")
GEOM = re.compile(r"^ l\((\d+), (\d+), (\d+)\) x g\((\d+), (\d+), (\d+)\) = \((\d+), (\d+), (\d+)\)$")
WORD = re.compile(r"^\[(\d+)\.\.(\d+)\] (\w+): ((?:[0-9a-f]{2} )+)\((\S+)\)$")
SOLIDX = re.compile(r"^    --Solution index: (\d+)$")
KNAME = re.compile(r"^    --kernel name:\s+(\S+?)(?:; (\S+))?$")
MT = re.compile(r"_MT(\d+)x(\d+)x(\d+)_")
PGR = re.compile(r"_PGR(\d+)_")
LEAK = re.compile(r"^Warning: Resource leak detected by SharedSignalPool, \d+ Signals leaked\.$")
PROBE_ARMS = ("base", "uso1", "s2", "s4", "s8")


def arm_g(arm):
    return int(arm[1:]) if arm.startswith("s") else 1


def blocks(lines):
    """Whole-file grammar: header, BUSY, PROV, then '== TAG [name]' blocks each ending in exactly
    one 'RC n' line; outside blocks only 'PIN idx=n', 'DONE' and the final 'EXIT 0' may appear.
    Returns [(tag, name, block lines without the RC line, rc)]."""
    out, cur = [], None
    for i, line in enumerate(lines[3:], start=3):
        if cur is not None:
            if line.startswith("RC "):
                out.append((cur[0], cur[1], cur[2], line))
                cur = None
            elif line.startswith("== "):
                raise Refused(f"line {i + 1}: block {cur[0]} {cur[1]} has no RC line")
            else:
                cur[2].append(line)
            continue
        if line.startswith("== "):
            w = line.split()
            if len(w) not in (2, 3):
                raise Refused(f"line {i + 1}: malformed block marker {line!r}")
            cur = (w[1], w[2] if len(w) == 3 else "", [])
        elif not (re.match(r"^PIN idx=\d+$", line) or line in ("DONE", "EXIT 0")):
            raise Refused(f"line {i + 1}: unexpected line outside a block {line[:60]!r}")
    if cur is not None:
        raise Refused("file ends inside a block")
    for tag, name, _, rc in out:
        if rc != "RC 0":
            raise Refused(f"{tag} {name}: {rc}")
    return out


def split_blocks(lines, tag):
    """{name: lines} of the '== TAG name' blocks (exit 0 each, names unique)."""
    out = {}
    for t, name, bl, _ in blocks(lines):
        if t == tag:
            if name in out:
                raise Refused(f"duplicate block {tag} {name}")
            out[name] = bl
    return out


def result_row(block, want):
    """The single result row of one hipblaslt-bench call: {column: value}; must be the problem."""
    hdr = [x for x in block if x.startswith("[0]:")]
    dat = [x for x in block if x.startswith("    T,N,")]
    if len(hdr) != 1 or len(dat) != 1:
        raise Refused(f"{len(hdr)} result headers / {len(dat)} rows (need exactly one)")
    h = hdr[0].split(":", 1)[1].split(",")
    d = dat[0].strip().split(",")
    if len(h) != len(d) or len(set(h)) != len(h):
        raise Refused("result header and row do not align")
    r = dict(zip(h, d))
    if (r["transA"], r["transB"], r["batch_count"], r["m"], r["n"], r["k"], r["a_type"],
            r["d_type"], r["compute_type"]) != ("T", "N", "1", str(want["M"]), str(want["N"]),
                                                 str(want["K"]), "f16_r", "f16_r", "f32_r"):
        raise Refused("result row is not the predeclared problem")
    idx = [SOLIDX.match(x) for x in block if SOLIDX.match(x)]
    kn = [KNAME.match(x) for x in block if KNAME.match(x)]
    if len(idx) != 1 or len(kn) != 1:
        raise Refused("solution listing missing or repeated")
    r["_index"], r["_kernel"], r["_post"] = int(idx[0][1]), kn[0][1], kn[0][2] or ""
    return r


def parse_dump(block, arm, want, pin_kernel):
    """TENSILE_DB=0x8040 launch dump of one arm: the GEMM launch (and the PostGSU launch for a
    split arm); every word line's bytes must decode to its printed value."""
    kern, cur, g = [], None, arm_g(arm)
    meta = {}
    for line in block:
        for rx, key in ((TRIPLE, "triple"), (OCC, "occ"), (WGM, "wgm")):
            m = rx.match(line)
            if m:
                if key in meta and meta[key] != m.groups():
                    raise Refused(f"{arm}: two different {key} lines")
                meta[key] = m.groups()
        m = KERN.match(line)
        if m:
            cur = {"name": m[1], "words": {}, "geom": None}
            kern.append(cur)
            continue
        if cur is None:
            continue
        m = GEOM.match(line)
        if m:
            v = [int(x) for x in m.groups()]
            if [v[0] * v[3], v[1] * v[4], v[2] * v[5]] != v[6:]:
                raise Refused(f"{arm}: launch geometry does not multiply out")
            cur["geom"] = v
            continue
        m = WORD.match(line)
        if m:
            lo, hi, name, bts, dec = int(m[1]), int(m[2]), m[3], m[4].split(), m[5]
            if hi - lo + 1 != len(bts) or name in cur["words"]:
                raise Refused(f"{arm}: malformed or repeated word {name}")
            val = int.from_bytes(bytes(int(b, 16) for b in bts), "little")
            raw = bytes(int(b, 16) for b in bts)
            if dec.startswith("0x"):
                ok = int(dec, 16) == val
            elif name in ("alpha", "beta"):
                import struct
                ok = len(raw) == 4 and abs(struct.unpack("<f", raw)[0] - float(dec)) <= \
                    1e-6 * max(1.0, abs(float(dec)))
            else:
                ok = re.fullmatch(r"-?\d+", dec) is not None and int(dec) == val
            if not ok:
                raise Refused(f"{arm}: {name} bytes do not decode to {dec}")
            cur["words"][name] = val
    gemm = [k for k in kern if k["name"].startswith("Cijk_Alik_Bljk")]
    post = [k for k in kern if "PostGSU" in k["name"]]
    if len(gemm) != 1 or gemm[0]["name"] != pin_kernel:
        raise Refused(f"{arm}: GEMM launch is not the pinned kernel")
    if len(kern) != (2 if g > 1 else 1) or len(post) != (1 if g > 1 else 0):
        raise Refused(f"{arm}: {len(kern)} launches, PostGSU {len(post)} (g={g})")
    w = gemm[0]["words"]
    if (w.get("size_0"), w.get("size_1"), w.get("size_2"), w.get("size_3")) != (
            want["M"], want["N"], 1, want["K"]):
        raise Refused(f"{arm}: GEMM sizes are not the problem")
    dk, ck = ("strideW_D1", "strideW_C1") if g > 1 else ("strideD1", "strideC1")
    if (w.get("strideA1"), w.get("strideB1"), w.get(dk), w.get(ck)) != (
            want["K"], want["K"], want["M"], want["M"]):
        raise Refused(f"{arm}: GEMM strides are not TN for the problem")
    if w["internalArgs"] & 0xFF != g:
        raise Refused(f"{arm}: GEMM split word {w['internalArgs'] & 0xFF} != {g}")
    if gemm[0]["geom"] is None or w.get("numWorkGroups") != gemm[0]["geom"][3]:
        raise Refused(f"{arm}: numWorkGroups and grid disagree")
    d = {"triple": tuple(int(x) for x in meta["triple"]), "occ": int(meta["occ"][0]),
         "wgm": int(meta["wgm"][0]), "iarg": w["internalArgs"], "grid": gemm[0]["geom"][3],
         "post": "", "post_grid": 0}
    if g > 1:
        p = post[0]
        pw = p["words"]
        if p["name"] != f"Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU{g}_VW4":
            raise Refused(f"{arm}: PostGSU kernel {p['name']}")
        if (pw.get("gsu"), pw.get("size_0"), pw.get("size_1"), pw.get("size_2"),
                pw.get("strideW1"), pw.get("strideW2"), pw.get("strideD1")) != (
                g, want["M"], want["N"], 1, want["M"], want["M"] * want["N"], want["M"]):
            raise Refused(f"{arm}: PostGSU words are not g / the problem")
        d["post"], d["post_grid"] = p["name"], p["geom"][3]
    return d


def check_frame(lines, want, phase, rep):
    m = HDR.match(lines[0]) if lines else None
    if not m:
        raise Refused(f"not a {DRIVER_TAG} header")
    if (m[1], int(m[2]), int(m[3]), int(m[4]), m[5], int(m[6]), m[7]) != (
            want["cell_id"], want["M"], want["N"], want["K"], phase, rep, DRIVER_TAG):
        raise Refused("header differs from the predeclared cell / invocation")
    if len(lines) < 5 or not BUSY_OK.match(lines[1]) or not PROV.match(lines[2]):
        raise Refused("BUSY none / PROV lines missing")
    if lines[-2:] != ["DONE", "EXIT 0"]:
        raise Refused(f"frame end {lines[-2:]}")
    return lines[2]


def set_rows():
    rows = list(csv.DictReader(open(SET)))
    out = {}
    for r in rows:
        r = dict(r, M=int(r["M"]), N=int(r["N"]), K=int(r["K"]))
        if r["cell_id"] in out or r["cell_id"] != cid((r["M"], r["N"], r["K"])):
            raise Refused(f"set row {r['cell_id']} malformed or duplicate")
        out[r["cell_id"]] = r
    if [(r["M"], r["N"], r["K"]) for r in out.values()] != PROBLEMS:
        raise Refused("the set file is not the predeclared problem list")
    return out


def parse_probe(path, want):
    lines = open(path).read().splitlines()
    prov = check_frame(lines, want, "probe", 0)
    bl = blocks(lines)
    tags = [(t, n) for t, n, _, _ in bl]
    want_tags = [("HEUR", "")] + [("ARGS", a) for a in PROBE_ARMS] + [("VERIFY", a)
                                                                      for a in PROBE_ARMS]
    if tags != want_tags:
        raise Refused(f"blocks {tags} != {want_tags}")
    hb = bl[0][2]
    if [x for x in lines if not x.startswith(("== ", "RC "))].count(lines[-1]) != 1:
        raise Refused("EXIT line repeated")
    hr = result_row(hb, want)
    pins = [x for x in lines if x.startswith("PIN idx=")]
    if pins != [f"PIN idx={hr['_index']}"]:
        raise Refused("PIN line is not the heuristic top-1")
    args = split_blocks(lines, "ARGS")
    ver = split_blocks(lines, "VERIFY")
    if list(args) != list(PROBE_ARMS) or list(ver) != list(PROBE_ARMS):
        raise Refused(f"arms {list(args)} / {list(ver)}")
    d = {"cell_id": want["cell_id"], "prov": prov, "pin": hr["_index"], "kernel": hr["_kernel"]}
    mt, pg = MT.search(d["kernel"]), PGR.search(d["kernel"])
    if not mt:
        raise Refused("no MT token")
    d["MT0"], d["MT1"], d["DU"] = (int(x) for x in mt.groups())
    d["PGR"] = int(pg[1]) if pg else ""
    for arm in PROBE_ARMS:
        r = result_row(args[arm], want)
        if (r["_index"], r["_kernel"]) != (d["pin"], d["kernel"]):
            raise Refused(f"{arm}: launched solution is not the pin")
        want_post = (f"Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU{arm_g(arm)}_VW4"
                     if arm.startswith("s") else "")
        if r["_post"] != want_post:
            raise Refused(f"{arm}: listed reduction kernel {r['_post']!r}")
        sk = r.get("splitK", "0")
        if int(sk) != (arm_g(arm) if arm.startswith("s") else 0):
            raise Refused(f"{arm}: splitK column {sk}")
        dd = parse_dump(args[arm], arm, want, d["kernel"])
        v = result_row(ver[arm], want)
        if (v["_index"], v["_kernel"]) != (d["pin"], d["kernel"]):
            raise Refused(f"{arm}: verified solution is not the pin")
        ne = float(v["norm_error"])
        if not (math.isfinite(ne) and 0 <= ne):
            raise Refused(f"{arm}: norm_error {ne}")
        d[f"{arm}_triple"] = "/".join(map(str, dd["triple"]))
        d[f"{arm}_iarg"] = dd["iarg"]
        d[f"{arm}_grid"] = dd["grid"]
        d[f"{arm}_post"] = dd["post"]
        d[f"{arm}_post_grid"] = dd["post_grid"]
        d[f"{arm}_norm_error"] = ne
        if arm == "base":
            d["map"], d["su"], d["shift"] = dd["triple"]
            d["wgm"], d["occupancy"] = dd["wgm"], dd["occ"]
        elif dd["triple"] != (0, 0, 0):
            raise Refused(f"{arm}: USO=1 did not clear the stagger triple")
        if arm != "base" and (dd["wgm"], dd["occ"]) != (d["wgm"], d["occupancy"]):
            raise Refused(f"{arm}: WGM/occupancy differ from base")
    if d["base_grid"] * 8 != d["s8_grid"] or d["base_grid"] * 2 != d["s2_grid"]:
        raise Refused("split grid is not g x the base grid")
    return d


PROBE_COLS = ["cell_id", "complete", "why", "prov", "pin", "kernel", "MT0", "MT1", "DU", "PGR",
              "map", "su", "shift", "wgm", "occupancy"] + [
    f"{a}_{f}" for a in PROBE_ARMS for f in ("triple", "iarg", "grid", "post", "post_grid",
                                             "norm_error")]


def cmd_probe(a):
    cells = set_rows()
    out = []
    for c, want in cells.items():
        row = {"cell_id": c}
        try:
            path = os.path.join(a.raw, f"probe_{c}.txt")
            if not os.path.exists(path):
                raise Refused("no probe file")
            row.update(parse_probe(path, want))
            row["complete"], row["why"] = 1, ""
        except Refused as ex:
            row["complete"], row["why"] = 0, str(ex)
        out.append(row)
    provs = {r["prov"] for r in out if r.get("prov")}
    if len(provs) > 1:
        raise Refused(f"probe files ran against {len(provs)} builds")
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=PROBE_COLS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print(f"wrote {a.out}: {sum(r['complete'] for r in out)}/{len(out)} complete")
    for r in out:
        print("  ", r["cell_id"], "OK" if r["complete"] else "REFUSED " + r["why"],
              {k: r.get(k) for k in ("pin", "MT0", "MT1", "DU", "su", "shift", "map", "wgm",
                                     "occupancy", "base_grid", "s8_grid")})
    return 0


# ---------------------------------------------------------------------------
# freeze (before timing)
# ---------------------------------------------------------------------------
EDITS = {"uso1": "add_node(USO,mode=1)"} | {
    f"s{g}": f"add_node(USO,mode=1);add_node(SummationSplit,g={g},GSUC=0,GA=2)" for g in GS}
ID_CONST = os.path.join(PT, "graph", "graph-mag-constants.json")
ID_CONST_SHA = "bc4df1a6c453af09"


def load_probe(path=PROBE_CSV):
    out = {}
    for r in csv.DictReader(open(path)):
        if r["complete"] != "1":
            raise Refused(f"{r['cell_id']}: probe incomplete ({r['why']})")
        out[r["cell_id"]] = r
    return out


def graph_cell(sr, pr):
    c = {"arch": "gfx1201", "dtype": "f16", "transA": "T", "transB": "N", "layoutA": "natural",
         "M": int(sr["M"]), "N": int(sr["N"]), "K": int(sr["K"]), "batch": 1,
         "MT0": int(pr["MT0"]), "MT1": int(pr["MT1"]), "DU": int(pr["DU"]), "SU": int(pr["su"]),
         "shift": int(pr["shift"]), "mapping": int(pr["map"]), "WGM": int(pr["wgm"]),
         "bpe_d": 2}
    if pr.get("PGR") not in (None, ""):
        c["PGR"] = int(pr["PGR"])
    return c


def constants():
    """(phase-1 calibration, phase-1 calibration with the ID triple of section 2.3)."""
    if not sha256(ID_CONST).startswith(ID_CONST_SHA):
        raise Refused("graph/graph-mag-constants.json is not the committed ID fit")
    k_cal = gc.load_constants(gc.CONSTANTS_PATH)
    tri = json.load(open(ID_CONST))["windows"]["primary"]["constants"]
    return {"phase1_calibrated": k_cal, "id_triple": dict(k_cal, **tri)}


def terms(cell, k, base_us, model):
    """Mechanism log-time terms of a cell under model E0 (graph-v2 as is) or E1 (the
    reduction-tier edit: REDUCTION_TRAFFIC is 0 while the split workspace g*M*N*4*batch fits
    in the L2; DRAM-priced as before once it does not)."""
    t, st_ = gc.log_cost(cell, k, base_us)
    if model == "E1" and st_["g"] > 1:
        ws = st_["g"] * int(cell["M"]) * int(cell["N"]) * ACC_BPE * int(cell.get("batch", 1))
        if ws <= L2_BYTES:
            t = dict(t, REDUCTION_TRAFFIC=0.0)
    return t, st_


def price(base, ed, k, base_us, model):
    tb, _ = terms(base, k, base_us, model)
    te, st_ = terms(ed, k, base_us, model)
    return sum(te.values()) - sum(tb.values()), {m: te[m] - tb.get(m, 0.0) for m in te
                                                 if abs(te[m] - tb.get(m, 0.0)) > 1e-12}, st_


def edited_pair(sr, pr, arm):
    base, _, _ = gc.apply_edit(graph_cell(sr, pr), [])
    ed, _, _ = gc.apply_edit(base, gc.parse_edit(EDITS[arm]))
    return base, ed


def cmd_freeze(a):
    if os.path.isdir(RAW) and any(n.startswith("time_") for n in os.listdir(RAW)):
        raise Refused("timing files already exist: the freeze must come first")
    cells, probe = set_rows(), load_probe()
    ks = constants()
    rec = {"schema": "polymorphic-tensile/graph-mag-split-frozen/1", "session": "graph-mag",
           "model_commit_parent": git_head(),
           "inputs": {n: {"path": os.path.relpath(p, PT), "sha256": sha256(p)} for n, p in (
               ("split_set", SET), ("probe", PROBE_CSV), ("constants_v2", gc.CONSTANTS_PATH),
               ("id_constants", ID_CONST),
               ("graph_core", os.path.join(HERE, "graph_core.py")),
               ("graph_mag_split", os.path.abspath(__file__)))},
           "edits": EDITS,
           "models": {"E0": "graph-v2 as is (REDUCTION_TRAFFIC = 2*g*M*N*4 B at DRAM bandwidth)",
                      "E1": "reduction-tier edit [H]: REDUCTION_TRAFFIC = 0 while the split "
                            "workspace g*M*N*4*batch <= L2 (8 MiB on gfx1201), DRAM-priced "
                            "beyond (graph/edits/graph-mag-split-tier.json)"},
           "anchored_rule": "the anchored price is price(base, edited, k, base_us=T_base) with "
                            "T_base = the measured base-arm mean (graph_mag_split.py score), "
                            "this code and these constants; frozen here as a function",
           "hypotheses": {
               "H-tier": "the largest per-doubling log increment of T(sG) over T(sG/2) "
                         "(s1 = uso1) is at l2_onset_g; with no onset (1792x128) no doubling "
                         "adds more than 10%",
               "H-g8": "the largest per-doubling increment is at G = 8 for every problem "
                       "(the phase-1 rows' g=4 -> 8 step is a property of g)",
               "K-scaling": "4608x128 at K = 18432 vs 9216: the cliff increment in us is equal "
                            "under H-tier (a workspace cost) and doubles under a main-loop cost",
               "N-halving": "6144x64 vs 6144x128: H-tier moves the onset from 4 to 8; H-g8 "
                            "keeps 8"},
           "cells": []}
    for c, sr in cells.items():
        pr = probe[c]
        one = {"cell_id": c, "M": sr["M"], "N": sr["N"], "K": sr["K"], "pin": int(pr["pin"]),
               "l2_onset_g": int(sr["l2_onset_g"]), "arms": {}}
        for arm in ("uso1",) + tuple(f"s{g}" for g in GS):
            base, ed = edited_pair(sr, pr, arm)
            one["arms"][arm] = {"edit": EDITS[arm], "structure_pct": {}, "terms": {}}
            for kn, k in ks.items():
                for model in ("E0", "E1"):
                    dl, tm, st_ = price(base, ed, k, None, model)
                    one["arms"][arm]["structure_pct"][f"{kn}/{model}"] = round(
                        100 * math.expm1(dl), 6)
                    one["arms"][arm]["terms"][f"{kn}/{model}"] = {m: round(v, 6)
                                                                  for m, v in tm.items()}
            one["arms"][arm]["t_est_us"] = round(gc.mechanism_state(base, ks["phase1_calibrated"])
                                                 ["regime"]["t_est_us"], 3)
        rec["cells"].append(one)
    with open(a.out, "w") as fh:
        json.dump(rec, fh, indent=1)
        fh.write("\n")
    print(f"wrote {a.out} sha256 {sha256(a.out)}")
    for one in rec["cells"]:
        print(f"  {one['cell_id']:24s} onset {one['l2_onset_g']} " + "  ".join(
            f"{arm} {v['structure_pct']['id_triple/E0']:+.1f}/{v['structure_pct']['id_triple/E1']:+.1f}"
            for arm, v in one["arms"].items()))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("design")
    p.add_argument("--out", default=SET)
    p = sub.add_parser("probe")
    p.add_argument("--raw", default=RAW)
    p.add_argument("--out", default=PROBE_CSV)
    p = sub.add_parser("freeze")
    p.add_argument("--out", default=FROZEN)
    a = ap.parse_args()
    try:
        return {"design": cmd_design, "probe": cmd_probe, "freeze": cmd_freeze}[a.cmd](a)
    except Refused as ex:
        print("REFUSED:", ex, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
