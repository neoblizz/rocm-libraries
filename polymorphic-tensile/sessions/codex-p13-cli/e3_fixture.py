#!/usr/bin/env python3
"""Usage: python3 -B e3_fixture.py E1C_ARCHIVE E1B_FREEZE E1C_PREFLIGHT SCRATCH (masked CPU)."""

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import e1c
import e2_prepare
import e3_guard as guard
import e3_protocol as protocol
import e3_replay as replay
import e3_run as runner
import optgraph.bench as bench
from optgraph.contracts import encode, require, sha256

VERIFIER = "a205a691ac77e394029e62d8a9ee1f0b69e5e0e5"
ARGV = "183ad5600a028240c8e10187829fa14a5752798937305ca1334b554950766fdc"


def rebuild(roster, freeze, flight):
    identities = [
        roster["cases"][identifier]["identity"] for identifier in roster["order"]
    ]
    rebuilt = e1c.build(freeze, identities, VERIFIER)
    require(
        rebuilt["sources"]["e1c.py"] == roster["sources"]["e1c.py"]
        and dict(rebuilt, sources=roster["sources"]) == roster
        and flight["bench_input_sha256"] == e2_prepare.ROSTER,
        "D37 fixture drift",
    )
    commands = hashlib.sha256()
    for identifier in rebuilt["order"]:
        for command in rebuilt["cases"][identifier]["argv"]:
            commands.update(
                (json.dumps(command, separators=(",", ":")) + "\n").encode()
            )
    require(commands.hexdigest() == ARGV, "D37 command drift")


def exercise(data, archive, roster, manifest, lane):
    binary = data / e1c.BINARIES["hipblaslt-bench"]
    environment, digest = e1c.environment, bench.file_sha256
    pending = iter(
        (roster["cases"][identifier], ordinal)
        for identifier in roster["order"][lane :: e1c.LANES]
        for ordinal in range(10)
    )

    def inert_environment(root, identity):
        return dict(
            environment(root, identity), PT_GPU=str(lane), HIP_VISIBLE_DEVICES=str(lane)
        )

    def pin(path):
        return (
            roster["binaries"]["hipblaslt-bench"]
            if Path(path) == binary
            else digest(path)
        )

    def consume(argv, *, env, timeout, stdout, stderr):
        case, ordinal = next(pending)
        slot = f"{case['index']:03}/{ordinal}-{'ST'[ordinal % 2]}.log"
        require(
            argv == [str(binary), *case["argv"][ordinal][1:]]
            and env == inert_environment(data, case["identity"])
            and timeout == 10
            and stderr == subprocess.PIPE
            and Path(stdout.name) == data / "slots" / slot,
            "different invocation",
        )
        stdout.write((archive / "slots" / slot).read_bytes())
        return SimpleNamespace(returncode=0, stderr=b"")

    spans = []
    with (
        patch.object(e1c, "environment", inert_environment),
        patch.object(bench, "file_sha256", pin),
        patch.object(e1c, "file_sha256", pin),
        patch.object(guard, "HOLD", data / "HOLD"),
        patch.object(guard, "ready", lambda: None),
        patch.object(
            runner.geometry,
            "witness",
            return_value=(None, None, None, protocol.PREFLIGHT),
        ),
        patch.object(subprocess, "run", consume),
    ):
        code = runner.run_rows(
            roster, manifest, protocol.PREFLIGHT, data, data, lane, spans, 2**63 - 1
        )
    require(code == 0 and next(pending, None) is None, "incomplete dry run")
    return spans


def compare(data, archive, manifest, spans):
    manifest_digest = sha256(encode(manifest))
    matches = {}
    for span in spans:
        index = span["index"]
        identifier = manifest["order"][index]
        case = manifest["cases"][identifier]
        identity = e2_prepare.launch_identity(archive / f"slots/{index:03}", case)
        initial = replay.initial(
            manifest, manifest_digest, protocol.PREFLIGHT, identifier
        )
        outcome = replay.audit_row(
            data, initial, dict(case, **identity), span["record_sha256"]
        )
        require(outcome["verified"], "fixture refused")
        name = f"records/{index:03}.json"
        previous = protocol.read(archive / name)
        current = protocol.read(data / name)
        receipt = "slots/" + identifier + ".json"
        old = e1c.pinned(archive / receipt, previous["receipt_sha256"])
        new = e1c.pinned(data / receipt, current["receipt_sha256"])
        require(
            new.pop("checkpoint_sha256") == sha256(encode(new))
            and encode(new) == encode(old),
            "slot receipt drift",
        )
        require(
            current.pop("dispersion_log") == outcome["dispersion_log"],
            "dispersion drift",
        )
        current["receipt_sha256"] = previous["receipt_sha256"]
        require(encode(current) == encode(previous), "journal drift")
        matches[index] = sha256(encode(current))
    return matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "freeze", "preflight", "scratch"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    require(
        os.getenv("HIP_VISIBLE_DEVICES") == "-1"
        and os.getenv("ROCR_VISIBLE_DEVICES") == "-1",
        "mask HIP and ROCR",
    )
    roster = e1c.pinned(args.archive / "bench.json", e2_prepare.ROSTER)
    freeze = e1c.pinned(args.freeze, e1c.FREEZE)
    flight = e1c.pinned(args.preflight, protocol.PREFLIGHT)
    rebuild(roster, freeze, flight)
    matches = {}
    with TemporaryDirectory(dir=args.scratch) as workspace, patch.object(
        subprocess, "Popen", side_effect=AssertionError("no processes")
    ):
        data = Path(workspace).resolve()
        binary = data / e1c.BINARIES["hipblaslt-bench"]
        binary.parent.mkdir(parents=True)
        binary.touch(mode=0o700)
        (data / "records").mkdir()
        for lane in range(e1c.LANES):
            manifest = dict(
                roster,
                provenance=flight["devices"][lane],
                library_manifest_sha256=flight["library_manifest_sha256"],
            )
            spans = exercise(data, args.archive / "run", roster, manifest, lane)
            matches.update(compare(data, args.archive / "run", manifest, spans))
    require(sorted(matches) == list(range(e1c.COUNT)), "missing row")
    print(
        json.dumps(
            dict(
                verifier=VERIFIER,
                rows=len(matches),
                slots=len(matches) * 10,
                argv_sha256=ARGV,
                matched_records_sha256=sha256(
                    encode([matches[index] for index in sorted(matches)])
                ),
            ),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    os.umask(0o077)
    main()
