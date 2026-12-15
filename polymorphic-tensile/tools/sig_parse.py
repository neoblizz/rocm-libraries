#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: sig_parse.py <LIST-file>... [--csv OUT.csv] [--group]

Parses TensileLite solution names (as emitted by bench/gfx1201/invariance_harness --list, lines
"LIST <index> <ws> <solution_name> <kernel_name>") into the summation-order signature fields that
the batch-invariance study cares about, and optionally groups solutions by signature.

Token meanings are read from the generator, not guessed
(projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Naming.py):
  MT<MacroTile0>x<MacroTile1>x<DepthU>   Naming.py:299-300  -- note DepthU is the THIRD field
  MI<MIBlock0>x<MIBlock1>x<MatrixInstB>  Naming.py:300-305  -- MatrixInstK is NOT in the name
  WG<x>_<y>_<z>                          WorkGroup; z is LocalSplitU (or WaveSplitK when
                                         LocalSplitU==1 and z>1) -- see ContractionSolution.cpp:6931
  GSU<n>                                 GlobalSplitU
  GSUA<MB|SB|...>                        GlobalSplitUAlgorithm, abbreviated by initials
  SU<n> SUM<n> SUS<n>                    StaggerU / StaggerUMapping / StaggerUStride
  TPS<N|SK|DP>                           TileProcessingStrategy ("None"/"StreamK"/"DataParallel"),
                                         abbreviated by initials (Naming.py getParameterNameAbbreviation)
  IU<n>                                  InnerUnroll
  WS<n>                                  WavefrontSize
The leading _<X><Y><Z>_ group (e.g. HHS) is the problem type's in/out/compute datatype triple.
"""
import re
import sys
import csv
import collections

TOK = {
    "mt": re.compile(r"_MT(\d+)x(\d+)x(\d+)_"),
    "mi": re.compile(r"_MI(\d+)x(\d+)x(\d+)_"),
    "wg": re.compile(r"_WG(\d+)_(\d+)_(\d+)"),
    # GSUn1 is GlobalSplitU = -1, i.e. "auto": calculateAutoGSU resolves it per launch from the
    # problem size, so its effective reduction order is M-dependent. Capturing it as the literal
    # "n1" rather than dropping it is what lets the policy exclude it (hypothesis H3).
    "gsu": re.compile(r"_GSU(n?\d+)_"),
    "gsua": re.compile(r"_GSUA([A-Z]+)_"),
    "su": re.compile(r"_SU(\d+)_"),
    "sum": re.compile(r"_SUM(\d+)_"),
    "sus": re.compile(r"_SUS(\d+)_"),
    "tps": re.compile(r"_TPS([A-Z]+)_"),
    "iu": re.compile(r"_IU(\d+)_"),
    "ws": re.compile(r"_WS(\d+)_"),
    "miwt": re.compile(r"_MIWT(\d+)_(\d+)_"),
}


def parse_name(name):
    """Return a dict of the summation-order-relevant fields, or None for a non-Tensile kernel."""
    s = "_" + name + "_"
    out = {"name": name, "family": "Cijk" if name.startswith("Cijk") else "other"}
    if out["family"] != "Cijk":
        # wvSplitK and other handwritten kernels carry no parameter encoding at all
        # (Naming.py:200-207: a custom kernel's stamped name IS the whole name).
        return out
    for key, rx in TOK.items():
        m = rx.search(s)
        if not m:
            out[key] = None
            continue
        g = m.groups()
        out[key] = g[0] if len(g) == 1 else tuple(g)
    out["mt0"], out["mt1"], out["depthu"] = (
        tuple(int(x) for x in out["mt"]) if out["mt"] else (None, None, None)
    )
    out["mi"] = "x".join(out["mi"]) if out["mi"] else None
    out["lsu"] = int(out["wg"][2]) if out["wg"] else None
    out["wg"] = "_".join(out["wg"]) if out["wg"] else None
    out["miwt"] = "_".join(out["miwt"]) if out["miwt"] else None
    for k in ("su", "sum", "sus", "iu", "ws"):
        out[k] = int(out[k]) if out[k] is not None else None
    out["gsu"] = int(out["gsu"].replace("n", "-")) if out["gsu"] is not None else None
    dt = re.search(r"^Cijk_[A-Za-z]+_[A-Za-z]+_([A-Z0-9]+)_", name)
    out["dtype"] = dt.group(1) if dt else None
    return out


def signature(p):
    """The candidate summation-order signature (hypothesis H2).

    Deliberately EXCLUDES StaggerU: the batch-invariance policy runs with uniform summation
    order on, which clamps the resolved StaggerU to 0 for every generated kernel
    (ContractionSolution.cpp:7322-7334), so the shipped SU token does not describe the
    order actually executed. It also excludes macro-tile M/N, which is the thing the
    hypothesis predicts does NOT matter.
    """
    if p.get("family") != "Cijk":
        return ("NON-TENSILE", p["name"])
    return (
        p["dtype"],
        p["mi"],
        p["depthu"],
        p["lsu"],
        p["gsu"],
        p["gsua"],
        p["tps"],
        p["iu"],
        p["ws"],
    )


SIG_FIELDS = ["dtype", "mi", "depthu", "lsu", "gsu", "gsua", "tps", "iu", "ws"]


def read_list_file(path):
    rows = []
    with open(path) as f:
        for line in f:
            if not line.startswith("LIST "):
                continue
            parts = line.rstrip("\n").split(" ")
            if len(parts) < 5:
                continue
            idx, ws, sol = parts[1], parts[2], parts[3]
            rows.append((int(idx), int(ws), sol))
    return rows


def main(argv):
    files = [a for a in argv if not a.startswith("--")]
    out_csv = None
    if "--csv" in argv:
        out_csv = argv[argv.index("--csv") + 1]
        files = [f for f in files if f != out_csv]
    do_group = "--group" in argv

    recs = []
    for path in files:
        for idx, ws, sol in read_list_file(path):
            p = parse_name(sol)
            p["index"] = idx
            p["ws"] = ws if p.get("family") != "Cijk" else p.get("ws")
            p["workspace"] = ws
            p["src"] = path
            p["sig"] = signature(p)
            recs.append(p)

    if out_csv:
        cols = ["index", "src", "family", "mt0", "mt1", "depthu", "mi", "lsu", "gsu", "gsua",
                "tps", "iu", "ws", "miwt", "su", "sum", "sus", "dtype", "workspace", "name"]
        with open(out_csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for r in recs:
                w.writerow(r)
        print(f"wrote {out_csv} ({len(recs)} rows)")

    if do_group:
        g = collections.defaultdict(list)
        for r in recs:
            g[r["sig"]].append(r)
        print(f"{len(g)} distinct signatures over {len(recs)} solution records")
        print("  " + " | ".join(SIG_FIELDS) + " | n | distinct MT")
        for sig, rs in sorted(g.items(), key=lambda kv: -len(kv[1])):
            mts = sorted({(r.get("mt0"), r.get("mt1")) for r in rs})
            print(f"  {sig} | n={len(rs)} | MTs={len(mts)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
