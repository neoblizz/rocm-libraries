#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_split.py design [--out data/graph_mag_split_set_gfx1201.csv]
       graph_mag_split.py probe  [--raw DIR] [--out data/graph_mag_split_probe_gfx1201.csv]
       graph_mag_split.py freeze [--out graph/edits/graph-mag-split-frozen.json]
       graph_mag_split.py cells  [--raw DIR] [--out data/graph_mag_split_cells_gfx1201.csv]
                                 [--stat mean|median]   (median: amendment S1 sensitivity)
                                 [--s2]   (amendment S2 sensitivity: one crashed repeat)
       graph_mag_split.py score  [--out graph/eval/graph-mag-split-score.json]
       graph_mag_split.py fit    [--out graph/graph-mag-split-constants.json]
       graph_mag_split.py heldout-freeze  [--out graph/eval/graph-mag-split-heldout.csv]
       graph_mag_split.py heldout-score   [--out graph/eval/graph-mag-split-heldout-score.json]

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
fit     5.6: split_wg_cost, launch_us, reduce_eff on the split cells only (model chosen by the
        score, not the fit), LOPO over problems, local/nominal identification.
heldout-freeze  the 12 option_b evaluation rows priced with the fitted split constants (frozen
        and committed before heldout-score).
heldout-score   those frozen prices against zero, phase 1's LOCO and the section-2 prices.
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
            if len(w) not in (2, 3, 4) or (len(w) == 4 and w[1] != "SLOT"):
                raise Refused(f"line {i + 1}: malformed block marker {line!r}")
            cur = (w[1], w[2] if len(w) >= 3 else "", [])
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


# ---------------------------------------------------------------------------
# cells (after timing)
# ---------------------------------------------------------------------------
REPS = (0, 1, 2, 3)
SLOT_ARMS = ("base", "uso1", "s2", "s4", "s8", "s8", "s4", "s2", "uso1", "base", "nA", "nB")
NULL_MAX = 3.0                   # %: per-problem |median null| retention bound (5.4)
CV_FLAG = 0.20
FROZEN_SHA = "597b71776385ec200b7317c69b1ece49571324523664e198c895c62f92552910"
BAD = re.compile(r"error|fail|exception|abort|invalid|not supported", re.I)


def parse_time(path, want, rep, pr):
    """One repeat of one problem: the exact frame (header, BUSY none, PROV = the probe's, PIN =
    the probe's pin, 12 SLOT blocks in the predeclared order each exiting 0 with one result row
    of the problem on the pinned index/kernel and the arm's split, DONE, EXIT 0)."""
    lines = open(path).read().splitlines()
    prov = check_frame(lines, want, "time", rep)
    if prov != pr["prov"]:
        raise Refused("PROV differs from the probe")
    pins = [x for x in lines if x.startswith("PIN idx=")]
    if pins != [f"PIN idx={pr['pin']}"] or lines[3] != pins[0]:
        raise Refused("PIN line is not the probe's pin")
    bl = blocks(lines)
    if [(t, n) for t, n, _, _ in bl] != [("SLOT", f"{i}") for i in range(len(SLOT_ARMS))]:
        raise Refused("slot blocks are not 0..11")
    marks = [x for x in lines if x.startswith("== SLOT ")]
    if marks != [f"== SLOT {i} {a}" for i, a in enumerate(SLOT_ARMS)]:
        raise Refused("slot order is not the predeclared mirrored order")
    out = []
    for (t, n, b, _), arm in zip(bl, SLOT_ARMS):
        bad = [x for x in b if BAD.search(x) and not LEAK.match(x)]
        if bad:
            raise Refused(f"slot {n}: {bad[0][:60]!r}")
        r = result_row(b, want)
        a = "base" if arm in ("nA", "nB") else arm
        g = arm_g(a)
        if (r["_index"], r["_kernel"]) != (int(pr["pin"]), pr["kernel"]):
            raise Refused(f"slot {n}: not the pinned solution")
        if r["_post"] != (pr[f"{a}_post"] or ""):
            raise Refused(f"slot {n}: reduction kernel {r['_post']!r}")
        if int(r.get("splitK", "0")) != (g if a.startswith("s") else 0):
            raise Refused(f"slot {n}: splitK column {r.get('splitK')}")
        try:
            mean, med, mn, cv = (float(r[c]) for c in ("mean_us", "us", "min_us", "cv"))
        except (KeyError, ValueError):
            raise Refused(f"slot {n}: adaptive timing columns missing")
        if not all(math.isfinite(v) and v > 0 for v in (mean, med, mn)) or not (
                math.isfinite(cv) and cv >= 0) or mn > mean * 1.0001:
            raise Refused(f"slot {n}: impossible timing {mean} {med} {mn} {cv}")
        if r.get("status") not in ("converged", "stable", "noisy"):
            raise Refused(f"slot {n}: status {r.get('status')!r}")
        out.append({"arm": arm, "mean_us": mean, "median_us": med, "min_us": mn, "cv": cv,
                    "status": r["status"]})
    return out


def rep_deltas(slots, stat="mean"):
    t = collections.defaultdict(list)
    for x in slots:
        t[x["arm"]].append(x[f"{stat}_us"])
    T = {a: math.exp(st.mean(math.log(v) for v in vs)) for a, vs in t.items()}
    d = {a: 100 * (T[a] / T["base"] - 1) for a in ARMS}
    d["null"] = 100 * (T["nB"] / T["nA"] - 1)
    return d, T


def crashed_call(path):
    """Amendment S2: the repeat ended in a crashed call (its last call recorded RC n != 0 and
    the file ends EXIT n with the same n). Anything else is left to parse_time."""
    lines = open(path).read().splitlines()
    if len(lines) < 2:
        return False
    m1, m2 = re.match(r"^RC (\d+)$", lines[-2]), re.match(r"^EXIT (\d+)$", lines[-1])
    return bool(m1 and m2 and m1.group(1) == m2.group(1) and m1.group(1) != "0")


CELL_COLS = ["cell_id", "arm", "M", "N", "K", "G", "l2_onset_g", "retained", "why", "delta_pct",
             "floor_pct", "null_med_pct", "d_rep0", "d_rep1", "d_rep2", "d_rep3", "t_arm_us",
             "t_base_us", "max_cv", "noisy_slots", "prov"]


def cmd_cells(a):
    cells, probe = set_rows(), load_probe()
    out = []
    for c, want in cells.items():
        pr = probe[c]
        base_row = {"cell_id": c, "M": want["M"], "N": want["N"], "K": want["K"],
                    "l2_onset_g": want["l2_onset_g"]}
        try:
            reps, crashed = [], []
            for r in REPS:
                path = os.path.join(a.raw, f"time_{c}_rep{r}.txt")
                if not os.path.exists(path):
                    raise Refused(f"rep {r} missing")
                if a.s2 and crashed_call(path):
                    crashed.append(r)     # amendment S2: sensitivity only, never the primary
                    continue
                reps.append(parse_time(path, want, r, pr))
            if len(crashed) > 1:
                raise Refused(f"S2 allows one crashed repeat, found {crashed}")
            per = [rep_deltas(x, a.stat) for x in reps]
            nulls = [abs(d["null"]) for d, _ in per]
            null_med = st.median(nulls)
            why = [] if null_med <= NULL_MAX else [f"median |null| {null_med:.2f}% > {NULL_MAX}%"]
            note = f"S2: repeat {crashed[0]} crashed, 3 repeats" if crashed else ""
            tb = math.exp(st.mean(math.log(T["base"]) for _, T in per))
            for arm in ARMS:
                ds = [d[arm] for d, _ in per]
                lg = [math.log1p(x / 100) for x in ds]
                med = 100 * math.expm1(st.median(lg))
                mad = 100 * st.median(abs(x - st.median(lg)) for x in lg)
                cvs = [x["cv"] for rep in reps for x in rep if x["arm"] == arm]
                row = dict(base_row, arm=arm, G=arm_g(arm) if arm != "uso1" else 1,
                           retained=0 if why else 1, why="; ".join(why + ([note] if note
                                                                         else [])),
                           delta_pct=round(med, 4), null_med_pct=round(null_med, 4),
                           floor_pct=round(max(null_med, mad), 4),
                           t_arm_us=round(math.exp(st.mean(math.log(T[arm]) for _, T in per)), 3),
                           t_base_us=round(tb, 3), max_cv=round(max(cvs), 4),
                           noisy_slots=sum(v > CV_FLAG for v in cvs), prov=pr["prov"])
                for r_, x in zip([r for r in REPS if r not in crashed], ds):
                    row[f"d_rep{r_}"] = round(x, 4)
                out.append(row)
        except Refused as ex:
            for arm in ARMS:
                out.append(dict(base_row, arm=arm, G="", retained=0, why=str(ex)))
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CELL_COLS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    kept = [r for r in out if r["retained"]]
    print(f"wrote {a.out}: {len(kept)}/{len(out)} cells retained")
    for r in out:
        print(f"  {r['cell_id']:24s} {r['arm']:5s} " + (
            f"{r['delta_pct']:+8.2f}%  floor {r['floor_pct']:.2f}  null {r['null_med_pct']:.2f}"
            f"  reps {[r[f'd_rep{i}'] for i in REPS]}  base {r['t_base_us']} us  maxcv "
            f"{r['max_cv']}" if r.get("delta_pct") is not None and "delta_pct" in r else
            "REFUSED " + r["why"]))
    return 0


# ---------------------------------------------------------------------------
# score
# ---------------------------------------------------------------------------
def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


def spearman(p, m):
    from scipy.stats import spearmanr
    if len(p) < 5 or len(set(p)) < 2 or len(set(m)) < 2:
        return None
    return float(spearmanr(p, m).correlation)


def summary(pairs):
    p, m = [x[0] for x in pairs], [x[1] for x in pairs]
    return {"n": len(pairs), "med_abs_log": st.median(mlog(a, b) for a, b in pairs),
            "zero": st.median(mlog(0.0, b) for b in m), "spearman": spearman(p, m),
            "median_signed_log": st.median(math.log((100 + a) / (100 + b)) for a, b in pairs)}


def load_frozen():
    if sha256(FROZEN) != FROZEN_SHA:
        raise Refused("graph/edits/graph-mag-split-frozen.json is not the committed freeze")
    fz = json.load(open(FROZEN))
    for n, v in fz["inputs"].items():
        if n == "graph_mag_split":
            continue                    # this file grew the cells/score steps after the freeze
        if sha256(os.path.join(PT, v["path"])) != v["sha256"]:
            raise Refused(f"frozen input {n} changed since the freeze")
    return fz


def cmd_score(a):
    fz = load_frozen()
    cells, probe, ks = set_rows(), load_probe(), constants()
    meas = {}
    for r in csv.DictReader(open(a.cells)):
        if r["retained"] == "1":
            meas[(r["cell_id"], r["arm"])] = r
    arms_out = collections.defaultdict(list)
    detail = []
    for one in fz["cells"]:
        c = one["cell_id"]
        for arm, v in one["arms"].items():
            base, ed = edited_pair(cells[c], probe[c], arm)
            for kn, k in ks.items():
                for model in ("E0", "E1"):
                    key = f"{kn}/{model}"
                    dl, _, _ = price(base, ed, k, None, model)
                    if round(100 * math.expm1(dl), 6) != v["structure_pct"][key]:
                        raise Refused(f"{c} {arm} {key}: structure price no longer reproduces "
                                      f"the freeze (code or constants drifted)")
            if (c, arm) not in meas:
                continue
            r = meas[(c, arm)]
            m = float(r["delta_pct"])
            row = {"cell_id": c, "arm": arm, "meas_pct": m, "floor_pct": float(r["floor_pct"]),
                   "prices": {}}
            for kn, k in ks.items():
                for model in ("E0", "E1"):
                    key = f"{kn}/{model}"
                    ps = v["structure_pct"][key]
                    dl, _, _ = price(base, ed, k, float(r["t_base_us"]), model)
                    pa = 100 * math.expm1(dl)
                    row["prices"][f"structure/{key}"] = ps
                    row["prices"][f"anchored/{key}"] = pa
                    arms_out[f"structure/{key}"].append((ps, m, arm))
                    arms_out[f"anchored/{key}"].append((pa, m, arm))
            detail.append(row)
    res = {"frozen": {"path": os.path.relpath(FROZEN, PT), "sha256": FROZEN_SHA},
           "cells": {"path": os.path.relpath(a.cells, PT), "sha256": sha256(a.cells)},
           "arms": {}, "cliff": {}, "rows": detail}
    for k_, v in sorted(arms_out.items()):
        res["arms"][k_] = {"all": summary([(p, m) for p, m, _ in v]),
                           "split": summary([(p, m) for p, m, arm in v if arm != "uso1"]),
                           "by_arm": {g: summary([(p, m) for p, m, arm in v if arm == g])
                                      for g in ("uso1", "s2", "s4", "s8")}}
    # cliff hypotheses (5.5): per problem, the doubling with the largest log increment
    tm = collections.defaultdict(dict)
    for (c, arm), r in meas.items():
        tm[c][arm] = float(r["t_arm_us"])
    hits = collections.Counter()
    for one in fz["cells"]:
        c = one["cell_id"]
        if set(tm[c]) != {"uso1", "s2", "s4", "s8"}:
            continue
        seq = [("uso1", 1), ("s2", 2), ("s4", 4), ("s8", 8)]
        inc = {g: math.log(tm[c][a2] / tm[c][a1]) for (a1, _), (a2, g) in zip(seq, seq[1:])}
        us_inc = {g: tm[c][a2] - tm[c][a1] for (a1, _), (a2, g) in zip(seq, seq[1:])}
        top = max(inc, key=inc.get)
        onset = one["l2_onset_g"]
        tier_ok = (top == onset) if onset else (max(inc.values()) <= math.log(1.10))
        g8_ok = top == 8
        hits["H-tier"] += tier_ok
        hits["H-g8"] += g8_ok
        res["cliff"][c] = {"log_increment": {str(g): round(x, 5) for g, x in inc.items()},
                           "us_increment": {str(g): round(x, 3) for g, x in us_inc.items()},
                           "largest_at_G": top, "l2_onset_g": onset, "H-tier": tier_ok,
                           "H-g8": g8_ok}
    res["cliff_hits"] = dict(hits)
    res["cliff_problems"] = len(res["cliff"])
    kp = [cid(p) for p in PROBLEMS if p[0] == 4608]
    if all(k_ in res["cliff"] for k_ in kp):
        g0 = res["cliff"][kp[0]]["largest_at_G"]
        res["k_pair_us_ratio_at_cliff"] = round(
            res["cliff"][kp[1]]["us_increment"][str(g0)] / res["cliff"][kp[0]]["us_increment"][str(g0)], 4)
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    for k_, v in res["arms"].items():
        s_, sp = v["all"], v["split"]
        print(f"{k_:34s} all n={s_['n']} {s_['med_abs_log']:.4f} vs zero {s_['zero']:.4f} "
              f"rho {s_['spearman'] and round(s_['spearman'], 3)} | split n={sp['n']} "
              f"{sp['med_abs_log']:.4f} vs {sp['zero']:.4f}")
    for c, v in res["cliff"].items():
        print(f"  {c:24s} log inc {v['log_increment']} us inc {v['us_increment']} largest at "
              f"G={v['largest_at_G']} onset {v['l2_onset_g']} tier {v['H-tier']} g8 {v['H-g8']}")
    print("cliff hits", res["cliff_hits"], "of", res["cliff_problems"],
          "K-pair us ratio", res.get("k_pair_us_ratio_at_cliff"))
    print(f"wrote {a.out}")
    return 0


# ---------------------------------------------------------------------------
# fit (5.6): split constants on the split set only; then held-out option_b rows
# ---------------------------------------------------------------------------
SPLIT3 = ("split_wg_cost", "launch_us", "reduce_eff")
SPLIT_BOUNDS = {"split_wg_cost": (0.0, 2.0), "launch_us": (0.0, 200.0),   # phase 1 BOUNDS
                "reduce_eff": (0.0, 20.0)}       # x DRAM time; not trained in phase 1
TAU = 0.01                                       # phase 1's model error floor (residual scale)
CONST_OUT = os.path.join(PT, "graph", "graph-mag-split-constants.json")
HELDOUT = os.path.join(PT, "graph", "eval", "graph-mag-split-heldout.csv")
HELDOUT_EDIT = os.path.join(PT, "graph", "edits", "graph-mag-split-heldout-frozen.json")
HELDOUT_SCORE = os.path.join(PT, "graph", "eval", "graph-mag-split-heldout-score.json")


def split_rows(cells_csv):
    cells, probe = set_rows(), load_probe()
    out = []
    for r in csv.DictReader(open(cells_csv)):
        if r["retained"] != "1" or r["arm"] == "uso1":
            continue
        base, ed = edited_pair(cells[r["cell_id"]], probe[r["cell_id"]], r["arm"])
        out.append({"cid": r["cell_id"], "arm": r["arm"], "prob": r["cell_id"], "cb": base,
                    "ce": ed, "base_us": float(r["t_base_us"]),
                    "y": math.log1p(float(r["delta_pct"]) / 100),
                    "s": math.sqrt((float(r["floor_pct"]) / 100) ** 2 + TAU ** 2),
                    "meas": float(r["delta_pct"])})
    return out


def pred_x(x, k, model):
    tb, _ = terms(x["cb"], k, x["base_us"], model)
    te, _ = terms(x["ce"], k, x["base_us"], model)
    return sum(te.values()) - sum(tb.values())


def fit_split(rows, k0, model):
    import numpy as np
    from scipy.optimize import least_squares
    y = np.array([x["y"] for x in rows])
    sd = np.array([x["s"] for x in rows])

    def kk(v):
        return dict(k0, **dict(zip(SPLIT3, (float(t) for t in v))))

    def resid(v):
        k = kk(v)
        return (np.array([pred_x(x, k, model) for x in rows]) - y) / sd
    lo = [SPLIT_BOUNDS[n][0] for n in SPLIT3]
    hi = [SPLIT_BOUNDS[n][1] for n in SPLIT3]
    starts = ([min(max(k0[n], lo[i] + 1e-6), hi[i] - 1e-6) for i, n in enumerate(SPLIT3)],
              [0.1, 5.0, 1.0])
    best = None
    for x0 in starts:
        res = least_squares(resid, x0, bounds=(lo, hi), loss="soft_l1", f_scale=1.0,
                            max_nfev=400)
        if best is None or res.cost < best.cost:
            best = res
    k = kk(best.x)
    J = best.jac
    info = {}
    try:
        cov = np.linalg.pinv(J.T @ J)
        sdv = np.sqrt(np.maximum(np.diag(cov), 0))
        corr = cov / np.outer(sdv, sdv) if np.all(sdv > 0) else None
        for i, n in enumerate(SPLIT3):
            w = SPLIT_BOUNDS[n][1] - SPLIT_BOUNDS[n][0]
            partner = None
            if corr is not None:
                c = [(abs(corr[i, j]), SPLIT3[j]) for j in range(3) if j != i]
                partner = max(c)
            info[n] = {"value": k[n], "se_local_nominal": float(sdv[i]),
                       "se_over_width": float(sdv[i] / w),
                       "max_abs_corr": partner[0] if partner else None,
                       "corr_partner": partner[1] if partner else None,
                       "at_bound": "lower" if k[n] <= lo[i] + 1e-9 else
                                   "upper" if k[n] >= hi[i] - 1e-9 else ""}
    except np.linalg.LinAlgError:
        pass
    return k, float(best.cost), info


def choose_model(score_json):
    sc = json.load(open(score_json))["arms"]
    wins = [sc[f"anchored/{kn}/E1"]["split"]["med_abs_log"] <
            sc[f"anchored/{kn}/E0"]["split"]["med_abs_log"]
            for kn in ("phase1_calibrated", "id_triple")]
    return "E1" if all(wins) else "E0"


def cmd_fit(a):
    model = choose_model(a.score)
    k0 = constants()["id_triple"]
    rows = split_rows(a.cells)
    res = {"schema": "polymorphic-tensile/graph-mag-split-constants/1", "model": model,
           "model_rule": "E1 only if it beats E0 on the split cells, anchored, under both "
                         "constant sets (notes 5.5); decided from the score, not the fit",
           "others": "phase-1 calibration with the ID triple (graph/graph-mag-constants.json)",
           "cells": {"path": os.path.relpath(a.cells, PT), "sha256": sha256(a.cells)},
           "score": {"path": os.path.relpath(a.score, PT), "sha256": sha256(a.score)},
           "code_commit": git_head(), "bounds": SPLIT_BOUNDS, "fits": {}}
    for mdl in ("E0", "E1"):
        k, cost, info = fit_split(rows, k0, mdl)
        pin = [pred_x(x, k, mdl) for x in rows]
        lopo = {}
        for prob in sorted({x["prob"] for x in rows}):
            kt, _, _ = fit_split([x for x in rows if x["prob"] != prob], k0, mdl)
            for x in rows:
                if x["prob"] == prob:
                    lopo[(x["cid"], x["arm"])] = pred_x(x, kt, mdl)
        pl = [lopo[(x["cid"], x["arm"])] for x in rows]
        pairs = lambda pr: [(100 * math.expm1(p), x["meas"]) for p, x in zip(pr, rows)]
        prior = [pred_x(x, k0, mdl) for x in rows]
        res["fits"][mdl] = {"constants": {n: k[n] for n in SPLIT3}, "cost": cost,
                            "identification_local_nominal": info,
                            "in_sample": summary(pairs(pin)), "lopo": summary(pairs(pl)),
                            "frozen_constants_anchored": summary(pairs(prior)),
                            "rows": [{"cell_id": x["cid"], "arm": x["arm"], "meas_pct": x["meas"],
                                      "fit_pct": 100 * math.expm1(p), "lopo_pct":
                                      100 * math.expm1(q)} for x, p, q in zip(rows, pin, pl)]}
        f = res["fits"][mdl]
        print(f"[{mdl}] {'CHOSEN ' if mdl == model else ''}constants "
              f"{ {n: round(v, 4) for n, v in f['constants'].items()} }")
        print(f"   in-sample {f['in_sample']['med_abs_log']:.4f}  LOPO {f['lopo']['med_abs_log']:.4f}"
              f"  frozen constants {f['frozen_constants_anchored']['med_abs_log']:.4f}  zero "
              f"{f['lopo']['zero']:.4f}  (n={f['lopo']['n']})")
        for n, v in info.items():
            print(f"   {n:14s} {v['value']:.4g} se/w {v['se_over_width']:.3g} |corr| "
                  f"{v['max_abs_corr'] and round(v['max_abs_corr'], 3)} ({v['corr_partner']}) "
                  f"{v['at_bound']}")
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    print(f"wrote {a.out} sha256 {sha256(a.out)}")
    return 0


def option_b_rows():
    import graph_core_eval as ge
    meas = os.path.join(PT, "graph", "measurements.csv")
    rows, _ = ge.prepare(meas)
    return [x for x in rows if x.case == "option_b" and x.ok]


def cmd_heldout_freeze(a):
    const = json.load(open(a.consts))
    model = const["model"]
    k = dict(constants()["id_triple"], **const["fits"][model]["constants"])
    out = []
    for x in option_b_rows():
        cx = {"cb": x.cb, "ce": x.ce, "base_us": x.base_us}
        out.append({"mid": x.r["mid"], "problem": x.prob, "edit": x.r["edit"],
                    "split_fit_pct": round(100 * math.expm1(pred_x(cx, k, model)), 6),
                    "split_fit_structure_pct": round(100 * math.expm1(pred_x(
                        dict(cx, base_us=None), k, model)), 6)})
    if len(out) != 12:
        raise Refused(f"{len(out)} usable option_b rows (expected 12)")
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    open(a.out + ".sha256", "w").write(f"{sha256(a.out)}  {os.path.basename(a.out)}\n")
    rec = {"schema": "polymorphic-tensile/graph-edit-freeze/1", "session": "graph-mag",
           "what": "held-out prices of the 12 option_b evaluation rows with the split constants "
                   "fitted on the split set only (notes 5.6); frozen before scoring",
           "model": model, "constants": const["fits"][model]["constants"],
           "inputs": {"split_constants": {"path": os.path.relpath(a.consts, PT),
                                          "sha256": sha256(a.consts)},
                      "graph_core": {"path": "tools/graph_core.py",
                                     "sha256": sha256(os.path.join(HERE, "graph_core.py"))}},
           "predictions": {"path": os.path.relpath(a.out, PT), "sha256": sha256(a.out)},
           "model_commit_parent": git_head()}
    with open(HELDOUT_EDIT, "w") as fh:
        json.dump(rec, fh, indent=1)
        fh.write("\n")
    print(f"wrote {a.out} ({len(out)} rows) sha256 {sha256(a.out)} and {HELDOUT_EDIT}")
    return 0


def cmd_heldout_score(a):
    rec = json.load(open(HELDOUT_EDIT))
    if sha256(a.pred) != rec["predictions"]["sha256"] or \
            open(a.pred + ".sha256").read().split()[0] != rec["predictions"]["sha256"]:
        raise Refused("held-out predictions differ from the frozen record")
    pred = {r["mid"]: r for r in csv.DictReader(open(a.pred))}
    mine = {r["mid"]: r for r in csv.DictReader(open(os.path.join(
        PT, "graph", "eval", "graph-mag-predictions.csv")))}
    import graph_mag_eval as gme
    p1 = {r["mid"]: r for r in csv.DictReader(open(gme.P1))}
    rows = option_b_rows()
    if {x.r["mid"] for x in rows} != set(pred):
        raise Refused("held-out rows differ from the usable option_b rows")
    arms = {"split_fit": [], "section2_id_anchored": [], "phase1_loco_anchored": []}
    probs = collections.defaultdict(lambda: collections.defaultdict(list))
    for x in rows:
        m = 100 * math.expm1(x.y)
        mid = x.r["mid"]
        vals = {"split_fit": float(pred[mid]["split_fit_pct"]),
                "section2_id_anchored": float(mine[mid]["id_anchored_pct"]),
                "phase1_loco_anchored": float(p1[mid]["loco_anchored_pct"])}
        for k_, v in vals.items():
            arms[k_].append((v, m))
            probs[k_][x.prob].append(mlog(v, m))
        probs["zero"][x.prob].append(mlog(0.0, m))
    res = {"frozen": {"path": os.path.relpath(HELDOUT_EDIT, PT), "sha256": sha256(HELDOUT_EDIT)},
           "rows": {k_: summary(v) for k_, v in arms.items()},
           "problems": {k_: st.median(st.median(v) for v in d.values())
                        for k_, d in probs.items()}}
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    for k_, v in res["rows"].items():
        print(f"{k_:22s} n={v['n']} med|log| {v['med_abs_log']:.4f} zero {v['zero']:.4f} rho "
              f"{v['spearman'] and round(v['spearman'], 3)} signed {v['median_signed_log']:+.4f}")
    print("problems:", {k_: round(v, 4) for k_, v in res["problems"].items()})
    print(f"wrote {a.out}")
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
    p = sub.add_parser("cells")
    p.add_argument("--raw", default=RAW)
    p.add_argument("--out", default=CELLS_CSV)
    p.add_argument("--stat", choices=("mean", "median"), default="mean",
                   help="slot statistic: mean_us (primary, 5.4) or the median us (S1)")
    p.add_argument("--s2", action="store_true",
                   help="amendment S2 sensitivity: a problem with one crashed repeat is reduced "
                        "from its three complete repeats (never the primary)")
    p = sub.add_parser("score")
    p.add_argument("--cells", default=CELLS_CSV)
    p.add_argument("--out", default=SCORE)
    p = sub.add_parser("fit")
    p.add_argument("--cells", default=CELLS_CSV)
    p.add_argument("--score", default=SCORE)
    p.add_argument("--out", default=CONST_OUT)
    p = sub.add_parser("heldout-freeze")
    p.add_argument("--consts", default=CONST_OUT)
    p.add_argument("--out", default=HELDOUT)
    p = sub.add_parser("heldout-score")
    p.add_argument("--pred", default=HELDOUT)
    p.add_argument("--out", default=HELDOUT_SCORE)
    a = ap.parse_args()
    try:
        return {"design": cmd_design, "probe": cmd_probe, "freeze": cmd_freeze,
                "cells": cmd_cells, "score": cmd_score, "fit": cmd_fit,
                "heldout-freeze": cmd_heldout_freeze, "heldout-score": cmd_heldout_score}[
            a.cmd](a)
    except Refused as ex:
        print("REFUSED:", ex, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
