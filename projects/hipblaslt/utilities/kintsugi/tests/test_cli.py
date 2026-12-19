# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from .. import bench_runner
from ..cli import _report_summary, main
from ..queue import prioritize
from ..schema import decode, encode, report_digest, sha256
from ..scoring import OrigamiScorer
from .cases import DIRECTIONAL, LOGIC, candidates, edit, predictions


def run(*arguments):
    return main(list(map(str, arguments)))


def save(path, data):
    path.write_bytes(encode(data))
    return path


def queued(tmp_path, *edits):
    plan = candidates(*edits)
    report = prioritize(plan, predictions(plan))
    report["report_sha256"] = report_digest(report)
    return save(tmp_path / "queue.json", report)


@pytest.fixture
def logic(tmp_path, monkeypatch):
    path = tmp_path / "logic.yaml"
    path.write_bytes(LOGIC)
    plan = candidates(edit(0), edit(1), edit(2, legal=False))

    def plan_candidates(filename, *, compute_units, targets):
        assert filename == path
        print("planner diagnostics")
        return dict(plan, compute_units=compute_units)

    module = SimpleNamespace(plan_candidates=plan_candidates)
    monkeypatch.setitem(sys.modules, "tensilelite.Kintsugi", module)
    monkeypatch.setattr(OrigamiScorer, "predict", lambda self, plan: predictions(plan))
    return path


def test_readme_covers_command_help(capsys):
    with pytest.raises(SystemExit) as done:
        run("--help")
    assert done.value.code == 0
    text = capsys.readouterr().out
    assert "hipblaslt-kintsugi" in text
    option = re.compile(r"--[a-z][a-z0-9-]*")
    options = set()
    for command in (
        "candidates",
        "predict",
        "prioritize",
        "benchmark",
        "export",
        "graph",
        "visualize",
        "run",
    ):
        assert command in text
        with pytest.raises(SystemExit) as done:
            run(command, "--help")
        assert done.value.code == 0
        options.update(option.findall(capsys.readouterr().out))
    guide = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    tables = "\n".join(line for line in guide.splitlines() if line.startswith("|"))
    assert set(option.findall(guide)) == options
    assert set(option.findall(tables)) == options - {"--help"}


def test_stages_and_one_command_produce_the_same_bytes(tmp_path, logic, capsys):
    plan = tmp_path / "candidates.json"
    forecasts = tmp_path / "predictions.json"
    queue = tmp_path / "queue.json"
    report = tmp_path / "report.json"
    overlay = tmp_path / "never.csv"
    assert run("candidates", "--logic", logic, "--output", plan, "--json") == 0
    output = capsys.readouterr()
    assert output.out.encode() == plan.read_bytes() and "planner diagnostics" in output.err
    assert decode(plan.read_bytes())["schema"] == "kintsugi.candidates/1"
    assert run("predict", "--candidates", plan, "--output", forecasts) == 0
    assert decode(forecasts.read_bytes())["schema"] == "kintsugi.predictions/1"
    assert (
        run("prioritize", "--candidates", plan, "--predictions", forecasts, "--output", queue) == 0
    )
    assert run("benchmark", "--report", queue, "--dry-run", "--limit", 1, "--output", report) == 0
    capsys.readouterr()
    for _ in range(2):
        assert (
            run("run", "--logic", logic, "--limit", 1, "--dry-run", "--overlay", overlay, "--json")
            == 0
        )
        assert capsys.readouterr().out.encode() == report.read_bytes()
    result = decode(report.read_bytes())
    assert result["schema"] == "kintsugi.report/1" and len(result["candidates"]) == 3
    assert [row["edit_id"] for row in result["measurements"]] == result["queue"]
    assert len(result["queue"]) == 1 and result["measurements"][0]["verifier"] == "fixture"
    assert result["measurements"][0]["decision"] == "win" and result["exported"] == []
    assert run("export", "--report", report, "--overlay", overlay) == 3
    assert not overlay.exists()


@pytest.mark.parametrize("failure", [SystemExit("invalid YAML"), KeyError("missing solution")])
def test_planner_errors_include_the_cause(tmp_path, monkeypatch, capsys, failure):
    def fail(*args, **kwargs):
        raise failure

    monkeypatch.setitem(sys.modules, "tensilelite.Kintsugi", SimpleNamespace(plan_candidates=fail))
    assert run("candidates", "--logic", tmp_path / "bad.yaml", "--json") == 2
    result = decode(capsys.readouterr().out.encode())
    assert result["exit_code"] == 2 and str(failure) in result["error"]


def test_pass_device_and_targets_to_the_planner(logic, monkeypatch):
    def plan_candidates(path, *, compute_units, targets):
        assert path == logic and compute_units == 38 and targets == {DIRECTIONAL.name: 3}
        return dict(candidates(), compute_units=compute_units)

    monkeypatch.setattr(sys.modules["tensilelite.Kintsugi"], "plan_candidates", plan_candidates)
    args = [
        "candidates",
        "--logic",
        logic,
        "--compute-units",
        38,
        "--target",
        f"{DIRECTIONAL.name}=3",
    ]
    assert run(*args) == 0
    for target in ("not-a-target", "unknown=1", f"{DIRECTIONAL.name}=4"):
        assert run(*args, "--target", target) == 2
    assert run("candidates", "--logic", logic, "--target", f"{DIRECTIONAL.name}=0") == 2
    logic.write_bytes(b"different contents")
    assert run(*args) == 5


@pytest.mark.parametrize("floor", ["0", "-1", "100", "nan"])
def test_invalid_options(logic, floor):
    assert run("run", "--logic", logic, "--dry-run", "--noise-floor-pct", floor) == 2


def test_require_explicit_preview_and_distinct_outputs(tmp_path, logic):
    assert run("run", "--logic", logic, "--dry-run", "--limit", 0) == 2
    path = tmp_path / "output"
    assert run("run", "--logic", logic, "--fixture", path, "--output", path) == 2
    assert run("run", "--logic", logic, "--dry-run", "--output", path, "--overlay", path) == 2
    assert not path.exists()


def test_report_input_errors(tmp_path, capsys):
    path = tmp_path / "bad.json"
    for data, expected in ((b"{", 2), (b"{}", 5), (b'{"id": 1, "id": 2}', 5)):
        path.write_bytes(data)
        assert run("export", "--report", path, "--json") == expected
        result = decode(capsys.readouterr().out.encode())
        assert result["exit_code"] == expected and result["error"]


def test_preview_decisions_are_never_exportable(tmp_path, capsys):
    edits = [edit(index) for index in range(4)]
    queue = queued(tmp_path, *edits)
    cases = {
        row["id"]: dict(
            pairs_us=[dict(baseline=100, edited=elapsed) for _ in range(5)], bitwise_ok=ok
        )
        for row, elapsed, ok in zip(edits, [95, 120, 100, 80], [None, True, None, False])
    }
    timings = save(tmp_path / "timings.json", dict(schema="kintsugi.fixture/1", cases=cases))
    args = ["benchmark", "--report", queue, "--fixture", timings, "--json"]
    assert run(*args) == 0
    report = decode(capsys.readouterr().out.encode())
    assert {record["edit_id"]: record["decision"] for record in report["measurements"]} == {
        row["id"]: outcome for row, outcome in zip(edits, ["win", "loss", "unresolved", "loss"])
    }
    report["measurements"][0]["verifier"] = "bench"
    report["report_sha256"] = report_digest(report)
    assert run("export", "--report", save(tmp_path / "changed.json", report)) == 5
    save(timings, dict(schema="kintsugi.fixture/1", cases={}))
    capsys.readouterr()
    assert run(*args) == 0
    missing = decode(capsys.readouterr().out.encode())["measurements"]
    assert all(row["decision"] == "error" and row["detail"] for row in missing)


@pytest.mark.parametrize("flags", [[], ["--dry-run"]])
def test_custom_fixture_never_launches_or_exports(tmp_path, logic, capsys, flags):
    case = dict(pairs_us=[dict(baseline=100, edited=80)] * 2)
    fixture = save(
        tmp_path / "demo.json", dict(schema="kintsugi.fixture/1", cases={}, default=case)
    )
    overlay = tmp_path / "never.csv"
    args = ["run", "--logic", logic, "--fixture", fixture, "--overlay", overlay, "--limit", 1]
    assert run(*args, "--bench", "no-such-executable", "--json", *flags) == 0
    report = decode(capsys.readouterr().out.encode())
    (preview,) = report["measurements"]
    assert preview["verifier"] == "fixture" and preview["decision"] == "win"
    assert preview["pairs_us"] == case["pairs_us"]
    assert report["environment"] is None and not report["exported"] and not overlay.exists()


def test_completed_benchmark_reports_individual_failures(tmp_path, monkeypatch, capsys):
    assert run("benchmark", "--report", queued(tmp_path), "--dry-run") == 0
    item = edit()
    queue = queued(tmp_path, item)

    def fail(args, edits, *, plan):
        assert edits == [item]
        assert plan == candidates(item)
        return [
            dict(
                schema="kintsugi.measurement/1",
                edit_id=item["id"],
                verifier="bench",
                decision="error",
                detail="probe failed to open its cache",
                noise_floor_pct=1.0,
                max_spread_pct=5.0,
                timing_status=dict(converged=0, stable=0, noisy=0),
                repeats=5,
                relaunches=0,
                bitwise_ok=None,
            )
        ], None

    monkeypatch.setattr(bench_runner, "run", fail)
    report = tmp_path / "measured.json"
    assert run("benchmark", "--report", queue, "--output", report) == 0
    output = capsys.readouterr()
    assert "0 wins, 0 losses, 0 unresolved, 0 skipped, 1 error" in output.out
    assert "probe failed to open its cache" in output.err
    assert decode(report.read_bytes())["exit_code"] == 0
    overlay = tmp_path / "empty.csv"
    assert run("export", "--report", report, "--overlay", overlay) == 3
    assert not overlay.exists()


def test_summary_distinguishes_unstable_timings_from_close_results():
    plan = candidates(*(edit(index) for index in range(4)))
    report = prioritize(plan, predictions(plan))
    report["measurements"] = [
        dict(decision="unresolved", detail=None),
        dict(decision="unresolved", detail="Timing did not converge", relaunches=1),
        dict(decision="unresolved", detail="Baseline spread exceeded the limit"),
        dict(decision="skipped", detail="Override unsupported"),
    ]
    assert _report_summary(report) == (
        "4 candidates, 4 queued; measured 4: 0 wins, 0 losses, 3 unresolved (2 unstable), "
        "1 skipped, 0 errors; 0 overlay rows; 1 relaunch"
    )
    for record in report["measurements"][:3]:
        record["detail"] = None
    assert "3 unresolved, 1 skipped" in _report_summary(report)


@pytest.mark.parametrize(
    "failure", [FileNotFoundError("missing bench"), ValueError("no usable GPU")]
)
def test_cannot_start_measurement_stage(tmp_path, monkeypatch, capsys, failure):
    def fail(args, edits, *, plan):
        raise failure

    monkeypatch.setattr(bench_runner, "run", fail)
    queue = queued(tmp_path, edit())
    assert run("benchmark", "--report", queue, "--json") == 4
    response = decode(capsys.readouterr().out.encode())
    assert response["exit_code"] == 4 and response["error"] == str(failure)


def test_missing_fixture_is_an_input_error(tmp_path):
    queue = queued(tmp_path, edit())
    assert run("benchmark", "--report", queue, "--fixture", tmp_path / "missing.json") == 2


@pytest.mark.parametrize(
    "option",
    [
        "--repeats=1",
        "--max-spread-pct=0",
        "--max-spread-pct=inf",
        "--timeout=0",
        "--max-workers=0",
        "--workspace=-1",
        "--launch-retries=-1",
        "--bench-args=--device 8",
        "--bench-args='unclosed",
    ],
)
def test_invalid_measurement_controls_are_input_errors(tmp_path, capsys, option):
    queue = queued(tmp_path, edit())
    missing = tmp_path / "not-a-benchmark"
    assert run("benchmark", "--report", queue, "--bench", missing, option, "--json") == 2
    response = decode(capsys.readouterr().out.encode())
    assert response["exit_code"] == 2 and response["error"]


def test_preview_replays_the_selected_spread_limit(tmp_path, capsys):
    queue = queued(tmp_path, edit())
    output = tmp_path / "preview.json"
    args = ["benchmark", "--report", queue, "--dry-run", "--output", output]
    assert run(*args, "--max-spread-pct", 0.1) == 0
    assert "1 unresolved (1 unstable)" in capsys.readouterr().out
    record = decode(output.read_bytes())["measurements"][0]
    assert record["max_spread_pct"] == 0.1 and record["detail"]
    assert run("export", "--report", output) == 3


@pytest.mark.parametrize("preview", [False, True])
def test_visualize_cannot_display_exports_for_an_unmeasured_queue_or_preview(tmp_path, preview):
    path = queued(tmp_path, edit())
    if preview:
        result = tmp_path / "preview.json"
        assert run("benchmark", "--report", path, "--dry-run", "--output", result) == 0
        path = result
    report = decode(path.read_bytes())
    report["exported"] = [{}]
    report["report_sha256"] = report_digest(report)
    save(path, report)
    html = tmp_path / "report.html"
    assert run("visualize", "--report", path, "--output", html) == 5
    assert not html.exists()


def test_visualize_many_and_run_with_html(tmp_path, monkeypatch, logic, capsys):
    first, second = tmp_path / "first.json", tmp_path / "second.json"
    html, data = tmp_path / "graph.html", tmp_path / "graph.json"
    seen = []

    def render_html(graphs):
        seen.append(graphs)
        return "<html></html>"

    def read_logic(path):
        assert path == logic
        return dict(
            sha256=sha256(LOGIC), compute_units=None, perf_metric=None, solutions=[{}] * 3, exact=[]
        )

    monkeypatch.setitem(
        sys.modules, "kintsugi.graph_html", SimpleNamespace(render_html=render_html)
    )
    monkeypatch.setattr("kintsugi.graph.read_logic", read_logic)
    options = ["run", "--logic", logic, "--dry-run", "--output", first]
    assert run(*options, "--html", html, "--graph-json", data) == 0
    assert html.read_text() == "<html></html>"
    graph = decode(data.read_bytes())
    assert seen == [graph] and graph["schema"] == "kintsugi.graph/1"
    assert graph["source"]["report_path"] == str(first)
    assert graph["source"]["logic"]["solutions"] == 3
    assert graph["source"]["report_sha256"] == decode(first.read_bytes())["report_sha256"]
    assert graph["summary_index"]["counts"]["edits"] == dict(illegal=1, preview=2)
    second.write_bytes(first.read_bytes())
    assert (
        run(
            "visualize", "--report", first, "--report", second, "--title", "Tests", "--output", html
        )
        == 0
    )
    assert [item["title"] for item in seen[-1]] == ["Tests", "Tests"]
    capsys.readouterr()

    def broken(path):
        raise ValueError("unreadable logic")

    monkeypatch.setattr("kintsugi.graph.read_logic", broken)
    first.unlink()
    assert run(*options, "--html", html) == 2
    assert "unreadable logic" in capsys.readouterr().err
    assert decode(first.read_bytes())["schema"] == "kintsugi.report/1"


def test_select_edits_by_row_and_parameter(tmp_path, logic, capsys):
    plan = candidates(edit(0), edit(1, before=1, after=2), edit(2, legal=False))
    saved, forecasts = tmp_path / "plan.json", tmp_path / "forecasts.json"
    save(saved, plan)
    save(forecasts, predictions(plan))
    queue = tmp_path / "queue.json"
    addition = f"1:{DIRECTIONAL.name}"
    options = ["prioritize", "--candidates", saved, "--predictions", forecasts, "--output", queue]
    assert run(*options, "--edit", addition) == 0
    report = decode(queue.read_bytes())
    assert report["selection"] == [addition] and report["queue"] == [plan["edits"][1]["id"]]
    assert [row["excluded"] for row in report["candidates"]] == ["not selected", None, "illegal"]
    assert not report["include_additions"]
    assert run("benchmark", "--report", queue, "--dry-run") == 0
    assert run(*options) == 0
    assert "selection" not in decode(queue.read_bytes())
    for request, reason in (
        (f"7:{DIRECTIONAL.name}", "no planned edit matches"),
        ("0:Unknown", "no planned edit matches"),
        (f"2:{DIRECTIONAL.name}", "cannot be measured: illegal"),
        ("first", "expects ROW:NAME"),
        (f":{DIRECTIONAL.name}", "expects ROW:NAME"),
    ):
        capsys.readouterr()
        assert run(*options, "--edit", request) == 2
        assert reason in capsys.readouterr().err
    assert run(*options, "--edit", addition, "--edit", addition) == 2
    capsys.readouterr()
    both = ["--edit", addition, "--edit", f"0:{DIRECTIONAL.name}"]
    assert run("run", "--logic", logic, "--dry-run", *both, "--limit", 1, "--json") == 0
    result = decode(capsys.readouterr().out.encode())
    assert result["selection"] == sorted(both[1::2]) and len(result["queue"]) == 1
    assert result["measurements"][0]["edit_id"] == result["queue"][0]
