# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Replay measurements and copy each winner's full cache key from hipBLASLt."""

from tensilelite.Kintsugi.parameters import tunable_parameters
from tensilelite.SolutionIdGen import decode_solution_uid

from . import decision
from .queue import queued_edits
from .schema import (
    SchemaError,
    atomic_write,
    document,
    encode,
    fields,
    finite,
    is_hex,
    require,
    sha256,
)

IDENTITY = ["solution_index", "kernel_name", "solution_name", "required_workspace"]
METRICS = (
    "baseline_median_us",
    "edited_median_us",
    "noise_floor_pct",
    "dispersion_log",
    "bitwise_ok",
)


def _cell(name, value):
    if name == "bitwise_ok":
        require(value is None or value is True, "a bitwise failure cannot be exported")
        return "null" if value is None else "1"
    return "" if value is None else str(value)


def row_checksum(row):
    """Match TuningCacheStore's FNV-1a-64 over sorted, NUL-terminated name/value pairs."""
    checksum = 0xCBF29CE484222325
    for name in sorted(row.keys() - {"overlay_checksum"}):
        for byte in f"{name}\0{_cell(name, row[name])}\0".encode("utf-8"):
            checksum = ((checksum ^ byte) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return f"{checksum:016x}"


def _valid_cell(value):
    return (
        isinstance(value, str)
        and value == value.strip()
        and not any(char in value for char in ",\0\r\n")
    )


def _probe(incumbent):
    """hipBLASLt owns the key. Retain every key column in order, not the probe's search settings."""
    fields(incumbent, "columns values solution_uid solution_index solution_name kernel_names")
    columns, values = incumbent["columns"], incumbent["values"]
    require(
        isinstance(columns, list)
        and isinstance(values, list)
        and len(columns) == len(values)
        and all(name and _valid_cell(name) for name in columns)
        and len(set(columns)) == len(columns)
        and all(_valid_cell(value) for value in values),
        "invalid incumbent cache row",
    )
    row = dict(zip(columns, values))
    fields(row, "solution_index git_version")
    stop = columns.index("solution_index")
    require(
        columns[:2] == ["schema_version", "git_version"] and row["git_version"],
        "missing build stamp",
    )
    require(columns[stop : stop + len(IDENTITY)] == IDENTITY, "invalid incumbent identity columns")
    require(row["schema_version"] in ("1", "2"), "unsupported incumbent cache schema")
    require(row["required_workspace"].isdecimal(), "invalid incumbent workspace")
    key = {name: row[name] for name in columns[2:stop]}
    return row, key


def _check_commands(commands, edit, index):
    """Both timed calls must name the probe's index; only the edited one may override it."""
    fields(commands, "probe baseline edited")
    for name in ("probe", "baseline", "edited"):
        argv = commands[name]
        require(
            isinstance(argv, list) and argv and all(isinstance(arg, str) for arg in argv),
            f"invalid {name} command",
        )

    def option(argv, flag):
        if flag not in argv:
            return None
        position = argv.index(flag)
        require(argv.count(flag) == 1 and position + 1 < len(argv), f"ambiguous {flag}")
        return argv[position + 1]

    for name in ("baseline", "edited"):
        argv = commands[name]
        require(option(argv, "--solution_index") == str(index), "command solution index mismatch")
        for parameter in tunable_parameters().values():
            value = option(argv, parameter.bench_option)
            if name == "edited" and parameter.name == edit["param"]:
                require(value == str(edit["to"]), "command override mismatch")
            else:
                require(value in (None, "0"), "unexpected command override")


def _check_binding(record, edit, report):
    fields(record, "incumbent commands device")
    incumbent = record["incumbent"]
    row, key = _probe(incumbent)
    require(incumbent["solution_uid"] == edit["solution_id"], "incumbent UID mismatch")
    index = incumbent["solution_index"]
    _check_commands(record["commands"], edit, index)
    require(
        type(index) is int and index >= 0 and str(index) == row["solution_index"],
        "installed index mismatch",
    )
    kernels = incumbent["kernel_names"]
    require(
        isinstance(kernels, list) and kernels and kernels[0] == row["kernel_name"] and kernels[0],
        "installed kernel mismatch",
    )
    require(
        not row["solution_name"] or row["solution_name"] == incumbent["solution_name"],
        "installed solution mismatch",
    )

    environment = report["environment"]
    fields(environment, "bench_sha256 hipblaslt_build gcn_arch_name compute_units devices")
    require(is_hex(environment["bench_sha256"]), "invalid benchmark digest")
    require(environment["hipblaslt_build"] == row["git_version"], "hipBLASLt build mismatch")
    devices = environment["devices"]
    fields(record["device"], "id name")
    require(
        isinstance(devices, list) and record["device"] in devices, "measurement device mismatch"
    )
    fields(key, "gcnArchName CUs m n k batch_count")
    require(
        key["gcnArchName"] == environment["gcn_arch_name"]
        and key["gcnArchName"].split(":")[0] == report["arch"],
        "device architecture mismatch",
    )
    units = environment["compute_units"]
    require(
        type(units) is int and units > 0 and key["CUs"] == str(units), "device CU count mismatch"
    )
    if "AutoGSU" in edit["derived_changes"]:
        require(units == report["compute_units"], "automatic split CU count mismatch")
    for name, size in edit["problem"].items():
        column = "batch_count" if name == "batch" else name
        require(key.get(column) == str(size), f"incumbent {name} mismatch")
    return row, key


def _replay(record, edit, report):
    document(
        record, "measurement", "edit_id verifier decision detail noise_floor_pct repeats bitwise_ok"
    )
    require(record["edit_id"] == edit["id"], "measurement does not match the queue")
    require(record["verifier"] == report["verifier"], "unexpected measurement verifier")
    require(
        record["bitwise_ok"] is None or type(record["bitwise_ok"]) is bool, "invalid bitwise result"
    )
    floor = report["noise_floor_pct"]
    require(
        finite(record["noise_floor_pct"]) and record["noise_floor_pct"] == floor,
        "measurement noise floor changed",
    )
    if record["decision"] in ("error", "skipped"):
        require(
            isinstance(record["detail"], str) and record["detail"], "missing measurement detail"
        )
        return
    fields(record, "pairs_us baseline_median_us edited_median_us ln_ratio sd_log dispersion_log")
    pairs = record["pairs_us"]
    require(
        isinstance(pairs, list)
        and type(record["repeats"]) is int
        and len(pairs) == record["repeats"],
        "incomplete timing pairs",
    )
    try:
        expected = decision.decide(pairs, floor, record["bitwise_ok"])
    except ValueError as error:
        raise SchemaError(str(error)) from error
    require(
        encode({name: record.get(name) for name in expected}) == encode(expected),
        "measurement does not match the recorded timing pairs",
    )


def checked_measurements(report):
    """Replay every decision, including non-winners, before publishing any rows."""
    fields(report, "verifier noise_floor_pct")
    require(report["verifier"] in ("fixture", "bench"), "unknown measurement verifier")
    floor = report["noise_floor_pct"]
    require(finite(floor) and 0 < floor < 100, "invalid measurement noise floor")
    edits = queued_edits(report)
    records = report["measurements"]
    require(isinstance(records, list) and len(records) == len(edits), "incomplete measurements")
    for edit, record in zip(edits, records):
        _replay(record, edit, report)
        yield edit, record


def _overlay_row(edit, record, probe, key):
    """Use the loaded identity, not the logic file's local solution index or names."""
    require(record["verifier"] == "bench" and record["decision"] == "win", "not a measured win")
    try:
        uid = decode_solution_uid(record["incumbent"]["solution_uid"])
    except (TypeError, ValueError) as error:
        raise SchemaError(str(error)) from error
    require(uid > 0, "missing incumbent UID")
    parameters = tunable_parameters()
    parameter = parameters[edit["param"]]
    require(parameter.accepts(edit["to"]), "invalid runtime override")
    overrides = {item.cache_column: None for item in parameters.values()}
    overrides[parameter.cache_column] = edit["to"]
    overlay = {
        "overlay_schema": 1,
        "solution_uid": uid,
        **overrides,
        "measurement_sha256": sha256(encode(record)),
        "verifier": record["verifier"],
        **{name: record[name] for name in METRICS},
    }
    require(not key.keys() & (overlay.keys() | {"overlay_checksum", "us"}), "reserved key column")
    row = {
        "schema_version": 1,
        "git_version": probe["git_version"],
        **key,
        **{name: probe[name] for name in IDENTITY},
        "us": record["edited_median_us"],
        **overlay,
    }
    row["overlay_checksum"] = row_checksum(row)
    return row


def prepare_export(reports):
    """Keep the first win in report and queue order. Never combine independent edits."""
    winners, seen = [], set()
    failed = False
    for report in reports:
        report["exported"] = []
        for edit, record in checked_measurements(report):
            failed |= record["decision"] == "error"
            if record["verifier"] != "bench" or record["decision"] != "win":
                continue
            probe, key = _check_binding(record, edit, report)
            identity = tuple(sorted(key.items()))
            if identity not in seen:
                seen.add(identity)
                winners.append((report, _overlay_row(edit, record, probe, key)))
    if failed:
        return 4
    if not winners:
        return 3
    for report, row in winners:
        report["exported"].append(row)
    return 0


def write_overlay(path, reports):
    """Publish a new overlay only after saving the requested reports."""
    rows = [row for report in reports for row in report["exported"]]
    if rows:
        atomic_write(path, cache_bytes(rows), overwrite=False)


def cache_bytes(rows):
    """Write a header before each value line, preserving the probe column order."""
    lines = []
    for row in rows:
        require(row["verifier"] == "bench", "fixture timings cannot be exported")
        require(row["overlay_checksum"] == row_checksum(row), "changed cache row")
        cells = [_cell(name, value) for name, value in row.items()]
        require(all(_valid_cell(cell) for cell in cells), "invalid cache cell")
        lines.extend(("    " + ",".join(row), ",".join(cells)))
    return "".join(line + "\n" for line in lines).encode("utf-8")
