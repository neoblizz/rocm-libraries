#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_delta.py <command> [args]   (model: polymorphic-tensile/notes/graph-delta.md)

Same-kernel recovery of StaggerU's effect, derived from graph structure.

The question this tool answers is NOT "which other solution should this size entry pick"
(that is kernel substitution, rejected -- notes/decisions.md 22:16). It is: for the SAME
solution, which of that solution's OWN parameters can carry the duty StaggerU was carrying,
and what delta does the graph structure predict.

The model rests on one mechanism node and one theorem:

  MECHANISM NODE  K_START_SPREAD
      "how many distinct byte offsets the concurrently-resident workgroups start their
       global-read streams at".  On a TLU=0 operand the per-tile base addresses are exact
       multiples of ld*bpe, so when ld*bpe is a multiple of the DRAM channel-interleave
       period every concurrent stream lands on one channel unless something offsets the
       K start per workgroup.  That offset is the whole of what StaggerU buys.

  AXIS THEOREM (the structural result)
      A per-workgroup K-start offset is non-uniform along whichever index drives it.
        driver is a FREE (output) index  -> the output axis it indexes loses bitwise
                                            uniformity; the other output axis keeps it.
        driver is a SUMMATION index      -> no output axis is indexed, so BOTH output axes
                                            keep bitwise uniformity.
      The kernel contains exactly two per-workgroup K-start offset sources (see `mechanism`):
      StaggerU (driver = wg0/wg1/wg2/wgSerial, all free) and GlobalSplitU with
      GlobalSplitUCoalesced=0 (driver = GSUSumIdx, a summation index).
      Therefore the ONLY uniformity-free source of spread is GSU/GSUC=0, and the cheapest
      way to keep a *one-axis* guarantee is to aim StaggerU's driver at the other axis.

Commands
  mechanism
      Print the mechanism node, every performance edge into it, and the provenance of
      every claim and constant.  No inputs.

  emit-graph [--out graph/graph-delta.json]
      Write the model as JSON (nodes, edges, edit, constants).

  options --entries ENTRIES.csv [--critical-axis col|row|both] [--out OUT.csv]
      The deliverable.  Per size entry: the spread the shipped launch has, the spread each
      same-kernel option would have, the predicted delta against the StaggerU-on baseline,
      the guard decision, and what must be measured.

  check
      Offline self-check of the predictor against data already recorded in this repo
      (bench/gfx1201/results/uso_mapping.csv, uso_threshold.csv, e3_summary).  No GPU.

ENTRIES.csv needs: M,N,K,batch,MT,shipped_SU,shipped_SUM,dtype  (the column names of
data/benchset_gfx1201.csv).  effective_SU and WGM are used when present.
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent

# ---------------------------------------------------------------------------
# Constants.  Every one carries its provenance; a wrong constant is meant to be
# visible here rather than buried in the code below.
# ---------------------------------------------------------------------------
CONST = {
    "gfx1201.cu": {
        "value": 64,
        "src": "rocminfo on the local gfx1201 workstation (RX 9070 XT): Compute Unit: 64",
        "kind": "measured",
    },
    "gfx1201.bus_bits": {
        "value": 256,
        "src": "public product specification for the Radeon RX 9070 XT (Navi 48): 256-bit GDDR6",
        "kind": "public-spec",
    },
    "gfx1201.has_mall": {
        "value": True,
        "src": "shared/origami/src/origami/hardware.cpp:321-331 (has_MALL() true for gfx1200/gfx1201)",
        "kind": "source",
    },
    "gfx1201.mall_bytes": {
        "value": 64 * 1024 * 1024,
        "src": "public product specification for the Radeon RX 9070 XT (Navi 48): 64 MB Infinity "
               "Cache. The repo confirms a MALL exists (hardware.cpp:321-331) but does not carry "
               "its capacity; only L2 is read from the HIP device properties (hardware.cpp:35-58).",
        "kind": "public-spec",
    },
    "l2_line_bytes": {
        "value": 128,
        "src": "shared/origami/src/origami/origami.cpp:695-702 (L2_CACHE_LINE_BYTES, the stride-shift target)",
        "kind": "source",
    },
    # The channel-interleave period is the one hardware number this model needs and that is
    # NOT in the tree.  The model is written so that only its ORDER matters: the sign of
    # every prediction below depends on `ld*bpe % period == 0`, and on these shapes
    # ld*bpe is a power of two >= 8192 B, which is a multiple of every candidate period in
    # the 256 B .. 4096 B range.  So the sign is constant across the whole plausible range.
    "channel_interleave_period_bytes": {
        "value": None,
        "candidates": [256, 512, 1024, 2048, 4096],
        "src": "NOT in this tree.  Common/ValidParameters.py:752-758 states the principle and "
               "gives gfx900/gfx906 numbers ('V20 has 16 channels each 256 bytes wide'); no RDNA4 "
               "channel geometry is published in the repo.  Treated as an interval, not a value.",
        "kind": "unknown-interval",
    },
}

# ---------------------------------------------------------------------------
# The mechanism node and its edges.  `sign` is the sign of the effect on the
# mechanism (what it does to spread), `role` says whether the edge can carry the
# duty (supply), can only modulate it, or is structurally incapable.
# ---------------------------------------------------------------------------
MECHANISM = {
    "id": "K_START_SPREAD",
    "title": "memory-channel spread of workgroup K-loop start addresses",
    "definition": (
        "S = |{ channel(base_X + off(w)) : w concurrently resident }|, where off(w) is the "
        "byte offset the kernel adds to workgroup w's A/B stream before the K loop. "
        "Camping (S = 1) is the failure mode the stagger exists to prevent."
    ),
    "preconditions": [
        {
            "cond": "the operand is TLU=0 (K contiguous), so tile bases are exact multiples of ld*bpe",
            "src": "projects/hipblaslt/tensilelite/tensilelite/Common/ValidParameters.py:752-758",
        },
        {
            "cond": "ld*bpe is a multiple of the channel-interleave period; on the LLM projection "
                    "shapes ld = K and K*bpe is a power of two >= 8192 B, so this holds for every "
                    "candidate period",
            "src": "CONST.channel_interleave_period_bytes",
        },
        {
            "cond": "BufferLoad == 1; without it the stagger is silently ignored",
            "src": "projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:8589",
        },
    ],
    "measured_value": (
        "Turning the stagger off on gfx1201 costs +14.8% (M=16), +14.2% (M=128), +8.5% (M=512), "
        "+0.0% (M=2048), +0.6% (M=8192); worst shape llama3-8b-gateup M=128 BBS +50.5%. "
        "At M=N=4096, K=8192 the stagger instead COSTS 12.8%."
    ),
    "measured_src": "notes/su0-retune.md Task 4(b) and Task 1/E3a [M]",
}

# off(w) sources: every place the generated kernel adds a per-workgroup byte offset to the
# global-read base before the K loop.  Found by reading the two sites that write tileStart /
# the A/B SRD base, and confirmed by grep over KernelWriterAssembly.py.
OFFSET_SOURCES = [
    {
        "id": "StaggerU",
        "offset": "click * ((SU_eff-1) & driver(w)),  click = max(StaggerUStride, DepthU*bpeAB)",
        "driver": "wg0 | wg1 | wg2 | wgSerial, selected by StaggerUMapping",
        "driver_kind": "free",
        "src": [
            "KernelWriterAssembly.py:8525-8555 (the mapping switch picks the driver)",
            "KernelWriterAssembly.py:8557-8561 (StaggerUIter = (mask & staggerInput) << strideShift)",
            "KernelWriterAssembly.py:8606-8640 (the offset is added to the A/B SRD)",
            "SolutionStructs/Solution.py:5531-5548 (click / _staggerStrideShift derivation)",
        ],
        "breaks_axis": "the output axis its driver indexes (mapping 0 -> rows, 1 -> columns)",
        "breaks_axis_src": "notes/uniform-summation-order.md Q3(b) 'StaggerUMapping selects the axis' [M], 6/6 cells",
    },
    {
        "id": "GlobalSplitU+GlobalSplitUCoalesced=0",
        "offset": "DepthU * GSUSumIdx  (elements) = DepthU*bpe * GSUSumIdx (bytes)",
        "driver": "GSUSumIdx, the split-K index",
        "driver_kind": "summation",
        "src": [
            "Components/GSU.py:434-465 (the A/B path: 'gsuOffset = DepthU*GSUSumIdx' on the "
            "GSUC==0 branch, accumulated into tileStart; the GSUC==1 branch instead uses "
            "DepthU*accumulatedNumOfLoopCounterL, i.e. contiguous blocks)",
            "Components/GL2Prefetch.py:18-25 (the semantics stated: GSUC==0 groups interleave "
            "every DepthU, group g starts at iteration g and steps GSU iterations at a time)",
            "KernelWriterAssembly.py:6198-6214 (the same branch for the sparse-metadata SRD)",
            "Common/ValidParameters.py:783-786 (GlobalSplitUCoalesced semantics)",
            "SolutionStructs/Naming.py:81-91 (GlobalSplitUCoalesced is an internal arg)",
        ],
        "breaks_axis": "none, provided GlobalAccumulation resolves to 2, 3 or 4",
        "breaks_axis_src": (
            "tensilelite/src/ContractionSolution.cpp:7316-7327 (the USO gate admits resolved "
            "GlobalAccumulation 2/3/4 as row-uniform at any GSU, and refuses 0/1 with GSU>1); "
            "notes/uniform-summation-order.md Q3 table, 'GSU / split-K with GA in {2,3,4}: "
            "breaks rows no, breaks cols no' [V]"
        ),
    },
]

# Performance edges into K_START_SPREAD from every same-kernel parameter that also touches
# memory access timing or placement.  `supply` = can this parameter by itself create distinct
# concurrent K-start offsets (i.e. carry the duty)?
EDGES = [
    {
        "param": "StaggerU", "subsystem": "staggeru", "arg_kind": "internal-arg",
        "supply": True, "sign": "+",
        "magnitude": "S = min(SU_eff, tilesAlong(driver)); SU_eff is the device clamp",
        "src": "KernelWriterAssembly.py:8508-8521; tools/staggeru_effective.py",
        "arg_src": "SolutionStructs/Naming.py:81-91 (_INTERNAL_ARGS)",
    },
    {
        "param": "StaggerUMapping", "subsystem": "staggeru", "arg_kind": "internal-arg",
        "supply": False, "sign": "0 (re-aims, does not create)",
        "magnitude": "selects tilesAlong(driver): mapping 0 -> ceil(M/MT_M), 1 -> ceil(N/MT_N), "
                     "2 -> batch, 3 -> their product",
        "src": "KernelWriterAssembly.py:8525-8555; Common/ValidParameters.py:775-782",
        "arg_src": "SolutionStructs/Naming.py:81-91; env TENSILE_FIXED_STAGGERU_MAPPING "
                   "(include/Tensile/AMDGPU.hpp:425-429)",
    },
    {
        "param": "StaggerUStride", "subsystem": "staggeru", "arg_kind": "internal-arg",
        "supply": False, "sign": "+/-",
        "magnitude": "sets click = max(StaggerUStride, DepthU*bpeAB); changes which channels the "
                     "SU_eff offsets land on, not how many workgroups get distinct offsets",
        "src": "SolutionStructs/Solution.py:5538-5548",
        "measured": "shift 0 (128 B) beat the shipped shift 1 (256 B) by 5.4% at K=8192, but no "
                    "shift beat StaggerU=0 there (notes/su0-retune.md E3b) [M]",
    },
    {
        "param": "GlobalSplitU", "subsystem": "gsu", "arg_kind": "codegen (GSU=1 vs GSU>1 are "
            "different code objects; GSU>1 values share one, and GlobalSplitU=-1 resolves at runtime)",
        "supply": True, "sign": "+",
        "magnitude": "S = min(GSU, C/gcd(DepthU*bpe/G, C)) on the GSUC=0 branch; additionally "
                     "multiplies the resident workgroup count by GSU",
        "src": "Components/GSU.py:434-465; Naming.py:115-118 (GSU masked to 'M' for >1); "
               "KernelWriterAssembly.py:807 (runtime GSU for GlobalSplitU > 0 or -1)",
        "uso": "safe iff resolved GlobalAccumulation in {2,3,4} (ContractionSolution.cpp:7316-7327)",
    },
    {
        "param": "GlobalSplitUCoalesced", "subsystem": "gsu", "arg_kind": "internal-arg",
        "supply": False, "sign": "+ at 0, 0 at 1",
        "magnitude": "gates WHICH GSU offset form is used: 0 -> DepthU*GSUSumIdx (one click per "
                     "split, spread); 1 -> contiguous K blocks of ~K/GSU (a power-of-two-aligned "
                     "offset on these shapes, so no channel diversity)",
        "src": "Components/GSU.py:434-465; Components/GL2Prefetch.py:18-25; "
               "Common/ValidParameters.py:783-786",
        "arg_src": "SolutionStructs/Naming.py:81-91",
        "caveat": "GSUC=0 also strides each group's own K traversal by GSU*DepthU "
                  "(Components/GSU.py graIncrements), so it buys channel diversity at the cost of "
                  "stream contiguity -- a cost StaggerU does not pay, since a staggered workgroup "
                  "still reads a contiguous run, merely rotated. UNMEASURED here.",
    },
    {
        "param": "WorkGroupMapping", "subsystem": "workgroup-mapping", "arg_kind": "internal-arg",
        "supply": False, "sign": "0 on spread, +/- on reuse",
        "magnitude": "reorders which tiles are co-resident, so it changes which operand is shared "
                     "across the driving axis and hence the REUSE cost of a given spread; it adds "
                     "no K-start offset, so S is unchanged",
        "src": "notes/uniform-summation-order.md Q3 table ('reorders which WG does which tile, not "
               "the K order within one'); Common/ValidParameters.py:759-761 ('StaggerU and "
               "WorkGroupMapping interact and should be tuned together')",
        "arg_src": "SolutionStructs/Naming.py:81-91; env TENSILE_FIXED_WGM (AMDGPU.hpp:396-402)",
    },
    {
        "param": "GlobalSplitUWorkGroupMappingRoundRobin", "subsystem": "gsu",
        "arg_kind": "internal-arg",
        "supply": False, "sign": "0 on spread",
        "magnitude": "changes workgroup ISSUE order under GSU, i.e. which offsets are concurrent, "
                     "not which offsets exist; a modulator of an existing GSU spread",
        "src": "Common/ValidParameters.py:787-791",
        "arg_src": "SolutionStructs/Naming.py:81-91",
    },
    {
        "param": "DepthU", "subsystem": "depthu", "arg_kind": "codegen",
        "supply": False, "sign": "0 on spread",
        "magnitude": "sets the click floor (DepthU*bpeAB) and the K-loop granularity; every "
                     "workgroup advances through K in the same DepthU steps at the same time, so "
                     "it changes the stride of a spread, never its existence",
        "src": "SolutionStructs/Solution.py:5538-5548",
    },
    {
        "param": "PrefetchGlobalRead", "subsystem": "prefetch", "arg_kind": "codegen",
        "supply": False, "sign": "0 on spread, + on latency tolerance",
        "magnitude": "deepens the in-flight window WITHIN a workgroup (offsets i, i+1, .. i+PGR-1); "
                     "every workgroup does this identically and in phase, so the set of concurrent "
                     "channel residues is translated, not enlarged.  PGR>=3 additionally FORCES "
                     "the stagger to 0 on short loops",
        "src": "KernelWriterAssembly.py:8504-8507; :8689-8710",
    },
    {
        "param": "GlobalReadVectorWidth", "subsystem": "global-read", "arg_kind": "codegen",
        "supply": False, "sign": "0 on spread",
        "magnitude": "sets transaction size per request; changes how many bytes each camped "
                     "request moves, not which channel it lands on",
        "src": "notes/param-graph.md section 3 'global-read'",
    },
    {
        "param": "NonTemporal* / cache hints", "subsystem": "cache-hints", "arg_kind": "codegen",
        "supply": False, "sign": "0 on spread, + on the reuse cost",
        "magnitude": "a non-temporal operand is not held for reuse, so the stagger's reuse cost "
                     "term goes to zero for it; origami short-circuits its direction choice on "
                     "nta>3 / ntb>3 for exactly this reason",
        "src": "shared/origami/src/origami/origami.cpp:714-716",
    },
    {
        "param": "LDS / occupancy parameters (LdsPadA/B, 1LDSBuffer, ...)", "subsystem": "lds",
        "arg_kind": "codegen",
        "supply": False, "sign": "0 on spread, +/- on waves",
        "magnitude": "sets workgroups-per-CU, hence how many waves the launch takes.  Relevant "
                     "only through the natural-phase-drift term (see notes/graph-delta.md): it "
                     "cannot create an address offset",
        "src": "notes/param-graph.md section 3 'lds'",
    },
    {
        "param": "WorkGroupMappingXCC", "subsystem": "workgroup-mapping", "arg_kind": "codegen",
        "supply": False, "sign": "0 on RDNA",
        "magnitude": "inert: NUM_XCD = 1 on every RDNA part, so there is no XCD to remap across",
        "src": "shared/origami/src/origami/hardware.cpp:236; notes/staggeru.md section 5.3",
    },
]

# ---------------------------------------------------------------------------
# The edit, and the same-kernel options it opens.
# ---------------------------------------------------------------------------
EDIT = {
    "id": "uso:mandatory, same-kernel recovery",
    "baseline": "the shipped launch with StaggerU as the logic file packs it",
    "incumbent_edit": {
        "what": "clamp(StaggerU, 0) and clamp(StaggerUMapping, 0) and clamp(strideShift, 0)",
        "where": "tensilelite/src/ContractionSolution.cpp:1705-1710",
        "cuts": "StaggerU -> K_START_SPREAD  AND  StaggerU -> row-uniformity  AND  "
                "StaggerU -> column-uniformity",
        "cost": "+14.8%/+14.2%/+8.5% at M=16/128/512, geomean +6.8-7.9% over the LLM shape set "
                "(notes/su0-retune.md Task 4(b)) [M]",
    },
    "options": [
        {
            "id": "A.rewire-mapping",
            "what": "leave StaggerU and the stride shift alone; constrain StaggerUMapping to the "
                    "free axis ORTHOGONAL to the one the caller needs bitwise-uniform",
            "graph_edit": "rewire: cut StaggerU -> <critical axis> uniformity, keep "
                          "StaggerU -> K_START_SPREAD",
            "arg_kind": "internal-arg -- no rebuild, no new code object, same solution index",
            "needs": "a one-axis determinism requirement (not the two-sided USO contract)",
        },
        {
            "id": "B.gsu-coalesced0",
            "what": "StaggerU := 0, GlobalSplitU := g > 1 with GlobalSplitUCoalesced := 0 and a "
                    "resolved GlobalAccumulation in {2,3,4}",
            "graph_edit": "rewire: re-route K_START_SPREAD's in-edge from StaggerU (free driver) "
                          "to GSU/GSUC=0 (summation driver)",
            "arg_kind": "GSUC is an internal arg; GSU is codegen for the 1 -> >1 step "
                        "(same tile, same algorithm, different code object) unless the solution "
                        "was generated with GlobalSplitU=-1, in which case it is runtime",
            "needs": "the two-sided contract; costs a reduction pass over D",
        },
        {
            "id": "C.stride-shift",
            "what": "StaggerU unchanged, strideShift := 0 (click = DepthU*bpe = the L2 line)",
            "graph_edit": "retune an existing edge weight, not a rewire",
            "arg_kind": "internal-arg (TENSILE_FIXED_STAGGERU_STRIDE_SHIFT)",
            "needs": "nothing; but it does not change which axis breaks, so it is a partial "
                     "perf fix only (measured -5.4% of a 10.3% cost at K=8192, E3b)",
        },
    ],
}


# ---------------------------------------------------------------------------
# Per-entry prediction
# ---------------------------------------------------------------------------
BPE = {"H": 2, "S": 4, "B": 2, "D": 8, "F8": 1, "B8": 1, "4XS": 4, "I8": 1, "I": 4}


def bpe_ab(dtype):
    """Bytes per element of A/B from the logic file's dtype token (e.g. HHS, B8B8S, SS)."""
    d = (dtype or "").upper()
    for tok, n in (("B8", 1), ("F8", 1), ("4X", 4)):
        if d.startswith(tok):
            return n
    return {"H": 2, "B": 2, "S": 4, "D": 8, "I": 1}.get(d[:1], 2)


def parse_mt(mt):
    """'128x128x64' -> (128, 128, 64)."""
    parts = [int(x) for x in str(mt).lower().split("x")[:3]]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def stride_shift(su_stride, depthu, bpe):
    """Solution.py:5531-5548.  StaggerUStride below DepthU*bpeAB is raised to it (shift 0)."""
    click_floor = depthu * bpe
    if su_stride in (None, -1, 0) or su_stride < click_floor:
        return 0
    return int(math.ceil(math.log2(su_stride / click_floor)))


def effective_su(su, shift, K, depthu, gsu=1, pgr=None):
    """The device-side clamp, KernelWriterAssembly.py:8508-8521 (same as tools/staggeru_effective.py)."""
    if not su or not depthu:
        return 0
    loop_counter = (K // depthu) // max(1, gsu)
    if isinstance(pgr, int) and pgr >= 3 and loop_counter <= pgr - 1:
        return 0
    cur = int(su)
    while cur >= 1 and loop_counter < (cur << shift):
        cur >>= 1
    return cur


def tiles_along(mapping, t0, t1, batch):
    """How many distinct driver values the mapping exposes (KernelWriterAssembly.py:8525-8555)."""
    if mapping == 0:
        return t0
    if mapping == 1:
        return t1
    if mapping == 2:
        return batch
    if mapping == 3:
        return t0 * t1 * batch
    return 1  # mapping 4 is the debug mode: every tile gets the max offset, so one residue


def spread(su_eff, n_driver):
    """S, the number of distinct K-start offsets concurrently in flight.

    Bounded above by the stagger amount and by how many distinct driver values exist.
    S = 1 means camping: every workgroup starts at the same K offset.
    """
    if su_eff < 2:
        return 1
    return max(1, min(su_eff, n_driver))


# The band every predicted delta is quoted to.  Provenance: the gfx1201 noise floor measured
# by the same ABBA machinery (notes/su0-retune.md "Measurement method and the noise floor").
NOISE_FLOOR_PCT = 0.7

# The full value of the spread, i.e. what losing S entirely costs, by token band.  These are
# the ONLY fitted numbers in the model; they are the measured StaggerU-off penalties, used as
# the scale of the spread term rather than re-derived.  notes/su0-retune.md Task 4(b) [M].
SPREAD_VALUE_PCT = [
    (0, 64, 14.8),
    (64, 256, 14.2),
    (256, 1024, 8.5),
    (1024, 4096, 0.0),
    (4096, 1 << 62, 0.6),
]


def spread_value_pct(tokens):
    for lo, hi, v in SPREAD_VALUE_PCT:
        if lo <= tokens < hi:
            return v
    return 0.0


def classify(row, critical_axis):
    """Return the per-entry decision dict."""
    M = int(float(row["M"]))
    N = int(float(row["N"]))
    K = int(float(row["K"]))
    batch = int(float(row.get("batch") or 1))
    mt_m, mt_n, mt_k = parse_mt(row["MT"])
    bpe = bpe_ab(row.get("dtype"))
    su = int(float(row.get("shipped_SU") or 0))
    sum_map = int(float(row.get("shipped_SUM") or 0))
    depthu = mt_k or 1
    shift = stride_shift(int(float(row["su_stride"])) if row.get("su_stride") else None, depthu, bpe)
    su_eff = row.get("effective_SU")
    su_eff = int(float(su_eff)) if su_eff not in (None, "") else effective_su(su, shift, K, depthu)

    t0 = max(1, -(-M // mt_m)) if mt_m else 1
    t1 = max(1, -(-N // mt_n)) if mt_n else 1

    s_now = spread(su_eff, tiles_along(sum_map, t0, t1, batch))
    s_map0 = spread(su_eff, tiles_along(0, t0, t1, batch))
    s_map1 = spread(su_eff, tiles_along(1, t0, t1, batch))

    # Which axis does the shipped launch break?  (USO Q3(b) predictor, 180/180 [M])
    broken = "none"
    if su_eff >= 2:
        if sum_map == 0 and t0 >= 2:
            broken = "row"
        elif sum_map == 1 and t1 >= 2:
            broken = "col"
        elif sum_map == 3 and (t0 >= 2 or t1 >= 2):
            broken = "both"

    # The token axis.  In the shipped logic files the size entry's own (M, N) are Tensile's
    # free0/free1; for the PyTorch nn.Linear / TN mapping free1 is the token count
    # (bench/gfx1201/uso_perf_ab.sh header).  "col" = free1 = tokens.
    tokens = N
    full_value = spread_value_pct(tokens)

    # --- option A: aim the stagger at the axis the caller does not need ---------------
    if critical_axis == "col":
        safe_map, safe_t, other_t = 0, t0, t1
    elif critical_axis == "row":
        safe_map, safe_t, other_t = 1, t1, t0
    else:
        safe_map, safe_t, other_t = None, None, None

    a_reuse_flag = False
    if safe_map is None:
        a_delta, a_note, a_ok = None, "both axes required: option A cannot apply", False
    else:
        s_safe = spread(su_eff, safe_t)
        if su_eff < 2:
            a_delta, a_note, a_ok = 0.0, "stagger already inert (device clamp): nothing to lose", True
        elif sum_map == safe_map:
            a_delta, a_note, a_ok = 0.0, "shipped mapping is already the safe axis: no change at all", True
        elif s_safe >= s_now:
            a_delta = 0.0
            a_note = (f"flip mapping {sum_map}->{safe_map}: spread {s_now}->{s_safe}, "
                      f"no loss (driver axis has >= as many tiles)")
            a_ok = True
            if s_safe > s_now:
                # The flip ADDS spread.  Added spread is not free: it inflates the residency
                # window of the operand shared across the new driving axis by up to a factor
                # s_safe (section 3.1).  Where that inflated footprint passes the MALL the net
                # can invert -- measured at +17.3% on one such cell (section 6.3).  The threshold
                # is NOT calibrated, so this raises a flag for measurement rather than refusing.
                shared_bytes = K * (N if safe_map == 0 else M) * bpe
                a_reuse_flag = shared_bytes * s_safe > CONST["gfx1201.mall_bytes"]["value"]
                if a_reuse_flag:
                    a_note += ("; MEASURE FIRST: the flip adds spread and the shared operand's "
                               f"inflated footprint ({shared_bytes * s_safe // (1 << 20)} MiB) "
                               "passes the MALL, where the reuse term can invert the sign")
        else:
            # Spread falls from s_now to s_safe.  The loss is bounded by the full value of the
            # spread for this token band, scaled by the fraction of residues lost.
            frac = 1.0 - (s_safe - 1) / max(1.0, float(s_now - 1))
            a_delta = round(full_value * frac, 2)
            a_note = (f"flip mapping {sum_map}->{safe_map}: spread {s_now}->{s_safe}, "
                      f"partial loss")
            a_ok = a_delta <= NOISE_FLOOR_PCT

    # --- option B: GSU with GSUC=0 ---------------------------------------------------
    # Spread comes from min(GSU, channels); the smallest GSU that reproduces the shipped
    # spread is g = s_now.  Its own cost is a reduction pass; its own benefit is GSU-fold
    # more resident workgroups, which is why it is indicated in exactly the low-tile regime.
    b_gsu = max(2, s_now) if su_eff >= 2 else 0
    k_iters = (K // depthu) if depthu else 0
    b_ok = b_gsu and k_iters >= 3 * b_gsu   # calculateAutoGSU's own GSULimit2 = K/DepthU/3
    b_note = (f"GSU={b_gsu}, GSUC=0 reproduces spread {s_now} with a summation-index driver"
              if b_ok else
              f"GSU={b_gsu} needs K/DepthU >= 3*GSU (have {k_iters}): too few K iterations")

    # --- the guard ------------------------------------------------------------------
    if su_eff < 2:
        choice, guard = "none needed", "inert: the device clamp already removes the stagger"
    elif s_now < 2:
        # The argument says "stagger", but the driving axis has one tile, so every workgroup
        # gets offset 0.  The spread is 1 and no axis breaks: removal is free.  This is a
        # SECOND inert class, additional to the device clamp (notes/staggeru.md section 4.5),
        # and it is decidable from the same (mapping, MT, M, N) data.
        choice = "none needed"
        guard = (f"inert: StaggerUMapping={sum_map} drives off an axis with one macro-tile, "
                 f"so every workgroup starts at offset 0")
    elif broken != "both" and critical_axis != "both" and broken != critical_axis:
        choice = "A.rewire-mapping (no-op)"
        guard = "apply: the shipped launch already keeps the critical axis uniform"
    elif a_ok and a_reuse_flag:
        choice = "A.rewire-mapping (measure first)"
        guard = ("apply only after a check: the flip adds spread, and added spread costs reuse "
                 "in this regime (section 3.1); the threshold is uncalibrated")
    elif a_ok:
        choice = "A.rewire-mapping"
        guard = "apply: predicted delta within the noise floor"
    elif b_ok:
        choice = "B.gsu-coalesced0"
        guard = "apply B: option A loses spread on this shape"
    else:
        choice = "fall back to StaggerU=0"
        guard = f"REFUSE both: predicted cost of removal {full_value}% must be accepted"

    return {
        "M": M, "N": N, "K": K, "batch": batch, "MT": row["MT"], "dtype": row.get("dtype", ""),
        "mt_m": mt_m, "mt_n": mt_n, "mt_k": mt_k,
        "tiles_free0": t0, "tiles_free1": t1,
        "shipped_SU": su, "effective_SU": su_eff, "shipped_SUM": sum_map, "stride_shift": shift,
        "spread_now": s_now, "spread_map0": s_map0, "spread_map1": s_map1,
        "axis_broken_now": broken,
        "critical_axis": critical_axis,
        "optionA_mapping": safe_map if safe_map is not None else "",
        "optionA_predicted_delta_pct": "" if a_delta is None else a_delta,
        "optionA_reuse_flag": int(bool(a_reuse_flag)),
        "optionA_note": a_note,
        "optionB_gsu": b_gsu, "optionB_feasible": int(bool(b_ok)), "optionB_note": b_note,
        "removal_cost_pct_if_no_option": full_value,
        "chosen": choice, "guard": guard,
        "band_pct": NOISE_FLOOR_PCT,
    }


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
def cmd_mechanism(args):
    print(f"MECHANISM NODE  {MECHANISM['id']} -- {MECHANISM['title']}\n")
    print("  " + MECHANISM["definition"] + "\n")
    print("  preconditions:")
    for p in MECHANISM["preconditions"]:
        print(f"    - {p['cond']}\n        {p['src']}")
    print(f"\n  measured value of the node: {MECHANISM['measured_value']}")
    print(f"    {MECHANISM['measured_src']}\n")

    print("PER-WORKGROUP K-START OFFSET SOURCES (the complete set)\n")
    for o in OFFSET_SOURCES:
        print(f"  {o['id']}")
        print(f"    offset     : {o['offset']}")
        print(f"    driver     : {o['driver']}   [{o['driver_kind']} index]")
        print(f"    breaks     : {o['breaks_axis']}")
        print(f"                 {o['breaks_axis_src']}")
        for s in o["src"]:
            print(f"    src        : {s}")
        print()

    print("AXIS THEOREM")
    print("  A free-index driver indexes an output axis, so that axis loses bitwise uniformity.")
    print("  A summation-index driver indexes no output axis, so neither axis loses it.")
    print("  => the unique two-sided-safe spread source is GSU with GlobalSplitUCoalesced=0;")
    print("     the unique one-sided-safe spread source is StaggerU aimed at the other axis.\n")

    print("PERFORMANCE EDGES INTO THE MECHANISM\n")
    w = max(len(e["param"]) for e in EDGES)
    print(f"  {'parameter'.ljust(w)}  supply  sign  arg kind")
    for e in EDGES:
        print(f"  {e['param'].ljust(w)}  {'YES   ' if e['supply'] else 'no    '}  "
              f"{e['sign'][:4].ljust(4)}  {e['arg_kind']}")
    print()
    for e in EDGES:
        print(f"  {e['param']}")
        print(f"    magnitude : {e['magnitude']}")
        print(f"    src       : {e['src']}")
        if e.get("arg_src"):
            print(f"    arg src   : {e['arg_src']}")
        if e.get("measured"):
            print(f"    measured  : {e['measured']}")
        if e.get("uso"):
            print(f"    uso       : {e['uso']}")
        print()

    print("CONSTANTS")
    for k, v in CONST.items():
        print(f"  {k} = {v['value']}  [{v['kind']}]")
        print(f"    {v['src']}")
        if v.get("candidates"):
            print(f"    candidates considered: {v['candidates']}")
    return 0


def cmd_emit_graph(args):
    out = Path(args.out) if args.out else ROOT / "graph" / "graph-delta.json"
    doc = {
        "schema": 1,
        "generated_by": "polymorphic-tensile/tools/graph_delta.py emit-graph",
        "extends": "polymorphic-tensile/graph/param-graph.json",
        "note": "polymorphic-tensile/notes/graph-delta.md",
        "mechanism": MECHANISM,
        "offset_sources": OFFSET_SOURCES,
        "edges": EDGES,
        "edit": EDIT,
        "constants": CONST,
        "model": {
            "spread": "S = min(SU_eff, tilesAlong(driver)); S=1 is camping",
            "tiles_along": "mapping 0 -> ceil(M/MT_M), 1 -> ceil(N/MT_N), 2 -> batch, "
                           "3 -> product, 4 -> 1",
            "effective_su": "device clamp, KernelWriterAssembly.py:8508-8521",
            "axis_broken": "mapping 0 and ceil(M/MT_M)>=2 -> rows; mapping 1 and "
                           "ceil(N/MT_N)>=2 -> columns (notes/uniform-summation-order.md "
                           "Q3(b), 180/180 [M])",
            "spread_value_pct": SPREAD_VALUE_PCT,
            "spread_value_src": "notes/su0-retune.md Task 4(b) [M] -- the measured cost of "
                                "losing the spread entirely, by token band",
            "noise_floor_pct": NOISE_FLOOR_PCT,
        },
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=2) + "\n")
    print(f"wrote {out}  ({out.stat().st_size} bytes, {len(EDGES)} edges)")
    return 0


def load_measured(path):
    """Regime-level measured deltas from bench/gfx1201/graph_delta_report.py --out.

    Keyed on the token band (free1), because the A/B runs real LLM projection shapes while the
    entries are shipped logic size entries: the two share a regime, not an identity.  Returns
    {token_band: {arm: geomean_pct, 'n': cells}}.
    """
    import collections
    rows = list(csv.DictReader(open(path)))
    bands = collections.defaultdict(list)
    for r in rows:
        bands[int(r["tokens"])].append(r)
    out = {}
    for tok, grp in bands.items():
        d = {"n": len(grp)}
        for arm in ("su0", "map0", "map1"):
            vals = [float(r[f"{arm}_mean_pct"]) for r in grp]
            d[arm] = round(100.0 * (math.exp(sum(math.log(1 + v / 100.0) for v in vals)
                                             / len(vals)) - 1), 2)
        d["noise"] = round(sum(float(r["noise_pct"]) for r in grp) / len(grp), 2)
        out[tok] = d
    return out


def nearest_band(bands, tokens):
    """The measured band closest in log space; regimes are banded, not interpolated."""
    if not bands:
        return None
    return min(bands, key=lambda b: abs(math.log(max(1, b)) - math.log(max(1, tokens))))


def cmd_options(args):
    rows = list(csv.DictReader(open(args.entries)))
    out_rows = [classify(r, args.critical_axis) for r in rows]
    measured = load_measured(args.measured_summary) if args.measured_summary else {}
    for r in out_rows:
        band = nearest_band(measured, r["N"]) if measured else None
        if band is None:
            r["measured_regime"] = ""
            r["measured_optionA_delta_pct"] = ""
            r["measured_removal_delta_pct"] = ""
            r["measured_cells"] = ""
            r["measured_noise_pct"] = ""
        else:
            m = measured[band]
            r["measured_regime"] = f"LLM projection, {band} tokens, f16 TN, gfx1201"
            r["measured_optionA_delta_pct"] = m["map0"]
            r["measured_removal_delta_pct"] = m["su0"]
            r["measured_cells"] = m["n"]
            r["measured_noise_pct"] = m["noise"]
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
            w.writeheader()
            w.writerows(out_rows)
        print(f"wrote {args.out}  ({len(out_rows)} rows)")

    import collections
    print(f"\nentries: {len(out_rows)}   critical axis: {args.critical_axis}")
    print("\nchosen option:")
    for k, v in collections.Counter(r["chosen"] for r in out_rows).most_common():
        print(f"  {v:6d}  {100*v/len(out_rows):5.1f}%  {k}")
    print("\naxis broken by the shipped launch:")
    for k, v in collections.Counter(r["axis_broken_now"] for r in out_rows).most_common():
        print(f"  {v:6d}  {100*v/len(out_rows):5.1f}%  {k}")
    live = [r for r in out_rows if r["effective_SU"] >= 2]
    print(f"\nentries with a live stagger: {len(live)} ({100*len(live)/len(out_rows):.1f}%)")
    if live:
        zero = [r for r in live if r["optionA_predicted_delta_pct"] == 0.0]
        print(f"  option A predicted delta exactly 0: {len(zero)} "
              f"({100*len(zero)/len(live):.1f}% of live)")
        worst = sorted((r for r in live if isinstance(r["optionA_predicted_delta_pct"], float)),
                       key=lambda r: -r["optionA_predicted_delta_pct"])[:5]
        if worst:
            print("  worst option-A predictions:")
            for r in worst:
                print(f"    {r['optionA_predicted_delta_pct']:6.2f}%  M={r['M']} N={r['N']} "
                      f"K={r['K']} MT={r['MT']} SUM={r['shipped_SUM']} -> {r['optionA_mapping']}")
    return 0


def cmd_check(args):
    """Offline: replay the predictor against data already in the tree."""
    ok = fail = 0

    def report(name, got, want, detail=""):
        nonlocal ok, fail
        good = got == want
        ok, fail = ok + good, fail + (not good)
        print(f"  [{'PASS' if good else 'FAIL'}] {name}: got {got}, want {want}  {detail}")

    print("check 1 -- the axis predictor against bench/gfx1201/results/uso_mapping.csv")
    p = ROOT / "bench" / "gfx1201" / "results" / "uso_mapping.csv"
    if not p.exists():
        print(f"  SKIP: {p} not present")
    else:
        # Solution 10555 is MT128x256x32, shape 4096 x 2048 x 4096 (free0 x free1 x K).
        t0, t1 = -(-4096 // 128), -(-2048 // 256)   # 32, 8
        for su in (0, 8, 32):
            for m in (0, 1):
                pred = "none"
                if su >= 2:
                    pred = "row" if (m == 0 and t0 >= 2) else ("col" if (m == 1 and t1 >= 2) else "none")
                want = "none" if su == 0 else ("row" if m == 0 else "col")
                report(f"StaggerU={su} mapping={m}", pred, want,
                       f"(tiles free0={t0}, free1={t1})")

    print("\ncheck 2 -- the 128-token crossover (uso_threshold): column clause breaks iff "
          "ceil(N/MT_N) >= 2")
    for n, mt_n, want in ((128, 128, False), (128, 64, True), (64, 64, False), (256, 128, True)):
        got = (-(-n // mt_n)) >= 2
        report(f"N={n} MT_N={mt_n}", got, want)

    print("\ncheck 3 -- the device clamp against notes/su0-retune.md E3c "
          "(MT96x128x64, SU=32, shift=1)")
    for K, want_inert in ((64, True), (256, False), (8192, False)):
        su_eff = effective_su(32, 1, K, 64)
        report(f"K={K}", su_eff < 2, want_inert, f"(effective_SU={su_eff})")

    print("\ncheck 4 -- option A is a no-op on the LLM decode regime "
          "(free0 = N_out large, free1 = tokens small, critical axis = tokens = col)")
    for name, n_out, tokens, k, mt in (
        ("llama3-8b-gateup", 28672, 128, 4096, "128x128x64"),
        ("llama3-8b-q", 4096, 128, 4096, "128x128x64"),
        ("llama3-70b-down", 8192, 512, 28672, "128x128x64"),
    ):
        r = classify({"M": n_out, "N": tokens, "K": k, "batch": 1, "MT": mt,
                      "shipped_SU": 32, "shipped_SUM": 0, "dtype": "HHS"}, "col")
        report(name, (r["axis_broken_now"], r["optionA_predicted_delta_pct"]), ("row", 0.0),
               f"(spread {r['spread_now']}, chosen: {r['chosen']})")

    print("\ncheck 5 -- the reuse-cost term against the recorded E3b stride sweep")
    print("  In the reuse-dominated regime (M=N=4096, K=8192: the stagger COSTS 12.8%) the model")
    print("  says a larger click widens the shared operand's residency window, so cost should")
    print("  rise monotonically with the click.  Recorded medians, solution 10421, 7 repeats:")
    e3 = ROOT / "bench" / "gfx1201" / "results" / "e3_summary_gfx1201.csv"
    if not e3.exists():
        print(f"  SKIP: {e3} not present")
    else:
        pts = []
        for r in csv.DictReader(open(e3)):
            if r["group"] == "shift":
                pts.append((int(r["arm"].replace("shift", "")), float(r["median_mean_us"])))
        pts.sort()
        for sh, us in pts:
            print(f"    shift {sh}  click {128 << sh:5d} B   {us:8.1f} us")
        rising = sum(1 for a, b in zip(pts, pts[1:]) if b[1] > a[1])
        steps = len(pts) - 1
        print(f"  [{'PASS' if rising == steps else 'PARTIAL'}] monotone in click: "
              f"{rising}/{steps} click doublings raise the cost")
        print("  Not counted in the pass/fail tally: unlike checks 1-4 this is a MAGNITUDE claim,")
        print("  and the model does not calibrate magnitudes (section 1.4 -- the channel geometry")
        print("  is an interval, not a value).  shift 3 (1024 B) falls back to the shift-1 level;")
        print("  the reuse term explains the trend, not that point.  Partial agreement.")

    print(f"\n{ok} passed, {fail} failed")
    return 1 if fail else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("mechanism").set_defaults(fn=cmd_mechanism)
    p = sub.add_parser("emit-graph"); p.add_argument("--out"); p.set_defaults(fn=cmd_emit_graph)
    p = sub.add_parser("options")
    p.add_argument("--entries", required=True)
    p.add_argument("--critical-axis", choices=["col", "row", "both"], default="col")
    p.add_argument("--out")
    p.add_argument("--measured-summary",
                   help="per-cell summary from bench/gfx1201/graph_delta_report.py --out; "
                        "attaches the regime-level measured deltas to each entry")
    p.set_defaults(fn=cmd_options)
    sub.add_parser("check").set_defaults(fn=cmd_check)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
