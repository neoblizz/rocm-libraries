#!/usr/bin/env python3
"""Usage: python3 -B runtime/e5_run.py replay ROOT SHA NEW_FILE | launch ROOT SHA LANE (relay only)."""

import argparse
import os
import sys
from pathlib import Path
from statistics import median

import e1c
import e3_guard as guard
import e4_check as check
import e5_freeze as freeze
import e5_protocol as spec
from optgraph.bench import file_sha256
from optgraph.contracts import SchemaError, decode, encode, require, sha256


from e4_run import Journal, Stop, hardware, ownership


def check_witness(journal, row, home, installed, commands):
    directory = journal.path.parent / str(row["index"])
    identifier = str(row["index"])
    actual = journal.take(
        identifier + "/binding",
        lambda: spec.binding(row, e1c.folder(home / "pt-data", row["identity"])),
    )
    require(actual == installed["bindings"][identifier], "changed symbol-to-UID map")
    traces, codes, diagnostics = {}, [], {}
    for arm in "ST":
        code, _, traces[arm] = journal.invoke(row, arm, commands[arm])
        codes.append(code)
        diagnostics[arm] = (directory / (arm + ".err")).read_text(errors="replace")
    fresh = spec.witness(row, home, traces, codes, diagnostics)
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
        schema="e5.observation/1",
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
