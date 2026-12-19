#!/usr/bin/env python3
"""Usage: python3 -B e2_run.py audit|launch|lane FREEZE_SHA256. Launch only after steering's relay."""

import argparse
import datetime
import fcntl
import os
import subprocess
import sys
import time
from pathlib import Path

import e1c
import e2_freeze as inventory
import e2_protocol as protocol
from optgraph.bench import file_sha256
from optgraph.contracts import encode, require, sha256
from optgraph.overlay import cache_bytes

EVIDENCE = inventory.EVIDENCE
DEVICE = EVIDENCE / "device"
HOLD = e1c.POOL / "HOLD"
POOL = inventory.POOL


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def ready():
    inventory.space()
    require(not HOLD.exists(), "HOLD present")


def pool(action):
    return subprocess.check_output(["bash", POOL, action], timeout=120)


def snapshot(label, digest):
    roster = e1c.pinned(EVIDENCE / "bench.json", protocol.ROSTER)
    witnesses = e1c.pinned(EVIDENCE / "e1b-freeze.json", e1c.FREEZE)
    metadata = pool("meta")
    with (DEVICE / (label + ".meta")).open("xb") as output:
        output.write(metadata)
    preflight = e1c.preflight(inventory.DATA, roster, witnesses, e1c.decode(metadata))
    require(
        preflight["library_manifest_sha256"] == protocol.INVENTORY,
        "D37 inventory mismatch",
    )
    for lane, device in enumerate(preflight["devices"]):
        row = protocol.read(inventory.INPUTS / str(lane) / "row.json")
        require(row["decision"]["provenance"] == device, "D37 device mismatch")
    preflight.update(freeze_sha256=digest, pci=witnesses["pci"])
    protocol.write(DEVICE / (label + ".json"), preflight)
    return preflight


def launch(frozen, digest):
    ready()
    require(not DEVICE.exists(), "device attempt already exists")
    require(inventory.freeze() == frozen, "preregistration drift")
    idle = pool("gpus").split()
    require(idle == [str(lane).encode() for lane in range(8)], "pool not fully idle")
    ready()
    DEVICE.mkdir()
    protocol.write(
        DEVICE / "start.json", dict(time=now(), idle=len(idle), freeze_sha256=digest)
    )
    before = snapshot("before", digest)
    ready()
    workers = {}
    for lane in range(e1c.LANES):
        argv = [
            "bash",
            POOL,
            "run",
            str(lane),
            sys.executable,
            "-B",
            Path(__file__).resolve(),
            "lane",
            digest,
        ]
        with (DEVICE / f"lane-{lane}.log").open("xb") as output:
            workers[str(lane)] = subprocess.Popen(
                argv, stdout=output, stderr=subprocess.STDOUT
            )
    codes = {lane: process.wait() for lane, process in workers.items()}
    print("worker exits", codes, flush=True)
    after = snapshot("after", digest)
    idle = pool("gpus").split()
    protocol.write(
        DEVICE / "stop.json",
        dict(time=now(), idle=len(idle), codes=codes, freeze_sha256=digest),
    )
    require(before == after and inventory.freeze() == frozen, "postflight drift")
    require(not any(codes.values()), "see worker logs; never rerun")


def locked_lane():
    lane = int(os.environ["PT_GPU"])
    require(
        0 <= lane < 8 and os.environ["HIP_VISIBLE_DEVICES"] == str(lane), "wrong GPU"
    )
    lock = e1c.POOL / f"gpu{lane}.lock"
    require(os.path.samefile(9, lock), "wrong lock")
    with lock.open("rb") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return lane
    raise ValueError("not locked")


def invoke(directory, name, call):
    ready()
    protocol.write(directory / (name + ".start"), dict(call, time=now()))
    stdout, stderr = (directory / (name + extension) for extension in (".out", ".err"))
    with stdout.open("xb") as output, stderr.open("xb") as errors:
        try:
            code = subprocess.run(
                call["argv"],
                env=call["environment"],
                cwd=directory,
                stdout=output,
                stderr=errors,
                timeout=180 if name == "verify" else 45,
            ).returncode
        except subprocess.TimeoutExpired:
            code = 124
    protocol.write(
        directory / (name + ".end"),
        dict(
            code=code,
            time=now(),
            stdout=file_sha256(stdout),
            stderr=file_sha256(stderr),
        ),
    )
    return code


def inspect_launch(directory, mode, row, code):
    require(code == 0, "consumer failed")
    trace = protocol.parse_launch((directory / (mode + ".out")).read_text(), row, mode)
    installed = row["installed"]
    module = e1c.folder(inventory.DATA, installed) / installed["main"]
    require(
        module.samefile(trace["image"]) and file_sha256(module) == installed["image"],
        "wrong code object",
    )
    expected = protocol.paths(inventory.HOME, mode == "original")
    require(
        {path.resolve() for path in expected.values()}
        == {Path(path).resolve() for path in trace["loaded"]},
        "wrong loaded libraries",
    )
    trace["mapped_sha256"] = inventory.digests(
        Path("/"), [*trace["loaded"], trace["image"]]
    )
    protocol.write(directory / (mode + ".trace"), trace)


def run_lane(frozen, digest):
    lane = locked_lane()
    ready()
    pins = frozen["rows"][lane]
    require(
        protocol.read(DEVICE / "before.json")["freeze_sha256"] == digest, "no preflight"
    )
    require(
        inventory.sources() == frozen["sources"]
        and inventory.binaries() == frozen["libraries"]["artifacts"],
        "source or binary changed",
    )
    inputs = inventory.INPUTS / str(lane)
    require(
        inventory.digests(inputs, protocol.INPUT_FILES) == pins["inputs"],
        "different plan",
    )
    row = protocol.read(inputs / "row.json")
    root = e1c.folder(inventory.DATA, row["installed"])
    require(
        inventory.digests(root, pins["installed_files"]) == pins["installed_files"],
        "different installed library",
    )
    require(
        sha256(encode(protocol.schedule(row))) == pins["calls_sha256"], "command drift"
    )
    calls = protocol.schedule(row, inventory.HOME)
    manifest = protocol.bench_manifest(
        row, pins["inputs"]["plan.json"], frozen["library_sha256"]
    )
    require(sha256(encode(manifest)) == pins["bench_manifest_sha256"], "manifest drift")
    require(str(lane).encode() in pool("sample").split(), "GPU busy")
    directory = DEVICE / str(lane)
    directory.mkdir()
    protocol.write(directory / "bench.json", manifest)
    verified = invoke(directory, "verify", calls["verify"])
    require(
        verified in (0, 3, 4) and (directory / "verify.json").is_file(),
        "verification failed",
    )
    emitted = invoke(directory, "emit", calls["emit"])
    require(emitted == verified, "unexpected emission status")
    report = protocol.read(directory / "emit.json")
    (record,) = report["verification"]
    print(
        "lane",
        lane,
        "index",
        row["index"],
        record["decision"],
        record.get("detail", ""),
        flush=True,
    )
    if emitted:
        require(
            not report["emitted"] and not (directory / "cache.csv").exists(),
            "unexpected delivery",
        )
        return
    (winner,) = report["emitted"]
    require(
        record["decision"] == "win"
        and record["edit_id"] == row["edit_id"]
        and record["argv"] == row["argv"]
        and winner["gsu"] == 1
        and winner["wgm"] is None
        and (directory / "cache.csv").read_bytes() == cache_bytes([winner]),
        "incorrect overlay",
    )
    for name, data in protocol.controls(winner).items():
        with (directory / name).open("xb") as output:
            output.write(data)
    failed = False
    for mode in [*protocol.CONTROLS, *protocol.TIMES]:
        if failed and mode in protocol.TIMES:
            break
        time.sleep(0.2)
        code = invoke(directory, mode, calls[mode])
        try:
            inspect_launch(directory, mode, row, code)
        except (ValueError, KeyError, OSError, TypeError) as error:
            print(mode, "failed", error, flush=True)
            failed = True
        else:
            print(mode, "OK", flush=True)
    ready()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("audit", "launch", "lane"))
    parser.add_argument("digest")
    parser.add_argument("--steering-relayed-gate-ok", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    frozen = e1c.pinned(EVIDENCE / "e2-freeze.json", args.digest)
    if args.action == "audit":
        require(os.getenv("HIP_VISIBLE_DEVICES") == "-1", "mask GPUs for audit")
        require(inventory.freeze() == frozen, "different freeze")
        print("masked audit OK", args.digest)
    elif args.action == "launch":
        require(args.steering_relayed_gate_ok, "written steering relay required")
        launch(frozen, args.digest)
    else:
        run_lane(frozen, args.digest)


if __name__ == "__main__":
    main()
