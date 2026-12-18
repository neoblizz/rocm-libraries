#!/usr/bin/env python3
"""Usage: python3 -B e2_prepare.py E1C_DIR E1B_FREEZE OUT [--scorer ORIGAMI_SCORE] (CPU)."""

import argparse
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

import e1c
from optgraph.bench import (
    COMPUTE_INPUT,
    HIP_TYPE,
    KEY_COLUMNS,
    SCALES,
    TYPES,
    bench_argv,
    check_case,
    check_key,
    dense_layout,
    file_sha256,
    parse_timing,
)
from optgraph.contracts import SchemaError, decode, encode, require, sha256
from optgraph.verify import measure, result

ROSTER = "fe5e70356a0ddb2265400043fe3a2db4bc9d19614df1e2d3f26b158a2999444e"
PRODUCT = "04ea93860a35e57605fb60f92697ee9f7d7e639f"
ROOT = Path(__file__).resolve().parents[3]
SESSION = Path(__file__).resolve().parent.relative_to(ROOT)
GRID = Path(
    "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/GridBased"
)
ARCH = "gfx942:sramecc+:xnack-"
FLOOR = 1.0


def option(command, flag):
    return command[command.index(flag) + 1]


def full_key(command):
    key = dict.fromkeys(KEY_COLUMNS, 0)
    key.update({dim: int(option(command, "-" + dim)) for dim in ("m", "n", "k")})
    key.update(
        {name: option(command, "--" + name) for name in ("transA", "transB", *TYPES)}
    )
    key.update({name: int("--" + name in command) for name in SCALES})
    layout = dense_layout(key["m"], key["n"], key["k"], key["transA"], key["transB"])
    key.update({name: size for name, size in layout.items() if name.startswith("ld")})
    require(
        option(command, "--batch_count") == "1"
        and "--bias_vector" in command
        and option(command, "--bias_type") == "f32_r"
        and key["scaleA"] == key["scaleB"],
        "unexpected E1c profile",
    )
    hip = {**HIP_TYPE, "f8_fnuz_r": 1000, "bf8_fnuz_r": 1001}
    key.update(
        batch_count=1,
        epilogue=4,
        bias_vector=1,
        bias_type=hip["f32_r"],
        aux_type=hip[key["d_type"]],
        compute_input_type_a=COMPUTE_INPUT[key["a_type"]],
        compute_input_type_b=COMPUTE_INPUT[key["b_type"]],
        scaleA_format=key["scaleA"],
        scaleB_format=key["scaleB"],
        uniform_summation_order=int(option(command, "--uniform_summation_order")),
        gcnArchName=ARCH,
        CUs=304,
    )
    return key


def launch_identity(slots, case):
    text = (slots / "0-S.log").read_text()
    require(f" {ARCH} " in text, "unexpected archived architecture")
    names = dict(
        re.findall(r"^\s*--(Solution name|kernel name):\s*(.+?)\s*$", text, re.M)
    )
    return dict(
        solution_name=names["Solution name"],
        kernel_name=names["kernel name"].split(";")[0].strip(),
        solution_index=int(option(case["argv"][0], "--solution_index")),
        solution_uid=case["solution_uid"],
    )


def replay(root, case, identifier, manifest):
    index = case["index"]
    path = root / "records" / f"{index:03}.json"
    journal = decode(path.read_bytes())
    receipt = e1c.pinned(
        root / "slots" / (identifier + ".json"), journal["receipt_sha256"]
    )
    require(
        journal["edit_id"] == identifier
        and not journal["pending"]
        and journal["decision"] != "error"
        and all(
            journal[name] == case[name]
            for name in (
                "lane",
                "index",
                "case",
                "argv",
                "solution_uid",
                "stage_digests",
            )
        )
        and journal["manifest_sha256"] == manifest
        and not receipt["failure"]
        and receipt["pending"] is None
        and receipt["attempted"] == len(journal["slots"]) == 10
        and receipt["slots"] == journal["slots"]
        and receipt["samples"] == [slot["us"] for slot in journal["slots"]],
        "unbound E1c evidence",
    )
    slots = root / "slots" / f"{index:03}"
    e1c.check_logs(journal, slots)
    identity = launch_identity(slots, case)
    for slot, command in zip(journal["slots"], case["argv"], strict=True):
        text = (slots / f"{slot['slot']}-{slot['arm']}.log").read_text()
        elapsed = parse_timing(
            text,
            command,
            identity["kernel_name"],
            identity["solution_uid"],
            solution_name=identity["solution_name"],
            stage_digests=case["stage_digests"][slot["arm"]],
        )
        require(elapsed == slot["us"], "E1c timing changed")
    decision = measure(
        result({"id": identifier}, "bench", journal["provenance"], FLOOR),
        journal["pairs_us"],
        journal["bitwise_ok"],
    )
    return decision, identity, file_sha256(path), journal["library_manifest_sha256"]


def select(archive, freeze):
    roster = e1c.pinned(archive / "bench.json", ROSTER)
    first = decode((archive / "run/records/000.json").read_bytes())
    device_roster = dict(
        roster,
        provenance=first["provenance"],
        library_manifest_sha256=first["library_manifest_sha256"],
    )
    manifest = sha256(encode(device_roster))
    require(
        manifest == "ede8a6e2d3711504195fc049908d9a191f06f5e02298e3816ea501798dd8a8c7",
        "unexpected E1c manifest",
    )
    candidates = [[] for _ in range(e1c.LANES)]
    journals, refused = [], []
    for index, identifier in enumerate(roster["order"]):
        case = roster["cases"][identifier]
        lane = index % e1c.LANES
        require(case["index"] == index and case["lane"] == lane, "roster order")
        decision, identity, digest, inventory = replay(
            archive / "run", case, identifier, manifest
        )
        require(
            inventory == first["library_manifest_sha256"]
            and decision["provenance"] == first["provenance"],
            "inconsistent E1c inventory or device",
        )
        journals.append(digest)
        if decision["decision"] != "win":
            continue
        key = full_key(case["argv"][0])
        problem = dict(m=key["m"], n=key["n"], k=key["k"], batch=1)
        edit = dict(
            problem=problem,
            param="GlobalSplitU",
            to=int(option(case["argv"][1], "--splitk")),
            solution_index=identity["solution_index"],
            legal=True,
            runtime_expressible=True,
            reject_reasons=[],
        )
        require(bench_argv(edit, key) * 5 == case["argv"], "key to argv mismatch")
        try:
            check_key(key, "gfx942", edit)
        except SchemaError as error:
            require(
                str(error) == "unsupported precision"
                and key["d_type"] in ("bf8_fnuz_r", "f8_fnuz_r"),
                "unexpected full-key refusal",
            )
            refused.append(index)
            continue
        threshold = max(-math.log1p(-FLOOR / 100), decision["dispersion_log"])
        margin = -decision["ln_ratio"] - threshold
        require(margin > 0, "not a positive margin")
        candidates[lane].append(
            dict(
                index=index,
                margin=margin,
                key=key,
                identity=identity,
                decision=decision,
                inventory=inventory,
            )
        )

    chosen = []
    for lane, eligible in enumerate(candidates):
        winner = max(eligible, key=lambda row: row["margin"])
        require(
            sum(row["margin"] == winner["margin"] for row in eligible) == 1,
            "ambiguous lane",
        )
        index = winner["index"]
        case = roster["cases"][roster["order"][index]]
        witness = freeze["rows"][index]["witness"]
        require(sha256(encode(witness)) == case["witness_sha256"], "witness mismatch")
        arms = {arm: witness[arm]["stages"] for arm in "ST"}
        for arm, stages in arms.items():
            require(
                len(stages) == 1
                and [stages[0]["symbol"]] == case["stage_digests"][arm]
                and stages[0]["image"] == case["identity"]["image"],
                "stage mismatch",
            )
        require(
            arms["S"][0]["launch"] != arms["T"][0]["launch"], "indistinguishable arms"
        )
        chosen.append(
            dict(
                winner,
                lane=lane,
                installed=case["identity"],
                argv=case["argv"],
                stages=arms,
                pci=freeze["pci"][lane],
                journal_sha256=journals[index],
            )
        )
    summary = dict(
        roster=ROSTER,
        e1b=e1c.FREEZE,
        records=sha256(encode(journals)),
        refused=refused,
        eligible=[
            [(row["index"], row["margin"]) for row in group] for group in candidates
        ],
        selected=[row["index"] for row in chosen],
    )
    return summary, chosen


def specialize(solution, row):
    """Bind auto-GSU on this one key using both E1b dispatch witnesses, not measured time."""
    (config,) = yaml.safe_load(solution)
    key = row["key"]
    require(
        config["GlobalSplitU"] == -1
        and config["GlobalSplitUAlgorithm"] == "MultipleBufferSingleKernel"
        and config["InternalSupportParams"]["SupportUserGSU"]
        and key["batch_count"] == 1,
        "not the supported automatic single-kernel split",
    )
    tiles = math.ceil(key["m"] / config["MacroTile0"]) * math.ceil(
        key["n"] / config["MacroTile1"]
    )
    natural = max(1, min(key["CUs"] // tiles, key["k"] // (3 * config["DepthU"])))
    target = int(option(row["argv"][1], "--splitk"))
    require((natural, target) == (2, 1), "unexpected split")
    for arm, split in (("S", natural), ("T", target)):
        dimensions = list(map(int, row["stages"][arm][0]["launch"].split()))
        require(
            dimensions == [tiles * split * 256, 1, 1, 256, 1, 1, 0, 0],
            "GSU witness mismatch",
        )
    field = b"\n  GlobalSplitU: -1\n"
    require(solution.count(field) == 1, "ambiguous split")
    return solution.replace(field, b"\n  GlobalSplitU: 2\n")


def restrict(row, *, stock=False):
    """Retain one incumbent and specialize the input, never any planner or verifier output."""
    key = row["key"]
    require(
        key["transA"] in (("N", "T") if stock else ("N",))
        and key["transB"] in ("N", "T")
        and row["installed"]["wire"] == "x1",
        "unexpected selected family",
    )
    left = "Alik" if key["transA"] == "T" else "Ailk"
    layout = "Bjlk" if key["transB"] == "T" else "Bljk"
    family = {
        "TypeBBR": "B8NBS_BH_BiasSB",
        "TypeBFR": "B8F8NBS_BH_BiasSB",
        "TypeFFR": "F8NBS_BH_BiasSB",
        "TypeBBS": "B8NSS_BH_BiasSHB",
        "TypeH": "F8NHS_BH_BiasSH",
        "TypeBBH": "B8NHS_BH_BiasSH",
        "TypeFBH": "F8B8NHS_BH_BiasSH",
        "TypeFBR": "F8B8NBS_BH_BiasSB",
        "TypeFFS": "F8NSS_BH_BiasSHB",
    }[row["installed"]["release"]]
    source = (
        GRID / f"aquavanjaram_Cijk_{left}_{layout}_{family}_HAS_SAB_SAV_UserArgs.yaml"
    )
    raw = source.read_bytes()
    head, body = raw.split(b"\nSolutions:\n")
    solutions, tail = body.split(b"\nIndexOrder: [2, 3, 0, 1]\nExactLogic:\n")
    exact, rest = tail.split(b"\nRangeLogic: null\n")
    require(rest.endswith(b"LibraryType: GridBased\n"), "unexpected library type")
    shape = f"- - [{key['m']}, {key['n']}, 1, {key['k']}]\n  - [".encode()
    matches = list(
        re.finditer(b"^" + re.escape(shape) + rb"(\d+)(, [^\n]+\])$", exact, re.M)
    )
    require(len(matches) == 1, "not a unique exact row")
    match = matches[0]
    slot = int(match[1])
    solution = re.split(rb"(?m)^(?=- SolutionIndex: )", solutions)[1:][slot].rstrip(
        b"\n"
    )
    uid = row["identity"]["solution_uid"]
    require(
        f"\n  SolutionUID: {uid}\n".encode() in solution,
        "exact row is not the incumbent",
    )
    specialized = solution if stock else specialize(solution, row)
    restricted = (
        head
        + b"\nSolutions:\n"
        + specialized
        + b"\nIndexOrder: [2, 3, 0, 1]\nExactLogic:\n"
        + shape
        + b"0"
        + match[2]
        + b"\nRangeLogic: null\n"
        + rest
    )
    binding = dict(
        source=str(source),
        source_sha256=sha256(raw),
        slot=slot,
        exact_index=exact[: match.start()].count(b"\n") // 2,
        solution_sha256=sha256(solution),
        specialized_sha256=sha256(specialized),
        exact_sha256=sha256(match[0]),
        restricted_sha256=sha256(restricted),
    )
    return restricted, binding


def plan(row, directory, scorer):
    restricted, binding = restrict(row)
    directory.mkdir(parents=True)
    path = SESSION / "build" / "e2" / str(row["lane"]) / Path(binding["source"]).name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(restricted)
    (directory / "logic.yaml").write_bytes(restricted)
    (directory / "restriction.json").write_bytes(encode(binding))
    commands = [
        ["plan", "--logic", str(path), "--output", "plan.json"],
        [
            "score",
            "--edits",
            "plan.json",
            "--scorer",
            str(scorer),
            "--output",
            "scores.json",
        ],
        [
            "rank",
            "--edits",
            "plan.json",
            "--scores",
            "scores.json",
            "--output",
            "rank.json",
        ],
    ]
    for command in commands:
        argv = [
            str(directory / value) if value.endswith(".json") else value
            for value in command
        ]
        with (directory / (command[0] + ".log")).open("xb") as output:
            subprocess.run(
                [sys.executable, "-B", "-m", "optgraph", *argv],
                check=True,
                stdout=output,
                stderr=subprocess.STDOUT,
            )
    document = decode((directory / "plan.json").read_bytes())
    rank = decode((directory / "rank.json").read_bytes())
    require(
        document["source"]["logic_sha256"] == binding["restricted_sha256"],
        "wrong restriction",
    )
    first = rank["ranking"][0]
    edit = next(edit for edit in document["edits"] if edit["id"] == first)
    case = dict(row["identity"], key=row["key"])
    check_case(case, document["arch"], edit, document["source"])
    require(
        edit["param"] == "GlobalSplitU"
        and edit["from"] == 2
        and edit["to"] == 1
        and edit["solution_id"] == case["solution_uid"]
        and edit["solution_index"] == edit["exact_index"] == 0
        and bench_argv(edit, row["key"], solution_index=case["solution_index"]) * 5
        == row["argv"],
        "product plan is not the selected incumbent",
    )
    (directory / "row.json").write_bytes(encode(dict(row, edit_id=first)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("freeze", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--scorer", type=Path)
    args = parser.parse_args()
    require(
        Path.cwd() == ROOT and os.environ.get("HIP_VISIBLE_DEVICES") == "-1",
        "masked repo root required",
    )
    subprocess.run(
        [
            "git",
            "diff",
            "--exit-code",
            PRODUCT,
            "--",
            "projects/hipblaslt",
            "shared/origami",
        ],
        check=True,
    )
    summary, chosen = select(args.archive, e1c.pinned(args.freeze, e1c.FREEZE))
    args.out.mkdir(parents=True)
    (args.out / "selection.json").write_bytes(encode(summary))
    print(
        "excluded",
        len(summary["refused"]),
        "admitted",
        [len(group) for group in summary["eligible"]],
        "selected",
        summary["selected"],
        flush=True,
    )
    for row in chosen:
        if args.scorer:
            plan(row, args.out / str(row["lane"]), args.scorer.resolve())
        else:
            restrict(row)
    print("validated", len(chosen), "incumbents")


if __name__ == "__main__":
    main()
