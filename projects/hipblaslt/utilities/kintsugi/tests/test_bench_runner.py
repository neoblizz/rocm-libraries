# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Exercise the complete bind-and-measure protocol without loading HIP."""

import argparse
import csv
import shutil
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
from tensilelite.Kintsugi.parameters import tunable_parameter, tunable_parameters

from .. import bench_runner
from ..decision import decide
from ..schema import SchemaError, decode, edit_id, encode, sha256
from . import cases

CAPTURES = Path(__file__).parent / "fixtures" / "bench"


@pytest.fixture
def bench(tmp_path, monkeypatch):
    folder = shutil.copytree(CAPTURES, tmp_path / "bench")
    device = SimpleNamespace(id="3", name=None)
    scheduler = SimpleNamespace(
        detect_devices=lambda requested: [device],
        run_tasks=lambda tasks, run, devices, **kwargs: [
            run(task, devices[0]) for task in tasks
        ],
    )
    receipt = SimpleNamespace(
        status="new", begin=lambda: None, finish=lambda record: None
    )
    store = SimpleNamespace(claim=lambda *args, **kwargs: nullcontext(receipt))
    receipts = SimpleNamespace(Receipts=lambda path: store, ReceiptError=RuntimeError)
    package = bench_runner.__package__
    monkeypatch.setattr(sys.modules[package], "scheduler", scheduler, raising=False)
    monkeypatch.setitem(sys.modules, package + ".receipts", receipts)
    return folder


def arguments(*flags):
    parser = argparse.ArgumentParser()
    bench_runner.add_arguments(parser)
    return parser.parse_args(flags)


def capture(folder, stage):
    return decode((folder / f"{stage}.json").read_bytes())


def replace(folder, stage, section, **fields):
    document = capture(folder, stage)
    document[section].update(fields)
    (folder / f"{stage}.json").write_bytes(encode(document))


def calls(folder):
    return [decode(line) for line in (folder / "calls").read_bytes().splitlines()]


def option(command, name):
    return command[command.index(name) + 1]


@pytest.fixture
def plan():
    probe = capture(CAPTURES, "probe")
    edit = cases.edit(
        parameter=cases.NON_DIRECTIONAL,
        solution_index=13,
        solution_id=probe["solution"]["uid"],
        problem=dict(m=768, n=77, k=768, batch=1),
    )
    return dict(
        cases.candidates(edit),
        compute_units=32,
        problem_type=dict(
            DataTypeA="H",
            DataTypeB="H",
            DestDataType="H",
            ComputeDataType="S",
            TransposeA=False,
            TransposeB=False,
        ),
    )


def run(bench, plan, *flags):
    args = arguments("--bench", str(bench / "fake_bench.py"), "--devices", "3", *flags)
    return bench_runner.run(args, plan["edits"], plan=plan)


def one(bench, plan, *flags):
    (record,), _ = run(bench, plan, "--repeats", "2", *flags)
    return record


def test_bind_then_alternate_installed_index(bench, plan, monkeypatch):
    monkeypatch.setenv("HIPBLASLT_TUNING_MODE", "cache")
    monkeypatch.setenv("HIPBLASLT_TUNING_OVERLAY", "1")
    (record,), environment = run(bench, plan)
    edit = plan["edits"][0]
    assert record["schema"] == "kintsugi.measurement/1"
    assert record["edit_id"] == edit["id"]
    assert record["verifier"] == "bench"
    assert record["detail"] is record["bitwise_ok"] is None
    assert record["decision"] == "loss"
    assert record["noise_floor_pct"] == 1
    assert record["repeats"] == 5
    pair = {
        stage: capture(bench, stage)["timing"]["us"] for stage in ("baseline", "edited")
    }
    assert record["pairs_us"] == [pair] * 5
    for name, value in decide([pair] * 5, 1).items():
        assert record[name] == value

    probe = capture(bench, "probe")
    with (bench / "probe.csv").open(newline="") as stream:
        _, columns, values = csv.reader(stream)
    columns[0] = columns[0].lstrip()
    assert record["incumbent"] == dict(
        columns=columns,
        values=values,
        solution_uid=edit["solution_id"],
        solution_index=26,
        solution_name=probe["solution"]["name"],
        kernel_names=probe["solution"]["kernel_names"],
    )
    assert environment == dict(
        bench_sha256=sha256((bench / "fake_bench.py").read_bytes()),
        hipblaslt_build="fixture-build",
        gcn_arch_name="gfx1201",
        compute_units=32,
        devices=[dict(id="3", name=probe["device"]["name"])],
    )
    assert record["device"] == environment["devices"][0]

    launches = calls(bench)
    assert [call["stage"] for call in launches] == ["probe"] + [
        "baseline",
        "edited",
    ] * 5
    for call in launches:
        assert call["device"] == "3"
        assert call["argv"] == record["commands"][call["stage"]]
        assert option(call["argv"], "--workspace") == "268435456"
        assert "--c_equal_d" in call["argv"]
        assert option(call["argv"], "--alpha") == "1"
        assert option(call["argv"], "--beta") == "0"
        assert option(call["argv"], "--batch_count") == "1"
    tuning = launches[0]["tuning"]
    assert not Path(tuning.pop("HIPBLASLT_TUNING_CACHE_PATH")).exists()
    assert tuning == bench_runner.PROBE_ENV
    assert all(not call["tuning"] for call in launches[1:])
    commands = record["commands"]
    assert option(commands["probe"], "--api_method") == "c"
    assert option(commands["probe"], "--requested_solution") == "1"
    assert "--solution_index" not in commands["probe"]
    baseline = commands["baseline"]
    assert option(baseline, "--api_method") == "cpp"
    assert option(baseline, "--algo_method") == "index"
    assert option(baseline, "--solution_index") == "26"
    assert edit["solution_index"] != 26
    assert option(baseline, "-i") == "48" and option(baseline, "-j") == "4"
    assert "--use_gpu_timer" in baseline
    parameter = tunable_parameter(edit["param"])
    assert commands["edited"] == baseline + [parameter.bench_option, str(edit["to"])]


@pytest.mark.parametrize(
    "parameter", tunable_parameters().values(), ids=lambda item: item.label
)
def test_apply_one_table_option_and_forward_extra_arguments(bench, plan, parameter):
    edit = plan["edits"][0]
    edit.update(
        param=parameter.name,
        to=parameter.neutral,
        direction=parameter.direction(parameter.alternative, parameter.neutral),
    )
    edit["from"] = parameter.alternative
    edit["id"] = edit_id(edit, plan["source"])
    applied = capture(bench, "baseline")["applied"]
    applied[parameter.bench_option.removeprefix("--")] = edit["to"]
    replace(
        bench, "edited", "requested", **{key: [value] for key, value in applied.items()}
    )
    replace(bench, "edited", "applied", **applied)
    for stage in ("probe", "baseline", "edited"):
        replace(bench, stage, "problem", workspace=4096)
        if stage != "probe":
            replace(bench, stage, "timing", iters=7, cold_iters=1, use_gpu_timer=0)
    timing = capture(bench, "baseline")["timing"]
    replace(bench, "edited", "timing", us=timing["us"] / 2, gflops=timing["gflops"] * 2)
    record = one(
        bench,
        plan,
        "--bench-args=--initialization 'rand_int'",
        "--iters",
        "7",
        "--cold-iters",
        "1",
        "--no-gpu-timer",
        "--workspace",
        "4096",
    )
    assert record["decision"] == "win", record["detail"]
    for call in calls(bench):
        command = call["argv"]
        assert command[-2:] == ["--initialization", "rand_int"]
        assert option(command, "--workspace") == "4096"
        assert "--use_gpu_timer" not in command
        assert (parameter.bench_option in command) == (call["stage"] == "edited")


def test_different_incumbent_skips_even_when_indices_match(bench, plan):
    edit = plan["edits"][0]
    replace(bench, "probe", "solution", uid="0uDifferent")
    record = one(bench, plan)
    assert record["decision"] == "skipped"
    assert edit["solution_id"] in record["detail"] and "0uDifferent" in record["detail"]
    assert [call["stage"] for call in calls(bench)] == ["probe"]


@pytest.mark.parametrize("units", [None, 64, 32])
def test_automatic_splits_require_plan_compute_units(bench, plan, units):
    plan["edits"][0]["derived_changes"] = {"AutoGSU": [-1, 2]}
    plan["compute_units"] = units
    record = one(bench, plan)
    if units == 32:
        assert record["decision"] == "loss"
    else:
        assert record["decision"] == "skipped"
        assert "32" in record["detail"] and str(units) in record["detail"]
        assert len(calls(bench)) == 1


@pytest.mark.parametrize(
    "before, after",
    [("F8", "f8_r"), ("B8", "bf8_r"), ("F8N", "f8_fnuz_r"), ("B8N", "bf8_fnuz_r")],
)
def test_fp8_formats_and_transposes(plan, before, after):
    problem_type = dict(
        plan["problem_type"], DataTypeA=before, DataTypeB=before, TransposeA=True
    )
    problem = bench_runner._problem(problem_type, plan["edits"][0]["problem"])
    assert problem["a_type"] == problem["b_type"] == after
    assert problem["transA"] == "T" and problem["transB"] == "N"


def test_unsupported_type_is_an_edit_error(bench, plan):
    plan["problem_type"]["DataTypeA"] = "unknown"
    record = one(bench, plan)
    assert record["decision"] == "error"
    assert "DataTypeA" in record["detail"] and "unknown" in record["detail"]
    assert not (bench / "calls").exists()


@pytest.mark.parametrize(
    "change, message",
    [
        ("missing", "did not write"),
        ("duplicate", "exactly one"),
        ("index", "solution index"),
        ("shape", "cache problem"),
        ("search", "one-candidate"),
        ("stamp", "build stamp"),
    ],
)
def test_refuse_unbound_cache_rows(bench, plan, change, message):
    path = bench / "probe.csv"
    with path.open(newline="") as stream:
        rows = list(csv.reader(stream))
    if change == "missing":
        path.unlink()
    else:
        if change == "duplicate":
            rows.append(rows[-1])
        else:
            field = dict(
                index="solution_index",
                shape="m",
                search="search_max_candidates",
                stamp="git_version",
            )[change]
            rows[-1][rows[1].index(field)] = "99"
        with path.open("w", newline="") as stream:
            csv.writer(stream).writerows(rows)
    record = one(bench, plan)
    assert record["decision"] == "error"
    assert message in record["detail"] and "diagnostic from probe" in record["detail"]
    assert len(calls(bench)) == 1


@pytest.mark.parametrize(
    "stage, section, change, message",
    [
        ("probe", "solution", dict(uid="0u0"), "UID"),
        ("probe", "problem", dict(alpha=True), "problem"),
        ("probe", "problem", dict(workspace=0), "problem"),
        ("baseline", "solution", dict(name="other"), "name"),
        ("baseline", "solution", dict(index=42), "index"),
        ("baseline", "device", dict(CUs=1), "device"),
        ("edited", "solution", dict(uid="0uOther"), "uid"),
        ("edited", "solution", dict(kernel_names=["other"]), "kernel"),
        ("edited", "solution", dict(kernel_name="other"), "kernel"),
        ("edited", "problem", dict(stride_a=12), "problem"),
        ("edited", "timing", dict(iters=2), "timing"),
        ("edited", "timing", dict(us=0), "per-call"),
        ("edited", "timing", dict(gflops=1), "throughput"),
        ("edited", "validation", dict(failures=1), "validation"),
        ("edited", "validation", dict(relaunches_match=0), "relaunches_match"),
        ("edited", "validation", dict(norm_error=None), "norm_error"),
        ("edited", "validation", dict(row_uniform="FAIL"), "row_uniform"),
    ],
)
def test_bad_result_refuses_the_entire_edit(
    bench, plan, stage, section, change, message
):
    replace(bench, stage, section, **change)
    record = one(bench, plan)
    assert record["decision"] == "error", record["detail"]
    assert (
        message in record["detail"] and f"diagnostic from {stage}" in record["detail"]
    )
    assert "pairs_us" not in record
    assert calls(bench)[-1]["stage"] == stage


@pytest.mark.parametrize("section", ["requested", "applied"])
def test_edited_launch_must_apply_its_override(bench, plan, section):
    replace(bench, "edited", section, **capture(bench, "baseline")[section])
    record = one(bench, plan)
    assert record["decision"] == "error" and section in record["detail"]


@pytest.mark.parametrize(
    "failure", ["status", "nonzero", "missing", "duplicate", "timeout"]
)
def test_bench_errors_keep_real_diagnostics(bench, plan, monkeypatch, failure):
    result = bench / "edited.json"
    flags = []
    if failure == "status":
        shutil.copyfile(bench / "rejected.json", result)
        expected = [
            "exited 0",
            "HIPBLAS_STATUS_INVALID_VALUE",
            "getAlgosFromIndex rejected",
        ]
    elif failure == "nonzero":
        monkeypatch.setenv("FAKE_NONZERO", "edited")
        expected = ["exited 23"]
    elif failure == "missing":
        result.unlink()
        expected = ["no structured"]
    elif failure == "duplicate":
        result.write_bytes(result.read_bytes() * 2)
        expected = ["Extra data"]
    else:
        monkeypatch.setenv("FAKE_TIMEOUT", "edited")
        flags = ["--timeout", "1"]
        expected = ["timed out", "waiting for launch"]
    if failure != "timeout":
        expected.append("diagnostic from edited")
    record = one(bench, plan, *flags)
    assert record["decision"] == "error"
    assert all(part in record["detail"] for part in expected), record["detail"]
    assert [call["stage"] for call in calls(bench)] == ["probe", "baseline", "edited"]


@pytest.mark.parametrize(
    "extra",
    [
        "--solution_index=4",
        "-i 2",
        "--device 2",
        "--output_json path",
        *[item.bench_option + " 1" for item in tunable_parameters().values()],
    ],
)
def test_extras_cannot_change_controlled_options(bench, plan, extra):
    with pytest.raises(SchemaError, match="--bench-args"):
        run(bench, plan, "--bench-args=" + extra)
    assert not (bench / "calls").exists()


def test_missing_bench_is_a_setup_error(bench, plan):
    (bench / "fake_bench.py").unlink()
    with pytest.raises(FileNotFoundError, match="fake_bench"):
        run(bench, plan)


@pytest.mark.parametrize(
    "flag, value",
    [
        ("--repeats", "1"),
        ("--noise-floor-pct", "0"),
        ("--cold-iters", "-1"),
        ("--iters", "0"),
        ("--timeout", "inf"),
        ("--workspace", "-1"),
        ("--max-workers", "0"),
    ],
)
def test_bad_controls_fail_before_launch(bench, plan, flag, value):
    with pytest.raises(SchemaError, match=flag):
        run(bench, plan, flag, value)
    assert not (bench / "calls").exists()


def test_refuse_an_illegal_edit_without_affecting_the_next(bench, plan):
    plan["edits"].insert(0, cases.edit(1, legal=False))
    records, environment = run(bench, plan, "--repeats", "2")
    assert [item["edit_id"] for item in records] == [
        edit["id"] for edit in plan["edits"]
    ]
    assert [item["decision"] for item in records] == ["error", "loss"]
    assert "not a legal runtime edit" in records[0]["detail"]
    assert len(calls(bench)) == 5
    assert environment["devices"] == [records[1]["device"]]


def test_columns_added_by_the_runtime_survive_without_a_python_schema(bench, plan):
    path = bench / "probe.csv"
    with path.open(newline="") as stream:
        stamp, columns, values = csv.reader(stream)
    position = columns.index("solution_index")
    columns.insert(position, "extra_device_option")
    values.insert(position, "001")
    with path.open("w", newline="") as stream:
        csv.writer(stream).writerows([stamp, columns, values])
    record = one(bench, plan)
    assert record["incumbent"]["columns"][position] == "extra_device_option"
    assert record["incumbent"]["values"] == values


def test_device_architecture_must_match_the_plan(bench, plan):
    plan["arch"] = "gfx950"
    record = one(bench, plan)
    assert record["decision"] == "skipped"
    assert "gfx950" in record["detail"] and "gfx1201" in record["detail"]
    assert len(calls(bench)) == 1


def test_fixture_is_always_a_preview(tmp_path, plan):
    path = tmp_path / "timings.json"
    pairs = [dict(baseline=10, edited=8)] * 2
    path.write_bytes(
        encode(
            dict(schema="kintsugi.fixture/1", cases={}, default=dict(pairs_us=pairs))
        )
    )
    args = arguments("--fixture", str(path))
    (record,), environment = bench_runner.run(args, plan["edits"], plan=plan)
    assert environment is None
    assert record["verifier"] == "fixture" and record["decision"] == "win"
    assert record["repeats"] == 2 and record["pairs_us"] == pairs
    assert "incumbent" not in record and "device" not in record


def test_fixture_errors_are_local_to_the_edit(tmp_path, plan):
    path = tmp_path / "timings.json"
    second = cases.edit(1)
    plan["edits"].append(second)
    case = dict(pairs_us=[dict(baseline=10, edited=8)] * 2, bitwise_ok=False)
    path.write_bytes(
        encode(dict(schema="kintsugi.fixture/1", cases={second["id"]: case}))
    )
    args = arguments("--fixture", str(path))
    records, _ = bench_runner.run(args, plan["edits"], plan=plan)
    assert [record["decision"] for record in records] == ["error", "loss"]
    assert "no fixture timings" in records[0]["detail"]
    assert records[1]["bitwise_ok"] is False
