# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Bind a verification to a full, versioned TuningCacheStore key, never just M/N/K."""

import re

from .bench import SCALES, TYPES, WORKSPACE, bench_argv, valid_uid
from .contracts import document, encode, fields, require, sha256
from .verify import MOCK_DEVICE, REPEATS, measure, result, validate_provenance

KEY_COLUMNS = """transA transB m n k batch_count a_type b_type c_type d_type compute_type
compute_input_type_a compute_input_type_b lda ldb ldc ldd stride_a stride_b stride_c stride_d
lde stride_e batch_mode epilogue gradient bias_type bias_stride bias_vector aux_type scaleA_format
scaleB_format scaleA scaleB scaleC scaleD scaleE scaleAlphaVec amaxD peerD swizzle_a swizzle_b
streamk_tile_scheduling sm_count_target uniform_summation_order gcnArchName CUs""".split()


def check_key(key, arch, edit):
    """Only admit keys expressible by the dense, strided E1b call profile."""
    require(
        isinstance(key, dict) and set(key) == set(KEY_COLUMNS), "expected the full tuning cache key"
    )
    for name in set(KEY_COLUMNS) - {"transA", "transB", *TYPES, "gcnArchName"}:
        require(type(key[name]) is int, "non-integer tuning cache field")
    shape = edit["problem"]
    require(key["gcnArchName"] == arch and key["CUs"] > 0, "device mismatch")
    require(
        all(key[name] == shape[name] for name in ("m", "n", "k"))
        and key["batch_count"] == shape["batch"],
        "shape mismatch",
    )
    require(key["transA"] in ("N", "T") and key["transB"] in ("N", "T"), "unsupported transpose")
    rows, cols, depth = key["m"], key["n"], key["k"]
    leading = (
        rows if key["transA"] == "N" else depth,
        depth if key["transB"] == "N" else cols,
        rows,
        rows,
    )
    strides = (
        (rows * depth, depth * cols, rows * cols, rows * cols) if shape["batch"] > 1 else (0,) * 4
    )
    for tensor, ld, stride in zip("abcd", leading, strides):
        require(
            key["ld" + tensor] == ld and key["stride_" + tensor] == stride, "unsupported layout"
        )
    require(
        all(key[name] in ("f16_r", "bf16_r", "f32_r", "f8_fnuz_r", "bf8_fnuz_r") for name in TYPES)
        and key["c_type"] == key["d_type"]
        and key["compute_type"] == "f32_r",
        "unsupported precision",
    )
    require(key["uniform_summation_order"] in (0, 1, 2), "invalid summation order")
    require(all(key[name] in (0, 1) for name in SCALES), "unsupported scale")
    require(
        (key["bias_vector"] == 1 and key["bias_type"] == 0 and key["epilogue"] == 4)
        or (key["bias_vector"] == 0 and key["epilogue"] == 1),
        "unsupported epilogue",
    )
    for name in (
        "batch_mode",
        "bias_stride",
        "gradient",
        "lde",
        "stride_e",
        "scaleA_format",
        "scaleB_format",
        "scaleE",
        "scaleAlphaVec",
        "amaxD",
        "peerD",
        "swizzle_a",
        "swizzle_b",
        "streamk_tile_scheduling",
        "sm_count_target",
    ):
        require(key[name] == 0, f"unsupported {name}")
    for name in ("kernel_name", "solution_name"):
        require(re.fullmatch(r"[A-Za-z0-9_.+ -]*", edit[name]), f"invalid {name}")
    require(edit["kernel_name"], "missing kernel name")


def checked_win(record, edit, arch):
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
    if record["decision"] == "error":
        return False
    fields(record, "pairs_us sd_log")
    device = record["provenance"]
    if record["verifier"] == "mock":
        require(device == MOCK_DEVICE and record["argv"] == [], "invalid mock record")
    else:
        require(record["verifier"] == "bench", "unsupported verifier")
        validate_provenance(device)
        fields(record, "key solution_uid")
        require(valid_uid(record["solution_uid"]), "invalid solution UID")
        check_key(record["key"], arch, edit)
        require(
            record["argv"] == bench_argv(edit, record["key"]) * REPEATS, "bench command mismatch"
        )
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


def overlay_rows(report):
    """First verified win per full key. Never compose two independently measured edits."""
    edits = {candidate["edit"]["id"]: candidate["edit"] for candidate in report["candidates"]}
    rows, served = [], set()
    records = report["verification"]
    lane = report.get("lane", dict(index=0, count=1))
    fields(lane, "index count")
    index, count = lane["index"], lane["count"]
    require(type(index) is int and type(count) is int and 0 <= index < count, "invalid lane")
    queue = report["ranking"][index::count]
    require(
        isinstance(records, list) and len(records) <= len(queue),
        "invalid verification list",
    )
    for identifier, record in zip(queue, records):
        edit = edits[identifier]
        if not checked_win(record, edit, report["arch"]):
            continue
        shape = edit["problem"]
        if record["verifier"] == "bench":
            key = {name: record["key"][name] for name in KEY_COLUMNS}
            identity = tuple(key.values())
            if identity in served:
                continue
            served.add(identity)
        else:
            key = dict(m=shape["m"], n=shape["n"], k=shape["k"], batch_count=shape["batch"])
        rows.append(
            {
                "schema_version": 1,
                "git_version": record["provenance"]["git_sha"],
                **key,
                "solution_index": edit["solution_index"],
                "kernel_name": edit["kernel_name"],
                "solution_name": edit["solution_name"],
                "required_workspace": WORKSPACE,
                "us": record["t_median_us"],
                "overlay_schema": 1,
                "gsu": edit["to"] if edit["param"] == "GlobalSplitU" else None,
                "wgm": edit["to"] if edit["param"] == "WorkGroupMapping" else None,
                "verify_sha256": sha256(encode(record)),
                "verifier": record["verifier"],
                **{
                    name: record[name]
                    for name in ("s_median_us", "t_median_us", "noise_floor_pct", "bitwise_ok")
                },
                **record["provenance"],
            }
        )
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
        "bitwise_ok",
        "git_sha",
        "gpu_sku",
        "pci_device",
        "pci_revision",
        "power_cap_w",
        "vbios",
        "rocm_version",
    ]
    lines = []
    for row in rows:
        require(set(row) == set(columns), "incomplete cache row")
        require(row["verifier"] == "bench", "mock results cannot be deployed")
        cells = ["" if row[name] is None else str(row[name]) for name in columns]
        cells[columns.index("bitwise_ok")] = {None: "null", True: "1", False: "0"}[
            row["bitwise_ok"]
        ]
        require(not any(re.search(r"[,\r\n]", cell) for cell in cells), "invalid cache cell")
        lines.extend(("    " + ",".join(columns), ",".join(cells)))
    return "".join(line + "\n" for line in lines).encode("utf-8")
