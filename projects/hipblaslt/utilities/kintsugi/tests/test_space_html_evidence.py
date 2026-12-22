# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The evidence, recipe, unbound and rule views of the offline page, in a real browser."""

import base64
import json
import os

import pytest
from tensilelite.Kintsugi.space import evidence as records
from tensilelite.Kintsugi.space.copies import consumed_records
from tensilelite.Kintsugi.space.schema import pack_integers, row_index, row_key

from ..space import imports, origami
from ..space_html import page_payload, render_space
from .space_cases import FIXTURE, HOSTILE, activated, kintsugi, requires_generator
from .test_space_evidence import EXAMPLE, QUERIES, matching
from .test_space_html import call, opened
from .test_space_origami import Fake

pytestmark = pytest.mark.skipif(not os.getenv("KINTSUGI_CHROMIUM"), reason="optional browser test")

# What the Phase 3 oracle's saved queries ask of slot 0, by the style the page draws.
QUERY_STYLES = {"accepted": 1, "refused": 12, "normalized": 3, "indeterminate": 1, "released": 10}


def widened(document, report):
    """The report's twin with a third exact row of slot 0, and a launch move on that row."""
    space = matching(document, report)
    section = space["witnesses"][0]
    index = row_index(section)
    keys = [row_key(index, row) for row in range(len(index["slot"]))] + [[1024, 1024, 1, 1024]]
    packed = lambda numbers: base64.b64encode(pack_integers(numbers)).decode()  # noqa: E731
    section["rows"].update(
        count=3,
        sizes=[packed(column) for column in zip(*keys)],
        slot=packed([*index["slot"], 0]),
    )
    witness = section["ids"][0]
    move = records.move(witness, 0, {"launch/GlobalSplitU": 4}, "launch", result=witness, row=2)
    third = records.record(
        move,
        "move",
        {"state": "accepted", "realization": ["launch_override"]},
        producer={"name": "test"},
        source_digest=None,
    )
    return records.attach(imports.import_all(space, reports=[(report, None)]), [third])


@pytest.fixture(scope="module")
def pages(tmp_path_factory):
    """Three pages: evidence that binds, the oracle's own queries, and a three-row file."""
    requires_generator()
    directory = tmp_path_factory.mktemp("evidence-page")
    document = activated(FIXTURE, directory)
    report = json.loads(EXAMPLE.read_bytes())
    plan = directory / "structure.json"
    result = kintsugi("structure", "--logic", FIXTURE, "--no-forecast", "--output", plan)
    assert result.returncode == 0, result.stderr.decode()
    structure = json.loads(plan.read_bytes())
    bound = imports.import_all(document, structures=[(structure, None)])
    # The report names a synthetic file: bind it to a twin of the fixture's section.
    twin = imports.import_all(matching(document, report), reports=[(report, None)])
    pairs = [origami.Pair(0, 1, 0), origami.Pair(1, 0, 1)]
    every = {
        name.partition("/")[2]
        for name in origami.changed_fields(origami.Effective(bound), origami.Pair(0, 1))
    }
    forecasts, _ = origami.score(bound, pairs[:1], native=Fake(every, times=(80.0, 80.0)))
    blind, _ = origami.score(bound, pairs[1:], native=Fake())
    table = origami.Effective(bound)
    _, keys = records.slot_row_keys(bound["witnesses"][0])
    reads = origami.model_reads(table.values(0), origami._shape(table, 0, keys), "gfx942")
    model = origami.reads_record(bound, reads, producer="mirror")
    consumed = consumed_records(bound, FIXTURE)
    bound = records.attach(bound, [*forecasts, *blind, model, *consumed])
    hostile = records.record(
        {"kind": "unbound"},
        "unbound",
        {"reason": HOSTILE, "fact": {"param": HOSTILE, "to": 1}},
        producer={"name": "test"},
        source_digest=None,
    )
    loose = records.attach(imports.import_all(document, reports=[(report, None)]), [hostile])
    # The Phase 3 oracle's saved moves and why queries of this very file, byte for byte.
    asked = dict(records.strip_evidence(bound), queries=json.loads(QUERIES.read_bytes()))
    return (
        render_space([bound, loose, twin]),
        render_space(asked),
        render_space(widened(document, report)),
        asked,
    )


def test_the_page_carries_the_oracle_requests_whole(pages):
    asked = pages[3]
    payload = page_payload(asked)
    (space,) = payload["spaces"]
    assert "moves" not in space
    assert space["requests"] == records.query_requests(asked, 0)
    # A released answer is kept beside its refused request, never in place of it.
    for entry in space["requests"]:
        if (entry["move"] or {}).get("mode") == "released":
            assert entry["state"] == "refused" and entry["released"]["state"] == "accepted"


def test_chromium_shows_moves_forecasts_and_recipes_of_the_selected_kernel(pages):
    with opened(pages[0]) as (page, errors):
        assert page.locator("#rules").is_hidden()  # the rule overlay is off by default
        call(page, "select(0, 0)")
        found = call(page, "evidence()")
        assert found["unbound"] == 0 and found["model"]["producer"] == "mirror"
        styles = {move["style"] for move in found["moves"]}
        assert styles == {"accepted", "refused", "released"}
        # Only a certified move has a recipe; a refusal has none.
        for move in found["moves"]:
            assert move["recipe"] == (move["style"] in ("accepted", "released")), move
        # Stored kernels compared with each other; each planned move's comparison was not
        # asked of a scorer (the plan ran with --no-forecast).
        stored = [item for item in found["forecasts"] if item["subject"]["trial"]["witness"]]
        texts = sorted(forecast["text"] for forecast in stored)
        assert texts == ["model cannot see this change", "tie"]
        planned = [item for item in found["forecasts"] if not item["subject"]["trial"]["witness"]]
        assert planned and {item["text"] for item in planned} == {"not asked"}
        assert all(item["subject"]["trial"]["move"] for item in planned)
        text = page.locator("#evidence").inner_text()
        assert "Evidence & prediction" in text and "tie" in text and "80.0 µs" in text
        # A row shows the comparisons on that row; the kernel alone shows all of them.
        assert "model cannot see this change" not in text
        call(page, "select(0)")
        assert "model cannot see this change" in page.locator("#evidence").inner_text()
        assert "legal" in page.locator("#witness").inner_text()
        index = next(i for i, move in enumerate(found["moves"]) if move["style"] == "accepted")
        recipe = call(page, f"chooseMove({index})")
        assert "--solution 0" in recipe and "--set " in recipe
        assert "python3 -m kintsugi patch" in recipe and "git apply --check" in recipe
        assert "rebuild" in recipe
        refused = next(i for i, move in enumerate(found["moves"]) if move["style"] == "refused")
        text = call(page, f"chooseMove({refused})")
        assert "No recipe: a refused request applies nothing." in text and "--set" not in text
        marks = dict(call(page, "marks()"))
        assert "M" in marks["derived/MacroTile0"]
        # A consumed read is a fill of the field's label, not a glyph added to its text.
        assert "C" in marks["solution/DepthU"]
        label = page.locator(".field[data-field='solution/DepthU'] .label")
        assert "consumed" in label.get_attribute("class")
        assert label.evaluate("(node) => getComputedStyle(node, '::after').content") == "none"
        fill = label.evaluate("(node) => getComputedStyle(node).backgroundColor")
        assert fill not in ("rgba(0, 0, 0, 0)", "transparent")
        assert errors == []


def test_chromium_copy_reports_whether_the_clipboard_took_it(pages):
    with opened(pages[0]) as (page, errors):
        call(page, "select(0)")
        found = call(page, "evidence()")
        index = next(i for i, move in enumerate(found["moves"]) if move["style"] == "accepted")
        call(page, f"chooseMove({index})")
        # An offline page may have no clipboard at all: the copy says it failed.
        cases = [(None, "failed", "Copy failed"), (True, "copied", "Copied.")]
        cases.append((False, "failed", "Copy failed"))
        for works, state, note in cases:
            page.evaluate(
                """(works) => {
                  window.taken = null;
                  const clipboard = works === null ? undefined : {
                    writeText: (text) => works
                      ? ((window.taken = text), Promise.resolve())
                      : Promise.reject(new Error("denied")),
                  };
                  Object.defineProperty(navigator, "clipboard", { value: clipboard, configurable: true });
                }""",
                works,
            )
            page.locator("#recipe button.copy").first.click()
            page.wait_for_function(f"window.kintsugiSpace.copyState() === '{state}'")
            assert note in page.locator("#copy-state").inner_text()
            assert call(page, "copied()").startswith("--solution 0")
            if works:
                assert page.evaluate("window.taken").startswith("--solution 0")
        assert errors == []


def test_chromium_choosing_a_move_bends_the_lit_path(pages):
    with opened(pages[1]) as (page, errors):
        call(page, "select(0)")
        moves = call(page, "evidence()")["moves"]
        accepted = next(i for i, move in enumerate(moves) if move["style"] == "accepted")
        call(page, f"chooseMove({accepted})")
        bend = call(page, "bend()")
        assert bend["mode"] == "fixed" and bend["result"] == "5d7dce756cba5e8daf93c2e26a83735e"
        # No kernel of the file binds NumLoadsCoalescedA = 2: the lit cell is marked instead.
        assert bend["cells"] == [
            {
                "field": "solution/NumLoadsCoalescedA",
                "before": "1",
                "after": "2",
                "drawn": False,
                "marked": True,
            }
        ]
        witness = page.locator("#witness").inner_text()
        assert (
            "NumLoadsCoalescedA 1 → 2" in witness and "5d7dce756cba5e8daf93c2e26a83735e" in witness
        )
        # A released move draws its companions too, from the oracle's own closure.
        released = next(
            i
            for i, move in enumerate(moves)
            if move["style"] == "released" and move["pins"] == {"mi/MIWaveTile": [2, 8]}
        )
        call(page, f"chooseMove({released})")
        bend = call(page, "bend()")
        fields = {cell["field"]: cell for cell in bend["cells"]}
        assert bend["mode"] == "released"
        assert {"solution/VectorWidthA", "solution/StoreVectorWidth"} <= set(fields)
        assert fields["solution/VectorWidthA"]["after"] == "2"
        # Slot 1 binds VectorWidthA = 2, so that value has its own cell to bend to.
        assert fields["solution/VectorWidthA"]["drawn"] is True
        # A refused request bends nothing.
        refused = next(i for i, move in enumerate(moves) if move["style"] == "refused")
        call(page, f"chooseMove({refused})")
        assert call(page, "bend()") is None
        call(page, f"chooseMove({refused})")  # choosing it again lets it go
        assert call(page, "bend()") is None and page.locator("#recipe").count() == 0
        assert errors == []


def test_chromium_move_rows_answer_the_keyboard(pages):
    with opened(pages[1]) as (page, errors):
        call(page, "select(0)")
        rows = page.locator("#evidence .move")
        assert rows.first.get_attribute("role") == "button"
        assert rows.first.get_attribute("tabindex") == "0"
        rows.nth(1).focus()
        page.keyboard.press("Enter")
        assert page.locator("#evidence .move.chosen").count() == 1
        chosen = page.locator("#evidence .move.chosen")
        assert chosen.get_attribute("aria-pressed") == "true"
        assert chosen.get_attribute("data-index") == "1"
        page.keyboard.press(" ")
        assert page.locator("#evidence .move.chosen").count() == 0
        assert errors == []


def test_chromium_measurements_sit_on_their_comparison(pages):
    with opened(pages[0]) as (page, errors):
        call(page, "open(2)")
        call(page, "select(0, 0)")
        found = call(page, "evidence()")
        assert sorted(item["text"] for item in found["measurements"]) == [
            "+8.00% (loss) · preview, not a measurement",
            "-8.00% (win) · preview, not a measurement",
        ]
        # Fixture timings are previews: no run happened, so nothing is said about runtime.
        assert found["runtime"] == []
        assert {move["style"] for move in found["moves"]} == {"accepted"}
        assert all(move["row"] == 0 for move in found["moves"])
        text = page.locator("#evidence").inner_text()
        assert "preview" in text and "100.0 µs → 92.0 µs" in text
        call(page, "select(1, 1)")
        found = call(page, "evidence()")
        assert {move["style"] for move in found["moves"]} == {"accepted", "refused"}
        assert errors == []


def test_chromium_a_selected_row_keeps_only_its_own_launch_moves(pages):
    with opened(pages[2]) as (page, errors):
        call(page, "select(0)")
        rows = sorted(move["row"] for move in call(page, "evidence()")["moves"])
        assert rows == [0, 0, 2]
        call(page, "select(0, 0)")
        assert sorted(move["row"] for move in call(page, "evidence()")["moves"]) == [0, 0]
        call(page, "select(0, 2)")
        (only,) = call(page, "evidence()")["moves"]
        assert only["row"] == 2 and only["pins"] == {"launch/GlobalSplitU": 4}
        assert "row 2" in page.locator("#evidence .move").inner_text()
        assert errors == []


def test_chromium_lists_unbound_facts_as_text(pages):
    with opened(pages[0]) as (page, errors):
        assert page.locator("#unbound").is_hidden()
        call(page, "open(1)")
        assert page.locator("#unbound").is_visible()
        assert "8 unbound facts" in page.locator("#unbound-head").inner_text()
        page.locator("#unbound summary").click()
        text = page.locator("#unbound-list").inner_text()
        assert "no witness section holds this logic file" in text and "GlobalSplitU 2 → 1" in text
        assert "window.pwned=1" in text  # shown as text, never run
        assert page.evaluate("window.pwned") is None
        call(page, "select(0)")
        assert call(page, "evidence()")["moves"] == []
        assert "none asked in this page" in page.locator("#witness").inner_text()
        assert errors == []


def test_chromium_rule_overlay_explains_a_field_and_a_refusal(pages):
    with opened(pages[0]) as (page, errors):
        call(page, "select(0, 0)")
        assert call(page, "overlay(false)") is None
        call(page, "overlay(true)")
        text = call(page, "focusField('solution/DepthU')")
        assert "Rules naming DepthU" in text and "SolutionStructs/Solution.py" in text
        assert call(page, "related()")
        found = call(page, "evidence()")
        lds = next(
            move["id"]
            for move in found["moves"]
            if move["style"] == "refused" and "bytes of LDS" in " ".join(move["reasons"])
        )
        why = call(page, f"focusRecord('{lds}')")
        # A saved plan keeps only the text: its rules are a labelled message match.
        assert why.startswith("Why refused") and "Matched by message text: a hint" in why
        text = call(page, "focusField('mi/MIWaveTile')")
        assert "changing MIWaveTile changed:" in text and "MacroTile0" in text
        page.locator("#overlay").uncheck()
        assert page.locator("#rules").is_hidden() and call(page, "related()") == []
        assert errors == []


def test_chromium_draws_the_oracle_queries_without_any_evidence(pages):
    with opened(pages[1]) as (page, errors):
        call(page, "select(0)")
        found = call(page, "evidence()")
        assert found["records"] == 0
        styles = {}
        for move in found["moves"]:
            styles[move["style"]] = styles.get(move["style"], 0) + 1
        assert styles == QUERY_STYLES
        assert all(move["query"] for move in found["moves"])
        for style, count in QUERY_STYLES.items():
            assert page.locator(f"#evidence .move.{style}").count() == count
        witness = page.locator("#witness").inner_text()
        assert "1 legal, 12 refused, 3 normalized, 1 indeterminate, 10 released" in witness
        # Only the accepted request and the released companions are certified moves.
        for move in found["moves"]:
            assert move["recipe"] == (move["style"] in ("accepted", "released")), move
        index = next(i for i, move in enumerate(found["moves"]) if move["style"] == "accepted")
        recipe = call(page, f"chooseMove({index})")
        assert "--solution 0" in recipe and "--set NumLoadsCoalescedA=2" in recipe
        released = next(
            i
            for i, move in enumerate(found["moves"])
            if move["style"] == "released" and move["pins"] == {"mi/MIWaveTile": [2, 8]}
        )
        recipe = call(page, f"chooseMove({released})")
        assert "--set MIWaveTile=[2,8]" in recipe and "--set VectorWidthA=2" in recipe
        for style, note in (
            ("normalized", "normalized this request to another value"),
            ("indeterminate", "reached no decision"),
            ("refused", "a refused request applies nothing"),
        ):
            index = next(i for i, move in enumerate(found["moves"]) if move["style"] == style)
            assert note in call(page, f"chooseMove({index})")
        assert errors == []


def test_chromium_explains_a_refusal_by_its_recorded_call_site(pages):
    with opened(pages[1]) as (page, errors):
        call(page, "select(0)")
        moves = call(page, "evidence()")["moves"]
        call(page, "overlay(true)")
        lds = next(
            i
            for i, move in enumerate(moves)
            if move["style"] == "refused" and move["pins"] == {"solution/PrefetchGlobalRead": 3}
        )
        call(page, f"chooseMove({lds})")
        why = page.locator("#rules").inner_text()
        assert why.startswith("Why refused: PrefetchGlobalRead = 3")
        assert "recorded reject() call site" in why and "a hint" not in why
        assert "SolutionStructs/Solution.py:8779 depthUIteration" in why
        # No rule recorded and none invented.
        empty = next(i for i, move in enumerate(moves) if move["style"] == "indeterminate")
        call(page, f"chooseMove({empty})")
        assert page.locator("#rules").inner_text().startswith("Why indeterminate")
        assert "recorded no rule" in page.locator("#rules").inner_text()
        assert errors == []
