#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: uso_col_parity.py population [--logic-root DIR] [--arch gfx1201] [--out CSV] [--summary MD]
       uso_col_parity.py rule M N BATCH K MT0 MT1 DEPTHU SU MAPPING SHIFT [--gsu G]
       uso_col_parity.py selfcheck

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
import math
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
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
