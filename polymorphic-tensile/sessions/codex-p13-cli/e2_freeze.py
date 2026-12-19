#!/usr/bin/env python3
"""Usage: ptpool.sh nogpu /usr/bin/python3 -B evidence/bundle/e2_freeze.py (CPU inventory)."""

import os
import re
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import e1c
import e2_protocol as protocol
from optgraph.bench import bench_argv, check_case, file_sha256
from optgraph.contracts import encode, require, sha256

HOME = Path.home()
DATA = HOME / "pt-data"
BASE_DIR = HOME / protocol.ROOT
EVIDENCE = BASE_DIR / "evidence"
BUNDLE = EVIDENCE / "bundle"
INPUTS = EVIDENCE / "inputs"
POOL = BUNDLE / "ptpool.sh"
BUILD = BASE_DIR / "build"
ORIGINAL = (DATA / e1c.BINARIES["libhipblaslt.so"]).parents[1]


def space():
    require(shutil.disk_usage(BASE_DIR).free >= 50 * (1 << 30), "less than 50 GiB free")


def digests(base, names):
    return {str(name): file_sha256(base / name) for name in names}


def sources():
    return digests(
        BUNDLE,
        [path.relative_to(BUNDLE) for path in BUNDLE.rglob("*.py")] + ["ptpool.sh"],
    )


def build_evidence():
    pins = digests(
        EVIDENCE,
        (
            "04ea93860a3.sha256",
            "e08c461685e.sha256",
            "unmodified.sha256",
            "library.diff",
            "configure.json",
            "CMakeCache.txt",
            "original-CMakeCache.txt",
            "hipblaslt-version.h",
            "rocm-cmake-source.json",
            "rocm-cmake-copy.json",
            "e2_apply.cpp",
        ),
    )
    for build, cache in (
        (BUILD, "CMakeCache.txt"),
        (ORIGINAL, "original-CMakeCache.txt"),
    ):
        require(
            file_sha256(build / "CMakeCache.txt") == pins[cache], "changed build cache"
        )
        source = build / "_deps/rocm-cmake-src"
        files = [
            path.relative_to(source)
            for path in source.rglob("*")
            if path.is_file() and ".git" not in path.parts
        ]
        require(
            len(files) == 165
            and sha256(encode(digests(source, files)))
            == pins["rocm-cmake-copy.json"]
            == pins["rocm-cmake-source.json"],
            "different CMake dependency",
        )
    require(
        protocol.PRODUCT in (EVIDENCE / "hipblaslt-version.h").read_text()
        and file_sha256(BUILD / "library/include/hipblaslt/hipblaslt-version.h")
        == pins["hipblaslt-version.h"],
        "wrong stamp",
    )
    return pins


def linked(program, row, original, digest):
    calls = protocol.schedule(row, HOME)
    env = dict(
        calls["original" if original else "patched"]["environment"],
        HIP_VISIBLE_DEVICES="-1",
        ROCR_VISIBLE_DEVICES="-1",
    )
    text = subprocess.check_output(["ldd", program], text=True, env=env, timeout=30)
    mapped = {}
    for line in text.splitlines():
        if line.strip().startswith("linux-vdso."):
            continue
        alias, arrow, target = line.strip().partition(" => ")
        path = Path((target if arrow else alias).rsplit(" (", 1)[0])
        name = alias if arrow else path.name
        require(
            path.is_absolute()
            and name not in mapped
            and re.fullmatch(r"[A-Za-z0-9.+_-]+", name),
            "unresolved library",
        )
        mapped[name] = path
    for name, path in protocol.paths(HOME, original).items():
        (actual,) = [
            file
            for alias, file in mapped.items()
            if alias == name or alias.startswith(name + ".")
        ]
        require(actual.samefile(path), "unexpected dynamic linkage")
    return {name: digest(path) for name, path in mapped.items()}


def binaries():
    first = protocol.read(INPUTS / "0/row.json")
    digest = lru_cache(maxsize=None)(file_sha256)
    return dict(
        patched={name: digest(BUILD / file) for name, file in protocol.PATCHED.items()},
        mapped={
            mode: linked(
                BUILD / protocol.PATCHED[program], first, mode == "original", digest
            )
            for mode, program in (
                ("verify", "hipblaslt-bench"),
                ("patched", "e2-apply"),
                ("original", "e2-apply"),
            )
        },
        python=digest(Path(sys.executable)),
    )


def bind_row(lane, roster, witnesses, inventory, library_digest):
    directory = INPUTS / str(lane)
    files = digests(directory, protocol.INPUT_FILES)
    row = protocol.read(directory / "row.json")
    index = protocol.INDICES[lane]
    case = roster["cases"][roster["order"][index]]
    binding = protocol.read(directory / "restriction.json")
    plan = protocol.read(directory / "plan.json")
    ranked = protocol.read(directory / "rank.json")
    identifier = row["edit_id"]
    edit = next(edit for edit in plan["edits"] if edit["id"] == identifier)
    require(
        row["index"] == case["index"] == index
        and row["lane"] == case["lane"] == lane
        and row["decision"]["decision"] == "win"
        and row["inventory"] == protocol.INVENTORY
        and row["identity"]["solution_uid"]
        == case["solution_uid"]
        == edit["solution_id"]
        and row["installed"] == case["identity"]
        and row["pci"] == witnesses["pci"][lane]
        and row["stages"]
        == {arm: witnesses["rows"][index]["witness"][arm]["stages"] for arm in "ST"},
        "incorrect E1c binding",
    )
    key = row["key"]
    check_case(dict(row["identity"], key=key), plan["arch"], edit, plan["source"])
    require(
        edit["param"] == "GlobalSplitU"
        and (edit["from"], edit["to"]) == (2, 1)
        and identifier == ranked["ranking"][0]
        and key["transA"] == "N"
        and key["uniform_summation_order"]
        == key["scaleA"]
        == key["scaleB"]
        == key["bias_vector"]
        == 1
        and key["scaleC"] == key["scaleD"] == 0
        and bench_argv(edit, key, solution_index=row["identity"]["solution_index"]) * 5
        == case["argv"]
        == row["argv"]
        and plan["source"]["logic_sha256"] == binding["restricted_sha256"]
        and ranked["inputs"]["plan"] == files["plan.json"]
        and ranked["inputs"]["scores"] == files["scores.json"],
        "incorrect product plan or invocation",
    )
    forecast = next(
        price
        for price in protocol.read(directory / "scores.json")["scores"]
        if price["edit_id"] == identifier and price["backend"] == "formocast"
    )
    require(forecast["status"] == "ok", "missing prediction")
    family = row["installed"]["wire"] + "/" + row["installed"]["release"]
    manifest = protocol.bench_manifest(row, files["plan.json"], library_digest)
    return dict(
        lane=lane,
        index=index,
        inputs=files,
        binding=binding,
        journal_sha256=row["journal_sha256"],
        key_sha256=sha256(encode(key)),
        identity_sha256=sha256(encode(row["identity"])),
        solution_uid=case["solution_uid"],
        installed_index=row["identity"]["solution_index"],
        stages={
            arm: [
                {name: stage[name] for name in ("image", "symbol", "launch")}
                for stage in row["stages"][arm]
            ]
            for arm in "ST"
        },
        installed_files=inventory["objects"][family],
        bench_manifest_sha256=sha256(encode(manifest)),
        bench_argv_sha256=sha256(encode(case["argv"])),
        calls_sha256=sha256(encode(protocol.schedule(row))),
        edit_id=identifier,
        predicted_delta_pct=forecast["predicted_delta_pct"],
    )


def freeze():
    space()
    require(
        not os.getenv("LD_PRELOAD") and not os.getenv("LD_AUDIT"),
        "unexpected interposer",
    )
    roster = e1c.pinned(EVIDENCE / "bench.json", protocol.ROSTER)
    witnesses = e1c.pinned(EVIDENCE / "e1b-freeze.json", e1c.FREEZE)
    selection = e1c.pinned(INPUTS / "selection.json", protocol.SELECTION)
    require(selection["selected"] == protocol.INDICES, "wrong selection")
    inventory = e1c.inventory(DATA, roster)
    require(sha256(encode(inventory)) == protocol.INVENTORY, "changed D37 inventory")
    libraries = dict(artifacts=binaries(), e1c_manifest_sha256=protocol.INVENTORY)
    library_digest = sha256(encode(libraries))
    return dict(
        schema="e2.apply/1",
        product=protocol.PRODUCT,
        base=protocol.BASE,
        scope="Apply path on device; planner inputs only specialize auto -> 2. Stock _candidates never infers auto GSU.",
        graph=dict(
            op="GlobalSplitU: 2 -> 1",
            nodes=["GlobalSplitU", "WorkspaceCheck", "launch.globalX"],
            path="same UID -> split removal -> workspace and workgroup count -> Formocast after minus before",
            regime="gfx942 304 CU; MBSK, one batch, fixed full keys; exposed E1c wins",
            forecast="unvalidated, not selection; stock Origami abstains",
            measured_delta_pct=None,
        ),
        sources=sources(),
        build=build_evidence(),
        libraries=libraries,
        library_sha256=library_digest,
        original=inventory["binaries"],
        roster=protocol.ROSTER,
        witnesses=e1c.FREEZE,
        selection=protocol.SELECTION,
        admitted=sum(map(len, selection["eligible"])),
        excluded=len(selection["refused"]),
        rule=dict(
            minimum_delivered=6,
            require_every_delivered=True,
            retries=0,
            replacements=0,
            floor_pct=1.0,
            repeats=5,
            controls=protocol.CONTROLS,
            time_calls=protocol.TIMES,
            descriptive_only="five fresh invocations, four warm and 48 timed each; median per call vs E1c",
        ),
        rows=[
            bind_row(lane, roster, witnesses, inventory, library_digest)
            for lane in range(e1c.LANES)
        ],
    )


if __name__ == "__main__":
    require(
        os.environ.get("HIP_VISIBLE_DEVICES") == "-1", "CPU inventory requires masking"
    )
    sys.stdout.buffer.write(encode(freeze()))
