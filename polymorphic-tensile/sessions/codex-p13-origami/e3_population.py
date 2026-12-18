#!/usr/bin/env python3
"""Usage: python3 -B e3_population.py OUT [--workers 3] (masked CPU, from repo root).

E3 structural census. Never imports a scorer. See E3.md for environment and pins.
"""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import yaml

from optgraph.bench import (
    COMPUTE_INPUT,
    FNUZ,
    HIP_TYPE,
    KEY_COLUMNS,
    check_key,
    default_bias,
    dense_layout,
)
from optgraph.contracts import SchemaError, encode, require
from tensilelite.Contractions import InternalArgsSupport
from tensilelite.OptGraph.auto_gsu import AutoGSU
from tensilelite.OptGraph.enumerate import _names
from tensilelite.OptGraph.logic import _load_with_type
from tensilelite.OptGraph.oracle import Oracle, UnsupportedIncumbent


LOGIC = Path(
    "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942"
)
SEED = "E3-gfx942-304-v1"
INDEX = b"\nIndexOrder: [2, 3, 0, 1]\nExactLogic:\n"
ROW = re.compile(rb"^- - \[([0-9, ]+)\]\n  - \[(\d+), [^\n]+\]$", re.M)
DTYPES = {code: name for name, code in COMPUTE_INPUT.items()}
DEVICE = "gfx942:sramecc+:xnack-"


def masked():
    for api in ("HIP", "ROCR", "CUDA"):
        require(os.environ.get(api + "_VISIBLE_DEVICES") == "-1", "mask all devices")


def ticket(domain, *parts):
    return sha256(encode([SEED, domain, *parts])).hexdigest()


def files():
    return sorted(
        path
        for mode in ("Equality", "GridBased")
        for path in (LOGIC / mode).glob("*.yaml")
    )


def profile(problem):
    """One dense E1b-style instantiation. None of the optional alpha vectors is requested."""
    if any(
        problem.get(field)
        for field in ("Sparse", "GroupedGemm", "Gradient", "UseE", "OutputAmaxD")
    ):
        return "auxiliary_or_grouped"
    if (
        not problem["StridedBatched"]
        or problem.get("SwizzleTensorA")
        or problem.get("SwizzleTensorB")
    ):
        return "non_dense_or_swizzled"
    if problem["UseScaleAB"] not in ("", "Scalar"):
        return "scale_format"
    if problem["ComputeDataType"] != 0 or problem.get("F32XdlMathOp", 0) != 0:
        return "compute_type"
    if problem["UseBias"] and 0 not in problem["BiasDataTypeList"]:
        return "bias_type"
    left, right = problem["DataTypeA"], problem["DataTypeB"]
    if left == right and left in (13, 14):
        left, right = (11, 12) if left == 13 else (12, 11)
    output = problem["DestDataType"]
    if not {left, right, output} <= DTYPES.keys():
        return "data_type"
    key = dict.fromkeys(KEY_COLUMNS, 0)
    bias = int(bool(problem["UseBias"]))
    scalar = int(problem["UseScaleAB"] == "Scalar")
    key.update(
        transA="T" if problem["TransposeA"] else "N",
        transB="T" if problem["TransposeB"] else "N",
        a_type=DTYPES[left],
        b_type=DTYPES[right],
        c_type=DTYPES[output],
        d_type=DTYPES[output],
        compute_type="f32_r",
        compute_input_type_a=left,
        compute_input_type_b=right,
        aux_type=HIP_TYPE[DTYPES[output]],
        bias_vector=bias,
        bias_type=0 if bias else HIP_TYPE[default_bias(DTYPES[left], DTYPES[output])],
        epilogue=4 if bias else 1,
        scaleA=scalar,
        scaleB=scalar,
        scaleA_format=scalar,
        scaleB_format=scalar,
        scaleC=int(problem["UseScaleCD"]),
        scaleD=int(problem["UseScaleCD"]),
        uniform_summation_order=1,
        gcnArchName=DEVICE,
        CUs=304,
    )
    return key


def full_key(template, dimensions, split):
    rows, cols, batch, depth, *leading = dimensions
    layout = dense_layout(rows, cols, depth, template["transA"], template["transB"])
    if leading and leading != [layout[field] for field in ("ldd", "ldc", "lda", "ldb")]:
        return "non_dense_leading_dimensions"
    if batch == 1:
        layout.update(stride_a=0, stride_b=0, stride_c=0, stride_d=0)
    key = dict(template, m=rows, n=cols, k=depth, batch_count=batch, **layout)
    problem = dict(m=rows, n=cols, k=depth, batch=batch)
    try:
        edit = {
            "problem": problem,
            "param": "GlobalSplitU",
            "from": split,
            "to": 1,
            "derived_changes": {"AutoGSU": [-1, split]},
        }
        check_key(key, "gfx942", edit)
    except SchemaError as error:
        return "verifier: " + str(error)
    return key


def prepare(solution, arch):
    if solution["GlobalSplitU"] != -1:
        return "not_automatic"
    try:
        oracle = Oracle(solution)
    except UnsupportedIncumbent:
        return "unsupported_incumbent"
    resolver = AutoGSU.bind(oracle.base, arch)
    if resolver is None:
        return "unbound"
    if not InternalArgsSupport.FromOriginalState(oracle.base).gsu:
        return "no_user_gsu"
    if not oracle.evaluate("GlobalSplitU", 1).legal:
        return "illegal_removal"
    return resolver


def scan(path, output):
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    head, tail = raw.split(b"\nExactLogic:\n")
    exact, rest = tail.split(b"\nRangeLogic:")
    exact = exact.split(b"\nIndexOrder:", 1)[0]
    total = exact.count(b"- - [")
    require(
        total > 0 and exact.count(b"\n") + 1 == 2 * total, "unexpected exact encoding"
    )
    counts = Counter()
    frame = dict(
        schema="e3/file/1",
        file=str(path),
        sha256=digest,
        exact=total,
        counts=counts,
        rows=[],
    )
    if not re.search(rb"^(?:  |- )GlobalSplitU: -1$", raw, re.M):
        counts["not_automatic"] = total
    else:
        header, solutions = raw.split(b"\nSolutions:\n")
        require(INDEX in solutions, "unexpected exact index order")
        template = profile(yaml.load(header, Loader=yaml.CSafeLoader)["ProblemType"])
        with TemporaryDirectory(dir=output) as scratch:
            source = Path(scratch) / path.name
            source.write_bytes(head + b"\nExactLogic: []\nRangeLogic:" + rest)
            logic, mode = _load_with_type(source)
        require(mode in ("GridBased", "Equality"), "unsupported library mode")
        resolvers = {}
        buckets = {}
        for ordinal, match in enumerate(ROW.finditer(exact)):
            slot = int(match[2])
            if slot not in resolvers:
                resolvers[slot] = prepare(logic.solutions[slot], logic.architecture)
            resolver = resolvers[slot]
            if isinstance(resolver, str):
                counts[resolver] += 1
                continue
            dimensions = [int(value) for value in match[1].split(b", ")]
            split = resolver.resolve(*dimensions[:4])
            if split is None or split == 1:
                counts["unresolved" if split is None else "split_one"] += 1
                continue
            key = (
                template
                if isinstance(template, str)
                else full_key(template, dimensions, split)
            )
            if isinstance(key, str):
                counts[key] += 1
                continue
            counts["eligible"] += 1
            if slot not in buckets:
                solution = logic.solutions[slot]
                buckets[slot] = dict(
                    slot=slot,
                    uid=solution.get("SolutionUID"),
                    symbol=_names(solution)[1],
                    fnuz_output=key["d_type"] in FNUZ,
                    eligible=0,
                )
            row = buckets[slot]
            row["eligible"] += 1
            draw = ticket("exact", digest, ordinal)
            if draw < row.get("draw", "~"):
                row.update(
                    draw=draw, exact_index=ordinal, dimensions=dimensions, split=split
                )
        frame["rows"] = [buckets[slot] for slot in sorted(buckets)]
    require(sum(counts.values()) == total, f"exact parse lost rows in {path}")
    (output / (digest + ".json")).write_bytes(encode(frame))
    return str(path.relative_to(LOGIC)), total, dict(counts), len(frame["rows"])


def cached(path, output):
    digest = sha256(path.read_bytes()).hexdigest()
    data = json.loads((output / (digest + ".json")).read_bytes())
    require(data["file"] == str(path) and data["sha256"] == digest, "stale census")
    return data


def main():
    masked()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(scan, path, args.output) for path in files()]
        for job in jobs:
            print(*job.result(), flush=True)


if __name__ == "__main__":
    main()
