#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: feature_enable.py <closure|codegen|predict|checks> [options]

Enable a new feature across a mature shipped library *on the incumbent tuned
kernel*, as a graph edit, without re-tuning.  CPU only: no GPU is touched by any
subcommand.

The procedure (notes/feature-enable.md):

  1. CLOSURE   what the edit forces on the incumbent solution, derived by running
               the real generator's normalizer + derived-parameter pass on the
               shipped state and diffing.  `closure` prints the diff and the
               annotated static table.
  2. VALIDITY  does the edited incumbent still generate?  `codegen` drives the
               TensileLite kernel writer on the CPU, per sampled incumbent, and
               reports acceptance, instruction/register/LDS deltas.
  3. PREDICT   per shipped size entry, the structural delta of the edit on that
               entry's incumbent.  `predict` writes the per-entry CSV.
  4. GUARD     keep the incumbent unless a guarded short check confirms the
               predicted win.  `checks` emits the minimal confirming set.

Environment for `codegen` only (needs the generator):

  PATH=/opt/rocm/llvm/bin:$PATH PYTHONPATH=<build>/tensilelite/rocisa \
      ./feature_enable.py codegen --logic <file.yaml> --sample 4

Examples:
  ./feature_enable.py closure --feature streamk --logic L.yaml --solution 0
  ./feature_enable.py codegen --arch aquavanjaram --group gfx942/GridBased \
      --sample 24 --csv ../data/feature_enable_codegen_gfx942.csv
  ./feature_enable.py predict --arch aquavanjaram --cu 304 \
      --csv ../data/feature_enable_streamk_gfx942.csv
  ./feature_enable.py checks --predictions ../data/feature_enable_streamk_gfx942.csv
"""

import argparse
import csv
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TL = REPO / "projects/hipblaslt/tensilelite"
LOGIC_ROOT = (REPO / "projects/hipblaslt/library/src/amd_detail/rocblaslt/src"
                     "/Tensile/Logic/asm_full")
sys.path.insert(0, str(HERE))

import streamk_corpus as skc  # noqa: E402  (sibling tool: logic parsing, regimes)

# ---------------------------------------------------------------------------
# Constants, each with its provenance.  Nothing here is fitted.
# ---------------------------------------------------------------------------

#: origami/streamk.hpp:112 -- the minimum K iterations a split is allowed to own.
MIN_ITERS_PER_CU = 8
#: origami/streamk.cpp:479 -- workspace ceiling used when choosing a fractional grid.
FRAC_GRID_WORKSPACE_CAP = 128 * 1024 * 1024
#: origami/streamk.cpp:474-475 -- the fractional-tile ladder, in order.
TILE_FRACTIONS = (0.0, 1.0 / 2.0, 1.0 / 8.0, 1.0 / 5.0, 1.0 / 4.0, 1.0 / 3.0)
#: origami/streamk.cpp:511 -- the k-split ladder for tiles < CU, tree reduction.
KSPLIT_FRACTIONS = (16, 12, 8, 6, 4, 3, 2, 1)
#: origami/streamk.cpp:355 -- host keeps Stream-K only when DP wave fill < 80 %.
DP_EFFICIENCY_GATE = 0.8
#: notes/param-graph.md 6.3 -- the upstream RDNA campaign's noise floor, in points.
#: Used as the default "do not act on a smaller predicted delta" threshold.
DEFAULT_NOISE_FLOOR = 0.015

#: tensilelite/Common/DataType.py numBytes(), dumped once (see notes).
DTYPE_BYTES = {0: 4, 1: 8, 2: 8, 3: 16, 4: 2, 5: 4, 6: 4, 7: 2, 8: 1, 9: 4,
               10: 4, 11: 1, 12: 1, 13: 1, 14: 1, 15: 1, 16: 1, 17: 1, 18: 1,
               19: 0.75, 20: 0.75, 21: 0.5, 22: 1, 23: 1, 24: 0.5}

#: Physical CU counts per shipped device profile.  aquavanjaram/gfx942 profiles
#: name their CU count in the directory; the bare profile is full MI300X.
DEFAULT_CU = {"aquavanjaram": 304, "gfx950": 256, "gfx1201": 64,
              "gfx1200": 56, "gfx1250": 128}
CU_FROM_DIR = re.compile(r"_(\d+)cu(?:/|$)")

# ---------------------------------------------------------------------------
# 1. CLOSURE -- what the Stream-K edit forces on an incumbent
# ---------------------------------------------------------------------------

#: The forced closure of `add TileProcessingStrategy=StreamK` on a data-parallel
#: incumbent, read out of the generator.  `closure --logic ...` re-derives the
#: same set empirically by diffing derived states; this table carries the why.
STREAMK_CLOSURE = [
    # (parameter, forced value, where, note)
    ("_PersistentLoop", "True",
     "tensilelite/ExecutionPolicy.py:282, checked at :61-62",
     "Derived, and CACHED IN THE SHIPPED SOLUTION. Editing the policy without "
     "invalidating it raises ValueError. This is the first forced step of the edit."),
    ("GlobalSplitU", "0",
     "tensilelite/Solution.py:3304-3308",
     "Any persistent strategy forces GSU=0 and disables user GSU. An incumbent "
     "with GSU>1 therefore LOSES its own K-split when the edit is applied."),
    ("GlobalSplitUAlgorithm", "MultipleBuffer",
     "tensilelite/Solution.py:3307", "Forced with GSU."),
    ("AdaptiveGemmGSUA", "0",
     "tensilelite/Solution.py:3308", "Forced with GSU."),
    ("_GlobalAccumulation", "PartialsBuffer",
     "tensilelite/Solution.py:2608",
     "Accumulation moves to the workspace partials buffer: this is what creates "
     "the workspace requirement and the fixup pass."),
    ("InternalSupportParams.SupportUserGSU", "False",
     "tensilelite/Solution.py:3304-3308",
     "Host may no longer pass a user GSU to this kernel."),
    ("ClusterDim", "rejected if != [1,1] on dynamic/hybrid",
     "tensilelite/Solution.py:3316",
     "A dynamic or hybrid assignment rejects any spatial cluster."),
    ("PersistentXCCMapping / WorkGroupMappingXCC", "0 / 1 under clustering",
     "tensilelite/Solution.py:3330, :3338",
     "XCC remap is cut when clustering is active."),
    ("StreamKAtomic", "0 unless requested; rejected under USO",
     "tensilelite/Solution.py:3366-3368; "
     "tensilelite/src/ContractionSolution.cpp:6889",
     "Atomic accumulation is in arrival order; the USO gate refuses it outright. "
     "Under USO-mandatory this is a hard constraint, never a tuning choice."),
    ("WorkQueueStealing", "requires DynamicWorkQueue or Hybrid",
     "tensilelite/ExecutionPolicy.py:283-285; tensilelite/Solution.py:3420-3422",
     "Rejected on StaticGrid. Also needs asmCaps.HasSAtomic (Solution.py:3442-3446)."),
    ("PrefetchAcrossPersistent family", "re-derived",
     "tensilelite/Solution.py:3375-3408", "PAP rules are policy-dependent."),
    ("enableTDMA/B, PrefetchGL2", "re-derived",
     "tensilelite/Solution.py:4480, :8926", "TDM/PAP rule under the dynamic path."),
    ("kernel name", "changes",
     "tensilelite/SolutionStructs/Naming.py:234-237",
     "WorkAssignment and WorkQueueStealing are IN THE KERNEL NAME, so this edit "
     "emits NEW CODE OBJECTS. Unlike StaggerU (Naming.py:81-91) it cannot be "
     "applied to a shipped library by changing a runtime argument."),
    ("workspace", "partialTileSize(slots) + flag region",
     "tensilelite/src/ContractionSolution.cpp:7949-7958, :8002-8004; "
     "tensilelite/include/Tensile/StreamK.hpp:376-383",
     "Host must size the workspace; a launch whose partials do not fit keeps "
     "every tile whole (StreamK.hpp:300-318), i.e. the feature silently stops."),
    ("host grid", "origami::streamk::select_grid_size (k_split_aware)",
     "shared/origami/src/origami/streamk.cpp:444-534, called from "
     "tensilelite/src/ContractionSolution.cpp getSKGrid",
     "The launch grid is no longer tiles; it is chosen per launch. This is "
     "shipped host CODE (a fact), not an origami performance model."),
    ("device guard", "NUM_XCD == archCaps.NumXCD and power-of-two",
     "tensilelite/src/StreamK.cpp:208-217",
     "Dynamic-queue solutions are excluded from SELECTION when the guard fails "
     "(SolutionLibrary.hpp:123-135): MI300A and partitioned MI300X."),
]

#: Keys whose cached derived value must be dropped before re-deriving.
INVALIDATE_ON_POLICY_EDIT = ("StreamK", "StreamKForceDPOnly", "_PersistentLoop",
                             "AssignedDerivedParameters",
                             "AssignedProblemIndependentDerivedParameters")

VARIANTS = {
    "base": {},
    "sk3": {"TileProcessingStrategy": "StreamK", "WorkAssignment": "StaticGrid"},
    "sk5": {"TileProcessingStrategy": "StreamK", "WorkAssignment": "Hybrid"},
    "sk5_ws": {"TileProcessingStrategy": "StreamK", "WorkAssignment": "Hybrid",
               "WorkQueueStealing": 1},
    "sk4": {"TileProcessingStrategy": "StreamK", "WorkAssignment": "DynamicWorkQueue"},
    "sk4_ws": {"TileProcessingStrategy": "StreamK",
               "WorkAssignment": "DynamicWorkQueue", "WorkQueueStealing": 1},
}


def _setup_generator_paths():
    for p in (str(TL), str(TL / "tensilelite/Tests"), str(TL / "tensilelite/Tests/unit"),
              str(TL / "tensilelite/Tests/unit/characterization/_codegen")):
        if p not in sys.path:
            sys.path.insert(0, p)


def load_states(logic_path):
    """(ProblemType, arch, [full solution states]) using the generator's own loader."""
    import yaml
    from tensilelite.LibraryIO import fillSolutionDefaults, parseLibraryLogicList
    with open(logic_path) as fh:
        data = yaml.load(fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    if isinstance(data, list):
        data = parseLibraryLogicList(data, str(logic_path))
    defaults = data.get("DefaultSolution") or {}
    states = [fillSolutionDefaults(dict(s), dict(defaults)) for s in data["Solutions"]]
    return data["ProblemType"], data["ArchitectureName"], states


def edited_params(state, ptype, overrides):
    """The incumbent's state with the edit applied and the stale derived keys dropped."""
    from tensilelite.Common.GlobalParameters import defaultSolution
    p = dict(defaultSolution)
    p.update(state)
    p["ProblemType"] = dict(ptype)
    p["AssignedDerivedParameters"] = False
    p["AssignedProblemIndependentDerivedParameters"] = False
    if overrides:
        for k in INVALIDATE_ON_POLICY_EDIT:
            if k not in ("AssignedDerivedParameters",
                         "AssignedProblemIndependentDerivedParameters"):
                p.pop(k, None)
        p.update(overrides)
    return p


def kernel_cost(asm):
    instrs = 0
    for line in asm.splitlines():
        s = line.strip()
        if not s or s.startswith((".", "//", "/*", ";")) or s.endswith(":"):
            continue
        instrs += 1

    def meta(name):
        m = re.search(rf"\.{name}:\s*(\d+)", asm)
        return int(m.group(1)) if m else None

    return {"instructions": instrs, "sgpr": meta("sgpr_count"),
            "vgpr": meta("vgpr_count"), "lds": meta("group_segment_fixed_size")}



def _kernel_name_tokens(sol):
    ck = sol.get("CustomKernel") or {}
    name = ck.get("name") if isinstance(ck, dict) else None
    name = name or sol.get("KernelNameMin") or sol.get("SolutionNameMin") or ""
    return [t for t in str(name).split("_") if t]


def _kernel_args(sol):
    ck = sol.get("CustomKernel") or {}
    args = ck.get("args") if isinstance(ck, dict) else None
    out = []
    for a in (args or []):
        if isinstance(a, dict):
            out.append(str(a.get("semantic", a)))
    return out


def _print_kernel_diff(base_sol, sol):
    """The two parts of the closure that decide whether this is a data change.

    A token added to the kernel NAME means a new code object. A kernel ARGUMENT
    added means the host dispatch path must supply it.
    """
    bt, et = _kernel_name_tokens(base_sol), _kernel_name_tokens(sol)
    added = [t for t in et if t not in bt]
    removed = [t for t in bt if t not in et]
    print(f"Kernel-name tokens added: `{' '.join(added) or '(none)'}`  ")
    print(f"Kernel-name tokens removed: `{' '.join(removed) or '(none)'}`  ")
    ba, ea = _kernel_args(base_sol), _kernel_args(sol)
    print(f"Kernel arguments added: `{' '.join(a for a in ea if a not in ba) or '(none)'}`  ")
    print(f"Kernel arguments removed: `{' '.join(a for a in ba if a not in ea) or '(none)'}`  ")
    bg = (base_sol.get("CustomKernel") or {}).get("grid") if isinstance(
        base_sol.get("CustomKernel"), dict) else None
    eg = (sol.get("CustomKernel") or {}).get("grid") if isinstance(
        sol.get("CustomKernel"), dict) else None
    if bg != eg:
        print(f"Launch grid: `{bg}` -> `{eg}`  ")
    print()


def cmd_closure(args):
    print("# Forced closure of the Stream-K edit on a data-parallel incumbent\n")
    print("Static table, read from the generator and the host (file:line):\n")
    print("| forced | value | where | why |")
    print("|---|---|---|---|")
    for param, value, where, note in STREAMK_CLOSURE:
        print(f"| `{param}` | {value} | `{where}` | {note} |")

    if not args.logic:
        print("\n(Pass --logic FILE --solution N to re-derive the diff empirically.)")
        return 0

    _setup_generator_paths()
    from emit_test_helpers import emit_asm
    from toolchain_test_helpers import shared_assembler, shared_full_isa_info_map
    assembler, isa = shared_assembler(), shared_full_isa_info_map()
    ptype, arch, states = load_states(args.logic)
    st = states[args.solution]
    print(f"\n## Empirical diff on {Path(args.logic).name} solution {args.solution} "
          f"({arch}), MT {st.get('MacroTile0')}x{st.get('MacroTile1')} "
          f"DepthU {st.get('DepthU')} GSU {st.get('GlobalSplitU')}\n")

    base_sol, base_asm = emit_asm(isa, assembler, edited_params(st, ptype, None))
    if base_asm is None:
        print("base rejected:", base_sol.get("RejectReason"))
        return 1
    for name in (args.variant or ["sk3", "sk5"]):
        sol, asm = emit_asm(isa, assembler, edited_params(st, ptype, VARIANTS[name]))
        if asm is None:
            print(f"### {name}: REJECTED -- {sol.get('RejectReason')}\n")
            continue
        diff = []
        for k in sorted(set(base_sol.keys()) | set(sol.keys())):
            a, b = base_sol.get(k, "(absent)"), sol.get(k, "(absent)")
            if repr(a) != repr(b):
                diff.append((k, a, b))
        print(f"### {name}: accepted, {len(diff)} derived parameters change\n")
        print("| parameter | incumbent | edited |")
        print("|---|---|---|")
        for k, a, b in diff:
            if k in ("CustomKernel", "Kernel"):
                a = b = "(expanded below)"
            elif k in ("SolutionNameMin", "KernelNameMin", "BaseName",
                       "SolutionUID", "SolutionIndex"):
                a, b = str(a)[:40] + "...", str(b)[:40] + "..."
            print(f"| `{k}` | `{str(a)[:300]}` | `{str(b)[:300]}` |")
        print()
        _print_kernel_diff(base_sol, sol)
    return 0


# ---------------------------------------------------------------------------
# 2. CODEGEN -- does the edited incumbent still generate, and at what cost
# ---------------------------------------------------------------------------

def _pick_logic_files(args):
    if args.logic:
        return [Path(args.logic)]
    root = Path(args.logic_root) / args.arch
    files = sorted(root.rglob("*.yaml"))
    if args.group:
        files = [f for f in files if args.group in str(f.parent)]
    return files


def cmd_codegen(args):
    _setup_generator_paths()
    from emit_test_helpers import emit_asm
    from toolchain_test_helpers import shared_assembler, shared_full_isa_info_map
    assembler, isa = shared_assembler(), shared_full_isa_info_map()
    rng = random.Random(args.seed)
    files = _pick_logic_files(args)
    if not files:
        print("no logic files matched", file=sys.stderr)
        return 1

    variants = args.variant or ["base", "sk3", "sk5", "sk5_ws"]
    rows = []
    # Pick (file, solution) pairs cheaply first -- the streaming parser reads the
    # geometry without building full solution states -- then load only the files
    # that actually contribute a pick. Loading every GridBased YAML in full costs
    # minutes; this costs seconds.
    cands = []
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        recs = list(pool.map(skc.parse_file, [str(f) for f in files], chunksize=1))
    for f, rec in zip(files, recs):
        if rec.get("error"):
            continue
        if args.selected_only:
            sel = {idx for _s, idx in rec["entries"]}
        else:
            sel = None
        seen = {}
        for idx, sol in rec["solutions"].items():
            if sel is not None and idx not in sel:
                continue
            if args.dataparallel_only and sol["policy"][0] not in ("None", "DataParallel"):
                continue
            key = (sol["mt0"], sol["mt1"], sol["depthu"], sol["gsu"])
            if None in key[:3]:
                continue
            seen.setdefault(key, (f, idx))
        cands.extend(seen.values())
    if not cands:
        print("no incumbent solutions matched the filter", file=sys.stderr)
        return 1
    # One pick per distinct (MacroTile, DepthU, GSU) across the whole group, so a
    # fixed budget covers the geometry range rather than one file's catalogue.
    by_geom = {}
    for f, idx in cands:
        by_geom.setdefault((f.name, idx), (f, idx))
    uniq = sorted(by_geom.values(), key=lambda t: (t[0].name, t[1]))
    rng.shuffle(uniq)
    uniq = uniq[:args.sample]

    picks = []
    for f in sorted({f for f, _ in uniq}):
        want = {i for g, i in uniq if g == f}
        try:
            ptype, arch, states = load_states(f)
        except Exception as exc:  # noqa: BLE001
            print(f"[skip] {f.name}: {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        by_sol_index = {}
        for pos, st in enumerate(states):
            try:
                si = int(st.get("SolutionIndex", pos))
            except (TypeError, ValueError):
                si = pos
            by_sol_index.setdefault(si, st)
        for i in sorted(want):
            st = by_sol_index.get(i)
            if st is not None:
                picks.append((f, i, ptype, arch, st))
    if not picks:
        print("no solutions resolved from the picks", file=sys.stderr)
        return 1
    picks.sort(key=lambda p: ((p[4].get("MacroTile0") or 0) * (p[4].get("MacroTile1") or 0),
                              p[4].get("DepthU") or 0))

    print(f"# CPU codegen A/B: the Stream-K edit applied to {len(picks)} shipped "
          f"incumbent solutions\n")
    print("| file | sol | MT x DU | GSU | variant | accepted | instr | d(instr) | "
          "sgpr | vgpr | lds | note |")
    print("|---|---:|---|---:|---|---|---:|---:|---:|---:|---:|---|")
    for f, i, ptype, arch, st in picks:
        base_instr = None
        geom = f"{st.get('MacroTile0')}x{st.get('MacroTile1')}x{st.get('DepthU')}"
        for name in variants:
            row = {"file": f.name, "group": f.parent.name, "arch": arch,
                   "solution": i, "mt0": st.get("MacroTile0"),
                   "mt1": st.get("MacroTile1"), "depthu": st.get("DepthU"),
                   "gsu_in": st.get("GlobalSplitU"), "variant": name}
            try:
                sol, asm = emit_asm(isa, assembler,
                                    edited_params(st, ptype, VARIANTS[name]))
            except Exception as exc:  # noqa: BLE001
                row.update(accepted="error",
                           note=f"{type(exc).__name__}: {str(exc)[:110]}")
                rows.append(row)
                print(f"| {f.name[:38]} | {i} | {geom} | {row['gsu_in']} | {name} | "
                      f"error | | | | | | {row['note']} |")
                continue
            if asm is None:
                reason = str(sol.get("RejectReason"))[:110]
                row.update(accepted="rejected", note=reason)
                rows.append(row)
                print(f"| {f.name[:38]} | {i} | {geom} | {row['gsu_in']} | {name} | "
                      f"rejected | | | | | | {reason} |")
                continue
            # Two failure modes that `Valid: True` does NOT catch, both observed
            # on real shipped gfx942 incumbents:
            #  (a) the generator emits an EMPTY source after a register-overflow
            #      warning -- no rejection, no exception;
            #  (b) the requested policy is silently DISCARDED and the resolved
            #      solution comes back data-parallel.
            want = VARIANTS[name]
            got_tps = sol.get("TileProcessingStrategy")
            got_wa = sol.get("WorkAssignment")
            if want and (got_tps != want.get("TileProcessingStrategy", got_tps)
                         or got_wa != want.get("WorkAssignment", got_wa)):
                note = (f"edit-dropped: resolved TPS={got_tps} WA={got_wa} "
                        f"GSU={sol.get('GlobalSplitU')}")
                row.update(accepted="edit-dropped", note=note)
                rows.append(row)
                print(f"| {f.name[:38]} | {i} | {geom} | {row['gsu_in']} | {name} | "
                      f"edit-dropped | | | | | | {note} |")
                continue
            if not asm.strip():
                note = "empty assembly (generator error, e.g. register overflow)"
                row.update(accepted="empty", note=note)
                rows.append(row)
                print(f"| {f.name[:38]} | {i} | {geom} | {row['gsu_in']} | {name} | "
                      f"empty | | | | | | {note} |")
                continue
            c = kernel_cost(asm)
            if name == "base":
                base_instr = c["instructions"]
            d = (c["instructions"] - base_instr) if base_instr is not None else ""
            row.update(accepted="yes", note="", gsu_out=sol.get("GlobalSplitU"),
                       accumulation=sol.get("_GlobalAccumulation"),
                       persistent=sol.get("_PersistentLoop"), **c,
                       d_instr=d)
            rows.append(row)
            print(f"| {f.name[:38]} | {i} | {geom} | {row['gsu_in']} | {name} | yes | "
                  f"{c['instructions']} | {d:+d} | {c['sgpr']} | {c['vgpr']} | "
                  f"{c['lds']} | |" if d != "" else
                  f"| {f.name[:38]} | {i} | {geom} | {row['gsu_in']} | {name} | yes | "
                  f"{c['instructions']} | | {c['sgpr']} | {c['vgpr']} | {c['lds']} | |")
    if args.csv:
        cols = ["arch", "group", "file", "solution", "mt0", "mt1", "depthu", "gsu_in",
                "variant", "accepted", "instructions", "d_instr", "sgpr", "vgpr", "lds",
                "gsu_out", "accumulation", "persistent", "note"]
        with open(args.csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        print(f"\nwrote {args.csv} ({len(rows)} rows)")
    if args.summary_csv:
        import statistics as _st
        srows = []
        for (group, stratum, tb, ib), v in sorted(agg.items()):
            ps = v["sample"]
            if not ps:
                continue
            best = [x["delta_best"] for x in ps]
            worst = [x["delta_worst"] for x in ps]
            srows.append({
                "arch": args.arch, "group": group, "cu": args.cu or "per-profile",
                "stratum": stratum, "tiles_bucket": tb, "iters_bucket": ib,
                "entries": v["n"], "sampled": len(ps),
                "median_tiles": _st.median([x["tiles"] for x in ps]),
                "median_iters": _st.median([x["iters"] for x in ps]),
                "median_dp_fill": round(_st.median([x["dp_fill"] for x in ps]), 4),
                "median_c_fix": round(_st.median([x["c_fix"] for x in ps]), 4),
                "median_delta_best": round(_st.median(best), 4),
                "median_delta_worst": round(_st.median(worst), 4),
                "median_delta_scaled": round(
                    _st.median([x["delta_scaled"] for x in ps]), 4),
                "median_delta_saturated": round(
                    _st.median([x["delta_saturated"] for x in ps]), 4),
                "p10_delta_best": round(sorted(best)[int(0.10 * (len(best) - 1))], 4),
                "p90_delta_best": round(sorted(best)[int(0.90 * (len(best) - 1))], 4),
                "candidates": v["cand"],
            })
        cols = list(srows[0].keys()) if srows else []
        with open(args.summary_csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(srows)
        print(f"wrote {args.summary_csv} ({len(srows)} regime rows)")
    return 0


# ---------------------------------------------------------------------------
# 3. PREDICT -- the structural delta, per shipped size entry
# ---------------------------------------------------------------------------

def sk_grid(tiles, iters_per_tile, cu, occupancy, tile_size, workspace,
            batch, reduction_parallel=False):
    """origami::streamk::grid_k_split_aware, transcribed (streamk.cpp:444-534).

    This is the shipped HOST CODE that picks the launch grid, reproduced so the
    prediction uses the grid the device will actually get. It is a system fact,
    not an origami performance model.
    Returns (grid, note).
    """
    g = tiles
    if tiles > cu:
        virt = cu * occupancy if occupancy > 1 else cu
        min_even = max(1, tiles // virt)
        for frac in TILE_FRACTIONS:
            fg = int((tiles / (min_even + frac)) + 0.5)
            if fg <= 0:
                continue
            if (tiles % fg != 0) and (tile_size * fg > FRAC_GRID_WORKSPACE_CAP):
                continue
            if fg <= virt:
                g = fg
                break
    elif tiles < cu:
        if reduction_parallel:
            g = tiles * min(cu // max(tiles, 1), iters_per_tile // MIN_ITERS_PER_CU)
            g = max(g, tiles)
        else:
            for frac in KSPLIT_FRACTIONS:
                if tiles * frac <= cu and iters_per_tile // frac >= MIN_ITERS_PER_CU:
                    g = tiles * frac
                    break
    if g and tiles % g != 0 and tile_size * g > workspace:
        return tiles, "workspace-forces-whole-tiles"
    # streamk.cpp:331-363, only for the streaming case.
    if tiles > cu and 0 < g < tiles:
        if batch > 1:
            pass                                             # :340
        elif iters_per_tile <= 1:
            if cu > 0 and g > 2 * cu:
                return tiles, "host-degrades-to-DP: iters<=1"  # :346-348
        else:
            dp_waves = (tiles + cu - 1) // cu                  # :353
            if tiles < DP_EFFICIENCY_GATE * dp_waves * cu:     # :355
                pass                                           # keep Stream-K
            else:
                floor_iters = (tiles * iters_per_tile) // g    # :361
                if floor_iters % iters_per_tile != 0:
                    return tiles, "host-degrades-to-DP: DP wave fill >= 80%"
    return g, ""



def auto_gsu(tiles, M, N, B, K, mt0, mt1, du, cu):
    """ContractionSolution::calculateAutoGSU, transcribed (ContractionSolution.cpp:1732-1806).

    `GlobalSplitU = -1` in a shipped solution means the HOST picks the split at
    launch from the shape. 89 % of gfx942 incumbents are -1, so taking -1 to mean
    "no K-split" would compare Stream-K against a straw-man incumbent.

    Not transcribed: the MBSK synchronizer-capacity clause (:1773-1789, needs
    globalAccumulation==3 and synchronizerSizePerWG) and the uint32 launch-grid
    cap (:1794-1800). Both can only LOWER the result, so this returns an upper
    bound on the incumbent's own K-split -- i.e. it is conservative in the
    direction of crediting the incumbent.
    """
    if tiles <= 0:
        return 1
    lim1 = max(1, cu // tiles)                                   # :1756
    lim2 = max(1, int(K / du / 3.0))                             # :1757
    g = min(lim2, max(1, lim1))                                  # :1758
    if g > 1:                                                    # :1762-1765
        g = min(g, 16777216 // max(1, tiles))
    if g > 1:                                                    # :1768-1769
        g = min(g, math.ceil(K / du))
    return max(1, g)


def predict_entry(M, N, B, K, sol, cu, bpe_ab, bpe_c, workspace, noise):
    """Structural prediction for applying Stream-K to one entry's incumbent.

    Everything below is arithmetic over the incumbent's own tuned parameters and
    the entry's shape. No fitted constant appears.
    """
    mt0, mt1, du = sol["mt0"], sol["mt1"], sol["depthu"]
    gsu_recorded = sol.get("gsu")
    gsu = 1 if gsu_recorded in (None, 0) else int(gsu_recorded)
    occ = max(1, sol.get("occupancy") or 1)
    if not (mt0 and mt1 and du) or not (M and N and K):
        return None
    tiles = math.ceil(M / mt0) * math.ceil(N / mt1) * max(1, B or 1)
    iters = math.ceil(K / du)
    if tiles <= 0 or iters <= 0 or cu <= 0:
        # Degenerate entry (a zero extent, or a profile with no CU count): there
        # is no decomposition to reason about. Counted as skipped, never as inert.
        return None

    if gsu == -1:
        gsu = auto_gsu(tiles, M, N, B, K, mt0, mt1, du, cu)
        gsu_auto = True
    else:
        gsu = max(1, gsu)
        gsu_auto = False

    # --- incumbent (data-parallel, possibly GSU-split) critical path ---------
    # The incumbent launches tiles*GSU workgroups; the device runs them in waves
    # of cu*occupancy. Critical path = waves * iterations each workgroup owns.
    dp_grid = tiles * gsu
    slots = cu * occ
    dp_waves = math.ceil(dp_grid / slots)
    dp_fill = dp_grid / (dp_waves * slots)
    dp_path = dp_waves * math.ceil(iters / gsu)

    # --- edited (Stream-K) critical path -------------------------------------
    tile_size = mt0 * mt1 * bpe_c
    g, note = sk_grid(tiles, iters, cu, occ, tile_size, workspace, max(1, B or 1))
    if note.startswith("host-degrades-to-DP"):
        # The host's own partial-tile correction keeps data-parallel: structurally
        # inert, delta 0 with no band. Nothing here is worth a measurement.
        return {"tiles": tiles, "iters": iters, "dp_waves": dp_waves,
                "dp_fill": round(dp_fill, 4), "sk_grid": g, "c_fix": 0.0,
                "stratum": "S0a inert: host degrades Stream-K to data-parallel",
                "predicted_delta": 0.0, "band": 0.0, "delta_best": 0.0,
                "delta_worst": 0.0, "delta_scaled": 0.0, "delta_saturated": 0.0,
                "confidence": "exact", "f_split": 1.0,
                "sk_path": dp_path, "dp_path": dp_path,
                "decision": "keep", "reason": note}
    if g == tiles:
        # One workgroup per tile: no tile is ever split, so the Stream-K kernel
        # does exactly the data-parallel decomposition. No fixup, no gain.
        stratum = ("S0b inert: grid == tiles (K too short to split)"
                   if tiles < cu else "S0c inert: grid == tiles (streaming grid "
                                      "collapses to data-parallel)")
        return {"tiles": tiles, "iters": iters, "dp_waves": dp_waves,
                "dp_fill": round(dp_fill, 4), "sk_grid": g, "c_fix": 0.0,
                "stratum": stratum, "predicted_delta": 0.0, "band": 0.0,
                "delta_best": 0.0, "delta_worst": 0.0, "delta_scaled": 0.0,
                "delta_saturated": 0.0, "confidence": "exact", "f_split": 1.0, "sk_path": dp_path, "dp_path": dp_path,
                "decision": "keep", "reason": "sk_grid == tiles"}
    sk_path = math.ceil(tiles * iters / g)

    # --- fixup / partials overhead, in mainloop-iteration equivalents ---------
    # One partial tile costs writing and re-reading MT0*MT1 accumulator elements.
    # One mainloop iteration of that tile moves (MT0+MT1)*DepthU elements of A/B.
    # c_fix is that ratio: dimensionless, derived from the incumbent's own tuned
    # MacroTile and DepthU and the problem's element sizes. No fitted constant.
    c_fix = (2.0 * mt0 * mt1 * bpe_c) / ((mt0 + mt1) * du * bpe_ab)
    # How many partial pieces one tile is cut into, on the critical path:
    #   k-split (g > tiles): f = g/tiles pieces, the last arrival reduces f-1.
    #   streaming (g < tiles): a workgroup straddles at most two tile boundaries.
    f_split = max(2.0, g / tiles) if g > tiles else 2.0
    fix_hi, fix_lo = (f_split + 1.0) * c_fix, c_fix

    # Two explicit bounds, not one point estimate:
    #   best  -- the added parallelism/rebalancing is fully realised (the kernel
    #            was latency- or occupancy-limited at the incumbent grid) and the
    #            fixup is on the cheap end.
    #   worst -- the device was already saturated, so Stream-K buys no throughput
    #            at all and only the fixup is paid.
    # The model has no memory-bandwidth term, which is exactly the physics that
    # decides between the two; the spread is therefore reported, not hidden.
    d_scaled = (sk_path + fix_lo) / dp_path - 1.0
    d_saturated = fix_hi / dp_path
    # The two ends are not ordered a priori: when the Stream-K critical path is
    # longer than the incumbent's (S4, and short-K streaming), full scaling is
    # the WORSE end. Order them explicitly rather than assume.
    d_best, d_worst = min(d_scaled, d_saturated), max(d_scaled, d_saturated)
    d_mid = 0.5 * (d_best + d_worst)
    band = 0.5 * (d_worst - d_best)
    confidence = "point" if band <= abs(d_mid) + 1e-12 else "bound"

    # --- stratum: read off the grid the host will actually launch -------------
    if gsu > 1:
        # The edit forces GSU=0 (Solution.py:3304-3308), so the comparison is
        # against an incumbent that is itself already K-splitting. Its own split
        # is replaced, not added to.
        stratum = ("S4 GSU incumbent: edit removes the incumbent's own K-split"
                   + (" (auto GSU)" if gsu_auto else ""))
    elif g > tiles:
        stratum = "S1 k-split: tiles < CU, Stream-K splits K to fill the device"
    else:
        stratum = "S2 streaming: grid < tiles, Stream-K removes tail-wave loss"

    # Screening rule. A win must be POSSIBLE by more than the noise floor for the
    # entry to be worth a guarded check; nothing is enabled without one.
    candidate = d_best < -noise
    return {"tiles": tiles, "iters": iters, "dp_waves": dp_waves,
            "dp_fill": round(dp_fill, 4), "sk_grid": g, "sk_path": sk_path,
            "dp_path": dp_path, "c_fix": round(c_fix, 4),
            "f_split": round(f_split, 2), "gsu_eff": gsu, "gsu_auto": gsu_auto,
            "stratum": stratum,
            "predicted_delta": round(d_mid, 4), "band": round(band, 4),
            "delta_best": round(d_best, 4), "delta_worst": round(d_worst, 4),
            "delta_scaled": round(d_scaled, 4),
            "delta_saturated": round(d_saturated, 4), "confidence": confidence,
            "decision": "candidate" if candidate else "keep", "reason": note}


def _problem_bytes(path):
    """(bpe of A/B, bpe of C/D accumulate) from a logic file's ProblemType."""
    dt = dest = None
    with open(path, errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if s.startswith("DataType:") and dt is None:
                dt = s.split(":", 1)[1].strip()
            elif s.startswith("DestDataType:") and dest is None:
                dest = s.split(":", 1)[1].strip()
            elif s.startswith("Solutions:") or s.startswith("- "):
                break
    def b(v, default):
        try:
            return DTYPE_BYTES.get(int(v), default)
        except (TypeError, ValueError):
            return default
    return b(dt, 2), b(dest, 2)


def _cu_for(path, arch, override):
    if override:
        return override
    m = CU_FROM_DIR.search(str(path))
    if m:
        return int(m.group(1))
    return DEFAULT_CU.get(arch, 304)


def tiles_pc(tiles, cu):
    return (tiles / cu) if cu else None



_SAMPLE_KEYS = ("tiles", "iters", "dp_fill", "c_fix", "delta_best", "delta_worst",
                "delta_scaled", "delta_saturated")


def _predict_file(job):
    """One logic file: counts, per-regime samples, optional per-entry rows.

    Runs in a worker process. Only a bounded reservoir of per-entry records
    crosses the process boundary, so a 38 M-entry architecture stays in memory.
    """
    (path, arch, logic_root, cu_override, occ_default, workspace, noise,
     include_experimental, want_rows, cap, csv_per_regime) = job
    rec = skc.parse_file(path)
    if rec.get("error"):
        return None
    if not include_experimental and not skc.default_selectable(rec["perf_metric"]):
        return None
    bpe_ab, bpe_c = _problem_bytes(path)
    cu = _cu_for(path, arch, cu_override)
    group = skc.group_label(path, arch, logic_root)
    occ_by_idx = _occupancy_map(path)
    out = {"n_entries": 0, "skipped": 0, "strata": Counter(), "decisions": Counter(),
           "candidates": Counter(), "agg": defaultdict(
               lambda: {"n": 0, "cand": 0, "sample": []}), "rows": []}
    for sizes, idx in rec["entries"]:
        sol = rec["solutions"].get(idx)
        if not sol or len(sizes) < 4:
            out["skipped"] += 1
            continue
        out["n_entries"] += 1
        if sol["policy"][0] == "(unrecorded)":
            out["strata"]["S6 incumbent policy unrecorded in the logic file"] += 1
            out["decisions"]["keep"] += 1
            continue
        if sol["policy"][0] not in ("None", "DataParallel"):
            out["strata"]["S5 incumbent is already Stream-K"] += 1
            out["decisions"]["keep"] += 1
            continue
        M, N, B, K = sizes[0], sizes[1], sizes[2], sizes[3]
        s = dict(sol)
        s["occupancy"] = occ_by_idx.get(idx, occ_default)
        p = predict_entry(M, N, B, K, s, cu, bpe_ab, bpe_c, workspace, noise)
        if p is None:
            out["skipped"] += 1
            continue
        out["strata"][p["stratum"]] += 1
        out["decisions"][p["decision"]] += 1
        if p["decision"] == "candidate":
            out["candidates"][p["stratum"]] += 1
        key = (group, p["stratum"], skc.tiles_bucket(tiles_pc(p["tiles"], cu)),
               skc.iters_bucket(p["iters"]))
        a = out["agg"][key]
        a["n"] += 1
        a["cand"] += (p["decision"] == "candidate")
        if len(a["sample"]) < cap:
            a["sample"].append({k: p[k] for k in _SAMPLE_KEYS})
        if want_rows and a["n"] <= csv_per_regime:
            out["rows"].append({"arch": arch, "group": group,
                                "file": Path(path).name, "cu": cu, "M": M, "N": N,
                                "B": B, "K": K, "solution": idx, "mt0": sol["mt0"],
                                "mt1": sol["mt1"], "depthu": sol["depthu"],
                                "gsu": sol["gsu"], "occupancy": s["occupancy"], **p})
    out["agg"] = {k: v for k, v in out["agg"].items()}
    return out


def cmd_predict(args):
    root = Path(args.logic_root) / args.arch
    files = sorted(root.rglob("*.yaml"))
    if args.group:
        files = [f for f in files if args.group in str(f.parent)]
    if args.limit_files:
        files = files[:args.limit_files]
    if not files:
        print(f"no logic files under {root}", file=sys.stderr)
        return 1

    jobs = [(str(f), args.arch, args.logic_root, args.cu, args.occupancy,
             args.workspace, args.noise_floor, args.include_experimental,
             bool(args.csv), args.sample_cap, args.csv_per_regime)
            for f in files]
    strata = Counter()
    decisions = Counter()
    enable_by_stratum = Counter()
    agg = defaultdict(lambda: {"n": 0, "cand": 0, "sample": []})
    rows = []
    n_entries = skipped = 0
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for res in pool.map(_predict_file, jobs, chunksize=1):
            if res is None:
                continue
            n_entries += res["n_entries"]
            skipped += res["skipped"]
            strata.update(res["strata"])
            decisions.update(res["decisions"])
            enable_by_stratum.update(res["candidates"])
            rows.extend(res["rows"])
            for k, v in res["agg"].items():
                a = agg[k]
                a["n"] += v["n"]
                a["cand"] += v["cand"]
                if len(a["sample"]) < args.sample_cap:
                    a["sample"].extend(v["sample"][:args.sample_cap - len(a["sample"])])
    by_stratum_best = defaultdict(list)
    by_stratum_worst = defaultdict(list)
    for (_g, stratum, _t, _i), v in agg.items():
        by_stratum_best[stratum].extend(x["delta_best"] for x in v["sample"])
        by_stratum_worst[stratum].extend(x["delta_worst"] for x in v["sample"])

    print(f"# Stream-K feature-enablement prediction, {args.arch} "
          f"(CU={args.cu or 'per-profile'}, occupancy default {args.occupancy})\n")
    print(f"Size entries examined: {n_entries}  (skipped {skipped})\n")
    print("| stratum | entries | share | median delta_best | median delta_worst | "
          "candidates for a guarded check |")
    print("|---|---:|---:|---:|---:|---:|")

    def _med(vals):
        v = sorted(vals)
        return f"{v[len(v)//2]:+.2%}" if v else "-"

    for st, n in strata.most_common():
        en = enable_by_stratum.get(st, 0)
        print(f"| {st} | {n} | {n/max(1,n_entries):.2%} | "
              f"{_med(by_stratum_best.get(st, []))} | "
              f"{_med(by_stratum_worst.get(st, []))} | {en} ({en/max(1,n):.1%}) |")
    print(f"\nDecisions: {dict(decisions)}")
    print("\nA negative delta is a predicted SPEEDUP. delta_best assumes the added "
          "parallelism (k-split) or rebalancing (streaming) is fully realised; "
          "delta_worst assumes the device was already saturated, so only the fixup "
          "is paid. The model carries no memory-bandwidth term -- that is the "
          "physics which decides between the two, and it is what the guarded check "
          "measures. Nothing is enabled without one.")
    if args.csv and rows:
        cols = ["arch", "group", "file", "cu", "M", "N", "B", "K", "solution",
                "mt0", "mt1", "depthu", "gsu", "gsu_eff", "gsu_auto",
                "occupancy", "tiles", "iters",
                "dp_waves", "dp_fill", "dp_path", "sk_grid", "sk_path", "c_fix",
                "f_split", "stratum", "delta_scaled", "delta_saturated",
                "delta_best", "delta_worst",
                "predicted_delta", "band", "confidence", "decision", "reason"]
        with open(args.csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        print(f"\nwrote {args.csv} ({len(rows)} rows)")
    if args.summary_csv:
        import statistics as _st
        srows = []
        for (group, stratum, tb, ib), v in sorted(agg.items()):
            ps = v["sample"]
            if not ps:
                continue
            best = [x["delta_best"] for x in ps]
            worst = [x["delta_worst"] for x in ps]
            srows.append({
                "arch": args.arch, "group": group, "cu": args.cu or "per-profile",
                "stratum": stratum, "tiles_bucket": tb, "iters_bucket": ib,
                "entries": v["n"], "sampled": len(ps),
                "median_tiles": _st.median([x["tiles"] for x in ps]),
                "median_iters": _st.median([x["iters"] for x in ps]),
                "median_dp_fill": round(_st.median([x["dp_fill"] for x in ps]), 4),
                "median_c_fix": round(_st.median([x["c_fix"] for x in ps]), 4),
                "median_delta_best": round(_st.median(best), 4),
                "median_delta_worst": round(_st.median(worst), 4),
                "median_delta_scaled": round(
                    _st.median([x["delta_scaled"] for x in ps]), 4),
                "median_delta_saturated": round(
                    _st.median([x["delta_saturated"] for x in ps]), 4),
                "p10_delta_best": round(sorted(best)[int(0.10 * (len(best) - 1))], 4),
                "p90_delta_best": round(sorted(best)[int(0.90 * (len(best) - 1))], 4),
                "candidates": v["cand"],
            })
        cols = list(srows[0].keys()) if srows else []
        with open(args.summary_csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(srows)
        print(f"wrote {args.summary_csv} ({len(srows)} regime rows)")
    return 0


_OCC_RE = re.compile(r"^\s*(?:- )?CUOccupancy:\s*(-?\d+)")
_IDX_RE = re.compile(r"^\s*(?:- )?SolutionIndex:\s*(-?\d+)")


def _occupancy_map(path):
    """SolutionIndex -> CUOccupancy, scanned cheaply.

    CUOccupancy is the resident-workgroups-per-CU the tuner recorded and is what
    the host feeds origami as `config.occupancy`
    (ContractionSolution.cpp:6332, UtilsOrigami.hpp:122).
    """
    out, cur_idx, default = {}, None, None
    try:
        with open(path, errors="replace") as fh:
            for line in fh:
                m = _IDX_RE.match(line)
                if m:
                    cur_idx = int(m.group(1))
                    continue
                m = _OCC_RE.match(line)
                if m:
                    if cur_idx is None:
                        default = int(m.group(1))
                    else:
                        out[cur_idx] = int(m.group(1))
    except OSError:
        return {}
    if default:
        out.setdefault(-1, default)
    return out


# ---------------------------------------------------------------------------
# 4. CHECKS -- the minimal set whose measurement confirms or refutes the model
# ---------------------------------------------------------------------------

def cmd_checks(args):
    with open(args.predictions, newline="") as fh:
        rows = [r for r in csv.DictReader(fh)
                if not args.group or args.group in r.get("group", "")]
    if not rows:
        print("no prediction rows matched", file=sys.stderr)
        return 1
    by_stratum = defaultdict(list)
    for r in rows:
        by_stratum[r["stratum"]].append(r)

    print("# Guarded-check set: the minimum measurement that confirms or refutes "
          "each stratum\n")
    print("Protocol: projects/hipblaslt/harness/PROFILING.md -- >= 4 repeats, ABBA "
          "interleaved, report mean_us and min_us. The incumbent is an arm in every "
          "cell. Keep the incumbent unless the edited kernel is measured faster on "
          "BOTH mean_us and min_us (notes/graph-edit-procedure.md section 5).\n")
    print("| stratum | entries | per-cell shapes | what a 'no' looks like |")
    print("|---|---:|---:|---|")
    picked = []
    rng = random.Random(args.seed)
    for st, rs in sorted(by_stratum.items()):
        if st.startswith("S0") or st.startswith("S5"):
            # Inert strata need no measurement to decide anything -- but a few
            # CONTROL cells are the cheapest test of the whole model: the host
            # hands the incumbent and the edited kernel the same decomposition,
            # so any measured difference means the transcription of the host
            # grid rule in sk_grid is wrong.
            ctrl = [rs[round(i * (len(rs) - 1) / max(1, args.inert_controls - 1))]
                    for i in range(min(args.inert_controls, len(rs)))]
            ctrl = list({id(c): c for c in ctrl}.values())
            for c in ctrl:
                c["role"] = "control"
            picked.extend(ctrl)
            print(f"| {st} | {len(rs)} | {len(ctrl)} (controls) | a control cell that "
                  f"moves by more than the noise floor falsifies the inert class, "
                  f"i.e. the host-grid transcription |")
            continue
        # Spread the sample over the stratum's own predicted-delta range so a
        # wrong slope is visible, not just a wrong mean.
        rs2 = sorted(rs, key=lambda r: float(r["predicted_delta"]))
        k = min(args.per_stratum, len(rs2))
        idxs = [round(i * (len(rs2) - 1) / max(1, k - 1)) for i in range(k)] if k > 1 else [0]
        sample = [rs2[i] for i in dict.fromkeys(idxs)]
        # One extra random draw guards against the quantile sample being special.
        if len(rs2) > k:
            sample.append(rng.choice(rs2))
        for c in sample:
            c["role"] = "test"
        picked.extend(sample)
        fail = ("measured delta has the opposite sign, or falls outside "
                "predicted_delta +/- band on more than half the cells")
        print(f"| {st} | {len(rs)} | {len(sample)} | {fail} |")

    if args.out:
        cols = ["arch", "group", "M", "N", "B", "K", "solution", "mt0", "mt1",
                "depthu", "gsu", "gsu_eff", "gsu_auto", "occupancy", "tiles",
                "iters", "sk_grid",
                "stratum", "delta_best", "delta_worst", "predicted_delta",
                "band", "confidence", "decision", "role"]
        with open(args.out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(picked)
        print(f"\nwrote {args.out} ({len(picked)} cells)")
    print(f"\nTotal cells: {len(picked)}. Arms per cell: incumbent, sk3"
          f"{', sk5, sk5_ws' if args.hybrid else ''}.")
    return 0


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("closure")
    c.add_argument("--feature", default="streamk", choices=["streamk"])
    c.add_argument("--logic")
    c.add_argument("--solution", type=int, default=0)
    c.add_argument("--variant", action="append", choices=list(VARIANTS))
    c.set_defaults(fn=cmd_closure)

    g = sub.add_parser("codegen")
    g.add_argument("--logic")
    g.add_argument("--arch", default="aquavanjaram")
    g.add_argument("--group", help="substring of the library directory, e.g. gfx942/GridBased")
    g.add_argument("--logic-root", default=str(LOGIC_ROOT))
    g.add_argument("--sample", type=int, default=12)
    g.add_argument("--jobs", type=int, default=8)
    g.add_argument("--seed", type=int, default=20261215)
    g.add_argument("--variant", action="append", choices=list(VARIANTS))
    g.add_argument("--selected-only", action="store_true",
                   help="only solutions that at least one shipped size entry selects")
    g.add_argument("--dataparallel-only", action="store_true",
                   help="only incumbents whose shipped policy is data-parallel")
    g.add_argument("--csv")
    g.set_defaults(fn=cmd_codegen)

    p = sub.add_parser("predict")
    p.add_argument("--arch", required=True)
    p.add_argument("--group")
    p.add_argument("--logic-root", default=str(LOGIC_ROOT))
    p.add_argument("--cu", type=int, default=0)
    p.add_argument("--occupancy", type=int, default=1,
                   help="fallback when the solution records no CUOccupancy")
    p.add_argument("--workspace", type=int, default=128 * 1024 * 1024)
    p.add_argument("--noise-floor", type=float, default=DEFAULT_NOISE_FLOOR)
    p.add_argument("--include-experimental", action="store_true")
    p.add_argument("--limit-files", type=int, default=0)
    p.add_argument("--jobs", type=int, default=8)
    p.add_argument("--csv-per-regime", type=int, default=50,
                   help="cap per-entry CSV rows per (group, stratum, regime) cell")
    p.add_argument("--sample-cap", type=int, default=20000,
                   help="per-regime reservoir size used for the medians")
    p.add_argument("--csv", help="per-entry predictions (large: keep out of git)")
    p.add_argument("--summary-csv", help="per-regime prediction table (committed)")
    p.set_defaults(fn=cmd_predict)

    k = sub.add_parser("checks")
    k.add_argument("--predictions", required=True)
    k.add_argument("--group", help="restrict to one library directory, e.g. gfx942/")
    k.add_argument("--per-stratum", type=int, default=6)
    k.add_argument("--inert-controls", type=int, default=3,
                   help="control cells drawn from each inert stratum")
    k.add_argument("--seed", type=int, default=20261215)
    k.add_argument("--hybrid", action="store_true")
    k.add_argument("--out")
    k.set_defaults(fn=cmd_checks)

    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
