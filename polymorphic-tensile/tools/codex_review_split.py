#!/usr/bin/env python3
"""Usage: codex_review_split.py FEATURE_ENABLE_PY [--arch gfx942|gfx950] [--main-only]

Audit the submitted predictor against its own incumbent split equation, CPU only.
FEATURE_ENABLE_PY is the trusted, locally exported file from the reviewed commit.
Shares its corpus parser and predicted labels, not its inference of equal work.
"""

import argparse
from collections import Counter
import importlib.util
from pathlib import Path

import streamk_corpus as corpus


LOGIC = (Path(__file__).resolve().parents[2] / "projects/hipblaslt/library/src/amd_detail"
         / "rocblaslt/src/Tensile/Logic/asm_full")


def audit_file(tool, path, arch):
    record = corpus.parse_file(path)
    if record.get("error"):
        raise ValueError(record["error"])
    counts = Counter()
    if not corpus.default_selectable(record["perf_metric"]):
        return counts
    units = tool._cu_for(path, arch, None)
    widths = tool._problem_bytes(path)
    occupancy, workspace = tool._solution_scalar_maps(path)
    for index, solution in record["solutions"].items():
        solution["occupancy"] = occupancy.get(index, 1)
        solution["ws_per_elem_c"] = workspace.get(index)
    for sizes, index in record["entries"]:
        solution = record["solutions"].get(index)
        if not solution or len(sizes) < 4:
            counts["skipped"] += 1
            continue
        strategy = solution["policy"][0]
        if strategy not in ("None", "DataParallel"):
            counts["S6" if strategy == "(unrecorded)" else "S5"] += 1
            continue
        rows, cols, batch, inner = sizes[:4]
        prediction = tool.predict_entry(rows, cols, batch, inner, solution, units,
                                        *widths, 128 * 1024**2, 0.015)
        if prediction is None:
            counts["skipped"] += 1
            continue
        counts["DP"] += 1
        stratum = prediction["stratum"].split()[0]
        counts[stratum] += 1
        if prediction["decision"] == "candidate":
            counts["candidates"] += 1
            counts["point_candidates"] += prediction["confidence"] == "point"

        tile_m, tile_n = solution["mt0"], solution["mt1"]
        tiles = (-(-rows // tile_m)) * (-(-cols // tile_n)) * max(batch, 1)
        recorded = solution["gsu"]
        automatic = recorded == -1
        if automatic:
            counts["auto_recorded"] += 1
            split = max(1, min(units // tiles, inner // (3 * solution["depthu"])))
        else:
            split = max(1, recorded or 1)
        if stratum.startswith("S0") and split > 1:
            counts[f"{stratum}_{'auto' if automatic else 'fixed'}_split"] += 1
        if stratum == "S2" and tiles % prediction["sk_grid"] == 0:
            counts["S2_whole_tiles"] += 1
        if stratum == "S4" and automatic:
            counts["S4_auto"] += 1
            counts["S4_auto_candidates"] += prediction["decision"] == "candidate"
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", type=Path)
    parser.add_argument("--arch", choices=("gfx942", "gfx950"), default="gfx942")
    parser.add_argument("--main-only", action="store_true")
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("feature_enable", args.tool)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    arch = "aquavanjaram" if args.arch == "gfx942" else args.arch
    total = Counter()
    for profile in sorted((LOGIC / arch).iterdir()):
        if not profile.is_dir() or (args.main_only and profile.name != args.arch):
            continue
        counts = Counter()
        for path in sorted(profile.rglob("*.yaml")):
            counts.update(audit_file(tool, path, arch))
        print(profile.name, dict(sorted(counts.items())), flush=True)
        total.update(counts)
    if not total["DP"]:
        parser.error("no incumbent entries examined")
    print("total", dict(sorted(total.items())))


if __name__ == "__main__":
    main()
