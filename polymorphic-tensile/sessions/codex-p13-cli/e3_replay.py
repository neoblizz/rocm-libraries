#!/usr/bin/env python3
"""Usage: python3 -B e3_replay.py DIR SHA256 PRIVATE_REPORT (offline, never launches a process)."""

import argparse
import os
import sys
from pathlib import Path

import e1c
import e3_geometry as geometry
import e3_guard as guard
import e3_protocol as protocol
from optgraph.bench import file_sha256, parse_timing
from optgraph.contracts import SchemaError, encode, require, sha256
from optgraph.verify import REPEATS, measure, result

EVIDENCE_ERRORS = (
    OSError,
    ValueError,
    IndexError,
    KeyError,
    TypeError,
    ArithmeticError,
    AttributeError,
)


def reason(error):
    return str(error) if isinstance(error, SchemaError) else type(error).__name__


def initial(manifest, manifest_sha256, context, identifier):
    case = manifest["cases"][identifier]
    lane = str(case["lane"])
    env = dict(
        e1c.environment(protocol.DATA, case["identity"]),
        PT_GPU=lane,
        HIP_VISIBLE_DEVICES=lane,
    )
    return dict(
        result({"id": identifier}, "bench", manifest["provenance"], 0),
        case=case["case"],
        index=case["index"],
        lane=case["lane"],
        solution_uid=case["solution_uid"],
        stage_digests=case["stage_digests"],
        verifier_git=manifest["verifier_git"],
        label_source_sha256=manifest["label_source_sha256"],
        binary_sha256=manifest["binaries"]["hipblaslt-bench"],
        manifest_sha256=manifest_sha256,
        library_manifest_sha256=manifest["library_manifest_sha256"],
        context_sha256=context,
        environment=e1c.launch_environment(protocol.DATA, env),
    )


def audit_row(run, start, case, digest):
    index, identifier = start["index"], start["edit_id"]
    record = e1c.pinned(run / f"records/{index:03}.json", digest)
    require(record["pending"] is False, "interrupted row")
    receipt = e1c.pinned(
        run / "slots" / (identifier + ".json"), record["receipt_sha256"]
    )
    checksum = receipt.pop("checkpoint_sha256")
    binding = dict(
        record=start,
        commands=case["argv"][:2],
        kernel_name="",
        solution_name="",
        stages=case["stage_digests"],
        retain_stdout=True,
    )
    require(
        checksum == sha256(encode(receipt))
        and receipt["schema"] == "optgraph.checkpoint/1"
        and receipt["binding_sha256"] == sha256(encode(binding))
        and receipt["pending"] is None,
        "bad slot receipt",
    )
    attempts, failure, slots = (
        receipt["attempted"],
        receipt["failure"],
        receipt["slots"],
    )
    require(
        type(attempts) is int
        and 1 <= attempts == len(slots) <= 2 * REPEATS
        and (failure is None or isinstance(failure, str) and failure),
        "bad slot count or failure",
    )
    expected = dict(
        start,
        argv=case["argv"][:attempts],
        slots=slots,
        pending=False,
        receipt_sha256=record["receipt_sha256"],
    )
    logs = run / f"slots/{index:03}"
    require(len(list(logs.iterdir())) == attempts, "unexpected log count")
    samples = []
    for ordinal, slot in enumerate(slots):
        arm = "ST"[ordinal % 2]
        raw = (logs / f"{ordinal}-{arm}.log").read_bytes()
        require(
            slot["slot"] == ordinal
            and slot["arm"] == arm
            and slot["sha256"] == sha256(raw),
            "wrong slot or log",
        )
        if failure and ordinal == attempts - 1:
            require(slot["us"] is None, "failed slot reported a time")
            break
        elapsed = parse_timing(
            raw.decode(),
            case["argv"][ordinal],
            case["kernel_name"],
            case["solution_uid"],
            solution_name=case["solution_name"],
            stage_digests=case["stage_digests"][arm],
        )
        require(slot["code"] == 0 and elapsed == slot["us"], "unverified slot")
        samples.append(elapsed)
    require(receipt["samples"] == samples, "wrong samples")
    if failure:
        expected.update(detail=failure, completed_us=samples)
    else:
        require(len(samples) == 2 * REPEATS, "incomplete pair")
        pairs = [
            dict(S=base, T=changed)
            for base, changed in zip(samples[::2], samples[1::2], strict=True)
        ]
        expected = measure(expected, pairs)
    require(encode(record) == encode(expected), "journal mismatch")
    if failure:
        return dict(verified=False, reason=failure, attempted=attempts)
    gated = measure(dict(start, noise_floor_pct=1.0), pairs)
    return dict(
        verified=True,
        attempted=attempts,
        sign_decision=record["decision"],
        decision=gated["decision"],
        ln_ratio=gated["ln_ratio"],
        dispersion_log=gated["dispersion_log"],
        s_median_us=gated["s_median_us"],
        t_median_us=gated["t_median_us"],
    )


def unattempted(run, index, identifier):
    paths = (
        f"records/{index:03}.json",
        f"slots/{index:03}",
        f"slots/{identifier}.json",
        f"slots/{identifier}.lock",
    )
    require(not any((run / name).exists() for name in paths), "evidence after refusal")


def audit_lane(run, digest, bench, frozen, entry, end_ns):
    lane = entry["lane"]
    folder = run / f"lane-{lane}"
    require(
        entry["log_sha256"] == file_sha256(run / f"lane-{lane}.log"),
        "changed worker log",
    )
    status = e1c.pinned(folder / "status.json", entry["status_sha256"])
    guard.interval(status, entry["start_ns"], end_ns)
    require(
        status["lane"] == lane
        and status["protocol_sha256"] == digest
        and entry["code"] == status["code"],
        "worker mismatch",
    )
    assigned = bench["order"][lane :: protocol.LANES]
    device = frozen["devices"][lane]
    witness = e1c.pinned(folder / "guard.json", status["guard_sha256"])
    previous = guard.timeline(witness, status["start_ns"], status["end_ns"])
    first_attempt = (
        witness["attempts"][0] if witness["attempts"] else witness["halt"]
    )["start_ns"]
    exclusive_ns = status["end_ns"] - first_attempt
    spans = status["spans"]
    state = status["state"]
    if state == "prebench_refusal":
        require(
            not spans and "after" not in status and status["code"] == 4,
            "not a pre-bench refusal",
        )
        if "halt" in witness:
            require(
                status["reason"] == guard.check_halt(lane, device, witness),
                "wrong safety stop reason",
            )
        else:
            try:
                guard.check_guard(lane, device, witness)
            except SchemaError as error:
                require(status["reason"] == str(error), "wrong refusal reason")
            else:
                raise SchemaError("refused a valid guard")
    else:
        guard.check_guard(lane, device, witness)
        guard.check_metadata(lane, device, status["after"])
        require(
            (state == "finished" and len(spans) == len(assigned))
            or (
                state == "stopped"
                and (
                    len(spans) < len(assigned)
                    or (
                        len(spans) == len(assigned)
                        and spans[-1]["refusal"] == guard.PRE_SLOT_HOLD
                    )
                )
            ),
            "invalid lane outcome",
        )
        for span in spans:
            previous = guard.interval(span, previous, status["end_ns"])
            require(
                span["start_ns"] < first_attempt + guard.LIMIT_NS,
                "row started after cutoff",
            )
        if state == "stopped":
            held = guard.timestamp(status["held_ns"])
            require(previous <= held <= status["end_ns"], "hold out of order")
            if status["reason"] == guard.CUTOFF:
                require(held >= first_attempt + guard.LIMIT_NS, "premature cutoff")
            previous = held
        guard.interval(status["after"]["meta"], previous, status["end_ns"])
    manifest = protocol.manifest(bench, frozen, lane)
    manifest_sha256 = sha256(encode(manifest))
    context = protocol.context(digest, status["guard_sha256"])
    rows = []
    for ordinal, identifier in enumerate(assigned):
        case = bench["cases"][identifier]
        index = case["index"]
        if ordinal >= len(spans):
            unattempted(run, index, identifier)
            require(
                not (run / f"geometry/{index:03}").exists(),
                "unexpected untimed attempt",
            )
            outcome = dict(
                verified=False,
                reason=status["reason"],
                attempted=0,
                observed_split=None,
            )
        else:
            span = spans[ordinal]
            require(index == span["index"], "different execution order")
            cutoff = span["timing_start_ns"]
            if cutoff is not None:
                require(
                    span["start_ns"] <= guard.timestamp(cutoff) <= span["end_ns"],
                    "wrong timed start",
                )
            proof = span["geometry_sha256"]
            split, refusal = geometry.inspect(
                run,
                case,
                proof,
                span["start_ns"],
                span["end_ns"] if cutoff is None else cutoff,
            )
            if (
                refusal is None
                and state == "stopped"
                and status["reason"] == guard.PRE_SLOT_HOLD
                and ordinal == len(spans) - 1
                and cutoff is None
            ):
                refusal = guard.PRE_SLOT_HOLD
            require(
                (split, refusal) == (span["observed_split"], span["refusal"]),
                "wrong geometry outcome",
            )
            if refusal is not None:
                require(
                    cutoff is None and span["record_sha256"] is None,
                    "timed after failed geometry",
                )
                unattempted(run, index, identifier)
                outcome = dict(verified=False, reason=refusal, attempted=0)
            else:
                require(cutoff is not None, "missing timed start")
                start = initial(
                    manifest,
                    manifest_sha256,
                    protocol.context(context, proof),
                    identifier,
                )
                outcome = audit_row(run, start, case, span["record_sha256"])
            outcome["observed_split"] = split
            outcome["duration_ns"] = span["end_ns"] - span["start_ns"]
        rows.append(dict(index=index, lane=lane, edit_id=identifier, **outcome))
    require(
        status["code"] == (0 if all(row["verified"] for row in rows) else 4),
        "worker exit contradicts rows",
    )
    return state, rows, exclusive_ns


def aggregate(run, digest, bench, frozen):
    start = protocol.read(run / "start.json")
    guard.after_freeze(start["time"])
    stop = protocol.read(run / "stop.json")
    workers = stop["workers"]
    start_ns = guard.timestamp(start["start_ns"])
    end_ns = guard.timestamp(stop["workers_end_ns"])
    guard.interval(stop["idle_after"], end_ns, guard.timestamp(stop["end_ns"]))
    require(
        start["protocol_sha256"] == digest == stop["protocol_sha256"]
        and start["relayed"] is True
        and stop["postflight_ok"] is True
        and [entry["lane"] for entry in workers] == list(range(protocol.LANES)),
        "unbound launch or postflight",
    )
    guard.check_admission(start["admission"], start_ns, workers[0]["start_ns"])
    previous = None
    lanes, rows = [], []
    for entry in workers:
        lane = entry["lane"]
        require(
            start_ns <= guard.timestamp(entry["start_ns"]) <= end_ns
            and (
                previous is None
                or entry["start_ns"] - previous >= guard.STAGGER * 10**9
            ),
            "missing stagger",
        )
        previous = entry["start_ns"]
        try:
            state, outcomes, exclusive_ns = audit_lane(
                run, digest, bench, frozen, entry, end_ns
            )
        except EVIDENCE_ERRORS as error:
            state, exclusive_ns = "invalid", None
            outcomes = [
                dict(
                    index=bench["cases"][identifier]["index"],
                    lane=lane,
                    edit_id=identifier,
                    verified=False,
                    invalid=True,
                    reason=reason(error),
                    attempted=None,
                )
                for identifier in bench["order"][lane :: protocol.LANES]
            ]
        rows.extend(outcomes)
        lanes.append(
            dict(
                lane=lane,
                code=entry["code"],
                state=state,
                exclusive_ns=exclusive_ns,
                refused=sum(
                    not row["verified"] and not row.get("invalid") for row in outcomes
                ),
            )
        )
    rows.sort(key=lambda row: row["index"])
    require(
        [row["index"] for row in rows] == list(range(protocol.COUNT)),
        "missing or duplicate row",
    )
    refused = sum(lane["refused"] for lane in lanes)
    invalid = sum(row.get("invalid", False) for row in rows)
    integrity = all(lane["state"] != "invalid" for lane in lanes)
    return dict(
        schema="e3.replay/1",
        claim=protocol.plans.CLAIM,
        resolver_discrepancies=[
            row["index"] for row in rows if row.get("reason") == geometry.DISCREPANCY
        ],
        protocol_sha256=digest,
        integrity_ok=integrity,
        exclusive_ns=sum(lane["exclusive_ns"] for lane in lanes) if integrity else None,
        verified=len(rows) - refused - invalid,
        invalid=invalid,
        unattempted=sum(row["attempted"] == 0 for row in rows),
        attempted_incomplete=sum(
            bool(row["attempted"]) and not row["verified"] for row in rows
        ),
        refused=refused,
        prebench_refusals=sum(lane["state"] == "prebench_refusal" for lane in lanes),
        lanes=lanes,
        rows=rows,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("digest")
    parser.add_argument("private_report", type=Path)
    args = parser.parse_args()
    bench, frozen = protocol.load(args.directory, args.digest)
    report = aggregate(args.directory / "run", args.digest, bench, frozen)
    protocol.write(args.private_report, report)
    print(
        {
            name: report[name]
            for name in ("integrity_ok", "verified", "refused", "prebench_refusals")
        }
    )
    return 0 if report["integrity_ok"] else 5


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
