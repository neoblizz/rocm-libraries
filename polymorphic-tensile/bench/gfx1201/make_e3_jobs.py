#!/usr/bin/env python3
"""Generate the E3 job list (channel-camping mechanism + numMT_K=64 boundary + null controls).

Usage: make_e3_jobs.py > jobs_e3.csv

Every job pins the same solution (SOLUTION, default 10421 = the gfx1201 heuristic's pick for
TN fp16 4096x4096: MT96x128x64, StaggerU 32, StaggerUMapping 0, StaggerUStride 256). Pinning
matters: the whole point of E3 is to vary the stagger with the kernel held fixed, and the
heuristic would otherwise switch tiles as K changes and confound the two effects (exactly the
confound notes/baseline-gfx1201.md flagged in its determinism section).

With DepthU = 64 and bpe = 2, StaggerUStride 256 gives staggerStrideShift = log2(256/128) = 1.
numMT_K = K / DepthU = K / 64, so origami's "refuse to stagger above numMT_K 64" rule puts its
boundary at K = 4096; K = 4224 is numMT_K = 66, just the other side of it.

The device-side clamp (KernelWriterAssembly.py:8508-8517, modelled in tools/staggeru_effective.py)
halves the stagger while loop_counter < (cur << shift). At K = 64, loop_counter = 1 < 2, so the
stagger is clamped all the way to 0: that is the Class-0 null control, which must show no time
difference and no bit difference between the arms.
"""
import csv
import sys

SOLUTION = "10421"
DTYPE, TA, TB = "f16_r", "T", "N"
M = N = "4096"

rows = []


def add(group, arm, k, env, solution=SOLUTION, m=M, n=N):
    rows.append({
        "job_id": f"{group}_{arm}_K{k}",
        "arm": arm, "group": f"{group}_K{k}" if group != "shift" else group,
        "M": m, "N": n, "K": str(k), "batch": "1",
        "dtype": DTYPE, "transA": TA, "transB": TB,
        "env": env, "solution_index": solution,
    })


# --- E3a: stagger curve vs K, same kernel throughout -------------------------------
# K=4096 is numMT_K=64 (origami's boundary); 4224 is numMT_K=66 (origami refuses).
# 8192/16384 are clean powers of two (the camping story's best case);
# 8128 = 8192-64 is the "not a clean power of two" control.
for k in (1024, 2048, 4096, 4224, 8128, 8192, 16384):
    for su in (0, 2, 8, 32):
        add("kcurve", f"su{su}", k, f"TENSILE_FIXED_STAGGERU={su}")

# --- E3b: stride-shift sweep at the most camping-prone shape -----------------------
# One "click" of the stagger is DepthU*bpe << shift = 128 B << shift.
# shift 1 is what ships (SUS256); shift 0 is the 128 B click origami recommends
# (its L2_CACHE_LINE_BYTES = 128); shift 2/3 are 512 B / 1024 B.
for shift in (0, 1, 2, 3):
    rows.append({
        "job_id": f"shift_s{shift}", "arm": f"shift{shift}", "group": "shift",
        "M": M, "N": N, "K": "8192", "batch": "1",
        "dtype": DTYPE, "transA": TA, "transB": TB,
        "env": f"TENSILE_FIXED_STAGGERU=32 TENSILE_FIXED_STAGGERU_STRIDE_SHIFT={shift}",
        "solution_index": SOLUTION,
    })

# --- E3c: Class-0 null control -----------------------------------------------------
# K=64 -> loop_counter=1 -> clamped to 0 no matter what StaggerU says. The two arms must be
# indistinguishable; if they are not, the clamp model behind the 26.2% Class-0 exclusion is wrong.
for su in (0, 32):
    add("null", f"su{su}", 64, f"TENSILE_FIXED_STAGGERU={su}")
# A second inert point, in the other inert cluster (K in [256,512)): loop_counter=4 < 32<<1,
# halves to cur=2 (4 >= 2<<1 stops there) -- NOT fully inert, so this one is a weak control and
# is labelled separately.
for su in (0, 32):
    add("nearnull", f"su{su}", 256, f"TENSILE_FIXED_STAGGERU={su}")

w = csv.DictWriter(sys.stdout, fieldnames=[
    "job_id", "arm", "group", "M", "N", "K", "batch", "dtype", "transA", "transB",
    "env", "solution_index"])
w.writeheader()
for r in rows:
    w.writerow(r)
