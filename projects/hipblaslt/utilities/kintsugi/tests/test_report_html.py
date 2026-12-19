# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Set KINTSUGI_CHROMIUM to a Chromium executable to run the offline browser test."""

import json
import os
import re
from copy import deepcopy
from html import escape
from pathlib import Path

import pytest
from tensilelite.Kintsugi.parameters import tunable_parameters

from ..decision import DEFAULT_MAX_SPREAD_PCT, replay
from ..report_html import render_html
from .fixtures.viz import gfx942


def _candidate(edit, predicted):
    scores = []
    if predicted is not None:
        scores.append(dict(backend="model", status="ok", predicted_delta_pct=predicted))
    return dict(
        edit=edit,
        expected_delta_pct=predicted,
        expected_backend="model" if scores else None,
        predictions=scores,
        excluded=None if edit["legal"] else "illegal",
    )


def _record(edit, verifier, edited, decision):
    pairs = []
    if edited is not None:
        pairs = [dict(baseline=100, edited=edited + offset) for offset in (-0.2, -0.1, 0, 0.1, 0.2)]
    record = dict(
        schema="kintsugi.measurement/1",
        edit_id=edit["id"],
        verifier=verifier,
        decision=decision,
        detail="launch failed: no workspace" if decision == "error" else None,
        bitwise_ok=True if pairs else None,
        noise_floor_pct=1,
        max_spread_pct=DEFAULT_MAX_SPREAD_PCT,
        timing_status=dict(converged=0, stable=0, noisy=0),
        relaunches=0,
        repeats=5,
    )
    if verifier == "bench" and pairs:
        record["incumbent"] = dict(solution_index=20 + edit["solution_index"])
        record["timing_status"]["converged"] = 2 * len(pairs)
    if pairs:
        record["pairs_us"] = pairs
        record.update(replay(record))
    return record


def _noisy_launch(record):
    record["timing_status"] = dict(converged=7, stable=2, noisy=1)
    record.update(replay(record))
    return record["detail"]


def _gfx942_preview():
    return dict(
        schema="kintsugi.report/1",
        arch="gfx942",
        compute_units=None,
        problem_type={},
        environment=None,
        source={"logic_file": gfx942.LOGIC_FILE},
        candidates=[_candidate(edit, -3) for edit in gfx942.EDITS],
        queue=[edit["id"] for edit in gfx942.EDITS],
        measurements=[_record(edit, "fixture", 97, "win") for edit in gfx942.EDITS],
        unresolved=[],
        exported=[],
        exit_code=0,
    )


def _many_sizes():
    report = _report("fixture")
    prototype = report["candidates"][0]["edit"]
    report.update(candidates=[], queue=[], measurements=[], unresolved=[], exit_code=0)
    for index in range(17):
        edit = dict(
            prototype,
            id=str(index),
            exact_index=index,
            solution_index=index,
            problem=dict(m=16 + index, n=1, batch=1, k=1024),
        )
        report["candidates"].append(_candidate(edit, -3))
        report["queue"].append(edit["id"])
        timing, decision = (103, "loss") if index % 2 else (97, "win")
        report["measurements"].append(_record(edit, "fixture", timing, decision))
    return report


def _report(verifier="bench"):
    parameters = list(tunable_parameters().values())
    report = dict(
        schema="kintsugi.report/1",
        arch="example",
        compute_units=64,
        problem_type={"DataType": "S", "TransposeA": False},
        environment=None,
        source={"logic_file": "Equality/matrix.yaml"},
        candidates=[],
        measurements=[],
        unresolved=[{"exact_index": 4, "reasons": {"incumbent": "not supported"}}],
        queue=[],
        exported=[],
        exit_code=0,
    )
    for index, (predicted, edited, decision) in enumerate(
        [
            (0, 92, "win"),
            (4, 106, "loss"),
            (-1, 100.5, "unresolved"),
            (-14, 88, "win"),
            (3, None, "error"),
            (None, None, None),
        ]
    ):
        param = parameters[index % 2]
        row = index // 2
        edit = {
            "id": str(index),
            "solution_index": row // 2,
            "exact_index": row,
            "kernel_name": f"Kernel_{row // 2}",
            "solution_name": f"Solution_{row // 2}",
            "problem": dict(m=256 << row, n=512, batch=1, k=4096),
            "param": param.name,
            "from": param.alternative,
            "to": param.neutral,
            "legal": decision is not None,
            "reject_reasons": [] if decision else ["insufficient workspace"],
            "derived_changes": {"Workspace": [[4, 2], [4, 1]]} if index == 0 else {},
            "runtime_expressible": True,
        }
        report["candidates"].append(_candidate(edit, predicted))
        if decision:
            report["queue"].append(edit["id"])
            report["measurements"].append(_record(edit, verifier, edited, decision))
    return report


def _scripts(page):
    return [
        json.loads(text)
        for text in re.findall(r'<script type="application/json">(.*?)</script>', page)
    ]


def test_reports_are_self_contained_and_repeatable():
    reports = [_report(), _report("fixture")]
    original = deepcopy(reports)
    page = render_html(reports, title="Two runs")
    assert reports == original
    assert page == render_html(original, title="Two runs")
    assert page.count("<!doctype html>") == 1 and page.count("<article>") == 2
    assert "http" not in page.lower()
    assert not re.search(r"\b(?:src|href)\s*=|@import|url\(", page, re.I)
    assert "Two runs" in page and "64 CUs" in page and "Equality/matrix.yaml" in page
    assert "same kernel" in page and "only measured wins are exported" in page
    for param in tunable_parameters().values():
        assert escape(param.description) in page
    assert "<dt>Legal</dt><dd>5" in page and "<dt>Illegal</dt><dd>1" in page
    assert "<dt>Unresolved rows</dt><dd>1" in page and "incumbent: not supported" in page
    assert "<dt>Measured</dt><dd>4" in page and "<dt>Wins</dt><dd>2" in page
    assert "launch failed: no workspace" in page
    for name in ("Wins", "Losses", "Unresolved", "Errors"):
        assert f'<table aria-label="{name}">' in page


def test_plot_joins_edit_ids_and_uses_medians_and_paired_extremes():
    report = _report()
    report["candidates"].reverse()
    report["measurements"][0]["pairs_us"] = [
        dict(baseline=base, edited=edited)
        for base, edited in [(100, 90), (101, 92), (99, 93), (98, 91), (102, 94)]
    ]
    page = render_html([report])
    (tips,) = _scripts(page)
    assert len(tips) == 4
    assert "Predicted +0.00% · model" in tips[0]
    assert "Measured -8.00% · win" in tips[0]
    assert "Pair range -10.00% to -6.06%" in tips[0]
    assert "Measured +6.00% · loss" in tips[1]
    assert "y = x" in page and "Negative is faster" in page
    assert "log spacing" not in page


def test_wide_scatter_keeps_both_axes_and_paired_extremes_on_one_scale():
    report = _report()
    report["candidates"][1]["expected_delta_pct"] = 3123.75
    report["measurements"][0]["pairs_us"][-1]["edited"] = 20100
    page = render_html([report])
    assert "Both axes use log spacing beyond ±1%" in page
    for tick in ("-100", "-1", "0", "1", "1k", "10k", "100k"):
        assert page.count(f">{tick}</text>") == 2
    (tips,) = _scripts(page)
    assert len(tips) == page.count('class="point ') == 4
    assert "Pair range -8.20% to +20000.00%" in tips[0]
    assert "Predicted +3123.75%" in tips[1]


def test_file_slots_are_not_installed_indices():
    report = _report()
    report["measurements"][0]["incumbent"]["solution_index"] = 2219
    page = render_html([report])
    assert "File slot #0 · Installed index #2219" in _scripts(page)[0][0]
    assert "#0</td>" in page and "#2219</td>" in page
    report["measurements"][0]["verifier"] = "fixture"
    assert "#2219" not in render_html([report])


@pytest.mark.parametrize(
    "reason",
    [
        "Expected UID <planned>, selected <other>",
        "HIPBLAS_STATUS_NOT_SUPPORTED: rejected <edited> launch",
    ],
)
def test_skipped_is_not_a_measurement_loss_or_error(reason):
    report = _report()
    first = report["measurements"][0]
    skipped = _record(report["candidates"][0]["edit"], "bench", None, "skipped")
    skipped.update(incumbent={"solution_index": 0}, detail=reason)
    report["measurements"][0] = skipped
    mixed = render_html([report])
    assert "<dt>Skipped</dt><dd>1" in mixed and "<dt>Measured</dt><dd>3" in mixed
    assert "<dt>Errors</dt><dd>1" in mixed and "<dt>Losses</dt><dd>1" in mixed
    assert "Probe index" in mixed and escape(reason) in mixed
    assert len(_scripts(mixed)[0]) == 3
    report.update(measurements=[skipped], queue=[first["edit_id"]])
    page = render_html([report])
    assert "No timing pairs" in page and "Skip reason" in page
    assert "<dt>Measured</dt><dd>0" in page and not _scripts(page)
    assert "spread" not in page.lower()


def test_highlight_exported_rows_not_all_wins():
    report = _report()
    assert '<p class="overlay">' not in render_html([report])
    report["exported"] = [{"verifier": "bench"}]
    page = render_html([report])
    assert "<dt>Wins</dt><dd>2" in page and "<dt>Errors</dt><dd>1" in page
    assert "<dt>Exported</dt><dd>1" in page and "1 overlay row exported" in page
    report["exported"].append({"verifier": "bench"})
    assert "2 overlay rows exported" in render_html([report])


def test_relaunches_are_not_extra_measurements():
    report = _report()
    assert "Relaunches" not in render_html([report])
    report["measurements"][0]["relaunches"] = 2
    report["measurements"][3].pop("relaunches")
    report["measurements"][-1]["relaunches"] = 1
    page = render_html([report])
    assert "3 bench relaunches" in page
    assert page.count("<button>Relaunches</button>") == 2
    assert "<dt>Measured</dt><dd>4" in page and "<dt>Errors</dt><dd>1" in page
    assert len(_scripts(page)[0]) == 4


@pytest.mark.parametrize("series", ["baseline", "edited"])
def test_series_spreads_and_the_recorded_limit_explain_unresolved_results(series):
    report = _report()
    for record in report["measurements"]:
        record["max_spread_pct"] = 2
    result = report["measurements"][2]
    result["sd_log"][series] = 0.02
    page = render_html([report])
    assert "Spread limit: 2%" in page and "<small>2.00%</small>" in page
    assert "<td>Within noise</td>" in page
    assert "unresolved (Within noise)" in _scripts(page)[0][2]
    result["sd_log"][series] = 0.0325
    result["detail"] = 'Spread exceeds limit </script><img onerror="alert(1)">'
    page = render_html([report])
    median = result[f"{series}_median_us"]
    assert f"{median:.4g}<small>3.25%</small>" in page
    assert "<summary>Unstable</summary>" in page
    assert escape(result["detail"]) in page and "<img" not in page
    assert "unresolved (Unstable)" in _scripts(page)[0][2]
    assert "<dt>Unresolved</dt><dd>1" in page and "<dt>Measured</dt><dd>4" in page


def test_noisy_launch_can_be_unstable_even_with_small_spreads():
    report = _report()
    detail = _noisy_launch(report["measurements"][2])
    page = render_html([report])
    assert "<summary>Unstable</summary>" in page and detail in page
    assert "Within noise" not in page


def test_missing_stability_limit_is_not_evidence_of_stable_timings():
    report = _report()
    assert "no recorded spread limit" not in render_html([report])
    for record in report["measurements"][:-1]:
        del record["max_spread_pct"], record["timing_status"]
    page = render_html([report])
    assert "no recorded spread limit" in page
    assert "<td>Not reported</td>" in page and "Within noise" not in page
    assert "Spread limit:" not in page and "<small>0.00%</small>" in page
    assert "<dt>Wins</dt><dd>2" in page


def test_summary_keeps_device_and_plan_metadata_distinct():
    report = _report()
    report["environment"] = dict(
        gcn_arch_name="target:xnack-",
        compute_units=80,
        bench_sha256="ab" * 32,
        hipblaslt_build="v2 <test>",
        devices=[dict(id="0", name="Device <A>"), dict(id="2", name=None)],
    )
    page = render_html([report])
    assert "Measurement environment" in page
    assert "64 CUs" in page and "target:xnack- · 80 CUs" in page
    assert "ab" * 32 in page and "v2 &lt;test&gt;" in page
    assert "#0 · Device &lt;A&gt;" in page and "#2 · Unnamed device" in page
    assert "Problem type" in page and "<dt>DataType</dt><dd>S</dd>" in page


def test_graph_retains_all_paths_and_exclusions_without_timings():
    report = _report()
    report.update(measurements=[], queue=[])
    page = render_html([report])
    assert "Parameter graph" in page
    assert "Workspace" in page and "[4, 2]" in page and "[4, 1]" in page
    assert "insufficient workspace" in page
    assert page.count('role="button"') == len(report["candidates"])
    assert page.count(': Legal"') == 5 and page.count(': Illegal"') == 1


def test_unresolved_rows_group_repeated_reasons_without_losing_indices():
    report = _report()
    report["unresolved"].extend(
        dict(exact_index=index, reasons={"problem": "missing <size>"}) for index in (7, 11, 13)
    )
    page = render_html([report])
    assert "<dt>Unresolved rows</dt><dd>4" in page
    assert "Row 4 · incumbent: not supported" in page
    assert page.count("problem: missing &lt;size&gt;") == 1
    assert "Exact rows: 7, 11, 13" in page


def test_gfx942_plan_with_example_timings():
    page = render_html([_gfx942_preview()])
    assert "gfx942" in page and gfx942.LOGIC_FILE in page
    assert "<dt>Candidates</dt><dd>4" in page and "<dt>Measured</dt><dd>0" in page
    assert "WorkspaceCheck" in page and "Fixture preview, not a measurement" in page
    assert len(_scripts(page)[0]) == 4
    assert "http" not in page.lower()


def test_quick_start_example_is_only_a_preview(tmp_path):
    from ..cli import main

    fixture = Path(__file__).parent / "fixtures" / "viz" / "example.json"
    output = tmp_path / "preview.html"
    assert main(["visualize", "--report", str(fixture), "--output", str(output)]) == 0
    report = json.loads(fixture.read_text(encoding="utf-8"))
    assert not report["exported"]
    assert {row["verifier"] for row in report["measurements"]} == {"fixture"}
    page = output.read_text(encoding="utf-8")
    assert page == render_html([report])
    assert "Fixture preview, not a measurement" in page
    assert "<dt>Measured</dt><dd>0" in page and "<dt>Exported</dt><dd>0" in page
    limit = report["measurements"][0]["max_spread_pct"]
    assert f"Spread limit: {limit:g}%" in page and "<td>Within noise</td>" in page
    assert page.count("<small>") == 2 * len(report["queue"])
    assert "bench relaunch" not in page and "no recorded spread limit" not in page
    assert "Shape heatmap" in page and "Predicted vs. preview" in page
    assert len(_scripts(page)[0]) == len(report["queue"])
    for outcome in ("Wins", "Losses", "Unresolved"):
        assert f'<table aria-label="{outcome}">' in page


def test_heatmap_counts_same_shape_across_k_without_hiding_mixed_outcomes():
    report = _report()
    edit = report["candidates"][2]["edit"]
    edit["problem"] = dict(m=256, n=512, k=2048, batch=2)
    page = render_html([report])
    assert "Shape heatmap" in page
    assert "M 256 × N 512 · Wins: 1 · Losses: 0 · Unresolved: 1" in page
    assert "M 256 × N 512 · Wins: 0 · Losses: 1 · Unresolved: 0" in page
    assert "M 1024 × N 512" not in page


def test_heatmap_combines_solutions_without_losing_the_exact_shapes():
    page = render_html([_many_sizes()])
    assert 'data-slot="all"' in page and 'data-slot="16"' in page
    assert "M 16–31 × N 1 · Wins: 8 · Losses: 8" in page
    assert "M 32–63 × N 1 · Wins: 1" in page
    assert "M 31 × N 1 · Wins: 0 · Losses: 1" in page


def test_heatmap_does_not_need_predictions():
    report = _report()
    for candidate in report["candidates"]:
        candidate.update(predictions=[], expected_backend=None, expected_delta_pct=None)
    page = render_html([report])
    assert "No completed timings with a corresponding prediction" in page
    assert "M 512 × N 512 · Wins: 0 · Losses: 0 · Unresolved: 1" in page


def test_preview_is_separate_from_bench_results():
    report = _report("fixture")
    page = render_html([report])
    assert "Fixture preview, not a measurement" in page
    assert "5 fixture previews" in page
    assert "Predicted vs. preview" in page and "Predicted vs. measured" not in page
    for field in ("Measured", "Wins", "Losses", "Errors", "Exported"):
        assert f"<dt>{field}</dt><dd>0" in page
    report["measurements"][0]["verifier"] = "bench"
    mixed = render_html([report])
    assert "4 fixture previews" in mixed
    assert "<dt>Measured</dt><dd>1" in mixed
    assert "<dt>Wins</dt><dd>1" in mixed
    assert "Predicted vs. preview" in mixed and "Predicted vs. measured" in mixed


def test_reports_without_timings_or_candidates():
    report = _report()
    report.update(compute_units=None, measurements=[], queue=[])
    predicted = render_html([report])
    assert "No benchmark results" in predicted and "CU count not specified" in predicted
    assert "<dt>Predicted</dt><dd>5" in predicted
    for candidate in report["candidates"]:
        candidate.update(predictions=[], expected_backend=None, expected_delta_pct=None)
    assert "<dt>Predicted</dt><dd>0" in render_html([report])
    report["candidates"] = []
    assert "No edit candidates" in render_html([report])


def test_hostile_text_cannot_end_a_script_or_create_elements():
    report = _report()
    attack = '</script><img src="x" onerror="alert(1)">&\u2028'
    report["source"]["logic_file"] = attack
    report["candidates"][0]["expected_backend"] = attack
    report["candidates"][0]["edit"]["kernel_name"] = attack
    report["unresolved"][0]["reasons"]["incumbent"] = attack
    report["measurements"][-1]["detail"] = attack
    page = render_html([report], title=attack)
    assert "<img" not in page and escape(attack) in page
    assert attack in _scripts(page)[0][0]


def test_reject_ambiguous_or_invalid_input():
    with pytest.raises(ValueError, match="at least one"):
        render_html([])
    with pytest.raises(ValueError, match="kintsugi.report"):
        render_html([{}])
    report = _report()
    record = report["measurements"][0]
    record["baseline_median_us"] = 0
    with pytest.raises(ValueError, match="positive"):
        render_html([report])
    record["edit_id"] = "missing"
    with pytest.raises(ValueError, match="edit ID"):
        render_html([report])
    record["verifier"] = "unknown"
    with pytest.raises(ValueError, match="verifier"):
        render_html([report])


def _check_large_heatmap(page, article):
    tiles = article.locator(".heatmap .tile:visible")
    assert tiles.count() == 2
    article.get_by_role("checkbox", name="Group sizes by powers of two").uncheck()
    assert tiles.count() == 17
    assert article.locator('.tile[tabindex="0"]:visible').count() == 1
    tiles.first.focus()
    page.keyboard.press("ArrowLeft")
    assert "M 32 × N 1" in page.get_by_role("tooltip").inner_text()
    page.keyboard.press("ArrowRight")
    assert "M 16 × N 1" in page.get_by_role("tooltip").inner_text()
    page.emulate_media(media="print")
    assert tiles.count() == 2 and not article.get_by_role("checkbox").count()
    corner = article.locator(".matrix:visible .corner").bounding_box()
    assert corner["y"] < tiles.first.bounding_box()["y"]
    page.emulate_media(media="screen")
    assert tiles.count() == 17
    article.locator(".heatmap .slot").select_option(label="#12")
    assert tiles.count() == 1 and "M 28 × N 1" in tiles.get_attribute("aria-label")


def _check_scatter_layout(page, article):
    card = article.locator(".scatter")
    for width, media in ((1366, "screen"), (412, "screen"), (718, "print")):
        page.set_viewport_size({"width": width, "height": 800})
        page.emulate_media(media=media)
        legend = card.locator(".legend").bounding_box()
        plot = card.locator(".plot").bounding_box()
        caption = card.locator("p").bounding_box()
        assert legend["y"] + legend["height"] <= plot["y"]
        assert plot["y"] + plot["height"] <= caption["y"]
        assert plot["width"] > article.bounding_box()["width"] * 0.6
        marker = card.locator("circle").first.bounding_box()
        assert marker["width"] == pytest.approx(marker["height"])


@pytest.mark.skipif(not os.getenv("KINTSUGI_CHROMIUM"), reason="optional browser test")
def test_chromium_offline():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.environ["KINTSUGI_CHROMIUM"], args=["--disable-gpu"]
        )
        page = browser.new_page(offline=True)
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "console",
            lambda message: (errors.append(message.text) if message.type == "error" else None),
        )
        page.on("request", lambda request: errors.append(request.url))
        run = _report()
        run["measurements"][0]["relaunches"] = 2
        detail = _noisy_launch(run["measurements"][2])
        page.set_content(render_html([run, _gfx942_preview(), _many_sizes()]))
        bench, preview, large = page.locator("article").all()
        graph = bench.locator(".graph")
        panel = graph.locator("aside")
        assert "Workspace" in panel.inner_text()
        graph.locator(".problem").select_option(index=1)
        assert "Workspace" not in panel.inner_text()
        graph.locator(".solution").select_option(index=1)
        rejected = graph.get_by_role("button", name=re.compile("Illegal"))
        rejected.hover()
        assert "insufficient workspace" in panel.inner_text()
        rejected.click()
        assert rejected.get_attribute("aria-pressed") == "true"
        page.locator(".point").first.hover()
        assert "insufficient workspace" in panel.inner_text()
        assert "Measured -8.00%" in page.get_by_role("tooltip").inner_text()
        wins = bench.get_by_role("table", name="Wins")
        heading = wins.get_by_role("button", name="Measured (%)")
        heading.click()
        assert "-12.00%" in wins.locator("tbody tr").first.inner_text()
        heading.click()
        assert "-8.00%" in wins.locator("tbody tr").first.inner_text()
        wins.get_by_role("button", name="Relaunches").click()
        assert "-12.00%" in wins.locator("tbody tr").first.inner_text()
        edited = wins.get_by_role("button", name="Edited (µs)")
        edited.click()
        assert "-12.00%" in wins.locator("tbody tr").first.inner_text()
        edited.click()
        assert "-8.00%" in wins.locator("tbody tr").first.inner_text()
        bench.get_by_text("Unstable", exact=True).click()
        assert bench.get_by_text(detail).is_visible()
        heatmap = bench.locator(".heatmap")
        assert heatmap.locator(".tile").count() == 2
        heatmap.locator(".parameter").select_option(index=1)
        heatmap.locator(".tile").first.focus()
        assert "Losses: 1" in page.get_by_role("tooltip").inner_text()
        slots = preview.locator(".heatmap .slot")
        assert slots.locator("option:checked").inner_text() == "All solutions"
        preview_cell = preview.locator(".heatmap .tile")
        assert preview_cell.count() == 2
        parameter = preview.locator(".heatmap .parameter")
        parameter.select_option(index=1)
        previous = parameter.input_value()
        slots.select_option(label="#1")
        assert parameter.input_value() == previous and preview_cell.count() == 1
        assert "M 6144 × N 1024" in preview_cell.get_attribute("aria-label")
        preview.locator(".point").first.focus()
        page.keyboard.press("ArrowLeft")
        assert "File slot #1" in page.get_by_role("tooltip").inner_text()
        page.keyboard.press("ArrowRight")
        assert "File slot #0" in page.get_by_role("tooltip").inner_text()
        page.keyboard.press("Escape")
        assert page.get_by_role("tooltip").count() == 0
        assert "[4, 0, 2] → [4, 0, 1]" in preview.locator("aside").inner_text()
        preview.locator(".solution").select_option(index=1)
        preview.get_by_text("Solution and kernel names").click()
        assert gfx942.EDITS[-1]["kernel_name"] in preview.locator(".graph code").inner_text()
        _check_large_heatmap(page, large)
        _check_scatter_layout(page, large)
        assert not errors
        browser.close()
