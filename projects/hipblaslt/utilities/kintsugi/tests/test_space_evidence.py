# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Saved reports, structure plans and receipts become evidence, without loss and without witnesses."""

import base64
import json
from copy import deepcopy
from pathlib import Path

import pytest
from tensilelite.Kintsugi.space import evidence as records
from tensilelite.Kintsugi.space.schema import (
    identity,
    pack_integers,
    row_index,
    row_key,
    untyped,
    validate,
    witness_ids,
)

from .. import bench_runner
from ..schema import SchemaError, edit_id, encode, report_digest, sha256
from ..space import collect, imports, reader
from ..structure import candidate_id
from .space_cases import FIXTURE, FIXTURES, activated, kintsugi, requires_generator

EXAMPLE = Path(__file__).with_name("fixtures") / "viz" / "example.json"
QUERIES = FIXTURES / "phase3_queries_gfx942.json"


@pytest.fixture(scope="module")
def document(tmp_path_factory):
    requires_generator()
    return activated(FIXTURE, tmp_path_factory.mktemp("evidence"))


@pytest.fixture(scope="module")
def report():
    return json.loads(EXAMPLE.read_bytes())


def matching(document, report):
    """The fixture's witnesses as the logic file the example report was planned from.

    The example names a synthetic logic file with two kernels and two exact rows, row 0 of
    slot 0 and row 1 of slot 1, like the fixture's. Its digest, architecture and the
    problem sizes of its rows are written into the section, so every part of a fact's
    identity really agrees: nothing binds merely because a check was left out.
    """
    renamed = deepcopy(document)
    section = renamed["witnesses"][0]
    section["source"]["logic_sha256"] = report["source"]["logic_sha256"]
    context = section["context"]
    context["arch"] = report["arch"]
    # A file of that architecture has its own context, and so its own witness identifiers.
    fields = {key: value for key, value in context.items() if key not in ("id", "target")}
    context["id"] = identity("context", fields)
    sizes = {}
    for row in report["candidates"]:
        edit = row["edit"]
        problem = edit["problem"]
        sizes[edit["exact_index"]] = [problem[name] for name in imports.KEY_DIMENSIONS]
    assert sorted(sizes) == [0, 1]
    columns = zip(*(sizes[row] for row in sorted(sizes)))
    section["rows"]["sizes"] = [base64.b64encode(pack_integers(c)).decode() for c in columns]
    section["ids"] = witness_ids(section)
    validate(renamed)
    index = row_index(section)
    assert index["slot"] == [0, 1]
    assert [row_key(index, row) for row in (0, 1)] == [sizes[0], sizes[1]]
    return renamed


def resealed(report):
    """A changed report with its checksum recomputed, as a later run would save it."""
    report["report_sha256"] = report_digest(report)
    return report


@pytest.fixture
def unchecked(monkeypatch):
    """Bind a hand-changed report without its replay, which a changed plan fails.

    The binding is what such a test is about; ``test_a_changed_report_is_refused`` shows
    the real check refuses the same reports.
    """
    monkeypatch.setattr(imports, "check_report", lambda report: None)


def by_kind(document, kind):
    return [item for item in document["evidence"] if item["kind"] == kind]


def test_the_example_report_imports_without_loss(document, report):
    space = matching(document, report)
    before = records.frozen(space)
    attached = imports.import_all(space, reports=[(report, "r" * 64)])
    validate(attached)
    assert records.frozen(attached) == before  # no byte of catalog, witnesses or queries
    # The example's measurements came from the fixture verifier: previews, never runtime.
    assert records.summary(attached)["kinds"] == {
        "alias": 4,
        "forecast": 4,
        "measurement": 3,
        "move": 3,
        "refusal": 1,
    }
    for item in by_kind(attached, "measurement"):
        assert item["payload"]["preview"] is True and "preview" in item["payload"]["detail"]
        assert item["subject"]["base"]["device"] is None
    # Every candidate and measurement comes back from the evidence alone, in order.
    facts = imports.report_facts(attached)
    assert facts == {
        "candidates": report["candidates"],
        "measurements": report["measurements"],
        "unresolved": report["unresolved"],
    }
    # A legal edit is a launch move of its stored kernel, with its changes kept whole.
    for item in by_kind(attached, "move"):
        edit = item["payload"]["change"]
        assert edit["legal"] and item["subject"]["mode"] == "launch"
        assert item["subject"]["result"] == item["subject"]["base"]
        # A launch move changes one exact row's launch: it names that row.
        assert item["subject"]["row"] == edit["exact_index"]
        assert item["payload"]["changes"] == edit["derived_changes"]
        assert item["subject"]["pins"] == {"launch/" + edit["param"]: edit["to"]}
        assert item["payload"]["realization"] == ["launch_override"]
        recipe = item["payload"]["recipe"]
        assert recipe["realization"] == ["launch_override"]
        assert recipe["arguments"][-1] == f"--edit {edit['exact_index']}:{edit['param']}"
        assert recipe["operations"] == [
            {"op": "launch", "key": edit["param"], "value": edit["to"], "row": edit["exact_index"]}
        ]
        assert f"{edit['exact_index']}:{edit['param']}" in recipe["commands"][0]["shell"]
    # The one refused edit is a refusal with the generator's reasons, unchanged.
    (refusal,) = by_kind(attached, "refusal")
    (illegal,) = [row["edit"] for row in report["candidates"] if not row["edit"]["legal"]]
    assert refusal["payload"]["reasons"] == illegal["reject_reasons"]
    assert refusal["subject"]["row"] == illegal["exact_index"]
    # Every measurement sits on the comparison of its edit: stored launch against edited.
    moves = {item["payload"]["change"]["id"]: item for item in by_kind(attached, "move")}
    for item in by_kind(attached, "measurement"):
        saved = item["payload"]["measurement"]
        subject = item["subject"]
        edit = moves[saved["edit_id"]]["payload"]["change"]
        # Both launches are resolved: the stored value against the edited one.
        assert subject["base"]["launch"] == {"launch/" + edit["param"]: edit["from"]}
        assert subject["trial"]["launch"] == {"launch/" + edit["param"]: edit["to"]}
        assert subject["base"]["row"] == subject["trial"]["row"] == edit["exact_index"]
        problem = [edit["problem"][name] for name in imports.KEY_DIMENSIONS]
        assert subject["base"]["key"] == subject["trial"]["key"] == problem
        assert subject["base"]["witness"] == subject["trial"]["witness"]
        assert untyped(item["payload"]["base_us"]) == saved["baseline_median_us"]
        assert untyped(item["payload"]["trial_us"]) == saved["edited_median_us"]
    # Saved predictions become forecasts; only an ok one is a number.
    texts = sorted(records.forecast_text(item["payload"]) for item in by_kind(attached, "forecast"))
    expected = []
    for row in report["candidates"]:
        for prediction in row["predictions"]:
            delta = prediction["predicted_delta_pct"]
            expected.append(
                f"{delta:+.2f}%" if prediction["status"] == "ok" else prediction["detail"]
            )
    assert texts == sorted(expected)


def test_legacy_identifiers_resolve_both_ways(document, report):
    attached = imports.import_all(matching(document, report), reports=[(report, None)])
    saved = {row["edit"]["id"]: row["edit"] for row in report["candidates"]}
    found = imports.aliases(attached)
    assert {legacy for _, legacy in found} == set(saved)
    for (scheme, legacy), (subject, alias) in found.items():
        assert scheme == imports.ROW_SCHEME
        # Legacy identifier to subject ...
        assert imports.resolve(attached, scheme, legacy) == subject
        # ... and subject back to the legacy identifier, computed by the planner's own rule.
        assert (
            imports.legacy_id(attached, subject, scheme, row=alias["row"], before=alias["before"])
            == legacy
        )
        assert edit_id(saved[legacy], report["source"]) == legacy
    assert imports.resolve(attached, imports.ROW_SCHEME, "0" * 64) is None


def test_a_changed_report_is_refused(document, report):
    shifted = deepcopy(report)
    shifted["candidates"][0]["edit"]["exact_index"] = 1
    with pytest.raises(SchemaError):
        imports.import_report(matching(document, report), resealed(shifted))
    with pytest.raises(SchemaError, match="checksum"):
        imports.import_report(matching(document, report), dict(report, compute_units=304))


def test_a_report_of_another_logic_file_is_kept_unbound(document, report, unchecked):
    attached = imports.import_all(document, reports=[(report, None)])
    validate(attached)
    assert attached["witnesses"] is document["witnesses"]  # no witness is minted
    assert records.summary(attached)["kinds"] == {"unbound": 7}
    assert {item["payload"]["reason"] for item in imports.unbound(attached)} == {
        "no witness section holds this logic file",
        "the measured edit is not bound to a stored witness",
    }
    facts = imports.report_facts(attached)
    assert facts == {
        "candidates": report["candidates"],
        "measurements": report["measurements"],
        "unresolved": report["unresolved"],
    }
    # A row that selects another kernel binds nothing either.
    shifted = deepcopy(report)
    shifted["candidates"][0]["edit"]["exact_index"] = 1
    found = imports.import_report(matching(document, report), resealed(shifted))
    reasons = {item["payload"]["reason"] for item in found if item["kind"] == "unbound"}
    # Its measurement then has no comparison to sit on, and is kept unbound as well.
    assert reasons == {
        "exact row 1 does not select slot 0",
        "the measured edit is not bound to a stored witness",
    }


@pytest.mark.parametrize(
    "change, reason",
    [
        (lambda section: section["context"].update(arch="gfx950"), "no witness section holds"),
        (lambda section: section["context"].update(cu_count=80), "CUs, the witnesses 80"),
        (
            lambda section: section["source"].update(companions=[{"path": "x"}]),
            "companion files",
        ),
        (
            lambda section: section["rows"].update(
                sizes=[section["rows"]["sizes"][1], *section["rows"]["sizes"][1:]]
            ),
            "is not the problem 256x512x1x4096",
        ),
    ],
)
def test_every_part_of_a_facts_identity_must_agree(document, report, change, reason, unchecked):
    space = matching(document, report)
    change(space["witnesses"][0])
    shown = deepcopy(report)
    shown["compute_units"] = 304
    found = imports.import_report(space, resealed(shown))
    reasons = {item["payload"]["reason"] for item in found if item["kind"] == "unbound"}
    assert any(reason in text for text in reasons), reasons
    assert not [item for item in found if item["kind"] in ("move", "measurement")][:1] or (
        reason == "is not the problem 256x512x1x4096"
    )


def test_reports_rebuild_one_by_one_and_keep_unresolved_rows(document, report, unchecked):
    space = matching(document, report)
    other = deepcopy(report)
    other["unresolved"] = [{"exact_index": 7, "reasons": {"0": ["no solution"]}}]
    other["measurements"] = []
    resealed(other)
    attached = imports.import_all(space, reports=[(report, "a" * 64), (other, "b" * 64)])
    unresolved = [
        item for item in imports.unbound(attached) if "unresolved" in item["payload"]["fact"]
    ]
    assert [item["payload"]["fact"]["unresolved"] for item in unresolved] == other["unresolved"]
    with pytest.raises(ValueError, match="name one by its report_sha256"):
        imports.report_facts(attached)
    first = imports.report_facts(attached, report["report_sha256"])
    assert first["candidates"] == report["candidates"]
    assert first["measurements"] == report["measurements"]
    second = imports.report_facts(attached, other["report_sha256"])
    assert second == {
        "candidates": other["candidates"],
        "measurements": [],
        "unresolved": other["unresolved"],
    }


def receipt(measurement, edit, *, status="complete"):
    state = {
        "schema": "kintsugi.receipt/1",
        "edit_id": edit,
        "inputs_sha256": "1" * 64,
        "attempts": 1,
        "status": status,
        "record": dict(measurement, verifier="bench") if status == "complete" else None,
    }
    state["receipt_sha256"] = sha256(encode(state))
    return state


def test_receipts_join_the_comparison_their_edit_names(document, report, monkeypatch):
    measured = report["measurements"][0]
    edit = measured["edit_id"]
    # The receipt's record is replayed against the planned edit by the runner's own check.
    replayed = []

    def validate_record(record, planned, plan):
        assert record["edit_id"] == planned["id"] == edit
        replayed.append((record["edit_id"], planned["param"], sorted(plan)))

    monkeypatch.setattr(bench_runner, "validate_record", validate_record)
    other = deepcopy(measured)
    other["edit_id"] = "9" * 64
    attached = imports.import_all(
        matching(document, report),
        reports=[(report, None)],
        receipts=[
            (receipt(measured, edit), None),
            (receipt(other, "9" * 64), None),
            (receipt(measured, edit, status="in_progress"), None),
        ],
    )
    validate(attached)
    assert len(replayed) == 1 and replayed[0][0] == edit
    joined = [
        item
        for item in by_kind(attached, "measurement")
        if item["producer"]["name"] == "kintsugi-receipt"
    ]
    (from_receipt,) = joined
    (from_report,) = [
        item
        for item in by_kind(attached, "measurement")
        if item["payload"]["measurement"]["edit_id"] == edit and item is not from_receipt
    ]
    assert from_receipt["subject"] == from_report["subject"]
    assert from_receipt["payload"]["measurement"]["verifier"] == "bench"
    assert from_receipt["payload"]["preview"] is False
    # A timed bench run accepted both launches it ran.
    runs = {item["subject"]["id"]: item["payload"] for item in by_kind(attached, "runtime")}
    subject = from_receipt["subject"]
    assert set(runs) == {subject["base"]["id"], subject["trial"]["id"]}
    assert all(payload["accepted"] is True for payload in runs.values())
    assert untyped(runs[subject["trial"]["id"]]["median_us"]) == measured["edited_median_us"]
    reasons = sorted(item["payload"]["reason"] for item in imports.unbound(attached))
    assert reasons == [
        "no imported report names this edit",
        "the receipt holds no finished measurement",
    ]


def test_a_receipt_is_checked_whole(document, report, monkeypatch):
    measured = report["measurements"][0]
    edit = measured["edit_id"]
    space = imports.import_all(matching(document, report), reports=[(report, None)])
    # A record of another edit never attaches its timing under this envelope.
    with pytest.raises(SchemaError, match="expected a measurement for edit"):
        imports.import_receipt(space, receipt(measured, "9" * 64), reports=[report])
    broken = receipt(measured, edit)
    broken["attempts"] = 2
    with pytest.raises(ValueError, match="checksum"):
        imports.import_receipt(space, broken, reports=[report])
    # The runner's replay refuses a record its plan does not produce.

    def refuse(record, planned, plan):
        raise SchemaError("the record does not replay")

    monkeypatch.setattr(bench_runner, "validate_record", refuse)
    with pytest.raises(SchemaError, match="does not replay"):
        imports.import_receipt(space, receipt(measured, edit), reports=[report])


@pytest.fixture(scope="module")
def plan(tmp_path_factory):
    requires_generator()
    output = tmp_path_factory.mktemp("plan") / "structure.json"
    result = kintsugi("structure", "--logic", FIXTURE, "--no-forecast", "--output", output)
    assert result.returncode == 0, result.stderr.decode()
    return json.loads(output.read_bytes()), output


def test_structural_moves_keep_changes_closure_and_quantities(document, plan):
    structure, _ = plan
    attached = imports.import_all(document, structures=[(structure, None)])
    validate(attached)
    assert records.frozen(attached) == records.frozen(document)
    planned = {}
    for solution in structure["solutions"]:
        for parameter in solution["parameters"]:
            for candidate in parameter["candidates"]:
                planned[candidate["id"]] = (solution["solution_index"], parameter, candidate)
    found = imports.aliases(attached)
    assert {legacy for _, legacy in found} == set(planned)
    assert not imports.unbound(attached)
    moves = refusals = released = 0
    for (scheme, legacy), (subject, alias) in found.items():
        slot, parameter, candidate = planned[legacy]
        assert scheme == imports.SOLUTION_SCHEME and subject["slot"] == slot
        assert imports.resolve(attached, scheme, legacy) == subject
        assert imports.legacy_id(attached, subject, scheme, before=alias["before"]) == legacy
        assert (
            candidate_id(
                structure["source"]["logic_sha256"],
                slot,
                parameter["name"],
                parameter["stored"],
                candidate["to"],
            )
            == legacy
        )
        (item,) = [
            entry
            for entry in attached["evidence"]
            if entry["subject"] == subject and entry["kind"] in ("move", "refusal")
        ]
        if candidate["legal"] and candidate["pinned_reject_reasons"]:
            # The pinned request was refused; the generator chose companions again.
            released += 1
            assert item["kind"] == "move" and subject["mode"] == "released"
            assert item["payload"]["closure"] == candidate["closure"] != {}
            (fixed,) = [
                entry
                for entry in attached["evidence"]
                if entry["kind"] == "refusal"
                and entry["subject"]["slot"] == slot
                and entry["subject"]["pins"] == subject["pins"]
            ]
            assert fixed["payload"]["fixed"] is True
            assert fixed["payload"]["reasons"] == candidate["pinned_reject_reasons"]
            assert fixed["payload"].get("recipe") is None
        elif candidate["legal"]:
            moves += 1
            assert item["kind"] == "move" and subject["mode"] == "fixed"
        else:
            refusals += 1
            assert item["kind"] == "refusal"
            assert item["payload"]["reasons"] == candidate["reject_reasons"]
            assert item["payload"]["pinned_reasons"] == candidate["pinned_reject_reasons"]
            assert item["payload"].get("recipe") is None
        if item["kind"] == "move":
            assert subject["result"] is None  # the moved kernel is not a stored witness
            assert subject["row"] is None  # a compile-time move is kernel-wide
            for name in ("changes", "closure", "quantities", "removed", "kernel_changed"):
                assert item["payload"][name] == candidate[name]
            assert item["payload"]["realization"] == [
                "rebuild_kernel" if candidate["kernel_changed"] else "rebuild_library"
            ]
            recipe = item["payload"]["recipe"]
            assert recipe["arguments"][0] == f"--solution {slot}"
            # Every value the move changes is set, companions included.
            names = {*candidate["changes"], *candidate["closure"]}
            assert {line.split("=")[0][len("--set ") :] for line in recipe["arguments"][1:]} >= {
                parameter["name"]
            }
            assert len(recipe["arguments"]) - 1 == len(names - set(candidate["removed"]))
            shells = [command["shell"] for command in recipe["commands"]]
            assert "--diff" in shells[0] and shells[1].startswith("git apply --check")
    assert moves and refusals and released
    # MIWaveTile [2, 8] of slot 0 is the oracle's own released example (Phase 3 ``why``).
    miwt = [
        item
        for item in by_kind(attached, "move")
        if item["subject"]["slot"] == 0
        and untyped(item["subject"]["pins"].get("mi/MIWaveTile")) == [2, 8]
    ]
    (miwt,) = miwt
    assert miwt["subject"]["mode"] == "released"
    assert miwt["payload"]["closure"] == {"StoreVectorWidth": [4, 2], "VectorWidthA": [4, 2]}


def test_without_evidence_the_space_still_builds_and_lights(document, report, plan):
    structure, _ = plan
    attached = imports.import_all(
        matching(document, report), reports=[(report, None)], structures=[(structure, None)]
    )
    stripped = records.strip_evidence(attached)
    reader.validate(stripped)
    assert reader.light(stripped, 0, 0) == reader.light(matching(document, report), 0, 0)
    assert reader.load(json.dumps(attached).encode())["evidence"] == attached["evidence"]


def test_the_command_line_attaches_evidence(tmp_path, plan):
    requires_generator()
    _, saved = plan
    output = tmp_path / "space.json"
    result = kintsugi(
        "space", "evidence", "--logic", FIXTURE, "--report", EXAMPLE, "--structure", saved,
        "--reads", "--output", output,
    )  # fmt: skip
    assert result.returncode == 0, result.stderr.decode()
    document = json.loads(output.read_bytes())
    validate(document)
    kinds = records.summary(document)["kinds"]
    assert kinds["unbound"] == 7 and kinds["reads"] == 2 and kinds["move"] and kinds["refusal"]
    assert b"evidence records" in result.stdout
    page = tmp_path / "space.html"
    result = kintsugi(
        "space", "export", "--logic", FIXTURE, "--report", EXAMPLE, "--output", page, "--json"
    )
    assert result.returncode == 0, result.stderr.decode()
    summary = json.loads(result.stdout)
    assert summary["evidence"][0]["kinds"] == {"unbound": 7} and summary["origami"] == []
    plain = kintsugi("space", "export", "--logic", FIXTURE, "--output", page, "--json")
    assert "evidence" not in json.loads(plain.stdout)
    wrong = kintsugi("space", "evidence", "--logic", FIXTURE, "--report", saved)
    assert wrong.returncode == 5 and b"expected kintsugi.report/1" in wrong.stderr
    same = kintsugi("space", "evidence", "--logic", FIXTURE, "--score-origami", "--compare", "1:1")
    assert same.returncode != 0 and b"two different kernels" in same.stderr
    # --compare and --origami say what to score: without --score-origami they are refused.
    for option in (("--compare", "0:1"), ("--origami", str(tmp_path))):
        loose = kintsugi("space", "evidence", "--logic", FIXTURE, *option)
        assert loose.returncode != 0 and b"only with --score-origami" in loose.stderr


def test_the_command_line_attaches_phase3_queries_and_report_arrays(tmp_path):
    requires_generator()
    queries = json.loads(QUERIES.read_bytes())
    saved = tmp_path / "queries.json"
    saved.write_text(json.dumps(queries))
    output = tmp_path / "space.json"
    result = kintsugi(
        "space", "evidence", "--logic", FIXTURE, "--query", saved, "--output", output
    )  # fmt: skip
    assert result.returncode == 0, result.stderr.decode()
    document = json.loads(output.read_bytes())
    validate(document)
    # The oracle's queries are kept byte for byte and read back as its requests.
    assert json.dumps(document["queries"], sort_keys=True) == json.dumps(queries, sort_keys=True)
    assert len(records.query_requests(document)) == 18
    # A query of another kernel's witness, or a tampered one, is refused.
    broken = deepcopy(queries)
    broken[0]["base"]["witness"] = "0" * 32
    saved.write_text(json.dumps(broken))
    refused = kintsugi("space", "evidence", "--logic", FIXTURE, "--query", saved)
    assert refused.returncode != 0 and b"Traceback" not in refused.stderr
    # A saved array of reports reads like the reports one by one.
    many = tmp_path / "reports.json"
    many.write_text(json.dumps([json.loads(EXAMPLE.read_bytes())]))
    result = kintsugi("space", "evidence", "--logic", FIXTURE, "--report", many, "--output", output)
    assert result.returncode == 0, result.stderr.decode()
    assert records.summary(json.loads(output.read_bytes()))["kinds"] == {"unbound": 7}


def test_requests_name_the_kinds_they_load():
    assert collect.parse_compare("0:1") == (0, 1, None)
    assert collect.parse_compare("3:2:7") == (3, 2, 7)
    for text in ("0", "a:b", "0:1:2:3", "1:1"):
        with pytest.raises(ValueError):
            collect.parse_compare(text)


def test_influence_edges_cover_the_launch_couplings_of_the_runtime_graph():
    """G5: every coupling the runtime graph draws starts from a quantity the space reaches."""
    import inspect

    from tensilelite.Kintsugi.space.gates import KERNEL_QUANTITIES

    from ..graph import COUPLINGS, KERNEL_COUPLINGS, SPLIT, _geometry, _workspace

    assert set(KERNEL_COUPLINGS) == set(KERNEL_QUANTITIES)
    problem = {"m": 1000, "n": 3000, "k": 4096, "batch": 2}
    config = {"MacroTile0": 128, "MacroTile1": 256, "DepthU": 64}
    one = _geometry(problem, config, {}, 1, 304)
    for name, effects in KERNEL_COUPLINGS.items():
        changed = _geometry(problem, dict(config, **{name: config[name] * 2}), {}, 1, 304)
        for quantity, effect in effects.items():
            assert (changed[quantity] != one[quantity]) == (effect != "orders"), (name, quantity)
    # Every declared effect of the split is accounted for, the workspace through
    # ``_workspace``, which is where the graph computes it.
    effects = COUPLINGS[SPLIT]
    split = _geometry(problem, config, {}, 4, 304)
    measured = {
        quantity: (split[quantity], one[quantity]) for quantity in effects if quantity in one
    }
    measured["split_workspace"] = (_workspace(problem, 4, 4), _workspace(problem, 4, 1))
    assert set(measured) == set(effects)
    for quantity, (after, before) in measured.items():
        assert after != before, quantity
    assert measured["split_workspace"] == (1000 * 3000 * 2 * 4 * 4, 0)
    # Mapping orders the tiles of the grid. graph.py models no tile order, so what is
    # checkable is that no count it computes can depend on the mapping: ``_geometry``
    # takes no mapping input, and the tile grid is the same however tiles are ordered.
    assert set(COUPLINGS["WorkGroupMapping"]) == {"tile_grid"}
    assert set(COUPLINGS["WorkGroupMapping"].values()) == {"orders"}
    assert "WorkGroupMapping" not in inspect.signature(_geometry).parameters
    mapped = _geometry(problem, dict(config, WorkGroupMapping=8), {}, 1, 304)
    assert mapped["tile_grid"] == one["tile_grid"] and mapped["tiles"] == one["tiles"]
