#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: fe3_xcc.py --bench BIN --args "BENCH ARGS" --arm NAME:INDEX:UID [--arm ...] --cap G [--cap ...] --out-dir DIR [--counter SQ_INSTS_VALU_MFMA_MOPS_F8]

Device-side count of the work each XCD did in one launch (feature-enable phase 3,
notes/feature-enable.md section 12): rocprofv3 collects one SQ counter selected per
XCC (rocprofiler-sdk derived counters, DIMENSION_XCC) plus SQ_WAVES per XCC, for
each arm (solution index, UID checked in the bench listing) and each
TENSILE_PERSISTENT_MAX_CUS cap. One bench call (-i 1 -j 0) per (arm, cap).
Prints one CSV row per profiled dispatch of the arm's kernel: cap, arm, dispatch,
waves per XCC, counter per XCC. Run on the GPU node with HIP_VISIBLE_DEVICES set.
"""
import argparse
import csv
import os
import re
import subprocess
import sys
from pathlib import Path

XCC = 8


def counters_yaml(counter, arch):
    lines = ["rocprofiler-sdk:", "  counters-schema-version: 1", "  counters:"]
    for base, tag in ((counter, "C"), ("SQ_WAVES", "W")):
        for q in range(XCC):
            lines += [f"  - name: PT_{tag}_X{q}",
                      f"    description: {base} on XCC {q}",
                      "    properties: []",
                      "    definitions:",
                      f"    - architectures: [{arch}]",
                      f"      expression: reduce(select({base},[DIMENSION_XCC=[{q}]]),sum)"]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--args", required=True)
    ap.add_argument("--arm", action="append", required=True, help="NAME:INDEX:UID")
    ap.add_argument("--cap", action="append", required=True, type=int)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--counter", default="SQ_INSTS_VALU_MFMA_MOPS_F8")
    ap.add_argument("--arch", default="gfx942")
    ap.add_argument("--common", default="--rotating 512 --workspace 134217728")
    a = ap.parse_args()
    out = Path(a.out_dir)
    if out.exists():
        sys.exit(f"{out} exists: use a fresh --out-dir")
    out.mkdir(parents=True)
    ypath = out / "xcc_counters.yaml"
    ypath.write_text(counters_yaml(a.counter, a.arch))
    names = [f"PT_{t}_X{q}" for t in ("C", "W") for q in range(XCC)]
    w = csv.writer(sys.stdout)
    w.writerow(["cap", "arm", "index", "dispatch", "kernel"] + names)
    for cap in a.cap:
        for spec in a.arm:
            arm, idx, uid = spec.split(":")
            d = out / f"G{cap}_{arm}"
            env = dict(os.environ, TENSILE_PERSISTENT_MAX_CUS=str(cap))
            cmd = ["/opt/rocm/bin/rocprofv3", "-E", str(ypath), "--pmc", *names,
                   "--output-format", "csv", "-d", str(d), "-o", "run", "--",
                   a.bench, *a.args.split(), *a.common.split(), "--algo_method", "index",
                   "--solution_index", idx, "-i", "1", "-j", "0", "--print_kernel_info"]
            p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=900)
            (d.parent / f"G{cap}_{arm}.log").write_text(p.stdout + "\n" + p.stderr)
            got_idx = re.findall(r"--Solution index:\s*(\d+)", p.stdout)
            got_uid = re.findall(r"--Solution UID:\s*(\S+)", p.stdout)
            kern = re.findall(r"--kernel name:\s*(\S+)", p.stdout)
            if p.returncode or got_idx != [idx] or got_uid != [uid] or len(kern) != 1:
                print(f"# {arm} G{cap}: refused (rc={p.returncode}, index {got_idx}, uid {got_uid})",
                      file=sys.stderr)
                continue
            files = list(d.rglob("*counter_collection.csv"))
            if len(files) != 1:
                print(f"# {arm} G{cap}: {len(files)} counter files", file=sys.stderr)
                continue
            per = {}
            for r in csv.DictReader(open(files[0])):
                if r["Kernel_Name"].split("(")[0].strip() != kern[0]:
                    continue
                per.setdefault(r["Dispatch_Id"], {})[r["Counter_Name"]] = r["Counter_Value"]
            for disp, vals in sorted(per.items(), key=lambda kv: int(kv[0])):
                if set(vals) != set(names):
                    print(f"# {arm} G{cap} dispatch {disp}: missing counters", file=sys.stderr)
                    continue
                w.writerow([cap, arm, idx, disp, kern[0][:40]] + [vals[n] for n in names])
    return 0


if __name__ == "__main__":
    sys.exit(main())
