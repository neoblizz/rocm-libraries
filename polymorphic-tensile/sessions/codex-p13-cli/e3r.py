#!/usr/bin/env python3
"""Usage: python3 -B e3r.py {prepare,verify,launch,replay} ROOT [SHA256] [--report NEW_FILE]."""

import argparse
import datetime
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

import e1c
import e3_f9 as f9
import e3_guard as guard
import e3_protocol as protocol
import e3_replay as replay
import e3_run as runner
import e3r_barrier as barrier
from optgraph.bench import file_sha256
from optgraph.checkpoint import Paused, save_record
from optgraph.contracts import SchemaError, encode, is_hex, require, sha256

PREREG = "ab76de29722cea66ea6b755aa86c34f9bf01c8fe6ac976ce7fecc56be44ada72"
PREREG_EPOCH = 1797635222
PRIOR_REPLAY = "50ed05a17eb995eb8c7e930735e5aa4d452dc617c40387f725b5144bd20831e5"
ROOT = protocol.DATA / "codex-p13-cli/e3r"
INSTALLATION = protocol.DATA / "codex-p13-cli/e3/bundle"
CLAIM = protocol.plans.CLAIM + "."


def definition(root, bench, frozen, preflight):
    require(file_sha256(root / "e3r-prereg.md") == PREREG, "wrong replication design")
    require(f9.verify(root, bench, frozen, preflight) == 59, "missing F9 proof")
    return dict(
        schema="e3r.protocol/1",
        claim=CLAIM,
        base_protocol_sha256=f9.SECOND,
        preregistration_sha256=PREREG,
        prior_replay_sha256=PRIOR_REPLAY,
        preflight_sha256=preflight,
        controller_sha256=file_sha256(__file__),
        barrier_sha256=file_sha256(barrier.__file__),
        participants=[barrier.participant(bench, lane) for lane in barrier.LANES],
        barrier_timeout_ns=barrier.WAIT_NS,
    )


def prepare(root):
    require(root == ROOT and not (root / "bundle/run").exists(), "wrong staging tree")
    bench, frozen = f9.pins(root)
    proof = f9.collect(root, bench, frozen, installation=INSTALLATION)
    protocol.write(root / "preflight.json", proof)
    spec = definition(root, bench, frozen, sha256(encode(proof)))
    protocol.write(root / "replication.json", spec)
    return sha256(encode(spec))


def load(root, digest):
    spec = e1c.pinned(root / "replication.json", digest)
    bench, frozen = f9.pins(root)
    require(
        spec == definition(root, bench, frozen, spec["preflight_sha256"]),
        "replication protocol drift",
    )
    return bench, frozen


def check_start(start, digest):
    guard.after_freeze(start["time"])
    require(
        start["protocol_sha256"] == digest
        and start["relayed"] is True
        and is_hex(start["nonce"], 32)
        and datetime.datetime.fromisoformat(start["time"]).timestamp()
        + guard.CLOCK_LAG_S
        > PREREG_EPOCH,
        "unbound replication launch",
    )
    guard.check_admission(
        start["admission"],
        guard.timestamp(start["start_ns"]),
        guard.timestamp(start["barrier_start_ns"]),
    )


def terminal(gate, lane, status, code):
    folder = gate.run / f"lane-{lane}"
    status.update(
        guard_sha256=file_sha256(folder / "guard.json"),
        end_ns=time.monotonic_ns(),
        code=code,
    )
    save_record(folder / "status.json", status)
    print(lane, status["state"], len(status["spans"]), code, flush=True)
    return code


def worker(root, digest, lane, campaign):
    require(lane in barrier.LANES, "not a replication lane")
    guard.locked(lane)
    directory = root / "bundle"
    run = directory / "run"
    start = e1c.pinned(run / "start.json", campaign)
    check_start(start, digest)
    require(not (run / "stop.json").exists(), "closed campaign")
    folder = run / f"lane-{lane}"
    folder.mkdir()
    output = folder / "guard.json"
    bench, frozen = load(root, digest)
    gate = barrier.Barrier(run, start, bench, frozen)
    device = frozen["devices"][lane]
    pool = directory / "ptpool.sh"
    status = dict(
        lane=lane, protocol_sha256=digest, start_ns=time.monotonic_ns(), spans=[]
    )
    try:
        guard.guard_lane(lane, device, pool, directory / "e3-device", output)
    except SchemaError as error:
        status.update(state="prebench_refusal", reason=str(error))
    status["arrival_sha256"] = gate.arrive(
        lane, status["start_ns"], status.get("reason")
    )
    if "reason" in status:
        return terminal(gate, lane, status, 4)
    deadline = protocol.read(output)["attempts"][0]["start_ns"] + guard.LIMIT_NS
    try:
        status["release_sha256"] = gate.wait()
        code = runner.run_rows(
            bench,
            protocol.manifest(bench, frozen, lane),
            protocol.context(digest, file_sha256(output)),
            protocol.DATA,
            run,
            lane,
            status["spans"],
            deadline,
        )
        status.update(state="finished")
    except (Paused, SchemaError) as error:
        status.update(state="stopped", reason=str(error), held_ns=time.monotonic_ns())
        code = 4
    status["after"] = guard.observe(pool, device["pci"]["bus"])
    try:
        guard.check_metadata(lane, device, status["after"])
    except SchemaError as error:
        status.update(state="invalid", reason=str(error))
        code = 5
    return terminal(gate, lane, status, code)


def halt_before_dispatch(gate, digest, entry, reason):
    """A timed parent readiness refusal, not a simulated probe or a free lane."""
    require(reason in barrier.SAFETY, "not a safety stop")
    lane, timestamp = entry["lane"], entry["start_ns"]
    folder = gate.run / f"lane-{lane}"
    folder.mkdir()
    halt = dict(
        step="idle", start_ns=timestamp, end_ns=time.monotonic_ns(), reason=reason
    )
    save_record(folder / "guard.json", dict(lane=lane, attempts=[], halt=halt))
    status = dict(
        lane=lane,
        protocol_sha256=digest,
        start_ns=timestamp,
        spans=[],
        state="prebench_refusal",
        reason=reason,
        arrival_sha256=gate.arrive(lane, timestamp, reason),
    )
    entry["code"] = terminal(gate, lane, status, 4)


def dispatch(root, digest, gate):
    processes, workers = {}, []
    for lane in barrier.LANES:
        if workers:
            time.sleep(guard.STAGGER)
        command = [
            "bash",
            root / "bundle/ptpool.sh",
            "run",
            str(lane),
            sys.executable,
            "-B",
            Path(__file__).resolve(),
            "lane",
            root,
            digest,
            "--lane",
            str(lane),
            "--campaign",
            gate.campaign,
        ]
        entry = dict(lane=lane, start_ns=time.monotonic_ns())
        workers.append(entry)
        with (gate.run / f"lane-{lane}.log").open("xb") as log:
            try:
                guard.ready()
                processes[lane] = subprocess.Popen(
                    command, stdout=log, stderr=subprocess.STDOUT
                )
            except SchemaError as error:
                halt_before_dispatch(gate, digest, entry, str(error))
            except OSError:
                entry["code"] = 127
    proof = gate.coordinate(processes)
    for entry in workers:
        lane = entry["lane"]
        if lane in processes:
            entry["code"] = processes[lane].wait()
        folder = gate.run / f"lane-{lane}"
        if not gate.marker(lane).exists():
            folder.mkdir(exist_ok=True)
            save_record(
                gate.marker(lane),
                dict(
                    **gate.participants[lane],
                    campaign_sha256=gate.campaign,
                    reason=barrier.INVALID,
                    start_ns=entry["start_ns"],
                    end_ns=time.monotonic_ns(),
                ),
            )
        status = folder / "status.json"
        entry.update(
            log_sha256=file_sha256(gate.run / f"lane-{lane}.log"),
            status_sha256=file_sha256(status) if status.exists() else None,
        )
    return workers, proof


def launch(root, digest):
    require(root == ROOT, "wrong pool root")
    guard.ready()
    pins = load(root, digest)
    require(protocol.prepare(INSTALLATION) == pins, "preflight drift")
    run = root / "bundle/run"
    run.mkdir()
    (run / "records").mkdir()
    (run / "slots").mkdir()
    start = dict(
        protocol_sha256=digest,
        relayed=True,
        nonce=secrets.token_hex(16),
        time=runner.now(),
        start_ns=time.monotonic_ns(),
        admission=guard.admission(root / "bundle/ptpool.sh"),
        barrier_start_ns=time.monotonic_ns(),
    )
    protocol.write(run / "start.json", start)
    check_start(start, digest)
    workers, proof = dispatch(root, digest, barrier.Barrier(run, start, *pins))
    stop = dict(
        protocol_sha256=digest,
        workers=workers,
        barrier_sha256=proof,
        workers_end_ns=time.monotonic_ns(),
        postflight_ok=False,
    )
    try:
        stop["idle_after"] = guard.capture(
            ["bash", root / "bundle/ptpool.sh", "sample"]
        )
        stop["postflight_ok"] = (
            protocol.prepare(INSTALLATION) == load(root, digest) == pins
        )
    finally:
        stop.update(time=runner.now(), end_ns=time.monotonic_ns())
        save_record(run / "stop.json", stop)
    require(stop["postflight_ok"], "postflight drift")
    return 4 if any(entry["code"] for entry in workers) else 0


def aggregate(run, digest, bench, frozen):
    """Audit the common barrier before accepting any of the four F9 lane replays."""
    start = protocol.read(run / "start.json")
    check_start(start, digest)
    gate = barrier.Barrier(run, start, bench, frozen)
    stop = protocol.read(run / "stop.json")
    end = guard.timestamp(stop["workers_end_ns"])
    guard.interval(stop["idle_after"], end, guard.timestamp(stop["end_ns"]))
    require(
        stop["protocol_sha256"] == digest
        and stop["postflight_ok"] is True
        and tuple(entry["lane"] for entry in stop["workers"]) == barrier.LANES,
        "wrong replication workers or postflight",
    )
    decision = e1c.pinned(gate.path, stop["barrier_sha256"])
    gate.check(decision, end)
    lanes, rows = [], []
    earliest = gate.start
    for entry in stop["workers"]:
        lane = entry["lane"]
        require(
            earliest <= guard.timestamp(entry["start_ns"]) <= end, "missing stagger"
        )
        earliest = entry["start_ns"] + guard.STAGGER * 10**9
        status = e1c.pinned(run / f"lane-{lane}/status.json", entry["status_sha256"])
        gate.audit(decision, entry, status)
        state, outcomes, cost = replay.audit_lane(
            run, digest, bench, frozen, entry, end
        )
        rows.extend(outcomes)
        lanes.append(
            dict(
                lane=lane,
                code=entry["code"],
                state=state,
                exclusive_ns=cost,
                refused=sum(not row["verified"] for row in outcomes),
            )
        )
    for lane in set(range(protocol.LANES)) - set(barrier.LANES):
        require(not (run / f"lane-{lane}").exists(), "unassigned lane")
        for identifier in bench["order"][lane :: protocol.LANES]:
            index = bench["cases"][identifier]["index"]
            replay.unattempted(run, index, identifier)
            require(not (run / f"geometry/{index:03}").exists(), "unassigned witness")
    rows.sort(key=lambda row: row["index"])
    require(
        [row["index"] for row in rows]
        == [
            index
            for index in range(protocol.COUNT)
            if index % protocol.LANES in barrier.LANES
        ],
        "missing or duplicate replication row",
    )
    verified = sum(row["verified"] for row in rows)
    return dict(
        schema="e3r.replay/1",
        claim=CLAIM,
        protocol_sha256=digest,
        campaign_sha256=gate.campaign,
        integrity_ok=True,
        barrier_refusal=decision["reason"],
        resolver_discrepancies=[
            row["index"]
            for row in rows
            if row.get("reason") == replay.geometry.DISCREPANCY
        ],
        exclusive_ns=sum(lane["exclusive_ns"] for lane in lanes),
        verified=verified,
        refused=len(rows) - verified,
        invalid=0,
        prebench_refusals=sum(lane["state"] == "prebench_refusal" for lane in lanes),
        unattempted=sum(row["attempted"] == 0 for row in rows),
        attempted_incomplete=sum(
            bool(row["attempted"]) and not row["verified"] for row in rows
        ),
        lanes=lanes,
        rows=rows,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("prepare", "verify", "launch", "lane", "replay")
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("digest", nargs="?")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--steering-relayed-gate-ok", action="store_true")
    parser.add_argument("--lane", type=int, choices=barrier.LANES)
    parser.add_argument("--campaign")
    args = parser.parse_args(argv)
    root = args.root.resolve(strict=True)
    require(
        (args.action == "launch") == args.steering_relayed_gate_ok,
        "written relay required",
    )
    require(
        (args.action == "prepare") == (args.digest is None), "expected protocol SHA256"
    )
    require((args.action == "replay") == bool(args.report), "replay needs a new report")
    require(
        (args.action == "lane") == (args.lane is not None) == bool(args.campaign),
        "invalid lane",
    )
    print(CLAIM, flush=True)
    if args.action == "lane":
        require(root == ROOT, "wrong pool root")
        return worker(root, args.digest, args.lane, args.campaign)
    require(os.getenv("HIP_VISIBLE_DEVICES") == "-1", "run parent masked")
    if args.action == "launch":
        return launch(root, args.digest)
    digest = prepare(root) if args.action == "prepare" else args.digest
    pins = load(root, digest)
    print("protocol", digest, "preflight", file_sha256(root / "preflight.json"))
    if args.action == "replay":
        report = aggregate(root / "bundle/run", digest, *pins)
        protocol.write(args.report, report)
        print("verified", report["verified"], "refused", report["refused"])
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
