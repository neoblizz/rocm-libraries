#!/usr/bin/env python3
"""Usage: imported by e5_inputs, e5_freeze and e5_run. E5 panel, witnesses and controls."""

import math
import re
import zlib
from pathlib import Path

import e1c
import e3_geometry as geometry
import e3_protocol as original
import e4_protocol as previous
from optgraph.bench import HIP_TYPE, file_sha256, uid_number
from optgraph.contracts import encode, require, sha256, validate_edits

PRODUCT, TOOLS = previous.PRODUCT, previous.TOOLS
BENCH, HOST, PYTHON = previous.BENCH, previous.HOST, previous.PYTHON
CONTROLS, TIMES, LIMIT_NS = previous.CONTROLS, previous.TIMES, previous.LIMIT_NS
device, manifest, controls = previous.device, previous.manifest, previous.controls
read, write = previous.read, previous.write
BASE = Path("pt-data/codex-p13-cli/e5")
ROOT = Path.home() / BASE
LOGIC = Path("polymorphic-tensile/sessions/codex-p13-cli/build/e5")
PREREG = "56dc60bf9fea27864711ed91ccb34c9ee17feac221860cfb6dec5a0e9d8fda94"
FLIGHT = "45dd0e50317a9bac5617223566f65ae39fa4694e5c3438001888fdaef9c80d0e"
ROSTER = "fe5e70356a0ddb2265400043fe3a2db4bc9d19614df1e2d3f26b158a2999444e"
SELECTION = "7bbfbb83d72d5ef9fd12130462701055fb48d899807687e9fbeab5df990b9c22"
INDICES = (252, 138, 141, 146)
INPUTS = "44801eb03c4d9c6d54cf0d24a583ad549288ca788af077ae3cbd394f6ac4a39a"
PLANS = (
    "e0957b1a25fba5ebbb2b1eca9f2901f5bfd8faa60c3201bdf9a98d40ffb46dfb",
    "516da7defa38f24c5438fc7525f3a584ddb42806eb5b0f5d477ec42f9026cde5",
    "2b32cbdd0c36d5dbb462b04c5fe9a41d0bbaf5f437ad80ffd586aab7693f6eda",
    "d4c3fd6b675c94ecfe41bf41f4c565afdad9ba1aa392960576650a4c2106e0a7",
)
HELPER = "Kernels.so-000-gfx942.hsaco"
CLAIM = (
    "exposed keys: phase 12's E1c measured all 80 and called each a timing-rule win; "
    "E5 checks the delivery path only. No prediction, efficacy, speedup or generalization claim."
)


def draw(bench, selection):
    population = set(selection["refused"])
    require(
        len(bench["order"]) == 272
        and len(selection["refused"]) == len(population) == 81
        and 87 in population,
        "wrong population",
    )
    for index in population:
        case = bench["cases"][bench["order"][index]]
        base, edited = case["argv"][:2]
        counts = [len(case["stage_digests"][arm]) for arm in "ST"]
        require(
            case["index"] == index
            and case["argv"] == [base, edited] * 5
            and base[base.index("--d_type") + 1] in ("f8_fnuz_r", "bf8_fnuz_r")
            and "--splitk" not in base
            and counts == ([1, 2] if index == 87 else [2, 1])
            and edited[edited.index("--splitk") + 1] == ("2" if index == 87 else "1"),
            "different direction or stage counts",
        )
    order = sorted(
        population - {87}, key=lambda index: sha256(f"E5:13005:{index}".encode("ascii"))
    )
    require(tuple(order[:4]) == INDICES, "different seeded draw")
    return order[:4]


def helper(key):
    require(
        key["m"] * key["n"] > 2048
        and key["m"] % 4 == 0
        and key["batch_count"] == 1
        and key["bias_type"] == 0
        and key["aux_type"] == HIP_TYPE[key["d_type"]]
        and all(
            key[field] == 1
            for field in (
                "bias_vector",
                "scaleA",
                "scaleB",
                "scaleC",
                "scaleD",
                "scaleA_format",
                "scaleB_format",
                "uniform_summation_order",
            )
        ),
        "not the E5 scalar VW4 profile",
    )
    output = {"f8_fnuz_r": "F8N", "bf8_fnuz_r": "B8N"}[key["d_type"]]
    return f"Cijk_S{output}_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU2_VW4"


def table_entry(row, table):
    import msgpack

    require(file_sha256(table) == row["identity"]["table"], "different loaded table")
    entries = msgpack.unpackb(
        zlib.decompress(table.read_bytes()), strict_map_key=False
    )["solutions"]
    number = uid_number(row["solution_uid"])
    matches = [
        entry
        for entry in entries
        if entry["index"] == row["solution_index"] or entry["solutionUid"] == number
    ]
    require(len(matches) == 1, "index or UID not unique")
    entry = matches[0]
    mapping = entry["sizeMapping"]
    aliases = sorted(
        item["index"] for item in entries if item["kernelName"] == row["kernel_name"]
    )
    require(
        entry["index"] == row["solution_index"]
        and entry["solutionUid"] == number
        and entry["name"] == row["solution_name"]
        and entry["kernelName"] == row["kernel_name"]
        and entry["libraryLogicIndex"] == row["restriction"]["slot"]
        and entry["internalArgsSupport"]["gsu"] is True
        and mapping["globalSplitU"] == -1
        and mapping["globalAccumulation"] == 2
        and mapping["globalSplitUPGR"] >= 2
        and mapping["macroTile"][:2] == row["macro_tile"]
        and math.prod(mapping["workGroup"]) == row["threads"] == 256
        and aliases
        == ([3216, 3218, 3219] if row["index"] == 146 else [row["solution_index"]]),
        "wrong installed solution or aliases",
    )
    return aliases


def panel(root):
    data = root / "data"
    require(file_sha256(data / "e5-prereg.md") == PREREG, "wrong E5 preregistration")
    flight = e1c.pinned(data / "e1c-preflight.json", FLIGHT)
    bench = e1c.pinned(data / "e1c-bench.json", ROSTER)
    selection = e1c.pinned(data / "selection.json", SELECTION)
    require(
        flight["bench_input_sha256"] == ROSTER
        and flight["library_manifest_sha256"]
        == sha256(encode(flight["library_manifest"])),
        "E1c inventory drift",
    )
    profiles = e1c.pinned(data / "e3-protocol.json", previous.PARENT)
    require(
        [profile["provenance"] for profile in profiles["devices"]] == flight["devices"],
        "different pool",
    )
    for name, key in (
        ("capture.so", "capture"),
        ("e3-device", "query"),
        ("ptpool.sh", "ptpool"),
        ("e1_trace.cpp", "trace_source"),
    ):
        require(
            file_sha256(root / "bin" / name) == profiles[key + "_sha256"],
            "different witness tool",
        )
    rows = []
    inputs = e1c.pinned(data / "inputs.json", INPUTS)
    for index, case, loaded, digest in zip(
        draw(bench, selection), inputs, (153, 152, 205, 3216), PLANS, strict=True
    ):
        archived = bench["cases"][bench["order"][index]]
        require(
            all(case[field] == value for field, value in archived.items()),
            "different E1c case",
        )
        plan = e1c.pinned(data / f"{index}.plan.json", digest)
        validate_edits(plan)
        source, restriction = plan["source"], case["restriction"]
        (edit,) = [entry for entry in plan["edits"] if entry["param"] == "GlobalSplitU"]
        require(
            plan["arch"] == "gfx942"
            and edit["from"] == 2
            and edit["to"] == 1
            and source["edit_id_scheme"] == "logic-row-v1"
            and source["tensilelite_git"] == PRODUCT
            and source["tensilelite_dirty"] is False
            and source["logic_file"] == str(LOGIC / f"{index}.yaml")
            and source["logic_sha256"] == restriction["restricted_sha256"]
            and case["solution_index"] == loaded
            and case["identity"]["wire"] == "x1",
            "wrong removal or source",
        )
        table = data / (case["identity"]["main"][:-3] + ".dat.zlib")
        identity = dict(case["identity"], table=file_sha256(table))
        name = helper(case["key"])
        row = dict(
            case,
            identity=identity,
            edit=edit,
            source=source,
            plan_sha256=digest,
            threads=restriction["threads"],
            macro_tile=restriction["macro_tile"],
            helper=name,
            global_accumulation=2,
        )
        stages = row["stage_digests"]
        require(
            stages["S"] == [sha256(row["kernel_name"].encode()), sha256(name.encode())]
            and stages["T"] == stages["S"][:1]
            and list(identity["helpers"]) == [HELPER],
            "wrong ordered stages",
        )
        row["aliases"] = table_entry(row, table)
        rows.append(original.checked_case(row, index))
    return rows, dict(flight, devices=profiles["devices"])


def binding(row, folder):
    identity = row["identity"]
    table = folder / (identity["main"][:-3] + ".dat.zlib")
    aliases = table_entry(row, table)
    modules = {identity["main"]: identity["image"], **identity["helpers"]}
    require(
        aliases == row["aliases"]
        and all(
            file_sha256(folder / name) == digest for name, digest in modules.items()
        ),
        "installed module drift",
    )
    return dict(
        uid=uid_number(row["solution_uid"]),
        index=row["solution_index"],
        solution=row["solution_name"],
        table=identity["table"],
        modules=modules,
        symbol_indices=aliases,
        release=identity["release"],
    )


def schedule(home, row, lane, preview=None):
    def relocate(value):
        return value.replace(
            str(home / previous.BASE) + "/", str(home / BASE) + "/"
        ).replace("/bin/e4-apply", "/bin/e5-apply")

    def adapt(name, call):
        env = {key: relocate(value) for key, value in call["environment"].items()}
        if name in ("S", "T"):
            env["LD_PRELOAD"] = str(home / BASE / "bin/e5-witness.so")
        if "LD_PRELOAD" in env:
            arm = CONTROLS.get(name, name)
            env["E1_LIMIT"] = str(len(row["stage_digests"][arm]))
        return dict(argv=list(map(relocate, call["argv"])), environment=env)

    calls = previous.schedule(home, row, lane, preview)
    if preview is not None:
        return adapt("preview", calls)
    return {name: adapt(name, call) for name, call in calls.items()}


def libraries(home, stock):
    paths = previous.libraries(home, stock)
    if stock:
        return paths
    return [home / BASE / path.relative_to(home / previous.BASE) for path in paths]


def launched(lines):
    stages = []
    for line in lines:
        filename, name, geometry_text, arguments, scratch = line.split("\t")
        require(
            re.fullmatch(r"(?:[0-9a-f]{2}){1,4096}", arguments)
            and 0 <= int(scratch) < 2**64,
            "invalid captured arguments",
        )
        stages.append(
            dict(
                module=filename, symbol=name, grid=list(map(int, geometry_text.split()))
            )
        )
    return stages


def witness(row, home, traces, codes, diagnostics):
    split, reason = geometry.resolve(row, traces, codes)
    require(
        reason is None and split == row["edit"]["from"] == 2, reason or "wrong split"
    )
    uid = uid_number(row["solution_uid"])
    identity = row["identity"]
    folder = e1c.folder(home / "pt-data", identity)
    key = row["key"]
    tile_m, tile_n = row["macro_tile"]
    groups = ((key["m"] + tile_m - 1) // tile_m) * ((key["n"] + tile_n - 1) // tile_n)

    def stage(image, symbol, count):
        return dict(
            module=str(folder / image),
            symbol=symbol,
            grid=[count * 256, 1, 1, 256, 1, 1, 0, 0],
        )

    checked, calls = {}, {}
    for arm in "ST":
        actual = [
            line for line in diagnostics[arm].splitlines() if line.startswith("E5_INIT")
        ]
        require(
            actual
            and all(
                line == f"E5_INIT\t{row['solution_index']}\t{uid}\t0" for line in actual
            ),
            "wrong or missing initialized index/UID",
        )
        calls[arm] = len(actual)
        expected = [
            stage(
                identity["main"],
                row["kernel_name"],
                groups * (split if arm == "S" else 1),
            )
        ]
        if arm == "S":
            expected.append(
                stage(HELPER, helper(key), (key["m"] * key["n"] + 1023) // 1024)
            )
        checked[arm] = launched(traces[arm])
        require(
            checked[arm] == expected, "wrong module, order, symbol or absolute grid"
        )
    return dict(
        split=split,
        stages=checked,
        initialize=calls,
        uid=uid,
        index=row["solution_index"],
        release=identity["release"],
        table=identity["table"],
        image=identity["image"],
        helpers=identity["helpers"],
        symbol_indices=row["aliases"],
    )


def consumer(row, expected, home, mode, output, traces, fresh, code):
    timed = mode in TIMES
    require(code == (0 if timed else 76), "consumer exit")
    records = {}
    for line in output.splitlines():
        if line.strip():
            field, *values = line.split("\t")
            records.setdefault(field, []).append(values)
    require(
        records.keys()
        == {"device", "selected", "identity", "loaded", "validated"}
        | ({"us"} if timed else set()),
        "incomplete consumer output",
    )
    require(
        records["device"] == [[expected["arch"], "304", expected["pci"]["bus"]]],
        "wrong consumer device",
    )
    ((index, number, workspace),) = records["selected"]
    arm = "T" if timed else CONTROLS[mode]
    symbols = "; ".join(stage["symbol"] for stage in fresh["stages"][arm])
    require(
        int(index) == fresh["index"]
        and int(number) == fresh["uid"]
        and 0 <= int(workspace) <= 256 << 20
        and records["identity"] == [[row["solution_name"], symbols]],
        "wrong consumer incumbent or stages",
    )
    key = row["key"]
    byte = {"f8_fnuz_r": "48", "bf8_fnuz_r": "44"}[key["d_type"]]
    require(
        records["validated"] == [[str(key["m"] * key["n"]), "2", byte]],
        "wrong FNUZ output check",
    )
    hosts = libraries(home, mode == "original")
    require(
        sorted(path for path, in records["loaded"])
        == sorted(str(path) + ".1" for path in hosts),
        "wrong loaded libraries",
    )
    if timed:
        ((raw,),) = records["us"]
        value = float(raw)
        require(not traces and 0 < value < math.inf, "invalid descriptive timer")
        return value
    require(launched(traces) == fresh["stages"][arm], "wrong consumer dispatch")
    return arm
