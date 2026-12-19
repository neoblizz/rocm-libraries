#!/usr/bin/env python3
"""Usage: python3 -B runtime/e4_run.py replay ROOT SHA NEW_FILE | launch ROOT SHA LANE (relay only)."""

import argparse
import datetime
import os
import subprocess
import sys
import time
from pathlib import Path
from statistics import median

import e1c
import e3_guard as guard
import e4_check as check
import e4_freeze as freeze
import e4_protocol as spec
from optgraph.bench import file_sha256
from optgraph.checkpoint import save_record
from optgraph.contracts import SchemaError, decode, encode, require, sha256


class Stop(RuntimeError):
    """A safety stop, not a request to try another launch."""


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def execute(directory, name, call):
    timeout = 180 if name == "run" else (20 if name in ("S", "T") else 45)
    try:
        process = subprocess.run(
            call["argv"],
            env=call["environment"],
            cwd=directory,
            capture_output=True,
            timeout=timeout,
        )
        code, out, err = process.returncode, process.stdout, process.stderr
    except subprocess.TimeoutExpired as error:
        code, out, err = 124, error.stdout or b"", error.stderr or b""
    except OSError:
        code, out, err = 127, b"", b"failed to start"
    for suffix, raw in (("out", out), ("err", err)):
        with (directory / f"{name}.{suffix}").open("xb") as stream:
            stream.write(raw)
    trace = directory / (name + ".trace")
    return dict(
        call=call,
        code=code,
        stdout=sha256(out),
        stderr=sha256(err),
        trace=file_sha256(trace) if trace.exists() else None,
    )


class Journal:
    """Live: append calls exactly once. Offline: consume the same ordered raw evidence, no probes."""

    def __init__(self, root, lane, digest, live):
        self.live = live
        self.root = root
        self.path = root / "run/journal.json"
        self.lane = lane
        self.offset = 0
        self.previous = 0
        if live:
            self.path.parent.mkdir()
            self.data = dict(
                lane=lane, protocol=digest, started=now(), events=[], pending=None
            )
            save_record(self.path, self.data)
        else:
            self.data = spec.read(self.path)
            require(
                self.data["lane"] == lane
                and self.data["protocol"] == digest
                and self.data["pending"] is None,
                "unbound or unfinished journal",
            )

    def take(self, label, action):
        if self.live:
            save_record(self.path, dict(self.data, pending=label))
            entry = dict(label=label, start_ns=time.monotonic_ns())
            try:
                guard.ready()
            except SchemaError as error:
                entry["halt"] = str(error)
            else:
                try:
                    entry["result"] = action()
                except (OSError, SchemaError) as error:
                    entry["failure"] = type(error).__name__
            entry["end_ns"] = time.monotonic_ns()
            self.data["events"].append(entry)
            save_record(self.path, self.data)
        entry = self.data["events"][self.offset]
        self.offset += 1
        require(entry["label"] == label, "unexpected event or order")
        self.previous = guard.interval(entry, self.previous)
        if "halt" in entry:
            require(
                entry["halt"] in ("pool on hold", "low disk") and "result" not in entry,
                "wrong safety refusal",
            )
            raise Stop(entry["halt"])
        if "failure" in entry:
            raise Stop(label + ": " + entry["failure"])
        return entry["result"]

    def invoke(self, row, name, call):
        directory = self.path.parent / str(row["index"])
        result = self.take(
            f"{row['index']}/{name}", lambda: execute(directory, name, call)
        )
        trace = directory / (name + ".trace")
        output = (directory / (name + ".out")).read_bytes()
        require(
            result["call"] == call
            and sha256(output) == result["stdout"]
            and file_sha256(directory / (name + ".err")) == result["stderr"]
            and (file_sha256(trace) if trace.exists() else None) == result["trace"],
            "call or pipe drift",
        )
        if result["code"] in (124, 127) or result["code"] < 0:
            raise Stop(name + " process failed")
        return (
            result["code"],
            output,
            trace.read_text(errors="replace").splitlines() if trace.exists() else [],
        )

    def artifact(self, path, raw):
        if self.live:
            with path.open("xb") as stream:
                stream.write(raw)
        require(path.read_bytes() == raw, "artifact drift: " + path.name)

    def finish(self):
        require(self.offset == len(self.data["events"]), "unexpected trailing event")
        if self.live:
            self.data.update(ended=now(), end_ns=time.monotonic_ns())
            save_record(self.path, self.data)
        end = guard.timestamp(self.data["end_ns"])
        require(self.previous <= end, "terminal time precedes probe")
        return end


def safety(function, *args):
    try:
        return function(*args)
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise Stop(str(error)) from error


def ownership(journal, first, tag):
    kfd = journal.take(
        tag + "/kfd",
        lambda: guard.capture([e1c.ROCM / "bin/rocm-smi", "--showpidgpus"]),
    )
    safety(
        guard.check_admission,
        dict(gpus=first, kfd=kfd),
        first["start_ns"],
        journal.previous,
    )


def hardware(journal, expected, label):
    metadata = journal.take(
        label + "/meta",
        lambda: guard.observe(journal.root / "bin/ptpool.sh", expected["pci"]["bus"]),
    )
    safety(guard.check_metadata, journal.lane, expected, metadata)
    profile = journal.take(
        label + "/device",
        lambda: guard.capture([journal.root / "bin/e3-device", "--locked-lane"]),
    )
    safety(guard.check_device, expected, profile)


def check_witness(journal, row, home, installed, commands):
    directory = journal.path.parent / str(row["index"])
    identifier = str(row["index"])
    actual = journal.take(
        identifier + "/binding",
        lambda: spec.binding(row, e1c.folder(home / "pt-data", row["identity"])),
    )
    require(actual == installed["bindings"][identifier], "changed symbol-to-UID map")
    traces, codes = {}, []
    for arm in "ST":
        code, _, traces[arm] = journal.invoke(row, arm, commands[arm])
        codes.append(code)
    fresh = spec.witness(row, home, traces, codes)
    journal.artifact(directory / "witness.json", encode(fresh))
    return fresh


def apply(journal, first, home, row, expected, commands, fresh, emitted, outcome):
    directory = journal.path.parent / str(row["index"])
    for filename, raw in spec.controls(emitted).items():
        journal.artifact(directory / filename, raw)
    ownership(journal, first, str(row["index"]) + "/controls")
    calls = outcome["controls"]
    for mode in (*spec.CONTROLS, *spec.TIMES):
        if mode in spec.TIMES and calls["apply"] != "T":
            break
        code, output, traces = journal.invoke(row, mode, commands[mode])
        try:
            value = spec.consumer(
                row, expected, home, mode, output.decode(), traces, fresh, code
            )
        except (ValueError, KeyError, TypeError) as error:
            outcome["errors"][mode] = str(error)
            if mode in spec.CONTROLS:
                calls[mode] = "failed"
        else:
            if mode in spec.CONTROLS:
                calls[mode] = value
            else:
                outcome["times_us"].append(value)
    if len(outcome["times_us"]) == 5:
        outcome["median_us"] = median(outcome["times_us"])


def one(journal, first, row, protocol, preflight, outcome):
    home = Path(preflight["home"])
    lane = journal.lane
    expected = protocol["devices"][lane]
    identifier = str(row["index"])
    directory = journal.path.parent / identifier
    if journal.live:
        directory.mkdir()
    commands = spec.schedule(home, row, lane)
    manifest = spec.manifest(row, expected, protocol["inventory_sha256"])
    pins = protocol["commands"][identifier][lane]
    require(
        sha256(encode(commands)) == pins["schedule_sha256"]
        and sha256(encode(manifest)) == pins["manifest_sha256"],
        "wrong frozen schedule",
    )
    outcome["status"] = "witness"
    try:
        fresh = check_witness(journal, row, home, preflight["installation"], commands)
    except (ValueError, KeyError, IndexError) as error:
        outcome.update(status="witness refusal", reason=str(error))
        require(
            not (directory / "cache.csv").exists()
            and not (directory / "report.json").exists(),
            "emission after refusal",
        )
        return
    outcome.update(status="stock run", split=fresh["split"])
    ownership(journal, first, identifier + "/verify")
    journal.artifact(directory / "bench.json", encode(manifest))
    if journal.live:
        (directory / "logs").mkdir()
    code, stdout, traces = journal.invoke(row, "run", commands["run"])
    require(not traces, "unexpected timed interposer")
    if (
        code == 4
        and not (directory / "report.json").exists()
        and decode(stdout).get("error") == "benchmark on hold"
    ):
        require(not (directory / "cache.csv").exists(), "cache on HOLD")
        raise Stop("benchmark on hold")
    outcome["disk"] = (directory / "cache.csv").exists()
    outcome["integrity"] = False
    try:
        observed = check.verification(
            directory, row, commands["run"], code, manifest, preflight
        )
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        outcome.update(
            status="integrity failure",
            reason=str(error),
            **check.failed_delivery(stdout, outcome["disk"]),
        )
        return
    if observed is None:
        outcome.update(status="rank 1 differs", integrity=None)
        return
    record, winners = observed
    outcome.update(
        status="verifier failure" if code == 4 else "verified",
        decision=record["decision"],
        slots=len(record["argv"]),
        emitted=len(winners),
        integrity=True,
        s_us=record["s_median_us"],
        t_us=record["t_median_us"],
        ln_ratio=record["ln_ratio"],
        detail=record.get("detail"),
    )
    if winners:
        outcome["controls"] = dict.fromkeys(spec.CONTROLS, "missing")
        apply(journal, first, home, row, expected, commands, fresh, winners[0], outcome)
    expected_csv = {"cache.csv", "cell.csv", "foreign.csv"} if winners else set()
    require(
        {path.name for path in directory.glob("*.csv")} == expected_csv,
        "unexpected overlay artifact",
    )


def process(journal, rows, protocol, preflight):
    expected = protocol["devices"][journal.lane]
    outcomes = [
        dict(
            index=row["index"],
            status="unattempted",
            integrity=None,
            errors={},
            times_us=[],
            planned=row["edit"]["from"],
            emitted=None,
            controls={},
        )
        for row in rows
    ]
    reason = None
    try:
        first = journal.take(
            "sample",
            lambda: guard.capture(["bash", journal.root / "bin/ptpool.sh", "sample"]),
        )
        ownership(journal, first, "admission")
        hardware(journal, expected, "before")
        for row, outcome in zip(rows, outcomes, strict=True):
            ownership(journal, first, str(row["index"]) + "/start")
            if journal.previous - first["start_ns"] >= spec.LIMIT_NS:
                reason = "30-minute cutoff"
                break
            one(journal, first, row, protocol, preflight, outcome)
        ownership(journal, first, "postflight")
        hardware(journal, expected, "after")
        repeated = journal.take(
            "inventory",
            lambda: freeze.validate(journal.root, journal.data["protocol"], live=True)[
                1
            ]["inventory_sha256"],
        )
        require(repeated == protocol["inventory_sha256"], "postflight drift")
    except Stop as error:
        reason = str(error)
    end = journal.finish()
    admission = journal.data["events"][0].get("result")
    start = admission["start_ns"] if admission else None
    if admission:
        guard.interval(
            admission,
            journal.data["events"][0]["start_ns"],
            journal.data["events"][0]["end_ns"],
        )
    complete = all(outcome["integrity"] is True for outcome in outcomes)
    controls_ok = sum(outcome["controls"] == spec.CONTROLS for outcome in outcomes)
    return dict(
        schema="e4.observation/1",
        lane=journal.lane,
        protocol=journal.data["protocol"],
        reason=reason,
        start_ns=start,
        end_ns=end,
        exclusive_ns=None if start is None else end - start,
        journal_sha256=file_sha256(journal.path),
        outcomes=outcomes,
        integrity_all_four=complete,
        verified=sum(outcome["status"] == "verified" for outcome in outcomes),
        emitted=sum(outcome["emitted"] or 0 for outcome in outcomes),
        controls_complete=controls_ok,
    )


def run(root, digest, lane=None):
    live = lane is not None
    if live:
        require(
            root == spec.ROOT == Path.cwd()
            and not os.getenv("LD_PRELOAD")
            and not os.getenv("LD_AUDIT"),
            "wrong worker",
        )
        guard.locked(lane)
    else:
        lane = spec.read(root / "run/journal.json")["lane"]
    rows, protocol, preflight = freeze.validate(root, digest, live=live)
    require(type(lane) is int and 0 <= lane < 8, "invalid lane")
    journal = Journal(root, lane, digest, live)
    observation = process(journal, rows, protocol, preflight)
    journal.artifact(root / "run/terminal.json", encode(observation))
    return observation


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("replay", "launch"))
    parser.add_argument("root", type=Path)
    parser.add_argument("digest")
    parser.add_argument("target")
    args = parser.parse_args()
    if args.action == "replay":
        spec.write(Path(args.target), run(args.root, args.digest))
    else:
        report = run(args.root, args.digest, int(args.target))
        print("terminal", sha256(encode(report)), flush=True)
        if (
            report["reason"]
            or not report["integrity_all_four"]
            or report["verified"] != 4
            or report["controls_complete"] != report["emitted"]
        ):
            sys.exit(4)
