#!/usr/bin/env python3
"""Usage: codex_review_evidence.py [--logic] [--raw-root ~/pt-data]

Independent round-1 checks. Default: committed CSVs and a scalar FP8 witness.
--logic joins the original gfx1201 YAMLs; --raw-root checks local launch logs.
"""

import argparse
from collections import Counter, defaultdict
import csv
from io import StringIO
import math
from pathlib import Path
import re
from statistics import geometric_mean, mean, median, stdev
import struct
import subprocess


GRAPH = "7eda4f8f55a710a665374c645eed14c4802e7e69"
FP8 = "d841e9395c191baf5026202daf7fb56ec5db669d"
FEATURE = "b38ed6af435354a97ec6c9da7e6172e265da974b"
ROOT = Path(__file__).resolve().parents[2]
RESULTS = "bench/gfx1201/results/"


def table(commit, path):
    text = subprocess.check_output(
        ["git", "show", f"{commit}:polymorphic-tensile/{path}"], cwd=ROOT, text=True
    )
    return list(csv.DictReader(StringIO(text)))


def groups(rows, *fields):
    result = defaultdict(list)
    for row in rows:
        result[tuple(row[field] for field in fields)].append(row)
    return result


def geo(percent):
    return 100 * (geometric_mean(1 + value / 100 for value in percent) - 1)


def replay():
    with (ROOT / 'polymorphic-tensile' / RESULTS / 'codex_review_abba_gfx1201.csv').open() as source:
        data = list(csv.DictReader(source))
    for key, rows in groups(data, 'M', 'N', 'K', 'index').items():
        uid, = {row['uid'] for row in rows}
        results = []
        for (rep,), block in groups(rows, 'rep').items():
            if [row['slot'] for row in block] != 'base map0 map0 base nA nB'.split():
                raise ValueError(f'incomplete interleave: {key} repeat {rep}')
            keep = all(row['status'] == 'converged' and float(row['cv']) <= 0.20 for row in block)
            values = [keep]
            for metric in ('mean_us', 'min_us'):
                base1, edit1, edit2, base2, first, last = (float(row[metric]) for row in block)
                values.extend((100 * ((edit1 + edit2) / (base1 + base2) - 1),
                               200 * (last - first) / (last + first)))
            results.append(values)
        print('replay', key, uid, 'n, GM mean/min, null SD mean/min (all, then retained)')
        for subset in (results, [entry for entry in results if entry[0]]):
            print(len(subset), *(f'{function(entry[field] for entry in subset):+.2f}'
                                 for function, field in ((geo, 1), (geo, 3), (stdev, 2), (stdev, 4))))


def check_blocks(raw):
    for name in ('ab', 'pin_ab'):
        with (raw / 'graph-delta' / f'graph_delta_{name}.csv').open() as source:
            blocks = groups(csv.DictReader(source), 'shape', 'tokens', 'rep')
        reasons, retained = Counter(), set()
        for key, block in blocks.items():
            if [row['slot'] for row in block] != 'base su0 map0 map1 map1 map0 su0 base nA nB'.split():
                raise ValueError(f'bad interleave: {key}')
            reject = (any(not row['mean_us'] for row in block),
                      any(row['mean_us'] and row['status'] != 'converged' for row in block),
                      any(row['cv'] and float(row['cv']) > 0.20 for row in block))
            reasons[reject] += 1
            if not any(reject):
                retained.add(key)
        label = 'pin' if name == 'pin_ab' else 'ab'
        summary = table(GRAPH, RESULTS + f'graph_delta_{label}_summary_gfx1201.csv')
        if retained != set(groups(summary, 'shape', 'tokens', 'rep')):
            raise ValueError(f'wrong retained set: {label}')
        lost = {key[:2] for key in blocks} - {key[:2] for key in retained}
        print(name, 'missing/nonconverged/high CV', reasons, 'lost', sorted(lost))


def graph(logic):
    for name in ("ab", "pin"):
        data = table(GRAPH, RESULTS + f"graph_delta_{name}_summary_gfx1201.csv")
        floor = median(float(row["noise_pct"]) for row in data)
        print(name, "noise", floor, "%, by repeat: n, GM mean/min, median, equal-cell GM, "
              "mean/min agree, slower than floor")
        for label, rows in [("all", data), *groups(data, "tokens").items()]:
            for arm in ("su0", "map0", "map1"):
                field = arm + "_mean_pct"
                values = [float(row[field]) for row in rows]
                minima = [float(row[arm + "_min_pct"]) for row in rows]
                cells = groups(rows, "shape", "tokens")
                equal = geo(geo(float(row[field]) for row in cell) for cell in cells.values())
                print(label, arm, len(rows), f"{geo(values):+.2f} {geo(minima):+.2f}",
                      f"{median(values):+.2f} {equal:+.2f}",
                      sum(avg * low > 0 for avg, low in zip(values, minima)),
                      sum(value > floor for value in values))
    axis = table(GRAPH, RESULTS + "graph_delta_axis_gfx1201.csv")
    for key, rows in sorted(groups(axis, "mode", "arm").items()):
        print(key, sum(int(row["nonuniform"]) for row in rows), "/", sum(int(row["ran"]) for row in rows))
    choices = table(GRAPH, "data/graph_delta_samekernel_gfx1201.csv")
    flips = [row for row in choices if row["chosen"] == "A.rewire-mapping"]
    print("options", Counter(row["chosen"] for row in choices))
    print("exact zero", sum(float(row["optionA_predicted_delta_pct"]) == 0 for row in choices))
    print("unflagged equal/growing/shrinking", Counter(
        (int(row["spread_map0"]) > int(row["spread_now"])) -
        (int(row["spread_map0"]) < int(row["spread_now"])) for row in flips))
    if logic:
        check_stride(choices)


def check_stride(choices):
    from staggeru_effective import parse

    inputs = table(GRAPH, "data/benchset_gfx1201.csv")
    directory = ROOT / "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx1201"
    needed = {row["file"] for row in inputs}
    shifts = defaultdict(set)
    for path in directory.rglob("*.yaml"):
        if path.name not in needed:
            continue
        solutions, pairs = parse(path)
        for sizes, index in pairs:
            sol = solutions[index]
            key = (path.name, tuple(sizes[:4]), (sol["SolutionNameMin"] or "")[:120])
            shifts[key].add(sol["_staggerStrideShift"])
    distribution = Counter()
    for source, result in zip(inputs, choices, strict=True):
        size = tuple(int(source[field]) for field in ("M", "N", "batch", "K"))
        if any(source[field] != result[field] for field in ("M", "N", "K", "MT", "dtype")):
            raise ValueError("benchset and report no longer in matching order")
        shift, = shifts[source["file"], size, source["solution"]]
        distribution[shift, int(result["stride_shift"])] += 1
    print("YAML vs reported shift", distribution)


def narrow_witness():
    def rounded(value, fmt):
        return struct.unpack(fmt, struct.pack(fmt, value))[0]

    def operand(index, seed):
        bits = (seed ^ (index * 40503) ^ (2048 * 2246822519)) & 0xFFFFFFFF
        bits = ((bits ^ (bits >> 15)) * 2246822519) & 0xFFFFFFFF
        bits ^= bits >> 13
        half = rounded(rounded((bits % 20001 - 10000) / 10000, "f"), "e")
        quantum = 2 ** max(-9, math.frexp(half)[1] - 4)
        return round(half / quantum) * quantum

    terms = [operand(index, 1) * operand(index, 1 ^ 0xA5A5A5A5) for index in range(2048)]
    for label, order in [("natural", terms), ("ascending", sorted(terms))]:
        total = 0.0
        for term in order:
            total = rounded(total + term, "f")
        print(label, total.hex(), "reference", math.fsum(order).hex())


def check_axes(raw):
    confusion = Counter()
    for label in ("rowcol_narrow", "rowcol_wide", "threshold_wide"):
        rows = table(FP8, f"data/uso_fp8_{label}_gfx1201.csv")
        pairs = defaultdict(dict)
        for row in rows:
            types = "_".join(row[key] for key in ("a_type", "b_type", "d_type"))
            suffix = f"{row['layout']}_{row['M']}x{row['K']}"
            mode = row["uso"]
            if label == "threshold_wide":
                name = f"thr_{types}_wide_N{row['N']}_uso{mode}_{suffix}"
            else:
                fill = "_wide" if row["fill"] == "wide" else ""
                name = f"fp8_rowcol_{types}_{row['mode']}_uso{mode}{fill}_{suffix}x{row['N']}"
            path = raw / "uso-fp8/raw" / (name + ".txt")
            ran, refused, breaks = {}, set(), 0
            for line in path.read_text().splitlines():
                if line.startswith("ALGO_REFUSED "):
                    refused.add(line)
                elif line.startswith("ALGO "):
                    fields = line.split()
                    ran[fields[1]] = fields[7]
                    broken = int(fields[2]) > 1
                    breaks += broken
                    if label == "threshold_wide" and mode == "0":
                        width = int(re.search(r"_MT\d+x(\d+)x", fields[7]).group(1))
                        confusion[int(row["N"]) > width, broken] += 1
            if (len(ran), len(refused), breaks) != tuple(int(row[key]) for key in ('ran', 'refused', 'nonuniform')):
                raise ValueError(f"count mismatch: {path.name}")
            pairs[name.replace(f"uso{mode}", "uso")][mode] = (ran, refused)
        for name, pair in pairs.items():
            if pair["0"] != pair["1"]:
                raise ValueError(f"changed solution or refusal set: {name}")
        print(label, len(pairs), "matching ID/refusal sets; USO-on breaks",
              sum(int(row["nonuniform"]) for row in rows if row["uso"] == "1"))
    print("(predicted risk, observed break)", confusion)


def policy(raw):
    rows = table(FP8, "data/uso_policy_cells_gfx1201.csv")
    raw_cells = {}
    if raw:
        with (raw / "uso-fp8/uso_policy_ab.csv").open() as source:
            raw_cells = groups(csv.DictReader(source), "tokens", "a_type", "shape", "rep")
        for key, block in raw_cells.items():
            if [row['arm'] for row in block] != 'OFF1 ON1 POL1 POL2 ON2 OFF2 N1 N2'.split():
                raise ValueError(f'bad policy interleave: {key}')
        print('policy status by N', Counter((row['tokens'], row['status'])
                                             for block in raw_cells.values() for row in block))
    for (tokens,), band in sorted(groups(rows, "tokens").items()):
        null = [100 * (float(row["pol_us"]) / float(row[row["decision"] + "_us"]) - 1) for row in band]
        print(tokens, "signed/absolute median null", median(null), median(map(abs, null)))
        types = groups(band, "types")
        common = set.intersection(*({row["shape"] for row in sample} for sample in types.values()))
        for (dtype,), sample in sorted(types.items()):
            cells = groups(sample, "shape")
            deltas = [100 * (float(row["on_us"]) / float(row["off_us"]) - 1) for row in sample]
            paired = geo(geo(float(row["delta_on"]) for row in cells[shape,]) for shape in common)
            print(dtype, len(sample), len(cells), f"GM {geo(deltas):+.2f}, median {median(deltas):+.2f}, "
                  f"matched {len(common)} shapes {paired:+.2f}")
            if raw:
                minima, strict = [], []
                for row in sample:
                    arms = raw_cells[tokens, dtype.split("/")[0], row["shape"], row["rep"]]
                    if all(arm['status'] == 'converged' and float(arm['cv']) <= 0.20 for arm in arms):
                        strict.append(float(row['delta_on']))
                    off, on = [mean(float(arm["min_us"]) for arm in arms if arm["arm"].startswith(name))
                               for name in ("OFF", "ON")]
                    minima.append(100 * (on / off - 1))
                print(f"min GM {geo(minima):+.2f}, signs agree",
                      sum(avg * low > 0 for avg, low in zip(deltas, minima)),
                      f'strict n={len(strict)} GM {geo(strict):+.2f}')


def feature():
    for arch in ("gfx942", "gfx950"):
        rows = table(FEATURE, f"data/feature_enable_streamk_{arch}.csv")
        for label, subset in [("all", rows), ("main", [row for row in rows if row["group"].startswith(arch + "/")])]:
            print(arch, label, {field: sum(int(row[field]) for row in subset)
                                for field in ("entries", "sampled", "candidates")},
                  "S0", sum(int(row["entries"]) for row in subset if row["stratum"].startswith("S0")))
        code = table(FEATURE, f"data/feature_enable_codegen_{arch}.csv")
        pairs = groups([row for row in code if row["accepted"] == "yes"], "file", "solution")
        for before, after, field in [("base", "sk3", "lds"), ("sk5", "sk5_ws", "instructions")]:
            changes = Counter()
            for variants in pairs.values():
                values = {row["variant"]: int(row[field]) for row in variants}
                if before in values and after in values:
                    changes[values[after] - values[before]] += 1
            print(arch, before, after, field, changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logic", action="store_true")
    parser.add_argument("--raw-root", type=Path)
    options = parser.parse_args()
    replay()
    graph(options.logic)
    policy(options.raw_root)
    if options.raw_root:
        check_blocks(options.raw_root)
        check_axes(options.raw_root)
    narrow_witness()
    feature()
