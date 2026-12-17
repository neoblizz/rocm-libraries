#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core.py {build,show,closure,predict,compensate,patterns,check} [options]

The graph of optimizations, v2 (notes/graph-core.md, graph/schema-v2.md).

  build       write graph/graph-v2.json: the v2 overlay (features, mechanisms, regime
              variables, runtime args, correctness/contract nodes; clamp, gate, breaks,
              requires, perf and substitution edges) on top of graph/param-graph.json (v1),
              with the graph-delta and streamk-graph-edit overlays folded in.
  show        print one node and its v2 edges:            graph_core.py show StaggerU
  closure     apply an edit and print its forced closure: graph_core.py closure --cell C --edit E
  predict     predicted delta of an edit on a cell, with the graph paths that produce it
  compensate  given a trigger edit, search substitution edges for the lost duty and rank
              compensating edits by predicted recovery (admissibility and requirement aware)
  patterns    recovery-pattern lookup (graph/patterns/*.json) for a trigger on a cell
  check       self-tests (no GPU): clamp, closure, axis predicates, known structural facts

A CELL is a JSON object or a key=value list, e.g.
  --cell 'arch=gfx1201 dtype=f16 M=4096 N=128 K=14336 MT0=64 MT1=64 DU=64 SU=32 shift=1 mapping=0'
An EDIT is a ';'-separated list of ops:
  add_node(USO,mode=1)   add_node(StripA)   add_node(PanelPitchA)   remove_node(StaggerU)
  rewire_edge(StaggerUMapping,wg1)   set(GlobalSplitU=4,GlobalSplitUCoalesced=0)
  add_node(StreamK)   add_node(WorkQueueStealing)
Pure graph math: no GPU, no origami (origami appears only as a labelled comparison elsewhere).
"""
import argparse
import copy
import glob
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PT = os.path.dirname(HERE)                       # polymorphic-tensile/
GRAPH_DIR = os.path.join(PT, "graph")
V1_PATH = os.path.join(GRAPH_DIR, "param-graph.json")
V2_PATH = os.path.join(GRAPH_DIR, "graph-v2.json")
CONSTANTS_PATH = os.path.join(GRAPH_DIR, "constants-v2.json")
PATTERN_DIR = os.path.join(GRAPH_DIR, "patterns")

# ---------------------------------------------------------------------------
# Architecture constants.  Every value is a PUBLIC hardware fact (vendor spec sheets) or is
# marked as a hypothesis.  These are the only per-arch inputs of the model; nothing here is
# fitted.  gfx1260 is a template: its numbers are unknown until public, see notes/graph-core.md.
# ---------------------------------------------------------------------------
ARCH = {
    "gfx1201": {
        "label": "RDNA4, Radeon RX 9070 XT class (local workstation)",
        "cu": 64, "clock_ghz": 2.97,
        "default_wgm": 8,   # ASSUMPTION when a row lacks WGM: every gfx1201 pin read shows WGM8
        "peak_tflops": {"f16": 194.7, "bf16": 194.7, "fp8": 389.3, "bf8": 389.3, "f32": 48.7,
                        "i8": 389.3},
        "dram_gbs": 640.0, "bus_bits": 256, "mall_mb": 64, "l2_mb": 8,
        # 256-bit GDDR6 = 8 x32 devices x 2 independent x16 channels.
        "channels": 16,
        # Channel interleave granule: NOT public.  256 B is a hypothesis; the sensitivity
        # table in notes/graph-core.md shows 128-512 B within the same fit quality.
        "granule": 256,
        "cu_fill_bytes_per_clk": 64,
        # graph-mag-2 M2 (GRID_FILL, fill_wgp form): TensileLite kernels run in WGP mode here.
        # rocisa emits no .amdhsa_workgroup_processor_mode (rocisa/include/code.hpp:1424-1468),
        # so the gfx10+ assembler default applies (WGP mode unless -mcumode). One workgroup then
        # spreads its waves over the 4 SIMD32 of a WGP: 32 compute slots of 4 SIMDs each.
        "fill_slots": 32, "fill_slot_simds": 4,
        # graph-mag-2 M1 (notes/graph-mag-2.md section 3): the camping roofline sees the MALL
        # tier when the warm working set fits it (MALL_RESIDENCY).  Its bandwidth ratio over
        # DRAM is NOT public (no figure found, 2026-12-16): the constant mall_bw_ratio is
        # identified on gfx1201 identification cells only, so the tier is enabled here only.
        "mall_tier_camping": True,
        "provenance": "AMD RX 9070 XT spec sheet (peak dense matrix TFLOPs, 640 GB/s, 64 MB "
                      "Infinity Cache, 256-bit GDDR6); granule = hypothesis",
    },
    "gfx942": {
        "label": "CDNA3, MI300X class",
        "cu": 304, "clock_ghz": 2.1,
        "peak_tflops": {"f16": 1307.4, "bf16": 1307.4, "fp8": 2614.9, "bf8": 2614.9,
                        "f32": 163.4, "f64": 81.7, "i8": 2614.9},
        "dram_gbs": 5300.0, "bus_bits": 8192, "mall_mb": 256, "l2_mb": 32,
        "channels": 128, "granule": 256, "xcd": 8,
        "cu_fill_bytes_per_clk": 64,
        # Cache tiers (Stream-K BW_SATURATION floor): L2 4 MB per XCD at 128 B/clk x 16
        # channels per XCD (CDNA3 white paper) -> 8 x 2 KB x 2.1 GHz = 34.4 TB/s; Infinity
        # Cache peak 17.2 TB/s (CDNA3 white paper).
        "l2_mb_per_xcd": 4, "l2_tbs": 34.4, "mall_tbs": 17.2,
        "provenance": "AMD MI300X data sheet (dense TFLOPs, 5.3 TB/s HBM3, 256 MB Infinity "
                      "Cache, 304 CUs, 8 XCDs; 8 stacks x 16 channels); CDNA3 white paper "
                      "(L2 and Infinity Cache bandwidth); granule = hypothesis",
    },
    "gfx950": {
        "label": "CDNA4, MI355X class",
        "cu": 256, "clock_ghz": 2.4,
        "peak_tflops": {"f16": 2516.6, "bf16": 2516.6, "fp8": 5033.2, "bf8": 5033.2,
                        "f32": 157.3, "f64": 78.6, "i8": 5033.2},
        "dram_gbs": 8000.0, "bus_bits": 8192, "mall_mb": 256, "l2_mb": 32,
        "channels": 128, "granule": 256, "xcd": 8,
        "cu_fill_bytes_per_clk": 64,
        # HYPOTHESIS: CDNA3 per-XCD L2 width and Infinity Cache peak carried over (4 MB L2 per
        # XCD is public; the two bandwidths are not confirmed for CDNA4).
        "l2_mb_per_xcd": 4, "l2_tbs": 39.3, "mall_tbs": 17.2,
        "provenance": "AMD MI355X data sheet (dense TFLOPs, 8 TB/s HBM3E, 256 MB Infinity "
                      "Cache, 256 CUs, 8 XCDs); L2/MALL bandwidths = hypothesis (CDNA3 "
                      "values); granule = hypothesis",
    },
    "gfx1260": {
        "label": "TEMPLATE: numbers unknown until public; fill from the spec sheet",
        "cu": None, "clock_ghz": None, "peak_tflops": {}, "dram_gbs": None,
        "bus_bits": None, "mall_mb": None, "l2_mb": None, "channels": None,
        "granule": None, "cu_fill_bytes_per_clk": None,
        "provenance": "template only; see notes/graph-core.md 'Path to gfx1260'",
    },
}

BPE = {"f16": 2, "bf16": 2, "fp8": 1, "bf8": 1, "f32": 4, "f64": 8, "i8": 1, "c64": 8,
       "c128": 16, "i32": 4, "i8x4": 4, "xf32": 4, "i64": 8}


def peak_tflops(a, dt):
    """Peak dense matrix rate for a dtype; complex types use a quarter of the real rate."""
    pk = a["peak_tflops"]
    if dt in pk:
        return pk[dt]
    if dt == "c64":
        return pk.get("f32", pk["f16"] / 4) / 4
    if dt == "c128":
        return pk.get("f64", pk.get("f32", pk["f16"] / 4) / 2) / 4
    if dt in ("i8x4", "i8"):
        return pk.get("i8", pk.get("fp8", pk["f16"]))
    if dt == "xf32":
        return pk.get("f32", pk["f16"] / 4)
    return pk.get("f16")

# ---------------------------------------------------------------------------
# Model constants.  Prior values are physical guesses (provenance strings say which); the
# calibrated values live in graph/constants-v2.json (written by graph_core_eval.py).
# ---------------------------------------------------------------------------
PRIOR_CONSTANTS = {
    "kappa_camp": {"value": 1.0, "unit": "fractional slowdown",
                   "meaning": "max time inflation from channel camping (D=1, fully memory-bound, "
                              "phase-locked)", "provenance": "HISTORICAL prior, not hardware-only: "
                   "its order of magnitude is the su0 cost at decode tokens measured in this same "
                   "campaign (notes/su0-retune.md Task 4b; codex-review-2 08:57)",
                   "prior_kind": "historical"},
    "rho0": {"value": 2.0, "unit": "T_mem/T_comp",
             "meaning": "roofline knee: camping inflates T_mem only, r = rho/rho0 = achieved "
                        "T_mem/T_comp (rho from public peaks)",
             "provenance": "prior: roofline knee (rho=1) scaled by the peak-vs-achieved gap",
             "prior_kind": "hardware (public peaks)"},
    "I0": {"value": 64.0, "unit": "mainloop iterations",
           "meaning": "phase-lock decay: sigma(I)=I0/(I0+I) is the fraction of the loop in which "
                      "workgroups launched together stay K-aligned",
           "provenance": "HISTORICAL prior: one DepthU-64 sweep of K=4096 from the su0 campaign",
           "prior_kind": "historical"},
    "kappa_reuse": {"value": 0.0, "unit": "fraction of the redundant panel bytes paid",
                    "meaning": "memory-time inflation per unit of redundant operand-panel "
                               "traffic when resident workgroups sharing a panel start the K "
                               "loop at different offsets (SHARED_OPERAND_REUSE)",
                    "provenance": "untrained prior 0"},
    "kappa_local": {"value": 0.0, "unit": "fractional slowdown",
                    "meaning": "per-workgroup channel-span penalty (a workgroup whose per-iteration "
                               "A chunk sits on few channels)",
                    "provenance": "prior: 0 (identifiable only from layout edits)"},
    "launch_us": {"value": 5.0, "unit": "us",
                  "meaning": "cost of one extra kernel launch (option B post-GSU reduction)",
                  "provenance": "prior: typical HIP launch gap"},
    "reduce_eff": {"value": 1.0, "unit": "x DRAM time",
                   "meaning": "multiplier on the structural partials traffic 2*g*M*N*acc_bpe/BW",
                   "provenance": "prior: 1 (pure bytes)"},
    "split_wg_cost": {"value": 0.0, "unit": "fraction per extra split",
                      "meaning": "per-split overhead of a K-split (prologue/epilogue, partial "
                                 "store) as a fraction of base time per extra split",
                      "provenance": "prior: 0"},
    "sk_fixed_us": {"value": 0.0, "unit": "us",
                    "meaning": "fixed per-launch cost of the Stream-K kernel over the "
                               "data-parallel one (flag/partials setup, persistent loop)",
                    "provenance": "prior: 0"},
    "t_fixed_us": {"value": 0.0, "unit": "us",
                   "meaning": "part of a measured kernel time that does not scale with the "
                              "critical path (launch, first-load and store latency)",
                   "provenance": "untrained prior 0.  NOT the 5.5/5.6 us single-tile kernels of "
                                 "notes/feature-enable.md 11.4: those are Stream-K P2 cells and "
                                 "would leak into the held-out Stream-K fold (Codex 07:28)"},
    "sk_tile_us": {"value": 0.0, "unit": "us per tile segment",
                   "meaning": "persistent-loop cost per tile segment on a Stream-K worker's "
                              "critical path (re-entry, partial-tile prologue/epilogue)",
                   "provenance": "untrained prior 0"},
    "ws_probe_us": {"value": 0.0, "unit": "us",
                    "meaning": "stealing adds one queue probe per worker (codex-ws pops Q->S "
                               "grow by exactly G: notes/codex-ws.md:254-258), so its cost is a "
                               "fixed time on the critical path, not a fraction",
                    "provenance": "untrained prior 0"},
    "mall_bw_ratio": {"value": 1.0, "unit": "x DRAM bandwidth",
                      "meaning": "MALL_RESIDENCY: when the warm working set batch*(A+B+D) fits "
                                 "the MALL (Infinity Cache) the memory side of the camping "
                                 "roofline is served by that tier, r = rho/(rho0*m); m is its "
                                 "effective bandwidth over DRAM (arch flag mall_tier_camping; "
                                 "cell field cache=cold disables the tier)",
                      "provenance": "prior 1 = no tier (the phase-2 form; every phase-2 price is "
                                    "unchanged at the prior).  No public gfx1201 MALL bandwidth "
                                    "figure, so m is identified on graph-mag-2 identification "
                                    "cells only (notes/graph-mag-2.md section 3)",
                      "prior_kind": "untrained"},
    "fill_bw_frac": {"value": 0.0, "unit": "x (DRAM bandwidth / CUs) per active workgroup",
                     "meaning": "GRID_FILL (graph-mag-2 M2): an under-filled grid of W active "
                                "workgroups (W = min(tiles x batch x GSU, resident window)) "
                                "reaches compute fill f_c = min(1, W/CUs) and memory fill "
                                "f_m = min(1, W*fill_bw_frac/CUs); time = smax(r/f_m, 1/f_c) "
                                "over smax(r, 1).  0 disables the term (the phase-2 form)",
                     "provenance": "prior 0 = term off; identified on gfx1201 split "
                                   "identification cells only (notes/graph-mag-2.md section 4)",
                     "prior_kind": "untrained"},
    "fill_wgp": {"value": 0.0, "unit": "switch (0 or 1)",
                 "meaning": "GRID_FILL compute-fill basis: 0 = CUs (f_c = min(1, W/CUs)); 1 = the "
                            "arch's fill slots (WGPs in WGP mode: f_c = min(1, W*cover/slots), "
                            "cover = min(1, waves per workgroup / SIMDs per slot))",
                 "provenance": "structural choice, frozen per arm before the M2 timing "
                               "(notes/graph-mag-2.md section 4)",
                 "prior_kind": "untrained"},
    "pow2_alias": {"value": 0.0, "unit": "fraction",
                   "meaning": "empirical stagger cost at compute-bound power-of-two K*bpe",
                   "provenance": "empirical edge; magnitude only from measurements in the "
                                 "training fold (notes/su0-retune.md E3a)"},
    "eff_est": {"value": 0.7, "unit": "fraction of roofline",
                "meaning": "only used to estimate a base time when none is measured",
                "provenance": "prior"},
}


def load_constants(path=CONSTANTS_PATH):
    """Calibrated constants if present, else the priors.  Returns {name: value}."""
    vals = {k: v["value"] for k, v in PRIOR_CONSTANTS.items()}
    if path and os.path.exists(path):
        with open(path) as f:
            cal = json.load(f)
        for k, v in cal.get("constants", {}).items():
            vals[k] = v["value"] if isinstance(v, dict) else v
    return vals


# ---------------------------------------------------------------------------
# Kernel-name and stagger helpers (all derivations cite the code they transcribe)
# ---------------------------------------------------------------------------
_NAME_TOKENS = {
    "MT": r"_MT(\d+)x(\d+)x(\d+)_", "SU": r"_SU(\d+)_", "SUM": r"_SUM(\d+)_",
    "SUS": r"_SUS(\d+)_", "GSU": r"_GSU(n?\d+|M)_", "GSUC": r"_GSUC(\d+)_",
    "PGR": r"_PGR(\d+)_", "WGM": r"_WGM(n?\d+)_", "WG": r"_WG(\d+)_(\d+)_(\d+)",
}


def parse_kernel_name(name):
    """Tensile kernel name -> {MT0, MT1, DU, SU, SUM, SUS, GSU, GSUC, PGR, WGM}."""
    out = {}
    if not name:
        return out
    s = name if name.endswith("_") else name + "_"
    m = re.search(_NAME_TOKENS["MT"], s)
    if m:
        out["MT0"], out["MT1"], out["DU"] = (int(m.group(i)) for i in (1, 2, 3))
    for key in ("SU", "SUM", "SUS", "GSUC", "PGR"):
        m = re.search(_NAME_TOKENS[key], s)
        if m:
            out[key] = int(m.group(1))
    m = re.search(_NAME_TOKENS["GSU"], s)
    if m:
        g = m.group(1)
        out["GSU"] = g if g == "M" else int(g.replace("n", "-"))
    m = re.search(_NAME_TOKENS["WGM"], s)
    if m:
        out["WGM"] = int(m.group(1).replace("n", "-"))
    return out


def parse_mt(mt):
    parts = [int(x) for x in str(mt).lower().replace("mt", "").split("x")[:3]]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def stride_shift(su_stride, depthu, bpe):
    """Solution.py:5531-5548: StaggerUStride below DepthU*bpe is raised to it (shift 0)."""
    click_floor = depthu * bpe
    if su_stride in (None, -1, 0) or su_stride < click_floor:
        return 0
    return int(math.ceil(math.log2(su_stride / click_floor)))


def resolved_gsu(cell):
    """Resolve a static-grid launch without replacing the incumbent's requested GSU."""
    requested = cell.get('GSU', 1)
    if requested not in (-1, '-1'):
        return int(requested) if str(requested).isdigit() and int(requested) > 0 else 1
    from steer8.regime import auto_gsu

    if (cell.get('grouped') or cell.get('packBatchDims') or cell.get('transposeC01')
            or any(int(cell.get(field) or 0) <= 0 for field in ('MT0', 'MT1', 'DU'))):
        raise ValueError('auto GSU requires unpacked single-GEMM geometry (MT0, MT1, DU)')
    params = dict(gsu=-1, mt0=int(cell['MT0']), mt1=int(cell['MT1']), du=int(cell['DU']),
                  ga=3 if cell.get('GA') in (3, '3') else cell.get('GA'),
                  wg_threads=cell.get('wg_threads', 256), sync_per_wg=cell.get('sync_per_wg', 8))
    return auto_gsu(params, int(cell['M']), int(cell['N']), int(cell['K']),
                    int(cell.get('batch') or 1), arch_of(cell)['cu'])


def effective_su(su, shift, K, depthu, gsu=1, pgr=None, *, cell=None):
    """Largest device mask across splits, including the q+1 remainder (KWA:8508-8521)."""
    if gsu in (-1, '-1'):
        if cell is None:
            raise ValueError('auto GSU requires a launch cell')
        gsu = resolved_gsu(dict(cell, GSU=-1, K=K, DU=depthu))
    if not su or not depthu:
        return 0
    loop_counter = ceil_div(K // depthu, max(1, gsu))
    if isinstance(pgr, int) and pgr >= 3 and loop_counter <= pgr - 1:
        return 0
    cur = int(su)
    while cur >= 1 and loop_counter < (cur << shift):
        cur >>= 1
    return cur


def tiles_along(mapping, t0, t1, batch):
    """Distinct driver values for StaggerUMapping (KernelWriterAssembly.py:8525-8555)."""
    return {0: t0, 1: t1, 2: batch, 3: t0 * t1 * batch}.get(int(mapping), 1)


def ceil_div(a, b):
    return -(-int(a) // int(b))


# ---------------------------------------------------------------------------
# Regime: everything a performance edge may condition on, derived from the cell + arch.
# ---------------------------------------------------------------------------
def dtype_of(cell):
    return str(cell.get("dtype", "f16")).lower()


def arch_of(cell):
    a = ARCH.get(cell.get("arch", "gfx1201"))
    if a is None or not a.get("cu"):
        raise ValueError(f"arch {cell.get('arch')} has no public constants yet")
    return a


def regime(cell):
    """Regime variables of a cell (problem x kernel x arch).  Public-spec roofline only."""
    a = arch_of(cell)
    dt = dtype_of(cell)
    bpe = cell.get("bpe") or BPE.get(dt, 2)
    bpe_b = BPE.get(cell.get("dtypeB"), bpe) if cell.get("dtypeB") else bpe
    bpe_d = cell.get("bpe_d") or (2 if bpe == 2 else 4)
    M, N, K = int(cell["M"]), int(cell["N"]), int(cell["K"])
    batch = int(cell.get("batch", 1) or 1)
    by = batch * (M * K * bpe + N * K * bpe_b + M * N * bpe_d)
    fl = 2.0 * M * N * K * batch
    peak = peak_tflops(a, dt)
    t_mem = by / (a["dram_gbs"] * 1e3)            # us
    t_comp = fl / (peak * 1e6)                     # us
    mt0, mt1, du = int(cell.get("MT0") or 0), int(cell.get("MT1") or 0), int(cell.get("DU") or 0)
    t0 = max(1, ceil_div(M, mt0)) if mt0 else 1
    t1 = max(1, ceil_div(N, mt1)) if mt1 else 1
    g = resolved_gsu(cell)
    wg = t0 * t1 * batch * g
    iters = (ceil_div(K, du) if du else 0)
    cache = cell.get("cache")
    if cache not in (None, "", "warm", "cold"):
        raise ValueError(f"cache must be warm or cold, got {cache!r}")
    return {
        "bpe": bpe, "bpe_b": bpe_b, "bpe_d": bpe_d, "bytes": by, "flops": fl,
        "t_mem_us": t_mem, "t_comp_us": t_comp, "rho": t_mem / t_comp if t_comp else 0.0,
        "t_est_us": max(t_mem, t_comp) / 0.7,
        "tiles0": t0, "tiles1": t1, "wg": wg, "occupancy": wg / a["cu"],
        "iters": iters, "iters_per_wg": (iters // g if g else iters),
        "a_bytes": M * K * bpe, "a_fits_mall": (M * K * bpe) <= a["mall_mb"] * 2 ** 20,
        # MALL_RESIDENCY (graph-mag-2 M1): the whole warm working set fits the MALL.  A warm
        # repeated call (every bench in this campaign) keeps it resident; cache=cold (e.g.
        # weights streamed once per call in production) prices the DRAM tier instead.
        "mall_resident": (cache != "cold" and bool(a.get("mall_tier_camping")) and
                          by <= (a.get("mall_mb") or 0) * 2 ** 20),
        "tokens": N, "token_band": token_band(N), "k_band": k_band(K),
    }


def token_band(n):
    for lo, hi, name in ((0, 2, "t1"), (2, 32, "t16"), (32, 96, "t64"), (96, 256, "t128"),
                         (256, 1024, "t512"), (1024, 4096, "t2048"), (4096, 1 << 62, "t8192")):
        if lo <= n < hi:
            return name
    return "t?"


def k_band(k):
    if k < 2048:
        return "K<2k"
    if k <= 4096:
        return "K2-4k"
    if k <= 8192:
        return "K4-8k"
    return "K>8k"


def rho_band(rho):
    if rho >= 2.0:
        return "memory"
    if rho >= 0.6:
        return "transition"
    return "compute"


# ---------------------------------------------------------------------------
# Graph v2 content.  One table per node kind and edge kind; `build` serializes it.
# ---------------------------------------------------------------------------
CPP = "projects/hipblaslt/tensilelite/src/ContractionSolution.cpp"
KWA = "projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py"
SOL = "projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py"
NAMING = "projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Naming.py"


def _node(nid, kind, **kw):
    d = {"id": nid, "kind": kind}
    d.update(kw)
    return d


V2_NODES = [
    # --- runtime / internal arguments (packed in internalArg0; codegen-inert) ------------
    _node("StaggerU", "runtime_arg", v1="tunable", packed="internalArg0[23:16]",
          at=[f"{NAMING}:81-91 (internal args)", f"{CPP}:1716-1721 (USO clamp)"]),
    _node("StaggerUMapping", "runtime_arg", v1="tunable", packed="internalArg0[31:29]",
          values={"0": "wg0 (free0 tile index)", "1": "wg1 (free1)", "2": "wg2 (batch)",
                  "3": "wgSerial", "4": "debug: max offset"}, at=[f"{KWA}:8525-8555"]),
    _node("strideShift", "runtime_arg", v1="derived(StaggerUStride)",
          packed="internalArg0[28:24]", at=[f"{SOL}:5546-5548"]),
    _node("GlobalSplitU", "runtime_arg", v1="tunable",
          note="runtime on SupportUserGSU builds: GSU masked to 'M' in the name",
          at=["notes/uso-column-mode.md section 5 (byte-identical .co for GSU 1->g)"]),
    _node("GlobalSplitUCoalesced", "runtime_arg", v1="tunable", packed="bit 15",
          at=["notes/graph-delta.md section 5"]),
    _node("SU_eff", "derived_runtime", expr="device clamp: halve SU while loopCounter < SU<<shift",
          at=[f"{KWA}:8498-8522", "tools/staggeru_effective.py"]),
    # --- features / modes ------------------------------------------------------------------
    _node("USO", "feature", api="HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT",
          modes={"1": "two-sided (row and column uniform): clamp SU, mapping, shift to 0",
                 "2": "column-only (pt/uso-column-mode): mapping := 0, keep SU and shift"},
          at=["projects/hipblaslt/library/include/hipblaslt/hipblaslt.h:442", f"{CPP}:1716-1721",
              f"{CPP}:7026 (uniformSummationOrderSupported), {CPP}:7395 (checkUniformSummationOrder)", "notes/uniform-summation-order.md", "notes/uso-column-mode.md"]),
    _node("StripA", "feature", layout="A repacked into contiguous MT0-row strips per K block",
          at=["notes/codex-remap-r2.md"], requires=["PREPACKED_WEIGHTS"]),
    _node("PanelPitchA", "feature", layout="A row pitch padded by G=256 B per M tile",
          at=["notes/codex-remap.md"], requires=["PREPACKED_WEIGHTS"]),
    _node("PanelPitchB", "feature", layout="B (activation) pitch pad", at=["notes/codex-remap-r2.md"],
          status="falsified (gate128 slower)"),
    _node("SummationSplit", "feature",
          meaning="option B: GlobalSplitU=g with GlobalSplitUCoalesced=0 and deterministic GA "
                  "(MultipleBuffer); the summation index drives the K-start offset",
          at=["notes/graph-delta.md section 5", "notes/uso-column-mode.md section 5"]),
    _node("StreamK", "feature", at=["notes/feature-enable.md section 2.2",
                                    "graph/streamk-graph-edit.json"]),
    _node("WorkQueueStealing", "feature", at=["notes/codex-ws.md", "notes/streamk-graph-edit.md"]),
    _node("StreamKDynamicQueue", "feature", label="Stream-K dynamic work queue (WA=queue)",
          at=["notes/codex-ws.md", "notes/feature-enable-p3.md (sk4_dyn arm)"]),
    _node("KRing", "feature", meaning="K-ring rotation of the stagger wrap (codex-col-parity R)",
          at=["origin/pt/codex-col-parity:polymorphic-tensile/notes/codex-col-parity.md"]),
    _node("KernelSubstitution", "feature",
          meaning="choose a different tuned kernel (e.g. DepthU 64->128, MT0 96->24): "
                  "INADMISSIBLE under the no-kernel-substitution directive; baseline only",
          at=["notes/su0-retune.md Task 3", "notes/graph-edit-procedure.md V2"]),
    # --- contracts ---------------------------------------------------------------------------
    _node("PREPACKED_WEIGHTS", "contract",
          meaning="the caller stores A (weights) in the edited layout once; per-call packing "
                  "is rejected (codex-remap-r2: +150..+185%)"),
    _node("WORKSPACE", "contract", meaning="caller-provided workspace for partials"),
    # --- correctness ---------------------------------------------------------------------------
    _node("ROW_UNIFORM", "correctness", meaning="row-wise USO equivalence"),
    _node("COL_UNIFORM", "correctness",
          meaning="column-wise USO equivalence (PyTorch nn.Linear: per token)"),
    _node("RUN_TO_RUN", "correctness", meaning="bitwise run-to-run determinism"),
    # --- USO gate refusal clauses ------------------------------------------------------------
    _node("GATE_ATOMIC_GSU", "gate_clause", at=[f"{CPP}:7026 (uniformSummationOrderSupported), {CPP}:7395 (checkUniformSummationOrder)"],
          predicate="GlobalAccumulation in {0,1} (atomic) and GSU>1"),
    _node("GATE_STREAMK", "gate_clause", at=[f"{CPP}:7026 (uniformSummationOrderSupported), {CPP}:7395 (checkUniformSummationOrder)"],
          predicate="StreamKAtomic or Stream-K splits"),
    _node("GATE_PACKED_INDEX", "gate_clause", predicate="packed free/summation index"),
    _node("GATE_MX", "gate_clause", predicate="MX scaled types"),
    _node("GATE_HANDWRITTEN", "gate_clause", predicate="handwritten kernels"),
    # --- mechanisms ----------------------------------------------------------------------------
    _node("K_START_SPREAD", "mechanism", symbol="S",
          expr="S = min(SU_eff, tiles_along(mapping)) (stagger) x distinct split phases (option B)",
          at=["graph/graph-delta.json mechanism", "notes/graph-delta.md section 2"]),
    _node("TILE_PHASE_SPREAD", "mechanism", symbol="S_p",
          expr="PanelPitchA: distinct per-tile channel phases = min(C, tiles0, P/pitch)"),
    _node("ROW_PHASE_DIVERSITY", "mechanism", symbol="R",
          expr="R = min(C, P / max(granule, gcd(K*bpe, P))), P = C*granule"),
    _node("ROW_CHUNK_SPAN", "mechanism", symbol="G",
          expr="natural: ceil(DU*bpe/granule); StripA: ceil(MT0*DU*bpe/granule)"),
    _node("CHANNEL_DIVERSITY", "mechanism", symbol="D_g",
          expr="D_g = min(C, S * S_p * R * G)  (StripA: C)"),
    _node("WG_CHANNEL_SPAN", "mechanism", symbol="D_l", expr="D_l = min(C, R * G)"),
    _node("PHASE_LOCK", "mechanism", symbol="sigma", expr="sigma = I0/(I0 + iters_per_wg)"),
    _node("MEMORY_BOUNDNESS", "mechanism", symbol="r",
          expr="r = rho/rho0; memory-side inflation x enters as the roofline ratio "
               "smax(r*(1+x),1)/smax(r,1), smax = 4-norm (roof_log; the legacy weight "
               "phi = rho^2/(rho^2+rho0^2) is not used by log_cost)"),
    _node("MALL_RESIDENCY", "mechanism", symbol="m",
          expr="resident = cache != cold and batch*(M*K*bpe_A + N*K*bpe_B + M*N*bpe_D) <= "
               "mall_bytes (arch flag mall_tier_camping); when resident the memory side of the "
               "camping roofline is the MALL tier: r = rho/(rho0*m), m = mall_bw_ratio",
          at=["notes/graph-mag-2.md section 3 (M1)"]),
    _node("GRID_FILL", "mechanism", symbol="f",
          expr="W = min(tiles0*tiles1*batch*GSU, resident window); f_c = min(1, W/CUs) "
               "(fill_wgp 0) or min(1, W*cover/fill_slots) (fill_wgp 1, WGP mode), "
               "f_m = min(1, W*fill_bw_frac/CUs); dlnT = ln(smax(r/f_m, 1/f_c)/smax(r, 1)), "
               "r = the camping roofline's r (tier-aware)",
          at=["notes/graph-mag-2.md section 4 (M2)"]),
    _node("CHANNEL_CAMPING", "mechanism",
          expr="dlnT = ln(smax(r*(1 + kappa_camp*sigma*h(D_g)), 1)/smax(r, 1)), r = rho/rho0, "
               "h(D)=(C/D-1)/(C-1), smax = 4-norm"),
    _node("CONCURRENCY_WINDOW", "derived_runtime",
          expr="PROXY: the first CUs x occupancy workgroups (occupancy defaults to 1: the first "
               "64 on gfx1201) of the GSU-expanded grid in DefaultWGM dispatch order, each a "
               "(tile, split) pair (WorkGroupMappingAlgos.py:359-439). Not the CUOccupancy "
               "metadata (on RDNA that counts workgroups per WGP = two CUs, "
               "KernelWriterAssembly.py:394,3104) and not the measured concurrent set "
               "(codex-review-2 08:55)"),
    _node("SHARED_OPERAND_REUSE", "mechanism",
          expr="reuse_excess = sum over resident panel groups of distinct K starts x panel "
               "bytes / (groups x panel bytes) - 1 (A grouped by t0, B by t1); priced since "
               "graph-v2/3, previously an unpriced empirical node (WGM NMI)"),
    _node("WG_SPAN_PENALTY", "mechanism",
          expr="dlnT = ln(smax(r*(1 + kappa_local*h(D_l)), 1)/smax(r, 1))"),
    _node("REDUCTION_TRAFFIC", "mechanism",
          expr="bytes = 2*g*M*N*acc_bpe; dlnT = ln(1 + reduce_eff*bytes/BW/T_base)"),
    _node("EXTRA_LAUNCH", "mechanism", expr="dlnT = ln(1 + launch_us/T_base)"),
    _node("SPLIT_OVERHEAD", "mechanism", expr="dlnT = ln(1 + split_wg_cost*(g-1))"),
    _node("PACKING_COST", "mechanism", expr="per-call repack: 2*|A|/BW per call (rejected)"),
    _node("TAIL_WAVE_FILL", "mechanism",
          expr="Stream-K critical path ceil(T*I/G) vs dp_waves*ceil(I/gsu) (feature_enable.py:578)"),
    _node("PARTIAL_TILE_FIXUP", "mechanism",
          expr="c_fix = 2*MT0*MT1*ws_bpe/((MT0+MT1)*DU*bpe) per split tile"),
    _node("BW_SATURATION", "mechanism",
          expr="floor: t_work_edit >= traffic_edit / BW_tier; tier = smallest of L2 (per XCD), "
               "MALL, DRAM holding the A+B working set; traffic = tile panel bytes (L2/MALL) or "
               "compulsory bytes (DRAM)"),
    _node("KERNEL_FIXED_LATENCY", "mechanism",
          expr="t_work = T_base - t_fixed_us: only the work part scales with the critical path"),
    _node("SK_SETUP_COST", "mechanism", expr="dT = sk_fixed_us per launch"),
    _node("QUEUE_ATOMIC", "mechanism", expr="ws_probe_us / T_base (one extra probe per worker)"),
    _node("PERSISTENT_TILE_OVERHEAD", "mechanism",
          expr="sk_tile_us x tile segments on a Stream-K worker's critical path"),
    _node("STEAL_BOUND", "mechanism", expr="|gain| <= 1/ceil(T/G) (notes/streamk-graph-edit.md 5)"),
    _node("POW2_K_ALIAS", "mechanism", empirical=True,
          expr="stagger costs pow2_alias when rho<0.5 and K*bpe in {16384, 32768}",
          at=["notes/su0-retune.md E3a", "notes/graph-edit-procedure.md V1b"]),
    _node("SCALAR_LOOP_OVERHEAD", "mechanism", expr="scalar instructions per mainloop iteration"),
    _node("TIME", "mechanism", expr="ln T = ln T_base + sum of mechanism contributions"),
    # --- regime variables ------------------------------------------------------------------------
    _node("tokens", "regime", expr="N (free1) in the bench convention M=N_out, N=tokens"),
    _node("N_out", "regime", expr="M (free0)"),
    _node("Ksize", "regime", expr="K (summation)"),
    _node("dtype_bpe", "regime"), _node("arch", "regime"),
    _node("cu_count", "regime", arch_param=True), _node("channels", "regime", arch_param=True),
    _node("granule", "regime", arch_param=True, hypothesis=True),
    _node("mall_bytes", "regime", arch_param=True),
    _node("rho", "regime", expr="T_mem/T_comp from public peak FLOPs and DRAM BW"),
    _node("occupancy", "regime", expr="workgroups / CUs"),
    _node("iters_per_wg", "regime", expr="ceil(K/DU)/GSU"),
    _node("tiles0", "regime", expr="ceil(M/MT0)"), _node("tiles1", "regime", expr="ceil(N/MT1)"),
]


def _edge(eid, src, dst, kind, **kw):
    d = {"id": eid, "src": src, "dst": dst, "kind": kind}
    d.update(kw)
    return d


V2_EDGES = [
    # --- clamp (assignment constraints; propagate in the forced closure) -------------------
    _edge("clamp:USO1->StaggerU", "USO", "StaggerU", "clamp", when={"uso": 1}, set={"SU": 0},
          provenance=[{"type": "code", "at": f"{CPP}:1716-1721"}]),
    _edge("clamp:USO1->StaggerUMapping", "USO", "StaggerUMapping", "clamp", when={"uso": 1},
          set={"mapping": 0}, provenance=[{"type": "code", "at": f"{CPP}:1716-1721"}]),
    _edge("clamp:USO1->strideShift", "USO", "strideShift", "clamp", when={"uso": 1},
          set={"shift": 0}, provenance=[{"type": "code", "at": f"{CPP}:1716-1721"}]),
    _edge("clamp:USO2->StaggerUMapping", "USO", "StaggerUMapping", "clamp", when={"uso": 2},
          set={"mapping": 0},
          provenance=[{"type": "code", "at": f"{CPP}:1712-1715 (merged from pt/uso-column-mode)"}]),
    _edge("clamp:StreamK->GlobalSplitU", "StreamK", "GlobalSplitU", "clamp", when={"TPS": "SK"},
          set={"GSU": 1, "GA": "PartialsBuffer"},
          provenance=[{"type": "code", "at": "graph/streamk-graph-edit.json "
                                              "recovered_policy_edges (TileProcessingStrategy->"
                                              "GlobalSplitU, StreamKAtomic->_GlobalAccumulation)"}]),
    # --- gate (USO refusal clauses) ---------------------------------------------------------------
    _edge("gate:USO->GATE_ATOMIC_GSU", "USO", "GATE_ATOMIC_GSU", "gate",
          refuse_if={"GSU_gt": 1, "GA_in": ["0", "1", 0, 1, "atomic"]},
          status="conservative",
          note="conservative exclusion: the real rule is the launch-predicate function "
               "uniformSummationOrderLaunchObstacle (split, grid, reduction, resolved GA); this "
               "clause is not a proof that such inputs violate uniformity",
          provenance=[{"type": "code", "at": f"{CPP}:7026 (uniformSummationOrderSupported), "
                                             f"{CPP}:7142-7389 (uniformSummationOrderLaunchObstacle), "
                                             f"{CPP}:7395 (checkUniformSummationOrder)"}]),
    _edge("gate:USO->GATE_STREAMK", "USO", "GATE_STREAMK", "gate", refuse_if={"TPS": "SK"},
          status="conservative",
          note="conservative exclusion: the real rule is the launch-predicate function "
               "uniformSummationOrderLaunchObstacle (split, grid, reduction, resolved GA); this "
               "clause is not a proof that such inputs violate uniformity",
          provenance=[{"type": "code", "at": f"{CPP}:7026 (uniformSummationOrderSupported), "
                                             f"{CPP}:7142-7389 (uniformSummationOrderLaunchObstacle), "
                                             f"{CPP}:7395 (checkUniformSummationOrder)"}]),
    _edge("gate:USO->GATE_PACKED_INDEX", "USO", "GATE_PACKED_INDEX", "gate",
          refuse_if={"packed_index": True}, status="conservative",
          note="conservative exclusion: the real rule is the launch-predicate function "
               "uniformSummationOrderLaunchObstacle (split, grid, reduction, resolved GA); this "
               "clause is not a proof that such inputs violate uniformity",
          provenance=[{"type": "code", "at": f"{CPP}:7026 (uniformSummationOrderSupported), "
                                             f"{CPP}:7142-7389 (uniformSummationOrderLaunchObstacle), "
                                             f"{CPP}:7395 (checkUniformSummationOrder)"}]),
    _edge("gate:USO->GATE_MX", "USO", "GATE_MX", "gate", refuse_if={"mx": True},
          status="conservative",
          note="conservative exclusion: the real rule is the launch-predicate function "
               "uniformSummationOrderLaunchObstacle (split, grid, reduction, resolved GA); this "
               "clause is not a proof that such inputs violate uniformity",
          provenance=[{"type": "code", "at": f"{CPP}:7026 (uniformSummationOrderSupported), "
                                             f"{CPP}:7142-7389 (uniformSummationOrderLaunchObstacle), "
                                             f"{CPP}:7395 (checkUniformSummationOrder)"}]),
    _edge("gate:USO->GATE_HANDWRITTEN", "USO", "GATE_HANDWRITTEN", "gate",
          refuse_if={"handwritten": True}, status="conservative",
          note="conservative exclusion: the real rule is the launch-predicate function "
               "uniformSummationOrderLaunchObstacle (split, grid, reduction, resolved GA); this "
               "clause is not a proof that such inputs violate uniformity",
          provenance=[{"type": "code", "at": f"{CPP}:7026 (uniformSummationOrderSupported), "
                                             f"{CPP}:7142-7389 (uniformSummationOrderLaunchObstacle), "
                                             f"{CPP}:7395 (checkUniformSummationOrder)"}]),
    # --- derivations (executable; evaluated by mechanism_state) ------------------------------------
    _edge("der:StaggerU->SU_eff", "StaggerU", "SU_eff", "derivation",
          provenance=[{"type": "code", "at": f"{KWA}:8498-8522"}]),
    _edge("der:strideShift->SU_eff", "strideShift", "SU_eff", "derivation",
          provenance=[{"type": "code", "at": f"{KWA}:8498-8522"}]),
    _edge("der:DepthU->SU_eff", "DepthU", "SU_eff", "derivation",
          provenance=[{"type": "code", "at": f"{KWA}:8498-8522"}]),
    _edge("der:GlobalSplitU->SU_eff", "GlobalSplitU", "SU_eff", "derivation",
          provenance=[{"type": "code", "at": f"{KWA}:8498-8522"}]),
    _edge("der:StaggerUStride->strideShift", "StaggerUStride", "strideShift", "derivation",
          provenance=[{"type": "code", "at": f"{SOL}:5546-5548"}]),
    _edge("der:SU_eff->K_START_SPREAD", "SU_eff", "K_START_SPREAD", "derivation",
          provenance=[{"type": "code", "at": f"{KWA}:8525-8555"}]),
    _edge("der:StaggerUMapping->K_START_SPREAD", "StaggerUMapping", "K_START_SPREAD",
          "derivation", role="selects the driver axis (rewire target)",
          provenance=[{"type": "code", "at": f"{KWA}:8525-8555"}]),
    _edge("der:tiles0->K_START_SPREAD", "tiles0", "K_START_SPREAD", "derivation"),
    _edge("der:tiles1->K_START_SPREAD", "tiles1", "K_START_SPREAD", "derivation"),
    _edge("der:SummationSplit->K_START_SPREAD", "SummationSplit", "K_START_SPREAD", "derivation",
          role="summation-index driver: split j starts at j*ceil(I/g)*DU",
          provenance=[{"type": "derivation", "at": "graph/graph-delta.json offset_sources"}]),
    _edge("der:PanelPitchA->TILE_PHASE_SPREAD", "PanelPitchA", "TILE_PHASE_SPREAD", "derivation",
          provenance=[{"type": "derivation", "at": "notes/codex-remap.md"}]),
    _edge("der:Ksize->ROW_PHASE_DIVERSITY", "Ksize", "ROW_PHASE_DIVERSITY", "derivation"),
    _edge("der:dtype_bpe->ROW_PHASE_DIVERSITY", "dtype_bpe", "ROW_PHASE_DIVERSITY", "derivation"),
    _edge("der:granule->ROW_PHASE_DIVERSITY", "granule", "ROW_PHASE_DIVERSITY", "derivation"),
    _edge("der:DepthU->ROW_CHUNK_SPAN", "DepthU", "ROW_CHUNK_SPAN", "derivation"),
    _edge("der:StripA->ROW_CHUNK_SPAN", "StripA", "ROW_CHUNK_SPAN", "derivation",
          role="strip layout makes the per-iteration A chunk MT0*DU*bpe contiguous",
          provenance=[{"type": "derivation", "at": "notes/codex-remap-r2.md"}]),
    _edge("der:K_START_SPREAD->CHANNEL_DIVERSITY", "K_START_SPREAD", "CHANNEL_DIVERSITY",
          "derivation"),
    _edge("der:TILE_PHASE_SPREAD->CHANNEL_DIVERSITY", "TILE_PHASE_SPREAD", "CHANNEL_DIVERSITY",
          "derivation"),
    _edge("der:ROW_PHASE_DIVERSITY->CHANNEL_DIVERSITY", "ROW_PHASE_DIVERSITY",
          "CHANNEL_DIVERSITY", "derivation"),
    _edge("der:ROW_CHUNK_SPAN->CHANNEL_DIVERSITY", "ROW_CHUNK_SPAN", "CHANNEL_DIVERSITY",
          "derivation"),
    _edge("der:ROW_PHASE_DIVERSITY->WG_CHANNEL_SPAN", "ROW_PHASE_DIVERSITY", "WG_CHANNEL_SPAN",
          "derivation"),
    _edge("der:ROW_CHUNK_SPAN->WG_CHANNEL_SPAN", "ROW_CHUNK_SPAN", "WG_CHANNEL_SPAN",
          "derivation"),
    _edge("der:rho->MEMORY_BOUNDNESS", "rho", "MEMORY_BOUNDNESS", "derivation"),
    _edge("der:archCaps.CUCount->GRID_FILL", "archCaps.CUCount", "GRID_FILL", "derivation"),
    _edge("der:CONCURRENCY_WINDOW->GRID_FILL", "CONCURRENCY_WINDOW", "GRID_FILL", "derivation",
          note="active workgroups = min(grid, resident window)"),
    _edge("der:archCaps.FillSlots->GRID_FILL", "archCaps.FillSlots", "GRID_FILL", "derivation",
          note="fill_wgp form: compute slots = WGPs in WGP mode (gfx1201: 32 x 4 SIMD32)"),
    _edge("der:WorkGroup->GRID_FILL", "WorkGroup", "GRID_FILL", "derivation",
          note="fill_wgp form: a workgroup covers min(1, waves/SIMDs per slot) of its slot"),
    _edge("perf:SummationSplit->GRID_FILL", "SummationSplit", "GRID_FILL", "perf", sign="-",
          magnitude={"form": "W -> g*W: f_c, f_m rise toward 1 on an under-filled grid",
                     "params": ["fill_bw_frac"]},
          regime={"under_filled": "tiles0*tiles1*batch < CUs (f < 1)"},
          provenance=[{"type": "measurement",
                       "at": "data/graph_mag_split_cells_gfx1201.csv (1792x128x12800: s2-s8 "
                             "faster than base); notes/graph-mag-2.md 4"}],
          confidence="low"),
    _edge("perf:GRID_FILL->TIME", "GRID_FILL", "TIME", "perf", sign="+",
          magnitude={"form": "ln(smax(r/f_m, 1/f_c)/smax(r, 1))", "params": ["fill_bw_frac"]},
          regime={"under_filled": True}, confidence="low"),
    _edge("der:mall_bytes->MALL_RESIDENCY", "mall_bytes", "MALL_RESIDENCY", "derivation",
          note="working set batch*(A+B+D) bytes against the arch's MALL capacity"),
    _edge("perf:MALL_RESIDENCY->MEMORY_BOUNDNESS", "MALL_RESIDENCY", "MEMORY_BOUNDNESS", "perf",
          sign="-", magnitude={"form": "r = rho/(rho0*m) when resident (m = mall_bw_ratio >= 1)",
                               "params": ["mall_bw_ratio"]},
          regime={"mall_resident": True, "arch": "gfx1201 (mall_tier_camping)"},
          provenance=[{"type": "measurement",
                       "at": "data/graph_mag_probe_gfx1201.csv ID cells (graph-mag-2 design: "
                             "N>=128 clamp costs ~0 inside the MALL); notes/graph-mag-2.md 3"}],
          confidence="low"),
    _edge("der:iters_per_wg->PHASE_LOCK", "iters_per_wg", "PHASE_LOCK", "derivation"),
    # --- breaks (correctness predicates; the axis theorem) -----------------------------------------
    _edge("breaks:row", "K_START_SPREAD", "ROW_UNIFORM", "breaks",
          predicate="SU_eff>=2 and mapping in {0,3} and tiles0>=2",
          provenance=[{"type": "measurement", "at": "notes/uniform-summation-order.md Q3(b) 180/180"}]),
    _edge("breaks:col", "K_START_SPREAD", "COL_UNIFORM", "breaks",
          predicate="SU_eff>=2 and mapping in {1,3} and tiles1>=2",
          provenance=[{"type": "measurement", "at": "notes/uso-fp8-r2.md 168/168"}]),
    _edge("breaks:streamk", "StreamK", "ROW_UNIFORM", "breaks", predicate="Stream-K splits a tile"),
    _edge("breaks:streamk_col", "StreamK", "COL_UNIFORM", "breaks", predicate="Stream-K splits a tile"),
    _edge("breaks:atomic_gsu", "GlobalSplitU", "RUN_TO_RUN", "breaks",
          predicate="GSU>1 and GA atomic"),
    # --- requires ------------------------------------------------------------------------------------
    _edge("req:StripA->PREPACKED_WEIGHTS", "StripA", "PREPACKED_WEIGHTS", "requires"),
    _edge("req:PanelPitchA->PREPACKED_WEIGHTS", "PanelPitchA", "PREPACKED_WEIGHTS", "requires"),
    _edge("req:SummationSplit->WORKSPACE", "SummationSplit", "WORKSPACE", "requires",
          also="GA in {2,3,4} (deterministic MultipleBuffer)"),
    _edge("req:StreamK->WORKSPACE", "StreamK", "WORKSPACE", "requires"),
    _edge("req:WorkQueueStealing->StreamK", "WorkQueueStealing", "StreamK", "requires",
          also="SK4 DynamicWorkQueue"),
    # --- performance edges ------------------------------------------------------------------------------
    _edge("perf:StaggerU->K_START_SPREAD", "StaggerU", "K_START_SPREAD", "perf", sign="+",
          magnitude={"form": "S = min(SU_eff, tiles_along(mapping))"}, regime={},
          provenance=[{"type": "derivation", "at": f"{KWA}:8525-8555"},
                      {"type": "measurement", "at": "notes/graph-delta.md section 6"}],
          confidence="high"),
    _edge("perf:CHANNEL_DIVERSITY->CHANNEL_CAMPING", "CHANNEL_DIVERSITY", "CHANNEL_CAMPING", "perf",
          sign="-", magnitude={"form": "h(D_g) = (C/D_g - 1)/(C - 1)", "params": ["channels"]},
          regime={"memory_bound": "r = rho/rho0 near or above 1"},
          provenance=[{"type": "derivation", "at": "notes/graph-core.md section 3"}],
          confidence="medium"),
    _edge("perf:MEMORY_BOUNDNESS->CHANNEL_CAMPING", "MEMORY_BOUNDNESS", "CHANNEL_CAMPING", "perf",
          sign="+", magnitude={"form": "ln(smax(r*(1+x),1)/smax(r,1)), r = rho/rho0 (roofline max, "
                                       "4-norm)", "params": ["rho0"]},
          provenance=[{"type": "derivation", "at": "public roofline"}], confidence="medium"),
    _edge("perf:PHASE_LOCK->CHANNEL_CAMPING", "PHASE_LOCK", "CHANNEL_CAMPING", "perf", sign="+",
          magnitude={"form": "sigma(I) = I0/(I0+I)", "params": ["I0"]},
          provenance=[{"type": "measurement", "at": "data/uso_r2_cells_gfx1201.csv (K trend at "
                                                    "fixed kernel)"}], confidence="low"),
    _edge("perf:CHANNEL_CAMPING->TIME", "CHANNEL_CAMPING", "TIME", "perf", sign="+",
          magnitude={"form": "roof_log(r, kappa_camp*sigma(I)*h_g) = ln(smax(r*(1+kappa_camp*"
                             "sigma(I)*h_g),1)/smax(r,1)), h_g = w_A*h(D_g)+(1-w_A)*h(D_g_B), "
                             "r = rho/rho0, smax = 4-norm", "params": ["kappa_camp"]},
          provenance=[{"type": "measurement", "at": "graph/measurements.csv (calibrated)"}],
          confidence="medium"),
    _edge("der:WorkGroupMapping->CONCURRENCY_WINDOW", "WorkGroupMapping", "CONCURRENCY_WINDOW",
          "derivation", provenance=[{"type": "code", "at": "tensilelite/tensilelite/Components/"
                                                         "WorkGroupMappingAlgos.py:359-439"}]),
    _edge("der:archCaps.CUCount->CONCURRENCY_WINDOW", "archCaps.CUCount", "CONCURRENCY_WINDOW",
          "derivation"),
    _edge("der:CONCURRENCY_WINDOW->CHANNEL_CAMPING", "CONCURRENCY_WINDOW", "CHANNEL_CAMPING",
          "derivation", note="K-start phases are counted over the RESIDENT tiles only"),
    _edge("der:CONCURRENCY_WINDOW->SHARED_OPERAND_REUSE", "CONCURRENCY_WINDOW",
          "SHARED_OPERAND_REUSE", "derivation"),
    _edge("perf:StaggerUMapping->SHARED_OPERAND_REUSE", "StaggerUMapping", "SHARED_OPERAND_REUSE",
          "perf", sign="+/-", magnitude={"form": "reuse_excess(mapping, SU_eff, window)"},
          regime={"unconditional": True},
          provenance=[{"type": "measurement", "at": "notes/codex-col-parity.md:262-273 and "
                                                    "graph/edits/codex-col-parity-band.json "
                                                    "(column mode slower where B panels are "
                                                    "shared by the resident M tiles)"}],
          confidence="low"),
    _edge("perf:SHARED_OPERAND_REUSE->TIME", "SHARED_OPERAND_REUSE", "TIME", "perf", sign="+",
          magnitude={"form": "roof_log(r, max(0,kappa_reuse)*reuse_excess) = "
                             "ln(smax(r*(1+max(0,kappa_reuse)*reuse_excess),1)/smax(r,1))",
                     "params": ["kappa_reuse"]}, regime={"unconditional": True},
          provenance=[{"type": "measurement", "at": "graph/measurements.csv (calibrated)"}],
          confidence="low"),
    _edge("perf:WG_CHANNEL_SPAN->WG_SPAN_PENALTY", "WG_CHANNEL_SPAN", "WG_SPAN_PENALTY", "perf",
          sign="-", magnitude={"form": "h(D_l)"}, confidence="low"),
    _edge("perf:WG_SPAN_PENALTY->TIME", "WG_SPAN_PENALTY", "TIME", "perf", sign="+",
          magnitude={"form": "roof_log(r, max(0,kappa_local)*h_l) = ln(smax(r*(1+max(0,"
                             "kappa_local)*h_l),1)/smax(r,1)), h_l = w_A*h(D_l)+(1-w_A)*h(D_l_B)",
                     "params": ["kappa_local"]},
          provenance=[{"type": "measurement", "at": "layout edits only (codex-remap)"}],
          confidence="low"),
    _edge("perf:SummationSplit->REDUCTION_TRAFFIC", "SummationSplit", "REDUCTION_TRAFFIC", "perf",
          sign="+", magnitude={"form": "2*g*M*N*acc_bpe bytes / DRAM BW", "params": ["reduce_eff"]},
          provenance=[{"type": "derivation", "at": "bench/gfx1201/results/"
                                                   "uso_col_optb_bytes_gfx1201.csv (workspace)"}],
          confidence="medium"),
    _edge("perf:SummationSplit->EXTRA_LAUNCH", "SummationSplit", "EXTRA_LAUNCH", "perf", sign="+",
          magnitude={"form": "launch_us / T_base", "params": ["launch_us"]}, confidence="medium"),
    _edge("perf:SummationSplit->SPLIT_OVERHEAD", "SummationSplit", "SPLIT_OVERHEAD", "perf",
          sign="+", magnitude={"form": "split_wg_cost*(g-1)", "params": ["split_wg_cost"]},
          confidence="low"),
    _edge("perf:REDUCTION_TRAFFIC->TIME", "REDUCTION_TRAFFIC", "TIME", "perf", sign="+",
          magnitude={"form": "ln(1 + t_red/T_base) when g > 1, t_red = 2*g*M*N*4 B*batch / "
                             "DRAM BW * reduce_eff (log_cost)", "params": ["reduce_eff"]},
          confidence="medium"),
    _edge("perf:EXTRA_LAUNCH->TIME", "EXTRA_LAUNCH", "TIME", "perf", sign="+",
          magnitude={"form": "ln(1 + launch_us/T_base) when g > 1 (log_cost)",
                     "params": ["launch_us"]}, confidence="medium"),
    _edge("perf:SPLIT_OVERHEAD->TIME", "SPLIT_OVERHEAD", "TIME", "perf", sign="+",
          magnitude={"form": "ln(1 + max(0,split_wg_cost)*(g-1)) when g > 1 (log_cost)",
                     "params": ["split_wg_cost"]}, confidence="low"),
    _edge("perf:StreamK->TAIL_WAVE_FILL", "StreamK", "TAIL_WAVE_FILL", "perf", sign="-",
          magnitude={"form": "path_ratio = (sk_path + fix)/dp_path, sk_path = ceil(T*I/G), "
                             "dp_path = ceil(T*gsu/slots)*ceil(I/gsu)"},
          provenance=[{"type": "derivation", "at": "tools/feature_enable.py:578-715"}],
          confidence="medium"),
    _edge("perf:StreamK->PARTIAL_TILE_FIXUP", "StreamK", "PARTIAL_TILE_FIXUP", "perf", sign="+",
          magnitude={"form": "fix = c_fix iterations if a workgroup boundary falls inside a "
                             "tile; traffic + 2*MT0*MT1*ws_bpe per inside boundary"},
          provenance=[{"type": "derivation", "at": "tools/feature_enable.py:677-690"}]),
    _edge("perf:BW_SATURATION->TIME", "BW_SATURATION", "TIME", "perf", sign="+",
          magnitude={"form": "t_work_sk = max(t_work*(sk_path+fix)/dp_path, traffic_sk/BW_tier);"
                             " dT/T = (t_work_sk - t_work)/T_base",
                     "params": ["t_fixed_us"]},
          provenance=[{"type": "derivation", "at": "tools/graph_core.py:streamk_structure"},
                      {"type": "measurement", "at": "data/feature_enable_p2_measured_gfx942.csv, "
                                                    "data/feature_enable_p2_measured_gfx950.csv"}],
          confidence="medium"),
    _edge("perf:KERNEL_FIXED_LATENCY->TIME", "KERNEL_FIXED_LATENCY", "TIME", "perf", sign="0",
          magnitude={"form": "dilutes every critical-path change by t_work/T_base",
                     "params": ["t_fixed_us"]}),
    _edge("perf:StreamK->PERSISTENT_TILE_OVERHEAD", "StreamK", "PERSISTENT_TILE_OVERHEAD", "perf",
          sign="+", magnitude={"form": "sk_tile_us x segments / T_base", "params": ["sk_tile_us"]},
          regime={"unconditional": True},
          provenance=[{"type": "measurement", "at": "data/codex_ws_measured.csv (Q/A grows with "
                                                    "the items per worker: cells 8, 24)"}],
          confidence="low"),
    _edge("perf:PERSISTENT_TILE_OVERHEAD->TIME", "PERSISTENT_TILE_OVERHEAD", "TIME", "perf",
          sign="+", magnitude={"form": "additive us"}, regime={"unconditional": True}),
    _edge("perf:StreamK->SK_SETUP_COST", "StreamK", "SK_SETUP_COST", "perf", sign="+",
          magnitude={"form": "ln(1 + sk_fixed_us/T_base)", "params": ["sk_fixed_us"]},
          provenance=[{"type": "measurement", "at": "notes/feature-enable.md 11.4 (gfx950 inert "
                                                    "S0b/S0c +5..+8%: INERT FALSIFIED)"}]),
    _edge("perf:WorkQueueStealing->STEAL_BOUND", "WorkQueueStealing", "STEAL_BOUND", "perf",
          sign="-", magnitude={"form": "|gain| <= 1/ceil(T/G); 0 on an idle machine"},
          provenance=[{"type": "derivation", "at": "notes/streamk-graph-edit.md section 5"}]),
    _edge("perf:WorkQueueStealing->QUEUE_ATOMIC", "WorkQueueStealing", "QUEUE_ATOMIC", "perf",
          sign="+", magnitude={"form": "ws_probe_us / T_base", "params": ["ws_probe_us"]}),
    # --- price terms into TIME (Codex 08:14: every priced term is an edge of the graph, and
    #     the supplied graph's mechanism -> TIME edges switch the terms on and off in predict)
    _edge("perf:TAIL_WAVE_FILL->TIME", "TAIL_WAVE_FILL", "TIME", "perf", sign="-",
          magnitude={"form": "critical path t_work*sk_path/dp_path, max'ed with the BW floor",
                     "params": ["t_fixed_us"]},
          provenance=[{"type": "derivation", "at": "tools/graph_core.py:streamk_from_structure"}],
          confidence="medium"),
    _edge("perf:PARTIAL_TILE_FIXUP->TIME", "PARTIAL_TILE_FIXUP", "TIME", "perf", sign="+",
          magnitude={"form": "c_fix iterations on the critical path; 2*MT0*MT1*ws_bpe bytes per "
                             "inside boundary in the BW floor"},
          provenance=[{"type": "derivation", "at": "tools/feature_enable.py:677-690"}],
          confidence="medium"),
    _edge("perf:SK_SETUP_COST->TIME", "SK_SETUP_COST", "TIME", "perf", sign="+",
          magnitude={"form": "additive sk_fixed_us", "params": ["sk_fixed_us"]},
          provenance=[{"type": "measurement", "at": "notes/feature-enable.md 11.4"}],
          confidence="low"),
    _edge("perf:QUEUE_ATOMIC->TIME", "QUEUE_ATOMIC", "TIME", "perf", sign="+",
          magnitude={"form": "additive ws_probe_us (identified on ONE training problem, WS24)",
                     "params": ["ws_probe_us"]},
          provenance=[{"type": "measurement", "at": "data/codex_ws_measured.csv"}],
          confidence="low"),
    _edge("perf:STEAL_BOUND->TIME", "STEAL_BOUND", "TIME", "perf", sign="-",
          magnitude={"form": "bound only: |gain| <= 1/ceil(T/G); unpriced (0) on an idle machine"},
          regime={"machine": "skewed / non-idle"},
          provenance=[{"type": "derivation", "at": "notes/streamk-graph-edit.md section 5"}],
          confidence="low"),
    _edge("perf:POW2_K_ALIAS->TIME", "POW2_K_ALIAS", "TIME", "perf", sign="+", empirical=True,
          magnitude={"form": "ln(1 + pow2_alias)", "params": ["pow2_alias"]},
          regime={"rho_lt": 0.5, "k_bytes_in": [16384, 32768]},
          provenance=[{"type": "measurement", "at": "notes/su0-retune.md E3a"}],
          confidence="low"),
    _edge("perf:StripA->PACKING_COST", "StripA", "PACKING_COST", "perf", sign="+",
          magnitude={"form": "per-call repack 2*|A|/BW unless PREPACKED_WEIGHTS"},
          regime={"contract_absent": "PREPACKED_WEIGHTS"},
          provenance=[{"type": "measurement", "at": "notes/codex-remap-r2.md:360-363"}],
          confidence="medium"),
    _edge("perf:PanelPitchA->PACKING_COST", "PanelPitchA", "PACKING_COST", "perf", sign="+",
          magnitude={"form": "per-call repack 2*|A|/BW unless PREPACKED_WEIGHTS"},
          regime={"contract_absent": "PREPACKED_WEIGHTS"},
          provenance=[{"type": "measurement", "at": "notes/codex-remap-r2.md:360-363"}],
          confidence="medium"),
    _edge("perf:PACKING_COST->TIME", "PACKING_COST", "TIME", "perf", sign="+",
          magnitude={"form": "ln(1 + 2*|A|/(BW*T_base))"},
          regime={"contract_absent": "PREPACKED_WEIGHTS"},
          provenance=[{"type": "derivation", "at": "tools/graph_core.py:log_cost"}],
          confidence="medium"),
    _edge("perf:StaggerU->POW2_K_ALIAS", "StaggerU", "POW2_K_ALIAS", "perf", sign="+",
          empirical=True, magnitude={"form": "pow2_alias", "params": ["pow2_alias"]},
          regime={"rho_lt": 0.5, "k_bytes_in": [16384, 32768]},
          provenance=[{"type": "measurement", "at": "notes/su0-retune.md E3a; "
                                                    "notes/graph-edit-procedure.md V1b"}],
          confidence="low"),
    _edge("perf:WorkGroupMapping->SHARED_OPERAND_REUSE", "WorkGroupMapping", "SHARED_OPERAND_REUSE",
          "perf", sign="+-", empirical=True,
          provenance=[{"type": "measurement", "at": "notes/graph-edit-procedure.md (WGM NMI "
                                                    "strongest, winner rank ~550/780)"}],
          confidence="low"),
    _edge("perf:KRing->SCALAR_LOOP_OVERHEAD", "KRing", "SCALAR_LOOP_OVERHEAD", "perf", sign="-",
          magnitude={"form": "-30 scalar instr/iteration; measured -0.15..-1.7% vs predicted -5..-7%"},
          provenance=[{"type": "measurement",
                       "at": "origin/pt/codex-col-parity notes/codex-col-parity.md"}],
          confidence="low"),
    # --- substitution edges: "X can supply the duty Y supplied, in regime R, at cost c" ---------
    _edge("sub:StaggerUMapping(free0)~StaggerU", "StaggerUMapping", "StaggerU", "substitution",
          duty="CHANNEL_DIVERSITY", edit="rewire_edge(StaggerUMapping,wg0)",
          proposal={"ops": "add_node(USO,mode=2)", "replaces_trigger": True,
                    "why": "the column-only clamp keeps StaggerU and rewires its driver to free0"},
          regime={"tiles0_ge": 2, "requirement_in": ["col", "none"]},
          cost={"breaks": "ROW_UNIFORM", "time": "none (runtime argument)"},
          admissible=True,
          provenance=[{"type": "derivation", "at": "axis theorem (notes/graph-delta.md 3)"},
                      {"type": "measurement", "at": "notes/uso-column-mode.md 4.2; "
                                                    "data/uso_r2_colmode_cells_gfx1201.csv"}],
          confidence="high"),
    _edge("sub:StripA~StaggerU", "StripA", "StaggerU", "substitution", duty="CHANNEL_DIVERSITY",
          edit="add_node(StripA)", proposal={"ops": "add_node(StripA)", "replaces_trigger": False,
                                             "needs": ["PREPACKED_WEIGHTS"]},
          regime={"memory_bound": True},
          cost={"contract": "PREPACKED_WEIGHTS", "per_call_pack": "2*|A|/BW (rejected)"},
          admissible=True,
          provenance=[{"type": "derivation", "at": "notes/codex-remap-r2.md"},
                      {"type": "measurement", "at": "data/codex_remap_strip_gfx1201.csv"}],
          confidence="medium"),
    _edge("sub:PanelPitchA~StaggerU", "PanelPitchA", "StaggerU", "substitution",
          duty="CHANNEL_DIVERSITY", edit="add_node(PanelPitchA)",
          proposal={"ops": "add_node(PanelPitchA)", "replaces_trigger": False,
                    "needs": ["PREPACKED_WEIGHTS"]},
          regime={"tiles0_ge": 2},
          cost={"contract": "PREPACKED_WEIGHTS", "bytes": "tiles0*256 B padding"},
          admissible=True,
          provenance=[{"type": "derivation", "at": "notes/codex-remap.md"},
                      {"type": "measurement", "at": "data/codex_remap_gfx1201.csv"}],
          confidence="medium"),
    _edge("sub:SummationSplit~StaggerU", "SummationSplit", "StaggerU", "substitution",
          duty="K_START_SPREAD", edit="set(GlobalSplitU=g,GlobalSplitUCoalesced=0,GA=2)",
          proposal={"ops": "add_node(SummationSplit,g={g},GSUC=0,GA=2)", "replaces_trigger": False,
                    "params": {"g": [2, 4, 8, 16]}, "needs": ["WORKSPACE"]},
          regime={"iters_per_split_ge": 1},
          cost={"time": "REDUCTION_TRAFFIC + EXTRA_LAUNCH + SPLIT_OVERHEAD",
                "contract": "WORKSPACE"},
          admissible=True,
          provenance=[{"type": "derivation", "at": "axis theorem: summation driver breaks neither"},
                      {"type": "measurement", "at": "bench/gfx1201/results/"
                                                    "uso_col_optb_ab_summary_gfx1201.csv"}],
          confidence="medium"),
    _edge("sub:KernelSubstitution~StaggerU", "KernelSubstitution", "StaggerU", "substitution",
          duty="CHANNEL_DIVERSITY", edit="kernel substitution (DepthU 64->128 / MT0 96->24)",
          proposal={"ops": "add_node(KernelSubstitution)", "replaces_trigger": False,
                    "unpriced": True},
          regime={}, cost={"directive": "NO KERNEL SUBSTITUTION"}, admissible=False,
          provenance=[{"type": "measurement", "at": "notes/su0-retune.md Task 3; "
                                                    "bench/gfx1201/results/graph_edit_v2_gfx1201.csv"}],
          confidence="medium"),
    _edge("sub:StreamK~GlobalSplitU", "StreamK", "GlobalSplitU", "substitution",
          duty="TAIL_WAVE_FILL", edit="add_node(StreamK)",
          proposal={"ops": "add_node(StreamK)", "replaces_trigger": False,
                    "needs": ["WORKSPACE"],
                    "why": "Stream-K supplies the tail fill a removed split supplied"},
          regime={"r_ratio_gt": 1.0},
          cost={"time": "PARTIAL_TILE_FIXUP + SK_SETUP_COST", "contract": "WORKSPACE",
                "breaks": "ROW_UNIFORM, COL_UNIFORM (USO gate refuses)"},
          admissible=True,
          provenance=[{"type": "measurement", "at": "notes/feature-enable.md section 11 S4 r table"}],
          confidence="low"),
    _edge("sub:WorkQueueStealing~StaticGrid", "WorkQueueStealing", "StreamK", "substitution",
          duty="LOAD_BALANCE", edit="add_node(WorkQueueStealing)",
          proposal={"ops": "add_node(WorkQueueStealing)", "replaces_trigger": False,
                    "why": "stealing on top of the Stream-K trigger (requires WA=queue)"},
          regime={"machine": "skewed / non-idle"}, cost={"time": "QUEUE_ATOMIC"}, admissible=True,
          provenance=[{"type": "measurement", "at": "data/codex_ws_measured.csv (S/Q: no win)"}],
          confidence="medium"),
    _edge("sub:StreamKDynamicQueue~StaticGrid", "StreamKDynamicQueue", "StreamK", "substitution",
          duty="LOAD_BALANCE", edit="add_node(StreamK,WA=queue)",
          proposal={"ops": "add_node(StreamK,WA=queue)", "replaces_trigger": True,
                    "why": "queue template: the dynamic work queue in place of the static grid "
                           "(the Q arm of codex-ws and feature-enable-p3)"},
          regime={}, cost={"time": "QUEUE_ATOMIC per item", "contract": "WORKSPACE"},
          admissible=True,
          provenance=[{"type": "measurement", "at": "data/codex_ws_measured.csv (Q vs A)"},
                      {"type": "measurement", "at": "feature-enable-p3 sk4_dyn arm (held out)"}],
          confidence="low"),
]


def uso1_observation():
    """Bind the retrospective duplicate-axis observation; this is not a correctness rule."""
    import hashlib
    path = "edits/codex-usotail-determinism.json"
    with open(os.path.join(GRAPH_DIR, path), "rb") as stream:
        raw = stream.read()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != "d831d34ae9e759ac28ac37932a2c8129e9a67801f271b68a3500a90bdc62a7c0":
        raise ValueError("USO1 observation: revalidate the scoped gate receipts before changing this pin")
    record = json.loads(raw)
    return {"type": "measurement", "at": "graph/" + path + "#facts", "sha256": digest,
            "observed": {"uso": 1, "ROW_UNIFORM": True, "COL_UNIFORM": True},
            "scope": {name: {key: value for key, value in group.items() if key not in ("cases", "unverified")}
                      for name, group in record["facts"].items()},
            "regime": record["regime"], "receipts": "facts.<scope>.cases; source pins in evidence",
            "qualification": "observed on these inputs; not a guarantee; OFF -> ON at g>1 untested"}


def build_graph(out=V2_PATH):
    """Serialize v2: overlay = V2 tables + folded overlays; the v1 graph is referenced."""
    import hashlib
    v1_sha = hashlib.sha256(open(V1_PATH, "rb").read()).hexdigest()[:16]
    v1 = json.load(open(V1_PATH))
    v1_ids = set(v1["nodes"])
    nodes = copy.deepcopy(V2_NODES)
    for n in nodes:
        n["in_v1"] = n["id"] in v1_ids
    edges = copy.deepcopy(V2_EDGES)
    observation = uso1_observation()
    for edge in edges:
        if edge["id"].startswith("clamp:USO1->") or edge["id"] in ("breaks:row", "breaks:col"):
            edge["provenance"].append(observation)
    # Fold graph-delta.json perf edges (they are the v1.5 performance edges).
    gd_path = os.path.join(GRAPH_DIR, "graph-delta.json")
    folded = {"graph-delta.json": 0, "streamk-graph-edit.json": 0}
    if os.path.exists(gd_path):
        gd = json.load(open(gd_path))
        for i, e in enumerate(gd.get("edges", [])):
            edges.append({"id": f"gd:{i}:{e.get('param')}->K_START_SPREAD",
                          "src": e.get("param"), "dst": "K_START_SPREAD",
                          "kind": "perf", "sign": e.get("sign"), "supply": e.get("supply"),
                          "magnitude": {"form": e.get("magnitude")},
                          "provenance": [{"type": "derivation", "at": e.get("src")},
                                         {"type": "derivation",
                                          "at": "graph/graph-delta.json edges[%d]" % i}],
                          "confidence": e.get("confidence", "medium"), "folded_from": "graph-delta"})
            folded["graph-delta.json"] += 1
    sk_path = os.path.join(GRAPH_DIR, "streamk-graph-edit.json")
    if os.path.exists(sk_path):
        sk = json.load(open(sk_path))
        for key in ("recovered_policy_edges", "dispatch_edges"):
            for i, e in enumerate(sk.get(key, [])):
                edges.append({"id": f"sk:{key}:{i}", "src": e.get("src"), "dst": e.get("dst"),
                              "kind": ("policy_" + e.get("kind", "edge")) if key.startswith(
                                  "recovered") else "dispatch_" + e.get("kind", "edge"),
                              "reason": e.get("reason"),
                              "provenance": [{"type": "code", "at": e.get("at")
                                              or "graph/streamk-graph-edit.json %s[%d]" % (key, i)}],
                              "folded_from": "streamk-graph-edit"})
                folded["streamk-graph-edit.json"] += 1
    # --- visualization-ready normalization (graph/schema-v2.md) -----------------------------
    # every node: id, kind, label; every edge endpoint declared; perf/substitution edges carry
    # explicit sign, magnitude, regime, provenance, confidence ("unconditional"/"unpriced"
    # instead of blanks).
    for n in nodes:
        n.setdefault("label", n["id"])
    declared = v1_ids | {n["id"] for n in nodes}
    undeclared = {}
    for e in edges:
        for end in ("src", "dst"):
            nid = e.get(end)
            if nid and nid not in declared:
                undeclared.setdefault(nid, []).append(e["id"])
    for nid, eids in sorted(undeclared.items()):
        nodes.append({"id": nid, "kind": "external", "label": nid, "in_v1": False,
                      "declared_by": "build: endpoint of folded/policy edges, not a v1 node",
                      "referenced_by": sorted(set(eids))})
    for e in edges:
        if e["kind"] in ("perf", "substitution"):
            if not e.get("regime"):
                e["regime"] = {"unconditional": True}
            e.setdefault("sign", "0" if e["kind"] == "perf" else "-")
            if not e.get("magnitude"):
                e["magnitude"] = {"form": "unpriced"}
            if not e.get("provenance"):
                e["provenance"] = [{"type": "derivation",
                                    "at": "tools/graph_core.py (graph-core model; see "
                                          "notes/graph-core.md)"}]
            e.setdefault("confidence", "unrated")
    counts = {}
    for n in nodes:
        counts["node:" + n["kind"]] = counts.get("node:" + n["kind"], 0) + 1
    for e in edges:
        counts["edge:" + e["kind"]] = counts.get("edge:" + e["kind"], 0) + 1
    ids = [n["id"] for n in nodes]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise ValueError(f"duplicate node ids {dup}")      # ids are stable and unique
    eids = [e["id"] for e in edges]
    dup = sorted({i for i in eids if eids.count(i) > 1})
    if dup:
        raise ValueError(f"duplicate edge ids {dup}")
    edges = [_external(e) for e in edges]
    doc = {
        "schema": SCHEMA_V2,
        "schema_doc": "graph/schema-v2.md",
        "generated_by": "tools/graph_core.py build",
        "overlay_of": {"path": "graph/param-graph.json", "sha256_16": v1_sha,
                       "nodes": len(v1["nodes"]), "edges": len(v1["edges"])},
        "folded": folded,
        "arch": ARCH,
        "constants_prior": PRIOR_CONSTANTS,
        "counts": counts,
        "nodes": nodes,
        "edges": edges,
    }
    with open(out, "w") as f:
        json.dump(doc, f, indent=1, sort_keys=False)
        f.write("\n")
    return doc


SCHEMA_V2 = "polymorphic-tensile/graph-v2/3"
_EDGE_KEYS = (("src", "source"), ("dst", "target"), ("kind", "type"))


def _external(e):
    """In-memory edge (src/dst/kind) -> serialized edge (source/target/type first)."""
    out = {"id": e["id"]}
    for a, b in _EDGE_KEYS:
        out[b] = e.get(a, e.get(b))
    out.update({k: v for k, v in e.items() if k not in ("id", "src", "dst", "kind")})
    return out


def _internal(e):
    """Serialized edge (source/target/type) -> in-memory edge (src/dst/kind); idempotent."""
    if all(a in e for a, _ in _EDGE_KEYS):
        return e
    out = {k: v for k, v in e.items() if k not in ("source", "target", "type")}
    for a, b in _EDGE_KEYS:
        out[a] = e.get(b, e.get(a))
    return out


class Graph:
    """v1 + v2 merged view."""

    def __init__(self, v2_path=V2_PATH, v1_path=V1_PATH, with_v1=True):
        self.v2 = json.load(open(v2_path)) if os.path.exists(v2_path) else build_graph(v2_path)
        self.nodes = {}
        self.edges = []
        if with_v1 and os.path.exists(v1_path):
            v1 = json.load(open(v1_path))
            for nid, n in v1["nodes"].items():
                self.nodes[nid] = {"id": nid, "kind": n.get("kind"), "v1": True,
                                   "subsystem": n.get("subsystem")}
            for e in v1["edges"]:
                self.edges.append({"src": e["src"], "dst": e["dst"], "kind": e["kind"], "v1": True,
                                   "weight": e.get("weight")})
        for n in self.v2["nodes"]:
            base = self.nodes.get(n["id"], {})
            base.update(n)
            self.nodes[n["id"]] = base
        self.v2["edges"] = [_internal(e) for e in self.v2["edges"]]
        self.edges.extend(self.v2["edges"])
        self.out = {}
        self.inn = {}
        for e in self.edges:
            self.out.setdefault(e["src"], []).append(e)
            self.inn.setdefault(e["dst"], []).append(e)

    def edges_of(self, nid, kinds=None):
        es = self.out.get(nid, []) + self.inn.get(nid, [])
        return [e for e in es if kinds is None or e["kind"] in kinds]

    def reach(self, start, kinds=("constraint", "derivation", "clamp")):
        """Structural impact radius over propagating edge kinds (v1 + v2)."""
        seen, todo = set(start), list(start)
        while todo:
            n = todo.pop()
            for e in self.out.get(n, []):
                if e["kind"] in kinds and e["dst"] not in seen:
                    seen.add(e["dst"])
                    todo.append(e["dst"])
        return seen

    def substitution_edges(self, duty_of=None):
        return [e for e in self.edges if e["kind"] == "substitution"
                and (duty_of is None or e["dst"] == duty_of)]


# ---------------------------------------------------------------------------
# Edit algebra
# ---------------------------------------------------------------------------
_OP_RE = re.compile(r"\s*(add_node|remove_node|rewire_edge|set)\((.*)\)\s*$")


def parse_edit(text):
    """'add_node(USO,mode=1); set(GlobalSplitU=4)' -> [(op, args, kwargs), ...]."""
    ops = []
    if not text:
        return ops
    for part in [p for p in text.split(";") if p.strip()]:
        m = _OP_RE.match(part)
        if not m:
            raise ValueError(f"bad edit op: {part!r}")
        op, inner = m.group(1), m.group(2)
        args, kw = [], {}
        for tok in [t.strip() for t in inner.split(",") if t.strip()]:
            if "=" in tok:
                k, v = tok.split("=", 1)
                if k.strip() in kw:                # add_node(USO,mode=1,mode=2): fail closed
                    raise ValueError(f"duplicate argument {k.strip()!r} in {part!r}")
                kw[k.strip()] = _coerce(v.strip())
            else:
                args.append(tok)
        ops.append((op, args, kw))
    return ops


def _coerce(v):
    if isinstance(v, str):
        if re.fullmatch(r"-?\d+", v):
            return int(v)
        if re.fullmatch(r"-?\d+\.\d*", v):
            return float(v)
        if v in ("true", "True"):
            return True
        if v in ("false", "False"):
            return False
    return v


PARAM_ALIASES = {"GlobalSplitU": "GSU", "GlobalSplitUCoalesced": "GSUC", "StaggerU": "SU",
                 "StaggerUMapping": "mapping", "strideShift": "shift", "DepthU": "DU",
                 "MacroTile0": "MT0", "MacroTile1": "MT1", "GlobalAccumulation": "GA",
                 "WorkGroupMapping": "WGM"}


def _edges_of_kind(graph, kind):
    """Edges used by the edit algebra: the SUPPLIED graph's edges (graph-v2.json or a Graph),
    else the compiled table.  Editing the graph therefore changes the algebra (see `check`)."""
    if graph is None:
        src = V2_EDGES
    elif isinstance(graph, Graph):
        src = graph.v2["edges"]
    elif isinstance(graph, dict):
        src = graph.get("edges", [])
    else:
        src = graph
    return [_internal(e) for e in src if (e.get("kind") or e.get("type")) == kind]


ADD_NODES = ("USO", "StripA", "PanelPitchA", "PanelPitchB", "SummationSplit", "StreamK",
             "WorkQueueStealing", "KRing", "KernelSubstitution")
REMOVE_NODES = ("StaggerU", "USO", "StripA", "PanelPitchA", "PanelPitchB", "SummationSplit",
                "StreamK", "WorkQueueStealing", "KRing")
MAPPING_TARGETS = {"wg0": 0, "free0": 0, "wg1": 1, "free1": 1, "wg2": 2, "wgSerial": 3,
                   0: 0, 1: 1, 2: 2, 3: 3}
USO_MODES = (1, 2)
NODE_KWARGS = {"USO": {"mode"}, "StripA": {"pitch"}, "PanelPitchA": {"pitch"},
               "PanelPitchB": set(), "SummationSplit": {"g", "GSU", "GSUC", "GA"},
               "StreamK": {"WA", "grid", "parts"}, "WorkQueueStealing": set(), "KRing": set()}
SU_SIG = ("SU", "shift", "K", "DU", "GSU", "PGR")    # inputs of effective_su


def _su_sig(c):
    """The fields the device-side StaggerU clamp reads; a host-observed SU_eff_override is
    valid only while they keep the values it was observed at."""
    return tuple(resolved_gsu(c) if field == 'GSU' and c.get(field) in (-1, '-1')
                 else c.get(field) for field in SU_SIG)


def _pow2_or_zero(v):
    return isinstance(v, int) and (v == 0 or (v > 0 and v & (v - 1) == 0))


SET_VALID = {"SU": (_pow2_or_zero, "0 or a power of two"),
             "shift": (lambda v: isinstance(v, int) and 0 <= v <= 7, "0..7"),
             "mapping": (lambda v: v in (0, 1, 2, 3), "0..3"),
             "GSU": (lambda v: isinstance(v, int) and v >= 1, "an integer >= 1"),
             "GSUC": (lambda v: v in (0, 1), "0 or 1"),
             "DU": (lambda v: isinstance(v, int) and v > 0 and v % 8 == 0,
                    "a positive multiple of 8 (measured kernels include DepthU 192)"),
             "MT0": (lambda v: isinstance(v, int) and v > 0, "> 0"),
             "MT1": (lambda v: isinstance(v, int) and v > 0, "> 0"),
             "prepacked": (lambda v: v in (0, 1, True, False), "0 or 1"),
             "panel_pitch": (lambda v: isinstance(v, int) and v > 0, "> 0")}
WA_VALUES = ("static", "hybrid", "queue")
SET_KEYS = set(PARAM_ALIASES) | set(PARAM_ALIASES.values()) | {"prepacked", "panel_pitch"}
SUBST_KEYS = {"MT0", "MT1", "DU", "MacroTile0", "MacroTile1", "DepthU"}
REQ = "_req"           # the REQUESTED layer: what the edits asked for, before any clamp


def _clamped_fields(clamps):
    return sorted({k for e in clamps for k in e["set"]})


def _fail(msg):
    raise ValueError(msg)


def apply_edit(cell, ops, graph=None):
    """Apply ops to a cell; return (edited cell, closure trace, refusals).

    Two layers.  Ops act on the REQUESTED layer (the incumbent's tuned values plus what earlier
    edits asked for); the forced closure then derives the EFFECTIVE values from it by running
    every clamp edge whose `when` holds, to a fixed point, and checks every gate edge of every
    active feature.  The requested values of clamp-written fields are kept in cell['_req'], so
    edits compose: apply_edit(apply_edit(c, A)[0], B) == apply_edit(c, A + B) whenever A + B is
    itself a valid edit, and removing a feature restores what its clamps overwrote.
    Clamps and gates come from `graph` when given (so removing an edge changes the result).
    Fails closed: unknown nodes, modes, rewire targets, set keys, or a node added twice in one
    edit raise ValueError instead of pricing silently.
    """
    clamps = _edges_of_kind(graph, "clamp")
    fields = _clamped_fields(clamps)
    c = copy.deepcopy(cell)
    req = c.pop(REQ, None)
    if req is not None:                            # restore the requested layer
        for f, v in req.items():
            if v is None:
                c.pop(f, None)
            else:
                c[f] = v
    if c.get("SU_eff_override") not in (None, "") and "SU_eff_at" not in c:
        c["SU_eff_at"] = _su_sig(c)              # where the host observed it (incumbent)
    trace = []
    added = set()
    assigned = {}                    # field -> (value, op): one final value per edit

    def put(field, value, why):
        """Assign a requested field; two different values for one field in ONE edit are a
        contradiction (Codex 08:14).  Separate edits still compose (the later one wins)."""
        if field in assigned and assigned[field][0] != value:
            _fail(f"contradictory assignments in one edit: {field}={assigned[field][0]!r} "
                  f"({assigned[field][1]}) and {field}={value!r} ({why})")
        assigned[field] = (value, why)
        c[field] = value

    def pos_int(node, name, v, lo=1):
        if isinstance(v, bool) or not isinstance(v, int) or v < lo:
            _fail(f"add_node({node}): {name} must be an integer >= {lo}, got {v!r}")
        return v

    for op, args, kw in ops:
        if op == "add_node":
            node = args[0] if len(args) == 1 else _fail(f"add_node needs one node, got {args}")
            if node not in ADD_NODES:
                _fail(f"unknown node for add_node: {node!r}")
            if node in added:
                _fail(f"node {node!r} added twice in one edit")
            allowed = SUBST_KEYS if node == "KernelSubstitution" else NODE_KWARGS[node]
            if set(kw) - allowed:
                _fail(f"add_node({node}) accepts {sorted(allowed)}, got {sorted(set(kw))}")
            added.add(node)
            why = f"add_node({node})"
            if node == "USO":
                mode = kw.get("mode", 1)
                if mode not in USO_MODES:
                    _fail(f"unknown USO mode {mode!r} (1 row-wise, 2 column-only)")
                put("uso", mode, why)
            elif node in ("StripA", "PanelPitchA"):
                put("layoutA", node, why)
                if "pitch" in kw:
                    put("panel_pitch", pos_int(node, "pitch", kw["pitch"]), why)
            elif node == "PanelPitchB":
                put("layoutB", node, why)        # B (activation) pitch pad; A layout untouched
            elif node == "SummationSplit":
                if "g" in kw and "GSU" in kw:
                    _fail("add_node(SummationSplit) takes g or GSU, not both")
                g = pos_int(node, "g", kw.get("g", kw.get("GSU", 4)), 2)
                gsuc = kw.get("GSUC", 0)
                ga = kw.get("GA", 2)
                if gsuc not in (0, 1) or ga not in (0, 1, 2):
                    _fail(f"SummationSplit needs GSUC in (0, 1) and GA in (0, 1, 2), got {kw}")
                put("GSU", g, why)
                put("GSUC", gsuc, why)
                put("GA", ga, why)
            elif node in ("StreamK", "WorkQueueStealing"):
                # the incumbent's split, read from the requested layer (never the clamped GSU)
                c.setdefault("GSU_inc", c.get("GSU", 1))
                if node == "StreamK":
                    put("TPS", "SK", why)
                    if "WA" in kw:
                        if kw["WA"] not in WA_VALUES:
                            _fail(f"unknown StreamK work assignment {kw['WA']!r}")
                        put("WA", kw["WA"], why)
                    else:
                        c["WA"] = c.get("WA", "static")       # default, not an assignment
                    if "grid" in kw:
                        put("sk_grid", pos_int(node, "grid", kw["grid"]), why)
                    if "parts" in kw:
                        put("sk_parts", pos_int(node, "parts", kw["parts"]), why)
                else:
                    put("WQS", 1, why)           # TPS := SK, WA := queue below (requires)
            elif node == "KRing":
                put("kring", 1, why)
            elif node == "KernelSubstitution":
                for kk, v in kw.items():
                    key = PARAM_ALIASES.get(kk, kk)
                    ok = SET_VALID.get(key)
                    if ok and not ok[0](v):
                        _fail(f"add_node(KernelSubstitution,{kk}={v!r}): {key} must be {ok[1]}")
                    put(key, v, why)
                put("kernel_substituted", True, why)
            trace.append((f"op:add_node({node})", dict(kw)))
        elif op == "remove_node":
            node = args[0] if len(args) == 1 else _fail(f"remove_node needs one node, got {args}")
            if node not in REMOVE_NODES:
                _fail(f"unknown node for remove_node: {node!r}")
            if kw:
                _fail(f"remove_node({node}) takes no arguments, got {sorted(kw)}")
            why = f"remove_node({node})"
            if node == "StaggerU":
                put("SU", 0, why)
            elif node == "USO":
                put("uso", 0, why)
            elif node in ("StripA", "PanelPitchA"):
                put("layoutA", "natural", why)
            elif node == "PanelPitchB":
                put("layoutB", "natural", why)
            elif node == "SummationSplit":
                put("GSU", 1, why)
                put("GSUC", 0, why)
            elif node == "StreamK":
                put("TPS", "DP", why)
                put("WQS", 0, why)
                for f in ("WA", "sk_grid", "sk_parts"):
                    if f in assigned:
                        _fail(f"contradictory assignments in one edit: {f} set by "
                              f"{assigned[f][1]} and removed by {why}")
                    c.pop(f, None)
                if "GSU_inc" in c:
                    c["GSU"] = c.pop("GSU_inc")
            elif node == "WorkQueueStealing":
                put("WQS", 0, why)
            elif node == "KRing":
                put("kring", 0, why)
            trace.append((f"op:remove_node({node})", {}))
        elif op == "rewire_edge":
            if len(args) != 2 or kw:
                _fail(f"rewire_edge needs (source, target) and no keywords, got {args} {kw}")
            src, dst = args[0], _coerce(args[1])
            if src != "StaggerUMapping" or dst not in MAPPING_TARGETS:
                _fail(f"unknown rewire {src}->{dst} (only StaggerUMapping -> "
                      f"{sorted(k for k in MAPPING_TARGETS if isinstance(k, str))})")
            put("mapping", MAPPING_TARGETS[dst], f"rewire_edge({src},{dst})")
            trace.append((f"op:rewire_edge({src}->{dst})", {}))
        elif op == "set":
            bad = set(kw) - SET_KEYS
            if bad or not kw or args:
                _fail(f"unknown set key(s) {sorted(bad)} (known: {sorted(SET_KEYS)})")
            keys = [PARAM_ALIASES.get(k, k) for k in kw]
            if len(set(keys)) != len(keys):
                _fail(f"set names a parameter twice through an alias: {sorted(kw)}")
            for k, v in kw.items():
                key = PARAM_ALIASES.get(k, k)
                ok = SET_VALID.get(key)
                if ok and not ok[0](v):
                    _fail(f"set({k}={v!r}): {key} must be {ok[1]}")
                put(key, v, "set")              # SU_eff_override lapses via its signature
            trace.append(("op:set", dict(kw)))
        else:
            _fail(f"unknown edit op {op!r}")
    # requires-edges to a fixed point, read from the SUPPLIED graph (codex-review-2 09:21):
    # stealing needs Stream-K with the dynamic queue (WA=queue).  With the edge cut the closure
    # cannot supply them, so stealing on anything but a queue Stream-K cell is refused.
    if c.get("WQS"):
        live = any(e["src"] == "WorkQueueStealing" and e["dst"] == "StreamK"
                   for e in _edges_of_kind(graph, "requires"))
        if not live:
            if c.get("TPS") != "SK" or c.get("WA") != "queue":
                _fail("WorkQueueStealing needs Stream-K with WA=queue, and the supplied graph "
                      "cuts req:WorkQueueStealing->StreamK, so the closure cannot supply them")
        else:
            if "TPS" in assigned and assigned["TPS"][0] != "SK":
                _fail(f"WorkQueueStealing requires StreamK; this edit also asks for "
                      f"{assigned['TPS'][1]} (contradiction)")
            if "WA" in assigned and assigned["WA"][0] != "queue":
                _fail(f"WorkQueueStealing requires the dynamic queue (WA=queue); this edit "
                      f"asks for WA={assigned['WA'][0]} (contradiction)")
            if c.get("TPS") != "SK":
                c.setdefault("GSU_inc", c.get("GSU", 1))
                c["TPS"] = "SK"
                trace.append(("req:WorkQueueStealing->StreamK", {"TPS": "SK"}))
            if c.get("WA") != "queue":
                c["WA"] = "queue"
                trace.append(("req:WorkQueueStealing->StreamK", {"WA": "queue"}))
    # remember the requested layer, then derive the effective one (forced closure)
    c[REQ] = {f: c.get(f) for f in fields}
    for _ in range(4):
        changed = False
        for e in clamps:
            if all(c.get(k) == v for k, v in e["when"].items()):
                for k, v in e["set"].items():
                    if c.get(k) != v:
                        c[k] = v
                        changed = True
                        trace.append((e["id"], {k: v}))
        if not changed:
            break
    refusals = []
    if c.get("uso"):
        for e in _edges_of_kind(graph, "gate"):
            r = e["refuse_if"]
            if "GSU_gt" in r:           # atomic, or unresolved (fail closed, 09:16)
                g, acc = resolved_gsu(c), accumulation(c)
                hit = acc == "unresolved" or (isinstance(g, int) and g > r["GSU_gt"] and
                                              c.get("GA") in r["GA_in"])
            elif "TPS" in r:
                hit = c.get("TPS") == r["TPS"]
            else:
                hit = any(c.get(k) == v for k, v in r.items())
            if hit:
                refusals.append(e["id"])
    return c, trace, refusals


def stagger_j(t0, t1, mapping, mask, T0, b=0, T1=1):
    """StaggerUIter before the stride shift for workgroup (t0, t1, b): (SU_eff - 1) & input, with
    input WG0 / WG1 / WG2 / wgSerial = WG0 + nwg0*WG1 + nwg0*nwg1*WG2 for mappings 0..3 and
    all-ones otherwise (KernelWriterAssembly.py:8518-8555)."""
    if mask <= 0:
        return 0
    x = {0: t0, 1: t1, 2: b, 3: t0 + T0 * t1 + T0 * T1 * b}.get(int(mapping), -1)
    return x & mask


def correctness(cell):
    """Which uniformity clauses hold.  ROW: the stagger start of a tile never depends on its
    tile-0 index; COL: never on its tile-1 index (enumerated with stagger_j, so mapping 3 with
    tiles0 a multiple of SU_eff keeps COL).  Summation drivers break neither; Stream-K both."""
    st = mechanism_state(cell, None)
    su_eff, mp = st["SU_eff"], int(cell.get("mapping", 0) or 0)
    t0, t1 = st["tiles0"], st["tiles1"]
    mask = su_eff - 1 if su_eff >= 2 else 0
    n0, n1 = min(t0, 2 * mask + 2), min(t1, 2 * mask + 2)
    row_ok = all(len({stagger_j(a, b, mp, mask, t0, 0, t1) for a in range(n0)}) == 1
                 for b in range(n1))
    col_ok = all(len({stagger_j(a, b, mp, mask, t0, 0, t1) for b in range(n1)}) == 1
                 for a in range(n0))
    if cell.get("TPS") == "SK":
        row_ok = col_ok = False                 # splits vary with tile position
    acc = accumulation(cell)
    r2r = acc in ("single", "deterministic")
    # validated uniformity = structural start invariance AND a resolved deterministic
    # accumulation (codex-review-2 09:16: an atomic or unresolved split must not earn the axis)
    return {"ROW_UNIFORM": row_ok and r2r, "COL_UNIFORM": col_ok and r2r, "RUN_TO_RUN": r2r,
            "START_ROW_INVARIANT": row_ok, "START_COL_INVARIANT": col_ok, "ACCUMULATION": acc}


DETERMINISTIC_GA = (2, 3, 4, "2", "3", "4", "PartialsBuffer")
ATOMIC_GA = (0, 1, "0", "1", "atomic")


def accumulation(cell):
    """How the summation split accumulates: 'single' (one split), 'deterministic' (resolved
    GA 2/3/4 or the Stream-K partials buffer), 'atomic' (GA 0/1 with a split > 1) or
    'unresolved' (invalid split or GA absent/unknown with a split
    > 1).  The host refuses uniform order unless GA resolves to 2/3/4, or 0/1 at an effective
    split <= 1 (ContractionSolution.cpp:7341); unresolved fails closed (codex-review-2 09:16)."""
    g = cell.get("GSU", 1)
    if g in (-1, '-1'):
        g = resolved_gsu(cell)
    if not isinstance(g, int) or isinstance(g, bool) or g < 1:
        return "unresolved"
    if g == 1:
        return "single"
    ga = cell.get("GA")
    if ga in DETERMINISTIC_GA:
        return "deterministic"
    if ga in ATOMIC_GA:
        return "atomic"
    return "unresolved"


def requirement_ok(cell, requirement):
    cr = correctness(cell)
    if requirement in (None, "", "none"):
        return True
    if requirement == "col":
        return cr["COL_UNIFORM"]
    if requirement == "row":
        return cr["ROW_UNIFORM"]
    if requirement in ("both", "two-sided"):
        return cr["COL_UNIFORM"] and cr["ROW_UNIFORM"]
    raise ValueError(f"unknown requirement {requirement!r} (none|row|col|both)")   # fail closed


# ---------------------------------------------------------------------------
# Mechanism model
# ---------------------------------------------------------------------------
def h_camp(D, C):
    D = max(1.0, min(float(C), float(D)))
    return (C / D - 1.0) / (C - 1.0) if C > 1 else 0.0


def split_starts_k(K, DU, g, gsuc):
    """K-element start of each of the g summation splits (GSU), transcribed from codegen.

    GSUC=0: gsuOffset = DepthU*GSUSumIdx (splits interleave by DepthU);
    GSUC=1: gsuOffset = DepthU*accumulatedNumOfLoopCounterL with q = iters//g, r = iters%g,
    offset_j = (q+1)*j for j < r else q*j + r (contiguous chunks).
    Components/GSU.py:436-457, KernelWriterAssembly.py:9820-9844 (calculateLoopNumIterOffsetGsu).
    """
    if g <= 1:
        return [0]
    if int(gsuc or 0) == 0:
        return [j * DU for j in range(g)]
    iters = max(1, K // DU)
    q, r = divmod(iters, g)
    return [((q + 1) * j if j < r else q * j + r) * DU for j in range(g)]


def split_phases(K, DU, g, gsuc, bpe, P, gran, C):
    """Distinct channel phases of the g split starts (summation driver, option B)."""
    if g <= 1:
        return 1
    return len(_split_offsets_k(K, DU, g, gsuc, bpe, P, gran))


def _split_offsets_k(K, DU, g, gsuc, bpe, P, gran):
    """Channel granule (mod P) of each split start for a K-contiguous operand."""
    return {(x * bpe) % P // gran for x in split_starts_k(K, DU, g, gsuc)}


def _channels(bases, chunk, P, gran):
    """Distinct channels touched by chunks of `chunk` bytes starting at each base (mod P)."""
    ch = set()
    step = max(1, gran)
    for b in bases:
        x = 0
        while x < chunk:
            ch.add(((b + x) % P) // gran)
            x += step
        ch.add(((b + chunk - 1) % P) // gran)
    return ch


def _sumset_mod(a, b, P):
    """{(x + y) mod P : x in a, y in b} via rotations of a P-bit mask."""
    a, b = list(a), list(b)
    if len(a) > len(b):
        a, b = b, a
    mb = 0
    for y in b:
        mb |= 1 << (y % P)
    full = (1 << P) - 1
    acc = 0
    for x in a:
        x %= P
        acc |= ((mb << x) | (mb >> (P - x))) & full if x else mb
    out, i = [], 0
    while acc:
        if acc & 1:
            out.append(i)
        acc >>= 1
        i += 1
    return out


def operand_channels(F, MTx, K, DU, bpe, kcontig, koffs_by_tile, P, gran, C,
                     layout="natural", pad=0):
    """(D_g, D_l, R, G) for one operand.

    D_g: distinct channels touched in one mainloop iteration by every concurrently running
    workgroup; D_l: by ONE workgroup.  koffs_by_tile[t] is the set of K-start offsets (elements)
    of the workgroups whose own tile index along this operand is t (stagger x split), so the
    tile base and the K-start offset are enumerated JOINTLY: when the same tile index drives the
    panel pad and the stagger (PanelPitchA with mapping 0) their phases add per tile, not as an
    independent Cartesian product.
    k-contiguous operand (A in Alik, B in Bljk): rows are free indices, row pitch K*bpe, each row
    contributes a DU*bpe chunk; the K-start offset o shifts every row by o*bpe.
    free-contiguous operand: rows are the DU k-indices, pitch F*bpe, chunk MTx*bpe; tile bases
    t*MTx*bpe differ; the K-start offset shifts by o*F*bpe.
    """
    if layout == "StripA":
        d = min(C, ceil_div(MTx * DU * bpe, gran))
        return d, d, 1, d
    nrow_phase = min(4 * C, 4096)
    if kcontig:
        pitch = K * bpe
        rows = {(i * pitch) % P for i in range(min(MTx, nrow_phase))}
        tstride = MTx * pitch + (pad if layout == "PanelPitchA" else 0)
        oscale = bpe
        chunk = DU * bpe
    else:
        pitch = F * bpe
        rows = {(k * pitch) % P for k in range(min(DU, nrow_phase))}
        tstride = MTx * bpe
        oscale = pitch
        chunk = MTx * bpe
    items = koffs_by_tile.items() if isinstance(koffs_by_tile, dict) else \
        enumerate(koffs_by_tile)
    q = {(t * tstride + o * oscale) % P for t, offs in items for o in offs}
    bases_g = _sumset_mod(rows, q, P)
    D_g = min(C, len(_channels(bases_g, chunk, P, gran)))
    D_l = min(C, len(_channels(rows, chunk, P, gran)))
    R = min(C, len({(r // gran) for r in rows}))
    G = min(C, ceil_div(chunk, gran))
    return D_g, D_l, R, G


def wgm_tile(s, T0, T1, wgm):
    """Hardware dispatch serial s (WG0 fastest) -> logical tile (t0, t1) after DefaultWGM
    (Components/WorkGroupMappingAlgos.py:359-439): within a block of |WGM| tiles along the
    second index, consecutive workgroups walk that index first (WGM <= 1: identity)."""
    h0, h1 = s % T0, s // T0
    W = abs(int(wgm or 1))
    if W <= 1 or (0 <= int(wgm) <= 1):
        return h0, h1
    if wgm > 0:
        first, second, nf, ns = h0, h1, T0, T1
    else:
        first, second, nf, ns = h1, h0, T1, T0
    block = second // W
    ser = first + (second % W) * nf
    q = ns // W
    rem = (ns - W * q) or W
    div = rem if block >= q else W
    nfirst, nsecond = ser // div, ser % div + block * W
    return (nfirst, nsecond) if wgm > 0 else (nsecond, nfirst)


def resident_pairs(T0, T1, g, wgm, n_res, wgmrr=0):
    """The first n_res hardware workgroups in dispatch order (WG0 fastest over the GSU-expanded
    grid T0 x T1*g) as (tile0, tile1, split): GSUSumIdx is decoded from the physical WG1 BEFORE
    the WGM remap (Components/GSU.py:380-396: wg1 = wg1/GSU, sumIdx = wg1%GSU; with GSUWGMRR
    sumIdx = wg1/numWg1, wg1 = wg1%numWg1), so a window narrower than T0 holds split 0 only."""
    n = min(T0 * T1 * g, max(1, int(n_res)))
    out = []
    for s in range(n):
        w0, w1p = s % T0, s // T0
        if g > 1:
            z, w1 = divmod(w1p, T1) if wgmrr else (w1p % g, w1p // g)
        else:
            z, w1 = 0, w1p
        x, y = wgm_tile(w0 + T0 * w1, T0, T1, wgm)
        out.append((x, y, z))
    return out


def resident_tiles(T0, T1, wgm, n_res):
    """The first n_res workgroups in dispatch order: the tiles that run CONCURRENTLY (residency =
    CUs x occupancy), not a rectangle of up to 4C tiles along each axis."""
    n = min(T0 * T1, max(1, int(n_res)))
    return [wgm_tile(s, T0, T1, wgm) for s in range(n)]


def _koffs_by_tile(own0, n_own, n_other, mapping, mask, T0, T1, adv, split):
    """Per own-tile index: the K-start offsets (elements) of every concurrently running workgroup
    with that tile index along this operand (other-axis tiles enter only through stagger_j,
    whose period is at most SU_eff, so they are enumerated up to that period)."""
    n_o = max(1, min(n_other, 2 * (mask + 1)))
    res = []
    for t in range(n_own):
        js = {stagger_j(t if own0 else u, u if own0 else t, mapping, mask, T0, 0, T1)
              for u in range(n_o)}
        res.append({j * adv + y for j in js for y in split})
    return res


_STATE_MEMO = {}
_STATE_SKIP = ("base_us", REQ, "note", "features")


def mechanism_state(cell, k=None):
    """Every mechanism's state for a cell (pure structure; no constants except arch).  Memoized
    on the cell's structural fields (k is not used)."""
    key = (CONCURRENCY,) + tuple(sorted((f, repr(v)) for f, v in cell.items()
                                        if f not in _STATE_SKIP))
    hit = _STATE_MEMO.get(key)
    if hit is not None:
        return hit
    st = _mechanism_state(cell)
    if len(_STATE_MEMO) > 200000:
        _STATE_MEMO.clear()
    _STATE_MEMO[key] = st
    return st


def _mechanism_state(cell):
    a = arch_of(cell)
    rg = regime(cell)
    C, gran = a["channels"], a["granule"]
    P = C * gran
    bpe = rg["bpe"]
    M, N, K = int(cell["M"]), int(cell["N"]), int(cell["K"])
    DU = int(cell.get("DU") or 64)
    MT0 = int(cell.get("MT0") or 64)
    MT1 = int(cell.get("MT1") or 64)
    g = resolved_gsu(cell)
    su = int(cell.get("SU", 0) or 0)
    shift = int(cell.get("shift", 0) or 0)
    pgr = cell.get("PGR")
    su_eff = effective_su(su, shift, K, DU, g, pgr if isinstance(pgr, int) else None)
    if cell.get("SU_eff_override") not in (None, "") and su > 0 and \
            (cell.get("SU_eff_at") is None or tuple(cell["SU_eff_at"]) == _su_sig(cell)):
        su_eff = int(cell["SU_eff_override"])       # host-observed, at its own geometry
    mapping = int(cell.get("mapping", 0) or 0)
    t0, t1 = rg["tiles0"], rg["tiles1"]
    batch = int(cell.get("batch", 1) or 1)
    mask = su_eff - 1 if su_eff >= 2 else 0
    s_stag = 1 if su_eff < 2 else max(1, min(su_eff, tiles_along(mapping, t0, t1, batch)))
    # K-start offsets in K elements.  The stagger byte offset is StaggerUIter x GlobalReadIncs
    # (KernelWriterAssembly.py:8596-8609) and GlobalReadIncs = GSU x DepthU x bpe when GSUC = 0,
    # DepthU x bpe when GSUC = 1 (Components/GSU.py:492-499, 551-565), so a split's start is
    # split_start + (j << shift) x (GSU if GSUC = 0 else 1) x DepthU.
    gsuc = int(cell.get("GSUC", 0) or 0)
    adv = (1 << shift) * DU * (g if (g > 1 and gsuc == 0) else 1)
    split = split_starts_k(K, DU, g, gsuc) if g > 1 else [0]
    if CONCURRENCY == "rectangle":                  # legacy: up to 4C tiles per axis
        cap = 4 * C
        n0, n1 = min(t0, cap), min(t1, cap)
        koffs_a = _koffs_by_tile(True, n0, n1, mapping, mask, t0, t1, adv, split)
        koffs_b = _koffs_by_tile(False, n1, n0, mapping, mask, t0, t1, adv, split)
        res3 = [(x, y, z) for x in range(n0) for y in range(n1) for z in range(len(split))]
    else:                                           # resident window in dispatch order
        wgm = cell.get("WGM")
        wgm = int(wgm) if str(wgm).lstrip("-").isdigit() else a.get("default_wgm", 1)
        occ = cell.get("occupancy")
        occ = int(occ) if str(occ).isdigit() and int(occ) > 0 else 1
        # CUs x occupancy WORKGROUPS of the GSU-expanded grid, each a (tile, split) pair.  A
        # first-CUs proxy: RDNA CUOccupancy metadata counts workgroups per WGP (two CUs,
        # KernelWriterAssembly.py:394,3104), so 32 x metadata would be the metadata set on
        # gfx1201; neither is the measured concurrent set (codex-review-2 08:55).
        # `resident_wg` (optional, graph-mag): an explicit resident-window size, e.g. 32 x the
        # probed OCCUPANCY on gfx1201 (notes/graph-mag.md 1.4); absent = the proxy above.
        n_res = a["cu"] * occ
        rw = cell.get("resident_wg")
        if rw not in (None, ""):
            if not str(rw).isdigit() or int(rw) < 1:
                raise ValueError(f"resident_wg must be a positive integer, got {rw!r}")
            n_res = int(rw)
        res3 = resident_pairs(t0, t1, g, wgm, n_res, int(cell.get("GSUWGMRR", 0) or 0))
        koffs_a, koffs_b = {}, {}
        for x, y, z in res3:
            j = stagger_j(x, y, mapping, mask, t0, 0, t1)
            koffs_a.setdefault(x, set()).add(split[z] + j * adv)
            koffs_b.setdefault(y, set()).add(split[z] + j * adv)
    res = sorted({(x, y) for x, y, _ in res3})
    k_offsets = sorted(set().union(*(koffs_a.values() if isinstance(koffs_a, dict)
                                     else koffs_a))) or [0]
    # SHARED_OPERAND_REUSE: resident workgroups that share an operand panel but start the K loop
    # at different offsets fetch that panel once per distinct offset instead of once
    # (a panel is shared only within one split: splits read disjoint K ranges)
    grp_a, grp_b = {}, {}
    for x, y, z in res3:
        j = stagger_j(x, y, mapping, mask, t0, 0, t1)
        grp_a.setdefault((x, z), set()).add(j)
        grp_b.setdefault((y, z), set()).add(j)
    ideal = len(grp_a) * MT0 * (bpe) + len(grp_b) * MT1 * (BPE.get(cell.get("dtypeB"), bpe)
                                                          if cell.get("dtypeB") else bpe)
    actual = sum(len(v) for v in grp_a.values()) * MT0 * bpe + \
        sum(len(v) for v in grp_b.values()) * MT1 * (BPE.get(cell.get("dtypeB"), bpe)
                                                    if cell.get("dtypeB") else bpe)
    reuse_excess = actual / ideal - 1.0 if ideal else 0.0
    layout = cell.get("layoutA", "natural") or "natural"
    pad = int(cell.get("panel_pitch", 256)) if layout == "PanelPitchA" else 0
    ta = str(cell.get("transA", "T")).upper()
    tb = str(cell.get("transB", "N")).upper()
    Dg_a, Dl_a, R_a, G_a = operand_channels(M, MT0, K, DU, bpe, ta == "T", koffs_a, P, gran, C,
                                            layout if layout in ("StripA", "PanelPitchA")
                                            else "natural", pad)
    Dg_b, Dl_b, R_b, G_b = operand_channels(N, MT1, K, DU, bpe, tb == "N", koffs_b, P, gran, C,
                                            "natural", 0)
    ba, bb = M * K, N * K
    wa = ba / float(ba + bb) if (ba + bb) else 1.0
    S_split = len({(y * bpe) % P // gran for y in split}) if g > 1 else 1
    S_classes = len({(o * bpe) % P // gran for o in k_offsets})
    n_cap = n_res if CONCURRENCY != "rectangle" else a["cu"]
    return {"n_wg": rg["wg"], "n_res_cap": n_cap,
            "SU_eff": su_eff, "S_stagger": s_stag, "S_split": S_split, "S": len(k_offsets),
            "S_classes": S_classes,
            "reuse_excess": reuse_excess, "n_resident": len(res3),
            "S_panel": (min(C, t0, P // max(gran, pad)) if pad else 1),
            "R": R_a, "G": G_a, "D_g": Dg_a, "D_l": Dl_a, "D_g_B": Dg_b, "D_l_B": Dl_b,
            "w_A": wa, "C": C, "P": P, "tiles0": t0, "tiles1": t1,
            "iters_per_wg": max(1, ceil_div(K, DU) // g), "g": g, "layout": layout,
            "rho": rg["rho"], "regime": rg}


def phi(rho, rho0):
    """Legacy smooth memory-boundness weight (kept for reference; not used by log_cost)."""
    return rho * rho / (rho * rho + rho0 * rho0) if rho > 0 else 0.0


SMAX_P = 4.0          # smoothness of the roofline max (fixed, not fitted)
CONCURRENCY = "window"    # "window": resident workgroups in WGM order; "rectangle": legacy


def _smax(a, b, p=SMAX_P):
    return (a ** p + b ** p) ** (1.0 / p)


def roof_log(r, x):
    """ln of the roofline time ratio when the memory time grows by (1+x): r = T_mem/T_comp."""
    if r <= 0 or x == 0:
        return 0.0
    return math.log(_smax(r * (1.0 + x), 1.0) / _smax(r, 1.0))


def sigma(iters, I0):
    return I0 / (I0 + iters) if I0 > 0 else 1.0


def log_cost(cell, k, base_us=None, st=None):
    """Sum of mechanism log-time contributions for a cell: {mechanism: dlnT, ...}.

    Only mechanisms that DIFFER between two cells matter for a delta, so absolute levels are
    irrelevant; each term is the mechanism's inflation over its ideal (no camping, no split...).
    `st` (mechanism_state) may be precomputed: it depends on structure only, never on k.
    """
    if st is None:
        st = mechanism_state(cell, k)
    rg = st["regime"]
    r = rg["rho"] / k["rho0"]
    if rg.get("mall_resident"):                 # MALL_RESIDENCY -> MEMORY_BOUNDNESS (M1)
        r /= max(1.0, k.get("mall_bw_ratio", 1.0))
    sg = sigma(st["iters_per_wg"], k["I0"])
    out = {}
    hg = st["w_A"] * h_camp(st["D_g"], st["C"]) + (1 - st["w_A"]) * h_camp(st["D_g_B"], st["C"])
    hl = st["w_A"] * h_camp(st["D_l"], st["C"]) + (1 - st["w_A"]) * h_camp(st["D_l_B"], st["C"])
    # Roofline form: camping inflates only the memory time, T = smax(T_mem*(1+x), T_comp);
    # r = rho/rho0 places the knee (rho from public peaks; rho0 absorbs achievable-vs-peak).
    out["CHANNEL_CAMPING"] = roof_log(r, k["kappa_camp"] * sg * hg)
    out["WG_SPAN_PENALTY"] = roof_log(r, max(0.0, k["kappa_local"]) * hl)
    out["SHARED_OPERAND_REUSE"] = roof_log(r, max(0.0, k.get("kappa_reuse", 0.0)) *
                                           st.get("reuse_excess", 0.0))
    t_base = base_us or cell.get("base_us") or rg["t_est_us"]
    g = st["g"]
    a = arch_of(cell)
    fb = k.get("fill_bw_frac", 0.0)
    if fb and fb > 0:                            # GRID_FILL (graph-mag-2 M2)
        n_act = max(1, min(st["n_wg"], st["n_res_cap"]))
        if k.get("fill_wgp", 0.0) >= 0.5 and a.get("fill_slots"):
            w = cell.get("wg_waves")
            cover = min(1.0, float(w) / a["fill_slot_simds"]) if w else 1.0
            f_c = min(1.0, n_act * cover / a["fill_slots"])
        else:
            f_c = min(1.0, n_act / a["cu"])
        f_m = min(1.0, n_act * fb / a["cu"])
        out["GRID_FILL"] = (math.log(_smax(r / f_m, 1.0 / f_c) / _smax(r, 1.0))
                            if r > 0 else math.log(1.0 / f_c))
    else:
        out["GRID_FILL"] = 0.0
    if g > 1:
        acc = 4
        red_bytes = 2.0 * g * int(cell["M"]) * int(cell["N"]) * acc * int(cell.get("batch", 1) or 1)
        t_red = red_bytes / (a["dram_gbs"] * 1e3) * k["reduce_eff"]
        out["REDUCTION_TRAFFIC"] = math.log1p(t_red / t_base)
        out["EXTRA_LAUNCH"] = math.log1p(k["launch_us"] / t_base)
        out["SPLIT_OVERHEAD"] = math.log1p(max(0.0, k["split_wg_cost"]) * (g - 1))
    else:
        out["REDUCTION_TRAFFIC"] = out["EXTRA_LAUNCH"] = out["SPLIT_OVERHEAD"] = 0.0
    # Empirical: stagger at compute-bound pow2 K costs (only when the edge is trained).
    kb = int(cell["K"]) * rg["bpe"]
    if st["S_stagger"] >= 2 and rg["rho"] < 0.5 and kb in (16384, 32768):
        out["POW2_K_ALIAS"] = math.log1p(k["pow2_alias"])
    else:
        out["POW2_K_ALIAS"] = 0.0
    if cell.get("layoutA") in ("StripA", "PanelPitchA") and not cell.get("prepacked", True):
        out["PACKING_COST"] = math.log1p(2.0 * rg["a_bytes"] / (a["dram_gbs"] * 1e3) / t_base)
    else:
        out["PACKING_COST"] = 0.0
    if cell.get("layoutB") == "PanelPitchB":
        out["PANEL_B"] = 0.0      # falsified node: no structural gain modeled
    return out, st


def _tier(cell, working_set_bytes):
    """Smallest memory tier that holds the A+B working set: (name, bandwidth in B/us)."""
    a = arch_of(cell)
    l2 = a.get("l2_mb_per_xcd")
    if l2 and a.get("l2_tbs") and working_set_bytes <= l2 * 2 ** 20:
        return "L2", a["l2_tbs"] * 1e6
    if a.get("mall_tbs") and working_set_bytes <= (a.get("mall_mb") or 0) * 2 ** 20:
        return "MALL", a["mall_tbs"] * 1e6
    return "DRAM", a["dram_gbs"] * 1e3


def streamk_structure(cell):
    """Structural Stream-K quantities (no constants).

    Decomposition from feature_enable.predict_entry (tiles, iters, resolved incumbent GSU
    including auto-GSU, the host grid rule, c_fix); then the graph-v2 pieces:
      * dp_path / sk_path: per-workgroup critical paths in mainloop iterations;
      * fix: c_fix iterations on the critical path only when a workgroup boundary falls INSIDE
        a tile (j*L mod iters != 0); with iters == 1 nothing is split;
      * traffic: tile-panel bytes T*I*(MT0+MT1)*DU*bpe from an L2/MALL tier, compulsory A+B
        bytes from DRAM; Stream-K adds 2*MT0*MT1*ws_bpe per split boundary, the incumbent's
        GSU split pays 2*T*g*MT0*MT1*acc_bpe that the StreamK clamp (GSU := 1) removes.
    """
    sys.path.insert(0, HERE)
    import feature_enable as fe                                # noqa: E402  (tools/)
    a = arch_of(cell)
    M, N, K = int(cell["M"]), int(cell["N"]), int(cell["K"])
    B = int(cell.get("batch", 1) or 1)
    mt0, mt1, du = int(cell["MT0"]), int(cell["MT1"]), int(cell["DU"])
    incumbent = dict(cell, GSU=cell.get("GSU_inc", cell.get("GSU", 1)),
                     GA=cell.get(REQ, {}).get("GA", cell.get("GA")))
    sol = {"mt0": mt0, "mt1": mt1, "depthu": du,
           "gsu": resolved_gsu(incumbent),
           "occupancy": cell.get("occupancy", 1)}
    bpe = BPE.get(dtype_of(cell), 2)
    bpe_b = BPE.get(cell.get("dtypeB"), bpe) if cell.get("dtypeB") else bpe
    ws_bpe = int(cell.get("ws_bpe") or 4)
    pe = fe.predict_entry(M, N, B, K, sol, a["cu"], bpe, 4, 1 << 40, 0.01, bpe_compute=ws_bpe)
    if pe is None:
        return None
    T, I, G = pe["tiles"], pe["iters"], pe["sk_grid"]
    g_inc = max(1, int(pe["gsu_eff"]))
    slots = a["cu"] * max(1, int(sol["occupancy"] or 1))
    dp_path = math.ceil(T * g_inc / slots) * math.ceil(I / g_inc)
    c_fix = (2.0 * mt0 * mt1 * ws_bpe) / ((mt0 * bpe + mt1 * bpe_b) * du)
    grid_src = "host rule (feature_enable.sk_grid)"
    explicit = bool(cell.get("sk_grid"))
    degraded = pe["stratum"].startswith("S0a") and not (explicit and cell.get("WA") == "queue")
    if explicit:
        G = int(cell["sk_grid"])
        grid_src = "explicit (edit)"
    if explicit and cell.get("WA") == "queue":
        # the REALIZED queue decomposition, carried explicitly by the edit (e.g. the work-queue
        # arm of codex-ws cell 3 runs G = 912 queue workers over U = T*s items, not T tiles)
        s = int(cell.get("sk_parts") or 1)
        if s <= 1:
            segs = math.ceil(T / max(1, min(G, slots)))
            sk_path, n_inside, fix = segs * I, 0, 0.0
        else:
            segs = math.ceil(T * s / G)
            sk_path = segs * math.ceil(I / s)
            n_inside = T * (s - 1)
            fix = c_fix
        whole = s <= 1
    else:
        if explicit and G != pe["sk_grid"]:
            whole = G <= T and T % G == 0           # static grid: whole tiles iff T % G == 0
        else:
            whole = pe["stratum"].startswith(("S0", "S4w")) or G == T
        if whole:
            segs = math.ceil(T / max(1, min(G, slots)))
            sk_path, n_inside, fix = math.ceil(T / slots) * I, 0, 0.0
        else:
            L = math.ceil(T * I / G)
            sk_path = L
            segs = L // I + (2 if L % I else 0) if L >= I else (2 if I % L else 1)
            n_inside = sum(1 for j in range(1, G) if j * L < T * I and (j * L) % I)
            fix = c_fix if n_inside else 0.0
    ws = (M * K * bpe + N * K * bpe_b) * B
    tier, bw = _tier(cell, ws)
    panel = T * I * (mt0 * bpe + mt1 * bpe_b) * du
    fix_bytes = n_inside * 2.0 * mt0 * mt1 * ws_bpe
    red_inc = 2.0 * T * g_inc * mt0 * mt1 * ws_bpe if g_inc > 1 else 0.0
    traffic_sk = (ws if tier == "DRAM" else panel) + fix_bytes
    traffic_inc = (ws if tier == "DRAM" else panel) + red_inc
    return {**pe, "dp_path": dp_path, "sk_path": sk_path, "fix": fix, "n_inside": n_inside,
            "fix_bytes": fix_bytes,
            "whole": whole, "tier": tier, "grid_used": G, "grid_source": grid_src, "segs": segs,
            "degraded": degraded, "bw_tier_Bpus": bw, "traffic_sk": traffic_sk,
            "traffic_inc": traffic_inc, "path_ratio": (sk_path + fix) / dp_path,
            "t_est_us": regime(cell)["t_est_us"]}


def streamk_from_structure(sk, k, wqs=False, base_us=None, off=None):
    """Relative time change of the Stream-K edit from its structure and the measured base.

    t_work = T_base - t_fixed_us scales with the critical path, floored by the tier bandwidth
    (BW_SATURATION); the Stream-K launch adds sk_fixed_us, every tile segment on a worker's
    critical path sk_tile_us, and stealing one probe per worker (ws_probe_us)."""
    if sk.get("degraded"):
        return 0.0                  # the host degrades Stream-K to data-parallel (S0a): no-op
    off = off or set()
    t_fixed = 0.0 if "KERNEL_FIXED_LATENCY" in off else k["t_fixed_us"]
    t_base = base_us or (sk["t_est_us"] + t_fixed)
    work = max(0.05 * t_base, t_base - t_fixed)
    fix = 0.0 if "PARTIAL_TILE_FIXUP" in off else sk["fix"]
    ratio = 1.0 if "TAIL_WAVE_FILL" in off else (sk["sk_path"] + fix) / sk["dp_path"]
    fix_b = 0.0 if "PARTIAL_TILE_FIXUP" not in off else sk.get("fix_bytes", 0.0)
    floor = 0.0 if "BW_SATURATION" in off else (sk["traffic_sk"] - fix_b) / sk["bw_tier_Bpus"]
    t_sk = max(work * ratio, floor)
    if sk["whole"] and sk["dp_path"] == sk["sk_path"]:
        t_sk = work                                      # same decomposition: inert
    t_sk += k["sk_tile_us"] * sk["segs"]                 # PERSISTENT_TILE_OVERHEAD
    if wqs:
        t_sk += k["ws_probe_us"]                         # QUEUE_ATOMIC: one probe per worker
    return (t_sk - work + k["sk_fixed_us"]) / t_base


def streamk_delta(cell, k, base_us=None, off=None):
    """Stream-K (and work-queue / stealing) delta from the graph-v2 structural model; `off`
    names Stream-K price terms switched off by a supplied graph (time_terms)."""
    sk = streamk_structure(cell)
    if sk is None:
        return None
    return {"delta": streamk_from_structure(sk, k, bool(cell.get("WQS")),
                                            base_us or cell.get("base_us"), off),
            "cut_terms": sorted(off or ()), **sk}


SK_TERM_CONST = {"SK_SETUP_COST": "sk_fixed_us", "PERSISTENT_TILE_OVERHEAD": "sk_tile_us",
                 "QUEUE_ATOMIC": "ws_probe_us"}


def time_terms(graph):
    """Mechanisms with a perf edge into TIME in the supplied graph (None: the compiled graph).

    Cut semantics are term-level: removing `perf:<M>->TIME` from a supplied graph zeroes the
    price term M in predict.  The formula INSIDE a term (which derivations and upstream perf
    edges feed it) is a compiled projection of the graph: cutting an upstream perf edge does not
    change a price (Codex 08:14); clamp, gate, requires and substitution edges are read from the
    supplied graph at run time."""
    if graph is None:
        return None
    return {e["src"] for e in _edges_of_kind(graph, "perf") if e["dst"] == "TIME"}


def _sk_key(c):
    """The Stream-K part of a cell's effective state (work assignment, geometry, stealing)."""
    sk = c.get("TPS", "DP") == "SK"
    return (sk, c.get("WA", "static") if sk else None, c.get("sk_grid") if sk else None,
            c.get("sk_parts") if sk else None, bool(c.get("WQS")) if sk else False)


def _sk_rel(cell, k, off):
    """Stream-K time relative to the data-parallel incumbent, structural reference time."""
    if cell.get("TPS", "DP") != "SK":
        return 0.0
    sk = streamk_structure(cell)
    return None if sk is None else streamk_from_structure(sk, k, bool(cell.get("WQS")), None, off)


def _sk_transition(base_cell, edited, k, base_us, off, sk_cut, trace, refusals):
    """An edit that starts FROM a Stream-K cell (adding or removing stealing, changing the work
    assignment or geometry, or removing Stream-K).  Probe-only changes at the same work
    assignment and geometry are anchored on the base configuration's time when given; every
    other transition is the composition (1 + edited/A)/(1 + base/A) - 1 of the two Stream-K
    prices under the SAME term mask (codex-review-2 09:18, 09:20, 09:21), which needs the
    structural reference time: an anchored call is refused rather than silently priced at 0."""
    kb, ke = _sk_key(base_cell), _sk_key(edited)
    probe_only = kb[:4] == ke[:4] and kb[4] != ke[4]
    t_base = base_us or base_cell.get("base_us")
    cut = [t for t in sk_cut if t == "QUEUE_ATOMIC"] + sorted(off or ())

    def refuse(why):
        return {"delta_pct": None, "dlog": None, "error": why, "paths": [], "closure": trace,
                "refusals": refusals, "edited": edited, "cut_terms": cut}
    if probe_only and t_base:
        sign = 1.0 if ke[4] else -1.0
        x = sign * k["ws_probe_us"] / t_base
        if x <= -0.99:
            return refuse("stealing-probe removal exceeds the base time")
        dlog = math.log1p(x)
        what = "add_node(WorkQueueStealing)" if ke[4] else "remove_node(WorkQueueStealing)"
        return {"delta_pct": 100 * math.expm1(dlog), "dlog": dlog,
                "paths": [(f"{what} -> STEAL_BOUND (0 on idle) + QUEUE_ATOMIC -> TIME "
                           f"(anchored on the base configuration)", dlog)],
                "closure": trace, "refusals": refusals, "edited": edited,
                "cut_terms": [t for t in sk_cut if t == "QUEUE_ATOMIC"]}
    if t_base:
        return refuse("anchored Stream-K transition from a Stream-K base (work assignment, "
                      "geometry or Stream-K removal) is not priced: give the data-parallel "
                      "incumbent as the base, or call without base_us for the structural price")
    de, db = _sk_rel(edited, k, off), _sk_rel(base_cell, k, off)
    if de is None or db is None:
        return refuse("streamk model undefined")
    if de <= -0.99 or db <= -0.99:
        return refuse(f"Stream-K price clips at -99% under the supplied cuts "
                      f"(edited {100 * de:+.1f}%, base {100 * db:+.1f}% vs the incumbent)")
    dlog = math.log1p(de) - math.log1p(db)
    return {"delta_pct": 100 * math.expm1(dlog), "dlog": dlog,
            "paths": [(f"Stream-K {kb} -> {ke}: (1 + {100 * de:+.3f}%)/(1 + {100 * db:+.3f}%) "
                       f"vs the data-parallel incumbent, same term mask", dlog)],
            "closure": trace, "refusals": refusals, "edited": edited, "cut_terms": cut}


# graph-v2 edge ids each priced mechanism term travels (graph-mag-2 D0: the viewer's request for
# machine-readable paths; graph/schema-v2.md "predict output").  A term's ids are the edges from
# the knobs it reads to TIME; MEMORY_BOUNDNESS-modulated terms add the MALL edges when resident.
_MB = ["der:rho->MEMORY_BOUNDNESS"]
_MALL = ["der:mall_bytes->MALL_RESIDENCY", "perf:MALL_RESIDENCY->MEMORY_BOUNDNESS"]
MECH_EDGES = {
    "CHANNEL_CAMPING": ["perf:StaggerU->K_START_SPREAD", "der:SU_eff->K_START_SPREAD",
                        "der:StaggerUMapping->K_START_SPREAD", "der:SummationSplit->K_START_SPREAD",
                        "der:K_START_SPREAD->CHANNEL_DIVERSITY",
                        "der:TILE_PHASE_SPREAD->CHANNEL_DIVERSITY",
                        "der:ROW_PHASE_DIVERSITY->CHANNEL_DIVERSITY",
                        "der:ROW_CHUNK_SPAN->CHANNEL_DIVERSITY",
                        "der:CONCURRENCY_WINDOW->CHANNEL_CAMPING",
                        "perf:CHANNEL_DIVERSITY->CHANNEL_CAMPING",
                        "perf:MEMORY_BOUNDNESS->CHANNEL_CAMPING", "perf:PHASE_LOCK->CHANNEL_CAMPING",
                        "der:iters_per_wg->PHASE_LOCK", "perf:CHANNEL_CAMPING->TIME"] + _MB,
    "WG_SPAN_PENALTY": ["der:ROW_PHASE_DIVERSITY->WG_CHANNEL_SPAN",
                        "der:ROW_CHUNK_SPAN->WG_CHANNEL_SPAN", "perf:WG_CHANNEL_SPAN->WG_SPAN_PENALTY",
                        "perf:WG_SPAN_PENALTY->TIME"] + _MB,
    "SHARED_OPERAND_REUSE": ["der:CONCURRENCY_WINDOW->SHARED_OPERAND_REUSE",
                             "perf:StaggerUMapping->SHARED_OPERAND_REUSE",
                             "perf:WorkGroupMapping->SHARED_OPERAND_REUSE",
                             "perf:SHARED_OPERAND_REUSE->TIME"] + _MB,
    "GRID_FILL": ["der:archCaps.CUCount->GRID_FILL", "der:CONCURRENCY_WINDOW->GRID_FILL",
                  "der:archCaps.FillSlots->GRID_FILL", "der:WorkGroup->GRID_FILL",
                  "perf:SummationSplit->GRID_FILL", "perf:GRID_FILL->TIME"] + _MB,
    "REDUCTION_TRAFFIC": ["perf:SummationSplit->REDUCTION_TRAFFIC", "perf:REDUCTION_TRAFFIC->TIME"],
    "EXTRA_LAUNCH": ["perf:SummationSplit->EXTRA_LAUNCH", "perf:EXTRA_LAUNCH->TIME"],
    "SPLIT_OVERHEAD": ["perf:SummationSplit->SPLIT_OVERHEAD", "perf:SPLIT_OVERHEAD->TIME"],
    "POW2_K_ALIAS": ["perf:StaggerU->POW2_K_ALIAS", "perf:POW2_K_ALIAS->TIME"],
    "PACKING_COST": ["perf:StripA->PACKING_COST", "perf:PanelPitchA->PACKING_COST",
                     "perf:PACKING_COST->TIME"],
    "STREAMK": ["clamp:StreamK->GlobalSplitU", "perf:StreamK->TAIL_WAVE_FILL",
                "perf:TAIL_WAVE_FILL->TIME", "perf:StreamK->PARTIAL_TILE_FIXUP",
                "perf:PARTIAL_TILE_FIXUP->TIME", "perf:BW_SATURATION->TIME",
                "perf:KERNEL_FIXED_LATENCY->TIME", "perf:StreamK->SK_SETUP_COST",
                "perf:SK_SETUP_COST->TIME", "perf:StreamK->PERSISTENT_TILE_OVERHEAD",
                "perf:PERSISTENT_TILE_OVERHEAD->TIME"],
    "QUEUE": ["perf:WorkQueueStealing->QUEUE_ATOMIC", "perf:QUEUE_ATOMIC->TIME",
              "perf:WorkQueueStealing->STEAL_BOUND", "perf:STEAL_BOUND->TIME"],
}
UNPRICED_NODES = {   # feature -> (mechanism node, edge ids, reason): present in the graph, no price
    "KRing": ("SCALAR_LOOP_OVERHEAD", ["perf:KRing->SCALAR_LOOP_OVERHEAD"],
              "no magnitude on the graph (codex-col-parity: scalar instructions per iteration "
              "not modeled); the total is a partial sum without it"),
}
PREDICT_SCHEMA = "polymorphic-tensile/graph-core-predict/1"


def _stealing_toggles(base_cell, edited):
    """The edit switches work-queue stealing on or off: the WQS flag, or the active stealing of a
    Stream-K cell (removing Stream-K also ends its stealing)."""
    return (bool(base_cell.get("WQS")) != bool(edited.get("WQS"))
            or _sk_key(base_cell)[4] != _sk_key(edited)[4])


def _live_edge_ids(graph):
    """Edge ids of the supplied graph (a Graph, a graph-v2 dict or an edge list); None for the
    compiled graph, where every id is live."""
    if graph is None:
        return None
    src = (graph.v2["edges"] if isinstance(graph, Graph)
           else graph.get("edges", []) if isinstance(graph, dict) else graph)
    return {e["id"] for e in src}


def _structured(res, base_cell, edited, terms, closure, graph=None):
    """Machine-readable companion of predict()'s path text (schema PREDICT_SCHEMA): every priced
    term with its dlog and edge ids, every unpriced node the edit reaches, `partial` = the total
    omits at least one reached mechanism, `unpriced` = no term is priced at all.

    Never changes a price.  A priced edit that switches stealing on or off names the QUEUE edges
    as a zero-dlog term (the queue's price, if any, is inside the STREAMK term), on every return
    path.  An unpriced feature is reached in either direction (switched on or off, alone or in a
    composite edit); its path text is written here, so the text and the record agree.  Only
    edges of the supplied graph are linked: an id that the graph lacks (a cut, e.g. a removed
    `perf:<M>->TIME`) is listed in `cut_edge_ids` instead, next to the result's `cut_terms`; an
    unpriced node none of whose edges is in the graph is not reached."""
    resident = bool(regime(base_cell).get("mall_resident") or regime(edited).get("mall_resident"))
    live = _live_edge_ids(graph)
    cut_ids = {f"perf:{m}->TIME" for m in res.get("cut_terms") or ()}

    def linked(ids):
        cut_ids.update(i for i in ids if live is not None and i not in live)
        return [i for i in ids if live is None or i in live]
    if (res.get("dlog") is not None and _stealing_toggles(base_cell, edited)
            and all(m != "QUEUE" for m, _ in terms)):
        terms = [*terms, ("QUEUE", 0.0)]
    priced = []
    for m, d in terms:
        ids = list(MECH_EDGES.get(m, [f"perf:{m}->TIME"]))
        if resident and _MB[0] in ids:
            ids += _MALL
        priced.append({"mechanism": m, "dlog": d, "edge_ids": linked(ids)})
    unpriced = []
    for feat, (node, ids, why) in UNPRICED_NODES.items():
        flag = feat.lower()
        if bool(edited.get(flag)) == bool(base_cell.get(flag)):
            continue
        ids = linked(ids)
        if not ids:
            continue                             # the supplied graph cut every edge it travels
        unpriced.append({"feature": feat, "node": node, "edge_ids": ids, "reason": why})
        op = "add_node" if edited.get(flag) else "remove_node"
        text = f"{op}({feat}) -> {node} -> TIME (unpriced: 0)"
        if all(path != text for path, _ in res["paths"]):
            res["paths"].append((text, 0.0))
    clo = [t[0] for t in closure or [] if isinstance(t, tuple) and isinstance(t[0], str)
           and t[0].split(":")[0] in ("clamp", "gate")]
    ids = sorted({i for p in priced for i in p["edge_ids"]} | {i for u in unpriced
                                                              for i in u["edge_ids"]} | set(clo))
    res["structured"] = {"schema": PREDICT_SCHEMA, "priced_terms": priced,
                         "unpriced_nodes": unpriced, "closure_edge_ids": clo,
                         "mechanism_edge_ids": ids,
                         "cut_terms": list(res.get("cut_terms") or []),
                         "cut_edge_ids": sorted(cut_ids),
                         "partial": bool(unpriced) or res.get("dlog") is None,
                         "unpriced": res.get("dlog") is None or (not priced and bool(unpriced))}
    return res


def predict(base_cell, ops, k=None, base_us=None, graph=None):
    """Predicted delta of an edit (ops) applied to base_cell.

    Returns {'delta_pct', 'dlog', 'paths': [(path, dlog)], 'closure', 'refusals',
             'edited', 'state_base', 'state_edit', 'correctness', 'cut_terms',
             'structured'} (structured: see _structured / graph/schema-v2.md).
    """
    k = k or load_constants()
    edited, trace, refusals = apply_edit(base_cell, ops, graph)
    paths = []
    on = time_terms(graph)
    cut, sk_cut = [], []
    if on is not None:
        for term, const in SK_TERM_CONST.items():
            if term not in on:
                k = dict(k, **{const: 0.0})
                sk_cut.append(term)
    off = None if on is None else {t for t in ("TAIL_WAVE_FILL", "PARTIAL_TILE_FIXUP",
                                               "BW_SATURATION", "KERNEL_FIXED_LATENCY")
                                   if t not in on}
    base_sk = base_cell.get("TPS", "DP") == "SK"
    if edited.get("TPS") == "SK" and not base_sk:
        sk = streamk_delta(edited, k, base_us, off=off)
        if sk is None:
            return _structured({"delta_pct": None, "dlog": None,
                                "error": "streamk model undefined", "paths": [],
                                "closure": trace, "refusals": refusals, "edited": edited},
                               base_cell, edited, [], trace, graph)
        cut += sk_cut + sk.get("cut_terms", [])
        d = sk["delta"]
        paths.append(("add_node(StreamK) -> [clamp GSU:=1] -> TAIL_WAVE_FILL (path "
                      f"{sk['dp_path']}->{sk['sk_path']}) + PARTIAL_TILE_FIXUP ({sk['n_inside']} "
                      f"split boundaries) -> BW_SATURATION ({sk['tier']} floor) -> "
                      f"KERNEL_FIXED_LATENCY -> TIME (stratum={sk['stratum'][:3]})",
                      math.log1p(max(-0.99, d))))
        dlog = math.log1p(max(-0.99, d))
        terms = [("STREAMK", dlog)] + ([("QUEUE", 0.0)] if edited.get("WQS") else [])
        return _structured({"delta_pct": 100 * math.expm1(dlog), "dlog": dlog, "paths": paths,
                            "closure": trace, "refusals": refusals, "edited": edited,
                            "streamk": sk, "cut_terms": cut}, base_cell, edited, terms, trace,
                           graph)
    if base_sk and _sk_key(base_cell) != _sk_key(edited):
        r = _sk_transition(base_cell, edited, k, base_us, off, sk_cut, trace, refusals)
        return _structured(r, base_cell, edited,
                           [("STREAMK", r["dlog"])] if r.get("dlog") is not None else [], trace,
                           graph)
    cb, sb = log_cost(base_cell, k, base_us)
    ce, se = log_cost(edited, k, base_us)
    dlog = 0.0
    terms = []
    for m in sorted(set(cb) | set(ce)):
        dm = ce.get(m, 0.0) - cb.get(m, 0.0)
        if on is not None and m not in on:
            if abs(dm) > 1e-12:
                cut.append(m)
            continue                             # term switched off by the supplied graph
        if abs(dm) > 1e-12:
            paths.append((_path_text(m, sb, se, ops), dm))
            terms.append((m, dm))
            dlog += dm
    # An unpriced feature (KRing) adds its "(unpriced: 0)" path in _structured, either direction.
    return _structured({"delta_pct": 100 * math.expm1(dlog), "dlog": dlog, "paths": paths,
                        "closure": trace, "refusals": refusals, "edited": edited,
                        "state_base": _brief(sb), "state_edit": _brief(se),
                        "correctness": correctness(edited), "cut_terms": cut},
                       base_cell, edited, terms, trace, graph)


def _brief(st):
    return {k: st[k] for k in ("SU_eff", "S", "S_panel", "R", "G", "D_g", "D_l", "iters_per_wg",
                               "g", "layout", "rho", "tiles0", "tiles1")}


def _path_text(m, sb, se, ops):
    opstr = "; ".join(f"{o}({','.join(a + [f'{x}={y}' for x, y in kw.items()])})"
                      for o, a, kw in ops)
    if m == "CHANNEL_CAMPING":
        chain = (f"S {sb['S']}->{se['S']}, S_p {sb['S_panel']}->{se['S_panel']}, "
                 f"R {sb['R']}, G {sb['G']}->{se['G']} => D_g {sb['D_g']}->{se['D_g']}")
        return (f"[{opstr}] -> K_START_SPREAD/TILE_PHASE_SPREAD/ROW_CHUNK_SPAN -> CHANNEL_DIVERSITY"
                f" ({chain}) -> CHANNEL_CAMPING (roofline rho={sb['rho']:.2f}, sigma(I="
                f"{se['iters_per_wg']})) -> TIME")
    if m == "WG_SPAN_PENALTY":
        return f"[{opstr}] -> ROW_CHUNK_SPAN -> WG_CHANNEL_SPAN (D_l {sb['D_l']}->{se['D_l']}) -> TIME"
    if m == "GRID_FILL":
        return (f"[{opstr}] -> SummationSplit(g={se['g']}) -> GRID_FILL (W {sb['n_wg']}->"
                f"{se['n_wg']} of {se['n_res_cap']} resident) -> TIME")
    if m in ("REDUCTION_TRAFFIC", "EXTRA_LAUNCH", "SPLIT_OVERHEAD"):
        return f"[{opstr}] -> SummationSplit(g={se['g']}) -> {m} -> TIME"
    if m == "POW2_K_ALIAS":
        return f"[{opstr}] -> StaggerU -> POW2_K_ALIAS (empirical) -> TIME"
    if m == "PACKING_COST":
        return f"[{opstr}] -> layout without PREPACKED_WEIGHTS -> PACKING_COST -> TIME"
    return f"[{opstr}] -> {m} -> TIME"


# ---------------------------------------------------------------------------
# Compensation search and recovery patterns
# ---------------------------------------------------------------------------
def trigger_effect(base_cell, trig_cell):
    """Nodes whose duty a trigger removes, and nodes it adds, read off the EFFECTIVE layers.

    lost: an active node driven to its off state by an op or a clamp (StaggerU: SU_eff > 0 ->
    SU 0; GlobalSplitU: GSU > 1 -> 1; StaggerUMapping: the stagger driver rewired while the
    stagger stays on).  added: a feature node switched on (StreamK, WorkQueueStealing, USO,
    layouts, SummationSplit, KRing).  The compensation search only looks at substitution
    edges whose destination is one of these nodes (Codex 08:14)."""
    b, _, _ = apply_edit(base_cell, [])
    t = trig_cell
    lost, added = [], []
    if (b.get("SU") or 0) and not (t.get("SU") or 0):
        lost.append("StaggerU")
    if (t.get("SU") or 0) and int(b.get("mapping", 0) or 0) != int(t.get("mapping", 0) or 0):
        lost.append("StaggerUMapping")
    gb, gt = resolved_gsu(b), resolved_gsu(t)
    if isinstance(gb, int) and gb > 1 and gt == 1:
        lost.append("GlobalSplitU")
    for f, node, off in (("TPS", "StreamK", "DP"), ("WQS", "WorkQueueStealing", 0),
                         ("uso", "USO", 0), ("kring", "KRing", 0)):
        if (b.get(f) or off) == off and (t.get(f) or off) != off:
            added.append(node)
    for f in ("layoutA", "layoutB"):
        if (b.get(f) or "natural") == "natural" and (t.get(f) or "natural") != "natural":
            added.append(t[f])
    if (gt if isinstance(gt, int) else 1) > 1 and not (isinstance(gb, int) and gb > 1):
        added.append("SummationSplit")
    return lost, added


def _regime_check(e, base_cell, requirement, comp_ops):
    """Evaluate a substitution edge's computable regime predicates on the base cell BEFORE
    pricing.  Returns a reason string when the edge is not eligible, else None."""
    rg = e.get("regime") or {}
    r = regime(base_cell)
    if "requirement_in" in rg and (requirement or "none") not in rg["requirement_in"]:
        return f"requirement {requirement!r} not in {rg['requirement_in']}"
    if "tiles0_ge" in rg and r["tiles0"] < rg["tiles0_ge"]:
        return f"tiles0 {r['tiles0']} < {rg['tiles0_ge']}"
    if "iters_per_split_ge" in rg:
        for op, _, kw in comp_ops:
            g = kw.get("g", kw.get("GSU"))
            if op == "add_node" and isinstance(g, int) and r["iters"] // g < rg["iters_per_split_ge"]:
                return f"{r['iters']} K iterations over g={g} splits < {rg['iters_per_split_ge']}"
    return None


def candidate_compensations(base_cell, trigger_ops, graph=None, requirement="both",
                            trig_cell=None, with_reasons=False):
    """Compensating edits for the duty the trigger removes, filtered BEFORE pricing.

    A substitution edge is a candidate only if (1) it carries a proposal, (2) its destination
    is a node the trigger removes or adds (trigger_effect: duty match), (3) its computable
    regime predicates hold on the base cell, and (4) none of the fields it requests is
    overwritten by a clamp the trigger keeps active (e.g. GSU under Stream-K: the
    StreamK -> GlobalSplitU clamp sets GSU := 1, so a split proposal is not eligible).
    A proposal with `params` expands over them.  Returns [(edge, ops_text, replaces_trigger)],
    or (that list, [(edge id, ops_text, reason)]) with with_reasons=True.
    """
    if trig_cell is None:
        trig_cell, _, _ = apply_edit(base_cell, trigger_ops, graph)
    lost, added = trigger_effect(base_cell, trig_cell)
    affected = set(lost) | set(added)
    out, skipped = [], []
    for e in _edges_of_kind(graph, "substitution"):
        pr = e.get("proposal")
        if not pr:
            continue
        params = pr.get("params") or {}
        texts = [pr["ops"]]
        if params:
            (name, values), = params.items()
            texts = [pr["ops"].replace("{" + name + "}", str(v)) for v in values]
        for text in texts:
            if e["dst"] not in affected:
                skipped.append((e["id"], text, f"duty of {e['dst']} is not removed by the "
                                                f"trigger (lost={lost}, added={added})"))
                continue
            comp = parse_edit(text)
            why = _regime_check(e, base_cell, requirement, comp)
            if why is None:
                replaces = bool(pr.get("replaces_trigger"))
                ops = comp if replaces else list(trigger_ops) + comp
                try:
                    ce, ctrace, _ = apply_edit(base_cell, ops, graph)
                except ValueError as ex:
                    why = f"not composable with the trigger: {ex}"
                else:
                    ref = apply_edit(base_cell, [] if replaces else trigger_ops, graph)[0]
                    asked = {f for f, v in ce[REQ].items() if v != ref[REQ].get(f)}
                    hit = sorted(f for f in asked if ce.get(f) != ce[REQ].get(f))
                    if hit:
                        by = sorted({eid for eid, kv in ctrace if not eid.startswith("op")
                                     and set(kv) & set(hit)})
                        why = f"requested {hit} overwritten by {by}"
                    elif {kk: v for kk, v in ce.items() if kk != REQ} == \
                            {kk: v for kk, v in trig_cell.items() if kk != REQ}:
                        why = "same effective configuration as the trigger"
            if why:
                skipped.append((e["id"], text, why))
            else:
                out.append((e, text, bool(pr.get("replaces_trigger"))))
    return (out, skipped) if with_reasons else out


def ratio_pct(option_pct, ref_pct):
    """Change of an option relative to a reference, both given vs the same base (in %)."""
    return 100.0 * ((100.0 + option_pct) / (100.0 + ref_pct) - 1.0)


def compensate(base_cell, trigger, requirement="both", k=None, include_inadmissible=False,
               available=("PREPACKED_WEIGHTS", "WORKSPACE"), graph=None, base_us=None):
    """Rank compensations for the duty a trigger edit removes.

    The trigger is applied first (e.g. add_node(USO,mode=1)); each candidate is applied on top,
    or replaces the trigger when its proposal says so (the column-only rewire).  Candidates are
    filtered by duty, regime and clamp eligibility BEFORE pricing (candidate_compensations).
    The trigger alone ("keep") is ranked with the candidates, so a compensation worse than the
    trigger ranks below it; a refused keep (a gate refuses the trigger) is excluded like any
    refused candidate, and an empty ranked set is reported as infeasible (Codex 08:14).
    When the trigger enables USO, a candidate must keep USO enabled: an explicit SU 0 that makes
    the order uniform without the USO policy is not the same as enabling USO.  Gate refusals,
    the correctness requirement and contracts the caller does not offer (`available`) exclude a
    candidate; unpriced proposals are listed with a None price, never ranked.  Recovery is
    reported both as a ratio against the trigger and as a pp difference.
    """
    k = k or load_constants()
    tops = parse_edit(trigger)
    trig = predict(base_cell, tops, k, base_us=base_us, graph=graph)
    t_cell = trig.get("edited")
    trig_ok = requirement_ok(t_cell, requirement) if t_cell is not None else False
    trig_refused = list(trig.get("refusals") or [])
    trig_pd = trig.get("delta_pct")
    trig_err = (trig.get("error") or "no price") if trig_pd is None else None
    keep_why = ([] if trig_ok else ["fails requirement"]) + \
        ([f"refused by {trig_refused}"] if trig_refused and not include_inadmissible else []) + \
        ([f"unpriced: {trig_err}"] if trig_err else [])
    ranked = [{"edge": None, "edit": "keep (trigger only)", "pred_delta_vs_base_pct": trig_pd,
               "recovery_ratio_pct": None if trig_err else 0.0,
               "recovery_pp": None if trig_err else 0.0,
               "admissible": not trig_refused, "meets_requirement": trig_ok,
               "needs": [], "excluded": bool(keep_why), "exclusion": keep_why,
               "unpriced": bool(trig_err), "error": trig_err, "paths": trig.get("paths", [])}]
    lost, added = trigger_effect(base_cell, t_cell) if t_cell is not None else ([], [])
    cands, ineligible = (candidate_compensations(base_cell, tops, graph, requirement, t_cell,
                                                 with_reasons=True)
                         if t_cell is not None else ([], []))
    for e, edit, replaces in cands:
        ops = parse_edit(edit) if replaces else tops + parse_edit(edit)
        cell = dict(base_cell)
        needs = list((e.get("proposal") or {}).get("needs", []))
        cell["prepacked"] = "PREPACKED_WEIGHTS" in available
        p = predict(cell, ops, k, base_us=base_us, graph=graph)
        unpriced = bool((e.get("proposal") or {}).get("unpriced")) or p.get("delta_pct") is None
        err = p.get("error") if p.get("delta_pct") is None else None
        ok_req = requirement_ok(p["edited"], requirement) if "edited" in p else False
        if t_cell is not None and t_cell.get("uso") and not (p.get("edited") or {}).get("uso"):
            ok_req = False                       # the USO policy itself is the requirement
        admissible = bool(e.get("admissible", True)) and not p.get("refusals")
        missing = [n for n in needs if n not in available]
        why = ([] if admissible or include_inadmissible else
               [f"inadmissible{' (refused by ' + str(p['refusals']) + ')' if p.get('refusals') else ''}"]) + \
            ([] if ok_req or include_inadmissible else ["fails requirement"]) + \
            ([f"needs {'+'.join(missing)}"] if missing else []) + \
            ([f"unpriced: {err}" if err else "unpriced"] if unpriced else [])
        pd = None if unpriced else p["delta_pct"]
        rel = pd is not None and trig_pd is not None   # never a ratio against an undefined trigger
        row = {"edge": e["id"], "edit": edit, "pred_delta_vs_base_pct": pd,
               "recovery_ratio_pct": -ratio_pct(pd, trig_pd) if rel else None,
               "recovery_pp": trig_pd - pd if rel else None,
               "admissible": admissible, "meets_requirement": ok_req, "needs": needs,
               "missing_contracts": missing, "unpriced": unpriced, "error": err,
               "excluded": bool(why), "exclusion": why, "costs": e.get("cost"),
               "paths": p.get("paths", [])}
        ranked.append(row)
    keep = [r for r in ranked if not r["excluded"]]
    keep.sort(key=lambda r: r["pred_delta_vs_base_pct"])
    rest = [r for r in ranked if r["excluded"]]
    return {"trigger": trigger, "trigger_pred_pct": trig_pd, "trigger_error": trig_err,
            "trigger_meets_requirement": trig_ok, "trigger_refusals": trig_refused,
            "trigger_paths": trig.get("paths", []), "duties_lost": lost, "nodes_added": added,
            "requirement": requirement, "ranked": keep, "excluded": rest,
            "ineligible": [{"edge": eid, "edit": t, "reason": why} for eid, t, why in ineligible],
            "infeasible": not keep,
            "infeasible_reason": (None if keep else
                                  "no admissible option meets the requirement: " +
                                  "; ".join(f"{r['edit']}: {', '.join(r['exclusion'])}"
                                            for r in rest) if rest else
                                  "no admissible option meets the requirement")}


PATTERN_SCHEMA = "polymorphic-tensile/graph-v2-pattern/1"
_PLACEHOLDER = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)")


def load_patterns(pdir=PATTERN_DIR, schema=PATTERN_SCHEMA):
    """Patterns the lookup can price (schema graph-v2-pattern/1: trigger.edit and
    compensation.edit are edit-algebra strings).  Patterns written by other sessions in their
    own schemas (recovery-pattern/1, graph-recovery-pattern/1) are catalogue entries: a
    graph-core pattern that prices one names it in `derived_from`."""
    pats = []
    for p in sorted(glob.glob(os.path.join(pdir, "*.json"))):
        with open(p) as f:
            d = json.load(f)
        if schema and d.get("schema") != schema:
            continue
        d["_path"] = os.path.relpath(p, PT)
        pats.append(d)
    return pats


def _match_trigger(pat_ops, ops):
    """A pattern trigger matches an edit when the ops and their positional arguments agree and
    every keyword the pattern names has the same value; keywords it leaves out are wildcards
    (so add_node(StreamK) matches add_node(StreamK,WA=queue,grid=912,parts=1))."""
    if len(pat_ops) != len(ops):
        return False
    for (po, pa, pk), (o, a, kw) in zip(pat_ops, ops):
        if po != o or [str(x).lower() for x in pa] != [str(x).lower() for x in a]:
            return False
        if any(str(kw.get(kk)).lower() != str(vv).lower() for kk, vv in pk.items()):
            return False
    return True


def _pow2ceil(x):
    return 1 << max(0, int(x) - 1).bit_length()


def e1_start_count(cell):
    """E1g keep-start-count (pt/uso-col-parity de541ef3806, uso2-keep-start-count.json): under
    USO=2 the driver becomes the M tile, so the count of K starts moves from S_ship =
    min(SU_eff, tiles of the incumbent driver) to S_col = min(SU_eff, tiles0).  E1 sets
    StaggerU := ceil_pow2(S_ship) when S_ship >= 2 and ceil_pow2(S_ship) < S_col; else None
    (the over class only; the under class keeps the column word).  Reproduces the E1 launch
    words of all 10 in-process cells (check)."""
    su_eff = mechanism_state(cell)["SU_eff"]
    r = regime(cell)
    mp, nb = _host_int(cell, "mapping", 0), _host_int(cell, "batch", 1)   # exact (10:14)
    drv = {0: r["tiles0"], 1: r["tiles1"], 2: nb}.get(mp, r["tiles0"] * r["tiles1"] * nb)
    s_ship, s_col = min(su_eff, drv), min(su_eff, r["tiles0"])
    if s_ship >= 2 and _pow2ceil(s_ship) < s_col:
        return _pow2ceil(s_ship)
    return None


DERIVED = {"E1_SU": e1_start_count}


def _bind(text, cell):
    """Substitute $NAME placeholders: a derived rule (DERIVED) is ALWAYS computed from the cell's
    structure, never taken from cell metadata (Codex 09:05); any other name binds a cell field.
    An unbound placeholder, or a derived rule whose guard does not hold, fails closed."""
    def sub(m):
        name = m.group(1)
        if name in DERIVED:              # derived rules are never read from cell metadata
            v = DERIVED[name](cell)
            if v is None:
                raise ValueError(f"guard of ${name} does not hold on this cell")
            return str(v)
        v = cell.get(name)
        if _absent(v):
            raise ValueError(f"pattern placeholder ${name} is not bound by the cell")
        return str(v)
    return _PLACEHOLDER.sub(sub, text)


class MalformedField(ValueError):
    """A host integer field that is not an integer (bool, fraction, text)."""


def _absent(v):
    """THE missing-field test, shared by guards, integer reads and placeholders (Codex 10:35):
    None, or a string that is empty or only whitespace."""
    return v is None or (isinstance(v, str) and v.strip() == "")


def _host_int(cell, field, default=None):
    """A host integer field read exactly (codex-review-2 10:14, Codex 10:07): an int that is not a
    bool, or a decimal-integer string.  No `or 1` and no truncation: 0 stays 0, and 1.5, True or
    "x" is malformed, which fails the clause.  An absent field takes the documented host
    default when one is given; a handoff guard never reaches this for an absent field
    (check_guard reports it as unknown first)."""
    v = cell.get(field)
    if _absent(v):
        if default is None:
            raise MalformedField(f"{field} is absent")
        return default
    if isinstance(v, bool):
        raise MalformedField(f"{field}={v!r} is not an integer")
    if isinstance(v, int):
        return v
    if isinstance(v, str) and re.fullmatch(r"-?\d+", v.strip()):
        return int(v)
    raise MalformedField(f"{field}={v!r} is not an integer")


def check_predicates(preds, cell):
    """Machine-checkable applicability / handoff-guard predicates of a pattern on a cell.
    Returns the failed clauses (empty: holds).  Unknown keys fail closed; keys starting with
    'note' are documentation.  Integer fields are read exactly (`_host_int`): a malformed value
    fails its clause, and an absent one takes the host default named in the clause (batch 1,
    GSU 1, mapping 0, SU 0, shift 0, one summation index)."""
    fails = []
    r = regime(cell)
    for key, want in (preds or {}).items():
        if key.startswith("note"):
            continue
        try:
            fails += _check_one(key, want, cell, r)
        except MalformedField as ex:
            fails.append(f"{key}={want!r}: malformed cell field ({ex})")
    return fails


def _check_one(key, want, cell, r):
    """One predicate clause; raises MalformedField on a malformed integer field."""
    fails = []
    if key == "single_problem":
        if want and cell.get("grouped"):
            fails.append("grouped launch: single problems only (shared_node_rule)")
    elif key == "arch_in":
        if cell.get("arch") not in want:
            fails.append(f"arch {cell.get('arch')} not in {want}")
    elif key == "dtype_in":
        if dtype_of(cell) not in want:
            fails.append(f"dtype {dtype_of(cell)} not in {want}")
    elif key == "N_in":
        if _host_int(cell, "N") not in want:
            fails.append(f"N {cell['N']} not in {want}")
    elif key == "batch_eq":
        if _host_int(cell, "batch", 1) != want:
            fails.append(f"batch {cell.get('batch', 1)} != {want}")
    elif key == "GSU_eq":
        if _host_int(cell, "GSU", 1) != want:
            fails.append(f"GSU {cell.get('GSU', 1)} != {want}")
    elif key == "TPS_ne":
        if cell.get("TPS", "DP") == want:
            fails.append(f"TPS {want} (persistent / Stream-K launch)")
    elif key == "K_mod_DU_eq":
        kk, du = _host_int(cell, "K"), _host_int(cell, "DU")
        if du <= 0:
            raise MalformedField(f"DU={du} is not a positive depth")
        if kk % du != want:
            fails.append(f"K % DepthU = {kk % du} != {want}")
    elif key == "MT_eq":
        if [_host_int(cell, "MT0"), _host_int(cell, "MT1")] != list(want):
            fails.append(f"MT {cell['MT0']}x{cell['MT1']} != {want[0]}x{want[1]}")
    elif key == "MK_in":
        if [_host_int(cell, "M"), _host_int(cell, "K")] not in [list(x) for x in want]:
            fails.append(f"(M, K) = ({cell['M']}, {cell['K']}) not in the qualified pins")
    elif key == "tiles1_eq":
        if r["tiles1"] != want:
            fails.append(f"tiles1 {r['tiles1']} != {want}")
    elif key == "trans_eq":
        got = [cell.get("transA", "T"), cell.get("transB", "N")]
        if got != list(want):
            fails.append(f"layout {''.join(got)} != {''.join(want)}")
    elif key == "dtypeB_same":
        if want and cell.get("dtypeB") not in (None, "", dtype_of(cell)):
            fails.append(f"B type {cell.get('dtypeB')} differs from A")
    elif key == "DU_eq":
        if _host_int(cell, "DU", 0) != want:
            fails.append(f"DepthU {cell.get('DU')} != {want}")
    elif key == "WGM_eq":
        if str(cell.get("WGM", "")) != str(want):
            fails.append(f"WGM {cell.get('WGM')} != {want}")
    elif key == "mapping_in":
        if _host_int(cell, "mapping", 0) not in want:
            fails.append(f"incumbent StaggerUMapping {cell.get('mapping', 0)} not in {want}")
    elif key == "SU_eq":
        if _host_int(cell, "SU", 0) != want:
            fails.append(f"shipped StaggerU {cell.get('SU')} != {want}")
    elif key == "SU_gt":
        if _host_int(cell, "SU", 0) <= want:
            fails.append(f"shipped StaggerU {cell.get('SU')} <= {want}")
    elif key == "shift_eq":
        if _host_int(cell, "shift", 0) != want:
            fails.append(f"stride shift {cell.get('shift')} != {want}")
    elif key == "fusedA2A_ne":
        if want and cell.get("fusedA2A") not in (None, "", 0, False, "0"):
            fails.append("fused A2A launch")
    elif key == "persistent_ne":
        if want and (cell.get("persistent") not in (None, "", 0, False, "0") or
                     cell.get("TPS") == "SK"):
            fails.append("persistent launch")
    elif key == "sum_idx_eq":
        if _host_int(cell, "n_sum_idx", 1) != want:
            fails.append(f"{cell.get('n_sum_idx')} summation indices != {want}")
    else:
        fails.append(f"unknown predicate {key!r} (fail closed)")
    return fails


# the cell fields each guard clause reads; a guard clause on a field the cell does not state is
# UNKNOWN, never a pass (Codex 09:50: absent host fields are not dispatch proof)
GUARD_FIELDS = {"single_problem": ("grouped",), "arch_in": ("arch",), "dtype_in": ("dtype",),
                "N_in": ("N",), "batch_eq": ("batch",), "GSU_eq": ("GSU",), "TPS_ne": ("TPS",),
                "K_mod_DU_eq": ("K", "DU"), "MT_eq": ("MT0", "MT1"), "MK_in": ("M", "K"),
                "tiles1_eq": ("N", "MT1"), "trans_eq": ("transA", "transB"),
                "dtypeB_same": ("dtypeB",), "DU_eq": ("DU",), "WGM_eq": ("WGM",),
                "mapping_in": ("mapping",), "SU_eq": ("SU",), "SU_gt": ("SU",),
                "shift_eq": ("shift",), "fusedA2A_ne": ("fusedA2A",),
                "persistent_ne": ("persistent",), "sum_idx_eq": ("n_sum_idx",)}


def check_guard(preds, cell):
    """Three-valued handoff-guard check: (failed clauses, unknown clauses).  A clause whose
    fields the cell does not state is unknown; unknown keys fail closed."""
    fails, unknown = [], []
    for key, want in (preds or {}).items():
        if key.startswith("note"):
            continue
        flds = GUARD_FIELDS.get(key, ())
        missing = [f for f in flds if _absent(cell.get(f))]
        if key == "trans_eq" and any(not _absent(cell.get(f)) and cell.get(f) != w
                                     for f, w in zip(flds, want)):
            fails.append(f"layout {cell.get('transA', '?')}{cell.get('transB', '?')} != "
                         f"{''.join(want)}")        # a stated field already violates it
        elif key in GUARD_FIELDS and missing:
            unknown.append(f"{key}={want!r}: the cell does not state {', '.join(missing)}")
        else:
            fails += check_predicates({key: want}, cell)
    return fails, unknown


def final_action(cell):
    """What a launch would finally run: the effective packed word and feature state.  Two
    proposals with the same final action are ONE action (codex-review-2 08:25)."""
    st = mechanism_state(cell)
    return (st["SU_eff"] if (cell.get("SU") or 0) else 0, cell.get("shift"),
            int(cell.get("mapping", 0) or 0), cell.get("uso", 0) or 0,
            cell.get("layoutA", "natural"), cell.get("layoutB", "natural"),
            cell.get("GSU", 1) or 1, cell.get("GSUC", 0) or 0, cell.get("TPS", "DP"),
            cell.get("WA"), cell.get("WQS", 0) or 0, cell.get("kring", 0) or 0,
            cell.get("sk_grid"), cell.get("sk_parts"))


def _measured_support(pat, cell):
    """Same-problem measured pairs stored in the pattern (reported only, never ranked)."""
    key = "|".join(str(cell.get(f, "")) for f in ("arch", "M", "N", "K", "batch"))
    out = []
    for ev in pat.get("measured_recovery") or []:
        if not isinstance(ev, dict):
            continue
        for pr in ev.get("pairs", []):
            if pr.get("problem") == key:
                out.append(pr.get("compensation_mid"))
    return out


def _variants(comp, cell):
    """Compensation variants: `params` expand like a substitution edge's proposal."""
    text = _bind(comp["edit"], cell)
    params = comp.get("params") or {}
    if not params:
        return [text]
    (name, values), = params.items()
    return [text.replace("{" + name + "}", str(v)) for v in values]


def pattern_lookup(base_cell, trigger, requirement="both", k=None, exclude=(),
                   available=("PREPACKED_WEIGHTS", "WORKSPACE"), graph=None, base_us=None,
                   threshold_pp=0.0, pdir=PATTERN_DIR):
    """Match recovery patterns whose trigger matches this trigger; re-predict each on this cell.

    The stored measured recovery is reported but never used for the ranking: the ranking is
    the graph's own prediction on the cell (so a held-out pattern can still be PROPOSED).
    A parameterized compensation is expanded and its best predicted variant stands for the
    pattern.  A pattern is proposed only if its applicability predicates hold on the cell, its
    compensation meets the requirement, passes the gates, needs only offered contracts, is
    priced and admissible, and beats keeping the trigger by more than `threshold_pp` (a
    decision threshold fixed before any test).  Three things are reported separately
    (codex-review-2 08:25): the STRUCTURAL proposal (the graph's price), whether the cell
    matches the SHAPE clauses of a handoff guard intersected with the pattern's applicability
    (`handoff_guard_shape_match`: a partial shape match, NOT a claim that the host patch fires;
    host-identity clauses the cell cannot carry, such as the solution UID, beta, bias, leading
    dimensions and explicit overrides, are listed in `handoff_guard_unverified`; Codex 09:05,
    codex-review-2 09:09), and same-problem MEASURED support.  Proposals with the same final action (final_action) are one action: the later
    ones carry `same_final_action_as` and are not proposable on their own.
    """
    k = k or load_constants()
    tops = parse_edit(trigger)
    trig = predict(base_cell, tops, k, base_us=base_us, graph=graph)
    trig_pd = trig.get("delta_pct")
    trig_err = (trig.get("error") or "no price") if trig_pd is None else None
    out = []
    for pat in load_patterns(pdir):
        if pat["id"] in exclude or pat.get("kind") == "correctness" or \
                pat["trigger"].get("edit") is None:
            continue                     # correctness fixes are catalogued, never priced
        if not _match_trigger(parse_edit(pat["trigger"]["edit"]), tops):
            continue
        reqs = pat.get("requirement", ["both"])
        if requirement not in reqs and "any" not in reqs:
            continue
        needs = pat.get("needs", [])
        unpriced = bool(pat.get("unpriced"))
        not_applicable = check_predicates(pat.get("applicability"), base_cell)
        guard = pat.get("handoff_guard")
        guard_fails = guard_unknown = None
        if guard:                        # shape clauses AND the pattern's own applicability
            guard_fails, guard_unknown = check_guard(guard.get("predicates"), base_cell)
            guard_fails += [f"not applicable: {x}" for x in not_applicable]
        handoff_fa = None
        if guard and not guard_fails:
            gedit = guard.get("edit") or (pat["compensation"]["edit"]
                                          if not pat["compensation"].get("params") else None)
            if gedit:
                try:
                    gops = parse_edit(_bind(gedit, base_cell))
                    gops = gops if pat["compensation"].get("replaces_trigger") else tops + gops
                    handoff_fa = list(final_action(apply_edit(base_cell, gops, graph)[0]))
                except ValueError as ex:
                    guard_fails = [f"handoff action not defined here: {ex}"]
        common = {"pattern": pat["id"], "needs": needs, "costs": pat.get("costs"),
                  "not_applicable": not_applicable,
                  "handoff_guard_shape_match": (None if guard is None else False if guard_fails
                                                else "unknown" if guard_unknown else True),
                  "handoff_guard_fails": guard_fails,
                  "handoff_guard_unknown": guard_unknown,
                  "handoff_guard_unverified": (guard or {}).get("unverified", []),
                  "handoff_final_action": handoff_fa, "handoff_same_final_action_as": None,
                  "measured_support": _measured_support(pat, base_cell),
                  "measured": pat.get("measured_recovery"), "path": pat["_path"],
                  "trigger_error": trig_err}
        cell = dict(base_cell)
        cell["prepacked"] = "PREPACKED_WEIGHTS" in available
        best = None
        try:
            variants = _variants(pat["compensation"], base_cell)
        except ValueError as ex:
            out.append({**common, "compensation": pat["compensation"]["edit"],
                        "pred_delta_vs_base_pct": None, "pred_recovery_ratio_pct": None,
                        "pred_recovery_pp": None, "proposable": False,
                        "meets_requirement": False, "refusals": [str(ex)], "unpriced": True,
                        "final_action": None, "same_final_action_as": None})
            continue
        for comp in variants:
            ops = parse_edit(comp) if pat["compensation"].get("replaces_trigger") else \
                tops + parse_edit(comp)
            try:
                p = predict(cell, ops, k, base_us=base_us, graph=graph)
            except ValueError as ex:     # candidate-local: record it, keep the other patterns
                p = {"delta_pct": None, "refusals": [f"{comp}: {ex}"]}   # (codex-review-2 09:23)
            pd = p.get("delta_pct")
            req_ok = requirement_ok(p["edited"], requirement) if "edited" in p else False
            ok = (pd is not None and req_ok and not p["refusals"] and not unpriced
                  and all(n in available for n in needs) and pat.get("admissible", True)
                  and not not_applicable)
            key = (not ok, pd if pd is not None else 1e9)
            if best is None or key < best[0]:
                best = (key, comp, p, pd, req_ok, ok)
        _, comp, p, pd, req_ok, ok = best
        priced = pd is not None and not unpriced
        rel = priced and trig_pd is not None     # an undefined trigger has no recovery
        out.append({**common, "compensation": comp,
                    "pred_delta_vs_base_pct": pd,
                    "pred_recovery_ratio_pct": -ratio_pct(pd, trig_pd) if rel else None,
                    "pred_recovery_pp": trig_pd - pd if rel else None,
                    "proposable": bool(ok and rel and pd < trig_pd - threshold_pp),
                    "meets_requirement": req_ok, "refusals": p.get("refusals"),
                    "unpriced": unpriced,
                    "final_action": (list(final_action(p["edited"])) if "edited" in p
                                     else None),
                    "same_final_action_as": None})
    out.sort(key=lambda r: (not r["proposable"], r["pred_delta_vs_base_pct"]
                            if r["pred_delta_vs_base_pct"] is not None else 1e9, r["pattern"]))
    seen, seen_h = {}, {}
    for r in out:
        fa = tuple(r["final_action"]) if r["final_action"] else None
        if fa is not None:
            if fa in seen:
                r["same_final_action_as"] = seen[fa]
                r["proposable"] = False  # one action, counted once (under the first pattern)
            else:
                seen[fa] = r["pattern"]
        ha = tuple(r["handoff_final_action"]) if r["handoff_final_action"] else None
        if ha is not None:               # two host patches writing the same word: one action
            if ha in seen_h:
                r["handoff_same_final_action_as"] = seen_h[ha]
            else:
                seen_h[ha] = r["pattern"]
    return out


def _norm(s):
    return re.sub(r"\s+", "", s or "").lower()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def parse_cell(text):
    if text.strip().startswith("{"):
        return json.loads(text)
    cell = {}
    for tok in text.split():
        k, v = tok.split("=", 1)
        cell[k] = _coerce(v)
    cell.setdefault("arch", "gfx1201")
    cell.setdefault("batch", 1)
    return cell


def cmd_build(a):
    doc = build_graph(a.out)
    print(f"wrote {os.path.relpath(a.out, PT)}: {len(doc['nodes'])} v2 nodes, "
          f"{len(doc['edges'])} v2 edges; counts {doc['counts']}; folded {doc['folded']}")
    return 0


def cmd_show(a):
    g = Graph()
    n = g.nodes.get(a.node)
    if not n:
        print(f"no node {a.node}")
        return 1
    print(json.dumps(n, indent=1)[:3000])
    for e in g.edges_of(a.node):
        if e.get("v1"):
            continue
        print(f"  {e['kind']:>13}  {e['src']} -> {e['dst']}  {e.get('id', '')}")
    v1n = sum(1 for e in g.edges_of(a.node) if e.get("v1"))
    print(f"  (+{v1n} v1 edges)")
    return 0


def cmd_closure(a):
    cell = parse_cell(a.cell)
    edited, trace, refusals = apply_edit(cell, parse_edit(a.edit))
    for t in trace:
        print("  ", t[0], t[1])
    diff = {k: (cell.get(k), edited.get(k)) for k in set(cell) | set(edited)
            if cell.get(k) != edited.get(k)}
    print("changed:", diff)
    print("refused by:", refusals or "none")
    print("correctness:", correctness(edited))
    g = Graph()
    touched = g.reach([{"SU": "StaggerU", "mapping": "StaggerUMapping", "GSU": "GlobalSplitU",
                        "GSUC": "GlobalSplitUCoalesced", "shift": "strideShift",
                        "TPS": "StreamK"}.get(x, x) for x in diff])
    print(f"structural impact radius (v1+v2 constraint/derivation/clamp): {len(touched)} nodes")
    return 0


def cmd_predict(a):
    k = load_constants(a.constants)
    cell = parse_cell(a.cell)
    p = predict(cell, parse_edit(a.edit), k, base_us=a.base_us)
    print(f"predicted delta {p['delta_pct']:+.2f}%   refusals {p.get('refusals') or 'none'}")
    for path, d in p["paths"]:
        print(f"  {100 * math.expm1(d):+7.2f}%  {path}")
    if "state_base" in p:
        print("  state base:", p["state_base"])
        print("  state edit:", p["state_edit"])
        print("  correctness:", p["correctness"])
    return 0


def cmd_compensate(a):
    k = load_constants(a.constants)
    cell = parse_cell(a.cell)
    avail = ("WORKSPACE",) if a.no_prepack else ("PREPACKED_WEIGHTS", "WORKSPACE")
    res = compensate(cell, a.trigger, a.requirement, k, a.all, available=avail)
    tp = res["trigger_pred_pct"]
    print(f"trigger {a.trigger}: predicted "
          f"{'UNPRICED (' + res['trigger_error'] + ')' if tp is None else f'{tp:+.2f}%'} vs base; "
          f"requirement {a.requirement}; lost {res['duties_lost']} added {res['nodes_added']}"
          + (f"; refused by {res['trigger_refusals']}" if res["trigger_refusals"] else ""))
    for i, r in enumerate(res["ranked"], 1):
        vt = ("n/a" if r["recovery_ratio_pct"] is None else f"{-r['recovery_ratio_pct']:+7.2f}%")
        print(f"  #{i} {r['edit']:<48} pred {r['pred_delta_vs_base_pct']:+7.2f}% vs base, "
              f"vs trigger {vt}  [{r['edge']}]")
    if res["infeasible"]:
        print(f"  INFEASIBLE: {res['infeasible_reason']}")
    for r in res["excluded"]:
        print(f"  -- {r['edit']:<48} excluded ({', '.join(r['exclusion'])})")
    for r in res["ineligible"]:
        print(f"  .. {r['edit']:<48} not a candidate: {r['reason']}")
    return 0


def cmd_patterns(a):
    k = load_constants(a.constants)
    cell = parse_cell(a.cell)
    for r in pattern_lookup(cell, a.trigger, a.requirement, k):
        pd = r["pred_delta_vs_base_pct"]
        rec = r["pred_recovery_ratio_pct"]
        print(f"  {'PROPOSE' if r['proposable'] else 'no     '} {r['pattern']:<36} "
              f"{r['compensation']:<44} pred {pd if pd is None else round(pd, 2)}% vs base, "
              f"recovery {rec if rec is None else round(rec, 2)}% vs trigger; "
              f"req_ok={r['meets_requirement']} needs={r['needs']} measured={r['measured']}")
    return 0


def cmd_check(a):
    ok = True

    def rep(name, got, want):
        nonlocal ok
        good = got == want
        ok &= good
        print(f"  [{'ok' if good else 'FAIL'}] {name}: got {got}, want {want}")

    # device clamp, KernelWriterAssembly.py:8508-8521: K=4096, DU=64 -> 64 iters; SU32 shift1 ok
    rep("effective_su(32,1,4096,64)", effective_su(32, 1, 4096, 64), 32)
    rep("effective_su(32,2,3584,64)", effective_su(32, 2, 3584, 64), 8)
    rep("stride_shift(256, 64, 2)", stride_shift(256, 64, 2), 1)
    cell = parse_cell("arch=gfx1201 dtype=f16 M=4096 N=128 K=4096 MT0=64 MT1=64 DU=64 SU=32 "
                      "shift=1 mapping=0")
    e, tr, rf = apply_edit(cell, parse_edit("add_node(USO,mode=1)"))
    rep("USO1 closure SU/mapping/shift", (e["SU"], e["mapping"], e["shift"]), (0, 0, 0))
    e2, _, _ = apply_edit(dict(cell, mapping=1), parse_edit("add_node(USO,mode=2)"))
    rep("USO2 closure keeps SU, mapping->0", (e2["SU"], e2["mapping"], e2["shift"]), (32, 0, 1))
    rep("axis: map1 2 tiles breaks COL", correctness(dict(cell, mapping=1))["COL_UNIFORM"], False)
    rep("axis: map0 breaks ROW", correctness(cell)["ROW_UNIFORM"], False)
    e3, _, rf3 = apply_edit(dict(cell, GSU=4, GA=0), parse_edit("add_node(USO,mode=1)"))
    rep("USO gate refuses atomic GSU>1", rf3, ["gate:USO->GATE_ATOMIC_GSU"])
    st = mechanism_state(cell, load_constants())
    rep("S on llama q128 (map0, 64 tiles)", st["S"], 32)
    st1 = mechanism_state(dict(cell, mapping=1), load_constants())
    rep("S on map1 with 2 free1 tiles", st1["S"], 2)
    rep("R(K=3584 f16) with P=4096", mechanism_state(dict(cell, K=3584), load_constants())["R"], 4)
    # GSUC=0 interleaves splits by DepthU (Components/GSU.py:436-457): 0,128,256,384 B -> 2
    # granules; GSUC=1 starts contiguous chunks at 56*j iterations -> 4 granules.
    rep("option B g=4 GSUC0 phases (K=14336)",
        split_phases(14336, 64, 4, 0, 2, 4096, 256, 16), 2)
    rep("option B g=4 GSUC1 phases (K=14336)",
        split_phases(14336, 64, 4, 1, 2, 4096, 256, 16), 4)
    cs = correctness(dict(cell, SU=0, GSU=4, GSUC=0, GA=2))
    rep("summation driver breaks neither", (cs["ROW_UNIFORM"], cs["COL_UNIFORM"]), (True, True))
    # the algebra follows the SUPPLIED graph: drop the USO1->StaggerU clamp and SU survives
    g = json.load(open(V2_PATH)) if os.path.exists(V2_PATH) else {"edges": V2_EDGES}
    g_cut = dict(g, edges=[x for x in g["edges"] if x.get("id") != "clamp:USO1->StaggerU"])
    ecut, _, _ = apply_edit(cell, parse_edit("add_node(USO,mode=1)"), g_cut)
    rep("removed clamp edge: SU kept", ecut["SU"], 32)
    ews, _, _ = apply_edit(dict(cell, TPS="DP", GSU=7), parse_edit("add_node(WorkQueueStealing)"))
    rep("stealing forces StreamK + clamp, keeps incumbent GSU",
        (ews["TPS"], ews["GSU"], ews["GSU_inc"], ews["WQS"]), ("SK", 1, 7, 1))
    try:
        requirement_ok(cell, "colum")
        rep("unknown requirement fails closed", "accepted", "ValueError")
    except ValueError:
        rep("unknown requirement fails closed", "ValueError", "ValueError")
    cres = compensate(dict(cell, base_us=245.0), "add_node(USO,mode=1)", "both",
                      available=("WORKSPACE",))
    rep("keep (trigger) is ranked; strip/panel need PREPACKED_WEIGHTS",
        (any(r["edit"].startswith("keep") for r in cres["ranked"]),
         sorted({tuple(r.get("missing_contracts", [])) for r in cres["excluded"]})),
        (True, [(), ("PREPACKED_WEIGHTS",)]))
    # edits compose on the requested layer (Codex closure probe 07:31)
    u1, _, _ = apply_edit(cell, parse_edit("add_node(USO,mode=1)"))
    u12, _, _ = apply_edit(u1, parse_edit("add_node(USO,mode=2)"))
    rep("USO1 then USO2 == USO2 (SU, shift, mapping)", (u12["SU"], u12["shift"], u12["mapping"]),
        (e2["SU"], e2["shift"], 0))
    u10, _, _ = apply_edit(u1, parse_edit("remove_node(USO)"))
    rep("remove USO restores clamped fields", (u10["SU"], u10["shift"], u10["mapping"]), (32, 1, 0))
    sk1, _, _ = apply_edit(dict(cell, GSU=7), parse_edit("add_node(StreamK)"))
    sk0, _, _ = apply_edit(sk1, parse_edit("remove_node(StreamK)"))
    rep("remove StreamK restores incumbent GSU", (sk0["TPS"], sk0["GSU"]), ("DP", 7))
    so, _, _ = apply_edit(dict(cell, SU_eff_override=32), parse_edit("set(StaggerU=2)"))
    rep("set(StaggerU=2) drops the host-observed override", mechanism_state(so)["SU_eff"], 2)
    for bad in ("add_node(USO,mode=9)", "add_node(USO,mode=1);add_node(USO,mode=2)",
                "rewire_edge(StaggerUMapping,wg7)", "set(Foo=1)", "remove_node(Foo)",
                "add_node(Bar)"):
        try:
            apply_edit(cell, parse_edit(bad))
            rep(f"fails closed: {bad}", "priced", "ValueError")
        except ValueError:
            rep(f"fails closed: {bad}", "ValueError", "ValueError")
    # codex-review-2 07:53: duplicate/unknown arguments, invalid values, contradictions
    for bad in ("add_node(USO,mode=1,mode=2)", "add_node(USO,mdoe=2)", "set(StaggerU=3)",
                "add_node(WorkQueueStealing);add_node(StreamK,WA=static)",
                "add_node(StreamK,WA=static);add_node(WorkQueueStealing)",
                "remove_node(USO,mode=1)", "set(StaggerU=8,SU=4)"):
        try:
            apply_edit(cell, parse_edit(bad))
            rep(f"fails closed: {bad}", "priced", "ValueError")
        except ValueError:
            rep(f"fails closed: {bad}", "ValueError", "ValueError")
    wq1, _, _ = apply_edit(cell, parse_edit("add_node(WorkQueueStealing);add_node(StreamK)"))
    wq2, _, _ = apply_edit(cell, parse_edit("add_node(StreamK);add_node(WorkQueueStealing)"))
    rep("stealing implies the queue in either order", (wq1["WA"], wq2["WA"]), ("queue", "queue"))
    ov = dict(cell, SU_eff_override=16)
    rep("override holds at its geometry, lapses on DepthU/GSU, returns when restored",
        (mechanism_state(apply_edit(ov, [])[0])["SU_eff"],
         mechanism_state(apply_edit(ov, parse_edit("set(DepthU=256)"))[0])["SU_eff"],
         mechanism_state(apply_edit(ov, parse_edit("set(GlobalSplitU=4)"))[0])["SU_eff"],
         mechanism_state(apply_edit(apply_edit(ov, parse_edit("set(DepthU=256)"))[0],
                                    parse_edit("set(DepthU=64)"))[0])["SU_eff"]),
        (16, 8, 8, 16))
    # codex-review-2 08:13: split starts advance by GSU x DepthU per stagger step when GSUC=0
    sp = parse_cell("arch=gfx1201 dtype=f16 M=512 N=128 K=4096 MT0=64 MT1=128 DU=64 SU=32 "
                    "shift=1 mapping=0 GSU=4 GSUC=0 GA=2")
    s0, s1 = mechanism_state(sp), mechanism_state(dict(sp, GSUC=1))
    rep("GSU4 split stride: distinct starts / channel classes, GSUC0 and GSUC1",
        (s0["S"], s0["S_classes"], s1["S"], s1["S_classes"]), (32, 8, 32, 16))
    rep("GSU window: 224 M tiles, 64 resident WGs hold split 0 only",
        sorted({z for _, _, z in resident_pairs(224, 1, 4, 8, 64)}), [0])
    global CONCURRENCY
    mode = CONCURRENCY
    n_w = mechanism_state(g128x := parse_cell("arch=gfx1201 dtype=f16 M=28672 N=512 K=8192 "
                                              "MT0=128 MT1=256 DU=32 SU=32 shift=2 mapping=0 "
                                              "WGM=8"))["n_resident"]
    CONCURRENCY = "rectangle"
    n_r = mechanism_state(g128x)["n_resident"]
    CONCURRENCY = mode
    rep("memo key carries the concurrency mode (window vs rectangle)", n_w != n_r, True)
    # the same M tile drives PanelPitchA pad and map0 stagger: phases add per tile (07:31 probe)
    g128 = parse_cell("arch=gfx1201 dtype=f16 M=14336 N=128 K=4096 MT0=64 MT1=128 DU=64 SU=32 "
                      "shift=1 mapping=0")
    pp = dict(g128, layoutA="PanelPitchA", panel_pitch=256)
    rep("joint phases: stagger alone / panel alone / both (D_g of A)",
        (mechanism_state(g128)["D_g"], mechanism_state(dict(pp, SU=0))["D_g"],
         mechanism_state(pp)["D_g"]), (16, 16, 8))
    m3 = parse_cell("arch=gfx1201 dtype=f16 M=1024 N=256 K=4096 MT0=64 MT1=64 DU=64 SU=16 "
                    "shift=0 mapping=3")
    rep("mapping 3, tiles0 % SU_eff == 0 keeps COL; tiles0=8 breaks it",
        (correctness(m3)["COL_UNIFORM"], correctness(dict(m3, M=512))["COL_UNIFORM"]),
        (True, False))
    # Codex 08:14: contradictory final assignments and out-of-range op arguments fail closed
    bad = 0
    for text in ("add_node(USO,mod=2)", "add_node(StreamK,grid=-1)", "add_node(StreamK,parts=0)",
                 "set(SU=4);set(SU=8)", "add_node(WorkQueueStealing);add_node(StreamK,WA=static)",
                 "add_node(StreamK);remove_node(StreamK)", "add_node(StripA);add_node(PanelPitchA)",
                 "add_node(SummationSplit,g=4);set(GSU=8)", "add_node(SummationSplit,g=4,GSU=8)"):
        try:
            apply_edit(cell, parse_edit(text))
        except ValueError:
            bad += 1
    rep("fails closed on 9 contradictory / out-of-range edits", bad, 9)
    kk = load_constants()
    gw = parse_cell("arch=gfx1201 dtype=f16 M=28672 N=128 K=8192 MT0=128 MT1=256 DU=32 SU=32 "
                    "shift=2 mapping=0 WGM=8")
    hw = compensate(dict(gw, handwritten=True), "add_node(USO,mode=1)", "both", kk,
                    available=("WORKSPACE",))
    rep("refused keep is excluded; nothing admissible -> infeasible (handwritten USO1)",
        (hw["infeasible"], len(hw["ranked"]), json.dumps(hw, allow_nan=False) is not None),
        (True, 0, True))
    at = compensate(dict(gw, GSU=4, GA=0), "add_node(USO,mode=1)", "both", kk)
    rep("atomic GSU4: refused keep excluded, best is a workspace split (GA=2)",
        (at["ranked"][0]["edit"].startswith("add_node(SummationSplit"),
         any(r["edit"].startswith("keep") for r in at["ranked"])), (True, False))
    sk = compensate(parse_cell("arch=gfx942 dtype=f16 M=2 N=512 K=25600 MT0=16 MT1=16 DU=256"),
                    "add_node(StreamK)", "none", kk)
    rep("Stream-K trigger: only the queue/stealing templates are candidates",
        sorted(r["edit"] for r in sk["ranked"] + sk["excluded"]),
        ["add_node(StreamK,WA=queue)", "add_node(WorkQueueStealing)", "keep (trigger only)"])
    sksplit = candidate_compensations(dict(gw, TPS="SK", WA="static"),
                                      parse_edit("remove_node(StaggerU)"), with_reasons=True)[1]
    whys = [why for eid, _, why in sksplit if eid == "sub:SummationSplit~StaggerU"]
    rep("split under Stream-K is not eligible (StreamK clamp overwrites GSU)",
        (len(whys), all("clamp:StreamK->GlobalSplitU" in w for w in whys)), (4, True))
    u2 = compensate(dict(gw, N=512), "add_node(USO,mode=2)", "col", kk, available=())
    gfull = json.load(open(V2_PATH)) if os.path.exists(V2_PATH) else {"edges": V2_EDGES}
    nop = dict(gfull, edges=[x for x in gfull["edges"] if (x.get("type") or x.get("kind")) != "perf"])
    nocamp = dict(gfull, edges=[x for x in gfull["edges"] if x["id"] != "perf:CHANNEL_CAMPING->TIME"])
    u1 = parse_edit("add_node(USO,mode=1)")
    rep("term-level cut: full graph == compiled; no perf edges -> 0; camping edge cut",
        (abs(predict(gw, u1, kk, graph=gfull)["delta_pct"] - predict(gw, u1, kk)["delta_pct"]) < 1e-9,
         predict(gw, u1, kk, graph=nop)["delta_pct"],
         predict(gw, u1, kk, graph=nocamp)["cut_terms"]), (True, 0.0, ["CHANNEL_CAMPING"]))
    g70 = parse_cell("arch=gfx1201 dtype=f16 M=28672 N=512 K=8192 MT0=128 MT1=256 DU=32 "
                     "SU=32 shift=2 mapping=1 WGM=8")
    pl = {r["pattern"]: r for r in pattern_lookup(g70, "add_node(USO,mode=2)", "col", kk,
                                                   available=())}
    e1 = pl.get("graph-core-uso2-keep-start-count", {})
    rep("E1g start count on 70b gate512 (S_ship 2 < S_col 32) and the two handoff words are "
        "one action", (e1_start_count(g70), e1.get("handoff_same_final_action_as")),
        (2, "graph-core-col-band-cap"))
    neg = []
    for kw in ({"grouped": True}, {"transA": "N"}, {"DU": 64}, {"WGM": 4}, {"dtypeB": "bf16"}):
        r = {x["pattern"]: x for x in pattern_lookup(dict(g70, **kw), "add_node(USO,mode=2)",
                                                      "col", kk, available=())}
        neg.append(r["graph-core-col-band-cap"]["handoff_guard_shape_match"])
    rep("band-cap guard: grouped / NN / DU64 / WGM4 / mixed B are not shape matches", neg,
        [False] * 5)
    e1x = {x["pattern"]: x for x in pattern_lookup(dict(g70, mapping=0, E1_SU=2),
                                                    "add_node(USO,mode=2)", "col", kk,
                                                    available=())}["graph-core-uso2-keep-start-count"]
    e1b = {x["pattern"]: x for x in pattern_lookup(dict(g70, batch=2), "add_node(USO,mode=2)",
                                                    "col", kk, available=())}["graph-core-uso2-keep-start-count"]
    rep("derived $E1_SU ignores cell metadata (mapping 0: guard fails); batch 2 not applicable",
        (e1x["compensation"], bool(e1b["not_applicable"])), ("set(StaggerU=$E1_SU)", True))
    rep("E1g guard fails closed on the under class (tiles0 8 < tiles1 16)",
        e1_start_count(dict(g70, M=1024, N=2048, MT0=128, MT1=128)), None)
    rep("USO2 trigger: the column rewire is not repeated as its own compensation",
        any(r["edit"] == "add_node(USO,mode=2)" for r in u2["ranked"] + u2["excluded"]), False)
    # Codex 09:50: three-valued guards; explicit E1g negatives fail, unstated host fields are
    # unknown, and only a fully stated cell is a shape match
    full = dict(g70, grouped=False, GSU=1, TPS="DP", fusedA2A=0, persistent=0, n_sum_idx=1)
    e1g = []
    for kw in ({}, {"fusedA2A": 1}, {"persistent": 1}, {"n_sum_idx": 2}, {"mapping": 0}):
        r = {x["pattern"]: x for x in pattern_lookup(dict(full, **kw), "add_node(USO,mode=2)",
                                                      "col", kk, available=())}
        e1g.append(r["graph-core-uso2-keep-start-count"]["handoff_guard_shape_match"])
    r = {x["pattern"]: x for x in pattern_lookup(g70, "add_node(USO,mode=2)", "col", kk,
                                                  available=())}
    e1g.append(r["graph-core-uso2-keep-start-count"]["handoff_guard_shape_match"])
    rep("E1g guard: stated cell matches; fused A2A / persistent / two sum indices / mapping 0 "
        "fail; unstated host fields are unknown", e1g, [True, False, False, False, False,
                                                        "unknown"])
    # codex-review-2 09:16: atomic / unresolved accumulation earns no uniformity axis
    accs = []
    for kw in ({"GSU": 4, "GA": 0}, {"GSU": 4}, {"GSU": -1, "GA": 0}, {"GSU": 4, "GA": 9},
               {"GSU": 4, "GA": 2}):
        ce = apply_edit(dict(gw, **kw), parse_edit("remove_node(StaggerU)"))[0]
        cr = correctness(ce)
        ref = apply_edit(dict(gw, **kw), parse_edit("add_node(USO,mode=1)"))[2]
        accs.append((cr["ACCUMULATION"], cr["ROW_UNIFORM"] or cr["COL_UNIFORM"], bool(ref)))
    rep("atomic / missing GA / auto resolved to one / unknown GA / deterministic split",
        accs, [("atomic", False, True), ("unresolved", False, True), ("single", True, False),
               ("unresolved", False, True), ("deterministic", True, False)])
    # codex-review-2 09:18-09:23: Stream-K transitions from a Stream-K base
    skc = parse_cell("arch=gfx942 dtype=f16 M=2 N=512 K=25600 MT0=16 MT1=16 DU=256")
    qe, se = ("add_node(StreamK,WA=queue,grid=304,parts=2)",
              "add_node(StreamK,WA=queue,grid=304,parts=2);add_node(WorkQueueStealing)")
    qcell = predict(skc, parse_edit(qe), kk)["edited"]
    ident = []
    for cutid in ("perf:BW_SATURATION->TIME", "perf:KERNEL_FIXED_LATENCY->TIME"):
        gc_ = dict(gfull, edges=[e for e in gfull["edges"] if e["id"] != cutid])
        dq = predict(skc, parse_edit(qe), kk, graph=gc_)["delta_pct"]
        ds = predict(skc, parse_edit(se), kk, graph=gc_)["delta_pct"]
        dd = predict(qcell, parse_edit("add_node(WorkQueueStealing)"), kk, graph=gc_)["delta_pct"]
        ident.append(abs(dd - ratio_pct(ds, dq)) < 1e-9)
    rep("S/Q under a term cut equals the composition of S/A and Q/A (same mask)", ident,
        [True, True])
    scell = predict(skc, parse_edit(se), kk)["edited"]
    da = predict(qcell, parse_edit("add_node(WorkQueueStealing)"), kk)["delta_pct"]
    dr = predict(scell, parse_edit("remove_node(WorkQueueStealing)"), kk)["delta_pct"]
    rk = predict(qcell, parse_edit("remove_node(StreamK)"), kk)
    rka = predict(qcell, parse_edit("remove_node(StreamK)"), kk, base_us=100.0)
    dqa = predict(skc, parse_edit(qe), kk)["delta_pct"]
    rep("reverse edits: stealing removal inverts its addition; StreamK removal clears WA and "
        "inverts Q/A (anchored: refused, not 0)",
        (abs((1 + da / 100) * (1 + dr / 100) - 1) < 1e-12, rk["edited"].get("WA"),
         abs((1 + dqa / 100) * (1 + rk["delta_pct"] / 100) - 1) < 1e-12, rka["delta_pct"]),
        (True, None, True, None))
    stc = predict(skc, parse_edit("add_node(StreamK,WA=static)"), kk)
    sdf = predict(skc, parse_edit("add_node(StreamK,WA=queue);add_node(WorkQueueStealing)"), kk)
    fw = predict(stc["edited"], parse_edit("add_node(WorkQueueStealing)"), kk)
    rep("stealing on a static Stream-K base prices the WA transition (direct == implied)",
        abs(fw["delta_pct"] - ratio_pct(sdf["delta_pct"], stc["delta_pct"])) < 1e-9, True)
    gnoreq = dict(gfull, edges=[e for e in gfull["edges"]
                                if e["id"] != "req:WorkQueueStealing->StreamK"])
    live = []
    for b in (skc, stc["edited"], qcell):
        try:
            live.append(apply_edit(b, parse_edit("add_node(WorkQueueStealing)"), gnoreq)[0]["WQS"])
        except ValueError:
            live.append("refused")
    rep("requires edge is live: cut -> stealing refused on DP and static, kept on queue", live,
        ["refused", "refused", 1])
    pl = pattern_lookup(skc, "add_node(StreamK,WA=static)", "none", kk)
    rep("an incompatible wildcard candidate is recorded, not fatal, under an explicit static "
        "trigger", [(x["pattern"], x["proposable"], bool(x["refusals"])) for x in pl
                    if x["pattern"] == "graph-core-streamk-ws"],
        [("graph-core-streamk-ws", False, True)])
    # codex-review-2 09:53: an anchored Stream-K transition is refused by predict; compensate
    # and the pattern lookup must carry that refusal, never rank keep at None or form ratios
    ur = compensate(dict(qcell), "remove_node(StreamK)", "none", kk, base_us=100.0)
    upl = pattern_lookup(dict(qcell), "remove_node(StreamK)", "none", kk, base_us=100.0)
    rep("unpriced trigger: keep excluded with the reason, no ratio against it",
        (ur["trigger_pred_pct"], bool(ur["trigger_error"]),
         [r["edit"] for r in ur["ranked"]].count("keep (trigger only)"),
         any("unpriced: " in w for r in ur["excluded"] for w in r["exclusion"]),
         all(r["recovery_ratio_pct"] is None for r in ur["ranked"] + ur["excluded"]),
         all(x["pred_recovery_ratio_pct"] is None and not x["proposable"] for x in upl)),
        (None, True, 0, True, True, True))
    # codex-review-2 10:14, Codex 10:07: integer guard fields are read exactly
    e1p = {"single_problem": True, "batch_eq": 1, "GSU_eq": 1, "sum_idx_eq": 1}
    full = dict(gw, grouped=False, batch=1, GSU=1, n_sum_idx=1)
    got = []
    for bad in ({}, {"n_sum_idx": 0}, {"n_sum_idx": 1.5}, {"batch": 0}, {"GSU": 0},
                {"batch": True}, {"GSU": "1"}, {"n_sum_idx": " "}, {"GSU": " "}):
        f, u = check_guard(e1p, dict(full, **bad))
        got.append("pass" if not f and not u else "fail" if f else "unknown")
    f, u = check_guard({"persistent_ne": True}, dict(full, persistent=1))
    got.append("fail" if f else "pass")
    rep("integer guard fields are exact: 0, 1.5 and True fail; '1' is an integer string; a "
        "blank field is unknown, never defaulted; persistent fails the band guard", got,
        ["pass", "fail", "fail", "fail", "fail", "fail", "pass", "unknown", "unknown", "fail"])
    # graph-mag: an explicit resident window; absent = the cu x occupancy proxy, unchanged
    rw = parse_cell("arch=gfx1201 dtype=f16 M=8192 N=16 K=4096 MT0=32 MT1=32 DU=64 SU=32 "
                    "shift=1 mapping=0")
    got = [mechanism_state(rw)["n_resident"],
           mechanism_state(dict(rw, resident_wg=64))["n_resident"],
           mechanism_state(dict(rw, resident_wg=128))["n_resident"]]
    for bad in (0, -3, "x", 1.5):
        try:
            mechanism_state(dict(rw, resident_wg=bad))
            got.append("accepted")
        except ValueError:
            got.append("refused")
    rep("resident_wg: absent = 64-CU proxy, explicit size honoured, malformed refused", got,
        [64, 64, 128, "refused", "refused", "refused", "refused"])
    print("all checks passed" if ok else "CHECKS FAILED")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", default=V2_PATH)
    s = sub.add_parser("show")
    s.add_argument("node")
    c = sub.add_parser("closure")
    c.add_argument("--cell", required=True)
    c.add_argument("--edit", required=True)
    p = sub.add_parser("predict")
    p.add_argument("--cell", required=True)
    p.add_argument("--edit", required=True)
    p.add_argument("--base-us", type=float)
    p.add_argument("--constants", default=CONSTANTS_PATH)
    m = sub.add_parser("compensate")
    m.add_argument("--cell", required=True)
    m.add_argument("--trigger", default="add_node(USO,mode=1)")
    m.add_argument("--requirement", default="both", choices=["both", "col", "row", "none"])
    m.add_argument("--all", action="store_true", help="rank inadmissible candidates too")
    m.add_argument("--no-prepack", action="store_true")
    m.add_argument("--constants", default=CONSTANTS_PATH)
    t = sub.add_parser("patterns")
    t.add_argument("--cell", required=True)
    t.add_argument("--trigger", default="add_node(USO,mode=1)")
    t.add_argument("--requirement", default="both")
    t.add_argument("--constants", default=CONSTANTS_PATH)
    sub.add_parser("check")
    a = ap.parse_args()
    return {"build": cmd_build, "show": cmd_show, "closure": cmd_closure, "predict": cmd_predict,
            "compensate": cmd_compensate, "patterns": cmd_patterns, "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
