#!/usr/bin/env python3
"""Usage: python3 -B e2_coverage.py E1C_DIR SELECTION_JSON OUTPUT_JSON (masked CPU)."""

import argparse
import os
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import e1c
import e2_prepare as prepare
from optgraph.bench import check_key
from optgraph.contracts import encode, require, sha256
from tensilelite.OptGraph import enumerate_edits


def examine(roster, selection, directory):
    rows = []
    for index in sorted(index for group in selection["eligible"] for index, _ in group):
        case = roster["cases"][roster["order"][index]]
        key = prepare.full_key(case["argv"][0])
        problem = dict(m=key["m"], n=key["n"], k=key["k"], batch=1)
        check_key(key, "gfx942", dict(problem=problem))
        identity = dict(solution_uid=case["solution_uid"])
        raw, binding = prepare.restrict(
            dict(key=key, identity=identity, installed=case["identity"]), stock=True
        )
        require(
            binding["solution_sha256"] == binding["specialized_sha256"],
            "modified solution",
        )
        require(raw.count(b"\n  GlobalSplitU: -1\n") == 1, "not an auto incumbent")
        path = directory / Path(binding["source"]).name
        path.write_bytes(raw)
        plan = enumerate_edits(path)
        (gap,) = plan["unresolved"]
        require(
            plan["source"]["logic_sha256"] == sha256(raw)
            and gap["problem"] == problem
            and gap["solution_id"] == case["solution_uid"]
            and "calculateAutoGSU" in gap["reasons"]["GlobalSplitU"]
            and not any(edit["param"] == "GlobalSplitU" for edit in plan["edits"]),
            "unexpected planner response",
        )
        rows.append(
            dict(
                index=index,
                binding=binding,
                uid=case["solution_uid"],
                installed=int(prepare.option(case["argv"][0], "--solution_index")),
                target=int(prepare.option(case["argv"][1], "--splitk")),
                reason=gap["reasons"]["GlobalSplitU"],
            )
        )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("selection", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    require(
        Path.cwd() == prepare.ROOT and os.getenv("HIP_VISIBLE_DEVICES") == "-1",
        "mask GPUs",
    )
    roster = e1c.pinned(args.archive / "bench.json", prepare.ROSTER)
    selection = e1c.pinned(
        args.selection,
        "7bbfbb83d72d5ef9fd12130462701055fb48d899807687e9fbeab5df990b9c22",
    )
    scratch = prepare.ROOT / prepare.SESSION / "build"
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=scratch) as directory:
        rows = examine(roster, selection, Path(directory))
    refused = Counter(
        prepare.option(roster["cases"][roster["order"][index]]["argv"][1], "--splitk")
        for index in selection["refused"]
    )
    unresolved = Counter(str(row["target"]) for row in rows)
    files = len({row["binding"]["source"] for row in rows})
    print(
        "retained files",
        files,
        "unsupported by target",
        refused,
        "auto by target",
        unresolved,
    )
    with args.output.open("xb") as output:
        output.write(
            encode(dict(files=files, unsupported=refused, auto=unresolved, rows=rows))
        )


if __name__ == "__main__":
    main()
