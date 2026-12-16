#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: fe3_devtime.py --bench BIN --cells cellsNNN.txt --meta RUN/meta.csv --out-dir DIR [--only 2,5] [--arms inc,sk3,sk4,sk4_ws] [--hot 500] [--cold 50] [--rounds 2]

Device time vs host time of the same calls (feature-enable phase 3, notes/feature-enable.md
section 12, Task 3). For each cell and arm (solution index and UID from a fe2_run.py
meta.csv; the bench listing must match), one hipblaslt-bench call under
`rocprofv3 --kernel-trace`: the GEMM kernel's dispatches (kernel symbol = the listing's)
give the mean active time sum(end-start)/n over the HOT dispatches (the first
`cold` are dropped), and every OTHER kernel dispatched in the call is counted by
name, so an extra launch (e.g. a workspace or flag reset) is visible. The bench's own
`us` (host-timed, per call, under the profiler) is printed alongside; it is not the
unprofiled timing. Arms alternate A B ... B A per round. CSV on stdout.
"""
import argparse
import csv
import os
import re
import statistics as st
import subprocess
import sys
from collections import Counter
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--cells", required=True)
    ap.add_argument("--meta", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--arms", default="inc,sk3,sk4,sk4_ws")
    ap.add_argument("--hot", type=int, default=500)
    ap.add_argument("--cold", type=int, default=50)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--common", default="--rotating 512 --workspace 134217728")
    a = ap.parse_args()
    out = Path(a.out_dir)
    if out.exists():
        sys.exit(f"{out} exists: use a fresh --out-dir")
    out.mkdir(parents=True)
    only = {x for x in a.only.split(",") if x}
    arms = a.arms.split(",")
    meta = {r["cell"]: r for r in csv.DictReader(open(a.meta))}
    w = csv.writer(sys.stdout)
    w.writerow(["cell", "arm", "round", "index", "n_gemm", "n_hot", "dev_mean_us", "dev_median_us",
                "dev_min_us", "host_us", "other_kernels"])
    for line in open(a.cells):
        f = line.rstrip("\n").split("|")
        cell, args = f[0], f[1]
        if not args or (only and cell not in only) or cell not in meta:
            continue
        m = meta[cell]
        for rnd in range(a.rounds):
            order = arms + arms[::-1] if rnd % 2 == 0 else arms[::-1] + arms
            for pos, arm in enumerate(order):
                idx, uid = m.get(f"{arm}_index", ""), m.get(f"{arm}_uid", "")
                if not idx or not uid:
                    print(f"# cell {cell} {arm}: no index/UID in meta", file=sys.stderr)
                    continue
                d = out / f"c{cell}_{arm}_r{rnd}_p{pos}"
                cmd = ["/opt/rocm/bin/rocprofv3", "--kernel-trace", "--output-format", "csv",
                       "-d", str(d), "-o", "run", "--", a.bench, *args.split(), *a.common.split(),
                       "--algo_method", "index", "--solution_index", idx, "-i", str(a.hot),
                       "-j", str(a.cold), "--print_kernel_info"]
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
                (out / f"c{cell}_{arm}_r{rnd}_p{pos}.log").write_text(p.stdout + "\n" + p.stderr)
                gi = re.findall(r"--Solution index:\s*(\d+)", p.stdout)
                gu = re.findall(r"--Solution UID:\s*(\S+)", p.stdout)
                kern = re.findall(r"--kernel name:\s*(\S+)", p.stdout)
                if p.returncode or gi != [idx] or gu != [uid] or len(kern) != 1:
                    print(f"# cell {cell} {arm}: refused (rc={p.returncode} index={gi} uid={gu})",
                          file=sys.stderr)
                    continue
                hdr = [ln for ln in p.stdout.splitlines() if re.match(r"^\s*\[0\]:", ln)]
                host = ""
                if len(hdr) == 1:
                    lines = p.stdout.splitlines()
                    i = lines.index(hdr[0])
                    keys = hdr[0].split(":", 1)[1].split(",")
                    vals = lines[i + 1].strip().split(",")
                    if len(keys) == len(vals) and "us" in keys:
                        host = vals[keys.index("us")]
                files = list(d.rglob("*kernel_trace.csv"))
                if len(files) != 1:
                    print(f"# cell {cell} {arm}: {len(files)} trace files", file=sys.stderr)
                    continue
                gemm, other = [], Counter()
                for r in csv.DictReader(open(files[0])):
                    name = r["Kernel_Name"].split("(")[0].strip()
                    dur = int(r["End_Timestamp"]) - int(r["Start_Timestamp"])
                    if name == kern[0]:
                        gemm.append((int(r["Start_Timestamp"]), dur))
                    else:
                        other[name[:60]] += 1
                gemm.sort()
                hot = [dur for _, dur in gemm[a.cold:]] if len(gemm) > a.cold else []
                if not hot:
                    print(f"# cell {cell} {arm}: {len(gemm)} GEMM dispatches", file=sys.stderr)
                    continue
                w.writerow([cell, arm, rnd, idx, len(gemm), len(hot),
                            round(sum(hot) / len(hot) / 1000.0, 4), round(st.median(hot) / 1000.0, 4),
                            round(min(hot) / 1000.0, 4), host,
                            ";".join(f"{k}x{v}" for k, v in sorted(other.items()))])
                sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
