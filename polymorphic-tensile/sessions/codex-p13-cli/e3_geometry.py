#!/usr/bin/env python3
"""Usage: imported by e3_run.py and e3_replay.py for the F4 untimed witnesses."""

import re
import subprocess
import time
from pathlib import Path

import e1c
import e3_guard as guard
import e3_protocol as protocol
from optgraph.bench import TIMING, file_sha256
from optgraph.checkpoint import save_record
from optgraph.contracts import SchemaError, require, sha256

DISCREPANCY = "resolver discrepancy"


def invocation(case, arm):
    timed = case["argv"]["ST".index(arm)]
    require(timed[-len(TIMING) :] == TIMING, "wrong timing flags")
    return dict(
        arm=arm,
        argv=timed[: -len(TIMING)] + ["-i", "1", "-j", "2"],
        limit=len(case["stage_digests"][arm]),
    )


def attempt(folder, call, verifier, env):
    arm = call["arm"]
    path = folder / (arm + ".trace")
    start = time.monotonic_ns()
    try:
        result = subprocess.run(
            [verifier.executable, *call["argv"][1:]],
            env=dict(
                env,
                LD_PRELOAD=str(folder.parents[2] / "capture.so"),
                E1_CAPTURE=str(path),
                E1_LIMIT=str(call["limit"]),
            ),
            timeout=20,
            capture_output=True,
        )
        code, stdout, stderr = result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr = 124, error.stdout or b"", error.stderr or b""
    except OSError:
        code, stdout, stderr = 127, b"", b"witness failed to start"
    with (folder / (arm + ".out")).open("xb") as output, (folder / (arm + ".err")).open(
        "xb"
    ) as errors:
        output.write(stdout)
        errors.write(stderr)
    return dict(
        call,
        code=code,
        start_ns=start,
        end_ns=time.monotonic_ns(),
        stdout=sha256(stdout),
        stderr=sha256(stderr),
        trace=file_sha256(path) if path.exists() else None,
    )


def stage(line, case, ordinal):
    filename, name, geometry, arguments, workspace = line.split("\t")
    module = Path(filename)
    identity = case["identity"]
    suffix = (
        Path("pt-data") / e1c.ROOTS[identity["wire"]] / "inputs" / identity["release"]
    )
    require(
        module.is_absolute()
        and module.parent.parts[-len(suffix.parts) :] == suffix.parts,
        "wrong witness library",
    )
    require(
        (ordinal == 0 and module.name == identity["main"])
        or (ordinal == 1 and module.name in identity["helpers"]),
        "wrong witness image",
    )
    shape = [int(value) for value in geometry.split()]
    width = case["threads"] if ordinal == 0 else 256
    require(
        shape[0] > 0
        and shape[0] % width == 0
        and shape[1:] == [1, 1, width, 1, 1, 0, 0],
        "wrong launch shape",
    )
    require(
        re.fullmatch(r"(?:[0-9a-f]{2}){1,4096}", arguments)
        and 0 <= int(workspace) < 2**64 - 1,
        "invalid witness payload",
    )
    return sha256(name.encode()), shape[0]


def resolve(case, traces, codes):
    """T overrides 1 on the same main. Compute S/T global X before checking the helper count."""
    if any(code not in (76, 77) for code in codes):
        return None, "untimed witness failed"
    split = None
    try:
        main = {arm: stage(traces[arm][0], case, 0) for arm in "ST"}
        require(
            main["S"][0] == main["T"][0] == sha256(case["kernel_name"].encode()),
            "wrong main kernel",
        )
        key = case["key"]
        tile_m, tile_n = case["macro_tile"]
        tiles_m = (key["m"] + tile_m - 1) // tile_m
        tiles_n = (key["n"] + tile_n - 1) // tile_n
        require(
            key["batch_count"] == 1
            and main["T"][1] == tiles_m * tiles_n * case["threads"],
            "wrong T grid",
        )
        quotient, remainder = divmod(main["S"][1], main["T"][1])
        require(not remainder and quotient > 0, "nonintegral dispatch ratio")
        split = quotient
        if split != case["edit"]["from"]:
            return split, DISCREPANCY
        require(codes == [76, 76], "wrong witness stage count")
        for arm in "ST":
            symbols = [
                stage(line, case, index)[0] for index, line in enumerate(traces[arm])
            ]
            require(symbols == case["stage_digests"][arm], "wrong witness stages")
    except (ValueError, IndexError, KeyError) as error:
        return split, (
            str(error) if isinstance(error, SchemaError) else "invalid witness"
        )
    return split, None


def inspect(run, case, digest, earliest, latest):
    folder = run / f"geometry/{case['index']:03}"
    receipt = e1c.pinned(folder / "witness.json", digest)
    require(
        receipt["index"] == case["index"] and receipt["pending"] is None,
        "incomplete witness",
    )
    traces, codes = {}, []
    for arm, call in zip("ST", receipt["calls"], strict=True):
        earliest = guard.interval(call, earliest, latest)
        path = folder / (arm + ".trace")
        require(
            all(call[key] == value for key, value in invocation(case, arm).items())
            and file_sha256(folder / (arm + ".out")) == call["stdout"]
            and file_sha256(folder / (arm + ".err")) == call["stderr"]
            and (file_sha256(path) if path.exists() else None) == call["trace"],
            "changed witness evidence",
        )
        traces[arm] = (
            path.read_text(errors="replace").splitlines() if path.exists() else []
        )
        codes.append(call["code"])
    return resolve(case, traces, codes)


def witness(run, case, verifier, data, start, context):
    folder = run / f"geometry/{case['index']:03}"
    folder.mkdir(parents=True)
    path = folder / "witness.json"
    env = e1c.environment(data, case["identity"])
    require(file_sha256(verifier.executable) == verifier.binary_sha256, "bench changed")
    receipt = dict(index=case["index"], calls=[])
    for arm in "ST":
        call = invocation(case, arm)
        save_record(path, dict(receipt, pending=call))
        receipt["calls"].append(attempt(folder, call, verifier, env))
        save_record(path, dict(receipt, pending=None))
    digest = file_sha256(path)
    split, reason = inspect(run, case, digest, start, time.monotonic_ns())
    return digest, split, reason, protocol.context(context, digest)
