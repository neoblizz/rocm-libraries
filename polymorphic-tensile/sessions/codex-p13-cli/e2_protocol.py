#!/usr/bin/env python3
"""Usage: import from e2_run.py or e2_replay.py. Fixed E2 commands, caches and launch checks."""

import math
import re
from pathlib import Path

import e1c
from optgraph.bench import uid_number
from optgraph.contracts import decode, encode, require, sha256
from optgraph.overlay import cache_bytes, row_checksum

PRODUCT = "04ea93860a35e57605fb60f92697ee9f7d7e639f"
BASE = "e08c461685eb8e25ddf893994ca225fd072077bc"
ROSTER = "fe5e70356a0ddb2265400043fe3a2db4bc9d19614df1e2d3f26b158a2999444e"
SELECTION = "7bbfbb83d72d5ef9fd12130462701055fb48d899807687e9fbeab5df990b9c22"
INVENTORY = "e6bcf699ab279ed6c986ab3b231d7bd822ca3b2f5ed3a44ca63aa88d01c559bc"
INDICES = [256, 137, 218, 155, 124, 181, 214, 95]
ROOT = Path("pt-data/codex-p13-cli/e2")
INPUT_FILES = ("restriction.json", "row.json", "plan.json", "scores.json", "rank.json")
CONTROLS = {
    "original": "S",
    "patched": "S",
    "off": "S",
    "cell": "S",
    "foreign": "S",
    "apply": "T",
}
TIMES = [f"time{index}" for index in range(5)]
LIBRARIES = ("libhipblaslt.so", "libtensilelite-host.so")
PATCHED = {
    "hipblaslt-bench": "clients/hipblaslt-bench",
    "libhipblaslt.so": "library/libhipblaslt.so",
    "libtensilelite-host.so": "tensilelite/libtensilelite-host.so",
    "e2-apply": "e2-apply",
}


def read(path):
    return decode(path.read_bytes())


def write(path, document):
    with path.open("xb") as stream:
        stream.write(encode(document))


def paths(home, original=False):
    data = home / "pt-data"
    build = home / ROOT / "build"
    libraries = {
        name: (data / e1c.BINARIES[name] if original else build / PATCHED[name])
        for name in LIBRARIES
    }
    return libraries


def schedule(row, home=Path("$HOME")):
    lane = str(row["lane"])
    base = home / ROOT
    bundle = base / "evidence/bundle"
    directory = base / "evidence/device" / lane
    inputs = base / "evidence/inputs" / lane
    env = dict(
        HOME=str(home),
        PATH="/usr/bin:/bin:/opt/rocm/bin",
        LC_ALL="C",
        OMP_NUM_THREADS="1",
        PT_GPU=lane,
        HIP_VISIBLE_DEVICES=lane,
        HIPBLASLT_TENSILE_LIBPATH=str(e1c.folder(home / "pt-data", row["installed"])),
    )

    def invocation(argv, *, original=False, cache=None, enabled=False, cli=False):
        libraries = [str(path.parent) for path in paths(home, original).values()]
        local = dict(env, LD_LIBRARY_PATH=":".join([*libraries, "/opt/rocm/lib"]))
        if cache:
            local.update(
                HIPBLASLT_TUNING_MODE="cache",
                HIPBLASLT_TUNING_CACHE_PATH=str(directory / cache),
            )
        if enabled:
            local["HIPBLASLT_TUNING_OVERLAY"] = "1"
        if cli:
            local.update(
                PYTHONPATH=str(bundle), PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1"
            )
        return dict(argv=list(map(str, argv)), environment=local)

    python = ["/usr/bin/python3", "-B"]
    calls = {
        "verify": invocation(
            [
                *python,
                bundle / "e2_capture.py",
                "verify",
                "--verifier",
                "bench",
                "--edits",
                inputs / "plan.json",
                "--scores",
                inputs / "scores.json",
                "--limit",
                "1",
                "--lane",
                "0/1",
                "--noise-floor-pct",
                "1",
                "--bench",
                base / "build" / PATCHED["hipblaslt-bench"],
                "--bench-input",
                "bench.json",
                "--checkpoint-dir",
                "receipts",
                "--hold-file",
                home / "pt-locks/pool/HOLD",
                "--output",
                "verify.json",
                "--json",
            ],
            cli=True,
        ),
        "emit": invocation(
            [
                *python,
                "-m",
                "optgraph",
                "emit",
                "--report",
                "verify.json",
                "--overlay",
                "cache.csv",
                "--output",
                "emit.json",
                "--json",
            ],
            cli=True,
        ),
    }
    key = row["key"]
    args = [
        key[name] for name in ("m", "n", "k", "transB", "a_type", "b_type", "d_type")
    ]
    for mode in [*CONTROLS, *TIMES]:
        cache = {
            "original": None,
            "patched": None,
            "cell": "cell.csv",
            "foreign": "foreign.csv",
        }.get(mode, "cache.csv")
        calls[mode] = invocation(
            [base / "build/e2-apply", "time" if mode in TIMES else "check", *args],
            original=mode == "original",
            cache=cache,
            enabled=bool(cache and mode != "off"),
        )
    return calls


def bench_manifest(row, plan_sha256, library_sha256):
    return dict(
        schema="optgraph.bench/1",
        provenance=dict(row["decision"]["provenance"], git_sha=PRODUCT),
        cases={row["edit_id"]: dict(row["identity"], key=row["key"])},
        plan_sha256=plan_sha256,
        library_manifest_sha256=library_sha256,
    )


def controls(emitted):
    require(
        emitted["git_sha"] == emitted["git_version"] == PRODUCT, "wrong patch stamp"
    )
    require(emitted["power_cap_w"] == 750, "wrong power cap")
    original = cache_bytes([emitted])
    foreign = dict(emitted, git_sha=BASE, git_version=BASE)
    foreign["overlay_checksum"] = row_checksum(foreign)
    changed = dict(emitted, power_cap_w="750.00")
    changed["overlay_checksum"] = row_checksum(changed)
    valid = cache_bytes([changed])
    damaged = valid.rsplit(b",", 1)[0] + b"," + original.rsplit(b",", 1)[1]
    require(damaged != original and damaged != valid, "ineffective checksum control")
    return {"cell.csv": damaged, "foreign.csv": cache_bytes([foreign])}


def bus_id(address):
    match = re.fullmatch(
        r"(?:([0-9a-fA-F]{4,8}):)?([0-9a-fA-F]{2}):([0-9a-fA-F]{2})\.([0-7])", address
    )
    require(match, "invalid PCI bus")
    return tuple(int(value, 16) for value in match.groups("0"))


def parse_launch(text, row, mode):
    records = {}
    for line in text.splitlines():
        name, *values = line.split("\t")
        if name in (
            "device",
            "versions",
            "identity",
            "loaded",
            "launch",
            "validated",
            "us",
        ):
            records.setdefault(name, []).append(values)
        else:
            require(not line.strip(), "unexpected consumer output")
    ((arch, units, bus),) = records["device"]
    key = row["key"]
    require(
        arch == key["gcnArchName"]
        and int(units) == key["CUs"]
        and bus_id(bus) == bus_id(row["pci"]["bus"]),
        "wrong GPU",
    )
    ((driver, runtime),) = records["versions"]
    require(int(driver) > 0 and int(runtime) > 0, "invalid runtime")
    ((index, uid, workspace, solution, kernels),) = records["identity"]
    identity = row["identity"]
    require(
        int(index) == identity["solution_index"]
        and int(uid) == uid_number(identity["solution_uid"])
        and solution == identity["solution_name"]
        and kernels == identity["kernel_name"]
        and 0 <= int(workspace) <= 256 << 20,
        "wrong incumbent or workspace",
    )
    arm = CONTROLS.get(mode, "T")
    (stage,) = row["stages"][arm]
    timed = mode in TIMES
    require(len(records["launch"]) == (52 if timed else 1), "wrong launch count")
    images = set()
    for image, symbol, geometry in records["launch"]:
        require(
            symbol == kernels and sha256(symbol.encode()) == stage["symbol"],
            "wrong dispatch symbol",
        )
        require(geometry == stage["launch"], "wrong dispatch geometry")
        images.add(image)
    require(len(images) == 1, "multiple modules")
    require(records["validated"] == [[str(key["m"] * key["n"])]], "wrong output size")
    require(("us" in records) == timed, "wrong timer mode")
    elapsed = None
    if timed:
        ((value,),) = records["us"]
        elapsed = float(value)
        require(0 < elapsed < math.inf, "invalid time")
    loaded = sorted(path for path, in records["loaded"])
    require(len(loaded) == 2, "wrong library count")
    return dict(
        arm=arm,
        versions=[driver, runtime],
        workspace=int(workspace),
        image=images.pop(),
        loaded=loaded,
        symbol=stage["symbol"],
        launch=stage["launch"],
        us=elapsed,
    )
