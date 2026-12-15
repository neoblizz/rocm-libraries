#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage: staggeru_classify.py --arch gfx1201 --num-cu 64 --l2-mib 8 [--out DIR]
                            [--logic-root DIR] [--bench-per-stratum N] [--quiet]

Ask the project's own analytical model whether the shipped StaggerU is justified.

Section 6.2 of polymorphic-tensile/notes/staggeru.md classifies every shipped
problem-size entry by how sensitive it is to removing StaggerU. Class 0 (the
stagger is already clamped to nothing) is settled by staggeru_effective.py. This
tool settles the rest by porting origami::select_staggerU() -- the analytical
StaggerU predictor already in shared/origami -- and running it offline over
every *active* entry:

  Class 1  origami would NOT stagger this shape      -> removal is neutral/positive
  Class 2  origami WOULD stagger it                  -> the risk set; these get benchmarks
  Class 3  Class 2 where origami's recommended       -> stratify separately, the
           StaggerUMapping disagrees with the shipped one   mapping is the live variable

The port is of shared/origami/src/origami/origami.cpp:618-830 at develop
9adc6cf750. Hardware inputs come from the command line rather than from HIP, so
the result is reproducible on a machine without the part attached and so the
inputs behind any quoted number stay visible.

Sweeping those inputs (notes/staggeru.md 4.6.1) shows --l2-mib changes nothing
at all on this corpus (origami's L2-capacity branch never fires on RDNA4) and
--num-cu moves the Class 1 count by 0.03% across a 3x range. Only the Class 3
mapping split is materially CU-sensitive.

**What this is and is not.** It is the analytical model's opinion about shapes
the library already ships. It is NOT a reproduction of runtime behaviour: at run
time origami::select_staggerU is only consulted for persistent solutions with
skgrid != 0, WGM == 0 and WGMXCC == -1 (ContractionSolution.cpp:1625-1626), which
essentially no shipped RDNA solution satisfies -- they take their StaggerU
straight from the logic YAML. So a Class 1 verdict means "the model that ships in
this repo would not have asked for a stagger here", which is evidence about the
removal, not a statement about what the kernel does today.

Outputs (under --out):
  classify_<arch>.json   class counts, origami's refusal-reason histogram, agreement
  classify_<arch>.md     the same as markdown tables for the note
  benchset_<arch>.csv    a stratified benchmark set drawn from Class 2/3 entries
"""

import argparse
import csv
import importlib.util
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

_here = Path(__file__).resolve()
_repo = _here.parents[2]

# Reuse the shared logic-YAML parser.
_spec = importlib.util.spec_from_file_location("staggeru_effective", _here.parent / "staggeru_effective.py")
_eff = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_eff)

# The real type table, so the enum->bytes mapping is not hand-maintained here.
# Utilities/DataTypes.py is pure Python (no rocisa import); its ordering matches
# rocisa's DataTypeEnum, and Common/DataType.py:240 defines numBytes = reg * 4.
_dt_path = _repo / "projects/hipblaslt/tensilelite/tensilelite/Utilities/DataTypes.py"
_dt_spec = importlib.util.spec_from_file_location("hipblaslt_datatypes", _dt_path)
_dt = importlib.util.module_from_spec(_dt_spec)
_dt_spec.loader.exec_module(_dt)
_TYPE_BYTES = [p.reg * 4 for p in _dt.TYPE_PROPERTIES.values()]

for _k in ("MacroTile0", "MacroTile1", "DepthU", "WorkGroupMapping", "StaggerU",
           "StaggerUMapping", "_staggerStrideShift", "GlobalSplitU", "PrefetchGlobalRead",
           "NonTemporalA", "NonTemporalB", "TemporalHintA", "TemporalHintB",
           "SolutionNameMin", "SolutionUID", "SolutionIndex"):
    _eff.WANTED.add(_k)


# <arch>_Cijk_<Atoken>_<Btoken>_<typecode>_<rest>.yaml
RE_FNAME = re.compile(r"^(?P<arch>gfx\w+)_Cijk_(?P<a>A\w+?)_(?P<b>B\w+?)_(?P<rest>.*)\.yaml$")


def name_tags(fname):
    """(data-type code, NN/NT/TN/TT) from the logic file name; ('?','?') if it does not match."""
    m = RE_FNAME.match(fname)
    if not m:
        return "?", "?"
    at = "N" if m.group("a").startswith("Ailk") else ("T" if m.group("a").startswith("Alik") else "?")
    bt = "N" if m.group("b").startswith("Bljk") else ("T" if m.group("b").startswith("Bjlk") else "?")
    rest = m.group("rest")
    return (rest.split("_")[0] if rest else "?"), at + bt


def dtype_bytes(enum_value):
    if not isinstance(enum_value, int) or not (0 <= enum_value < len(_TYPE_BYTES)):
        return None
    return _TYPE_BYTES[enum_value]


def ceil_div(a, b):
    return (a + b - 1) // b if b else 0


def cache_hint(non_temporal, temporal_hint):
    """ContractionSolution.hpp:338-348. hasTemporalHint is modelled as "a hint is set"."""
    if isinstance(temporal_hint, int) and temporal_hint > 0:
        return 4 if temporal_hint in (1, 3) else 0
    return non_temporal if isinstance(non_temporal, int) else 0


def select_staggerU(M, N, K, batch, mt_m, mt_n, mt_k, bpe_a, bpe_b,
                    nta, ntb, num_cus, num_xcd, l2_capacity, sk_grid, wgm):
    """Port of origami::select_staggerU (origami.cpp:618-830).

    Returns (mapping, staggerU, strideShift, reason). reason names the branch that
    produced a zero answer, or "stagger" when it recommends one.
    """
    if M < 1 or N < 1 or K < 1 or batch < 1:
        return 0, 0, 0, "invalid_size"
    # The gfx1250 unconditional early exit (origami.cpp:657-658) is not modelled:
    # this tool is only pointed at RDNA3/4 parts.
    num_cus_per_xcd = num_cus // num_xcd
    num_mt_m = ceil_div(M, mt_m)
    num_mt_n = ceil_div(N, mt_n)
    num_mt_k = ceil_div(K, mt_k)
    num_mts = num_mt_m * num_mt_n
    split_factor = ceil_div(sk_grid, num_mts)

    if batch != 1:
        return 0, 0, 0, "batch_ne_1"
    if num_mt_k > 64:
        return 0, 0, 0, "numMT_K_gt_64"
    if split_factor > 1:
        return 0, 0, 0, "splitk"

    def next_pow2(v):
        p = 2
        while p < v:
            p <<= 1
        return p

    L2_CACHE_LINE_BYTES = 128
    min_bpe = min(bpe_a, bpe_b)
    bytes_per_k_iter = int(mt_k * min_bpe)
    min_shift = 0
    while (bytes_per_k_iter << min_shift) < L2_CACHE_LINE_BYTES and min_shift < 5:
        min_shift += 1
    stride_shift = min_shift
    max_su = num_mt_k >> stride_shift
    p = 1
    while p * 2 <= max_su:
        p <<= 1
    max_su = min(p, 32)

    if max_su == 1:
        return 0, 0, 0, "few_k_slices"
    if nta > 3:
        return 0, max_su, stride_shift, "stagger_nta"
    if ntb > 3:
        return 1, max_su, stride_shift, "stagger_ntb"

    abs_wgm = abs(wgm)
    num_wgs_per_l2_tile = ceil_div(sk_grid, num_xcd) if sk_grid > num_mts else ceil_div(num_mts, num_xcd)
    num_wgs_per_l2_tile = min(num_wgs_per_l2_tile, num_cus_per_xcd)
    if wgm > 0:
        l2_n = min(abs_wgm, num_mt_n)
        l2_m = min(ceil_div(num_wgs_per_l2_tile, l2_n), num_mt_m)
        while l2_m * l2_n < num_wgs_per_l2_tile and l2_n < num_mt_n:
            l2_n += 1
        if num_wgs_per_l2_tile % l2_n != 0:
            l2_m = min(l2_m + 1, num_mt_m)
    elif wgm < 0:
        l2_m = min(abs_wgm, num_mt_m)
        l2_n = min(ceil_div(num_wgs_per_l2_tile, l2_m), num_mt_n)
        while l2_m * l2_n < num_wgs_per_l2_tile and l2_m < num_mt_m:
            l2_m += 1
        if num_wgs_per_l2_tile % l2_m != 0:
            l2_n = min(l2_n + 1, num_mt_n)
    else:
        # origami prints an error and returns {0,0,0} for WGM 0.
        return 0, 0, 0, "wgm_zero"

    if wgm > 0:
        a_cont = l2_n * l2_n * mt_m * bpe_a
        b_cont = l2_m * mt_n * bpe_b
    else:
        a_cont = l2_n * mt_m * bpe_a
        b_cont = l2_m * l2_m * mt_n * bpe_b
    l2_mapping = 0 if b_cont > a_cont else 1
    l2_value = min(l2_m, num_mt_m) if l2_mapping == 0 else min(l2_n, num_mt_n)
    l2_value = min(l2_value, max_su)

    if l2_mapping == 0:
        working_set = mt_k * (l2_m * mt_m * bpe_a + min(l2_value, l2_m) * l2_n * mt_n * bpe_b)
    else:
        working_set = mt_k * (min(l2_value, l2_n) * l2_m * mt_m * bpe_a + l2_n * mt_n * bpe_b)
    if working_set > 0.95 * l2_capacity:
        return 0, 0, 0, "l2_capacity"
    if l2_value == max_su:
        return l2_mapping, max_su, stride_shift, "stagger"

    num_xcd_m = ceil_div(num_mt_m, l2_m)
    num_xcd_n = ceil_div(num_mt_n, l2_n)
    mall_mapping = 0 if num_xcd_m > num_xcd_n else 1

    if l2_mapping == mall_mapping:
        out_mapping, out_su = l2_mapping, max_su
    else:
        winner, loser = max(a_cont, b_cont), min(a_cont, b_cont)
        contention_close = winner < 2 * loser
        tile_asymmetric = max(l2_m, l2_n) > 2 * min(l2_m, l2_n)
        if contention_close and tile_asymmetric:
            out_mapping, out_su = mall_mapping, max_su
        else:
            out_mapping, out_su = l2_mapping, l2_value

    out_su = min(next_pow2(out_su), max_su)
    if out_su <= 2:
        return 0, 0, 0, "final_le_2"
    return out_mapping, out_su, stride_shift, "stagger"


def problem_types(path):
    """(DataTypeA, DataTypeB) from the top-level ProblemType.

    Older logic files carry only the unified `DataType:` and no per-operand split; fall
    back to it, which is what it means (A and B share the type). Without this fallback the
    pre-split archs lose most of their entries to "missing model inputs" -- on gfx1103 six
    of the 46 files account for 76% of the active entries.
    """
    a = b = unified = None
    with open(path, "r", errors="replace") as fh:
        for line in fh:
            t = line.strip()
            if a is None and t.startswith("DataTypeA:"):
                a = _eff.scalar(t.split(":", 1)[1])
            elif b is None and t.startswith("DataTypeB:"):
                b = _eff.scalar(t.split(":", 1)[1])
            elif unified is None and t.startswith("DataType:"):
                unified = _eff.scalar(t.split(":", 1)[1])
            if a is not None and b is not None:
                break
            if t.startswith("Solutions:") or t.startswith("- - 1LDSBuffer"):
                break
    return (a if a is not None else unified), (b if b is not None else unified)


def run(args):
    adir = args.logic_root / args.arch
    if not adir.is_dir():
        sys.exit(f"no such arch dir: {adir}")
    l2_bytes = int(args.l2_mib * 1024 * 1024)
    agg = {
        "arch": args.arch,
        "num_cu": args.num_cu,
        "num_xcd": args.num_xcd,
        "l2_mib": args.l2_mib,
        "active_entries": 0,
        "class1_no_stagger": 0,
        "class2_stagger": 0,
        "class3_mapping_disagrees": 0,
        "skipped_missing_inputs": 0,
        "not_evaluated_why": Counter(),
        "refusal_reason": Counter(),
        "origami_su": Counter(),
        "shipped_vs_origami_su": Counter(),
        "mapping_agreement": Counter(),
        "class1_by_dtype": Counter(),
        "class2_by_dtype": Counter(),
        "full_agreement": Counter(),
        "shift_agreement": Counter(),
    }
    strata = defaultdict(list)

    for fp in sorted(adir.rglob("*.yaml")):
        sols, pairs = _eff.parse(fp)
        if not pairs:
            continue
        dta, dtb = problem_types(fp)
        bpe_a, bpe_b = dtype_bytes(dta), dtype_bytes(dtb)
        dcode, ttag = name_tags(fp.name)
        for sizes, idx in pairs:
            M, N, batch, k = sizes[0], sizes[1], sizes[2], sizes[3]
            if not (0 <= idx < len(sols)):
                continue
            sol = sols[idx]
            su = sol.get("StaggerU") or 0
            if su == 0:
                continue
            eff, _ = _eff.effective_staggeru(k, sol)
            if eff is None or eff <= 1:
                continue  # Class 0, settled in staggeru_effective.py
            agg["active_entries"] += 1
            mt_m, mt_n, mt_k = sol.get("MacroTile0"), sol.get("MacroTile1"), sol.get("DepthU")
            wgm = sol.get("WorkGroupMapping")
            # Why an entry can be outside the model's domain. Kept as a visible per-reason
            # breakdown rather than one silent counter: a quiet skip bucket is how a
            # missing-DataTypeA fallback once turned 76% of an arch's entries into a
            # biased subset that still printed a confident percentage.
            reason_skip = None
            if not all(isinstance(x, int) and x > 0 for x in (mt_m, mt_n, mt_k)):
                reason_skip = "missing_macrotile_or_depthu"
            elif bpe_a is None or bpe_b is None:
                reason_skip = "unknown_data_type"
            elif not isinstance(wgm, int):
                reason_skip = "wgm_missing"
            elif wgm == 0:
                # origami refuses WGM 0 as unsupported input (origami.cpp:746-748), printing
                # an error rather than returning a considered verdict. Counting these as
                # "no stagger wanted" would inflate Class 1 on a technicality.
                reason_skip = "wgm_zero_model_not_applicable"
            if reason_skip:
                agg["skipped_missing_inputs"] += 1
                agg["not_evaluated_why"][reason_skip] += 1
                continue
            nta = cache_hint(sol.get("NonTemporalA"), sol.get("TemporalHintA"))
            ntb = cache_hint(sol.get("NonTemporalB"), sol.get("TemporalHintB"))
            # skGrid = 0: the non-Stream-K path. Verified sound for this corpus -- every
            # shipped gfx1200/gfx1201 solution carries StreamK: 0 (or omits the key, which
            # defaults to 0). With skGrid 0, origami's split_factor is 0 (no split-K exit) and
            # numWGsPerL2Tile falls to ceil(numMTs / numXCD), which is the plain-GEMM case.
            mapping, o_su, o_shift, reason = select_staggerU(
                M, N, k, batch, mt_m, mt_n, mt_k,
                bpe_a, bpe_b, nta, ntb, args.num_cu, args.num_xcd, l2_bytes, 0, wgm)
            agg["refusal_reason"][reason] += 1
            if o_su == 0:
                agg["class1_no_stagger"] += 1
                agg["class1_by_dtype"][dcode] += 1
            else:
                agg["class2_stagger"] += 1
                agg["class2_by_dtype"][dcode] += 1
                agg["origami_su"][str(o_su)] += 1
                agg["shipped_vs_origami_su"][f"{su}->{o_su}"] += 1
                shipped_map = sol.get("StaggerUMapping")
                same = (shipped_map == mapping)
                shipped_shift = sol.get("_staggerStrideShift")
                agg["shift_agreement"][
                    "agree" if shipped_shift == o_shift else f"shipped{shipped_shift}->origami{o_shift}"] += 1
                agg["full_agreement"][
                    "all three agree" if (su == o_su and same and shipped_shift == o_shift)
                    else "SU+mapping agree, shift differs" if (su == o_su and same)
                    else "differs"] += 1
                agg["mapping_agreement"]["agree" if same else "disagree"] += 1
                if not same:
                    agg["class3_mapping_disagrees"] += 1
                strata[(dcode, ttag, str(eff), str(mapping),
                        "map_disagree" if not same else "map_agree")].append(
                    {"file": fp.name, "dtype": dcode, "transpose": ttag,
                     "M": M, "N": N, "batch": batch, "K": k,
                     "MT": f"{mt_m}x{mt_n}x{mt_k}",
                     "shipped_SU": su, "effective_SU": eff, "origami_SU": o_su,
                     "shipped_SUM": sol.get("StaggerUMapping"), "origami_SUM": mapping,
                     "WGM": wgm, "solution": (sol.get("SolutionNameMin") or "")[:120]})
    return agg, strata


def pct(n, d):
    return "n/a" if not d else f"{100.0 * n / d:.1f}%"


def write_md(agg, strata, out, bench_rows):
    a = agg
    L = [f"# Origami's verdict on the shipped StaggerU, {a['arch']}", "",
         f"Hardware inputs: {a['num_cu']} CU, {a['num_xcd']} XCD, {a['l2_mib']} MiB L2.", "",
         f"- active (Class 0 excluded) entries evaluated: {a['active_entries']}",
         f"- not evaluable (outside the model's domain): {a['skipped_missing_inputs']}"
         + (f" — {dict(a['not_evaluated_why'].most_common())}" if a['skipped_missing_inputs'] else ""),
         f"- **Class 1 — origami would NOT stagger: {a['class1_no_stagger']} "
         f"({pct(a['class1_no_stagger'], a['active_entries'] - a['skipped_missing_inputs'])})**",
         f"- **Class 2 — origami WOULD stagger: {a['class2_stagger']} "
         f"({pct(a['class2_stagger'], a['active_entries'] - a['skipped_missing_inputs'])})**",
         f"- Class 3 — of Class 2, origami's mapping disagrees with the shipped one: "
         f"{a['class3_mapping_disagrees']} ({pct(a['class3_mapping_disagrees'], a['class2_stagger'])})",
         "",
         "## Why origami declines to stagger (branch that returned zero)", "",
         "| reason | entries |", "|---|--:|"]
    for k, v in a["refusal_reason"].most_common():
        L.append(f"| `{k}` | {v} |")
    L += ["", "## Where origami does stagger: its recommended StaggerU", "",
          "| origami StaggerU | entries |", "|---|--:|"]
    for k, v in sorted(a["origami_su"].items(), key=lambda x: int(x[0])):
        L.append(f"| {k} | {v} |")
    L += ["", "## Shipped StaggerU -> origami's recommendation", "",
          "| transition | entries |", "|---|--:|"]
    for k, v in a["shipped_vs_origami_su"].most_common(12):
        L.append(f"| `{k}` | {v} |")
    L += ["", "## Agreement between the shipped triple and origami's recommendation", "",
          "| verdict | entries |", "|---|--:|"]
    for k, v in a["full_agreement"].most_common():
        L.append(f"| {k} | {v} |")
    L += ["", "| stride shift | entries |", "|---|--:|"]
    for k, v in a["shift_agreement"].most_common(8):
        L.append(f"| `{k}` | {v} |")
    L += ["", f"## Stratified benchmark set: {len(strata)} populated strata, "
          f"{len(bench_rows)} shapes drawn", "",
          "Strata are (data-type code x transpose layout x effective StaggerU x origami mapping "
          "x mapping agreement).",
          "See `benchset_<arch>.csv`.", ""]
    (out / f"classify_{a['arch']}.md").write_text("\n".join(L))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arch", default="gfx1201")
    ap.add_argument("--num-cu", type=int, required=True, help="e.g. 64 for the RX 9070 XT")
    ap.add_argument("--num-xcd", type=int, default=1, help="1 for every RDNA part (hardware.cpp:236)")
    ap.add_argument("--l2-mib", type=float, required=True, help="one L2's capacity in MiB")
    ap.add_argument("--logic-root", type=Path, default=_repo
                    / "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full")
    ap.add_argument("--out", type=Path, default=Path(os.path.expanduser("~/pt-data/staggeru")))
    ap.add_argument("--bench-per-stratum", type=int, default=5)
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    agg, strata = run(args)

    rng = random.Random(args.seed)
    bench_rows = []
    for key, rows in sorted(strata.items(), key=lambda kv: str(kv[0])):
        pick = rows if len(rows) <= args.bench_per_stratum else rng.sample(rows, args.bench_per_stratum)
        for r in pick:
            bench_rows.append({"stratum": "|".join(key), **r})
    if bench_rows:
        with open(args.out / f"benchset_{args.arch}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(bench_rows[0].keys()))
            w.writeheader()
            w.writerows(bench_rows)

    out = {k: (dict(v.most_common()) if isinstance(v, Counter) else v) for k, v in agg.items()}
    out["populated_strata"] = len(strata)
    out["bench_shapes"] = len(bench_rows)
    (args.out / f"classify_{args.arch}.json").write_text(json.dumps(out, indent=1))
    write_md(agg, strata, args.out, bench_rows)

    nev = agg["skipped_missing_inputs"]
    if nev and nev > 0.005 * max(agg["active_entries"], 1):
        print(f"WARNING: {args.arch}: {nev} of {agg['active_entries']} active entries "
              f"({100*nev/agg['active_entries']:.1f}%) were not evaluable "
              f"({dict(agg['not_evaluated_why'].most_common())}); the class percentages below "
              f"are over the evaluated subset only.", file=sys.stderr)
    if not args.quiet:
        ev = agg["active_entries"] - agg["skipped_missing_inputs"]
        print(f"{args.arch}: active={agg['active_entries']} evaluated={ev} "
              f"class1(no stagger)={agg['class1_no_stagger']} ({pct(agg['class1_no_stagger'], ev)}) "
              f"class2(stagger)={agg['class2_stagger']} class3(map disagrees)="
              f"{agg['class3_mapping_disagrees']} strata={len(strata)} bench={len(bench_rows)}")
    print(f"wrote {args.out}/classify_{args.arch}.{{json,md}}"
          + (f", benchset_{args.arch}.csv" if bench_rows else ""))


if __name__ == "__main__":
    main()
