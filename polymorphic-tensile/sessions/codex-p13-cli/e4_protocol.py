#!/usr/bin/env python3
"""Usage: imported by e4_freeze, e4_run and e4_replay. E4-A1 fixed commands and bindings."""

import math
import zlib
from pathlib import Path

import e1c
import e3_geometry as geometry
import e3_plans as plans
import e3_protocol as original
from optgraph.bench import file_sha256, uid_number
from optgraph.contracts import encode, require, sha256
from optgraph.overlay import cache_bytes, row_checksum

PRODUCT = plans.PRODUCT
TOOLS = "094ce0ee5a736859e0a5bf13235591874e2e4f9c"
PREREG = "b20d46e8ff7bf317c45c4ad235c0afd1866988399d6a1b2900183b7ef3addbc4"
PARENT = "e009a331dc50693b225466541ecdc72993bce279766e0026ba11184e2d74c02a"
INDICES = (21, 184, 234, 292)
LIMIT_NS = 30 * 60 * 10**9
BASE = Path("pt-data/codex-p13-cli/e4")
ROOT = Path.home() / BASE
PYTHON = "/usr/bin/python3"
HOST = ("libhipblaslt.so", "libtensilelite-host.so")
BENCH = "build/clients/hipblaslt-bench"
CONTROLS = dict(original="S", patched="S", off="S", cell="S", foreign="S", apply="T")
TIMES = tuple(f"time{index}" for index in range(5))
FIELDS = ("key", "solution_uid", "solution_index", "kernel_name", "solution_name")
read, write = original.read, original.write


def panel(root):
    data = root / "data"
    require(file_sha256(data / "e4-prereg.md") == PREREG, "different E4-A1")
    parent = e1c.pinned(data / "e3-protocol.json", PARENT)
    bench = e1c.pinned(data / "e3-bench.json", parent["bench_input_sha256"])
    full = e1c.pinned(data / "e3-plans.json", plans.PLANS)
    require(bench["verifier_git"] == TOOLS, "wrong session witness version")
    for name, expected in (
        ("capture.so", "capture"),
        ("e3-device", "query"),
        ("ptpool.sh", "ptpool"),
        ("e1_trace.cpp", "trace_source"),
    ):
        require(
            file_sha256(root / "bin" / name) == parent[expected + "_sha256"],
            "wrong E3 tool",
        )
    rows = []
    for index, split, loaded in zip(
        INDICES, (3, 2, 2, 2), (334, 15943, 76, 6144), strict=True
    ):
        identifier = bench["order"][index]
        row = bench["cases"][identifier]
        edit = row["edit"]
        require(
            original.checked_case(row, index) == row
            and edit["id"] == identifier
            and edit["from"] == split
            and edit in full[index]["edits"]
            and row["source"] == full[index]["source"]
            and row["source"]["tensilelite_git"] == PRODUCT
            and not row["source"]["tensilelite_dirty"]
            and row["source"]["edit_id_scheme"] == "logic-row-v1"
            and row["solution_index"] == loaded
            and row["global_accumulation"] == 3
            and all(len(row["stage_digests"][arm]) == 1 for arm in "ST"),
            "different exposed key",
        )
        rows.append(dict(row, plan_sha256=sha256(encode(full[index]))))
    return rows, parent


def device(parent, lane):
    require(type(lane) is int and 0 <= lane < 8, "invalid physical lane")
    expected = parent["devices"][lane]
    return dict(expected, provenance=dict(expected["provenance"], git_sha=PRODUCT))


def binding(row, folder):
    """Identify the only possible UID for this fresh module and symbol using the loaded table."""
    import msgpack

    identity = row["identity"]
    table = folder / (identity["main"][:-3] + ".dat.zlib")
    require(
        file_sha256(table) == identity["table"]
        and file_sha256(folder / identity["main"]) == identity["image"],
        "module or lazy table drift",
    )
    entries = msgpack.unpackb(
        zlib.decompress(table.read_bytes()), strict_map_key=False
    )["solutions"]
    uid = uid_number(row["solution_uid"])
    matches = [
        entry
        for entry in entries
        if entry["kernelName"] == row["kernel_name"]
        or entry["solutionUid"] == uid
        or entry["index"] == row["solution_index"]
    ]
    require(len(matches) == 1, "ambiguous symbol, UID or index")
    entry = matches[0]
    require(
        entry["index"] == row["solution_index"]
        and entry["solutionUid"] == uid
        and entry["kernelName"] == row["kernel_name"]
        and entry["name"] == row["solution_name"]
        and entry["sizeMapping"]["globalSplitU"] == -1
        and entry["internalArgsSupport"]["gsu"] is True,
        "wrong loaded solution",
    )
    return dict(
        uid=uid,
        index=entry["index"],
        table=identity["table"],
        module=identity["image"],
        symbol=sha256(entry["kernelName"].encode()),
    )


def libraries(home, stock):
    if stock:
        return [home / "pt-data" / e1c.BINARIES[name] for name in HOST]
    return [
        home / BASE / "build" / subdir / name
        for subdir, name in zip(("library", "tensilelite"), HOST)
    ]


def schedule(home, row, lane, preview=None):
    """The mask is removed only by the authorized ptpool worker, never by the preview."""
    root = home / BASE
    product = root / "product/projects/hipblaslt"
    directory = root / "run" / str(row["index"])
    release = e1c.folder(home / "pt-data", row["identity"])
    executable = root / BENCH
    scorer = root / "deps/origami-score"

    def call(
        argv,
        *,
        stock=False,
        cache=None,
        enable=False,
        capture=None,
        cli=False,
        dry=False,
    ):
        host = [str(path.parent) for path in libraries(home, stock)]
        env = dict(
            HOME=str(home),
            PATH="/usr/bin:/bin:/opt/rocm/bin",
            LC_ALL="C.UTF-8",
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
            HIPBLASLT_TENSILE_LIBPATH=str(release),
            LD_LIBRARY_PATH=":".join([*host, "/opt/rocm/lib"]),
        )
        if dry:
            env.update(
                HIP_VISIBLE_DEVICES="-1",
                ROCR_VISIBLE_DEVICES="-1",
                CUDA_VISIBLE_DEVICES="-1",
            )
        else:
            env.update(PT_GPU=str(lane), HIP_VISIBLE_DEVICES=str(lane))
        if cli:
            logs = (preview if dry else directory) / "logs"
            env.update(
                KMP_INIT_AT_FORK="FALSE",
                PYTHONHASHSEED="13",
                PYTHONDONTWRITEBYTECODE="1",
                PYTHONPATH=":".join(
                    map(
                        str,
                        (
                            root / "runtime/e4_observer",
                            root / "deps",
                            product / "utilities",
                            product / "tensilelite",
                        ),
                    )
                ),
                E4_FIRST=row["edit"]["id"],
                E4_PLAN=row["plan_sha256"],
                E4_LOGDIR=str(logs),
                E4_BENCH=str(executable),
                E4_SCORER=str(scorer),
            )
        if capture:
            env.update(
                LD_PRELOAD=str(root / "bin/capture.so"),
                E1_LIMIT="1",
                E1_CAPTURE=str(directory / (capture + ".trace")),
            )
        if cache:
            env.update(
                HIPBLASLT_TUNING_MODE="cache",
                HIPBLASLT_TUNING_CACHE_PATH=str(directory / cache),
            )
        if enable:
            env["HIPBLASLT_TUNING_OVERLAY"] = "1"
        return dict(argv=list(map(str, argv)), environment=env)

    common = [
        PYTHON,
        "-B",
        "-m",
        "optgraph",
        "run",
        "--logic",
        root / "product" / row["source"]["logic_file"],
        "--edit-id-scheme",
        "logic-row-v1",
        "--scorer",
        scorer,
        "--limit",
        "1",
        "--lane",
        "0/1",
        "--noise-floor-pct",
        "1",
        "--json",
    ]
    if preview is not None:
        return call([*common, "--dry-run"], cli=True, dry=True)
    commands = {
        arm: call([executable, *geometry.invocation(row, arm)["argv"][1:]], capture=arm)
        for arm in "ST"
    }
    commands["run"] = call(
        [
            *common,
            "--verifier",
            "bench",
            "--bench",
            executable,
            "--bench-input",
            directory / "bench.json",
            "--checkpoint-dir",
            directory / "receipts",
            "--hold-file",
            home / "pt-locks/pool/HOLD",
            "--overlay",
            directory / "cache.csv",
            "--output",
            directory / "report.json",
        ],
        cli=True,
    )
    for name in (*CONTROLS, *TIMES):
        cache = {
            "original": None,
            "patched": None,
            "cell": "cell.csv",
            "foreign": "foreign.csv",
        }.get(name, "cache.csv")
        commands[name] = call(
            [
                root / "bin/e4-apply",
                "time" if name in TIMES else "check",
                row["index"],
                row["solution_index"],
                uid_number(row["solution_uid"]),
            ],
            stock=name == "original",
            cache=cache,
            enable=bool(cache and name != "off"),
            capture=name if name in CONTROLS else None,
        )
    return commands


def manifest(row, expected, inventory):
    return dict(
        schema="optgraph.bench/1",
        plan_sha256=row["plan_sha256"],
        provenance=expected["provenance"],
        library_manifest_sha256=inventory,
        cases={row["edit"]["id"]: {key: row[key] for key in FIELDS}},
    )


def controls(emitted):
    require(
        emitted["git_sha"] == emitted["git_version"] == PRODUCT
        and emitted["power_cap_w"] == 750
        and emitted["gsu"] == 1
        and emitted["wgm"] is None,
        "wrong E4 request or build",
    )
    valid = cache_bytes([emitted])
    foreign = dict(emitted, git_sha=TOOLS, git_version=TOOLS)
    foreign["overlay_checksum"] = row_checksum(foreign)
    changed = dict(emitted, power_cap_w="750.00")
    changed["overlay_checksum"] = row_checksum(changed)
    recoded = cache_bytes([changed])
    damaged = recoded.rsplit(b",", 1)[0] + b"," + valid.rsplit(b",", 1)[1]
    require(damaged not in (valid, recoded), "ineffective bad checksum")
    return {"cell.csv": damaged, "foreign.csv": cache_bytes([foreign])}


def witness(row, home, traces, codes):
    split, reason = geometry.resolve(row, traces, codes)
    require(reason is None and split == row["edit"]["from"], reason or "wrong split")
    module = e1c.folder(home / "pt-data", row["identity"]) / row["identity"]["main"]
    grids = {}
    for arm in "ST":
        (line,) = traces[arm]
        filename, symbol, launch, _, _ = line.split("\t")
        require(
            filename == str(module) and symbol == row["kernel_name"],
            "wrong dispatch binding",
        )
        grids[arm] = list(map(int, launch.split()))
    return dict(
        split=split,
        grids=grids,
        module=str(module),
        uid=uid_number(row["solution_uid"]),
        image=row["identity"]["image"],
        table=row["identity"]["table"],
        index=row["solution_index"],
    )


def consumer(row, expected, home, mode, output, traces, fresh, code):
    timed = mode in TIMES
    require(code == (0 if timed else 76), "consumer exit")
    records = {}
    for line in output.splitlines():
        field, *values = line.split("\t")
        if line.strip():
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
    ((index, uid, workspace),) = records["selected"]
    require(
        int(index) == fresh["index"]
        and int(uid) == fresh["uid"]
        and 0 <= int(workspace) <= 256 << 20
        and records["identity"] == [[row["solution_name"], row["kernel_name"]]],
        "wrong incumbent",
    )
    key = row["key"]
    require(
        records["validated"]
        == [[str(key["m"] * key["n"]), str(key["k"] + 32 * key["bias_vector"])]],
        "wrong result validation",
    )
    host = libraries(home, mode == "original")
    require(
        sorted(path for path, in records["loaded"])
        == sorted(str(path) + ".1" for path in host),
        "wrong loaded libraries",
    )
    if timed:
        ((raw,),) = records["us"]
        value = float(raw)
        require(not traces and 0 < value < math.inf, "invalid descriptive timer")
        return value
    (line,) = traces
    filename, symbol, launch, arguments, scratch = line.split("\t")
    require(
        filename == fresh["module"]
        and symbol == row["kernel_name"]
        and 0 < len(bytes.fromhex(arguments)) <= 4096
        and 0 <= int(scratch) <= 2**64 - 1,
        "wrong captured module or arguments",
    )
    arm = CONTROLS[mode]
    require(
        list(map(int, launch.split())) == fresh["grids"][arm], "wrong absolute grid"
    )
    return arm
