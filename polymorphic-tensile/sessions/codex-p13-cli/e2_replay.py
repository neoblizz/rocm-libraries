#!/usr/bin/env python3
"""Usage: python3 -B e2_replay.py EVIDENCE FREEZE_SHA256 OUTPUT (offline, using frozen bundle)."""

import argparse
import datetime
from pathlib import Path
from statistics import median, stdev

import e1c
import e2_protocol as protocol
from optgraph.__main__ import load_report
from optgraph.bench import file_sha256, parse_timing
from optgraph.contracts import encode, require, sha256
from optgraph.overlay import cache_bytes, context_digest, overlay_rows
from optgraph.verify import result


def digest_tree(directory):
    return sha256(
        encode(
            {
                str(path.relative_to(directory)): file_sha256(path)
                for path in directory.rglob("*")
                if path.is_file()
            }
        )
    )


def checked_call(directory, name, call, code=0):
    start = protocol.read(directory / (name + ".start"))
    end = protocol.read(directory / (name + ".end"))
    started = datetime.datetime.fromisoformat(start.pop("time"))
    require(
        start == call
        and end["code"] == code
        and started <= datetime.datetime.fromisoformat(end["time"]),
        "wrong invocation: " + name,
    )
    output = (directory / (name + ".out")).read_bytes()
    require(
        sha256(output) == end["stdout"]
        and file_sha256(directory / (name + ".err")) == end["stderr"],
        "changed call logs",
    )
    return output


def verification(directory, inputs, frozen, pins, row, calls):
    expected = protocol.bench_manifest(
        row, pins["inputs"]["plan.json"], frozen["library_sha256"]
    )
    bench = e1c.pinned(directory / "bench.json", pins["bench_manifest_sha256"])
    require(bench == expected, "different bench key or provenance")
    ranked = protocol.read(inputs / "rank.json")
    verified = load_report(directory / "verify.json")
    emitted = load_report(directory / "emit.json")
    code = verified["exit_code"]
    require(code in (0, 3, 4), "no product decision")
    for name, report in (("verify", verified), ("emit", emitted)):
        require(
            checked_call(directory, name, calls[name], code) == encode(report),
            "different CLI stdout",
        )
    require(
        all(
            verified[name] == value
            for name, value in ranked.items()
            if name not in ("inputs", "verification", "exit_code")
        ),
        "rank changed",
    )
    identifier = row["edit_id"]
    (record,) = verified["verification"]
    device = bench["provenance"]
    manifest = sha256(encode(bench))
    binary = frozen["libraries"]["artifacts"]["patched"]["hipblaslt-bench"]
    require(
        verified["inputs"]
        == dict(
            ranked["inputs"],
            bench=manifest,
            manifest=manifest,
            bench_binary=binary,
            library_manifest=frozen["library_sha256"],
            device=sha256(encode(device)),
        )
        and verified["lane"] == dict(index=0, count=1)
        and verified["limit"] == 1
        and verified["noise_floor_pct"] == 1.0
        and verified["verifier"] == "bench"
        and record["edit_id"] == identifier == ranked["ranking"][0]
        and all(
            record[name] == value for name, value in bench["cases"][identifier].items()
        ),
        "different verification inputs",
    )
    winners = overlay_rows(verified)
    require(emitted == dict(verified, emitted=winners), "emission changed verification")
    receipt = protocol.read(directory / "receipts" / (identifier + ".json"))
    checksum = receipt.pop("checkpoint_sha256")
    require(checksum == sha256(encode(receipt)), "bad receipt checksum")
    initial = dict(
        result({"id": identifier}, "bench", device, 1.0),
        **bench["cases"][identifier],
        binary_sha256=binary,
        library_manifest_sha256=frozen["library_sha256"],
        manifest_sha256=manifest,
        context_sha256=context_digest(verified),
    )
    binding = dict(
        record=initial,
        commands=row["argv"][:2],
        kernel_name=initial["kernel_name"],
        solution_name=initial["solution_name"],
        stages=None,
        retain_stdout=False,
    )
    require(
        receipt["binding_sha256"] == sha256(encode(binding))
        and receipt["pending"] is None,
        "wrong receipt binding or pending slot",
    )
    logs = directory / "logs"
    attempts = receipt["attempted"]
    require(
        record["argv"] == row["argv"][:attempts] and 0 < attempts <= 10,
        "different bench commands",
    )
    if code == 4:
        require(
            record["decision"] == "error" and receipt["failure"] and not winners,
            "unbound error",
        )
    else:
        require(
            attempts == 10
            and receipt["failure"] is None
            and len(receipt["samples"]) == 10
            and receipt["samples"]
            == [pair[arm] for pair in record["pairs_us"] for arm in "ST"],
            "incomplete bench pair",
        )
        require(len(list(logs.iterdir())) == 20, "unexpected log count")
    verify = calls["verify"]
    executable = verify["argv"][verify["argv"].index("--bench") + 1]
    for slot, sample in enumerate(receipt["samples"]):
        command = row["argv"][slot]
        raw = (logs / f"{slot}.log").read_bytes()
        actual = protocol.read(logs / f"{slot}.json")
        require(
            actual
            == dict(
                code=0,
                argv=[executable, *command[1:]],
                environment=verify["environment"],
                sha256=sha256(raw),
            ),
            "changed slot or environment",
        )
        parsed = parse_timing(
            raw.decode(),
            command,
            initial["kernel_name"],
            initial["solution_uid"],
            solution_name=initial["solution_name"],
            stage_digests=[stage["symbol"] for stage in row["stages"]["ST"[slot % 2]]],
        )
        require(parsed == sample, "slot time mismatch")
    require(
        (code == 0) == (len(winners) == 1) == (record["decision"] == "win"),
        "wrong delivery decision",
    )
    caches = {}
    if winners:
        caches = {"cache.csv": cache_bytes(winners), **protocol.controls(winners[0])}
    require(
        caches == {path.name: path.read_bytes() for path in directory.glob("*.csv")},
        "cache or controls changed",
    )
    return record


def check_consumer(directory, row, mode, call, frozen):
    output = checked_call(directory, mode, call)
    trace = protocol.parse_launch(output.decode(), row, mode)
    receipt = protocol.read(directory / (mode + ".trace"))
    mapped = receipt.pop("mapped_sha256")
    require(
        receipt == trace and mapped.pop(trace["image"]) == row["installed"]["image"],
        "different module",
    )
    libraries = (
        frozen["original"]
        if mode == "original"
        else frozen["libraries"]["artifacts"]["patched"]
    )
    require(sorted(mapped) == trace["loaded"], "different loaded files")
    for name in protocol.LIBRARIES:
        (digest,) = [
            value for path, value in mapped.items() if Path(path).name.startswith(name)
        ]
        require(digest == libraries[name], "different library digest")
    return trace


def replay_lane(evidence, frozen, pins):
    lane = str(pins["lane"])
    directory = evidence / "device" / lane
    inputs = evidence / "inputs" / lane
    for name, digest in pins["inputs"].items():
        require(file_sha256(inputs / name) == digest, "changed plan")
    row = protocol.read(inputs / "row.json")
    home = Path(protocol.read(directory / "verify.start")["environment"]["HOME"])
    calls = protocol.schedule(row, home)
    require(
        sha256(encode(protocol.schedule(row))) == pins["calls_sha256"],
        "different schedule",
    )
    record = verification(directory, inputs, frozen, pins, row, calls)
    delivered = record["decision"] == "win"
    report = dict(
        index=row["index"],
        lane=row["lane"],
        delivered=delivered,
        decision=record["decision"],
        reason=record.get("detail"),
        evidence_sha256=digest_tree(directory),
        verify_sha256=sha256(encode(record)),
        checks={},
        timing=None,
    )
    if not delivered:
        require(
            {path.stem for path in directory.glob("*.start")} == {"verify", "emit"},
            "undelivered consumer",
        )
        return report
    traces = {}
    for mode in [*protocol.CONTROLS, *protocol.TIMES]:
        try:
            traces[mode] = check_consumer(directory, row, mode, calls[mode], frozen)
            if mode != "original" and "original" in traces:
                require(
                    traces[mode]["versions"] == traces["original"]["versions"],
                    "runtime changed",
                )
            if mode == "patched" and "original" in traces:
                require(
                    dict(traces[mode], loaded=[])
                    == dict(traces["original"], loaded=[]),
                    "bare paths differ",
                )
        except (ValueError, KeyError, TypeError, OSError) as error:
            report["checks"][mode] = str(error)
        else:
            report["checks"][mode] = "pass"
    if all(report["checks"][mode] == "pass" for mode in protocol.TIMES):
        values = [traces[mode]["us"] for mode in protocol.TIMES]
        observed = median(values)
        report["timing"] = dict(
            median_us=observed,
            sd_us=stdev(values),
            ratio_to_e1c_s=observed / row["decision"]["s_median_us"],
            ratio_to_e1c_t=observed / row["decision"]["t_median_us"],
        )
    return report


def verdict(rows):
    require([row["index"] for row in rows] == protocol.INDICES, "wrong roster")
    delivered = [row for row in rows if row["delivered"]]
    passed = sum(
        all(row["checks"].get(mode) == "pass" for mode in protocol.CONTROLS)
        for row in delivered
    )
    return dict(
        delivered=len(delivered),
        passed=passed,
        verdict="PASS" if passed == len(delivered) >= 6 else "FAIL",
    )


def replay(evidence, digest):
    frozen = e1c.pinned(evidence / "e2-freeze.json", digest)
    for name, expected in frozen["sources"].items():
        require(file_sha256(evidence / "bundle" / name) == expected, "different source")
    device = evidence / "device"
    before = protocol.read(device / "before.json")
    require(
        before == protocol.read(device / "after.json")
        and before["freeze_sha256"] == digest
        and sha256(encode(before["library_manifest"])) == protocol.INVENTORY,
        "different pre/postflight",
    )
    require(
        protocol.read(device / "stop.json")["codes"]
        == {str(lane): 0 for lane in range(8)},
        "incomplete workers",
    )
    for name in ("before", "after"):
        metadata = protocol.read(device / (name + ".meta"))
        require(
            metadata["power_cap_w"] == [750] * 8
            and metadata["skus"] == [item["gpu_sku"] for item in before["devices"]]
            and metadata["clocks"],
            "bad device metadata",
        )
    for lane in range(8):
        row = protocol.read(evidence / f"inputs/{lane}/row.json")
        require(
            row["decision"]["provenance"] == before["devices"][lane]
            and row["pci"] == before["pci"][lane],
            "device changed",
        )
    rows = [replay_lane(evidence, frozen, pins) for pins in frozen["rows"]]
    return dict(
        schema="e2.result/1",
        freeze_sha256=digest,
        evidence_sha256=digest_tree(device),
        rows=rows,
        **verdict(rows),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("digest")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    report = replay(args.evidence, args.digest)
    protocol.write(args.out, report)
    for row in report["rows"]:
        print(
            row["lane"],
            row["index"],
            row["decision"],
            sum(value == "pass" for value in row["checks"].values()),
        )
    print(verdict(report["rows"]), file_sha256(args.out))


if __name__ == "__main__":
    main()
