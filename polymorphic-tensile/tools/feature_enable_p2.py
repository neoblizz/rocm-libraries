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
import math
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


def _resolve_candidates(arch, group, M, N, B, K, idx, geom):
    root = Path(fe.LOGIC_ROOT) / arch / group
    hits = []
    for f in sorted(root.glob("*.yaml")):
        rec = skc.parse_file(str(f))
        if rec.get("error"):
            continue
        sol = rec["solutions"].get(idx)
        if not sol or (sol["mt0"], sol["mt1"], sol["depthu"]) != geom:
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
    for n, c in enumerate(cells):
        M, N, B, K = (int(c[k]) for k in ("M", "N", "B", "K"))
        idx = int(c["solution"])
        geom = (int(c["mt0"]), int(c["mt1"]), int(c["depthu"]))
        hits = (_resolve_candidates(args.arch, c["group"], M, N, B, K, idx, geom)
                if not files_from else None)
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
            f = hits[0][0]
            n_match = len(hits)
            how = ("unique" if len(hits) == 1 else
                   f"first of {len(hits)} matching files (sorted); others share "
                   "size, solution index and geometry")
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
        seen[(r["file"], r["M"], r["N"], r["B"], r["K"], r["solution"])].append(r["cell"])
    for r in out:
        dup = seen[(r["file"], r["M"], r["N"], r["B"], r["K"], r["solution"])]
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
EDIT_TAG = {"sk3": "TPSSK_WASG", "sk5_ws": "TPSSK_WAH_WQS1"}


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
            elif want and (sol.get("TileProcessingStrategy") != want.get("TileProcessingStrategy")
                           or sol.get("WorkAssignment") != want.get("WorkAssignment")):
                row.update(status="edit-dropped",
                           note=f"resolved TPS={sol.get('TileProcessingStrategy')} "
                                f"WA={sol.get('WorkAssignment')} GSU={sol.get('GlobalSplitU')}")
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


# ---------------------------------------------------------------------------
# analyze
# ---------------------------------------------------------------------------

def _gmean(xs):
    xs = [x for x in xs if x and x > 0]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float("nan")


def cmd_analyze(args):
    """Per cell and per edited arm: measured delta vs the frozen prediction.

    Measured delta = mean(edit us) / mean(incumbent us) - 1 over all ABBA calls
    (and the same on min_us). The noise floor of a cell is the larger of
    --min-floor and the max |A/A| between the incumbent's two calls inside each
    block. Inert (S0) cells pass iff |delta| <= floor. Others are judged against
    [delta_best - floor, delta_worst + floor]. Guard: enable only when the edit is
    faster than the floor on BOTH mean_us and min_us.
    """
    with open(args.frozen, newline="") as fh:
        frozen = {int(r["cell"]): r for r in csv.DictReader(fh)}
    with open(args.timing, newline="") as fh:
        timing = list(csv.DictReader(fh))
    meta = {}
    if args.meta:
        with open(args.meta, newline="") as fh:
            meta = {int(r["cell"]): r for r in csv.DictReader(fh)}
    t = defaultdict(lambda: defaultdict(list))
    for r in timing:
        try:
            us = float(r["us"])
        except (TypeError, ValueError):
            continue
        t[int(r["cell"])][r["arm"]].append((int(r["block"]), us))
    out = []
    keep_meta = ("status", "inc_kernel", "sk3_kernel", "sk3_final", "sk3_selected",
                 "sk3_tiles", "sk3_skTiles", "sk3_partials", "sk3_dpOnly",
                 "sk3_changedBy", "sk3_effective", "sk5_ws_final", "sk5_ws_effective",
                 "sk5_ws_dpOnly", "sk5_ws_partials", "inc_norm_error",
                 "sk3_norm_error", "sk5_ws_norm_error", "iters")
    for cell, fr in sorted(frozen.items()):
        src = cell if not fr.get("duplicate_of") else int(fr["duplicate_of"])
        arms = t.get(src, {})
        base = {k: fr[k] for k in ("cell", "group", "file", "M", "N", "B", "K",
                                   "solution", "role", "stratum", "p1_stratum",
                                   "tiles", "iters", "gsu_eff", "sk_grid",
                                   "reduction", "delta_best", "delta_worst",
                                   "predicted_delta", "confidence")}
        base["duplicate_of"] = fr.get("duplicate_of", "")
        mm = meta.get(src, {})
        for k in keep_meta:
            if mm.get(k, "") != "":
                base[k] = mm[k]
        edits = [a for a in arms if a != "inc"]
        if "inc" not in arms or not edits:
            base["verdict"] = mm.get("status", "not measured")
            out.append(base)
            continue
        by_b_inc = defaultdict(list)
        for b, u in arms["inc"]:
            by_b_inc[b].append(u)
        aa = [v[1] / v[0] - 1.0 for _b, v in sorted(by_b_inc.items()) if len(v) >= 2]
        noise_abs = max(abs(x) for x in aa) if aa else float("nan")
        floor = max(args.min_floor, 0.0 if math.isnan(noise_abs) else noise_abs)
        inc = [u for _b, u in arms["inc"]]
        for arm in sorted(edits):
            row = dict(base, arm=arm)
            sk = [u for _b, u in arms[arm]]
            by_b = defaultdict(list)
            for b, u in arms[arm]:
                by_b[b].append(u)
            ratios = [st.mean(by_b[b]) / st.mean(by_b_inc[b]) - 1.0
                      for b in sorted(by_b_inc) if b in by_b]
            mean_d = st.mean(sk) / st.mean(inc) - 1.0
            min_d = min(sk) / min(inc) - 1.0
            lo, hi = float(fr["delta_best"] or 0), float(fr["delta_worst"] or 0)
            ran = mm.get(f"{arm}_final", "")
            fell_back = (mm.get(f"{arm}_dpOnly", "").startswith("y")
                         or (ran != "" and mm.get(f"{arm}_tiles", "") != ""
                             and ran == mm.get(f"{arm}_tiles")
                             and not fr["stratum"].startswith("S0")))
            if fr["stratum"].startswith("S0"):
                verdict = ("inert confirmed" if abs(mean_d) <= floor
                           else "INERT FALSIFIED")
            elif (lo - floor) <= mean_d <= (hi + floor):
                verdict = "inside bound"
            else:
                verdict = "better than bound" if mean_d < lo else "worse than bound"
            if fell_back:
                verdict += " (edit fell back to whole tiles)"
            guard = ("enable" if (mean_d < -floor and min_d < -floor)
                     else "keep incumbent")
            row.update(inc_mean_us=round(st.mean(inc), 3), inc_min_us=round(min(inc), 3),
                       edit_mean_us=round(st.mean(sk), 3), edit_min_us=round(min(sk), 3),
                       n_inc=len(inc), n_edit=len(sk),
                       meas_delta_mean=round(mean_d, 4), meas_delta_min=round(min_d, 4),
                       block_ratio_sd=round(st.pstdev(ratios), 4) if len(ratios) > 1 else "",
                       aa_noise_maxabs=round(noise_abs, 4) if not math.isnan(noise_abs) else "",
                       floor_used=round(floor, 4),
                       pred_error_mid=round(mean_d - float(fr["predicted_delta"] or 0), 4),
                       verdict=verdict, guard=guard)
            out.append(row)
    cols = []
    for r in out:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    meas = [r for r in out if "meas_delta_mean" in r]
    print(f"cells: {len(frozen)}, measured rows: {len(meas)}")
    by = defaultdict(list)
    for r in meas:
        by[(r["stratum"].split()[0], r["arm"])].append(r)
    print("| stratum | arm | cells | gmean edit/inc (mean_us) | median measured | "
          "median predicted mid | verdicts | guard enables |")
    print("|---|---|---:|---:|---:|---:|---|---:|")
    for (s_, arm), rs in sorted(by.items()):
        gm = _gmean([1 + r["meas_delta_mean"] for r in rs]) - 1
        vd = defaultdict(int)
        for r in rs:
            vd[r["verdict"]] += 1
        print(f"| {s_} | {arm} | {len(rs)} | {gm:+.2%} | "
              f"{st.median(r['meas_delta_mean'] for r in rs):+.2%} | "
              f"{st.median(float(r['predicted_delta'] or 0) for r in rs):+.2%} | "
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
        for v in ("sk3", "sk5_ws"):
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
        for v in ("sk3", "sk5_ws"):
            k = _cur(r, v)
            if k in r and r[k] != "":
                g = gate.get((r["out_file"], int(r[k])), {})
                if r.get(f"gate_{v}", "ok") == "ok":   # keep an earlier failure
                    r[f"gate_{v}"] = g.get("status", "missing")
                    r[f"gate_{v}_note"] = (g.get("note") or "")[:200]
        g = gate.get((r["out_file"], int(r[_cur(r, "inc")])), {})
        r["gate_inc"] = g.get("status", "missing")
        rm = renum.get(r["out_file"], {})
        for v in ("inc", "sk3", "sk5_ws"):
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
    if "_MXA" in fname:
        a += ["--scaleA", "3", "--scaleB", "3"]
    return a, ""


def cmd_benchargs(args):
    """One line per cell: cell|bench args|skip reason|expected incumbent name|MT token.

    With --logic-dir the incumbent's shipped SolutionNameMin is read from the
    scoped YAML so fe2_run.py can pick THIS cell's incumbent among the several
    a problem type lists; cells whose sk3 edit failed the gate are skipped.
    """
    import yaml
    with open(args.frozen, newline="") as fh:
        rows = list(csv.DictReader(fh))
    man, names = {}, {}
    if args.logic_dir:
        d = Path(args.logic_dir)
        with open(d / "manifest.csv", newline="") as fh:
            man = {r["cell"]: r for r in csv.DictReader(fh)}
        loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
        for f in d.glob("PTFE_*.yaml"):
            data = yaml.load(open(f), Loader=loader)
            for sol in data["Solutions"]:
                names[(f.name, int(sol["SolutionIndex"]))] = sol.get("SolutionNameMin", "")
    with open(args.out, "w") as fh:
        for r in rows:
            if r.get("duplicate_of"):
                continue
            a, why = bench_args(r)
            mr = man.get(r["cell"], {})
            if a and mr and mr.get("gate_sk3") != "ok":
                a, why = None, f"edit failed CPU gate: {mr.get('gate_sk3')} {mr.get('gate_sk3_note','')[:120]}"
            exp = (names.get((mr.get("out_file"), int(mr["inc_built_index"])), "")
                   if mr.get("inc_built_index", "") != "" else "")
            mt = f"MT{r['mt0']}x{r['mt1']}x{r['depthu']}"
            fh.write(f"{r['cell']}|{' '.join(a) if a else ''}|{why}|{exp}|{mt}\n")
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
    b = sub.add_parser("benchargs")
    b.add_argument("--frozen", required=True)
    b.add_argument("--logic-dir")
    b.add_argument("--out", required=True)
    b.set_defaults(fn=cmd_benchargs)
    a = sub.add_parser("analyze")
    a.add_argument("--frozen", required=True)
    a.add_argument("--timing", required=True)
    a.add_argument("--meta")
    a.add_argument("--min-floor", type=float, default=0.01)
    a.add_argument("--out", required=True)
    a.set_defaults(fn=cmd_analyze)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
