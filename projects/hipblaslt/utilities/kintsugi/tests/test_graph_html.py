# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Set KINTSUGI_CHROMIUM to a Chromium executable to run the offline browser test."""

import base64
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from ..cli import arguments, main
from ..graph import build_graph, build_graphs
from ..graph_html import json_data, render_html
from ..schema import SchemaError, decode, encode
from .cases import DIRECTIONAL, NON_DIRECTIONAL, edit
from .test_graph import LOGIC_YAML, report_for, split, timed, untimed

FIXTURES = Path(__file__).parent / "fixtures"
HOSTILE = '</script><script>window.pwned=1</script><img src=x onerror="window.pwned=1">\u2028&'
SPLIT, MAPPING = DIRECTIONAL.name, NON_DIRECTIONAL.name


def embedded(page):
    data = re.search(r'<script type="application/json" id="graph-data">(.*?)</script>', page, re.S)
    return json.loads(data.group(1))


def mixed():
    """One run with a win, a loss, a runtime refusal, a predicted refusal and an illegal edit."""
    win = split(0, before=2, after=1, rows=128)
    loss = edit(
        0,
        parameter=NON_DIRECTIONAL,
        before=8,
        after=1,
        rows=128,
        solution_name=win["solution_name"],
    )
    refused = split(1, rows=1048576)
    refused["problem"].update(n=256)
    capped = split(2, rows=1048576)
    capped["problem"].update(n=512)
    illegal = edit(
        3,
        parameter=NON_DIRECTIONAL,
        before=8,
        after=1,
        legal=False,
        reject_reasons=["LDS size exceeds 64 KiB"],
    )
    waiting = split(4, rows=512)
    report = report_for(
        win,
        loss,
        refused,
        capped,
        illegal,
        waiting,
        selection=[f"0:{SPLIT}", f"0:{MAPPING}", f"1:{SPLIT}"],
    )
    timed(report, win, 90.0)
    timed(report, loss, 130.0)
    untimed(
        report,
        refused,
        "skipped",
        "HIPBLAS_STATUS_INVALID_VALUE: isAlgoSupported rejected the tuning",
    )
    return report


def test_page_is_self_contained_and_repeatable():
    graph = build_graph(mixed())
    page = render_html(graph)
    assert page == render_html(build_graph(mixed())) == render_html([graph])
    assert page.lower().startswith("<!doctype html>")
    assert embedded(page) == [json.loads(encode(graph))]
    assert set(re.findall(r"https?://[^\"' ]+", page)) == {"http://www.w3.org/2000/svg"}
    for pattern in (
        r"\bsrc\s*=",
        r"\bhref\s*=",
        r"url\(",
        r"@import",
        r"<link",
        r"<iframe",
        r"\bfetch\(",
        r"XMLHttpRequest",
        r"\bimport\(",
    ):
        assert not re.search(pattern, page), pattern
    assert page.count("<script") == 2 and page.count("<style") == 1
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', page).group(1)
    assert policy.startswith("default-src 'none'")
    for tag, directive in (("script", "script-src"), ("style", "style-src")):
        body = re.search(rf"<{tag}>(.*?)</{tag}>", page, re.S).group(1)
        digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        assert f"{directive} 'sha256-{digest}'" in policy
    assert '<svg id="canvas"' in page


def test_hostile_text_cannot_leave_the_data_block():
    report = report_for(
        edit(0, solution_name=HOSTILE, kernel_name=HOSTILE, reject_reasons=[HOSTILE], legal=False)
    )
    report["source"]["logic_file"] = HOSTILE
    graph = build_graph(report, title=HOSTILE)
    page = render_html(graph)
    assert page.count("<script") == 2 and page.count("</script>") == 2
    assert "<img" not in page and "window.pwned=1<" not in page
    data = re.search(r'id="graph-data">(.*?)</script>', page, re.S).group(1)
    assert not set("<>&\u2028\u2029") & set(data)
    assert "&lt;/script&gt;" in re.search(r"<title>(.*?)</title>", page, re.S).group(1)
    assert embedded(page)[0]["title"] == HOSTILE
    assert embedded(page)[0]["nodes"][1]["solution_name"] == HOSTILE
    risky = "<>&\u2028\u2029"
    assert json.loads(json_data([risky])) == [risky]
    assert not set(risky) & set(json_data([risky]))


def test_reject_what_is_not_a_graph():
    for value in ([], {}, [dict(schema="kintsugi.report/1")], mixed()):
        with pytest.raises(SchemaError):
            render_html(value)


def test_several_graphs_share_one_page():
    graphs = build_graphs([mixed(), report_for(edit(0))])
    page = render_html(graphs)
    assert len(embedded(page)) == 2 and "2 optimization graphs" in page


def save(path, report):
    from ..schema import report_digest

    report["report_sha256"] = report_digest(report)
    path.write_bytes(encode(report))
    return path


def test_visualize_writes_the_page_and_the_same_graph_as_json(tmp_path, capsys):
    source = save(tmp_path / "report.json", report_for(edit(0), edit(1, legal=False)))
    html, data, only = tmp_path / "graph.html", tmp_path / "graph.json", tmp_path / "only.json"
    options = ["visualize", "--report", str(source), "--output", str(html)]
    assert main([*options, "--graph-json", str(data), "--title", "Chosen title"]) == 0
    assert capsys.readouterr().out == ""
    assert (
        main(["graph", "--report", str(source), "--title", "Chosen title", "--output", str(only)])
        == 0
    )
    assert data.read_bytes() == only.read_bytes()
    assert embedded(html.read_text(encoding="utf-8")) == [decode(data.read_bytes())]
    assert decode(data.read_bytes())["title"] == "Chosen title"
    first = html.read_bytes()
    assert main([*options, "--graph-json", str(data), "--title", "Chosen title"]) == 0
    assert html.read_bytes() == first
    assert main([*options, "--graph-json", str(html)]) == 2
    assert main([*options, "--graph-json", str(source)]) == 2
    logic = tmp_path / "logic.yaml"
    logic.write_text(LOGIC_YAML)
    assert main([*options, "--logic", str(logic)]) == 2
    assert main([*options, "--logic", str(tmp_path / "missing.yaml")]) == 2


def test_page_bytes_do_not_depend_on_the_hash_seed(tmp_path):
    plan = report_for(split(0), edit(1), edit(2, legal=False, reject_reasons=["no room"]))
    source = save(tmp_path / "report.json", plan)
    pages = []
    for seed in ("13", "37"):
        html = tmp_path / f"{seed}.html"
        process = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "kintsugi",
                "visualize",
                "--report",
                source,
                "--output",
                html,
            ],
            cwd=Path(__file__).parents[2],
            env=dict(os.environ, PYTHONHASHSEED=seed),
            capture_output=True,
            timeout=120,
        )
        assert process.returncode == 0, process.stderr
        pages.append(html.read_bytes())
    assert pages[0] == pages[1]


def test_quick_start_example_renders(tmp_path):
    html = tmp_path / "example.html"
    example = FIXTURES / "viz" / "example.json"
    assert main(["visualize", "--report", str(example), "--output", str(html)]) == 0
    graph = embedded(html.read_text(encoding="utf-8"))[0]
    assert graph["source"]["verifier"] == "fixture" and len(graph["edits"]) == 4


def _commands(text):
    """Every Kintsugi command in copied text must be one the command line accepts."""
    found = []
    for line in text.splitlines():
        if line.startswith("PYTHONPATH="):
            tokens = shlex.split(line)
            assert tokens[1:4] == ["python3", "-m", "kintsugi"]
            found.append(arguments(tokens[4:]))
    return found


@pytest.mark.skipif(not os.getenv("KINTSUGI_CHROMIUM"), reason="optional browser test")
def test_chromium_offline():
    from playwright.sync_api import sync_playwright

    report = mixed()
    report["candidates"][0]["edit"]["kernel_name"] = HOSTILE
    graph = build_graph(report, title="Mixed run " + HOSTILE)
    by_selector = {item["selector"]: item for item in graph["edits"]}
    shells = {command["id"]: command["shell"] for command in graph["runnable_commands"]}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.environ["KINTSUGI_CHROMIUM"], args=["--disable-gpu"]
        )
        page = browser.new_page(offline=True, viewport=dict(width=1500, height=900))
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "console",
            lambda message: (
                errors.append(message.text) if message.type in ("error", "warning") else None
            ),
        )
        page.on("request", lambda request: errors.append(request.url))
        page.on("dialog", lambda dialog: errors.append(dialog.message))
        page.set_content(render_html([graph, build_graph(report_for(edit(0)))]))

        nodes, wires = page.locator("#nodes .node"), page.locator("#edges .edge")
        assert nodes.count() == len(graph["nodes"]) and wires.count() > 0
        for kind in (
            "problem",
            "solution",
            "parameter",
            "constraint",
            "derived",
            "edit",
            "outcome",
        ):
            assert page.locator(f"#nodes .t-{kind}").count() > 0, kind
        assert page.locator("#edges .e-blocked_by").count() == 4
        assert (
            "6 of 6 edits: 1 win, 1 loss, 1 skipped by runtime"
            in page.locator("#counts").inner_text()
        )
        assert (
            page.locator("#structure").get_by_text("Split workspace cap stops 2 edits").count() == 1
        )
        assert page.evaluate("window.pwned") is None and page.locator("img").count() == 0

        def node(identifier):
            return page.locator(f'#nodes .node[data-id="{identifier}"]')

        # Selection lights a row-consistent neighborhood and opens the inspector.
        win = by_selector[f"0:{SPLIT}"]
        node(win["node"]).click()
        panel = page.locator("#inspect")
        assert f"{SPLIT} 2 \u2192 1" in panel.inner_text() and "Win" in panel.inner_text()
        assert "Signal above dispersion" in panel.inner_text() and "-10.0%" in panel.inner_text()
        assert "selected" in node(win["node"]).get_attribute("class")
        for lit in (
            "problem:0",
            "solution:0",
            f"parameter:0:{SPLIT}",
            "outcome:win",
            "constraint:noise-floor",
        ):
            assert "dim" not in node(lit).get_attribute("class"), lit
        for dim in ("problem:1", "solution:1", f"parameter:0:{MAPPING}", "outcome:loss"):
            assert "dim" in node(dim).get_attribute("class"), dim
        assert page.locator("#edges .e-satisfies.lit").count() > 0
        blocks = panel.locator(".copy pre")
        assert blocks.nth(0).inner_text() == shells[win["commands"]["preview"]]
        assert blocks.nth(1).inner_text() == shells[win["commands"]["measure"]]
        spec = json.loads(blocks.nth(2).inner_text())
        assert (
            spec["edits"][0] | dict(selector=f"0:{SPLIT}", to=1, planned_edit_id=win["id"])
            == spec["edits"][0]
        )
        assert spec["edits"][0]["tuning_overlay"] == {"gsu": 1} and spec["edits"][0][
            "bench_override"
        ] == ["--splitk", "1"]
        subgraph = json.loads(blocks.nth(3).inner_text())
        assert subgraph["kind"] == "subgraph" and subgraph["focus"] == [win["node"]]
        assert {item["id"] for item in subgraph["nodes"]} >= {
            "problem:0",
            "solution:0",
            win["node"],
        }
        assert "problem:1" not in {item["id"] for item in subgraph["nodes"]}
        assert [item["id"] for item in subgraph["edits"]] == [win["id"]]
        assert "recorded benchmark launches" in panel.inner_text().lower()

        # A value from the domain becomes a retargeted command for the same row.
        panel.get_by_label("Target value").fill("4")
        retargeted = _commands(blocks.nth(0).inner_text())[0]
        assert (
            retargeted.target == [f"{SPLIT}=4"]
            and retargeted.edit == [f"0:{SPLIT}"]
            and retargeted.dry_run
        )
        assert "not the planned target" in panel.inner_text()
        assert json.loads(blocks.nth(2).inner_text())["edits"][0]["planned_edit_id"] is None
        panel.get_by_role("button", name="Add to batch").click()
        batch = page.locator("#batch")
        assert batch.is_visible() and page.locator("#batch-count").inner_text() == "1"

        # A batch of edits that need different targets becomes one command per target.
        page.get_by_role("button", name="Structure").click()
        page.locator("#structure").get_by_role("button", name="Add").first.click()
        node(by_selector[f"0:{MAPPING}"]["node"]).click()
        panel.get_by_role("button", name="Add to batch").click()
        assert page.locator("#batch-count").inner_text() == "3"
        commands = _commands("\n".join(batch.locator(".copy pre").all_inner_texts()))
        assert len(commands) == 4
        previews = [command for command in commands if command.dry_run]
        assert sorted(sum((command.edit for command in previews), [])) == sorted(
            [f"0:{SPLIT}", f"0:{MAPPING}", f"4:{SPLIT}"]
        )
        assert sorted(command.target for command in previews) == [[], [f"{SPLIT}=4"]]
        assert all(
            command.bench == "hipblaslt-bench" for command in commands if not command.dry_run
        )
        assert page.locator("#nodes .node.picked").count() == 3
        batch.get_by_role("button", name="Clear batch").click()
        assert page.locator("#batch-count").inner_text() == "0"

        # Filters, search and focus change what is laid out.
        page.locator("#status").select_option("blocked")
        assert page.locator("#nodes .t-edit").count() == 3
        assert "3 of 6 edits" in page.locator("#counts").inner_text()
        capped = by_selector[f"2:{SPLIT}"]
        node(capped["node"]).click()
        assert "4096 MiB" in panel.inner_text() and "computed from the plan" in panel.inner_text()
        assert "Blocked" in panel.inner_text()
        panel.get_by_role("button", name="Split workspace cap").click()
        assert "blocked here (2)" in panel.inner_text().lower()
        page.locator("#status").select_option("all")
        page.locator("#family").select_option(MAPPING)
        assert page.locator("#nodes .t-edit").count() == 2
        page.locator("#family").select_option("all")
        page.locator("#search").fill("1048576x256")
        assert (
            page.locator("#nodes .t-edit").count() == 1
            and page.locator("#nodes .t-problem").count() == 1
        )
        page.locator("#search").fill("")
        node("problem:0").dblclick()
        assert page.locator("#focus").get_attribute("aria-pressed") == "true"
        assert (
            page.locator("#nodes .t-edit").count() == 2
            and page.locator("#nodes .t-problem").count() == 1
        )
        page.keyboard.press("Escape")
        assert page.locator("#nodes .node").count() == len(graph["nodes"])
        node("solution:0").click()
        assert "window.pwned=1" in panel.inner_text() and page.evaluate("window.pwned") is None

        # Hidden edge kinds appear on request; the camera moves without errors.
        before = wires.count()
        page.locator("#edge-menu summary").click()
        page.get_by_label("Satisfies guard").check()
        assert wires.count() > before
        page.locator("#edge-menu summary").click()
        for control in ("#fit", "#width", "#zoom-in", "#zoom-out"):
            page.locator(control).click()
        page.mouse.move(400, 400)
        page.mouse.wheel(0, 300)
        assert "translate" in page.locator("#scene").get_attribute("transform")

        # The second report is a separate graph.
        page.locator("#run").select_option("1")
        assert page.locator("#nodes .t-edit").count() == 1
        api = page.evaluate("window.kintsugiGraph.compose(['0:%s'])[0].measure" % SPLIT)
        assert _commands(api)[0].edit == [f"0:{SPLIT}"]
        assert not errors, errors
        browser.close()
