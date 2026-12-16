#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_design.py [--out data/graph_mag_idset_gfx1201.csv] [--check]

Predeclare the DISJOINT identification set of session graph-mag (spec deliverable 1;
notes/graph-core.md section 11, step 5): gfx1201 problems that no evaluation menu (and no other
measurement in this project) uses, spread over the memory, transition and compute roofline
bands and the t16 and t128 token bands, on which stagger removal (add_node(USO,mode=1), the
su_removal family's edit) is measured and the three camping constants kappa_camp, rho0 and I0
are fitted, and nothing else.

Disjointness (fails closed, exit 1, on any overlap):
  * no ID problem (M, N, K) equals a problem in ANY csv under polymorphic-tensile/{data,bench,
    graph} that has M/N/K-like columns (graph/measurements.csv included: every evaluation menu);
  * stricter: no ID weight shape (M, K) appears in any of those files either, so an ID cell
    never shares the A operand (the streamed weight panel) with an evaluated cell.
Bands use the graph's own regime() (tools/graph_core.py): public-peak roofline rho, the token
band of N and the K band; nothing measured is read.

--check re-derives the list and fails if the committed file differs (bytes).
"""
import argparse
import csv
import glob
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402

PT = gc.PT
OUT = os.path.join(PT, "data", "graph_mag_idset_gfx1201.csv")

# Weight shapes (M = out_features, K = in_features; TN = PyTorch nn.Linear, notes/baseline-gfx1201.md
# "Layout mapping"), chosen from public model configs NOT used anywhere in this project, plus
# one synthetic square.  K*bpe mod 4096 B (the 16 x 256 B channel period of graph_core.ARCH)
# takes 1, 2, 4 and 8 row phases across the list, and K spans 1536..27648.
WEIGHTS = [
    ("qwen2.5-1.5b-gate", 8960, 1536),
    ("phi-2-up", 10240, 2560),
    ("llama3.2-3b-gate", 8192, 3072),
    ("gemma2-9b-gate", 14336, 3584),
    ("llama2-7b-gate", 11008, 4096),
    ("qwen2.5-14b-qo", 5120, 5120),
    ("qwen2.5-14b-gate", 13824, 5120),
    ("mistral-nemo-gate", 14336, 5120),
    ("synthetic-6144", 6144, 6144),
    ("starcoder2-15b-up", 24576, 6144),
    ("yi-34b-gate", 20480, 7168),
    ("llama3.2-3b-down", 3072, 8192),
    ("qwen2.5-1.5b-down", 1536, 8960),
    ("llama2-7b-down", 4096, 11008),
    ("qwen2.5-14b-down", 5120, 13824),
    ("qwen2.5-32b-down", 5120, 27648),
]
# (harness a:b:d types, graph dtype, graph dtypeB, bpe_d)
STRATA = {
    "f16": ("f16", "f16", "f16", "f16", "", 2),
    "bf16": ("bf16", "bf16", "bf16", "bf16", "", 2),
    "fp8": ("f8", "f8", "f32", "fp8", "", 4),
    "bf8": ("bf8", "bf8", "f32", "bf8", "", 4),
}
# The design (fixed before any measurement): f16 on every weight shape at four token counts
# (t16 memory, t128 memory, t128 transition, t512 transition), plus t2048 (compute) on every
# second shape and t64 (memory) on every fourth; fp8, bf16 and bf8 on subsets at the
# memory-band token counts (fp8 also at a transition one), so the low-bpe kernels the
# evaluation holds (fp8/bf8 rows) are represented.  K spans every k_band (1536..27648).
DESIGN = []
for i, (name, M, K) in enumerate(WEIGHTS):
    toks = [16, 128, 224, 448] + ([2048] if i % 2 == 0 else []) + ([64] if i % 4 == 1 else [])
    DESIGN += [(name, M, K, n, "f16") for n in toks]
for name, M, K in [WEIGHTS[i] for i in (0, 3, 6, 9, 12, 15)]:
    DESIGN += [(name, M, K, n, "fp8") for n in (16, 128, 448)]
for name, M, K in [WEIGHTS[i] for i in (2, 7, 10, 13)]:
    DESIGN += [(name, M, K, n, "bf16") for n in (16, 128)]
for name, M, K in [WEIGHTS[i] for i in (4, 8, 14)]:
    DESIGN += [(name, M, K, n, "bf8") for n in (16, 128)]

COLS = ["cell_id", "shape", "M", "N", "K", "batch", "a_type", "b_type", "d_type", "dtype",
        "dtypeB", "bpe_d", "layout", "rho", "rho_band", "token_band", "k_band"]


def used_problems():
    """(M, N, K) triples and (M, K) pairs of every csv in the project with M/N/K-like columns."""
    files = []
    for sub in ("data", "bench", "graph"):
        files += glob.glob(os.path.join(PT, sub, "**", "*.csv"), recursive=True)
    trip_cols = (("M", "N", "K"), ("m", "n", "k"), ("N_out", "tokens", "K"))
    probs, mk, n_files = set(), set(), 0
    for f in sorted(files):
        if os.path.abspath(f) == os.path.abspath(OUT) or "graph_mag" in os.path.basename(f):
            continue                                  # this session's own outputs
        with open(f, errors="replace") as fh:
            rd = csv.DictReader(fh)
            cols = rd.fieldnames or []
            trip = next((c for c in trip_cols if all(x in cols for x in c)), None)
            if not trip:
                continue
            n_files += 1
            for r in rd:
                try:
                    M, N, K = (int(float(r[x])) for x in trip)
                except (TypeError, ValueError):
                    continue
                probs.add((M, N, K))
                mk.add((M, K))
    return probs, mk, n_files


def rows():
    out = []
    for name, M, K, N, st in DESIGN:
        a, b, d, dt, dtb, bpe_d = STRATA[st]
        cell = {"arch": "gfx1201", "dtype": dt, "M": M, "N": N, "K": K, "batch": 1,
                "bpe_d": bpe_d}
        rg = gc.regime(cell)
        out.append({"cell_id": f"id-{st}-{M}x{N}x{K}", "shape": name, "M": M, "N": N, "K": K,
                    "batch": 1, "a_type": a, "b_type": b, "d_type": d, "dtype": dt,
                    "dtypeB": dtb, "bpe_d": bpe_d, "layout": "TN",
                    "rho": f"{rg['rho']:.4f}", "rho_band": gc.rho_band(rg["rho"]),
                    "token_band": rg["token_band"], "k_band": rg["k_band"]})
    return out


def render(rs):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLS, lineterminator="\n")
    w.writeheader()
    for r in rs:
        w.writerow(r)
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    rs = rows()
    ids = [r["cell_id"] for r in rs]
    if len(set(ids)) != len(ids):
        sys.exit("duplicate cell ids")
    probs, mk, n_files = used_problems()
    bad = [r["cell_id"] for r in rs if (r["M"], r["N"], r["K"]) in probs or (r["M"], r["K"]) in mk]
    if bad:
        sys.exit(f"NOT DISJOINT: {bad}")
    text = render(rs)
    if a.check:
        with open(a.out) as fh:
            if fh.read() != text:
                sys.exit(f"{a.out} differs from the predeclared design")
        print(f"{a.out}: matches the design; disjoint from {len(probs)} problems / {len(mk)} "
              f"weight shapes in {n_files} csv files")
        return
    with open(a.out, "w") as fh:
        fh.write(text)
    import collections
    print(f"wrote {a.out}: {len(rs)} cells, {len({(r['M'], r['N'], r['K']) for r in rs})} "
          f"problems; disjoint from {len(probs)} problems / {len(mk)} weight shapes in "
          f"{n_files} csv files")
    for key in ("rho_band", "token_band", "k_band", "dtype"):
        print(key, dict(sorted(collections.Counter(r[key] for r in rs).items())))
    print("rho_band x token_band", dict(sorted(collections.Counter(
        (r["rho_band"], r["token_band"]) for r in rs).items())))


if __name__ == "__main__":
    main()
