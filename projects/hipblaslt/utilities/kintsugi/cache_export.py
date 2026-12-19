# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Bind a verification to a full, versioned TuningCacheStore key, never just M/N/K."""

import os
import re
from itertools import zip_longest
from tempfile import NamedTemporaryFile

from .bench_runner import KEY_COLUMNS, WORKSPACE, bench_argv, check_case, uid_number
from .decision import REPEATS, measure, result, validate_provenance
from .schema import document, encode, fields, finite, is_hex, require, sha256


def context_digest(report):
    """Bind receipts to the precise scored plan, input hashes and queue partition."""
    outputs = {"verification", "previews", "proof_sha256", "emitted", "exit_code"}
    return sha256(encode({key: value for key, value in report.items() if key not in outputs}))


def proof_digest(report, context):
    return sha256(encode([context, report["verification"], report["previews"]]))


def checked_win(record, edit, report, context):
    """Recheck the decision and both commands before accepting a persisted report."""
    document(
        record,
        "verify",
        "edit_id verifier provenance repeats argv bitwise_ok decision noise_floor_pct s_median_us t_median_us ln_ratio",
    )
    require(
        record["edit_id"] == edit["id"] and record["repeats"] == REPEATS,
        "wrong verification identity",
    )
    require(record["verifier"] in ("bench", "compile-bench"), "preview cannot verify an edit")
    if record["decision"] == "error":
        return False
    fields(
        record,
        "pairs_us sd_log dispersion_log binary_sha256 manifest_sha256 library_manifest_sha256 context_sha256",
    )
    require(record["verifier"] == "bench", "unsupported verifier")
    inputs = report["inputs"]
    fields(inputs, "bench bench_binary manifest library_manifest device")
    require(
        record["context_sha256"] == context
        and record["noise_floor_pct"] == report["noise_floor_pct"]
        and record["binary_sha256"] == inputs["bench_binary"]
        and record["library_manifest_sha256"] == inputs["library_manifest"]
        and record["manifest_sha256"] == inputs["manifest"],
        "verification inputs changed",
    )
    device = record["provenance"]
    validate_provenance(device)
    require(sha256(encode(device)) == inputs["device"], "different verification device")
    check_case(record, report["arch"], edit, report["source"])
    commands = bench_argv(edit, record["key"], solution_index=record["solution_index"])
    require(record["argv"] == commands * REPEATS, "bench command mismatch")
    expected = measure(
        result(edit, record["verifier"], device, record["noise_floor_pct"], record["argv"]),
        record["pairs_us"],
        record["bitwise_ok"],
    )
    require(
        all(record[name] == value for name, value in expected.items()),
        "inconsistent verification result",
    )
    return expected["decision"] == "win"


def cell(name, value):
    if name == "bitwise_ok":
        return {None: "null", True: "1", False: "0"}[value]
    return "" if value is None else str(value)


def row_checksum(row):
    """FNV-1a-64 over sorted NUL-terminated name/value pairs, as in TuningCacheStore."""
    checksum = 0xCBF29CE484222325
    for name in sorted(row.keys() - {"overlay_checksum"}):
        for byte in f"{name}\0{cell(name, row[name])}\0".encode("utf-8"):
            checksum = ((checksum ^ byte) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return f"{checksum:016x}"


def merge_reports(reports):
    """Interleave complete partitions without rewriting any verification record."""
    if len(reports) == 1:
        lane = reports[0]["lane"]
        require(lane["count"] == 1 or "proofs" in lane, "missing lane reports")
        return reports[0]
    count = len(reports)
    ordered = [None] * count
    common = context_digest(dict(reports[0], lane=None))
    for report in reports:
        lane = report["lane"]
        fields(lane, "index count")
        index = lane["index"]
        require(
            type(index) is int
            and 0 <= index < count
            and lane["count"] == count
            and ordered[index] is None,
            "duplicate or missing lane",
        )
        require(context_digest(dict(report, lane=None)) == common, "incompatible reports")
        ordered[index] = report
    proofs = [part["proof_sha256"] for part in ordered]
    merged = dict(ordered[0], lane=dict(count=count, proofs=proofs))
    for field in ("verification", "previews"):
        stripes = zip_longest(*(part[field] for part in ordered), fillvalue=...)
        merged[field] = [row for stripe in stripes for row in stripe if row is not ...]
    merged["proof_sha256"] = proof_digest(merged, context_digest(merged))
    return merged


def verified_wins(report, edits):
    """Check the original per-lane evidence, including on replay of a merged report."""
    fields(report, "previews proof_sha256 noise_floor_pct lane")
    floor = report["noise_floor_pct"]
    require(finite(floor) and 0 < floor < 100, "invalid delivery noise floor")
    fields(report["inputs"], "logic edits scores plan")
    require(all(is_hex(value) for value in report["inputs"].values()), "invalid input digest")
    require(report["inputs"]["logic"] == report["source"]["logic_sha256"], "source mismatch")
    context = context_digest(report)
    require(report["proof_sha256"] == proof_digest(report, context), "verification proof changed")
    records = report["verification"]
    previews = report["previews"]
    require(
        isinstance(records, list) and isinstance(previews, list) and not (records and previews),
        "invalid verification list",
    )
    lane = report["lane"]
    fields(lane, "count")
    count = lane["count"]
    require(type(count) is int and count > 0, "invalid lane count")
    if "proofs" in lane:
        proofs = lane["proofs"]
        require(
            lane.keys() == {"count", "proofs"}
            and isinstance(proofs, list)
            and len(proofs) == count > 1,
            "invalid lane proofs",
        )
        for index, proof in enumerate(proofs):
            part = dict(
                report,
                lane=dict(index=index, count=count),
                proof_sha256=proof,
                verification=records[index::count],
                previews=previews[index::count],
            )
            yield from verified_wins(part, edits)
        return
    index = lane.get("index")
    require(type(index) is int and 0 <= index < count, "invalid lane")
    limit = report.get("limit")
    require(limit is None or (type(limit) is int and limit > 0), "invalid limit")
    queue = report["ranking"][:limit][index::count]
    require(len(records or previews) == len(queue), "invalid verification list")
    for identifier, preview in zip(queue, previews):
        document(preview, "verify", "verifier edit_id decision")
        require(
            preview["verifier"] == "mock" and preview["edit_id"] == identifier, "invalid preview"
        )
    for identifier, record in zip(queue, records):
        if checked_win(record, edits[identifier], report, context):
            yield identifier, record


def overlay_rows(report):
    """First verified win per full key. Never compose two independently measured edits."""
    edits = {candidate["edit"]["id"]: candidate["edit"] for candidate in report["candidates"]}
    wins = dict(verified_wins(report, edits))
    rows, served = [], set()
    for identifier in report["ranking"]:
        if identifier not in wins:
            continue
        edit = edits[identifier]
        record = wins[identifier]
        key = {name: record["key"][name] for name in KEY_COLUMNS}
        identity = tuple(key.values())
        if identity in served:
            continue
        served.add(identity)
        rows.append(
            {
                "schema_version": 1,
                "git_version": record["provenance"]["git_sha"],
                **key,
                "solution_index": record["solution_index"],
                "kernel_name": record["kernel_name"],
                "solution_name": record["solution_name"],
                "required_workspace": WORKSPACE,
                "us": record["t_median_us"],
                "overlay_schema": 1,
                "solution_uid": uid_number(record["solution_uid"]),
                "gsu": edit["to"] if edit["param"] == "GlobalSplitU" else None,
                "wgm": edit["to"] if edit["param"] == "WorkGroupMapping" else None,
                "verify_sha256": sha256(encode(record)),
                "verifier": record["verifier"],
                **{
                    name: record[name]
                    for name in (
                        "s_median_us",
                        "t_median_us",
                        "noise_floor_pct",
                        "dispersion_log",
                        "bitwise_ok",
                    )
                },
                **record["provenance"],
            }
        )
        rows[-1]["overlay_checksum"] = row_checksum(rows[-1])
    return rows


def cache_bytes(rows):
    """One header per value line, as in TuningCacheStore.cpp:formatTuningRow."""
    columns = [
        "schema_version",
        "git_version",
        *KEY_COLUMNS,
        "solution_index",
        "kernel_name",
        "solution_name",
        "required_workspace",
        "us",
        "overlay_schema",
        "solution_uid",
        "gsu",
        "wgm",
        "verify_sha256",
        "verifier",
        "s_median_us",
        "t_median_us",
        "noise_floor_pct",
        "dispersion_log",
        "bitwise_ok",
        "git_sha",
        "gpu_sku",
        "pci_device",
        "pci_revision",
        "power_cap_w",
        "vbios",
        "rocm_version",
        "overlay_checksum",
    ]
    lines = []
    for row in rows:
        require(set(row) == set(columns), "incomplete cache row")
        require(row["verifier"] == "bench", "mock results cannot be deployed")
        require(row["overlay_checksum"] == row_checksum(row), "changed cache row")
        cells = [cell(name, row[name]) for name in columns]
        require(not any(re.search(r"[,\0\r\n]", value) for value in cells), "invalid cache cell")
        lines.extend(("    " + ",".join(columns), ",".join(cells)))
    return "".join(line + "\n" for line in lines).encode("utf-8")


def write_overlay(path, rows):
    """Publish one complete new file atomically, never replacing an existing cache."""
    data = cache_bytes(rows)
    with NamedTemporaryFile(dir=path.parent) as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
        os.link(output.name, path)
