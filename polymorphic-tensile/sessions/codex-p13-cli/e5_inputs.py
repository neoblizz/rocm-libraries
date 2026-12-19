#!/usr/bin/env python3
"""Usage: python3 -B e5_inputs.py E1C E2_SELECTION STAGE (masked CPU, from repository root)."""

import argparse
import math
import os
import re
import shutil
from collections import Counter
from pathlib import Path

import e1c
import e2_prepare as prior
import e2_protocol as pins
import yaml
from optgraph.bench import FNUZ, file_sha256
from optgraph.contracts import encode, require, sha256

from e5_protocol import FLIGHT, LOGIC, draw

MANIFEST = "ede8a6e2d3711504195fc049908d9a191f06f5e02298e3816ea501798dd8a8c7"
FAMILIES = {
    "TypeFFB": "Ailk_Bjlk_F8NB8NS_BH_BiasSHB",
    "TypeBBB": "Ailk_Bjlk_B8NB8NS_BH_BiasSHB",
    "TypeBBF": "Alik_Bjlk_B8NF8NS_BH_BiasSH",
}


def restrict(row):
    key = row["key"]
    family = FAMILIES[row["identity"]["release"]]
    path = prior.GRID / f"aquavanjaram_Cijk_{family}_HAS_SAB_SCD_SAV_UserArgs.yaml"
    raw = path.read_bytes()
    head, body = raw.split(b"\nSolutions:\n")
    delimiter = b"\nIndexOrder: [2, 3, 0, 1]\nExactLogic:\n"
    solutions, tail = body.split(delimiter)
    exact, rest = tail.split(b"\nRangeLogic: null\n")
    shape = f"- - [{key['m']}, {key['n']}, 1, {key['k']}]\n  - [".encode()
    (match,) = re.finditer(
        b"^" + re.escape(shape) + rb"(\d+)(, [^\n]+\])$", exact, re.M
    )
    slot = int(match[1])
    solution = re.split(rb"(?m)^(?=- SolutionIndex: )", solutions)[1:][slot].rstrip(
        b"\n"
    )
    (state,) = yaml.safe_load(solution)
    require(
        state["SolutionUID"] == row["solution_uid"]
        and state["SolutionIndex"] == slot
        and state["GlobalSplitU"] == -1
        and state["InternalSupportParams"]["SupportUserGSU"] is True
        and state.get("GlobalSplitUAlgorithm", "MultipleBuffer") == "MultipleBuffer",
        "different or specialized incumbent",
    )
    restricted = (
        head
        + b"\nSolutions:\n"
        + solution
        + delimiter
        + shape
        + b"0"
        + match[2]
        + b"\nRangeLogic: null\n"
        + rest
    )
    return restricted, dict(
        original=str(path),
        original_sha256=sha256(raw),
        solution_sha256=sha256(solution),
        slot=slot,
        exact_sha256=sha256(match[0]),
        exact_index=exact[: match.start()].count(b"\n") // 2,
        restricted_sha256=sha256(restricted),
        macro_tile=[state["MacroTile0"], state["MacroTile1"]],
        threads=math.prod(state["WorkGroup"]),
    )


def inputs(archive, selection_path, stage):
    selection = e1c.pinned(selection_path, pins.SELECTION)
    bench = e1c.pinned(archive / "bench.json", pins.ROSTER)
    e1c.pinned(archive / "preflight.json", FLIGHT)
    picks = draw(bench, selection)
    journals, decisions, refused, selected = [], Counter(), [], {}
    for index, identifier in enumerate(bench["order"]):
        case = bench["cases"][identifier]
        decision, identity, digest, inventory = prior.replay(
            archive / "run", case, identifier, MANIFEST
        )
        require(
            index == case["index"] and inventory == pins.INVENTORY, "wrong E1c input"
        )
        journals.append(digest)
        decisions[decision["decision"]] += 1
        key = prior.full_key(case["argv"][0])
        if decision["decision"] == "win" and key["d_type"] in FNUZ:
            refused.append(index)
        if index in picks:
            selected[index] = dict(case, **identity, key=key)
    require(
        sha256(encode(journals)) == selection["records"]
        and refused == selection["refused"]
        and decisions == {"win": 113, "loss": 130, "unresolved": 29},
        "different reclassification",
    )
    data = stage / "data"
    folder = stage / "product" / LOGIC
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(selection_path, data / "selection.json")
    for name in ("bench", "preflight"):
        shutil.copyfile(archive / f"{name}.json", data / f"e1c-{name}.json")
    rows = []
    for index in picks:
        row = selected[index]
        raw, binding = restrict(row)
        path = folder / f"{index}.yaml"
        path.write_bytes(raw)
        require(
            file_sha256(path) == binding["restricted_sha256"], "changed restriction"
        )
        rows.append(dict(row, restriction=binding))
    (data / "inputs.json").write_bytes(encode(rows))
    return decisions, picks, sha256(encode(rows))


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("archive", "selection", "stage"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    require(
        all(
            os.getenv(name + "_VISIBLE_DEVICES") == "-1"
            for name in ("HIP", "ROCR", "CUDA")
        ),
        "mask all GPUs",
    )
    print(inputs(args.archive, args.selection, args.stage))
