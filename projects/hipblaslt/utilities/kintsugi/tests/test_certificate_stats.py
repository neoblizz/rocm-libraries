# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Certificate statistics on the CPU with fakes: missing model scores, the dense/local hole
split and the untouched final test sample."""

import numpy as np
import pytest
from kintsugi.advisor.zeroshot import select, shapes, synth

TARGETS = {"worst": 0.05, "p95": 0.03}


def _summary(worst, p95, regime="balanced/compute/saturated"):
    item = {"sizes": 100, "mean": p95 / 2, "p95": p95, "worst": worst, "tail_mean_5pct": worst}
    return {"all": dict(item), "regimes": {regime: dict(item)}}


def _annotate(found):
    for shape in found:
        shape["regime"] = "balanced/compute/saturated"
    return found


def _bare(seed=11):
    """A Synthesis without TensileLite or a scorer: only the state the tested methods read."""
    search = object.__new__(synth.Synthesis)
    search.seed = seed
    search.targets = dict(synth.DEFAULT_TARGETS)
    search.bands = {}
    search.train, search.heldout, search.validation, search.final_test = [], [], [], []
    search.last_unserved = search.last_missing_scores = 0
    search._annotate = _annotate
    return search


def test_certificate_verdict_fails_on_missing_scores():
    clean = _summary(0.0, 0.0)
    arguments = dict(train=clean, heldout=clean, targets=TARGETS, uncovered={})
    assert select.certificate_verdict(**arguments, holes_above_target=0)["passes"]
    verdict = select.certificate_verdict(**arguments, holes_above_target=0, missing_scores=2)
    assert not verdict["passes"]
    assert any("without a model score" in reason for reason in verdict["reasons"])


def test_regret_on_counts_admitted_sizes_without_a_model_score(monkeypatch):
    search = _bare()
    search.kernels = ["k0", "k1"]
    # size 0 scored; size 1 admitted without a score; size 2 admitted by nothing
    admitted = np.array([[True, True, False], [False, True, False]])
    utility = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 0.0]])
    search._utility = lambda certificates, found: (np.ones((2, 3)), admitted, utility)
    search.order_inputs = lambda frontier: ([None] * 2, [0.0] * 2, [1] * 2)
    monkeypatch.setattr(
        synth, "runtime_pick", lambda lat, adm, *args, **kwargs: np.array([0, -1, -1])
    )
    regret, servable, _, _ = search.regret_on(
        [{"m": 1, "n": 1, "k": 1, "batch": 1}] * 3, [0, 1], [0, 1]
    )
    assert servable.tolist() == [True, False, False]
    assert search.last_missing_scores == 1
    assert search.last_unserved == 0


def _fake_regret(by_stratum, calls):
    def regret_on(found, chosen_rows, frontier):
        calls.append(found[0]["stratum"] if found else None)
        values = np.array([by_stratum.get(s["stratum"], 0.0) for s in found])
        regret_on.owner.last_unserved = 1
        regret_on.owner.last_missing_scores = 2
        return values, np.ones(len(found), bool), None, None

    return regret_on


def test_hunt_reports_dense_and_local_holes_and_sums_missing_scores():
    search = _bare()
    calls = []
    # every dense size is a hole; local refinements are not
    fake = _fake_regret({"adversarial": 0.5, "adversarial-refine": 0.0}, calls)
    fake.owner = search
    search.regret_on = fake
    hunt = search.hunt([0], [0], count=64, refine_top=2)
    assert calls == ["adversarial", "adversarial-refine"]
    assert hunt["hole_counts"]["local"] == 0
    assert 0 < hunt["hole_counts"]["dense"] < hunt["searched"]
    assert hunt["hole_counts"]["dense"] == len(hunt["holes"])
    assert hunt["unserved"] == 2 and hunt["missing_scores"] == 4
    assert search.last_missing_scores == 4

    fake = _fake_regret({"adversarial": 0.0, "adversarial-refine": 0.5}, calls)
    fake.owner = search
    search.regret_on = fake
    hunt = search.hunt([0], [0], count=64, refine_top=2)
    assert hunt["hole_counts"]["dense"] == 0 and hunt["hole_counts"]["local"] > 0


def test_final_test_is_disjoint_and_has_its_own_seed(monkeypatch):
    search = _bare(seed=5)
    seeds = []
    sobol = shapes.sobol

    def spy(count, seed, box=shapes.BOX, stratum="sobol"):
        seeds.append((stratum, seed))
        return sobol(count, seed, box=box, stratum=stratum)

    monkeypatch.setattr(shapes, "sobol", spy)
    search.make_sizes()
    by_stratum = dict(seeds)
    assert len(set(by_stratum.values())) == len(by_stratum)
    assert by_stratum["final_test"] == 5 + synth.FINAL_TEST_SEED
    assert search.final_test
    taken = {shapes.key(s) for s in search.train + search.heldout + search.validation}
    assert not taken & {shapes.key(s) for s in search.final_test}
    assert len({shapes.key(s) for s in search.final_test}) == len(search.final_test)

    # the hunt never samples a final test size
    calls = []
    fake = _fake_regret({}, calls)
    fake.owner = search
    search.regret_on = fake
    seen = []
    exclude = shapes.exclude
    monkeypatch.setattr(
        shapes, "exclude", lambda found, reserved: seen.append(reserved) or exclude(found, reserved)
    )
    search.hunt([0], [0], count=32, refine_top=1)
    final = {shapes.key(s) for s in search.final_test}
    assert all(final <= {shapes.key(s) for s in reserved} for reserved in seen)


def test_final_test_is_evaluated_once_and_fails_the_certificate(monkeypatch):
    search = _bare()
    search.targets = dict(synth.DEFAULT_TARGETS, **TARGETS)
    search.final_test = [
        {"m": i + 1, "n": 1, "k": 1, "batch": 1, "stratum": "final_test", "regime": "r"}
        for i in range(40)
    ]
    calls = []

    def regret_on(found, chosen_rows, frontier):
        calls.append(found)
        search.last_unserved = search.last_missing_scores = 0
        return np.full(len(found), 0.2), np.ones(len(found), bool), None, None

    search.regret_on = regret_on
    result = search.evaluate_final_test([0], [0])
    assert len(calls) == 1 and calls[0] is search.final_test
    assert result["sizes"] == 40
    assert result["worst"] == pytest.approx(0.2)
    assert not result["passes"]
    assert any("worst" in reason for reason in result["reasons"])
    assert set(result) == {
        "sizes",
        "worst",
        "p95",
        "unserved",
        "uncovered",
        "missing_scores",
        "passes",
        "reasons",
    }


def test_final_verdict_passes_only_when_clean():
    clean = _summary(0.0, 0.0)
    kwargs = dict(sizes=100, unserved=0, uncovered=0, missing_scores=0)
    assert select.final_verdict(clean, TARGETS, **kwargs)["passes"]
    assert not select.final_verdict(_summary(0.04, 0.04), TARGETS, **kwargs)["passes"]
    for name in ("unserved", "uncovered", "missing_scores"):
        verdict = select.final_verdict(clean, TARGETS, **dict(kwargs, **{name: 1}))
        assert not verdict["passes"] and any(name in r for r in verdict["reasons"]), name
    assert not select.final_verdict({"all": None, "regimes": {}}, TARGETS, **kwargs)["passes"]
