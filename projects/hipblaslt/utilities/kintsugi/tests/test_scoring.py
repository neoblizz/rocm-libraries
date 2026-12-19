# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

import subprocess
from types import SimpleNamespace

import pytest

from ..schema import SchemaError, encode
from ..scoring import ORIGAMI_INPUT, ORIGAMI_OUTPUT, OrigamiScorer, scorer, validate_predictions
from .cases import candidates, edit, predictions


def response_bytes(result):
    return encode(
        dict(
            schema=ORIGAMI_OUTPUT,
            scores=result["predictions"],
            backends=result["backends"],
            provenance=result["provenance"],
        )
    )


def test_scorer_translates_only_the_wire_documents(monkeypatch, tmp_path):
    plan = candidates(edit())
    original = encode(plan)
    expected = predictions(plan)

    def score(command, *, input, capture_output):
        assert command == ["test-scorer", "--backend", "all", "--repo-root", str(tmp_path)]
        assert capture_output and input == encode(dict(plan, schema=ORIGAMI_INPUT))
        raw = {"origami-analytical": dict(kind="analytical", accuracy_ref="unused")}
        return subprocess.CompletedProcess(
            command, 0, stdout=response_bytes(dict(expected, backends=raw))
        )

    monkeypatch.setattr(subprocess, "run", score)
    assert OrigamiScorer("test-scorer", repo_root=tmp_path).predict(plan) == expected
    assert encode(plan) == original
    assert expected["plan_sha256"] != expected["provenance"]["input_sha256"]


def test_resolve_logic_from_the_checkout_not_the_install_directory(tmp_path, monkeypatch):
    checkout = tmp_path / "checkout"
    logic = checkout / "logic" / "problem.yaml"
    logic.parent.mkdir(parents=True)
    (checkout / ".git").touch()
    args = SimpleNamespace(scorer="origami-score", backend="all")
    monkeypatch.chdir(logic.parent)
    assert scorer(args).repo_root == checkout
    monkeypatch.chdir(tmp_path)
    args.logic = logic
    assert scorer(args).repo_root == checkout


@pytest.mark.parametrize("modeled", [None, 0, -1, 38.0, True, "38", 304, 38])
def test_only_predict_for_the_planned_cu_count(monkeypatch, modeled):
    plan = dict(candidates(edit()), compute_units=38)
    result = predictions(plan)
    if modeled is not None:
        result["provenance"]["hardware"]["N_CU"] = modeled

    def score(command, **kwargs):
        return subprocess.CompletedProcess(command, 0, stdout=response_bytes(result))

    monkeypatch.setattr(subprocess, "run", score)
    fresh = OrigamiScorer().predict(plan)
    validate_predictions(fresh, plan)
    if type(modeled) is int and modeled == 38:
        assert fresh == result
    else:
        row = fresh["predictions"][0]
        assert row["status"] == "unsupported" and "CU count" in row["detail"]
        assert row["base_us"] is row["edit_us"] is row["predicted_delta_pct"] is None
        with pytest.raises(SchemaError, match="CU count"):
            validate_predictions(result, plan)


def test_preserve_scorer_explanation_for_unknown_device(monkeypatch):
    plan = dict(candidates(edit()), compute_units=38)
    result = predictions(plan)
    result["provenance"]["hardware"]["supported"] = False
    result["predictions"][0].update(
        status="unsupported",
        detail="no device model",
        base_us=None,
        edit_us=None,
        predicted_delta_pct=None,
    )
    response = subprocess.CompletedProcess([], 0, stdout=response_bytes(result))
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: response)
    assert OrigamiScorer().predict(plan) == result
    validate_predictions(result, plan)


def test_scorer_preserves_stderr(monkeypatch):
    def fail(command, **kwargs):
        return subprocess.CompletedProcess(command, 2, stderr=b"invalid logic source\n")

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(ValueError, match="status 2: invalid logic source"):
        OrigamiScorer().predict(candidates())


@pytest.mark.parametrize(
    "name,value",
    [
        ("input_sha256", "d" * 64),
        ("logic_sha256", "f" * 64),
        ("tensilelite_git", "c" * 40),
        ("hardware", {"arch": "gfx950"}),
        ("edit_id_scheme", None),
        ("origami_source_hash", "unknown"),
        ("scorer_source_hash", "sha256:"),
        ("requested_backends", ["formocast"]),
    ],
)
def test_mismatched_scorer_provenance(name, value):
    plan = candidates(edit())
    result = predictions(plan)
    result["provenance"][name] = value
    with pytest.raises(SchemaError):
        validate_predictions(result, plan)


def test_reused_edit_ids_do_not_bind_different_plans():
    plan = candidates(edit())
    result = predictions(plan)
    plan["edits"][0]["code_object_sha256"] = "e" * 64
    with pytest.raises(SchemaError, match="another plan"):
        validate_predictions(result, plan)


@pytest.mark.parametrize(
    "change",
    [
        {"edit_id": "a" * 64},
        {"backend": "unexpected"},
        {"status": "pending"},
        {"base_us": 0},
        {"edit_us": True},
        {"predicted_delta_pct": -10},
    ],
)
def test_invalid_prediction(change):
    plan = candidates(edit())
    result = predictions(plan)
    result["predictions"][0].update(change)
    with pytest.raises(SchemaError):
        validate_predictions(result, plan)


def test_every_requested_backend_must_respond_once_per_edit():
    plan = candidates(edit(1), edit(2))
    result = predictions(plan)
    first, second = result["predictions"]
    for rows in ([], [first], [first, first], [first, second, first]):
        with pytest.raises(SchemaError, match="duplicate|coverage"):
            validate_predictions(dict(result, predictions=rows), plan)
    second.update(status="unsupported", base_us=None, edit_us=None, predicted_delta_pct=None)
    validate_predictions(result, plan)
