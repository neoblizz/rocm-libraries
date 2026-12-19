# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The C++ cache reader consumes the same golden CSV as the Python exporter."""

import math
from pathlib import Path

import pytest

from ..cache_export import _check_binding, _overlay_row, cache_bytes, export, row_checksum
from ..queue import prioritize
from ..schema import SchemaError, decode, encode, report_digest, sha256
from .cases import DIRECTIONAL, NON_DIRECTIONAL, candidates, edit, predictions

FIXTURES = Path(__file__).parent / "fixtures"
GOLDEN = FIXTURES / "overlay_golden.csv"


def measured(parameter=DIRECTIONAL):
    """Real probe layout with a placeholder build stamp, synthetic UID, device and timings."""
    header, data = (FIXTURES / "probe.csv").read_text(encoding="utf-8").splitlines()
    columns = header.strip().split(",")
    values = data.split(",")
    probe = dict(zip(columns, values, strict=True))
    proposal = edit(17, parameter=parameter, before=4, rows=2048)
    proposal["problem"].update(n=2048, k=2048)
    plan = candidates(proposal)
    report = prioritize(plan, predictions(plan))
    device = dict(id="0", name="test device")
    incumbent = dict(
        columns=columns,
        values=values,
        solution_uid=proposal["solution_id"],
        solution_index=int(probe["solution_index"]),
        solution_name="test solution",
        kernel_names=[probe["kernel_name"]],
    )
    shape = ["-m", "2048", "-n", "2048", "-k", "2048"]
    baseline = [
        *shape,
        "--api_method",
        "cpp",
        "--algo_method",
        "index",
        "--solution_index",
        probe["solution_index"],
    ]
    record = dict(
        schema="kintsugi.measurement/1",
        edit_id=proposal["id"],
        verifier="bench",
        decision="win",
        detail=None,
        pairs_us=[dict(baseline=10.0, edited=9.0) for _ in range(5)],
        baseline_median_us=10.0,
        edited_median_us=9.0,
        ln_ratio=math.log(0.9),
        sd_log=dict(baseline=0.0, edited=0.0),
        dispersion_log=0.0,
        noise_floor_pct=1.0,
        bitwise_ok=None,
        repeats=5,
        device=device,
        incumbent=incumbent,
        commands=dict(
            probe=[*shape, "--api_method", "c"],
            baseline=baseline,
            edited=[*baseline, parameter.bench_option, str(proposal["to"])],
        ),
    )
    report.update(
        measurements=[record],
        verifier="bench",
        noise_floor_pct=1.0,
        environment=dict(
            bench_sha256="c" * 64,
            hipblaslt_build=probe["git_version"],
            gcn_arch_name=probe["gcnArchName"],
            compute_units=int(probe["CUs"]),
            devices=[device],
        ),
    )
    report["report_sha256"] = report_digest(report)
    return report


def format_row(report):
    edit = report["candidates"][0]["edit"]
    record = report["measurements"][0]
    probe, key = _check_binding(record, edit, report)
    return _overlay_row(edit, record, probe, key)


def test_golden_cache_handoff():
    report = measured()
    record = report["measurements"][0]
    row = format_row(report)
    assert row["measurement_sha256"] == sha256(encode(record))
    assert row["solution_uid"] == 849798722102
    assert row["solution_index"] == "10710" and row["required_workspace"] == "0"
    assert row["kernel_name"] == record["incumbent"]["kernel_names"][0]
    assert row["solution_name"] == ""
    assert row[DIRECTIONAL.cache_column] == DIRECTIONAL.neutral
    assert row[NON_DIRECTIONAL.cache_column] is None
    assert cache_bytes([row]) == GOLDEN.read_bytes()


def test_only_the_requested_cache_column_is_set():
    report = measured(NON_DIRECTIONAL)
    report["measurements"][0]["bitwise_ok"] = True
    row = format_row(report)
    assert row[DIRECTIONAL.cache_column] is None
    assert row[NON_DIRECTIONAL.cache_column] == NON_DIRECTIONAL.neutral
    header, values, *second = cache_bytes([row, row]).decode().splitlines()
    assert second == [header, values]
    parsed = dict(zip(header.strip().split(","), values.split(","), strict=True))
    assert parsed["bitwise_ok"] == "1" and parsed[DIRECTIONAL.cache_column] == ""


def test_preserve_an_unknown_key_column_without_copying_search_settings():
    report = measured()
    incumbent = report["measurements"][0]["incumbent"]
    incumbent["columns"].insert(3, "new_layout_field")
    incumbent["values"].insert(3, "003")
    row = format_row(report)
    assert list(row)[3] == "new_layout_field" and row["new_layout_field"] == "003"
    assert "budget_ms" not in row and "complete" not in row


@pytest.mark.parametrize(
    "invalid", [{"verifier": "fixture"}, {"decision": "loss"}, {"bitwise_ok": False}]
)
def test_refuse_unmeasured_or_failed_rows(invalid):
    report = measured()
    report["measurements"][0].update(invalid)
    with pytest.raises(SchemaError):
        format_row(report)


@pytest.mark.parametrize(
    "column,invalid",
    [
        ("git_version", "other"),
        ("gcnArchName", "gfx950"),
        ("CUs", "1"),
        ("m", "1"),
        ("solution_index", "17"),
        ("kernel_name", "other"),
        ("required_workspace", "-1"),
    ],
)
def test_reject_mismatched_probe(column, invalid):
    report = measured()
    incumbent = report["measurements"][0]["incumbent"]
    incumbent["values"][incumbent["columns"].index(column)] = invalid
    with pytest.raises(SchemaError):
        format_row(report)


def test_cache_rejects_corrupt_or_ambiguous_values():
    row = format_row(measured())
    with pytest.raises(SchemaError, match="changed cache row"):
        cache_bytes([dict(row, solution_index="0")])
    row["solution_name"] = "wrong,field"
    row["overlay_checksum"] = row_checksum(row)
    with pytest.raises(SchemaError, match="invalid cache cell"):
        cache_bytes([row])


@pytest.mark.parametrize("field", ["solution_uid", "solution_index", "kernel_names"])
def test_cannot_replay_a_different_incumbent(field):
    report = measured()
    report["measurements"][0]["incumbent"][field] = None
    with pytest.raises(SchemaError):
        format_row(report)


@pytest.mark.parametrize("command", ["baseline", "edited"])
def test_cannot_change_installed_index_or_requested_value(command):
    report = measured()
    report["measurements"][0]["commands"][command][-1] = "13"
    with pytest.raises(SchemaError, match="command"):
        format_row(report)


@pytest.mark.parametrize("outcome,code", [("error", 4), ("skipped", 3)])
def test_unmeasured_edit_cannot_export(tmp_path, outcome, code):
    report = measured()
    report["measurements"][0].update(decision=outcome, detail="unavailable on this device")
    destination = tmp_path / "empty.csv"
    assert export([report], destination) == code
    assert not report["exported"] and not destination.exists()


def test_measurement_error_prevents_partial_delivery(tmp_path):
    failed = measured(NON_DIRECTIONAL)
    failed["measurements"][0].update(decision="error", detail="timing failed")
    reports = [measured(), failed]
    destination = tmp_path / "partial.csv"
    assert export(reports, destination) == 4
    assert not any(report["exported"] for report in reports)
    assert not destination.exists()


def test_replay_and_publish_only_one_win_per_full_key(tmp_path):
    reports = [measured(), measured(NON_DIRECTIONAL)]
    destination = tmp_path / "winners.csv"
    assert export(reports, destination) == 0
    assert destination.read_bytes() == GOLDEN.read_bytes()
    assert len(reports[0]["exported"]) == 1 and not reports[1]["exported"]
    with pytest.raises(FileExistsError):
        export(reports, destination)
    again = tmp_path / "again.csv"
    assert export(decode(encode(reports)), again) == 0
    assert again.read_bytes() == destination.read_bytes()


def test_replay_does_not_trust_derived_metrics(tmp_path):
    report = measured()
    report["measurements"][0]["sd_log"]["edited"] = math.nextafter(0.0, 1.0)
    report["report_sha256"] = report_digest(report)
    destination = tmp_path / "forged.csv"
    with pytest.raises(SchemaError, match="timing pairs"):
        export([report], destination)
    assert not destination.exists()
