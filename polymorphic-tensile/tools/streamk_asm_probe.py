#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: streamk_asm_probe.py --logic FILE [--solution N] [--variant V ...] [--out DIR]

CPU-only assembly A/B of a Stream-K execution-policy edit, on a real shipped
solution. No GPU: it drives the TensileLite kernel writer the way the unit tests
do (Tests/unit/emit_test_helpers.py emit_asm) and reports, per variant, whether
Solution accepts it and what the generated assembly costs (instruction count,
SGPR/VGPR/LDS from the kernel's own metadata).

Variants (the graph edit, in steps):
  base      the solution exactly as shipped
  sk5       WorkAssignment -> Hybrid   (TileProcessingStrategy stays StreamK)
  sk5_ws    Hybrid + WorkQueueStealing = 1
  sk4       WorkAssignment -> DynamicWorkQueue
  sk4_ws    DynamicWorkQueue + WorkQueueStealing = 1

Environment. Needs amdclang++ (prepend /opt/rocm/llvm/bin to PATH) and an
importable `rocisa`. Point PYTHONPATH at a built rocisa, e.g.

  PATH=/opt/rocm/llvm/bin:$PATH \\
  PYTHONPATH=<build>/tensilelite/rocisa \\
  ./streamk_asm_probe.py --logic <...>/aquavanjaram/gfx942/StreamK/<file>.yaml

Example:
  ./streamk_asm_probe.py --logic .../gfx942/StreamK/gfx942_Cijk_Ailk_Bjlk_BBS_BH_UserArgs.yaml \\
      --solution 0 --out ~/pt-data/streamk/asm
"""

import argparse
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TL = REPO / "projects/hipblaslt/tensilelite"

VARIANTS = {
    "base": {},
    "sk5": {"TileProcessingStrategy": "StreamK", "WorkAssignment": "Hybrid"},
    "sk5_ws": {"TileProcessingStrategy": "StreamK", "WorkAssignment": "Hybrid",
               "WorkQueueStealing": 1},
    "sk4": {"TileProcessingStrategy": "StreamK", "WorkAssignment": "DynamicWorkQueue"},
    "sk4_ws": {"TileProcessingStrategy": "StreamK", "WorkAssignment": "DynamicWorkQueue",
               "WorkQueueStealing": 1},
}


def setup_paths():
    for p in (str(TL), str(TL / "tensilelite/Tests"),
              str(TL / "tensilelite/Tests/unit"),
              str(TL / "tensilelite/Tests/unit/characterization/_codegen")):
        if p not in sys.path:
            sys.path.insert(0, p)


def load_solution_states(logic_path):
    """(ProblemType dict, architecture, [solution state dicts]) from a logic YAML."""
    import yaml
    from tensilelite.LibraryIO import fillSolutionDefaults, parseLibraryLogicList
    with open(logic_path) as fh:
        data = yaml.load(fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    if isinstance(data, list):
        data = parseLibraryLogicList(data, str(logic_path))
    defaults = data.get("DefaultSolution") or {}
    states = [fillSolutionDefaults(dict(s), dict(defaults)) for s in data["Solutions"]]
    return data["ProblemType"], data["ArchitectureName"], states


def kernel_cost(asm):
    """(instructions, sgprs, vgprs, lds bytes) read out of the emitted assembly."""
    instrs = 0
    for line in asm.splitlines():
        s = line.strip()
        if not s or s.startswith((".", "//", "/*", ";")) or s.endswith(":"):
            continue
        instrs += 1

    def meta(name):
        m = re.search(rf"\.{name}:\s*(\d+)", asm) or re.search(rf"{name}:\s*(\d+)", asm)
        return int(m.group(1)) if m else None

    return {
        "instructions": instrs,
        "sgpr": meta("sgpr_count") or meta("sgpr_spill_count"),
        "vgpr": meta("vgpr_count"),
        "lds": meta("group_segment_fixed_size"),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--logic", required=True)
    ap.add_argument("--solution", type=int, default=0,
                    help="index into the file's Solutions list")
    ap.add_argument("--variant", action="append", default=None, choices=list(VARIANTS))
    ap.add_argument("--out", default=None, help="directory for the emitted .s files")
    args = ap.parse_args()

    setup_paths()
    from emit_test_helpers import emit_asm
    from toolchain_test_helpers import shared_assembler, shared_full_isa_info_map
    from tensilelite.Common.GlobalParameters import defaultSolution

    assembler = shared_assembler()
    isa_info_map = shared_full_isa_info_map()
    ptype, arch, states = load_solution_states(args.logic)
    state = states[args.solution]
    print(f"# {Path(args.logic).name} solution {args.solution} ({arch})")
    print(f"# shipped policy: StreamK={state.get('StreamK')} "
          f"TPS={state.get('TileProcessingStrategy')} "
          f"WA={state.get('WorkAssignment')} WQS={state.get('WorkQueueStealing')}")
    print(f"# MT {state.get('MacroTile0')}x{state.get('MacroTile1')} "
          f"DepthU {state.get('DepthU')}\n")

    base_cost = None
    print("| variant | accepted | instructions | d(instr) | sgpr | vgpr | lds | note |")
    print("|---|---|---:|---:|---:|---:|---:|---|")
    for name in (args.variant or list(VARIANTS)):
        params = dict(defaultSolution)
        params.update(state)
        params["ProblemType"] = dict(ptype)
        params["AssignedDerivedParameters"] = False
        params["AssignedProblemIndependentDerivedParameters"] = False
        over = VARIANTS[name]
        if over:
            # The canonical pair and the legacy integer must not both be set.
            params.pop("StreamK", None)
            params.pop("StreamKForceDPOnly", None)
            params.update(over)
        try:
            sol, asm = emit_asm(isa_info_map, assembler, params)
        except Exception as exc:  # noqa: BLE001 - report, do not abort the sweep
            print(f"| {name} | error | | | | | | {type(exc).__name__}: {str(exc)[:90]} |")
            continue
        if asm is None:
            reason = sol.get("RejectReason") if hasattr(sol, "get") else ""
            print(f"| {name} | rejected | | | | | | {str(reason)[:90]} |")
            continue
        cost = kernel_cost(asm)
        if name == "base" or base_cost is None:
            base_cost = cost["instructions"]
        delta = cost["instructions"] - base_cost
        print(f"| {name} | yes | {cost['instructions']} | {delta:+d} | {cost['sgpr']} | "
              f"{cost['vgpr']} | {cost['lds']} | |")
        if args.out:
            outdir = Path(os.path.expanduser(args.out))
            outdir.mkdir(parents=True, exist_ok=True)
            (outdir / f"{Path(args.logic).stem}_s{args.solution}_{name}.s").write_text(asm)


if __name__ == "__main__":
    main()
