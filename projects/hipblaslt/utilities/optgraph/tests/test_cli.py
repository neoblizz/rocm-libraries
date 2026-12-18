# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from ..__main__ import main
from ..contracts import (
    SchemaError,
    decode,
    edit_id,
    encode,
    sha256,
    validate_edits,
    validate_scores,
)
from ..ranking import rank
from ..verify import MockVerifier, measure


def canonical(row):
    return dict(row, id=edit_id(row))


def edit(number, before=2, after=1, rows=16, param="GlobalSplitU"):
    direction = (
        "change" if param == "WorkGroupMapping" else ("removal" if after == 1 else "addition")
    )
    return canonical(
        dict(
            solution_index=number,
            solution_name="incumbent",
            kernel_name="kernel",
            problem=dict(m=rows, n=64, k=1024, batch=1),
            param=param,
            direction=direction,
            legal=True,
            reject_reasons=[],
            derived_changes={},
            runtime_expressible=True,
            code_object_sha256=None,
            active_signature="a" * 64,
            **{"from": before, "to": after},
        )
    )


def documents(*edits):
    plan = dict(
        schema="optgraph.edits/1",
        arch="gfx942",
        edits=list(edits),
        equivalence=[],
        source=dict(
            logic_file="fixtures/logic.yaml", logic_sha256="a" * 64, tensilelite_git="b" * 40
        ),
    )
    backend = "origami-analytical"
    scores = dict(
        schema="optgraph.scores/1",
        backends={backend: dict(kind="analytical", eval_ms_median=0.01, accuracy_ref="fixture")},
        scores=[
            dict(
                edit_id=row["id"],
                backend=backend,
                base_us=10,
                edit_us=11,
                predicted_delta_pct=10,
                status="ok",
                detail="",
            )
            for row in edits
        ],
    )
    return plan, scores


def logical_documents(proposal):
    plan, scores = documents(proposal)
    source = plan["source"]
    source.update(edit_id_scheme="logic-row-v1", tensilelite_dirty=False)
    proposal["exact_index"] = 7
    identifier = edit_id(proposal, source)
    proposal["id"] = scores["scores"][0]["edit_id"] = identifier
    scores["provenance"] = dict(
        input_sha256=sha256(encode(plan)),
        logic_sha256=source["logic_sha256"],
        tensilelite_git=source["tensilelite_git"],
        edit_id_scheme=source["edit_id_scheme"],
        hardware={"arch": plan["arch"], "N_CU": 304},
        requested_backends=["origami-analytical"],
        origami_source_hash="sha256:" + "a" * 64,
        scorer_source_hash="sha256:" + "b" * 64,
    )
    return plan, scores


def inputs(folder, *edits):
    arguments = []
    for name, data in zip(("edits", "scores"), documents(*edits)):
        path = folder / f"{name}.json"
        path.write_bytes(encode(data))
        arguments.extend(["--" + name, str(path)])
    return arguments


def samples(edited, bitwise=None):
    return dict(pairs_us=[dict(S=100, T=edited) for _ in range(5)], bitwise_ok=bitwise)


def test_structural_queue_and_exclusions():
    rows = [
        edit(1, 4, rows=1),
        edit(3),
        edit(2),
        edit(4, rows=2),
        edit(5, 1, 2),
        edit(6, param="WorkGroupMapping"),
        canonical(dict(edit(7), legal=False)),
        canonical(dict(edit(8), runtime_expressible=False)),
    ]
    plan, scores = documents(*rows)
    validate_scores(scores, validate_edits(plan))
    scores["scores"][1].update(edit_us=5, predicted_delta_pct=-50)
    candidates, ids = rank(rows, scores["scores"])
    assert ids == [
        rows[3]["id"],
        *sorted([rows[1]["id"], rows[2]["id"]]),
        rows[0]["id"],
        rows[5]["id"],
    ]
    assert candidates[1]["expected_delta_pct"] == -50
    assert candidates[4]["scores"] and candidates[4]["excluded"]
    assert rank(rows, scores["scores"], True)[1] == ids + [rows[4]["id"]]
    assert rank(rows, [dict(score, status="unsupported") for score in scores["scores"]])[1] == ids
    assert rank(rows, [])[1] == ids


def test_projection_is_not_a_forecast_or_gate():
    removal = edit(4)
    unsupported = dict(
        edit_id=removal["id"], backend="formocast", status="unsupported", predicted_delta_pct=None
    )
    projection = dict(unsupported, backend="origami-analytical", status="ok", predicted_delta_pct=0)
    for scores in ([unsupported], [projection, unsupported]):
        candidates, queue = rank([removal], scores)
        assert queue == [removal["id"]]
        assert candidates[0]["expected_backend"] is candidates[0]["expected_delta_pct"] is None
    forecast = dict(unsupported, status="ok", predicted_delta_pct=20)
    for scores in ([projection, forecast], [forecast, projection]):
        candidates, queue = rank([removal], scores)
        assert queue == [removal["id"]]
        assert candidates[0]["expected_backend"] == "formocast"
        assert candidates[0]["expected_delta_pct"] == 20
        assert candidates[0]["expected_validation"] == "unvalidated"


@pytest.mark.parametrize("failure", [SystemExit(-1), KeyError("non-logic YAML")])
def test_logic_adapter_errors_are_reports(tmp_path, capsys, monkeypatch, failure):
    def fail(path):
        raise failure

    from types import SimpleNamespace

    monkeypatch.setitem(sys.modules, "tensilelite.OptGraph", SimpleNamespace(enumerate_edits=fail))
    assert main(["plan", "--logic", str(tmp_path / "bad.yml"), "--json"]) == 2
    output = json.loads(capsys.readouterr().out)
    assert output["exit_code"] == 2 and output["schema"] == "optgraph.report/1"


@pytest.mark.parametrize(
    "key,value",
    [("solution_index", True), ("direction", "addition"), ("id", "bad"), ("legal", 1), ("to", 2)],
)
def test_invalid_edit(key, value):
    modified = dict(edit(1), **{key: value})
    plan, _ = documents(modified if key == "id" else canonical(modified))
    with pytest.raises(SchemaError):
        validate_edits(plan)


def test_duplicate_or_unlinked_data():
    plan, scores = documents(edit(1), edit(1))
    with pytest.raises(SchemaError):
        validate_edits(plan)
    with pytest.raises(SchemaError):
        validate_scores(scores, {edit(2)["id"]})
    with pytest.raises(SchemaError):
        validate_scores(scores, {edit(1)["id"]})
    with pytest.raises(SchemaError):
        decode(b'{"id": 1, "id": 2}')
    with pytest.raises(SchemaError):
        decode(b'{"field": 1e400}')
    with pytest.raises(SchemaError):
        validate_edits(documents(dict(edit(1), kernel_name="other"))[0])


def test_inconsistent_or_missing_score():
    plan, scores = documents(edit(1), edit(2))
    ids = validate_edits(plan)
    for rows in ([], scores["scores"][:1]):
        with pytest.raises(SchemaError, match="coverage"):
            validate_scores(dict(scores, scores=rows), ids)
    scores["scores"][0]["predicted_delta_pct"] = -50
    with pytest.raises(SchemaError, match="endpoints"):
        validate_scores(scores, ids)


def test_logical_ids_and_score_binding(tmp_path, capsys):
    proposal = edit(17, 4)
    plan, scores = logical_documents(proposal)
    identifier = sha256(
        encode(
            {
                "logic_sha256": "a" * 64,
                "exact_index": 7,
                "solution_index": 17,
                "param": "GlobalSplitU",
                "from": 4,
                "to": 1,
            }
        )
    )
    assert validate_edits(plan) == {identifier}
    edits_path, scores_path = tmp_path / "plan.json", tmp_path / "scored.json"
    args = ["rank", "--edits", str(edits_path), "--scores", str(scores_path), "--json"]
    edits_path.write_bytes(encode(plan))
    scores_path.write_bytes(encode(scores))
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["score_provenance"] == scores["provenance"]
    for name, value in (
        ("input_sha256", "d" * 64),
        ("logic_sha256", "f" * 64),
        ("tensilelite_git", "c" * 40),
        ("hardware", {"arch": "gfx950"}),
        ("edit_id_scheme", None),
        ("origami_source_hash", "unknown"),
        ("scorer_source_hash", "sha256:"),
        ("requested_backends", ["formocast"]),
    ):
        modified = dict(scores["provenance"], **{name: value})
        scores_path.write_bytes(encode(dict(scores, provenance=modified)))
        assert main(args) == 5
    scores_path.write_bytes(encode(scores))
    proposal["code_object_sha256"] = "e" * 64
    assert validate_edits(plan) == {identifier}
    edits_path.write_bytes(encode(plan))
    assert main(args) == 5
    del scores["provenance"]
    scores_path.write_bytes(encode(scores))
    assert main(args) == 5
    proposal["exact_index"] = 8
    with pytest.raises(SchemaError, match="canonical edit"):
        validate_edits(plan)
    for scheme in (None, "", "logic-row-v2"):
        with pytest.raises(SchemaError, match="unknown edit ID"):
            validate_edits(dict(plan, edits=[], source=dict(plan["source"], edit_id_scheme=scheme)))


@pytest.mark.parametrize(
    "elapsed,bitwise,decision",
    [
        (97, None, "win"),
        (101, True, "unresolved"),
        (99, None, "unresolved"),
        (120, True, "loss"),
        (90, False, "loss"),
    ],
)
def test_mock_decision(elapsed, bitwise, decision):
    case = samples(elapsed, bitwise)
    case["pairs_us"][0]["T"] += 0.5
    record = MockVerifier(dict(schema="optgraph.mock/1", cases={edit(1)["id"]: case})).verify(
        edit(1)
    )
    assert record["decision"] == decision
    assert record["t_median_us"] == elapsed
    assert record["ln_ratio"] == math.log(elapsed / 100)
    assert record["sd_log"]["T"] > 0


def test_log_sd_rounds_variance_before_sqrt():
    """Both arms distinguish the Python 3.10 and 3.12 statistics.stdev algorithms."""
    baseline = (10, 10.1, 10.2, 10.1, 10)
    edited = (8, 8.1, 8.2, 8.4, 8.6)
    pairs = [dict(S=before, T=after) for before, after in zip(baseline, edited)]
    record = measure({"noise_floor_pct": 1.0}, pairs)
    assert record["sd_log"]["S"].hex() == "0x1.0fa50076cf88ap-7"
    assert record["sd_log"]["T"].hex() == "0x1.db65e5f518542p-6"
    assert record["dispersion_log"].hex() == "0x1.ee6b7b1bf7658p-6"
    assert record["decision"] == "win"


@pytest.mark.parametrize("arm", ["S", "T"])
def test_noisy_median_not_a_win(arm):
    case = samples(97)
    case["pairs_us"][0][arm] = 900
    record = MockVerifier(dict(schema="optgraph.mock/1", cases={}, default=case)).verify(edit(1))
    assert record["ln_ratio"] == math.log(97 / 100)
    assert record["dispersion_log"] > abs(record["ln_ratio"])
    assert record["decision"] == "unresolved"


def test_reproducible_dry_run_and_previews_only(tmp_path):
    rows = (edit(1), edit(2), edit(3), edit(4, 1, 2))
    fixture = dict(
        schema="optgraph.mock/1",
        cases={row["id"]: samples(elapsed) for row, elapsed in zip(rows, (95, 120, 100, 80))},
    )
    mock = tmp_path / "mock.json"
    mock.write_bytes(encode(fixture))
    output = tmp_path / "never.csv"
    args = [
        sys.executable,
        "-B",
        "-m",
        "optgraph",
        "run",
        *inputs(tmp_path, *rows),
        "--dry-run",
        "--json",
        "--explain",
        "--mock-fixture",
        str(mock),
        "--overlay",
        str(output),
    ]
    runs = [
        subprocess.check_output(args, cwd=Path(__file__).resolve().parents[2]) for _ in range(2)
    ]
    report = decode(runs[0])
    assert runs[0] == runs[1] == encode(report)
    assert report["exit_code"] == 0 and len(report["candidates"]) == 4
    assert {record["edit_id"]: record["decision"] for record in report["previews"]} == {
        row["id"]: decision for row, decision in zip(rows, ["win", "loss", "unresolved"])
    }
    assert report["verification"] == report["emitted"] == []
    assert not output.exists()


def test_stages_and_saved_report(tmp_path, capsys):
    args = inputs(tmp_path, edit(1, 4, 2, param="WorkGroupMapping"))
    output = tmp_path / "output.json"
    for command, kind in (
        ("plan", "edits"),
        ("score", "scores"),
        ("rank", "report"),
        ("verify", "report"),
    ):
        assert (
            main(
                [
                    command,
                    *(args[:2] if command == "plan" else args),
                    "--dry-run",
                    "--output",
                    str(output),
                ]
            )
            == 0
        )
        report = decode(output.read_bytes())
        assert report["schema"] == "optgraph." + kind + "/1"
    assert report["emitted"] == []
    capsys.readouterr()
    assert main(["emit", "--report", str(output), "--json"]) == 3
    emitted = json.loads(capsys.readouterr().out)["emitted"]
    assert emitted == []
    assert main(["emit", "--report", str(output), "--dry-run"]) == 0
    assert main(["emit", "--report", str(output), "--overlay", str(tmp_path / "fake.csv")]) == 3
    assert not (tmp_path / "fake.csv").exists()
    report["previews"][0]["t_median_us"] = 1
    output.write_bytes(encode(report))
    assert main(["emit", "--report", str(output)]) == 5


def test_exit_codes(tmp_path, capsys):
    args = inputs(tmp_path, edit(1))
    assert main(["run", *args, "--verifier", "compile-bench"]) == 4
    assert main(["run", *args, "--verifier", "mock"]) == 3
    for invalid in ("0", "-1", "100", "nan"):
        assert main(["run", *args, "--dry-run", "--noise-floor-pct", invalid]) == 2
    assert main(["run", *args, "--dry-run", "--verifier", "bench"]) == 2
    assert main(["run", *args]) == 2
    assert main(["run", *inputs(tmp_path, edit(2, 1, 2)), "--dry-run"]) == 3
    Path(args[1]).write_text("{}")
    capsys.readouterr()
    assert main(["rank", *args, "--json"]) == 5
    assert json.loads(capsys.readouterr().out)["exit_code"] == 5
    Path(args[1]).write_text("{")
    assert main(["rank", *args]) == 2


def test_eight_lanes_partition_without_substitution(tmp_path, capsys):
    rows = [edit(number) for number in range(19)]
    args = inputs(tmp_path, *rows)
    for lane in range(8):
        assert main(["run", *args, "--dry-run", "--json", "--lane", f"{lane}/8"]) == 0
        report = json.loads(capsys.readouterr().out)
        assert [row["edit_id"] for row in report["previews"]] == report["ranking"][lane::8]
    assert main(["run", *args, "--dry-run", "--lane", "8/8"]) == 2
