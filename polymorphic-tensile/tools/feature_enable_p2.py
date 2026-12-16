#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: feature_enable_p2.py <freeze|mklogic|gate|prune|benchargs|analyze> [options]

Phase 2 of notes/feature-enable.md: the guarded short checks of section 6 on real
MI300X (gfx942) / MI355X (gfx950) hardware. CPU only; the GPU runs are driven by
bench/remote/fe2_run.sh on the remote node.

  freeze   Resolve every phase-1 check cell to ONE logic file (the phase-1 check
           CSVs dropped the file column; codex-review found 28/45 gfx942 cells
           matching several files), re-predict it with the corrected model
           (feature_enable.predict_entry, phase-2 corrections) and write the
           frozen prediction table that the measurement is judged against.
           Run this and commit its output BEFORE any timing.

  mklogic  For the frozen cells, emit scoped logic YAMLs: per source logic file,
           the shipped incumbent solution(s) UNCHANGED plus the same solution
           with the Stream-K edit applied (TileProcessingStrategy=StreamK,
           WorkAssignment=StaticGrid; optional Hybrid+WorkQueueStealing), stale
           derived keys dropped (feature_enable.INVALIDATE_ON_POLICY_EDIT).
           ExactLogic maps each cell size to its incumbent.

  gate     CPU validity gate on exactly the solutions mklogic emitted: drive the
           real kernel writer and reject (a) generator rejection, (b) the edit
           silently dropped (resolved policy != requested), (c) empty assembly
           (SGPR overflow). Needs the generator on PYTHONPATH (see
           feature_enable.py header).

  analyze  Join the remote timing CSV with the frozen predictions: per cell
           measured delta (mean_us, min_us), noise floor, verdict vs the
           predicted interval, and the guard decision.

Examples:
  ./feature_enable_p2.py freeze --arch aquavanjaram \
      --checks ../data/feature_enable_checks_gfx942.csv \
      --files-from ~/pt-data/feature-enable-p2/checks942_rerun.csv \
      --out ../data/feature_enable_p2_frozen_gfx942.csv
  ./feature_enable_p2.py mklogic --frozen ../data/feature_enable_p2_frozen_gfx942.csv \
      --out-dir ~/pt-data/feature-enable-p2/logic942
  ./feature_enable_p2.py analyze --frozen ../data/feature_enable_p2_frozen_gfx942.csv \
      --timing ~/pt-data/feature-enable-p2/timing_gfx942.csv \
      --out ../data/feature_enable_p2_measured_gfx942.csv
"""

import argparse
import copy
import csv
import importlib.util
import math
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import feature_enable as fe  # noqa: E402
import streamk_corpus as skc  # noqa: E402

#: rocisa DataType enum (rocisa/rocisa/include/enum.hpp:36-65) -> hipblaslt-bench type.
DTYPE_NAME = {0: "f32_r", 1: "f64_r", 2: "f32_c", 3: "f64_c", 4: "f16_r", 6: "i32_r",
              7: "bf16_r", 8: "i8_r", 10: "xf32_r", 11: "f8_fnuz_r", 12: "bf8_fnuz_r",
              15: "f8_r", 16: "bf8_r"}
#: Mixed 8-bit inputs: (A, B).
DTYPE_MIXED = {13: (11, 12), 14: (12, 11), 17: (15, 16), 18: (16, 15)}


# ---------------------------------------------------------------------------
# freeze
# ---------------------------------------------------------------------------

def _ptype_summary(path):
    """Problem-type fields that decide the hipblaslt-bench arguments."""
    import yaml
    head = []
    with open(path) as fh:
        for line in fh:
            if line.startswith("Solutions:") or line.startswith("- SolutionIndex"):
                break
            head.append(line)
    d = yaml.load("".join(head), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}
    pt = d.get("ProblemType", {}) or {}
    keys = ("DataType", "DataTypeA", "DataTypeB", "DestDataType", "ComputeDataType",
            "TransposeA", "TransposeB", "UseBias", "Activation", "UseScaleAB",
            "UseScaleAlphaVec", "UseScaleCD", "HighPrecisionAccumulate", "GroupedGemm",
            "Gradient", "UseE", "SwizzleTensorA", "SwizzleTensorB", "StridedBatched",
            "ComplexConjugateA", "ComplexConjugateB", "F32XdlMathOp", "SupportUserArgs")
    out = {k: pt.get(k) for k in keys}
    out["CUCount"] = d.get("CUCount")
    return out


def _resolve_candidates(arch, group, M, N, B, K, idx, geom, gsu=None):
    """Logic files of `group` whose entry (M,N,B,K) maps to solution `idx` with
    the phase-1 tile geometry and (when given) the phase-1 stored GSU."""
    root = Path(fe.LOGIC_ROOT) / arch / group
    hits = []
    for f in sorted(root.glob("*.yaml")):
        rec = skc.parse_file(str(f))
        if rec.get("error"):
            continue
        sol = rec["solutions"].get(idx)
        if not sol or (sol["mt0"], sol["mt1"], sol["depthu"]) != geom:
            continue
        if gsu is not None and int(sol["gsu"]) != gsu:
            continue
        for sizes, i in rec["entries"]:
            if i == idx and sizes[:4] == [M, N, B, K]:
                hits.append((f, sizes))
                break
    return hits


def cmd_freeze(args):
    with open(args.checks, newline="") as fh:
        cells = list(csv.DictReader(fh))
    files_from = None
    if args.files_from:
        with open(args.files_from, newline="") as fh:
            files_from = list(csv.DictReader(fh))
        assert len(files_from) == len(cells), "files-from must be the same cell list"
    out = []
    # Identical phase-1 rows are distinct sampled entries whose file was not
    # recorded: the k-th identical row takes the k-th matching file.
    occurrence = defaultdict(int)
    for n, c in enumerate(cells):
        M, N, B, K = (int(c[k]) for k in ("M", "N", "B", "K"))
        idx = int(c["solution"])
        geom = (int(c["mt0"]), int(c["mt1"]), int(c["depthu"]))
        key = tuple(c[k] for k in ("group", "M", "N", "B", "K", "solution", "mt0", "mt1",
                                   "depthu", "gsu"))
        kth = occurrence[key]
        occurrence[key] += 1
        hits = (_resolve_candidates(args.arch, c["group"], M, N, B, K, idx, geom,
                                    gsu=int(c["gsu"])) if not files_from else None)
        if files_from:
            r = files_from[n]
            for k in ("group", "M", "N", "B", "K", "solution"):
                assert r[k] == c[k], (n, k, r[k], c[k])
            f = Path(fe.LOGIC_ROOT) / args.arch / c["group"] / r["file"]
            all_hits = _resolve_candidates(args.arch, c["group"],
                                           M, N, B, K, idx, geom) if args.count_ambiguity else None
            n_match = len(all_hits) if all_hits is not None else ""
            how = "phase-1 checks rerun (identical rows) carried the file"
        else:
            if not hits:
                print(f"cell {n+2}: no file matches", file=sys.stderr)
                continue
            if kth >= len(hits):
                print(f"cell {n+2}: identical row #{kth+1} but only {len(hits)} files",
                      file=sys.stderr)
            f = hits[min(kth, len(hits) - 1)][0]
            n_match = len(hits)
            how = ("unique" if len(hits) == 1 else
                   f"file {min(kth, len(hits) - 1) + 1} of {len(hits)} matching (sorted; "
                   "identical phase-1 rows take successive files); others share size, "
                   "solution index, geometry and GSU")
        rec = skc.parse_file(str(f))
        sol = dict(rec["solutions"][idx])
        occ, wsc = fe._solution_scalar_maps(str(f))
        sol["occupancy"] = occ.get(idx, 1)
        sol["ws_per_elem_c"] = wsc.get(idx)
        bpe_ab, bpe_c, bpe_comp = fe._problem_bytes(str(f))
        cu = fe._cu_for(str(f), args.arch, args.cu)
        p = fe.predict_entry(M, N, B, K, sol, cu, bpe_ab, bpe_c, args.workspace,
                             args.noise_floor, bpe_compute=bpe_comp)
        pt = _ptype_summary(f)
        row = {"cell": n + 2, "arch": args.arch, "group": c["group"], "file": f.name,
               "file_resolution": how, "files_matching": n_match, "cu": cu,
               "M": M, "N": N, "B": B, "K": K, "solution": idx,
               "mt0": geom[0], "mt1": geom[1], "depthu": geom[2], "gsu": sol["gsu"],
               "occupancy": sol["occupancy"], "role": c["role"],
               "p1_stratum": c["stratum"], "p1_predicted_delta": c["predicted_delta"],
               "p1_delta_best": c["delta_best"], "p1_delta_worst": c["delta_worst"]}
        for k in ("gsu_eff", "gsu_auto", "tiles", "iters", "reduction", "ws_bpe",
                  "sk_grid", "dp_waves", "dp_path", "sk_path", "c_fix", "f_split",
                  "stratum", "delta_scaled", "delta_saturated", "delta_best",
                  "delta_worst", "predicted_delta", "band", "confidence", "decision"):
            row[k] = p.get(k, "") if p else ""
        row["restratified"] = "yes" if p and p["stratum"] != c["stratum"] else ""
        for k, v in pt.items():
            row["pt_" + k] = v
        out.append(row)
        print(f"cell {n+2:>3} {f.name[:60]:60} {row['p1_stratum'][:4]:4} -> "
              f"{row['stratum'][:4]:4} best {row['delta_best']} worst {row['delta_worst']}"
              f" grid {row['sk_grid']} tiles {row['tiles']} gsu {row['gsu_eff']}")
    seen = defaultdict(list)
    for r in out:
        seen[(r["group"], r["file"], r["M"], r["N"], r["B"], r["K"],
              r["solution"])].append(r["cell"])
    for r in out:
        dup = seen[(r["group"], r["file"], r["M"], r["N"], r["B"], r["K"], r["solution"])]
        r["duplicate_of"] = dup[0] if dup[0] != r["cell"] else ""
    cols = list(out[0].keys())
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    print(f"wrote {args.out} ({len(out)} cells)")
    return 0


# ---------------------------------------------------------------------------
# mklogic
# ---------------------------------------------------------------------------

#: Keys of the edited variant that identify it; every other key is the incumbent's.
EDIT_TAG = {"sk3": "TPSSK_WASG", "sk5_ws": "TPSSK_WAH_WQS1",
            # phase 3: the dynamic work queue the host always runs dynamic
            # (ContractionSolution.cpp:6705-6706), without and with stealing
            "sk4": "TPSSK_WADWQ", "sk4_ws": "TPSSK_WADWQ_WQS1"}


def _edit_variants(row):
    """Edited arms a manifest row carries (`<v>_index_in_file` columns), in order."""
    return [k[:-len("_index_in_file")] for k in row
            if k.endswith("_index_in_file") and k != "inc_index_in_file"]


def edited_state(state, variant):
    """The shipped incumbent state with the Stream-K edit applied.

    Same rule as feature_enable.edited_params: drop the cached derived keys the
    edit invalidates, then set the policy. Geometry, scheduling and every other
    tuned key are the incumbent's own.
    """
    s = copy.deepcopy(state)
    for k in fe.INVALIDATE_ON_POLICY_EDIT:
        if k not in ("AssignedDerivedParameters",
                     "AssignedProblemIndependentDerivedParameters"):
            s.pop(k, None)
    s.update(fe.VARIANTS[variant])
    # The edited kernel is a different solution: it must not carry the
    # incumbent's SolutionUID (create-library rejects duplicate UIDs per arch).
    s.pop("SolutionUID", None)
    # A GENERATED incumbent caches its assembly symbol in CustomKernel.name
    # (generated: true), and Naming._getName returns that cached name for the
    # kernel: the edit would be emitted under the INCUMBENT's symbol and the
    # loader would resolve it to the incumbent's code (gfx942 cell 7, phase 2).
    # Handwritten kernels (generated false/absent) keep their metadata: their
    # edits are caught as edit-inert and pruned.
    ck = s.get("CustomKernel")
    if isinstance(ck, dict) and ck.get("generated"):
        s.pop("CustomKernel")
    s["AssignedDerivedParameters"] = False
    s["AssignedProblemIndependentDerivedParameters"] = False
    return s


def cmd_mklogic(args):
    import yaml
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    dumper = getattr(yaml, "CSafeDumper", yaml.SafeDumper)
    with open(args.frozen, newline="") as fh:
        cells = [r for r in csv.DictReader(fh) if not r.get("duplicate_of")]
    by_file = defaultdict(list)
    for r in cells:
        by_file[(r["arch"], r["group"], r["file"])].append(r)
    outdir = Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    manifest = []
    variants = args.variant or ["sk3"]
    # Two groups can ship a logic file with the same base name (Equality vs
    # GridBased, gfx950 vs gfx950_id75a3); one scoped file per (group, file)
    # or the later one silently overwrites the earlier one.
    nbase = defaultdict(int)
    for (_, _, fname) in by_file:
        nbase[fname] += 1

    def out_name(group, fname):
        if nbase[fname] > 1:
            return f"PTFE_{group.replace('/', '_')}_{fname}"
        return f"PTFE_{fname}"

    for (arch, group, fname), rs in sorted(by_file.items()):
        src = Path(fe.LOGIC_ROOT) / arch / group / fname
        with open(src) as fh:
            data = yaml.load(fh, Loader=loader)
        assert isinstance(data, dict), f"{src}: legacy list format not handled"
        sols = {int(s.get("SolutionIndex", i)): s for i, s in enumerate(data["Solutions"])}
        sizes_of = {}
        for sz, val in data["ExactLogic"]:
            sizes_of.setdefault((tuple(sz[:4]), int(val[0])), sz)
        new_sols, exact = [], []
        nxt = 0
        for idx in sorted({int(r["solution"]) for r in rs}):
            inc = copy.deepcopy(sols[idx])
            inc["SolutionIndex"] = nxt
            new_sols.append(inc)
            inc_new = nxt
            nxt += 1
            var_new = {}
            for v in variants:
                e = edited_state(sols[idx], v)
                e["SolutionIndex"] = nxt
                new_sols.append(e)
                var_new[v] = nxt
                nxt += 1
            for r in rs:
                if int(r["solution"]) != idx:
                    continue
                key = (int(r["M"]), int(r["N"]), int(r["B"]), int(r["K"]))
                sz = sizes_of.get((key, idx), list(key))
                exact.append([list(sz), [inc_new, 1.0]])
                manifest.append({"cell": r["cell"], "arch": arch, "group": group,
                                 "src_file": fname, "out_file": out_name(group, fname),
                                 "src_solution": idx, "inc_index_in_file": inc_new,
                                 **{f"{v}_index_in_file": var_new[v] for v in variants},
                                 "size": " ".join(map(str, sz))})
        out = {k: v for k, v in data.items() if k not in ("Solutions", "ExactLogic")}
        out["Solutions"] = new_sols
        out["ExactLogic"] = exact
        dst = outdir / out_name(group, fname)
        with open(dst, "w") as fh:
            yaml.dump(out, fh, Dumper=dumper, default_flow_style=None, sort_keys=False,
                      width=1 << 20)
        print(f"{dst.name}: {len(new_sols)} solutions, {len(exact)} entries")
    with open(outdir / "manifest.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(manifest[0].keys()))
        w.writeheader()
        w.writerows(manifest)
    print(f"wrote {outdir/'manifest.csv'} ({len(manifest)} cells)")
    return 0


# ---------------------------------------------------------------------------
# gate
# ---------------------------------------------------------------------------

def _assemble(asm, arch):
    """'' if the assembly assembles for `arch`, else the first assembler error."""
    import subprocess
    import tempfile
    cxx = "/opt/rocm/bin/amdclang++"
    with tempfile.TemporaryDirectory() as td:
        src, obj = Path(td) / "k.s", Path(td) / "k.o"
        src.write_text(asm)
        p = subprocess.run([cxx, "-x", "assembler", "--target=amdgcn-amd-amdhsa",
                            "-mcode-object-version=4", "-c", f"-mcpu={arch}",
                            "-mwavefrontsize64", str(src), "-o", str(obj)],
                           capture_output=True, text=True)
        if p.returncode != 0:
            errs = [l for l in p.stderr.splitlines() if "error" in l]
            return " | ".join(errs[:2]) or p.stderr[:200]
    return ""


def cmd_gate(args):
    fe._setup_generator_paths()
    from emit_test_helpers import emit_asm
    from toolchain_test_helpers import shared_assembler, shared_full_isa_info_map
    assembler, isa = shared_assembler(), shared_full_isa_info_map()
    rows = []
    for f in sorted(Path(args.logic_dir).glob("PTFE_*.yaml")):
        ptype, arch, states = fe.load_states(f)
        for st_ in states:
            i = int(st_["SolutionIndex"])
            want = {k: st_.get(k) for k in ("TileProcessingStrategy", "WorkAssignment",
                                             "WorkQueueStealing")
                    if st_.get("AssignedDerivedParameters") is False}
            p = fe.edited_params(st_, ptype, None)
            row = {"file": f.name, "index_in_file": i,
                   "requested_tps": st_.get("TileProcessingStrategy"),
                   "requested_wa": st_.get("WorkAssignment")}
            try:
                sol, asm = emit_asm(isa, assembler, p)
            except Exception as exc:  # noqa: BLE001
                row.update(status="error", note=f"{type(exc).__name__}: {str(exc)[:160]}")
                rows.append(row)
                print(row)
                continue
            if asm is None:
                row.update(status="rejected", note=str(sol.get("RejectReason"))[:160])
            elif want and any(want.get(k) is not None and sol.get(k) != want[k]
                              for k in ("TileProcessingStrategy", "WorkAssignment",
                                        "WorkQueueStealing")):
                row.update(status="edit-dropped",
                           note=f"resolved TPS={sol.get('TileProcessingStrategy')} "
                                f"WA={sol.get('WorkAssignment')} "
                                f"WQS={sol.get('WorkQueueStealing')} GSU={sol.get('GlobalSplitU')}")
            elif not asm.strip():
                row.update(status="empty", note="empty assembly (e.g. SGPR overflow)")
            elif (aerr := _assemble(asm, arch)):
                # Fourth failure mode (phase 2): text is emitted, Valid=True, but
                # the assembler rejects it (e.g. a dangling s[sgprGSU] after the
                # edit forced GSU=0). Only assembling catches it.
                row.update(status="asm-error", note=aerr[:200])
            else:
                c = fe.kernel_cost(asm)
                row.update(status="ok", note="", resolved_tps=sol.get("TileProcessingStrategy"),
                           resolved_wa=sol.get("WorkAssignment"),
                           gsu_out=sol.get("GlobalSplitU"),
                           kernel=(sol.get("CustomKernel") or {}).get("name", "")
                           if isinstance(sol.get("CustomKernel"), dict) else "",
                           asm_lines=c["instructions"], sgpr=c["sgpr"], vgpr=c["vgpr"],
                           lds=c["lds"])
            rows.append(row)
            print(f"{f.name[:70]:70} {i:>3} {row['requested_tps']!s:8} {row['status']:12} "
                  f"{row.get('note','')[:80]}")
    cols = ["file", "index_in_file", "requested_tps", "requested_wa", "status",
            "resolved_tps", "resolved_wa", "gsu_out", "asm_lines", "sgpr", "vgpr",
            "lds", "kernel", "note"]
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    bad = [r for r in rows if r["status"] != "ok"]
    print(f"wrote {args.out}: {len(rows)} solutions, {len(bad)} failed the gate")
    return 0


def cmd_names(args):
    """Expected solution name of every built solution (identity for fe2_run.py).

    The name is what the library reports at run time (getSolutionNameMin of the
    re-derived state, which is how LibraryIO reloads AssignedDerivedParameters=
    False states); a stored SolutionNameMin can be stale. Rows: file,
    index_in_file, name. Fails (exit 1) if two built solutions share a name.
    """
    fe._setup_generator_paths()
    from tensilelite.SolutionStructs.Naming import getSolutionNameMin
    from tensilelite.SolutionStructs.Solution import Solution
    from toolchain_test_helpers import shared_assembler, shared_full_isa_info_map
    assembler, isa = shared_assembler(), shared_full_isa_info_map()
    rows = []
    for f in sorted(Path(args.logic_dir).glob("PTFE_*.yaml")):
        ptype, arch, states = fe.load_states(f)
        for st_ in states:
            p = fe.edited_params(st_, ptype, None)
            sol = Solution(p, False, True, False, assembler, isa)
            rows.append({"file": f.name, "index_in_file": int(st_["SolutionIndex"]),
                         "valid": bool(sol.get("Valid")),
                         "name": getSolutionNameMin(sol, False)})
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "index_in_file", "valid", "name"])
        w.writeheader()
        w.writerows(rows)
    seen = defaultdict(list)
    for r in rows:
        seen[r["name"]].append(f"{r['file']}:{r['index_in_file']}")
    dup = {k: v for k, v in seen.items() if len(v) > 1}
    print(f"wrote {args.out}: {len(rows)} solutions, {len(dup)} duplicated names")
    for k, v in dup.items():
        print("  DUP", k[:90], v)
    return 1 if dup else 0


# ---------------------------------------------------------------------------
# analyze
# ---------------------------------------------------------------------------

def _gmean(xs):
    xs = [x for x in xs if x and x > 0]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float("nan")


def _expected_names(logic_dir, names_csv):
    """cell -> {arm: expected built solution name} from the manifest + names table."""
    with open(Path(logic_dir) / "manifest.csv", newline="") as fh:
        man = list(csv.DictReader(fh))
    with open(names_csv, newline="") as fh:
        names = {(r["file"], int(r["index_in_file"])): r["name"] for r in csv.DictReader(fh)}
    out = {}
    for r in man:
        arms = [k[:-len("_built_index")] for k in r if k.endswith("_built_index")]
        out[int(r["cell"])] = {
            v: names[(r["out_file"], int(r[f"{v}_built_index"]))]
            for v in arms if (r.get(f"{v}_built_index") or "") != ""
            and (r["out_file"], int(r[f"{v}_built_index"])) in names}
    return out


def _ident(name):
    """fe2_run.ident: the solution name without the leaked K<n> token."""
    return "_".join(t for t in (name or "").split("_") if not re.fullmatch(r"K\d", t))


#: Solution-name tokens that are run-time dispatch arguments, not kernel code:
#: the kernel name omits them (Naming.py _getName, ignoreInternalArgs).
_DISPATCH_TOKENS = re.compile(r"^(WGM\d+|WGMXCCGn?\d+|SU\d+|SUM\d+|SUS\d+|GSUC\d+|"
                              r"GSUWGMRR\d+)$")


def _kernel_ident(name):
    return "_".join(t for t in _ident(name).split("_") if not _DISPATCH_TOKENS.match(t))


def _launched_ok(run_dir, cell, arm, expected):
    """1/0: the kernel the Stream-K launch summary names for `arm` is the expected
    solution's kernel; '' when the log has no summary for that arm."""
    f = Path(run_dir) / "logs" / f"cell{cell}.log"
    if not f.exists():
        return ""
    txt = f.read_text(errors="replace")
    m = re.search(rf"## summary {arm} rc=\S+\n(.*?)(?=\n## |\Z)", txt, re.S)
    if not m:
        return ""
    k = re.search(r"LAUNCH SUMMARY\s+kernel='([^']+)'", m.group(1))
    return "" if not k else int(_kernel_ident(k.group(1)) == _kernel_ident(expected))


def _load_run(d):
    """(meta by cell, times[cell][arm][block] -> [us], positions, raw rows by cell).

    Malformed timing rows (non-integer cell/block/pos, non-finite us) are kept in
    the raw rows with `_bad` set, so the cell is rejected instead of the row being
    silently skipped."""
    d = Path(d)
    meta = {}
    with open(d / "meta.csv", newline="") as fh:
        rd = csv.DictReader(fh)
        dup_cols = len(set(rd.fieldnames or [])) != len(rd.fieldnames or [])
        for r in rd:
            c = _int(r.get("cell"))
            if c is None:
                continue
            if c in meta:      # two records for one cell: neither is trusted
                r = dict(r, status="invalid: duplicate meta records")
            if dup_cols:       # csv keeps the LAST of two same-named columns
                r = dict(r, status="invalid: meta.csv repeats a column")
            meta[c] = r
    t = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    pos = defaultdict(dict)
    raw = defaultdict(list)
    last = {}
    with open(d / "timing.csv", newline="") as fh:
        rd = csv.DictReader(fh)
        # exactly fe2_run.py's columns: a repeated column hides one of its values
        hdr_bad = (None if rd.fieldnames == _TIME_COLS
                   else f"timing.csv header {rd.fieldnames} is not {_TIME_COLS}")
        for r in rd:
            if hdr_bad:
                c = _int(r.get("cell"))
                if c is not None:
                    raw[c].append(dict(r, _bad=hdr_bad))
                continue
            try:
                c, b, p_ = int(r["cell"]), int(r["block"]), int(r["pos"])
                u = float(r["us"])
            except (KeyError, TypeError, ValueError):
                c = _int(r.get("cell"))
                if c is not None:
                    raw[c].append(dict(r, _bad="malformed row"))
                continue
            raw[c].append(r)
            # the driver writes each cell's slots in (block, pos) order; any other
            # serialization was edited after the run (codex-review-2 round 21)
            if c in last and (b, p_) <= last[c]:
                raw[c].append(dict(r, _bad="timing rows not in (block, pos) order"))
            last[c] = (b, p_)
            t[c][r["arm"]][b].append((p_, u))
            if (b, p_) in pos[c]:
                raw[c].append(dict(r, _bad=f"duplicate slot block {b} pos {p_}"))
            pos[c][(b, p_)] = r["arm"]
            pos[c].setdefault(("iters", b), []).append(r.get("iters", ""))
    # each block's calls of an arm by position, so a pair never depends on file order
    for c in t:
        for arm in t[c]:
            for b in t[c][arm]:
                t[c][arm][b] = [u for _, u in sorted(t[c][arm][b])]
    for c, mm in meta.items():
        mm["_dir"] = str(d)
    return meta, t, pos, raw


_DRIVER = []


def _driver():
    """bench/remote/fe2_run.py, whose parsers re-check the logged bench output:
    next to this file (a flat copy) or in the repository layout."""
    if not _DRIVER:
        for cand in (HERE / "fe2_run.py", HERE.parent / "bench" / "remote" / "fe2_run.py"):
            if cand.exists():
                spec = importlib.util.spec_from_file_location("fe2_run_for_analyze", cand)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                _DRIVER.append(mod)
                break
        else:
            raise SystemExit("fe2_run.py not found (needed to re-check the logs)")
    return _DRIVER[0]


def _log_sections(path):
    """[(header, body)] of a fe2_run cell log (sections start with '## '), or None."""
    path = Path(path)
    if not path.exists():
        return None
    out, head, body, pre = [], None, [], []
    for line in path.read_text(errors="replace").splitlines():
        if line.startswith("## "):
            if head is not None:
                out.append((head, "\n".join(body)))
            head, body = line[3:], []
        elif head is not None:
            body.append(line)
        elif line.strip():
            pre.append(line)
    if head is not None:
        out.append((head, "\n".join(body)))
    if pre:
        # fe2_run writes nothing before its first section (codex-review-2 round 56)
        out.insert(0, ("(text before the first section)", "\n".join(pre)))
    return out


#: timing.csv columns fe2_run.py writes, in this order (a repeated, renamed or
#: extra column is an edited file; codex-review-2 round 37)
_TIME_COLS = ["cell", "arm", "block", "pos", "us", "iters", "index", "uid"]
#: result-row columns that measure the call; every other column describes the
#: problem and the call settings and must be the same in all of a cell's calls
_PERF_COLS = {"hipblaslt-Gflops", "hipblaslt-GB/s", "us", "CPU-Gflops", "CPU-us",
              "norm_error", "atol", "rtol"}


#: producer versions this reducer knows, canonical spelling only: a newer, unknown or
#: zero-padded version is not evidence of any contract (codex-review-2 round 56)
_KNOWN_GUARDS = {"fail-closed-v3": 3, "fail-closed-v4": 4, "fail-closed-v5": 5, "fail-closed-v6": 6}


def _guard_version(mm):
    return _KNOWN_GUARDS.get(mm.get("guard") or "", 0)


def _schedule(names, repeats):
    """[(block, pos, arm)] of fe2_run.py main's interleave: even blocks
    A B .. Z Z .. B A, odd blocks B .. Z A A Z .. B."""
    out = []
    for b in range(repeats):
        order = (names + names[::-1] if b % 2 == 0
                 else names[1:] + [names[0], names[0]] + names[1:][::-1])
        out += [(b, p_, a_) for p_, a_ in enumerate(order)]
    return out


def _recheck(drv, rc, body, want, problem, validate=False, summary=None):
    """fe2_run.check_call replayed on a logged call (its stdout and stderr are
    logged together): (us, '') or (None, why)."""
    if rc != 0:
        return None, f"rc={rc}"
    why = drv.summary_mismatch(body, summary)
    if why:
        return None, why
    row, problems = drv.parse_result(body, "")
    if problems:
        return None, problems[0]
    p = drv.row_problems(row, problem, validate)
    if p:
        return None, p[0]
    why = drv.check_listing(rc, body, want)
    return (None, why) if why else (float(row["us"]), "")


def _cell_problem(drv, mm, fr, cells_args, ref_row):
    """(problem, why): the result-row values the cell's own arguments imply
    (meta.csv `args` from fail-closed-v6, else --cells), plus the call settings of
    meta's `common`; without arguments, the frozen M/N/K/B and the incumbent probe
    row's other problem columns (every logged row must then equal that row)."""
    embedded = (mm.get("args") or "").split()
    supplied = ((cells_args or {}).get(_int(mm.get("cell"))) or "").split()
    if embedded and supplied and embedded != supplied:
        # an external declaration that disagrees is a contradiction, not a fallback
        # (codex-review-2 round 56: K, transpose, input type, swizzle)
        return None, "the supplied --cells arguments differ from the run's embedded ones"
    args = embedded or supplied
    common = (mm.get("common") or "").split()
    size = [str(fr.get(x, "")) for x in ("M", "N", "K", "B")]
    if args:
        pr, miss = drv.problem_from_args(args)
        if miss:
            return None, "cell args lack " + ",".join(miss)
        pr.update(drv.call_settings(args + common))
        if [pr[k] for k in ("m", "n", "k", "batch_count")] != size:
            return None, "cell args are not the frozen cell's size"
        return pr, ""
    if not ref_row:
        return None, "no incumbent result row to take the problem from"
    pr = {k: v for k, v in ref_row.items() if k not in _PERF_COLS}
    pr.update({"m": size[0], "n": size[1], "k": size[2], "batch_count": size[3]})
    pr.update(drv.call_settings(common))
    return pr, ""


#: logic-file architecture names (tensilelite/Common/Architectures.py) to device names
_LOGIC_ARCH = {"aquavanjaram": "gfx942", "gfx950": "gfx950", "gfx942": "gfx942"}


def _row_bytes(row):
    """Bytes the bench's GB/s implies, from its two rates of the same time:
    GB/s / Gflops = (bytes / 2^30) / (flops / 1e9); None without both."""
    try:
        gbs, gfl = float(row["hipblaslt-GB/s"]), float(row["hipblaslt-Gflops"])
    except (KeyError, TypeError, ValueError):
        return None
    return gbs / gfl if gfl > 0 and gbs > 0 else None


#: launch-summary fields fe2_run copies into meta.csv per arm; they must equal the
#: logged summary (a meta edit is not evidence of a launch)
_SUMMARY_META = ("requested", "effective", "reduction", "isDynamic", "selected", "final",
                 "changedBy", "tiles", "skTiles", "skSplit", "totalItems", "partials",
                 "allocated", "required", "given", "dpOnly", "numQueues",
                 "dynamicPartialsSlots", "fixedGrid", "workspaceDPFallback",
                 "treeBoundsFallback", "ideal", "forceDPOnly", "source", "strategy",
                 "clusterDPMulticast", "streamKDP", "n_summaries")


def _bind_log(run_dir, cell, mm, arm_list, exp, rows, fr=None, min_guard=5, cells_args=None):
    """(bindings, [(arm or None, problem)], probes, problem): every arm's identity as
    the bench printed it in the cell's log -- the single listing of its summary
    call (index, UID, name, kernel) -- joined to meta.csv, to the discovery
    listing, to every timing row and one-to-one, in order, to the logged accepted
    slots. A problem tagged with an arm concerns that arm only (the incumbent's
    concern every edit); None concerns the whole cell.

    fail-closed-v5 and later (codex-review-2 round 37): the producer version must
    be at least min_guard; the log must be EXACTLY one successful discovery, one
    summary call per arm, one validation call per arm (none when meta says every
    arm was skipped for size), then the scheduled slots in order -- an extra
    failed discovery or rejected slot, a reordered or missing line, rejects the
    cell. Every logged call is replayed (fe2_run.check_call: one listing equal to
    meta's identity, one result row of the cell's problem and call settings, no
    failure text) and must agree with meta's probe_ok; the edits' launch summaries
    are re-checked (summary_problems, dynamic_bytes_problems) and must equal meta's
    copies; every row's problem columns must be the same and its two rates must
    imply the same bytes."""
    drv = _driver()
    fr = fr or {}
    secs = _log_sections(Path(run_dir) / "logs" / f"cell{cell}.log")
    if secs is None:
        return {}, [(None, f"no log for cell {cell}")], {}, None
    p, bind, probes = [], {}, {}
    ver = _guard_version(mm)
    if ver < min_guard:
        p.append((None, f"producer {mm.get('guard') or 'unversioned'!r} is unknown, "
                        f"non-canonical or below fail-closed-v{min_guard}"))
    discs = [(h, b) for h, b in secs if h.startswith("discover")]
    if len(discs) != 1 or discs[0][0] != "discover rc=0":
        p.append((None, f"{len(discs)} discovery sections, not one successful one"))
    disc = [b for h, b in discs if h == "discover rc=0"]
    # the cell's problem: its arguments, else the frozen size and the incumbent row
    inc_sum = [b for h, b in secs if re.fullmatch(r"summary inc rc=\S+", h)]
    ref_row = drv.parse_result(inc_sum[0], "")[0] if len(inc_sum) == 1 else None
    problem, why = _cell_problem(drv, mm, fr, cells_args, ref_row)
    if problem is None:
        p.append((None, f"no problem to replay the calls against ({why})"))
    rows_seen = []
    if disc and problem is not None:
        # discovery prints one result block per supported solution, then the winner's
        # again; each block (with the call's preamble) must replay as the cell's problem
        parts = re.split(r"(?m)^(?=\[\d+\]:)", disc[0])
        blocks = [b for b in parts[1:] if re.match(r"\[\d+\]:", b)]
        if not blocks:
            p.append((None, "discovery call: no result row"))
        for blk in blocks:
            # the driver's row parser reads a single call's "[0]:" header
            drow, dprob = drv.parse_result(parts[0] + re.sub(r"^\[\d+\]:", "[0]:", blk), "")
            if dprob or not drow:
                p.append((None, f"discovery call: {dprob[0] if dprob else 'no result row'}"))
                break
            rp = drv.row_problems(drow, problem, False)
            if rp:
                p.append((None, f"discovery result row: {rp[0]}"))
                break
            rows_seen.append(("discover", drow))
    archs = sorted(set(re.findall(r"(?m)^Device ID \d+ : .*?\b(gfx[0-9a-f]+)", "\n".join(b for _, b in secs))))
    if fr.get("arch") is not None and archs != [_LOGIC_ARCH.get(fr.get("arch"), fr.get("arch"))]:
        p.append((None, f"device {archs} is not the frozen row's arch {fr.get('arch')!r}"))
    if any(h.startswith("time ") and b.strip() for h, b in secs):
        p.append((None, "a timing receipt carries text (fe2_run writes only its header)"))
    for arm in arm_list:
        hs = [(h, b) for h, b in secs if re.fullmatch(rf"summary {re.escape(arm)} rc=\S+", h)]
        if len(hs) != 1:
            p.append((arm, f"{arm}: {len(hs)} summary calls in the log"))
            continue
        h, body = hs[0]
        if h != f"summary {arm} rc=0":
            p.append((arm, f"{arm}: logged summary call {h.split()[-1]}"))
        ls, lp = drv.parse_listings_strict(body)
        if lp or len(ls) != 1:
            p.append((arm, f"{arm}: logged summary call has {len(ls)} listings "
                           f"{('(' + lp[0] + ')') if lp else ''}"))
            continue
        got = bind[arm] = ls[0]
        if str(got["index"]) != str(mm.get(f"{arm}_index", "")).strip():
            p.append((arm, f"{arm}: meta index {mm.get(f'{arm}_index', '')!r} != logged {got['index']}"))
        if not got["uid"] or got["uid"] != mm.get(f"{arm}_uid", ""):
            p.append((arm, f"{arm}: meta UID {mm.get(f'{arm}_uid', '')!r} != logged {got['uid']!r}"))
        if not (_ident(got["name"]) and _ident(got["name"]) == _ident(exp.get(arm, ""))):
            p.append((arm, f"{arm}: logged solution name is not the expected one"))
        if not drv.kernel_matches(got["kernel"], exp.get(arm, "")):
            p.append((arm, f"{arm}: logged kernel symbol is not the expected solution's"))
        if mm.get(f"{arm}_symbol", "") != got["kernel"]:
            p.append((arm, f"{arm}: meta kernel symbol is not the logged one"))
        fields, sp = drv.parse_sk_summary_strict(body)
        probes[arm] = fields
        if problem is not None:
            want = {"index": _int(mm.get(f"{arm}_index")), "name": exp.get(arm, ""),
                    "uid": mm.get(f"{arm}_uid", ""), "kernel": mm.get(f"{arm}_symbol", "")}
            _, why = _recheck(drv, _int(h.split("rc=")[1]), body, want, problem)
            if why:
                p.append((arm, f"{arm}: logged summary call fails its replay ({why})"))
            if str(mm.get(f"{arm}_probe_ok", "")) != "1":
                p.append((arm, f"{arm}: probe_ok {mm.get(f'{arm}_probe_ok', '')!r} in meta"))
            row_ = drv.parse_result(body, "")[0]
            if row_:
                rows_seen.append((f"summary {arm}", row_))
        if arm != "inc":
            sp = list(sp) + ((drv.summary_problems(fields)
                              + drv.dynamic_bytes_problems(fields, problem or {}))
                             if fields.get("n_summaries") == 1
                             else [f"{fields.get('n_summaries', 0)} launch summaries"])
            if fields.get("kernel") != got["kernel"]:
                sp.append("summary kernel is not the listed one")
            if sp:
                p.append((arm, f"{arm}: logged launch summary: {sp[0]}"))
            keys = (set(_SUMMARY_META) | set(fields)) - {"kernel"}
            diff = sorted(k for k in keys if str(mm.get(f"{arm}_{k}", "")) != str(fields.get(k, "")))
            if mm.get(f"{arm}_launched", "") != fields.get("kernel", ""):
                diff.append("launched")
            if diff:
                p.append((arm, f"{arm}: meta summary fields differ from the log ({', '.join(diff[:4])})"))
        elif fields.get("n_summaries") or sp:
            p.append((arm, "inc: the incumbent's call printed a Stream-K launch summary"))
    ids = [(b_["index"], b_["uid"]) for b_ in bind.values()]
    if len({i for i, _ in ids}) != len(ids) or len({u for _, u in ids}) != len(ids):
        p.append((None, "two arms share a logged index or UID"))
    if disc and "inc" in bind:
        ls, lp = drv.parse_listings_strict(disc[0])
        hit = [x for x in ls if x["index"] == bind["inc"]["index"]]
        if lp or not hit or any((x["uid"], x["kernel"]) != (bind["inc"]["uid"], bind["inc"]["kernel"])
                                for x in hit):
            p.append((None, "incumbent binding differs from the discovery listing"))
    for r in rows:
        a_ = r.get("arm")
        if r.get("_bad") or a_ not in bind:
            continue
        if (str(r.get("index", "")) != str(bind[a_]["index"]) or r.get("uid") != bind[a_]["uid"]):
            p.append((None, f"{a_}: timing rows carry an index/UID the log does not"))
            break
    if ver >= 5:
        # exact framing: discovery, summaries, validations, then the schedule
        heads = [h for h, _ in secs]
        vstates = [mm.get(f"{a_}_valid", "") for a_ in arm_list]
        pats = ["discover rc=0"] + [rf"summary {re.escape(a_)} rc=-?\d+" for a_ in arm_list]
        if any(v == "skipped(size)" for v in vstates) and not all(
                v == "skipped(size)" for v in vstates):
            p.append((None, "validation skipped for size on some arms only"))
        if not all(v == "skipped(size)" for v in vstates):
            pats += [rf"validate {re.escape(a_)} rc=-?\d+" for a_ in arm_list]
        sched = _schedule(arm_list, _int(mm.get("repeats")) or 0) if arm_list else []
        pats += [rf"time {re.escape(a_)} b{b} p{q} ok index=\d+ uid=\S+ us=\S+"
                 for b, q, a_ in sched]
        if len(heads) != len(pats) or not all(re.fullmatch(x, h) for x, h in zip(pats, heads)):
            p.append((None, "log sections are not exactly one discovery, one summary and one "
                            "validation per arm, then the scheduled slots in order"))
        logged = []
        for h in heads:
            m = re.fullmatch(r"time (\S+) b(\d+) p(\d+) ok index=(\d+) uid=(\S+) us=(\S+)", h)
            if m:
                try:
                    logged.append((m.group(1), int(m.group(2)), int(m.group(3)), m.group(4),
                                   m.group(5), float(m.group(6))))
                except ValueError:
                    logged.append(None)
        try:
            saved = [(r["arm"], int(r["block"]), int(r["pos"]), str(r["index"]), r["uid"],
                      float(r["us"])) for r in rows if not r.get("_bad")]
        except (KeyError, TypeError, ValueError):
            saved = None
        # in file order: the CSV is the logged slots, one to one, in the same order
        if saved is None or saved != logged or any(r.get("_bad") for r in rows):
            p.append((None, "timing rows differ from the slots logged by the driver"))
    # every logged call of the cell is the same problem, and implies the same bytes
    for h, body in secs:
        if h.startswith("validate "):
            row_ = drv.parse_result(body, "")[0]
            if row_:
                rows_seen.append((h, row_))
    if rows_seen:
        desc = [{k: v for k, v in r_.items() if k not in _PERF_COLS} for _, r_ in rows_seen]
        if any(d_ != desc[0] for d_ in desc):
            p.append((None, "the logged calls are not all the same problem and settings"))
        by = [_row_bytes(r_) for _, r_ in rows_seen]
        if any(x is None for x in by) or max(by) > min(by) * (1 + 1e-4):
            p.append((None, "the logged calls' GB/s and Gflops imply different bytes"))
    return bind, p, probes, problem


def _validation_problems(run_dir, cell, vm, arm_list, bind, probes=None, problem=None):
    """[(arm, problem)] binding a validation record (meta row vm of run_dir) to the
    arms' logged identities and payloads: for each arm whose result is pass/FAIL,
    exactly one logged validation call of matching rc whose single listing is the
    arm's binding (index, UID, name, kernel); the call is replayed
    (fe2_run.check_call with validate) and must give the same status as meta,
    and its parsed norm_error must equal meta's (codex-review-2 round 37). A
    size skip must have no validation call."""
    drv = _driver()
    secs = _log_sections(Path(run_dir) / "logs" / f"cell{cell}.log")
    if secs is None:
        return [(None, f"validation record without its log ({run_dir})")]
    p = []
    for arm in arm_list:
        v = vm.get(f"{arm}_valid", "")
        vs = [(h, b) for h, b in secs if re.fullmatch(rf"validate {re.escape(arm)} rc=\S+", h)]
        if v == "skipped(size)":
            if vs:
                p.append((arm, f"{arm}: skipped(size) in meta but the log has a validation call"))
            continue
        if len(vs) != 1:
            p.append((arm, f"{arm}: {len(vs)} logged validation calls for {v!r}"))
            continue
        h, body = vs[0]
        rc = _int(h.split("rc=")[1])
        if v in ("pass", "FAIL") and h.split("rc=")[1] != ("0" if v == "pass" else "2"):
            p.append((arm, f"{arm}: logged validation {h.split()[-1]} contradicts {v}"))
        ls, lp = drv.parse_listings_strict(body)
        if (lp or len(ls) != 1 or arm not in bind or any(
                ls[0][k] != bind[arm][k] for k in ("index", "uid", "name", "kernel"))):
            p.append((arm, f"{arm}: validation listing is not the arm's logged binding"))
        if problem is None or rc is None:
            p.append((arm, f"{arm}: validation call cannot be replayed"))
            continue
        if rc == 2:
            got = "FAIL"
        elif rc != 0:
            got = f"rc={rc}"
        else:
            want = {"index": _int(vm.get(f"{arm}_index")), "name": (bind.get(arm) or {}).get("name", ""),
                    "uid": vm.get(f"{arm}_uid", ""), "kernel": vm.get(f"{arm}_symbol", "")}
            _, why = _recheck(drv, rc, body, want, problem, validate=True,
                              summary=(probes or {}).get(arm, {}))
            got = "pass" if not why else f"invalid output ({why})"[:200]
        if got != v:
            p.append((arm, f"{arm}: meta validation {v!r} but the logged call replays as {got!r}"))
        if drv.parse_norm(body) != vm.get(f"{arm}_norm_error", ""):
            p.append((arm, f"{arm}: meta norm_error differs from the logged result"))
    return p


#: Effective work assignment the host must report for each edited arm
#: (ContractionSolution.cpp:6705-6706 reports only StaticGrid / DynamicWorkQueue).
WANT_EFFECTIVE = {"sk3": "StaticGrid", "sk4": "DynamicWorkQueue",
                  "sk4_ws": "DynamicWorkQueue", "sk5_ws": "DynamicWorkQueue"}


def _slot_problems(mm, arm_list, raw, repeats):
    """Reasons the cell's timing slots do not form exactly the declared run
    (fail closed): every row well formed, with the arm's index and UID, one
    positive bench iteration count equal to meta's, blocks exactly 0..R-1 with
    two calls per arm, and counts equal to meta's and to 2 x arms x R."""
    bad = sorted({r["_bad"] for r in raw if r.get("_bad")})
    want_n = 2 * len(arm_list) * repeats
    n_meta, n_exp = _int(mm.get("n_timings")), _int(mm.get("n_timings_expected"))
    if n_meta != want_n or n_exp != want_n or len(raw) != want_n:
        bad.append(f"slot counts meta {mm.get('n_timings')}/{mm.get('n_timings_expected')}, "
                   f"rows {len(raw)}, expected {want_n}")
    it = _int(mm.get("iters"))
    if it is None or it <= 0 or any(_int(r.get("iters")) != it for r in raw if not r.get("_bad")):
        bad.append("bench iteration count not one positive value equal to meta")
    blocks = defaultdict(lambda: defaultdict(int))
    for r in raw:
        if r.get("_bad"):
            continue
        if r["arm"] not in arm_list:
            bad.append(f"unexpected arm {r['arm']}")
            continue
        if (r.get("index", "") != mm.get(f"{r['arm']}_index", "")
                or not r.get("uid") or r.get("uid") != mm.get(f"{r['arm']}_uid")):
            bad.append(f"{r['arm']} slot index/UID differs from the identity step")
        blocks[int(r["block"])][r["arm"]] += 1
    if set(blocks) != set(range(repeats)) or any(
            blocks[b][a_] != 2 for b in blocks for a_ in arm_list):
        bad.append("blocks are not exactly 0..R-1 with two calls per arm")
    return sorted(set(bad))


def _contrast(ref, ed, nb, min_floor):
    """Edit vs reference over ABBA blocks 0..nb-1, each block holding the two calls
    of each arm in position order. mean_d / min_d pool all calls; ref_null and
    edit_null are the largest |second/first - 1| of either arm's own pair (A/A and
    S/S nulls); floor = max(min_floor, ref_null) judges the prediction, gfloor =
    max(floor, edit_null) the enable. blocks are per-block deltas, loo_worst the
    worst pooled delta without any one block, even / odd the pooled deltas of the
    two block orders (the interleave puts the arms at different positions in
    them). consistent: every block, every leave-one-out and both orders faster
    than gfloor; order_sensitive: the orders disagree by more than 2 x gfloor or
    one of them is not faster while the other is."""
    def pooled(bs):
        bs = list(bs)
        return (st.mean([u for b in bs for u in ed[b]])
                / st.mean([u for b in bs for u in ref[b]]) - 1.0)
    r = [u for b in range(nb) for u in ref[b]]
    e = [u for b in range(nb) for u in ed[b]]
    ref_null = max(abs(ref[b][1] / ref[b][0] - 1.0) for b in range(nb))
    edit_null = max(abs(ed[b][1] / ed[b][0] - 1.0) for b in range(nb))
    floor = max(min_floor, ref_null)
    gfloor = max(floor, edit_null)
    blocks = [pooled([b]) for b in range(nb)]
    loo = [pooled(c for c in range(nb) if c != b) for b in range(nb)] if nb > 1 else blocks
    even = pooled(range(0, nb, 2))
    odd = pooled(range(1, nb, 2)) if nb > 1 else even
    return dict(mean_d=st.mean(e) / st.mean(r) - 1.0, min_d=min(e) / min(r) - 1.0,
                ref_null=ref_null, edit_null=edit_null, floor=floor, gfloor=gfloor,
                blocks=blocks, loo_worst=max(loo), even=even, odd=odd,
                consistent=(all(x < -gfloor for x in blocks) and max(loo) < -gfloor
                            and even < -gfloor and odd < -gfloor),
                order_sensitive=(abs(even - odd) > 2 * gfloor
                                 or (even < -gfloor) != (odd < -gfloor)))


def _matched(blocks_by_arm, names, nb):
    """codex-review-2 round 35: {arm: log(arm / names[0])} from the matched
    position pairs of fe2_run's interleave, averaged over intact (even, odd) block
    pairs; None if there is none. In an even block pair k holds names[k], in an odd
    block names[(k+1) % n]; the odd-minus-even difference of a pair's mean log
    time cancels a stationary slot effect, its mean over the pairs the block
    shift, leaving the cyclic arm steps. Sensitivity under an additive log model:
    it does not control order-by-arm interactions, drifts within a block or
    clock changes."""
    n = len(names)
    est = []
    for j in range(0, nb - 1, 2):
        try:
            if any(len(blocks_by_arm[a_][b]) != 2 or min(blocks_by_arm[a_][b]) <= 0
                   for a_ in names for b in (j, j + 1)):
                return None
            d = [st.mean(math.log(u) for u in blocks_by_arm[names[(k + 1) % n]][j + 1])
                 - st.mean(math.log(u) for u in blocks_by_arm[names[k]][j]) for k in range(n)]
        except (KeyError, ValueError, st.StatisticsError):
            return None
        mu = st.mean(d)
        rel, acc = {names[0]: 0.0}, 0.0
        for k in range(n - 1):
            acc += d[k] - mu
            rel[names[k + 1]] = acc
        est.append(rel)
    if not est:
        return None
    return {a_: st.mean(r[a_] for r in est) for a_ in names}


_IDS_UID = re.compile(r"0u[1-9A-Za-z][0-9A-Za-z]{0,10}")


def _load_ids(paths):
    """Trusted compiled identities for analyze --ids: one (path, {(index, uid): (kernel, name or
    None)}) per file, in order, or None without files. One file per library build
    (feature_enable_p3.py ids, or any table with index, uid and kernel columns; name optional).
    Each file must be well formed and one to one on its own (codex-review-2 round 65): unique
    header names, every row the header's width, a decimal index, a base62 UID, a non-empty
    kernel (and name where the column exists), and in that file an index names one UID and a
    UID one index; a repeated pair repeats its kernel and name. Files are scoped builds and may
    overlap (pre- and post-fix libraries): across files only a pair naming two kernels or two
    names is a conflict, and a name given by any file applies to the pair in every file. The
    files stay separate: one of them must witness a whole run (_id_witnesses)."""
    if not paths:
        return None
    table, files = {}, []
    for path in paths:
        with open(path, newline="") as fh:
            rows = list(csv.reader(fh))
        head = rows[0] if rows else []
        if len(set(head)) != len(head) or any(c not in head for c in ("index", "uid", "kernel")):
            raise SystemExit(f"--ids {path}: the header repeats a column or lacks index, uid or kernel")
        by_index, by_uid, own = {}, {}, set()
        for n, r in enumerate(rows[1:], 2):
            if len(r) != len(head):
                raise SystemExit(f"--ids {path}:{n}: {len(r)} fields, the header has {len(head)}")
            d = dict(zip(head, r))
            idx, uid, kern, name = d["index"], d["uid"], d["kernel"], d.get("name")
            if not (re.fullmatch(r"0|[1-9][0-9]*", idx) and _IDS_UID.fullmatch(uid) and kern
                    and name != ""):
                raise SystemExit(f"--ids {path}:{n}: malformed index, UID, kernel or name")
            if by_index.setdefault(idx, uid) != uid or by_uid.setdefault(uid, idx) != idx:
                raise SystemExit(f"--ids {path}:{n}: index {idx} and UID {uid} are not one to one "
                                 "in this library")
            old_k, old_n = table.get((idx, uid), (kern, name))
            if old_k != kern or (old_n is not None and name is not None and old_n != name):
                raise SystemExit(f"--ids: index/UID ({idx}, {uid}) names two kernels or two names")
            table[(idx, uid)] = (kern, name if name is not None else old_n)
            own.add((idx, uid))
        files.append((str(path), own))
    return [(path, {pair: table[pair] for pair in sorted(own)}) for path, own in files]


def _id_witnesses(compiled, bind):
    """The --ids files that contain EVERY arm's logged (index, UID, kernel, name) of one run, and
    the arms no file contains (codex-review-2 round 71). One build must witness the whole run:
    a union of builds, complementary fragments of one, or two builds that each swap a different
    pair of indices are not a witness, while separate runs may bind to separate builds."""
    def holds(table, b_):
        kern, name = table.get((str(b_["index"]), b_["uid"]), (None, None))
        return kern == b_["kernel"] and (name is None or name == b_.get("name"))
    bad = [(a_, f"{a_}: index/UID/kernel/name is not an entry of the compiled library")
           for a_, b_ in bind.items() if not any(holds(t, b_) for _, t in compiled)]
    witnesses = [path for path, t in compiled if all(holds(t, b_) for b_ in bind.values())]
    if bind and not bad and not witnesses:
        bad.append((None, "no single --ids build contains every arm's index/UID/kernel/name "
                    "(a union of builds is not a witness)"))
    return witnesses, bad


def cmd_analyze(args):
    """Per measured cell and edited arm: measured delta vs the frozen prediction.

    A cell/arm is accepted only if ALL hold, else its verdict says why it is not:
      identity    meta's inc and edit kernel names equal the expected built names
                  (manifest + `names` table) exactly;
      ran         the edit's Stream-K launch summary was captured (final grid);
      complete    every ABBA/BAAB block 0..R-1 (R >= --min-blocks) has exactly two
                  positive finite times for the incumbent and for the edit;
      validated   both arms passed --verify_strict (--validate DIR meta, or the
                  timing run's own); skipped(size) is reported as UNVALIDATED.
    Timing comes from ONE run per cell; a cell measured in two --run directories
    is rejected (no choosing between measurements), runs are never mixed, and
    duplicate meta records for a cell reject it. Duplicate cells are not re-counted.

    Fail closed (phase 3): the timing slots must be exactly the declared run
    (_slot_problems: arm index + UID per slot, one positive bench iteration count,
    blocks 0..R-1 with two calls per arm, counts = meta = 2 x arms x R); the
    launch summary must be the only one in a call carrying the arm's UID, with a
    final grid > 0, an explicit dpOnly and the frozen tile count; a missing name
    never equals another missing name. Edited arms other than sk3 / sk5_ws need
    their own frozen prediction (delta_best_<arm>, delta_worst_<arm>,
    predicted_delta_<arm>, decision_<arm>) or they cannot be enabled.

    Bindings (codex-review-2 rounds 21/25/29): the identities are taken from the
    cell's LOG as the bench printed them (_bind_log: the single listing of each
    arm's summary call) and must equal meta.csv, the discovery listing, every
    timing row and, for fail-closed-v5 runs, the logged accepted slots one to one;
    indices and UIDs must be unique; the edits' logged launch summaries are
    re-checked (fe2_run.summary_problems) and must equal meta's copies; the
    incumbent's probe must have passed. Validation comes from the timing run or
    from exactly ONE --validate record whose identities equal the timing run's,
    whose log binds each pass/FAIL to the arm's listing, and whose results do not
    conflict with the timing run's own. Timing rows must be in (block, pos) order;
    each block's pair is taken by position, never by file order.

    Replay (codex-review-2 rounds 30/37; _bind_log, _validation_problems): the
    producer must be fail-closed-v5 or later (--min-guard); its log must be exactly
    discovery, one summary and one validation call per arm, then the scheduled
    slots in order, joined one to one, in order, to timing.csv (whose header must
    be exactly the driver's); every logged call is replayed through the driver's
    own checks against the cell's arguments (meta `args`, else --cells, else the
    frozen size and the incumbent row) and the call settings of meta's `common`
    (rotating buffer, flush, GPU timer), and must reproduce meta's probe_ok,
    validation status and norm_error; all calls must be the same problem and
    imply the same bytes. Round 56: no text before the first section and none in
    a timing receipt; every discovery result block replays as the cell's problem;
    the logged device is the frozen row's arch; every launch-summary field meta
    copies (ideal, forceDPOnly, source included) equals the log; supplied --cells
    must equal the run's embedded args; one frozen row per cell; the producer
    version must be a known canonical one (fail-closed-v3..v6).

    Identity (rounds 56, 64, 65, 71): --ids binds every logged (index, UID,
    kernel, name) to the compiled library's own table (feature_enable_p3.py ids),
    identity_binding = compiled; each --ids file must be well formed and one to
    one (_load_ids), and ONE file must hold every arm of the run (_id_witnesses;
    a union of builds is not a witness). Without it identity_binding = log-only:
    a swap to another valid build entry made consistently through transcript,
    meta and slots cannot be detected from the run alone, so no arm is enabled
    (guard "keep incumbent (faster, but identity is log-only: pass --ids)").

    Measured delta = mean(edit)/mean(inc) - 1 over all calls (also on min). Floor =
    max(--min-floor, max |A/A| of the incumbent's two calls per block). S0 cells:
    inert confirmed iff |delta| <= floor. Others: inside [best-floor, worst+floor]
    or better/worse than the bound. Guard (the intended runtime enable): enable
    only for a predicted candidate (frozen decision) that is accepted, validated,
    and faster than guard_floor = max(floor, the edit's own S/S null) on BOTH mean
    and min-call, in EVERY block, and in round 35's matched-position estimate
    (matched_delta: odd-minus-even differences of the same position pair cancel a
    stationary slot effect, round 40). leave-one-out and the two block orders are
    reported but are implied by every block (round 40), not separate protections.
    Remaining limitation: an order-by-arm interaction, a drift inside a block or a
    clock change is not controlled by any of these.

    S/Q (ws_vs_q_*): sk4_ws against sk4 of the same run, the work-stealing
    increment (frozen prediction 0). It is computed only when BOTH arms are
    accepted, validated and observed on their dynamic path (round 37); "shown" or
    "S slower" needs mean, min-call, every block and the matched estimate beyond
    the floor, else unresolved. cell_enable picks the fastest enabled arm and
    admits sk4_ws only when the increment is shown. The printed summary counts
    accepted, validated rows only; the arms of one cell are correlated.
    """
    with open(args.frozen, newline="") as fh:
        frozen_rows = list(csv.DictReader(fh))
    frozen = {int(r["cell"]): r for r in frozen_rows}
    if len(frozen) != len(frozen_rows):
        # last-key-wins would pick one of two predictions (codex-review-2 round 56)
        raise SystemExit("--frozen repeats a cell")
    compiled = _load_ids(getattr(args, "ids", None) or [])
    expect = _expected_names(args.logic_dir, args.names)
    cells_args = {}
    for cf in getattr(args, "cells", None) or []:
        for line in open(cf):
            f_ = line.rstrip("\n").split("|")
            if len(f_) > 1 and _int(f_[0]) is not None and f_[1].strip():
                if _int(f_[0]) in cells_args and cells_args[_int(f_[0])] != f_[1]:
                    raise SystemExit(f"--cells: cell {f_[0]} has two different argument lists")
                cells_args[_int(f_[0])] = f_[1]
    runs = [_load_run(d) for d in args.run]
    val_runs = [(str(d), _load_run(d)[0]) for d in getattr(args, "validate", None) or []]
    dups = defaultdict(list)
    for c, fr in frozen.items():
        if fr.get("duplicate_of"):
            dups[int(fr["duplicate_of"])].append(c)
    out = []
    for cell, fr in sorted(frozen.items()):
        if fr.get("duplicate_of"):
            continue
        base = {k: fr.get(k, "") for k in ("cell", "group", "file", "M", "N", "B", "K",
                                           "solution", "gsu_eff", "role", "stratum",
                                           "p1_stratum", "tiles", "iters", "sk_grid",
                                           "reduction", "delta_best", "delta_worst",
                                           "predicted_delta", "confidence", "decision")}
        base["duplicates"] = " ".join(map(str, dups.get(cell, [])))
        mm, arms, pos_of, raw = {}, {}, {}, []
        measured_in = [str(d_) for d_, (meta, _, _, _) in zip(args.run, runs)
                       if meta.get(cell, {}).get("status") == "measured"]
        if len(measured_in) > 1:
            # two measurements of one cell: choosing one would be a selection
            base["verdict"] = ("invalid: measured in more than one run ("
                               + ", ".join(measured_in) + "); pass one run per cell")
            out.append(base)
            continue
        for meta, t, pos, rw in runs:
            if meta.get(cell, {}).get("status") == "measured":
                mm, arms, pos_of, raw = meta[cell], t.get(cell, {}), pos.get(cell, {}), rw.get(cell, [])
        vsrc = [(d_, m_[cell]) for d_, m_ in val_runs if cell in m_]
        if not mm:
            st_ = [m_[cell]["status"] for m_, _, _, _ in runs if cell in m_]
            base["verdict"] = (st_[-1] if st_ else (vsrc[-1][1].get("status", "") if vsrc else "")
                               or "not measured")
            out.append(base)
            continue
        exp = expect.get(cell, {})
        def same(a_, b_):
            """Exact identity; two missing names are NOT the same name."""
            return bool(_ident(a_)) and _ident(a_) == _ident(b_)
        id_inc = same(mm.get("inc_kernel"), exp.get("inc"))
        inc_blocks = arms.get("inc", {})
        pos_of = {k: v for k, v in pos_of.items() if k[0] != "iters"}
        arm_list = (mm.get("arms") or "").split()
        repeats = _int(mm.get("repeats")) or 0
        slot_bad = (["meta lists no arms"] if not arm_list or arm_list[0] != "inc"
                    else _slot_problems(mm, arm_list, raw, repeats))
        # identities as logged by the bench, joined to meta, slots and validation;
        # every logged call replayed (fail closed on the producer version, the
        # exact framing and each payload: codex-review-2 round 37)
        min_guard = getattr(args, "min_guard", 5)
        bind, bind_bad, probes, problem = _bind_log(mm["_dir"], cell, mm, arm_list, exp, raw,
                                                    fr, min_guard, cells_args)
        if not (mm.get("inc_rc") == "0" and mm.get("inc_probe_ok") == "1"):
            bind_bad.append(("inc", "incumbent probe failed or printed another identity"))
        # a transcript can be consistent with itself and still name the wrong build
        # entry: --ids binds every logged identity to the compiled library's own
        # (index, UID, kernel) table (codex-review-2 round 56), every arm of the run to
        # one build (round 71)
        if compiled is not None:
            bind_bad += _id_witnesses(compiled, bind)[1]
        base["identity_binding"] = "compiled" if compiled is not None else "log-only"
        # validation: the timing run's own, or exactly one --validate record whose
        # identities and log bind to the same arms; conflicting results reject
        if len(vsrc) > 1:
            bind_bad.append((None, "cell validated in more than one --validate directory: "
                             + ", ".join(d_ for d_, _ in vsrc)))
            vdir, vm = mm["_dir"], mm
        elif vsrc:
            vdir, vm = vsrc[0]
            for a_ in arm_list:
                for k in ("index", "uid", "kernel", "symbol"):
                    if str(vm.get(f"{a_}_{k}", "")) != str(mm.get(f"{a_}_{k}", "")):
                        bind_bad.append((a_, f"{a_}: validation record's {k} differs from "
                                         "the timing run's"))
                own = mm.get(f"{a_}_valid", "")
                if own in ("pass", "FAIL") and vm.get(f"{a_}_valid", "") != own:
                    bind_bad.append((a_, f"{a_}: validation records conflict ({own} vs "
                                         f"{vm.get(f'{a_}_valid', '')})"))
        else:
            vdir, vm = mm["_dir"], mm
        if vdir != mm["_dir"]:
            # the validation run's own log: same framing and replay, its own probes
            vbind, vbad, vprobes, vproblem = _bind_log(vdir, cell, vm, arm_list, exp, [],
                                                       fr, min_guard, cells_args)
            bind_bad += [(a_, "validation run: " + m_) for a_, m_ in vbad]
            for a_ in arm_list:
                if any((vbind.get(a_) or {}).get(k) != (bind.get(a_) or {}).get(k)
                       for k in ("index", "uid", "name", "kernel")):
                    bind_bad.append((a_, f"{a_}: validation run's listing is not the timing run's"))
            bind_bad += _validation_problems(vdir, cell, vm, arm_list, vbind, vprobes, vproblem)
        bind_bad += _validation_problems(mm["_dir"], cell, mm, arm_list, bind, probes, problem)
        bind_bad = sorted(set(bind_bad), key=lambda x: (x[0] or "", x[1]))
        edit_arms = [a for a in arm_list[1:]] if arm_list else [a for a in arms if a != "inc"]
        cell_rows = []
        # round 35's matched-position estimate over the whole interleave (None
        # when the layout or a block pair is not intact)
        matched = _matched(arms, arm_list, repeats) if arm_list else None
        # each edit's standing as a denominator: accepted, validated, ran its path
        standing = {}
        for arm in edit_arms:
            row = dict(base, arm=arm, inc_kernel=mm.get("inc_kernel", ""),
                       edit_kernel=mm.get(f"{arm}_kernel", ""))
            for k in ("selected", "final", "tiles", "skTiles", "partials", "dpOnly",
                      "changedBy", "effective", "given", "required", "isDynamic",
                      "n_summaries", "sk_ran", "probe_ok", "summary_ok", "uid"):
                row[f"edit_{k}"] = mm.get(f"{arm}_{k}", "")
            row["inc_valid"] = vm.get("inc_valid", "not validated")
            row["edit_valid"] = vm.get(f"{arm}_valid", "not validated")
            # fe2_run.parse_norm can catch a whole result row on complex types;
            # the pass/FAIL verdict comes from --verify_strict's exit code anyway.
            for k, v in (("inc_norm_error", vm.get("inc_norm_error", "")),
                         ("edit_norm_error", vm.get(f"{arm}_norm_error", ""))):
                row[k] = v if "," not in v else "unparsed (see log)"
            ident = id_inc and same(mm.get(f"{arm}_kernel"), exp.get(arm)) and (
                vm is mm or (same(vm.get("inc_kernel"), exp.get("inc"))
                             and same(vm.get(f"{arm}_kernel"), exp.get(arm))))
            arm_bad = [m_ for a_, m_ in bind_bad if a_ in (None, "inc", arm)]
            ident = ident and not arm_bad
            # the launch summary: exactly one, from a call whose single listing was
            # the arm's index/name/UID, a positive final grid, an explicit dpOnly
            # and the frozen tile count (fail closed on anything else)
            fin, til = _int(row["edit_final"]), _int(row["edit_tiles"])
            ran = (mm.get(f"{arm}_rc", "") == "0" and row["edit_sk_ran"] == "1"
                   and row["edit_probe_ok"] == "1" and row["edit_n_summaries"] == "1"
                   and row["edit_summary_ok"] == "1"
                   and fin is not None and fin > 0
                   and row["edit_dpOnly"] in ("yes", "no"))
            tiles_ok = til is not None and til == _int(fr.get("tiles"))
            lk = _launched_ok(mm["_dir"], cell, arm, exp.get(arm, ""))
            row["edit_launched_ok"] = lk
            launched = lk == 1                    # a missing launch name is a failure
            eb = arms.get(arm, {})
            nb = repeats
            complete = (nb >= args.min_blocks and not slot_bad and all(
                len(inc_blocks.get(b, [])) == 2 and len(eb.get(b, [])) == 2
                and all(0 < u < float("inf") for u in inc_blocks[b] + eb[b])
                for b in range(nb)))
            row["slot_problems"] = "; ".join(slot_bad)
            row["binding_problems"] = "; ".join(arm_bad)
            # exact (block, position) -> arm layout of the interleave
            names = arm_list or ["inc"] + edit_arms
            layout_ok = True
            for b in range(nb):
                want = (names + names[::-1] if b % 2 == 0
                        else names[1:] + ["inc", "inc"] + names[1:][::-1])
                layout_ok &= all(pos_of.get((b, p)) == w for p, w in enumerate(want)) and \
                    len([k for k in pos_of if k[0] == b]) == len(want)
            # complex rows print `(1,0)` scalars; only the paren-aware parser
            # reads their `us` column (earlier runs read hipblaslt-Gflops)
            cplx = fr.get("pt_DataType") in ("2", "3")
            parser_ok = not cplx or mm.get("parser", "") == "paren-aware-v2"
            def _num(v):
                try:
                    return math.isfinite(float(v))
                except (TypeError, ValueError):
                    return False
            # pass needs rc=0 AND a parsed finite norm error (an empty rc=0 run
            # is not a validation)
            validated = (row["inc_valid"] == "pass" and row["edit_valid"] == "pass"
                         and _num(row["inc_norm_error"]) and _num(row["edit_norm_error"]))
            bad = [n for n, ok in (("identity", ident),
                                   ("no valid SK launch summary (final grid > 0, explicit "
                                    "dpOnly, one summary, matching UID)", ran),
                                   ("tile count differs from the frozen cell", tiles_ok),
                                   ("launched kernel differs", launched),
                                   ("incomplete ABBA", complete),
                                   ("interleave layout", layout_ok),
                                   ("complex timing read by the old parser", parser_ok))
                   if not ok]
            standing[arm] = dict(accepted=not bad, validated=validated)
            if bad:
                row["verdict"] = "invalid: " + ", ".join(bad) + (
                    f" [{row['slot_problems']}]" if row["slot_problems"] else "") + (
                    f" [{row['binding_problems']}]" if row["binding_problems"] else "")
                out.append(row)
                cell_rows.append(row)
                continue
            inc = [u for b in range(nb) for u in inc_blocks[b]]
            sk = [u for b in range(nb) for u in eb[b]]
            cs = _contrast(inc_blocks, eb, nb, args.min_floor)
            noise_abs, floor, gfloor = cs["ref_null"], cs["floor"], cs["gfloor"]
            ratios = cs["blocks"]
            mean_d, min_d = cs["mean_d"], cs["min_d"]
            # per-arm frozen prediction (phase 3); sk3 / sk5_ws fall back to the
            # cell's phase-2 columns. No frozen prediction -> no enable.
            pk = [f"{k}_{arm}" for k in ("delta_best", "delta_worst", "predicted_delta", "decision")]
            has_pred = all(fr.get(k, "") != "" for k in pk)
            if not has_pred and arm in ("sk3", "sk5_ws"):
                pk = ["delta_best", "delta_worst", "predicted_delta", "decision"]
                has_pred = all(fr.get(k, "") != "" for k in pk[:3])
            lo = float(fr.get(pk[0]) or 0)
            hi = float(fr.get(pk[1]) or 0)
            pred_mid = float(fr.get(pk[2]) or 0)
            decision = fr.get(pk[3], "") if has_pred else "no frozen prediction"
            # whole tiles: DP fallback, or a grid that is an exact divisor of the
            # tiles (every workgroup owns whole tiles; e.g. 8 tiles on 4 WGs)
            whole = (row["edit_dpOnly"].startswith("y")
                     or (0 < fin <= til and til % fin == 0))
            if not has_pred:
                verdict = "no frozen prediction for this arm"
            elif fr["stratum"].startswith("S0") and lo == 0 and hi == 0:
                verdict = "inert confirmed" if abs(mean_d) <= floor else "INERT FALSIFIED"
            elif (lo - floor) <= mean_d <= (hi + floor):
                verdict = "inside bound"
            else:
                verdict = "better than bound" if mean_d < lo else "worse than bound"
            dynamic = WANT_EFFECTIVE.get(arm) == "DynamicWorkQueue"
            if whole and not dynamic and not fr["stratum"].startswith(("S0", "S2w", "S4w")):
                verdict += " (edit ran whole tiles)"
            # The host reports only StaticGrid / DynamicWorkQueue. A Hybrid
            # (sk5_ws) edit runs dynamic only when the call asks for it
            # (ContractionSolution.cpp:6287-6297); a DynamicWorkQueue edit always
            # does (6705-6706). Dynamic queues hand out whole tiles by design.
            want_wa = WANT_EFFECTIVE.get(arm, "unknown arm")
            eff = row["edit_effective"]
            if dynamic:
                path_ok = eff == want_wa and row["edit_isDynamic"] == "yes"
            else:
                path_ok = (not whole) and eff == want_wa and (_int(row["edit_skTiles"]) or 0) > 0
            standing[arm]["path_ok"] = path_ok
            if eff != want_wa:
                verdict += f" (host ran {eff or 'unknown'}, not {want_wa})"
            if not validated:
                verdict = "UNVALIDATED " + verdict
            pooled_faster = mean_d < -floor and min_d < -floor
            # enable needs the win beyond BOTH nulls (incumbent A/A and the edit's own
            # pair) on mean, min-call and in every block (round 26; leave-one-out and
            # the two block orders are implied by every block, round 40), AND in the
            # matched-position estimate, which cancels a stationary slot effect that
            # favors one arm in both block orders (rounds 35 and 40)
            md = (math.exp(matched[arm]) - 1.0) if matched else None
            faster = (mean_d < -gfloor and min_d < -gfloor and cs["consistent"]
                      and md is not None and md < -gfloor)
            if cs["order_sensitive"]:
                verdict += (f" (order-sensitive: even blocks {cs['even']:+.2%}, "
                            f"odd {cs['odd']:+.2%})")
            if validated and pooled_faster and not faster:
                guard = ("keep incumbent (pooled win not beyond both nulls on min-call, in "
                         "every block and in the matched-position estimate)")
            elif validated and faster and decision == "candidate" and not path_ok:
                guard = "keep incumbent (faster, but the requested Stream-K path did not run)"
            elif validated and faster and decision == "candidate" and compiled is None:
                # enable evidence needs a trusted identity: a consistent swap to another
                # build entry is undetectable from the run alone (round 64)
                guard = "keep incumbent (faster, but identity is log-only: pass --ids)"
            elif validated and faster and decision == "candidate":
                guard = "enable"
            elif faster and decision != "candidate":
                guard = "keep incumbent (measured win outside the predicted candidates)"
            elif faster and not validated:
                guard = "keep incumbent (faster but not validated)"
            else:
                guard = "keep incumbent"
            row.update(blocks=nb, inc_mean_us=round(st.mean(inc), 3),
                       inc_mincall_us=round(min(inc), 3), edit_mean_us=round(st.mean(sk), 3),
                       edit_mincall_us=round(min(sk), 3), n_inc=len(inc), n_edit=len(sk),
                       meas_delta_mean=round(mean_d, 4), meas_delta_mincall=round(min_d, 4),
                       block_ratio_sd=round(st.pstdev(ratios), 4),
                       aa_noise_maxabs=round(noise_abs, 4), floor_used=round(floor, 4),
                       edit_null_maxabs=round(cs["edit_null"], 4), guard_floor=round(gfloor, 4),
                       block_deltas=" ".join(f"{x:+.4f}" for x in ratios),
                       loo_worst=round(cs["loo_worst"], 4), delta_even_blocks=round(cs["even"], 4),
                       delta_odd_blocks=round(cs["odd"], 4),
                       matched_delta=("" if md is None else round(md, 4)),
                       pred_lo=lo, pred_hi=hi, pred_mid=pred_mid, pred_decision=decision,
                       pred_error_mid=round(mean_d - pred_mid, 4),
                       verdict=verdict, guard=guard)
            out.append(row)
            cell_rows.append(row)
        # work stealing's own increment: S (sk4_ws) against Q (sk4) of the same run,
        # not against the incumbent (codex-review-2 round 25: S/A != S/Q). The frozen
        # prediction is S == Q. Any S/Q statement needs BOTH arms accepted (identity,
        # replayed calls, path), validated, and Q's dynamic path observed (round 37).
        srow = next((r for r in cell_rows if r["arm"] == "sk4_ws"), None)
        if srow is not None:
            qs, ss = standing.get("sk4", {}), standing.get("sk4_ws", {})
            qb, sb = arms.get("sk4", {}), arms.get("sk4_ws", {})
            if "sk4" not in arm_list:
                srow.update(ws_increment="no Q (sk4) in this run")
            elif not (qs.get("accepted") and qs.get("validated") and qs.get("path_ok")):
                srow.update(ws_increment="no S/Q claim: Q (sk4) is not an accepted, validated "
                                         "dynamic launch")
            elif not (ss.get("accepted") and ss.get("validated") and ss.get("path_ok")):
                srow.update(ws_increment="no S/Q claim: S (sk4_ws) is not an accepted, "
                                         "validated dynamic launch")
            else:
                nb = repeats
                cq = _contrast(qb, sb, nb, args.min_floor)
                g = cq["gfloor"]
                mq = (math.exp(matched["sk4_ws"] - matched["sk4"]) - 1.0) if matched else None
                below = (cq["mean_d"] < -g and cq["min_d"] < -g and cq["consistent"]
                         and mq is not None and mq < -g)
                above = (cq["mean_d"] > g and cq["min_d"] > g and all(x > g for x in cq["blocks"])
                         and mq is not None and mq > g)
                srow.update(ws_vs_q_mean=round(cq["mean_d"], 4),
                            ws_vs_q_mincall=round(cq["min_d"], 4),
                            ws_vs_q_floor=round(g, 4),
                            ws_vs_q_blocks=" ".join(f"{x:+.4f}" for x in cq["blocks"]),
                            ws_vs_q_matched=("" if mq is None else round(mq, 4)),
                            ws_vs_q_verdict=(
                                "S faster than Q on mean, min-call, every block and matched "
                                "(prediction S == Q falsified)" if below else
                                "S slower than Q on mean, min-call, every block and matched "
                                "(prediction S == Q falsified)" if above else
                                "as predicted (|S/Q| mean within floor)"
                                if abs(cq["mean_d"]) <= g else
                                "unresolved (outside the floor on some metrics only)"),
                            ws_increment="shown" if below else "not shown")
        # one decision per cell: the fastest enabled arm; work stealing (sk4_ws) only
        # when its increment over the dynamic queue alone (sk4) is shown
        ok = [r for r in cell_rows if r.get("guard") == "enable"
              and (r["arm"] != "sk4_ws" or r.get("ws_increment") == "shown")]
        pick = min(ok, key=lambda r: r["edit_mean_us"])["arm"] if ok else "inc"
        for r in cell_rows:
            r["cell_enable"] = pick
    cols = []
    for r in out:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    # the summary counts accepted AND validated rows only (round 45: an unvalidated
    # timing is not coverage); arms of one cell are correlated, not independent trials
    meas = [r for r in out if "meas_delta_mean" in r and not r["verdict"].startswith("UNVALIDATED")]
    print(f"cells (non-duplicate): {sum(1 for r in frozen.values() if not r.get('duplicate_of'))}, "
          f"accepted validated measured rows: {len(meas)} (arms of one cell are not "
          "independent trials)")
    by = defaultdict(list)
    for r in meas:
        by[(r["stratum"].split()[0], r["arm"])].append(r)
    print("| stratum | arm | cells | gmean edit/inc (mean_us) | median measured | "
          "median predicted mid | median abs pred error | verdicts | guard enables |")
    print("|---|---|---:|---:|---:|---:|---:|---|---:|")
    for (s_, arm), rs in sorted(by.items()):
        gm = _gmean([1 + r["meas_delta_mean"] for r in rs]) - 1
        vd = defaultdict(int)
        for r in rs:
            vd[r["verdict"]] += 1
        print(f"| {s_} | {arm} | {len(rs)} | {gm:+.2%} | "
              f"{st.median(r['meas_delta_mean'] for r in rs):+.2%} | "
              f"{st.median(r['pred_mid'] for r in rs):+.2%} | "
              f"{st.median(abs(r['pred_error_mid']) for r in rs):.2%} | "
              f"{dict(vd)} | {sum(r['guard'] == 'enable' for r in rs)} |")
    print(f"wrote {args.out}")
    return 0


# ---------------------------------------------------------------------------
# prune -- drop gate failures from the scoped logic before the build
# ---------------------------------------------------------------------------

def _cur(r, v):
    """Manifest column holding arm v's CURRENT index in the scoped YAML."""
    return f"{v}_built_index" if f"{v}_built_index" in r else f"{v}_index_in_file"


def _mark_inert_edits(d, gate):
    """Third silent failure mode (found in phase 2): on a HANDWRITTEN custom-kernel
    incumbent the policy keys resolve to StreamK in the solution state, but the
    emitted kernel is the incumbent's own code (same name, same assembly): the
    edit exists only as metadata, while the host would launch it as Stream-K.
    Such an edit must never reach the build or the measured set."""
    with open(d / "manifest.csv", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        gi = gate.get((r["out_file"], int(r[_cur(r, "inc")])), {})
        for v in _edit_variants(r):
            k = _cur(r, v)
            if r.get(k, "") == "":
                continue
            gv = gate.get((r["out_file"], int(r[k])), {})
            # Name alone is not enough: a generated kernel's cached
            # CustomKernel.name can be stale in the state. Identical name AND
            # identical assembly size AND SGPR count is the handwritten case.
            if (gv.get("status") == "ok" and gi.get("kernel")
                    and gv.get("kernel") == gi.get("kernel")
                    and gv.get("asm_lines") == gi.get("asm_lines")
                    and gv.get("sgpr") == gi.get("sgpr")):
                gv["status"] = "edit-inert"
                gv["note"] = ("edited kernel has the incumbent's name "
                              f"({gi['kernel'][:60]}) and {gv.get('asm_lines')} vs "
                              f"{gi.get('asm_lines')} asm lines: handwritten custom "
                              "kernel, the policy edit is metadata only")


def _strip_edit_uids(f, data):
    n = 0
    for sol in data["Solutions"]:
        if (sol.get("TileProcessingStrategy") == "StreamK"
                and sol.get("AssignedDerivedParameters") is False and "SolutionUID" in sol):
            sol.pop("SolutionUID")
            n += 1
    return n


def cmd_prune(args):
    """Remove every solution that failed `gate` from the PTFE YAMLs, in place.

    TensileLite's create-library raises on ANY rejected solution in a logic file
    (SolutionStructs/Utilities.py reject), so a failed edit must not reach the
    build; and an empty-assembly edit must never reach the measured set (the
    second silent failure mode of notes/feature-enable.md 3.2). The manifest
    gets a per-cell `gate_sk3` (and `gate_sk5_ws`) status.
    """
    import yaml
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    dumper = getattr(yaml, "CSafeDumper", yaml.SafeDumper)
    d = Path(args.logic_dir)
    with open(args.gate, newline="") as fh:
        gate = {(r["file"], int(r["index_in_file"])): r for r in csv.DictReader(fh)}
    renum = {}
    _mark_inert_edits(d, gate)
    for f in sorted(d.glob("PTFE_*.yaml")):
        with open(f) as fh:
            data = yaml.load(fh, Loader=loader)
        keep = [s for s in data["Solutions"]
                if gate.get((f.name, int(s["SolutionIndex"])), {}).get("status") == "ok"]
        dropped = len(data["Solutions"]) - len(keep)
        # ExactLogic indexes solutions by POSITION (SolutionLibrary.py:145), so
        # the survivors are renumbered contiguously and the table remapped.
        remap = {int(s["SolutionIndex"]): n for n, s in enumerate(keep)}
        renum[f.name] = remap
        if _strip_edit_uids(f, data) and not dropped:
            with open(f, "w") as fh:
                yaml.dump(data, fh, Dumper=dumper, default_flow_style=None,
                          sort_keys=False, width=1 << 20)
        if dropped:
            for n, s in enumerate(keep):
                s["SolutionIndex"] = n
            data["Solutions"] = keep
            data["ExactLogic"] = [[sz, [remap[int(v[0])], v[1]]]
                                  for sz, v in data["ExactLogic"] if int(v[0]) in remap]
            with open(f, "w") as fh:
                yaml.dump(data, fh, Dumper=dumper, default_flow_style=None,
                          sort_keys=False, width=1 << 20)
            print(f"{f.name}: dropped {dropped}")
    man = d / "manifest.csv"
    with open(man, newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for v in _edit_variants(r):
            k = _cur(r, v)
            if k in r and r[k] != "":
                g = gate.get((r["out_file"], int(r[k])), {})
                if r.get(f"gate_{v}", "ok") == "ok":   # keep an earlier failure
                    r[f"gate_{v}"] = g.get("status", "missing")
                    r[f"gate_{v}_note"] = (g.get("note") or "")[:200]
        g = gate.get((r["out_file"], int(r[_cur(r, "inc")])), {})
        r["gate_inc"] = g.get("status", "missing")
        rm = renum.get(r["out_file"], {})
        for v in ("inc", *_edit_variants(r)):
            k = _cur(r, v)
            if r.get(k, "") != "":
                r[f"{v}_built_index"] = rm.get(int(r[k]), "")
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(man, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"updated {man}")
    return 0


# ---------------------------------------------------------------------------
# benchargs
# ---------------------------------------------------------------------------

def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _trans(r, ab):
    """N / T / C (conjugate transpose: the ZB 'AlikC' problem types)."""
    if r[f"pt_Transpose{ab}"] != "True":
        return "N"
    return "C" if r.get(f"pt_ComplexConjugate{ab}") == "True" else "T"


def bench_args(r):
    """hipblaslt-bench arguments for one frozen cell, or (None, reason)."""
    fname = r["file"]
    if r.get("group", "").endswith("/Range"):
        return None, ("Range-library row: the sizes are range bounds, not one GEMM "
                      "shape (SolutionLibrary.py:111, PropertyMatching.hpp:828)")
    if "A2AGemm" in fname or "GemmA2A" in fname:
        return None, "fused all-to-all GEMM: needs a multi-GPU partition, not a single-GPU cell"
    if r.get("pt_GroupedGemm") == "True":
        return None, "grouped GEMM"
    dt = _int(r["pt_DataType"])
    da = _int(r["pt_DataTypeA"]) if r["pt_DataTypeA"] != "" else dt
    db = _int(r["pt_DataTypeB"]) if r["pt_DataTypeB"] != "" else dt
    # A/B stored in a different type than the MFMA input type (e.g. f16 x
    # f8_fnuz converted to f16): the bench must name the compute input type or
    # the problem type does not match the library's.
    cin = None
    if dt in DTYPE_NAME and dt not in DTYPE_MIXED and (da != dt or db != dt):
        cin = DTYPE_NAME[dt]
    if da in DTYPE_MIXED:
        da, db = DTYPE_MIXED[da]
    dd = _int(r["pt_DestDataType"])
    dc = _int(r["pt_ComputeDataType"])
    if None in (da, db, dd, dc) or any(x not in DTYPE_NAME for x in (da, db, dd, dc)):
        return None, f"unmapped data type A={da} B={db} D={dd} compute={dc}"
    comp = DTYPE_NAME[dc]
    if _int(r.get("pt_F32XdlMathOp")) == 10:
        comp = "xf32_r"
    a = ["-m", r["M"], "-n", r["N"], "-k", r["K"], "--batch_count", r["B"],
         "--transA", _trans(r, "A"), "--transB", _trans(r, "B"),
         "--a_type", DTYPE_NAME[da], "--b_type", DTYPE_NAME[db],
         "--c_type", DTYPE_NAME[dd], "--d_type", DTYPE_NAME[dd],
         "--compute_type", comp]
    if cin:
        a += ["--compute_input_typeA", cin, "--compute_input_typeB", cin]
    for ab in ("A", "B"):
        if r.get(f"pt_SwizzleTensor{ab}") == "True":    # the _STA / _STB problem types
            a.append(f"--swizzle{ab}")
    if "_MXA" in fname:
        a += ["--scaleA", "3", "--scaleB", "3"]
    return a, ""


def cmd_benchargs(args):
    """One line per cell: cell|args|skip reason|inc name|MT token|sk3 name|sk5_ws name
    [|arm=name ...] (sk4, sk4_ws, ...).

    Names come from the `names` table of the pruned, built logic (exact identity
    for fe2_run.py); an arm whose edit failed the gate is left out, and a cell is
    skipped when every edit failed or its manifest row has no built index.
    Duplicate cells (duplicate_of) are skipped.
    """
    with open(args.frozen, newline="") as fh:
        rows = list(csv.DictReader(fh))
    d = Path(args.logic_dir)
    with open(d / "manifest.csv", newline="") as fh:
        man = {r["cell"]: r for r in csv.DictReader(fh)}
    if not man:
        sys.exit(f"{d}/manifest.csv is empty")
    with open(args.names, newline="") as fh:
        names = {(r["file"], int(r["index_in_file"])): r["name"] for r in csv.DictReader(fh)}
    seen_inc = {}
    with open(args.out, "w") as fh:
        for r in rows:
            if r.get("duplicate_of"):
                continue
            a, why = bench_args(r)
            mr = man.get(r["cell"])
            if a and not mr:
                a, why = None, "no manifest row"
            variants = _edit_variants(mr) if mr else []
            passed = [v for v in variants if mr.get(f"gate_{v}") == "ok"]
            if a and not passed:
                a, why = None, ("every edit failed the CPU gate: " + "; ".join(
                    f"{v} {mr.get(f'gate_{v}')} {mr.get(f'gate_{v}_note', '')[:80]}"
                    for v in variants))

            def nm(arm):
                if arm != "inc" and arm not in passed:
                    return ""
                bi = (mr or {}).get(f"{arm}_built_index", "")
                return names.get((mr["out_file"], int(bi)), "") if bi != "" else ""
            inc = nm("inc") if mr else ""
            if a and inc in seen_inc:
                # e.g. the same solution shipped in gfx950/ and gfx950_id75a3/:
                # one generated kernel, and the device's library precedence
                # decides which file is live, so it is measured once.
                a, why = None, (f"same generated incumbent and edit as cell "
                                f"{seen_inc[inc]} (identical built names)")
            elif a:
                seen_inc[inc] = r["cell"]
            mt = f"MT{r['mt0']}x{r['mt1']}x{r['depthu']}"
            why = why.replace("|", "/")
            extra = "".join(f"|{v}={nm(v)}" for v in variants
                            if v not in ("sk3", "sk5_ws") and a and nm(v))
            fh.write(f"{r['cell']}|{' '.join(a) if a else ''}|{why}|{inc}|{mt}|"
                     f"{nm('sk3') if a else ''}|{nm('sk5_ws') if a else ''}{extra}\n")
    print(f"wrote {args.out}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--arch", required=True)
    f.add_argument("--checks", required=True)
    f.add_argument("--files-from")
    f.add_argument("--count-ambiguity", action="store_true")
    f.add_argument("--cu", type=int, default=0)
    f.add_argument("--workspace", type=int, default=128 * 1024 * 1024)
    f.add_argument("--noise-floor", type=float, default=fe.DEFAULT_NOISE_FLOOR)
    f.add_argument("--out", required=True)
    f.set_defaults(fn=cmd_freeze)
    m = sub.add_parser("mklogic")
    m.add_argument("--frozen", required=True)
    m.add_argument("--out-dir", required=True)
    m.add_argument("--variant", action="append", choices=list(EDIT_TAG))
    m.set_defaults(fn=cmd_mklogic)
    g = sub.add_parser("gate")
    g.add_argument("--logic-dir", required=True)
    g.add_argument("--out", required=True)
    g.set_defaults(fn=cmd_gate)
    pr = sub.add_parser("prune")
    pr.add_argument("--logic-dir", required=True)
    pr.add_argument("--gate", required=True)
    pr.set_defaults(fn=cmd_prune)
    nm = sub.add_parser("names")
    nm.add_argument("--logic-dir", required=True)
    nm.add_argument("--out", required=True)
    nm.set_defaults(fn=cmd_names)

    b = sub.add_parser("benchargs")
    b.add_argument("--frozen", required=True)
    b.add_argument("--logic-dir", required=True)
    b.add_argument("--names", required=True)
    b.add_argument("--out", required=True)
    b.set_defaults(fn=cmd_benchargs)
    a = sub.add_parser("analyze")
    a.add_argument("--frozen", required=True)
    a.add_argument("--run", action="append", required=True,
                   help="fe2_run.py output dir (timing.csv + meta.csv); repeatable")
    a.add_argument("--validate", action="append",
                   help="fe2_run.py --no-time output dir with --verify_strict results")
    a.add_argument("--logic-dir", required=True)
    a.add_argument("--names", required=True)
    a.add_argument("--min-blocks", type=int, default=4)
    a.add_argument("--min-floor", type=float, default=0.01)
    a.add_argument("--min-guard", type=int, default=5,
                   help="oldest fe2_run.py producer (fail-closed-vN) accepted; v5 logs every "
                        "accepted slot")
    a.add_argument("--cells", action="append",
                   help="fe2_run.py cells file(s): each cell's exact bench args, to replay "
                        "the logged calls against (fail-closed-v6 meta records them itself; "
                        "both given must agree)")
    a.add_argument("--ids", action="append",
                   help="trusted (index, uid, kernel, name) table of a compiled library the "
                        "runs used (feature_enable_p3.py ids), one file per build; one file "
                        "must hold every logged identity of a run. Without it identity_binding "
                        "is log-only and no arm is enabled")
    a.add_argument("--out", required=True)
    a.set_defaults(fn=cmd_analyze)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
