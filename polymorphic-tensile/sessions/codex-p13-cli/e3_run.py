#!/usr/bin/env python3
"""Usage: python3 -B e3_run.py {prepare,dry-run,launch} DIR [SHA256] (launch requires relay)."""

import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import e1c
import e3_geometry as geometry
import e3_guard as guard
import e3_protocol as protocol
from optgraph.bench import BenchVerifier, file_sha256
from optgraph.checkpoint import Paused, save_record
from optgraph.contracts import SchemaError, encode, require, sha256


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def run_rows(bench, manifest, context, data, run, lane, spans, deadline_ns):
    verifier = BenchVerifier(
        manifest,
        0,
        str(data / e1c.BINARIES["hipblaslt-bench"]),
        context_sha256=context,
        checkpoint_dir=run / "slots",
    )
    require(
        verifier.binary_sha256 == bench["binaries"]["hipblaslt-bench"], "bench drift"
    )
    failed = False
    for identifier in bench["order"][lane :: protocol.LANES]:
        case = bench["cases"][identifier]
        index = case["index"]
        path = run / "records" / f"{index:03}.json"
        require(not path.exists(), "row already attempted")
        guard.ready()
        start = time.monotonic_ns()
        if start >= deadline_ns:
            raise Paused(guard.CUTOFF)
        digest, split, reason, row_context = geometry.witness(
            run, case, verifier, data, start, context
        )
        span = dict(
            index=index,
            start_ns=start,
            geometry_sha256=digest,
            observed_split=split,
            refusal=reason,
            record_sha256=None,
            timing_start_ns=None,
        )
        if reason is None:
            verifier.context_sha256 = row_context
            span["timing_start_ns"] = time.monotonic_ns()
            try:
                record = e1c.record_row(
                    verifier, bench, identifier, path, data, guard.HOLD
                )
            except Paused as error:
                require(
                    str(error) == guard.PRE_SLOT_HOLD and not path.exists(),
                    "interrupted row",
                )
                span.update(
                    timing_start_ns=None, refusal=str(error), end_ns=time.monotonic_ns()
                )
                spans.append(span)
                raise
            span["record_sha256"] = file_sha256(path)
            failed |= record["decision"] == "error"
        else:
            failed = True
        span["end_ns"] = time.monotonic_ns()
        spans.append(span)
    return 4 if failed else 0


def worker(directory, digest, lane):
    guard.locked(lane)
    run = directory / "run"
    start = protocol.read(run / "start.json")
    guard.after_freeze(start["time"])
    require(
        start["protocol_sha256"] == digest
        and start["relayed"] is True
        and not (run / "stop.json").exists(),
        "no active relay",
    )
    guard.check_admission(start["admission"], start["start_ns"], time.monotonic_ns())
    folder = run / f"lane-{lane}"
    folder.mkdir()
    output = folder / "guard.json"
    bench, frozen = protocol.load(directory, digest)
    device = frozen["devices"][lane]
    pool, helper = directory / "ptpool.sh", directory / "e3-device"
    require(
        file_sha256(pool) == protocol.POOL
        and file_sha256(helper) == frozen["query_sha256"]
        and file_sha256(directory / "capture.so") == frozen["capture_sha256"],
        "probe drift",
    )
    status = dict(
        lane=lane, protocol_sha256=digest, start_ns=time.monotonic_ns(), spans=[]
    )
    try:
        guard.guard_lane(lane, device, pool, helper, output)
    except SchemaError as error:
        status.update(state="prebench_refusal", reason=str(error))
        code = 4
    else:
        manifest = protocol.manifest(bench, frozen, lane)
        context = protocol.context(digest, file_sha256(output))
        deadline_ns = protocol.read(output)["attempts"][0]["start_ns"] + guard.LIMIT_NS
        try:
            code = run_rows(
                bench,
                manifest,
                context,
                protocol.DATA,
                run,
                lane,
                status["spans"],
                deadline_ns,
            )
            status.update(state="finished")
        except (Paused, SchemaError) as error:
            status.update(
                state="stopped", reason=str(error), held_ns=time.monotonic_ns()
            )
            code = 4
        status["after"] = guard.observe(pool, device["pci"]["bus"])
        try:
            guard.check_metadata(lane, device, status["after"])
        except SchemaError as error:
            status.update(state="invalid", reason=str(error))
            code = 5
    status.update(
        guard_sha256=file_sha256(output) if output.exists() else None,
        end_ns=time.monotonic_ns(),
        code=code,
    )
    save_record(folder / "status.json", status)
    print(lane, status["state"], len(status["spans"]), code, flush=True)
    return code


def dispatch(directory, digest):
    run = directory / "run"
    processes, workers = {}, []
    for lane in range(protocol.LANES):
        if lane:
            time.sleep(guard.STAGGER)
        command = [
            "bash",
            directory / "ptpool.sh",
            "run",
            str(lane),
            sys.executable,
            "-B",
            Path(__file__).resolve(),
            "lane",
            directory,
            digest,
            "--lane",
            str(lane),
        ]
        entry = dict(lane=lane, start_ns=time.monotonic_ns())
        workers.append(entry)
        with (run / f"lane-{lane}.log").open("xb") as log:
            try:
                guard.ready()
                processes[lane] = subprocess.Popen(
                    command, stdout=log, stderr=subprocess.STDOUT
                )
            except (OSError, SchemaError) as error:
                entry.update(code=127, launch_failure=type(error).__name__)
    for lane, entry in enumerate(workers):
        if lane in processes:
            entry["code"] = processes[lane].wait()
        status = run / f"lane-{lane}/status.json"
        entry.update(
            log_sha256=file_sha256(run / f"lane-{lane}.log"),
            status_sha256=file_sha256(status) if status.exists() else None,
        )
    return workers


def launch(directory, digest):
    guard.ready()
    guard.after_freeze(now())
    pins = protocol.load(directory, digest)
    require(protocol.prepare(directory) == pins, "preflight drift")
    guard.ready()
    run = directory / "run"
    run.mkdir()
    (run / "records").mkdir()
    (run / "slots").mkdir()
    start_ns = time.monotonic_ns()
    admission = guard.admission(directory / "ptpool.sh")
    protocol.write(
        run / "start.json",
        dict(
            protocol_sha256=digest,
            relayed=True,
            time=now(),
            start_ns=start_ns,
            admission=admission,
        ),
    )
    guard.check_admission(admission, start_ns, time.monotonic_ns())
    guard.ready()
    workers = dispatch(directory, digest)
    codes = [worker["code"] for worker in workers]
    print("worker exits", codes, flush=True)
    stop = dict(
        protocol_sha256=digest,
        workers=workers,
        workers_end_ns=time.monotonic_ns(),
        postflight_ok=False,
    )
    try:
        stop["idle_after"] = guard.capture(["bash", directory / "ptpool.sh", "sample"])
        stop["postflight_ok"] = protocol.prepare(directory) == pins
    finally:
        stop.update(time=now(), end_ns=time.monotonic_ns())
        save_record(run / "stop.json", stop)
    require(stop["postflight_ok"], "postflight drift")
    return 4 if any(codes) else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "dry-run", "launch", "lane"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("digest", nargs="?")
    parser.add_argument("--lane", type=int, choices=range(protocol.LANES))
    parser.add_argument("--steering-relayed-gate-ok", action="store_true")
    parser.add_argument("--verifier-git")
    args = parser.parse_args(argv)
    directory = args.directory.resolve(strict=True)
    require(
        (args.action == "launch") == args.steering_relayed_gate_ok,
        "launch requires review and written steering relay",
    )
    require((args.action == "lane") == (args.lane is not None), "invalid lane")
    require(
        (args.action == "prepare") == bool(args.verifier_git),
        "prepare needs --verifier-git SHA",
    )
    require(
        (args.action == "prepare") == (args.digest is None), "expected protocol SHA256"
    )
    if args.action == "lane":
        return worker(directory, args.digest, args.lane)
    require(os.getenv("HIP_VISIBLE_DEVICES") == "-1", "run parent masked")
    if args.action == "launch":
        return launch(directory, args.digest)
    if args.action == "prepare":
        protocol.create_inputs(directory, args.verifier_git)
        bench, frozen = protocol.prepare(directory)
        protocol.write(directory / "bench.json", bench)
        protocol.write(directory / "protocol.json", frozen)
        print(sha256(encode(frozen)))
    else:
        bench, _ = protocol.load(directory, args.digest)
        for identifier in bench["order"]:
            for command in bench["cases"][identifier]["argv"]:
                print(json.dumps(command, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
