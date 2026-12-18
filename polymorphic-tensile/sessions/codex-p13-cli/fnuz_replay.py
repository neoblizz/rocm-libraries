#!/usr/bin/env python3
"""Usage: python3 -B fnuz_replay.py E1C_DIR E2_SELECTION_JSON (read-only, masked CPU)."""

import argparse
import os
from collections import Counter
from pathlib import Path

import e1c
import e2_prepare
import e2_protocol
from optgraph.bench import FNUZ, bench_argv, check_key, file_sha256
from optgraph.contracts import encode, require, sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("selection", type=Path)
    args = parser.parse_args()
    require(os.environ.get("HIP_VISIBLE_DEVICES") == "-1", "mask GPUs")
    roster = e1c.pinned(args.archive / "bench.json", e2_prepare.ROSTER)
    selection = e1c.pinned(args.selection, e2_protocol.SELECTION)
    root = args.archive / "run"
    journals = [
        file_sha256(root / f"records/{index:03}.json") for index in range(e1c.COUNT)
    ]
    require(sha256(encode(journals)) == selection["records"], "different E1c journals")
    counts, winners, bound = Counter(), [], []
    for index, identifier in enumerate(roster["order"]):
        case = roster["cases"][identifier]
        key = e2_prepare.full_key(case["argv"][0])
        if key["d_type"] not in FNUZ:
            continue
        require(case["index"] == index, "different case order")
        decision, identity, digest, inventory = e2_prepare.replay(
            root,
            case,
            identifier,
            "ede8a6e2d3711504195fc049908d9a191f06f5e02298e3816ea501798dd8a8c7",
        )
        require(
            digest == journals[index] and inventory == e2_protocol.INVENTORY,
            "changed evidence",
        )
        edit = dict(
            problem=dict(m=key["m"], n=key["n"], k=key["k"], batch=1),
            solution_index=identity["solution_index"],
            param="GlobalSplitU",
            to=int(e2_prepare.option(case["argv"][1], "--splitk")),
            legal=True,
            runtime_expressible=True,
            reject_reasons=[],
        )
        check_key(key, "gfx942", edit)
        require(bench_argv(edit, key) * 5 == case["argv"], "changed bench command")
        if decision["decision"] == "win":
            winners.append(index)
        counts[key["d_type"]] += 1
        bound.append([index, digest, sha256(encode(key)), sha256(encode(case["argv"]))])
    require(counts == {"f8_fnuz_r": 65, "bf8_fnuz_r": 93}, "incomplete FNUZ roster")
    require(winners == selection["refused"], "not the formerly excluded wins")
    print(
        dict(counts),
        "slots",
        10 * len(bound),
        "prior wins",
        len(winners),
        sha256(encode(bound)),
    )


if __name__ == "__main__":
    main()
