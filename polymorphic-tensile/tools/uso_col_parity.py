#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: uso_col_parity.py population [--logic-root DIR] [--arch gfx1201] [--out CSV] [--summary MD]
       uso_col_parity.py rule M N BATCH K MT0 MT1 DEPTHU SU MAPPING SHIFT [--gsu G]
       uso_col_parity.py selfcheck
       uso_col_parity.py report --ab CSV --kernels CSV --args CSV --gate-dir DIR --record JSON [--out CSV]
                                [--export-reducer CSV]
       uso_col_parity.py inproc --dir DIR --gate-dir DIR --record JSON [--rounds 15] [--reps 3]
                                [--out CSV] [--runs-out CSV] [--intervals-out CSV]

Column-only USO (uso=2) on the shipped incumbents, as a graph edit (notes/uso-col-parity.md).

The node is K_START_SPREAD (notes/graph-delta.md section 1): the number S of distinct per-workgroup
K-start offsets, offset(w) = ((SU_eff - 1) & driver(w)) << shift clicks
(tensilelite/tensilelite/KernelWriterAssembly.py declareStaggerParms). SU_eff is the device clamp:
SU halves while OrigLoopCounter < (SU << shift) (same function), OrigLoopCounter = floor(K/DepthU)/GSU.
For a power-of-two SU_eff and a driver that takes R consecutive values 0..R-1, the mask gives
S = min(SU_eff, R) distinct offsets.

Drivers (StaggerUMapping, KernelWriterAssembly.py declareStaggerParms): 0 -> WorkGroup0 (M tile,
R = tiles0), 1 -> WorkGroup1 (N tile, R = tiles1), 2 -> WorkGroup2 (batch, R = batch),
3 -> serial WG id (R = tiles0*tiles1*batch), 4 -> constant -1 (R = 1).

uso=2 (merged, ContractionSolution.cpp calculateAutoStaggerU) rewires the driver to 0 and keeps SU and
shift, so S_col = min(SU_eff, tiles0) while the shipped launch had S_ship = min(SU_eff, R(mapping)).

Classes of a shipped size entry under uso=2:
  inert        SU_eff <= 1: no offset in any mode.
  null         shipped mapping 0: uso=2 launches the shipped word (D bitwise equal to stagger-on).
  inert-flip   mapping != 0, S_ship == 1: the shipped stagger spread nothing; uso=2 adds spread.
  over         mapping != 0, S_ship >= 2, S_col > S_ship: uso=2 adds starts (the cost class E1 targets).
  equal        mapping != 0, S_ship >= 2, S_col == S_ship.
  under        mapping != 0, S_ship >= 2, S_col < S_ship: the column-safe driver has too few tiles.

Edit E1 (host rule, same kernel, column-safe by construction because the driver stays WorkGroup0):
  under uso=2, with mapping != 0, compute the device clamp SU_eff on the host (loops =
  floor(K/DepthU)/GSU), S_ship = min(SU_eff, R(mapping)) and S_col = min(SU_eff, tiles0) (1 when
  SU_eff <= 1). Let P = ceil_pow2(S_ship). Only if S_ship >= 2 and P < S_col set SU := P; then
  mapping := 0. P <= SU_eff, so the device clamp leaves P unchanged and S_E1 = min(P, tiles0) = P:
  the smallest column-safe mask spread that is not below the shipped one, S_ship <= S_E1 < 2*S_ship,
  equal to S_ship (same offset multiset, moved to the M axis) when S_ship is a power of two.
  It fires only inside class "over" (where P >= S_col it would not move an offset, so it stays off);
  every other launch word is the merged uso=2 word.
  Rounding up, not down: the measured column cost of too few starts (pin 10132, 16 -> 8 starts,
  +8.27%) is larger than that of too many (fp8 kv-512, 8 -> 16, +1.09..+1.69%), so E1 never
  creates an under-spread entry.

`population` reads every logic YAML of the arch (the same parser as tools/staggeru_effective.py) and
classifies every size entry. Assumptions are printed: GSU <= 0 (runtime/auto) is scored as 1, and
solutions whose stagger is chosen at runtime by origami (persistent, WorkGroupMapping 0, XCC -1,
ContractionSolution.cpp calculateAutoStaggerU) are counted as "dynamic" and not classified.
"""
import argparse
import collections
import csv
import json
import math
import re
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import staggeru_effective as se  # noqa: E402  (shared YAML parser and the device clamp)

se.WANTED |= {"WorkGroupMapping", "WorkGroupMappingXCC", "StreamK", "MacroTile0", "MacroTile1"}

REPO = HERE.parents[1]
LOGIC = REPO / "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full"


def floor_pow2(x):
    return 1 << (x.bit_length() - 1) if x >= 1 else 0


def ceil_pow2(x):
    return 1 << (x - 1).bit_length() if x >= 1 else 0


def ceil_div(a, b):
    return -(-a // b)


def su_eff(su, shift, k, depthu, gsu=1):
    """Device clamp, KernelWriterAssembly.py declareStaggerParms (PGR < 3 on gfx1201)."""
    loops = (k // depthu) // max(gsu, 1)
    cur = su
    while cur >= 1 and loops < (cur << shift):
        cur >>= 1
    return cur


def driver_range(mapping, t0, t1, batch):
    return {0: t0, 1: t1, 2: batch, 3: t0 * t1 * batch}.get(mapping, 1)


def spread(sueff, r):
    """Distinct values of (sueff-1) & x for x in 0..r-1, sueff a power of two (or 0/1)."""
    if sueff <= 1 or r <= 1:
        return 1
    return len({(sueff - 1) & x for x in range(min(r, 4 * sueff))})


def e1_su(su, mapping, t0, t1, batch, shift, k, depthu, gsu=1):
    """Host rule E1 (the C++ rule in calculateAutoStaggerU); returns the SU to launch under uso=2."""
    if mapping == 0:
        return su
    eff = su_eff(su, shift, k, depthu, gsu)
    s_ship = spread(eff, driver_range(mapping, t0, t1, batch))
    s_col = spread(eff, t0)
    p = ceil_pow2(s_ship)
    if s_ship >= 2 and p < s_col:
        return p
    return su


def classify(m, n, batch, k, mt0, mt1, depthu, su, mapping, shift, gsu=1):
    t0, t1 = ceil_div(m, mt0), ceil_div(n, mt1)
    eff = su_eff(su, shift, k, depthu, gsu)
    r = driver_range(mapping, t0, t1, batch)
    s_ship = spread(eff, r)
    s_col = spread(eff, t0)
    su1 = e1_su(su, mapping, t0, t1, batch, shift, k, depthu, gsu)
    eff1 = su_eff(su1, shift, k, depthu, gsu)
    s_e1 = spread(eff1, t0)
    if eff <= 1:
        cls = "inert"
    elif mapping == 0:
        cls = "null"
    elif s_ship == 1:
        cls = "inert-flip"
    elif s_col > s_ship:
        cls = "over"
    elif s_col == s_ship:
        cls = "equal"
    else:
        cls = "under"
    span = lambda s: (s - 1) << shift  # noqa: E731  K iterations between first and last start
    return dict(tiles0=t0, tiles1=t1, grid=t0 * t1 * batch, su_eff=eff, s_ship=s_ship, s_col=s_col,
                su_e1=su1, s_e1=s_e1, e1_fires=int(su1 != su), e1_changes_offsets=int(s_e1 != s_col),
                span_ship=span(s_ship), span_col=span(s_col), span_e1=span(s_e1), cls=cls)


def population(args):
    root = Path(args.logic_root) / args.arch
    rows, dyn, unknown, files = [], 0, 0, 0
    for fp in sorted(root.rglob("*.yaml")):
        files += 1
        sols, pairs = se.parse(fp)
        for sizes, pos in pairs:
            m, n, batch, k = sizes[:4]
            sol = sols[pos] if 0 <= pos < len(sols) else None
            need = ("MacroTile0", "MacroTile1", "DepthU", "StaggerU", "StaggerUMapping", "_staggerStrideShift")
            if sol is None or any(sol.get(x) is None for x in need):
                unknown += 1
                continue
            wgm = sol.get("WorkGroupMapping")
            if wgm == 0 and sol.get("WorkGroupMappingXCC", -1) == -1 and sol.get("StreamK", 0):
                dyn += 1
                continue
            gsu = sol.get("GlobalSplitU")
            gsu = gsu if isinstance(gsu, int) and gsu > 0 else 1
            c = classify(m, n, batch, k, sol["MacroTile0"], sol["MacroTile1"], sol["DepthU"],
                         sol["StaggerU"], sol["StaggerUMapping"], sol["_staggerStrideShift"], gsu)
            rows.append(dict(libtype=fp.parent.name, file=fp.name, M=m, N=n, batch=batch, K=k, pos=pos,
                             solution=sol.get("SolutionNameMin", ""), mt=f"{sol['MacroTile0']}x{sol['MacroTile1']}x{sol['DepthU']}",
                             su=sol["StaggerU"], mapping=sol["StaggerUMapping"], shift=sol["_staggerStrideShift"],
                             wgm=wgm, gsu=gsu, **c))
    by = collections.Counter(r["cls"] for r in rows)
    fires = collections.Counter(r["cls"] for r in rows if r["e1_fires"])
    changes = collections.Counter(r["cls"] for r in rows if r["e1_changes_offsets"])
    total = len(rows)
    print(f"{args.arch}: {files} files, {total} classified entries, {dyn} dynamic (origami stagger, not "
          f"classified), {unknown} with missing parameters")
    print(f"{'class':<11} {'entries':>8} {'share':>7} {'E1 fires':>9} {'E1 moves offsets':>17}")
    for cls in ("inert", "null", "inert-flip", "over", "equal", "under"):
        print(f"{cls:<11} {by[cls]:>8} {100 * by[cls] / max(total, 1):>6.2f}% {fires[cls]:>9} {changes[cls]:>17}")
    if args.out:
        with open(args.out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {args.out}")
    if args.summary:
        write_summary(args, rows, by, fires, changes, dyn, unknown, files)
    return 0


def write_summary(args, rows, by, fires, changes, dyn, unknown, files):
    total = len(rows)
    lines = [f"# uso=2 classes of every {args.arch} size entry (tools/uso_col_parity.py population)", "",
             f"{files} logic files, {total} classified entries, {dyn} dynamic, {unknown} missing parameters.", "",
             "| class | entries | share | E1 fires | E1 moves offsets |", "|---|---:|---:|---:|---:|"]
    for cls in ("inert", "null", "inert-flip", "over", "equal", "under"):
        lines.append(f"| {cls} | {by[cls]} | {100 * by[cls] / max(total, 1):.2f}% | {fires[cls]} | {changes[cls]} |")
    for cls in ("over", "under"):
        sub = [r for r in rows if r["cls"] == cls]
        lines += ["", f"## {cls}: by file and (S_ship -> S_col, E1)", "",
                  "| libtype | file | mt | S_ship -> S_col | S_E1 | entries | grid min..max |", "|---|---|---|---|---:|---:|---|"]
        agg = collections.defaultdict(list)
        for r in sub:
            agg[(r["libtype"], r["file"], r["mt"], r["s_ship"], r["s_col"], r["s_e1"])].append(r["grid"])
        for key, grids in sorted(agg.items(), key=lambda kv: -len(kv[1]))[:40]:
            lib, fn, mt, a, b, c = key
            lines.append(f"| {lib} | {fn.replace('_UserArgs.yaml', '')} | {mt} | {a} -> {b} | {c} | {len(grids)} | "
                         f"{min(grids)}..{max(grids)} |")
    Path(args.summary).write_text("\n".join(lines) + "\n")
    print(f"wrote {args.summary}")


def rule(args):
    c = classify(args.M, args.N, args.BATCH, args.K, args.MT0, args.MT1, args.DEPTHU, args.SU, args.MAPPING,
                 args.SHIFT, args.gsu)
    for k, v in c.items():
        print(f"{k}={v}")
    return 0


def selfcheck(_args):
    """Offline checks against cells whose launch words were probed (notes/uso-column-mode.md 3.1,
    notes/uso-fp8-r2.md 6, data/uso_r2_predictions_gfx1201.csv)."""
    cases = [
        # (M, N, batch, K, MT0, MT1, DU, SU, map, shift) -> (cls, s_ship, s_col, su_e1, s_e1)
        ((1024, 512, 1, 4096, 64, 64, 128, 32, 1, 1), ("over", 8, 16, 8, 8)),        # fp8 kv512 9468/1514/7886
        ((1024, 2048, 1, 4096, 128, 128, 32, 32, 1, 2), ("under", 16, 8, 32, 8)),    # f16 kv2048 10132
        ((1024, 8192, 1, 4096, 128, 128, 32, 32, 1, 2), ("under", 32, 8, 32, 8)),    # f16 kv8192 10132
        ((28672, 512, 1, 8192, 128, 256, 32, 32, 1, 2), ("over", 2, 32, 2, 2)),      # pin 10555 70b-gateup
        ((4096, 512, 1, 14336, 128, 256, 32, 32, 1, 2), ("over", 2, 32, 2, 2)),      # pin 10555 8b-down
        ((14336, 128, 1, 4096, 128, 128, 32, 32, 1, 2), ("inert-flip", 1, 32, 32, 32)),  # pin 10660 gateup128
        ((1024, 512, 1, 4096, 64, 256, 32, 32, 1, 2), ("over", 2, 16, 2, 2)),        # pin 10614 kv512
        ((1024, 128, 1, 4096, 16, 128, 32, 32, 1, 2), ("inert-flip", 1, 32, 32, 32)),  # pin 9950 kv128
        ((4096, 64, 1, 4096, 64, 64, 128, 32, 1, 1), ("inert-flip", 1, 16, 32, 16)),  # fp8 q64 (SU_eff 16)
        ((3904, 1856, 1, 2048, 128, 128, 32, 32, 1, 2), ("over", 15, 16, 32, 16)),   # HHS TN: P=16=S_col, off
        ((1024, 320, 1, 2048, 64, 64, 64, 32, 1, 1), ("over", 5, 16, 8, 8)),         # non-pow2: 5 -> P=8
    ]
    bad = 0
    for args, want in cases:
        c = classify(*args)
        got = (c["cls"], c["s_ship"], c["s_col"], c["su_e1"], c["s_e1"])
        ok = got == want
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'} {args}: {got}" + ("" if ok else f" want {want}"))
    # The mask arithmetic: spread() must equal min(SU_eff, R) for powers of two.
    for s in (0, 1, 2, 4, 8, 16, 32, 64):
        for r in range(1, 300):
            want = 1 if s <= 1 else min(s, r)
            if spread(s, r) != want:
                bad += 1
                print(f"FAIL spread({s},{r})={spread(s, r)} want {want}")
    # E1 fires only in class over, never moves S below S_ship or above S_col, and S_E1 < 2*S_ship.
    for m in (64, 1024, 3904, 4096):
        for n in (16, 128, 320, 512, 1856, 4096):
            for mt0 in (16, 64, 128):
                for mt1 in (64, 128, 256):
                    for su in (0, 2, 8, 32, 64):
                        for mp in (0, 1, 2, 3, 4):
                            for k in (1024, 4096):
                                c = classify(m, n, 1, k, mt0, mt1, 32, su, mp, 2)
                                if c["e1_fires"] and c["cls"] != "over":
                                    bad += 1
                                    print("FAIL E1 fires outside class over", m, n, k, mt0, mt1, su, mp, c)
                                if c["cls"] != "over" and c["s_e1"] != c["s_col"]:
                                    bad += 1
                                    print("FAIL E1 moved offsets outside class over", m, n, k, mt0, mt1, su, mp, c)
                                if c["cls"] == "over":
                                    p = ceil_pow2(c["s_ship"])
                                    want = p if p < c["s_col"] else c["s_col"]
                                    if c["s_e1"] != want or not (c["s_ship"] <= c["s_e1"] <= c["s_col"]) \
                                            or c["s_e1"] >= 2 * c["s_ship"] or c["e1_fires"] != int(p < c["s_col"]):
                                        bad += 1
                                        print("FAIL E1 spread outside [S_ship, min(S_col, 2*S_ship))", m, n, k, mt0, mt1,
                                              su, mp, c)
    print(f"{bad} failed")
    return int(bool(bad))


# ---- report: measured vs predicted (bench/gfx1201/uso_col_parity_ab.sh output) ------------------

SLOTS = ["OFF", "COL", "E1", "E1", "COL", "OFF", "nA", "nB"]
SLOT_ARMS = ["OFF", "COL", "E1", "E1", "COL", "OFF", "OFF", "OFFc"]
DIMS = ("a_type", "b_type", "d_type", "N_out", "tokens", "K", "solution_index")
CV_MAX = 0.2
MIN_REPS = 3
STATUSES = {"converged", "stable", "noisy"}  # hipblaslt-bench adaptive timing (clients/bench/src/client.cpp)
UID_RE = re.compile(r"[0-9A-Za-z_-]{12}")
GATE_REPEATS = 3  # uso_col_parity_ab.sh gate: --repeat 3
GATE_ARMS = {"OFF": ("e1", "0"), "COL": ("merged", "2"), "E1": ("e1", "2")}  # arm -> (library, uso)
AB_HDR = ["cell", "a_type", "b_type", "d_type", "N_out", "tokens", "K", "solution_index", "rep", "slot_pos", "slot",
          "arm", "mean_us", "min_us", "cv", "status"]
KERN_HDR = ["cell", "solution_index", "rep", "slot_pos", "slot", "arm", "uid", "kernel"]
ARGS_HDR = ["cell", "solution_index", "arm", "internalArg0", "StaggerU", "strideShift", "StaggerUMapping", "kernel"]


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _blocks(rows):
    """(cell, rep) -> rows in file order; a block must be contiguous in the file."""
    out, order, last = collections.OrderedDict(), [], None
    for r in rows:
        key = (r["cell"], r["rep"])
        if key != last and key in out:
            out[key].append(None)  # non-contiguous: poison the block
        out.setdefault(key, []).append(r)
        last = key
    return out


def _plan(p):
    """The planned problem of a record cell, as the drivers write it (reviewer round 63: bind every
    input to the committed plan, not only to itself). idx = the timed solution index (the resolved
    heuristic pick for a heuristic cell, whose drivers carry solution_index -1)."""
    a, rest = p["dtype"].split("/")
    b, d = rest.split("->")
    sol = p["solution"]
    if isinstance(sol, int) and not isinstance(sol, bool):
        si, idx = str(sol), sol
    else:
        m = re.fullmatch(r"heuristic \((\d+)\)", str(sol))
        si, idx = "-1", (int(m[1]) if m else None)
    return dict(a=a, b=b, d=d, M=str(p["M"]), N=str(p["N"]), K=str(p["K"]), si=si, idx=idx)


def _dims_of(plan):
    """DIMS of a timing row of the planned cell."""
    return (plan["a"] + "_r", plan["b"] + "_r", plan["d"] + "_r", plan["M"], plan["N"], plan["K"], plan["si"])


def _check_block(key, rows, kern, plan):
    """Return (problem or None, (per-slot values, kernel, uid)). Fail closed on any inconsistency."""
    if any(r is None for r in rows):
        return "block is not contiguous in the file", None
    if [r["slot"] for r in rows] != SLOTS or [r["arm"] for r in rows] != SLOT_ARMS:
        return f"slot tuple {[r['slot'] for r in rows]} / arms {[r['arm'] for r in rows]} != expected", None
    if [r["slot_pos"] for r in rows] != [str(i) for i in range(len(SLOTS))]:
        return "slot positions are not 0..7 in order", None
    if {tuple(r[d] for d in DIMS) for r in rows} != {_dims_of(plan)}:
        return f"problem {sorted({tuple(r[d] for d in DIMS) for r in rows})[:2]} != planned {_dims_of(plan)}", None
    vals = []
    for r in rows:
        mean, mn, cv = _num(r["mean_us"]), _num(r["min_us"]), _num(r["cv"])
        if mean is None or mn is None or cv is None or mean <= 0 or mn <= 0 or mn > mean or cv < 0 \
                or r["status"] not in STATUSES:
            return f"slot {r['slot_pos']} ({r['slot']}) has no valid timing (status {r['status']!r})", None
        vals.append((mean, mn, cv, r["status"]))
    ks = kern.get(key)
    if ks is None or any(k is None for k in ks) or [k["slot"] for k in ks] != SLOTS \
            or [k["arm"] for k in ks] != SLOT_ARMS or [k["slot_pos"] for k in ks] != [str(i) for i in range(len(SLOTS))]:
        return "kernel sidecar missing, not contiguous or out of order for the block", None
    if {k["solution_index"] for k in ks} != {plan["si"]}:
        return f"kernel sidecar solution {sorted({k['solution_index'] for k in ks})} != planned {plan['si']}", None
    uids = {k["uid"] for k in ks}
    if len(uids) != 1 or not UID_RE.fullmatch(next(iter(uids))):
        return f"launched solution UID differs between slots or is malformed: {sorted(uids)[:3]}", None
    names = {k["kernel"] for k in ks}
    if len(names) != 1 or "-" in names or "" in names:
        return f"launched kernel differs between slots or is missing: {sorted(names)[:3]}", None
    return None, (vals, names.pop(), uids.pop())


def _gate_strict(path, cell, arm, plan, kernel):
    """(digest, uniform) of one column-gate log (bench/gfx1201/uso_col_parity_ab.sh gate), bound to exactly
    the planned problem, the timed solution and the timed kernel; (None, why) on anything else. The log is
    the header, GATE_REPEATS (NONFINITE, ALGO) pairs and one SUMMARY; no other line is accepted."""
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return None, "missing"
    lib, uso = GATE_ARMS[arm]
    want = f"# cell={cell} arm={arm} lib={lib} uso={uso} si={plan['si']}"
    if not lines or lines[0] != want:
        return None, f"header {(lines[0] if lines else '')!r} != {want!r}"
    if len(lines) != 2 + 2 * GATE_REPEATS:
        return None, f"{len(lines)} lines, not the header, {GATE_REPEATS} NONFINITE/ALGO pairs and one SUMMARY"
    sm = re.fullmatch(r"SUMMARY mode=col dtype=([^/\s]+)/([^/\s]+)/(\S+) layout=TN uso=(\d) fill=wide M=(\d+) "
                      r"K=(\d+) N=(\d+) ran=1 uniform=([01]) nonuniform=([01]) refused=0 alpha=0\.0009765625", lines[-1])
    if not sm or sm.groups()[:7] != (plan["a"], plan["b"], plan["d"], uso, plan["M"], plan["K"], plan["N"]) \
            or int(sm[8]) + int(sm[9]) != 1:
        return None, f"SUMMARY {lines[-1][:100]!r} is not the planned problem in column mode"
    hashes, dists = set(), []
    for i in range(GATE_REPEATS):
        nf = re.fullmatch(r"NONFINITE (\d+) (\d+)", lines[1 + 2 * i])
        al = re.fullmatch(r"ALGO (\d+) (\d+) of (\d+) first_diff=(-?\d+) hash=([0-9a-f]{16}) name=(\S+)",
                          lines[2 + 2 * i])
        if not nf or not al:
            return None, f"repeat {i + 1}: malformed NONFINITE/ALGO pair"
        if int(nf[1]) != plan["idx"] or int(al[1]) != plan["idx"]:
            return None, f"repeat {i + 1}: solution {nf[1]}/{al[1]} is not the timed solution {plan['idx']}"
        if int(nf[2]) != 0:
            return None, f"repeat {i + 1}: {nf[2]} non-finite outputs"
        dist, width, fd = int(al[2]), int(al[3]), int(al[4])
        # first_diff = first column whose hash differs from column 0 (-1: none), so distinct <= 1 + width - fd.
        consistent = fd == -1 if dist == 1 else (1 <= fd < width and dist <= 1 + width - fd)
        if width != int(plan["N"]) or not (1 <= dist <= width) or not consistent:
            return None, f"repeat {i + 1}: inconsistent column record ({dist} of {width}, first_diff={fd})"
        if al[6] != kernel:
            return None, f"repeat {i + 1}: the gated kernel is not the timed kernel"
        hashes.add(al[5])
        dists.append(dist)
    if len(hashes) != 1:
        return None, "the D digest changes between repeats"
    uniform = all(x == 1 for x in dists)
    if int(sm[8]) != int(uniform):
        return None, "SUMMARY uniform contradicts the repeats"
    return hashes.pop(), uniform


def _decode_word(word):
    """(StaggerU, strideShift, StaggerUMapping) of internalArg0 (ContractionSolution.cpp packing)."""
    w = int(word, 16)
    return str((w >> 16) & 0xFF), str((w >> 24) & 0x1F), str((w >> 29) & 0x7)


def report(args):
    rec = json.loads(Path(args.record).read_text())
    pred = {c["cell"]: c for c in rec["predicted"]["cells"]}
    problems = []
    tables = {}
    for name, path, hdr in (("ab", args.ab, AB_HDR), ("kernels", args.kernels, KERN_HDR), ("args", args.args, ARGS_HDR)):
        with open(path, newline="") as f:
            rd = csv.DictReader(f)
            tables[name] = list(rd)
            if rd.fieldnames != hdr:
                problems.append(f"{name}: columns {rd.fieldnames} != {hdr}")
            if any(None in r or None in r.values() for r in tables[name]):
                problems.append(f"{name}: a row has missing or extra fields")
    if problems:  # nothing below can be read safely
        print(f"REJECTED: {len(problems)} problem(s); nothing written (exit 1)", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        return 1
    ab, words = tables["ab"], tables["args"]
    plan = {cell: _plan(p) for cell, p in pred.items()}
    for cell, pl in plan.items():
        if pl["idx"] is None:
            problems.append(f"record: {cell} solution {pred[cell]['solution']!r} names no timed index")
    # The planned frame (reviewer round 63): exactly reps 1..--reps of every predicted cell, canonical labels,
    # in the timing table and in the kernel sidecar; nothing else.
    want = {(cell, str(r)) for cell in pred for r in range(1, args.reps + 1)}
    kern = _blocks(tables["kernels"])
    blocks = _blocks(ab)
    for name, got in (("ab", set(blocks)), ("kernels", set(kern))):
        for key in sorted(want - got):
            problems.append(f"{name}: planned block {key[0]} rep {key[1]} is missing")
        for key in sorted(got - want):
            problems.append(f"{name}: block {key[0]} rep {key[1]!r} is not in the plan")
    # Launch words: every arm of every predicted cell probed once, equal to the committed prediction, with
    # decoded fields that agree with the word and the planned solution.
    probed = collections.defaultdict(dict)
    for w in words:
        if w["cell"] not in pred:
            problems.append(f"args: {w['cell']} is not a predicted cell")
            continue
        if w["arm"] in probed[w["cell"]]:
            problems.append(f"args: {w['cell']} {w['arm']} probed twice")
        probed[w["cell"]][w["arm"]] = w
        if w["solution_index"] != plan[w["cell"]]["si"]:
            problems.append(f"args: {w['cell']} {w['arm']} solution {w['solution_index']} != planned {plan[w['cell']]['si']}")
        if not re.fullmatch(r"0x[0-9a-f]{8}", w["internalArg0"]) or \
                (w["StaggerU"], w["strideShift"], w["StaggerUMapping"]) != _decode_word(w["internalArg0"]):
            problems.append(f"args: {w['cell']} {w['arm']} fields do not decode from {w['internalArg0']}")
    for cell, p in pred.items():
        want_w = {"OFF": p["word_off"], "OFFc": p["word_off"], "COL": p["word_col"], "E1": p["word_e1"]}
        for arm, word in want_w.items():
            got = probed.get(cell, {}).get(arm)
            if got is None:
                problems.append(f"args: {cell} {arm} not probed")
            elif got["internalArg0"] != word:
                problems.append(f"args: {cell} {arm} launched {got['internalArg0']}, predicted {word}")
        for arm in set(probed.get(cell, {})) - set(want_w):
            problems.append(f"args: {cell} arm {arm} is not in the plan")
        kn = {w["kernel"] for w in probed.get(cell, {}).values()}
        if len(kn) != 1 or kn & {"", "-"}:
            problems.append(f"args: {cell} launches {len(kn)} different kernels across arms")
    # Timing blocks.
    per_cell = collections.defaultdict(list)
    ident = collections.defaultdict(set)
    for key, rows in blocks.items():
        if key not in want:
            continue
        why, got = _check_block(key, rows, kern, plan[key[0]])
        if why:
            problems.append(f"ab: {key[0]} rep {key[1]}: {why}")
            continue
        vals, kname, uid = got
        ident[key[0]].add((kname, uid))
        pk = {w["kernel"] for w in probed.get(key[0], {}).values()}
        if pk != {kname}:
            problems.append(f"ab: {key[0]} rep {key[1]}: timed kernel differs from the probed kernel")
        per_cell[key[0]].append((key[1], vals))
    for cell, ids in ident.items():
        if len(ids) != 1:
            problems.append(f"ab: {cell} timed {len(ids)} different (kernel, UID) pairs across reps")
    # Gates: column clause on exactly the timed solution and kernel, OFF/COL/E1.
    gates = {}
    for cell in pred:
        kn = {w["kernel"] for w in probed.get(cell, {}).values()}
        if len(kn) != 1 or plan[cell]["idx"] is None:
            continue
        for arm in ("OFF", "COL", "E1"):
            dg, why = _gate_strict(Path(args.gate_dir) / f"gate_col_{cell}_{arm}.txt", cell, arm, plan[cell],
                                   next(iter(kn)))
            if dg is None:
                problems.append(f"gate: {cell} {arm}: {why}")
                continue
            if arm != "OFF" and not why:
                problems.append(f"gate: {cell} {arm} column clause FAILS")
            gates[(cell, arm)] = dict(digest=dg, uniform=why)
    if problems:
        print(f"REJECTED: {len(problems)} problem(s); nothing written (exit 1)", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        return 1
    out_rows, lines = [], []
    for cell in pred:
        reps = per_cell.get(cell, [])
        strict = [(r, v) for r, v in reps if all(x[3] == "converged" and x[2] <= CV_MAX for x in v)]
        use = strict if len(strict) >= MIN_REPS else reps
        rule = "STRICT" if use is strict else "SLOT"
        if len(use) < MIN_REPS:
            out_rows.append(dict(cell=cell, rule="INSUFFICIENT", reps=len(use)))
            continue

        def ratios(i_arm, i_ref, metric=0):
            res = []
            for _r, v in use:
                a = st.mean(v[i][metric] for i in i_arm)
                b = st.mean(v[i][metric] for i in i_ref)
                res.append(100.0 * (a / b - 1.0))
            return res

        off, col, e1 = (0, 5), (1, 4), (2, 3)
        d_e1_off, d_col_off, d_e1_col = ratios(e1, off), ratios(col, off), ratios(e1, col)
        d_e1_off_min, d_col_off_min = ratios(e1, off, 1), ratios(col, off, 1)
        null = ratios((7,), (6,))
        floor = st.median(abs(x) for x in null)
        tol = max(floor, 0.3)
        p = pred[cell]
        med = st.median

        def within(xs):
            return abs(med(xs)) <= tol

        cls = p["cls"]
        if cls == "over" and isinstance(p["pred_e1_vs_col_pct"], str):  # pin 10614: E1 gives back COL's gain
            v1 = "HELD" if within(d_e1_off) else "FALSIFIED"
            v2 = "HELD" if med(d_e1_col) > tol else "FALSIFIED"
        elif cls == "over":
            # E1/OFF = 0 implies E1/COL = 100*(1/(1+COL/OFF)-1) (codex-review-2 06:42 annotation).
            v1 = "HELD" if within(d_e1_off) else "FALSIFIED"
            exact = 100.0 * (1.0 / (1.0 + med(d_col_off) / 100.0) - 1.0)
            v2 = "HELD" if abs(med(d_e1_col) - exact) <= tol else "FALSIFIED"
        elif cls == "under":
            v1 = "HELD" if abs(med(d_e1_off) - med(d_col_off)) <= tol else "FALSIFIED"
            v2 = "HELD" if within(d_e1_col) else "FALSIFIED"
        else:  # null
            v1 = "HELD" if within(d_e1_off) else "FALSIFIED"
            v2 = "HELD" if within(d_e1_col) else "FALSIFIED"
        row = dict(cell=cell, cls=cls, rule=rule, reps=len(use), off_mean_us=round(med(st.mean(v[i][0] for i in off) for _r, v in use), 3),
                   floor_pct=round(floor, 3), tol_pct=round(tol, 3),
                   col_vs_off_pct=round(med(d_col_off), 3), e1_vs_off_pct=round(med(d_e1_off), 3),
                   e1_vs_col_pct=round(med(d_e1_col), 3),
                   e1_vs_off_range=f"{min(d_e1_off):+.2f}..{max(d_e1_off):+.2f}",
                   col_vs_off_range=f"{min(d_col_off):+.2f}..{max(d_col_off):+.2f}",
                   e1_vs_col_range=f"{min(d_e1_col):+.2f}..{max(d_e1_col):+.2f}",
                   col_vs_off_min_pct=round(med(d_col_off_min), 3), e1_vs_off_min_pct=round(med(d_e1_off_min), 3),
                   pred_e1_vs_off=p["pred_e1_vs_off"], verdict_e1_vs_off=v1,
                   pred_e1_vs_col=p["pred_e1_vs_col_pct"] if isinstance(p["pred_e1_vs_col_pct"], str)
                   else f"{p['pred_e1_vs_col_pct'][0]:+.2f}% as committed; scored as 100*(1/(1+COL/OFF)-1)",
                   verdict_e1_vs_col=v2,
                   word_off=p["word_off"], word_col=p["word_col"], word_e1=p["word_e1"],
                   gate_col=f"{int(gates[(cell, 'COL')]['uniform'])}/1",
                   gate_e1=f"{int(gates[(cell, 'E1')]['uniform'])}/1",
                   digest_off=gates[(cell, 'OFF')]['digest'],
                   digest_col=gates[(cell, 'COL')]['digest'],
                   digest_e1=gates[(cell, 'E1')]['digest'])
        out_rows.append(row)
    hdr = f"{'cell':<26} {'cls':<6} {'rule':<6} {'n':>2} {'floor':>6} {'COL/OFF':>8} {'E1/OFF':>8} {'E1/COL':>8}  E1/OFF  E1/COL"
    print(hdr)
    for r in out_rows:
        if r.get("rule") == "INSUFFICIENT":
            print(f"{r['cell']:<26} INSUFFICIENT reps ({r['reps']} < {MIN_REPS})")
            continue
        print(f"{r['cell']:<26} {r['cls']:<6} {r['rule']:<6} {r['reps']:>2} {r['floor_pct']:>5.2f}% "
              f"{r['col_vs_off_pct']:>+7.2f}% {r['e1_vs_off_pct']:>+7.2f}% {r['e1_vs_col_pct']:>+7.2f}%  "
              f"{r['verdict_e1_vs_off']:<9} {r['verdict_e1_vs_col']}")
    insufficient = [r["cell"] for r in out_rows if r.get("rule") == "INSUFFICIENT"]
    if args.out and not insufficient:
        with open(args.out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out_rows[0]))
            w.writeheader()
            w.writerows(out_rows)
        print(f"wrote {args.out}")
    if args.export_reducer:
        # The same blocks in bench/gfx1201/uso_col_report.py ab format (base = OFF; nA, nB = base arm).
        lab = {"OFF": "base", "COL": "col", "E1": "e1", "nA": "nA", "nB": "nB"}
        with open(args.export_reducer, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["shape", "K", "N_out", "tokens", "solution_index", "dtype", "rep", "slot", "arm",
                        "mean_us", "min_us", "cv", "status"])
            for r in ab:
                slot = lab[r["slot"]]
                w.writerow([r["cell"], r["K"], r["N_out"], r["tokens"], r["solution_index"],
                            f"{r['a_type']}/{r['b_type']}/{r['d_type']}", r["rep"], slot,
                            "base" if slot in ("nA", "nB") else slot, r["mean_us"], r["min_us"], r["cv"], r["status"]])
        print(f"wrote {args.export_reducer}")
    return 1 if insufficient else 0


# ---- inproc: measured vs predicted, in-process method (bench/gfx1201/uso_col_parity_inproc.sh) ----
#
# Scoring rule (written and committed before the in-process timings were read):
#   per run (cell, library, rep): per round, each arm is the mean of its two palindrome slots;
#     x_r = X/OFF - 1, on_r = ON/OFF - 1, nul_r = NUL/OFF - 1 (X = the uso-2 arm of that library);
#     the run's delta is the median over rounds, its in-process floor the median |nul_r|.
#   per cell: E1/OFF = median over the e1 runs, COL/OFF = median over the col runs,
#     E1/COL = median over all (e1 run, col run) pairs of (1 + dE1)/(1 + dCOL) - 1.
#   A/A floor of the cell = the largest of three A/A estimates:
#     f_in  = median over runs of the in-process floor (NUL vs OFF, same process);
#     f_rep = median over same-library run pairs of |(1 + dX_i)/(1 + dX_j) - 1| (process to process);
#     f_x   = median over (e1 run, col run) pairs of |(1 + dON_i)/(1 + dON_j) - 1| (cross-library:
#             uso 1 is untouched by E1, so its ratio to OFF must agree between the libraries).
#   tol = max(floor, 0.3%); verdicts as in `report` (exact E1/COL arithmetic, codex-review-2 06:42).
INPROC_SLOTS = ["OFF", "ON", "COL", "NUL", "NUL", "COL", "ON", "OFF"]
INPROC_MIN_ROUNDS = 10
INPROC_HOST_BOUND = 0.8  # host enqueue time / GPU time per launch at which a block is host-bound
WORD_ON = "0x00000001"   # uso 1 clamps StaggerU, mapping and shift to 0 (graph-delta.json edit): GSU 1 only
ALPHA_BYTES = "00 00 80 3a"  # 2^-10, the harness alpha
_HDR = re.compile(r"^# cell=(\S+) M=(\d+) K=(\d+) N=(\d+) a=(\S+) b=(\S+) d=(\S+) solution=(-?\d+) "
                  r"rounds=(\d+) lib=(e1|col)(?: rep=(\d+))? phase=(probe|time)$")
_ERR_OK = re.compile(r"Warning: Resource leak detected by SharedSignalPool, \d+ Signals leaked\.")
_PREAMBLE = ("HEUR", "HEUR2", "POLICY", "SUPPORTED", "PIN")
_ARG = re.compile(r"\[(\d+)\.\.(\d+)\] (\w+): ((?:[0-9a-f]{2} )*[0-9a-f]{2}) \((\S+)\)$")
_PACKET_LINES = ("Running kernel: ", "OCCUPANCY: ", "WGM: ", "StaggerUMapping: ", "PureGemmArgBit: ", "Kernel ",
                 " l(", "loaded code object ")


def _out_eps(dtype):
    return {"f32": 2.0 ** -23, "f16": 2.0 ** -10}.get(dtype, 2.0 ** -7)  # uso_timing_harness.cpp VALID tolerance


def _harness_log(path, want, plan):
    """Parse one harness log (and its .err); `want` = the planned header fields. Returns (info, problems).
    Checks the preamble (HEUR/HEUR2/POLICY/SUPPORTED/PIN, then three VALID with a maxerr the pass rule allows)
    and that stderr holds nothing but the runtime's signal-pool warning (codex-review-2 07:12)."""
    name = Path(path).name
    try:
        lines = Path(path).read_text().splitlines()
        err = Path(str(path) + ".err").read_text().splitlines()
    except OSError:
        return None, [f"{name}: log or its .err missing"]
    if not lines:
        return None, [f"{name}: empty"]
    h = _HDR.match(lines[0])
    if (h.groups() if h else None) != want:
        return None, [f"{name}: header {lines[0]!r} does not match the planned run {want}"]
    probs = [f"{name}.err: unexpected line {x[:80]!r}" for x in err if not _ERR_OK.fullmatch(x)]
    pre = [ln for ln in lines if ln.split(" ", 1)[0] in _PREAMBLE]
    if [ln.split(" ", 1)[0] for ln in pre] != list(_PREAMBLE):
        return None, probs + [f"{name}: preamble {[ln.split(' ', 1)[0] for ln in pre]} != {list(_PREAMBLE)}"]
    heur = re.fullmatch(r"HEUR off=(-?\d+) on=(-?\d+) same=([01])", pre[0])
    heur2 = re.fullmatch(r"HEUR2 uso=2 idx=(-?\d+) same_as_off=([01])", pre[1])
    pol = re.fullmatch(r"POLICY mt_n_min=(\d+) N=(\d+) pol=([01])", pre[2])
    sup = pre[3] == "SUPPORTED off=0 on=0 pol=0 nul=0"
    pin = re.fullmatch(r"PIN idx=(\d+) ws=(\d+) name=(\S+)", pre[4])
    if not (heur and heur2 and pol and pin):
        return None, probs + [f"{name}: malformed HEUR/HEUR2/POLICY/PIN line"]
    if (heur[1] == heur[2]) != (heur[3] == "1") or (heur2[1] == heur[1]) != (heur2[2] == "1"):
        probs.append(f"{name}: HEUR/HEUR2 'same' flags contradict the indices")
    if pol[2] != plan["N"] or (int(pol[2]) > int(pol[1])) != (pol[3] == "1"):
        probs.append(f"{name}: POLICY {pre[2]!r} is not the planned N={plan['N']}")
    if not sup:
        probs.append(f"{name}: SUPPORTED {pre[3]!r}: an arm is unsupported")
    if pin[2] != "0":
        probs.append(f"{name}: workspace {pin[2]} bytes, but the planned launches are GSU 1 (no workspace)")
    if plan["si"] == "-1" and heur[1] != pin[1]:
        probs.append(f"{name}: heuristic cell pinned {pin[1]}, but the OFF heuristic picked {heur[1]}")
    bound = 1e-4 + 2.0 * _out_eps(plan["d"])
    valid = [re.fullmatch(r"VALID uso=(\d) maxerr_rel=(\S+) pass=([01])", ln) for ln in lines if ln.startswith("VALID")]
    if any(v is None for v in valid) or [v[1] for v in valid] != ["0", "1", "2"]:
        probs.append(f"{name}: VALID records are not exactly uso 0, 1, 2 in order")
    else:
        for v in valid:
            try:
                e = float(v[2])
            except ValueError:
                e = float("nan")
            if v[3] != "1" or not (math.isfinite(e) and 0.0 <= e <= bound):
                probs.append(f"{name}: VALID uso={v[1]} maxerr_rel={v[2]} pass={v[3]} (pass needs 0 <= maxerr <= {bound:.3g})")
    if lines[-1] != "DONE" or lines.count("DONE") != 1:
        probs.append(f"{name}: does not end with exactly one DONE")
    info = dict(lines=lines, idx=int(pin[1]), kernel=pin[3], preamble=tuple(pre) + tuple(v[0] for v in valid if v))
    return info, probs


def _le(hexbytes):
    return int("".join(reversed(hexbytes.split())), 16)


def _packet(lines, name, plan, kernel, tiles):
    """Check one TENSILE_DB=0x8040 launch packet; return (word, problems)."""
    probs = []
    count = collections.Counter()
    word, fields = None, {}
    for ln in lines:
        if ln.startswith("Running kernel: "):
            count["run"] += 1
            rk = re.fullmatch(r"Running kernel: (\S+)(?: \[MatchingTag: [\w:]+\])?", ln)
            if not rk or rk[1] != kernel:
                probs.append(f"{name}: a packet runs another kernel")
        elif ln.startswith("Kernel "):
            count["kernel"] += 1
            if ln[7:].strip() != kernel:
                probs.append(f"{name}: a packet launches another kernel")
        elif ln.startswith("StaggerUMapping: "):
            count["stagger"] += 1
            m = re.fullmatch(r"StaggerUMapping: (\d+), StaggerU: (\d+), StaggerUStrideShift: (\d+)", ln)
            fields["stagger"] = (m[2], m[3], m[1]) if m else None
        elif ln.startswith(" l("):
            count["grid"] += 1
            g = re.fullmatch(r" l\((\d+), 1, 1\) x g\((\d+), 1, 1\) = \((\d+), 1, 1\)", ln)
            if not g or int(g[2]) != tiles or int(g[1]) * int(g[2]) != int(g[3]):
                probs.append(f"{name}: launch grid {ln.strip()!r} is not {tiles} workgroups")
        elif ln.startswith("["):
            a = _ARG.fullmatch(ln)
            if not a or len(a[4].split()) != int(a[2]) - int(a[1]) + 1:
                probs.append(f"{name}: malformed argument line {ln[:60]!r}")
                continue
            count[a[3]] += 1
            if a[3] in ("gemm_count", "internalArgs", "internalArgs1", "numWorkGroups", "size_0", "size_1", "size_2",
                        "size_3") and (not a[5].isdigit() or _le(a[4]) != int(a[5])):
                probs.append(f"{name}: {a[3]} bytes {a[4]} disagree with the value {a[5]}")
            fields[a[3]] = a[4] if a[3] == "alpha" else a[5]
            if a[3] == "internalArgs":
                word = f"0x{_le(a[4]):08x}"
        elif not ln.startswith(_PACKET_LINES):
            probs.append(f"{name}: unexpected line in a launch packet {ln[:60]!r}")
    for key in ("run", "kernel", "stagger", "grid", "gemm_count", "internalArgs", "numWorkGroups", "size_0", "size_1",
                "size_2", "size_3", "alpha"):
        if count[key] != 1:
            probs.append(f"{name}: a packet has {count[key]} '{key}' records, not one")
    want = {"gemm_count": "1", "numWorkGroups": str(tiles), "size_0": plan["M"], "size_1": plan["N"], "size_2": "1",
            "size_3": plan["K"], "alpha": ALPHA_BYTES}
    for key, value in want.items():
        if fields.get(key) != value:
            probs.append(f"{name}: packet {key} = {fields.get(key)!r}, planned {value!r}")
    if word is not None and fields.get("stagger") != _decode_word(word):
        probs.append(f"{name}: printed StaggerU/shift/mapping {fields.get('stagger')} do not decode from {word}")
    return word, probs


def _probe_packets(info, name, plan, tiles):
    """Words of the six launches of a probe log, in order: validation uso 0, 1, 2 (one packet before each VALID),
    then PROBE_OFF, PROBE_ON, PROBE_COL (one packet each). Every packet is checked by _packet."""
    probs, events = [], []
    for ln in info["lines"][1:]:
        head = ln.split(" ", 1)[0]
        if ln.startswith("Running kernel: "):
            events.append(["P", ln])
        elif head in _PREAMBLE:
            events.append(["PRE"])
        elif ln.startswith("VALID ") or ln in ("PROBE_OFF", "PROBE_ON", "PROBE_COL", "DONE"):
            events.append([head])
        elif events and events[-1][0] == "P":
            events[-1].append(ln)
        elif not ln.startswith("loaded code object "):
            probs.append(f"{name}: unexpected line outside a launch packet {ln[:60]!r}")
    kinds = [e[0] for e in events]
    want = ["PRE"] * 5 + ["P", "VALID", "P", "VALID", "P", "VALID", "PROBE_OFF", "P", "PROBE_ON", "P", "PROBE_COL", "P",
                          "DONE"]
    if kinds != want:
        return None, probs + [f"{name}: launch/marker sequence {kinds} != one packet per validation and probe launch"]
    words = []
    for e in events:
        if e[0] == "P":
            w, pr = _packet(e[1:], name, plan, info["kernel"], tiles)
            probs += pr
            words.append(w)
    return words, probs


def _time_rounds(info, name, rounds):
    """Per-round arm means: the exact line sequence header, preamble, 3 VALID, CAL, rounds x 8 BLK in (round, slot)
    order with the palindrome labels, DONE (codex-review-2 07:12: no reordered, missing or extra line)."""
    lines = info["lines"]
    want = ["#"] + list(_PREAMBLE) + ["VALID"] * 3 + ["CAL"] + ["BLK"] * (rounds * 8) + ["DONE"]
    if [ln.split(" ", 1)[0] for ln in lines] != want:
        return None, [f"{name}: line sequence is not header, preamble, 3 VALID, CAL, {rounds}x8 BLK, DONE"]
    cal = re.fullmatch(r"CAL iters=(\d+) est_us=(\S+)", lines[9])
    try:
        est = float(cal[2]) if cal else float("nan")
    except ValueError:
        est = float("nan")
    if not cal or not (3 <= int(cal[1]) <= 5000) or not (math.isfinite(est) and est > 0):
        return None, [f"{name}: calibration {lines[9]!r} is not 3..5000 iterations of a positive time"]
    probs, blk, host, seq = [], [], 0.0, []
    for i, ln in enumerate(lines[10:10 + rounds * 8]):
        r, p = divmod(i, 8)
        f = ln.split()
        try:
            ok = len(f) == 6 and int(f[1]) == r and int(f[2]) == p and f[3] == INPROC_SLOTS[p]
            us, hu = float(f[4]), float(f[5])
        except (ValueError, IndexError):
            ok, us, hu = False, float("nan"), float("nan")
        if not ok:
            return None, [f"{name}: BLK line {i} {ln[:40]!r} is not round {r} slot {p} ({INPROC_SLOTS[p]})"]
        if not (math.isfinite(us) and us > 0 and math.isfinite(hu) and hu >= 0):
            return None, [f"{name}: round {r} slot {p} has no valid time ({f[4]}, {f[5]})"]
        if p == 0:
            blk.append([])
        blk[-1].append(us)
        seq.append(f[4])
        host = max(host, hu / us)
    if host >= INPROC_HOST_BOUND:
        return None, [f"{name}: host-bound block (host/GPU time {host:.2f} >= {INPROC_HOST_BOUND})"]
    out = [dict(off=(b[0] + b[7]) / 2, on=(b[1] + b[6]) / 2, x=(b[2] + b[5]) / 2, nul=(b[3] + b[4]) / 2) for b in blk]
    return dict(rounds=out, host=host, fingerprint=tuple(seq)), probs


def _ratio(a, b):
    return 100.0 * ((1.0 + a / 100.0) / (1.0 + b / 100.0) - 1.0)


def inproc(args):
    rec = json.loads(Path(args.record).read_text())
    pred = {c["cell"]: c for c in rec["predicted"]["cells"]}
    d = Path(args.dir)
    with open(d / "cells.csv", newline="") as f:
        cells = list(csv.DictReader(f))
    problems, runs, seen = [], collections.defaultdict(list), {}
    if args.rounds < INPROC_MIN_ROUNDS or args.reps < 2:
        problems.append(f"--rounds {args.rounds} < {INPROC_MIN_ROUNDS} or --reps {args.reps} < 2")
    if sorted(c["name"] for c in cells) != sorted(pred):
        problems.append(f"cells.csv {sorted(c['name'] for c in cells)} != the record's predicted cells")
    planned = {}
    for c in cells:
        cell = c["name"]
        if cell not in pred:
            continue
        p = pred[cell]
        pl = _plan(p)
        row = (c["a_type"], c["b_type"], c["d_type"], c["N_out"], c["tokens"], c["K"], c["solution_index"])
        if pl["idx"] is None or row != _dims_of(pl):
            problems.append(f"{cell}: cells.csv {row} != the record's planned problem {_dims_of(pl)}")
            continue
        base = (cell, pl["M"], pl["K"], pl["N"], pl["a"], pl["b"], pl["d"], pl["si"], str(args.rounds))
        sol = pl["idx"]
        planned[cell] = sol
        pins = set()
        for lib in ("e1", "col"):
            name = f"probe_{cell}_{lib}.txt"
            info, pr = _harness_log(d / name, base + (lib, None, "probe"), pl)
            problems += pr
            if info is None:
                continue
            pins.add((info["idx"], info["kernel"]))
            mt = re.search(r"_MT(\d+)x(\d+)x\d+_", info["kernel"])
            if not mt:
                problems.append(f"{name}: no macro tile in the pinned kernel name")
                continue
            tiles = -(-int(pl["M"]) // int(mt[1])) * -(-int(pl["N"]) // int(mt[2]))
            w, pr = _probe_packets(info, name, pl, tiles)
            problems += pr
            x = p["word_e1"] if lib == "e1" else p["word_col"]
            if w is not None and w != [p["word_off"], WORD_ON, x] * 2:
                problems.append(f"{name}: launches {w}, predicted OFF {p['word_off']}, ON {WORD_ON}, uso 2 {x} "
                                f"(validation, then probe)")
            pre = {info["preamble"]}
            for rep in range(1, args.reps + 1):
                tname = f"time_{cell}_{lib}_r{rep}.txt"
                tinfo, pr = _harness_log(d / tname, base + (lib, str(rep), "time"), pl)
                problems += pr
                if tinfo is None:
                    continue
                pins.add((tinfo["idx"], tinfo["kernel"]))
                pre.add(tinfo["preamble"])
                t, pr = _time_rounds(tinfo, tname, args.rounds)
                problems += pr
                if t is not None:
                    if t["fingerprint"] in seen:
                        problems.append(f"{tname}: same timings as {seen[t['fingerprint']]} (one process logged twice)")
                    seen.setdefault(t["fingerprint"], tname)
                    runs[cell].append(dict(lib=lib, rep=rep, rounds=t["rounds"], host=t["host"]))
            if len(pre) != 1:
                problems.append(f"{cell} {lib}: selection/validation records differ between processes of one library")
        if len(pins) != 1 or next(iter(pins))[0] != sol:
            problems.append(f"{cell}: pinned solutions/kernels {sorted(i for i, _k in pins)} != one solution {sol}")
            continue
        kernel = next(iter(pins))[1]
        for arm in ("OFF", "COL", "E1"):
            dg, why = _gate_strict(Path(args.gate_dir) / f"gate_col_{cell}_{arm}.txt", cell, arm, pl, kernel)
            if dg is None:
                problems.append(f"gate: {cell} {arm}: {why}")
            elif arm != "OFF" and not why:
                problems.append(f"gate: {cell} {arm} column clause FAILS")
    if problems:
        print(f"REJECTED: {len(problems)} problem(s); nothing written (exit 1)", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        return 1
    med = st.median
    out_rows, run_rows = [], []
    for c in cells:
        cell, p = c["name"], pred[c["name"]]
        by = {"e1": [], "col": []}
        for r in runs[cell]:
            xs = [100.0 * (q["x"] / q["off"] - 1.0) for q in r["rounds"]]
            ons = [100.0 * (q["on"] / q["off"] - 1.0) for q in r["rounds"]]
            nuls = [100.0 * (q["nul"] / q["off"] - 1.0) for q in r["rounds"]]
            s = dict(dx=med(xs), don=med(ons), dnul=med(nuls), floor=med(abs(v) for v in nuls),
                     off_us=med(q["off"] for q in r["rounds"]), host=r["host"])
            by[r["lib"]].append(s)
            run_rows.append(dict(cell=cell, lib=r["lib"], rep=r["rep"], rounds=len(r["rounds"]),
                                 off_us=round(s["off_us"], 3), x_vs_off_pct=round(s["dx"], 3),
                                 on_vs_off_pct=round(s["don"], 3), nul_vs_off_pct=round(s["dnul"], 3),
                                 inproc_floor_pct=round(s["floor"], 3), host_ratio=round(s["host"], 3)))
        e1, col = by["e1"], by["col"]
        f_in = med(s["floor"] for s in e1 + col)
        f_rep = med(abs(_ratio(a["dx"], b["dx"])) for grp in (e1, col)
                    for i, a in enumerate(grp) for b in grp[i + 1:])
        f_x = med(abs(_ratio(a["don"], b["don"])) for a in e1 for b in col)
        floor = max(f_in, f_rep, f_x)
        tol = max(floor, 0.3)
        e1_off, col_off = med(s["dx"] for s in e1), med(s["dx"] for s in col)
        e1_col = med(_ratio(a["dx"], b["dx"]) for a in e1 for b in col)
        on_off = med(s["don"] for s in e1 + col)
        cls = p["cls"]
        exact = 100.0 * (1.0 / (1.0 + col_off / 100.0) - 1.0)
        if cls == "over" and isinstance(p["pred_e1_vs_col_pct"], str):  # pin 10614: E1 gives back COL's gain
            v1, v2 = abs(e1_off) <= tol, e1_col > tol
            pv2 = "E1/COL > +tol (E1 gives back the COL gain)"
        elif cls == "over":
            v1, v2 = abs(e1_off) <= tol, abs(e1_col - exact) <= tol
            pv2 = f"{exact:+.2f}% = 100*(1/(1+COL/OFF)-1) +- tol"
        elif cls == "under":
            v1, v2 = abs(e1_off - col_off) <= tol, abs(e1_col) <= tol
            pv2 = "within +- tol (identical word)"
        else:
            v1, v2 = abs(e1_off) <= tol, abs(e1_col) <= tol
            pv2 = "within +- tol (identical word)"
        out_rows.append(dict(
            cell=cell, cls=cls, solution=planned[cell], runs_e1=len(e1), runs_col=len(col),
            off_us=round(med(s["off_us"] for s in e1 + col), 3),
            f_in_pct=round(f_in, 3), f_rep_pct=round(f_rep, 3), f_x_pct=round(f_x, 3), tol_pct=round(tol, 3),
            col_vs_off_pct=round(col_off, 3), e1_vs_off_pct=round(e1_off, 3), e1_vs_col_pct=round(e1_col, 3),
            on_vs_off_pct=round(on_off, 3),
            col_vs_off_reps=" ".join(f"{s['dx']:+.2f}" for s in col),
            e1_vs_off_reps=" ".join(f"{s['dx']:+.2f}" for s in e1),
            pred_e1_vs_off=p["pred_e1_vs_off"], verdict_e1_vs_off="HELD" if v1 else "FALSIFIED",
            pred_e1_vs_col=pv2, verdict_e1_vs_col="HELD" if v2 else "FALSIFIED",
            word_off=p["word_off"], word_col=p["word_col"], word_e1=p["word_e1"]))
    print(f"{'cell':<26} {'cls':<6} {'tol':>6} {'f_in':>6} {'f_rep':>6} {'f_x':>6} {'COL/OFF':>8} {'E1/OFF':>8} "
          f"{'E1/COL':>8} {'ON/OFF':>8}  E1/OFF    E1/COL")
    for r in out_rows:
        print(f"{r['cell']:<26} {r['cls']:<6} {r['tol_pct']:>5.2f}% {r['f_in_pct']:>5.2f}% {r['f_rep_pct']:>5.2f}% "
              f"{r['f_x_pct']:>5.2f}% {r['col_vs_off_pct']:>+7.2f}% {r['e1_vs_off_pct']:>+7.2f}% "
              f"{r['e1_vs_col_pct']:>+7.2f}% {r['on_vs_off_pct']:>+7.2f}%  {r['verdict_e1_vs_off']:<9} "
              f"{r['verdict_e1_vs_col']}")
    five = [r for r in out_rows if r["cell"].startswith(("fp8-kv512", "h10132"))]
    if len(five) == 5:
        gm = lambda k: 100.0 * (math.exp(sum(math.log1p(r[k] / 100.0) for r in five) / 5) - 1.0)  # noqa: E731
        print(f"five active repairs: GM COL/OFF {gm('col_vs_off_pct'):+.2f}%, GM E1/OFF {gm('e1_vs_off_pct'):+.2f}% "
              f"(predicted about +2.96%)")
    if args.intervals_out:
        # Descriptive bounds added after codex-review-2 07:12 (not verdicts): per-process order statistics.
        # Ranks k..n+1-k of n iid process medians cover the population median with probability
        # 1 - 2 P(Bin(n, 1/2) <= k-1) (k = 2, n = 9: 96.09%), not corrected for the post-hoc extension.
        # E1/COL matched = e1 rep i vs col rep i (adjacent in time); order = which library ran first in that
        # rep (bench/gfx1201/uso_col_parity_inproc.sh: e1 first iff (cell index + rep) is even).
        k = 2
        n = args.reps
        cover = 1.0 - 2.0 * sum(math.comb(n, j) for j in range(k)) / 2 ** n
        rows_i = []
        for ci, c in enumerate(cells):
            cell = c["name"]
            by = {lib: {r["rep"]: r for r in run_rows if r["cell"] == cell and r["lib"] == lib} for lib in ("e1", "col")}
            e1v = sorted(by["e1"][i]["x_vs_off_pct"] for i in range(1, n + 1))
            colv = sorted(by["col"][i]["x_vs_off_pct"] for i in range(1, n + 1))
            matched = {i: _ratio(by["e1"][i]["x_vs_off_pct"], by["col"][i]["x_vs_off_pct"]) for i in range(1, n + 1)}
            first = {i: ("e1" if (ci + i) % 2 == 0 else "col") for i in range(1, n + 1)}
            mv = sorted(matched.values())
            rows_i.append(dict(
                cell=cell, n=n, ranks=f"{k}..{n + 1 - k}", nominal_coverage=round(cover, 4),
                e1_vs_off_lo=round(e1v[k - 1], 3), e1_vs_off_hi=round(e1v[n - k], 3),
                col_vs_off_lo=round(colv[k - 1], 3), col_vs_off_hi=round(colv[n - k], 3),
                e1_vs_col_matched_median=round(st.median(mv), 3), e1_vs_col_matched_lo=round(mv[k - 1], 3),
                e1_vs_col_matched_hi=round(mv[n - k], 3),
                e1_vs_col_e1_first=round(st.median(v for i, v in matched.items() if first[i] == "e1"), 3),
                e1_vs_col_col_first=round(st.median(v for i, v in matched.items() if first[i] == "col"), 3)))
        with open(args.intervals_out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows_i[0]))
            w.writeheader()
            w.writerows(rows_i)
        print(f"wrote {args.intervals_out}")
    for path, rows in ((args.out, out_rows), (args.runs_out, run_rows)):
        if path:
            with open(path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
            print(f"wrote {path}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("population")
    p.add_argument("--logic-root", default=str(LOGIC))
    p.add_argument("--arch", default="gfx1201")
    p.add_argument("--out")
    p.add_argument("--summary")
    p.set_defaults(fn=population)
    p = sub.add_parser("rule")
    for name in ("M", "N", "BATCH", "K", "MT0", "MT1", "DEPTHU", "SU", "MAPPING", "SHIFT"):
        p.add_argument(name, type=int)
    p.add_argument("--gsu", type=int, default=1)
    p.set_defaults(fn=rule)
    p = sub.add_parser("selfcheck")
    p.set_defaults(fn=selfcheck)
    p = sub.add_parser("report")
    p.add_argument("--ab", required=True)
    p.add_argument("--kernels", required=True)
    p.add_argument("--args", required=True)
    p.add_argument("--gate-dir", required=True)
    p.add_argument("--record", required=True)
    p.add_argument("--out")
    p.add_argument("--export-reducer")
    p.add_argument("--reps", type=int, default=4, help="planned reps per cell (uso_col_parity_ab.sh REPEATS)")
    p.set_defaults(fn=report)
    p = sub.add_parser("inproc")
    p.add_argument("--dir", required=True)
    p.add_argument("--gate-dir", required=True)
    p.add_argument("--record", required=True)
    p.add_argument("--rounds", type=int, default=15)
    p.add_argument("--reps", type=int, default=3)
    p.add_argument("--out")
    p.add_argument("--runs-out")
    p.add_argument("--intervals-out", help="descriptive per-process rank intervals (added after codex-review-2 07:12)")
    p.set_defaults(fn=inproc)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
