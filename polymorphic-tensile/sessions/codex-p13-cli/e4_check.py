#!/usr/bin/env python3
"""Usage: imported by e4_run.py. Reconcile the literal stock run against its observed pipes."""

import e4_protocol as spec
from optgraph.__main__ import load_report
from optgraph.bench import file_sha256, parse_timing
from optgraph.contracts import SchemaError, decode, encode, require, sha256
from optgraph.overlay import cache_bytes, context_digest, overlay_rows
from optgraph.verify import measure, result


def delivery(directory, decision, emitted, winners):
    expected = int(decision == "win")
    require(
        len(winners) == expected and emitted == winners, "lost or extra emitted record"
    )
    cache = directory / "cache.csv"
    require(cache.exists() == bool(expected), "lost or extra disk cache")
    if expected:
        require(cache.read_bytes() == cache_bytes(winners), "wrong disk row")


def failed_delivery(stdout, disk):
    """Retain what the CLI claimed even when the claim cannot be accepted as verified."""
    try:
        document = decode(stdout)
        reported = len(document["emitted"])
        decisions = [row["decision"] for row in document["verification"]]
    except (KeyError, ValueError, TypeError):
        reported, decisions = None, None
    return dict(
        reported_emissions=reported,
        reported_decisions=decisions,
        controls=dict.fromkeys(spec.CONTROLS, "missing") if reported or disk else {},
    )


def receipt(directory, row, call, initial):
    identifier = row["edit"]["id"]
    state = spec.read(directory / "receipts" / (identifier + ".json"))
    checksum = state.pop("checkpoint_sha256")
    binding = dict(
        record=initial,
        commands=row["argv"][:2],
        kernel_name=row["kernel_name"],
        solution_name=row["solution_name"],
        stages=None,
        retain_stdout=False,
    )
    require(
        checksum == sha256(encode(state))
        and state["schema"] == "optgraph.checkpoint/1"
        and state["binding_sha256"] == sha256(encode(binding))
        and state["pending"] is None,
        "unbound or pending bench receipt",
    )
    logs = directory / "logs"
    count = state["attempted"]
    samples = state["samples"]
    failed = state["failure"] is not None
    require(
        0 < count <= 10
        and count == len(samples) + int(failed)
        and len(list(logs.iterdir())) == 3 + 2 * count,
        "wrong pipe or slot count",
    )
    for slot, command in enumerate(row["argv"][:count]):
        raw = (logs / f"{slot}.log").read_bytes()
        actual = spec.read(logs / f"{slot}.json")
        expected = [call["environment"]["E4_BENCH"], *command[1:]]
        require(
            actual["argv"] == expected
            and actual["environment"] == call["environment"]
            and actual["sha256"] == sha256(raw),
            "unexpected bench command or log",
        )
        if actual["code"] != 0:
            require(
                slot == len(samples)
                and failed
                and state["failure"] == "bench call failed",
                "unexplained bench exit",
            )
            continue
        try:
            parsed = parse_timing(
                raw.decode(),
                command,
                row["kernel_name"],
                row["solution_uid"],
                solution_name=row["solution_name"],
                stage_digests=row["stage_digests"]["ST"[slot % 2]],
            )
        except (ValueError, KeyError, OverflowError) as error:
            detail = (
                str(error) if isinstance(error, SchemaError) else "bench call failed"
            )
            require(
                slot == len(samples) and failed and state["failure"] == detail,
                "unexplained parse failure",
            )
        else:
            require(
                slot < len(samples) and parsed == samples[slot], "changed bench sample"
            )
    record = dict(initial, argv=row["argv"][:count])
    if failed:
        return dict(record, detail=state["failure"], completed_us=samples)
    require(count == 10, "short successful verification")
    pairs = [
        dict(S=base, T=edited)
        for base, edited in zip(samples[::2], samples[1::2], strict=True)
    ]
    return measure(record, pairs)


def verification(directory, row, call, code, bench, preflight):
    logs = directory / "logs"
    rank = spec.read(logs / "rank.json")
    identifier = row["edit"]["id"]
    if rank["ranking"][:1] != [identifier]:
        require(
            not (directory / "receipts").exists()
            and not (directory / "cache.csv").exists()
            and not (directory / "report.json").exists()
            and len(list(logs.iterdir())) == 3
            and code != 0,
            "different edit attempted",
        )
        return None
    pins = preflight["ranks"][str(row["index"])]
    require(
        file_sha256(logs / "rank.json") == pins["rank"]
        and file_sha256(logs / "plan.json") == pins["plan"]
        and file_sha256(logs / "scores.json") == pins["scores"]
        and identifier == pins["first"],
        "live plan, scores or rank drift",
    )
    report = load_report(directory / "report.json")
    require(
        (directory / "run.out").read_bytes() == encode(report)
        and code in (0, 3, 4)
        and report["exit_code"] == code,
        "wrong CLI result",
    )
    binary = preflight["installation"]["host"]["bench"]
    manifest = sha256(encode(bench))
    device = bench["provenance"]
    inputs = dict(
        rank["inputs"],
        bench=manifest,
        manifest=manifest,
        bench_binary=binary,
        library_manifest=bench["library_manifest_sha256"],
        device=sha256(encode(device)),
    )
    expected = dict(
        rank,
        inputs=inputs,
        verifier="bench",
        limit=1,
        noise_floor_pct=1.0,
        lane=dict(index=0, count=1),
    )
    require(
        context_digest(report) == context_digest(expected) and report["previews"] == [],
        "wrong verify context",
    )
    initial = dict(
        result(row["edit"], "bench", device, 1.0),
        **bench["cases"][identifier],
        binary_sha256=binary,
        library_manifest_sha256=inputs["library_manifest"],
        manifest_sha256=manifest,
        context_sha256=context_digest(report),
    )
    record = receipt(directory, row, call, initial)
    require(report["verification"] == [record], "decision or receipt drift")
    decision = record["decision"]
    require(
        code == {"error": 4, "win": 0, "loss": 3, "unresolved": 3}[decision],
        "wrong verification exit",
    )
    winners = overlay_rows(report)
    delivery(directory, decision, report["emitted"], winners)
    return record, winners
