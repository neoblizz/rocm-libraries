# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Bind a verification to a full, versioned TuningCacheStore key, never just M/N/K."""

import re

from .bench import KEY_COLUMNS, WORKSPACE, bench_argv, check_case
from .contracts import document, encode, fields, finite, is_hex, require, sha256
from .verify import REPEATS, measure, result, validate_provenance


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
    fields(inputs, "bench bench_binary manifest library_manifest")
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
    check_case(record, report["arch"], edit)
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


def overlay_rows(report):
    """First verified win per full key. Never compose two independently measured edits."""
    fields(report, "previews proof_sha256 noise_floor_pct")
    floor = report["noise_floor_pct"]
    require(finite(floor) and 0 < floor < 100, "invalid delivery noise floor")
    fields(report["inputs"], "logic edits scores plan")
    require(all(is_hex(value) for value in report["inputs"].values()), "invalid input digest")
    require(report["inputs"]["logic"] == report["source"]["logic_sha256"], "source mismatch")
    context = context_digest(report)
    require(report["proof_sha256"] == proof_digest(report, context), "verification proof changed")
    edits = {candidate["edit"]["id"]: candidate["edit"] for candidate in report["candidates"]}
    rows, served = [], set()
    records = report["verification"]
    lane = report.get("lane", dict(index=0, count=1))
    fields(lane, "index count")
    index, count = lane["index"], lane["count"]
    require(type(index) is int and type(count) is int and 0 <= index < count, "invalid lane")
    limit = report.get("limit")
    require(limit is None or (type(limit) is int and limit > 0), "invalid limit")
    queue = report["ranking"][:limit][index::count]
    previews = report["previews"]
    require(
        isinstance(records, list)
        and isinstance(previews, list)
        and not (records and previews)
        and len(records or previews) == len(queue),
        "invalid verification list",
    )
    for identifier, preview in zip(queue, previews):
        document(preview, "verify", "verifier edit_id decision")
        require(
            preview["verifier"] == "mock" and preview["edit_id"] == identifier, "invalid preview"
        )
    for identifier, record in zip(queue, records):
        edit = edits[identifier]
        if not checked_win(record, edit, report, context):
            continue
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
