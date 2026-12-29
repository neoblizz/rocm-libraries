# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Certificate statistics on the CPU with fakes: missing model scores, the dense/local hole
split, the untouched final test sample and its place in ``synthesize``."""

import types

import numpy as np
import pytest
from kintsugi.advisor import models
from kintsugi.advisor.zeroshot import launch, scoring, select, shapes, synth

TARGETS = {"worst": 0.05, "p95": 0.03}
CUS = 304  # the fake scorer's CU count: not the 64 the order once assumed
ORDER_ON = {"uniform_summation_order": True}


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
    device = {"N_CU": 80, "totalGlobalMem": 16 << 30}
    search.domain = shapes.domain("test", models.Types("H", "H", "H", "S"), profile=device)
    search.targets = dict(synth.DEFAULT_TARGETS)
    search.bands = {}
    search.train, search.heldout, search.validation, search.final_test = [], [], [], []
    search.last_unserved = search.last_missing_scores = 0
    search.last_unscored = np.zeros(0, dtype=bool)
    search.scorer = types.SimpleNamespace(compute_units=CUS)
    search._annotate = _annotate
    return search


def test_certificate_verdict_fails_on_missing_scores():
    clean = _summary(0.0, 0.0)
    arguments = dict(train=clean, heldout=clean, targets=TARGETS, uncovered={})
    assert select.certificate_verdict(**arguments, holes_above_target=0)["passes"]
    verdict = select.certificate_verdict(**arguments, holes_above_target=0, missing_scores=2)
    assert not verdict["passes"]
    assert any("without a model score" in reason for reason in verdict["reasons"])


def test_regret_on_counts_admitted_sizes_without_a_model_score():
    search = _bare()
    search.kernels = ["k0", "k1"]
    # size 0 scored; size 1 admitted without a score; size 2 admitted by nothing
    admitted = np.array([[True, True, False], [False, True, False]])
    utility = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 0.0]])
    search._utility = lambda certificates, found: (np.ones((2, 3)), admitted, utility)
    seen = {}

    def picks(solutions, shapes, adm, members=None):
        seen["members"] = list(members)
        return np.array([0, -1, -1])

    search.stored = lambda frontier: [None] * 2
    search.scorer.picks = picks
    regret, servable, _, _ = search.regret_on(
        [{"m": 1, "n": 1, "k": 1, "batch": 1}] * 3, [0, 1], [0, 1]
    )
    assert servable.tolist() == [True, False, False]
    assert search.last_missing_scores == 1
    assert search.last_unscored.tolist() == [False, True, False]
    assert search.last_unserved == 0
    assert seen["members"] == [0, 1]  # the pick is the scorer's, on the device it profiles


def test_the_dispatch_order_is_only_the_scorers():
    """Kintsugi keeps no copy of the runtime's order: a pick comes from a scorer bound to one
    device profile, so no caller ranks for another device's CU count."""
    for module in (scoring, synth):
        assert not hasattr(module, "runtime_order") and not hasattr(module, "runtime_pick")


def test_regret_on_gives_no_credit_for_a_selected_kernel_the_host_cannot_launch(monkeypatch):
    search = _bare()
    search.kernels = ["k0", "k1"]
    admitted = np.ones((2, 3), dtype=bool)
    # Kernel 0 is selected first everywhere. Its launch is refused at sizes 1 and 2, and
    # kernel 1 could serve size 1 only.
    launchable = np.array([[True, False, False], [True, True, False]])
    utility = np.where(launchable, [[1.0] * 3, [0.5] * 3], 0.0)
    search._utility = lambda certificates, found: (np.ones((2, 3)), admitted, utility)
    search._last_launchable = launchable  # what the real ``_utility`` leaves for the replay
    search.stored = lambda frontier: [None] * 2
    search.scorer.picks = lambda *args, **kwargs: np.array([0, 0, 0])
    regret, servable, got, _ = search.regret_on(
        [{"m": 1, "n": 1, "k": 1, "batch": 1}] * 3, [0, 1], [0, 1]
    )
    assert servable.tolist() == [True, True, False]
    assert got.tolist() == [1.0, 0.0, 0.0]
    assert regret[:2].tolist() == [0.0, 1.0] and np.isnan(regret[2])
    assert search.last_unserved == 1  # size 1: the frontier serves it, the selection does not
    assert search.last_missing_scores == 0  # size 2 is uncovered, not unscored


def _fake_regret(by_stratum, calls, unscored=2, unadmitted=0):
    """``regret_on`` by stratum; the first sizes of each sample are unscored, then unadmitted."""

    def regret_on(found, chosen_rows, frontier):
        calls.append(found[0]["stratum"] if found else None)
        values = np.array([by_stratum.get(s["stratum"], 0.0) for s in found])
        servable = np.ones(len(found), bool)
        servable[: unscored + unadmitted] = False
        mask = np.zeros(len(found), bool)
        mask[:unscored] = True
        regret_on.owner.last_unserved = 1
        regret_on.owner.last_unscored = mask
        regret_on.owner.last_missing_scores = int(mask.sum())
        return values, servable, None, None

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
    # admitted without a score: holes of regret 1, but not uncovered
    assert len(hunt["unscored_holes"]) == 4 and hunt["unservable_holes"] == hunt["unscored_holes"]
    assert hunt["uncovered"] == 0 and hunt["uncovered_holes"] == []
    assert hunt["worst"] == 1.0

    fake = _fake_regret({"adversarial": 0.0, "adversarial-refine": 0.5}, calls)
    fake.owner = search
    search.regret_on = fake
    hunt = search.hunt([0], [0], count=64, refine_top=2)
    assert hunt["hole_counts"]["dense"] == 0 and hunt["hole_counts"]["local"] > 0


def test_hunt_counts_unadmitted_and_unscored_sizes_apart():
    search = _bare()
    fake = _fake_regret({"adversarial": 0.5}, [], unscored=1, unadmitted=2)
    fake.owner = search
    search.regret_on = fake
    hunt = search.hunt([0], [0], count=64, refine_top=2)
    assert hunt["missing_scores"] == 2 and hunt["uncovered"] == 4
    assert all(h["uncovered"] and "unscored" not in h for h in hunt["uncovered_holes"])
    assert all(h["unscored"] and "uncovered" not in h for h in hunt["unscored_holes"])
    # the feedback list keeps both, in sample order (dense, then local)
    flags = [bool(h.get("unscored")) for h in hunt["unservable_holes"]]
    assert flags == [True, False, False] * 2
    assert all(h["regret"] == 1.0 for h in hunt["unservable_holes"])

    clean = _fake_regret({}, [], unscored=0)
    clean.owner = search
    search.regret_on = clean
    hunt = search.hunt([0], [0], count=64, refine_top=2)
    assert hunt["worst"] == 0.0 and not hunt["unservable_holes"] and hunt["missing_scores"] == 0


def test_the_training_split_reports_unscored_and_unadmitted_sizes():
    search = _bare()
    search.mode = "mi"
    search.train = [
        {"m": i + 1, "n": 1, "k": 1, "batch": 1, "stratum": "sobol", "regime": "r"}
        for i in range(4)
    ]
    # size 2: admitted by kernel 0 without a score; size 3: admitted by no kernel
    search.util = np.array([[1.0, 0.5, 0.0, 0.0], [0.5, 1.0, 0.0, 0.0]])
    search.adm = np.array([[True, True, True, False], [True, True, False, False]])
    summary = search.choose([0, 1])["train_regret"]
    assert summary["unservable_sizes"] == 2
    assert summary["missing_scores"] == 1 and summary["unadmitted_sizes"] == 1


def test_final_test_is_disjoint_and_has_its_own_seed(monkeypatch):
    search = _bare(seed=5)
    seeds = []
    sobol = shapes.sobol

    def spy(count, seed, domain, stratum="sobol"):
        seeds.append((stratum, seed))
        return sobol(count, seed, domain, stratum=stratum)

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
    fake = _fake_regret({}, calls, unscored=0)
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
        search.last_unscored = np.zeros(len(found), bool)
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


def test_final_test_counts_unadmitted_and_unscored_sizes_apart():
    search = _bare()
    search.final_test = [
        {"m": i + 1, "n": 1, "k": 1, "batch": 1, "stratum": "final_test", "regime": "r"}
        for i in range(10)
    ]
    fake = _fake_regret({}, [], unscored=2, unadmitted=1)
    fake.owner = search
    search.regret_on = fake
    result = search.evaluate_final_test([0], [0])
    assert result["uncovered"] == 1 and result["missing_scores"] == 2
    assert not result["passes"]
    assert {"1 sizes uncovered", "2 sizes missing_scores"} <= set(result["reasons"])


def test_final_verdict_passes_only_when_clean():
    clean = _summary(0.0, 0.0)
    kwargs = dict(sizes=100, unserved=0, uncovered=0, missing_scores=0)
    assert select.final_verdict(clean, TARGETS, **kwargs)["passes"]
    assert not select.final_verdict(_summary(0.04, 0.04), TARGETS, **kwargs)["passes"]
    for name in ("unserved", "uncovered", "missing_scores"):
        verdict = select.final_verdict(clean, TARGETS, **dict(kwargs, **{name: 1}))
        assert not verdict["passes"] and any(name in r for r in verdict["reasons"]), name
    assert not select.final_verdict({"all": None, "regimes": {}}, TARGETS, **kwargs)["passes"]


# --- the final test sample inside synthesize -------------------------------------------------

LABEL, LAYOUT = "f16->f16/f32", "NN"


def _size(index, stratum):
    return {"m": index + 1, "n": 1, "k": 1, "batch": 1, "stratum": stratum, "regime": "r"}


def _synthesize(monkeypatch, tmp_path, final_regret, build_check=None):
    """``synth.synthesize`` over a Synthesis with a faked model: ``(record, calls)``.

    Every round split is clean, so the last round's certificate passes; the final test sample
    has ``final_regret`` at every size. No generator and no scorer. ``build_check`` is what
    TensileLite's build-time check answers (by default it accepts).
    """
    calls = []

    class Kernel:
        state = {"MacroTile0": 64, "MacroTile1": 64, "DepthU": 32, "SolutionNameMin": "k0"}
        genome_compact = {}
        digest = "0" * 64

    class Fake(synth.Synthesis):
        def __init__(self, arch, label, layout, *, seed, targets=None, **_):
            self.arch, self.seed = arch, seed
            self.targets = dict(synth.DEFAULT_TARGETS, **(targets or {}))
            self.oracle = types.SimpleNamespace(
                problem_name="P", requested_type={}, facts={}, derived=0
            )
            self.scorer = types.SimpleNamespace(
                module_path="fake",
                calls=0,
                compute_units=CUS,
                profile=types.SimpleNamespace(digest=lambda: "0" * 64),
                undecided={},
                picks=lambda solutions, shapes, admitted, members=None: np.zeros(
                    len(shapes), dtype=int
                ),
            )
            self.epilogue, self.notes, self.bands, self.mode = True, [], {}, "mac"
            self.kernels = [Kernel()]
            self.refused, self.refusals = 0, {}
            self.last_unserved = self.last_missing_scores = 0
            self.last_unscored = np.zeros(0, dtype=bool)
            self.domain, self.excluded_strata, self.observed = _bare().domain, {}, {}
            self.launch = launch.record(arch, types.SimpleNamespace(policy=ORDER_ON))

        def choose_mode(self):
            return {"mode": "mac"}

        def open_space(self):  # no generator: no gene space, so no feature seeds and no swap
            return {}

        def make_sizes(self):
            self.train = [_size(i, "sobol") for i in range(8)]
            self.heldout = [_size(100 + i, "heldout") for i in range(40)]
            self.validation = []
            self.final_test = [_size(1000 + i, "final_test") for i in range(40)]

        def ridge(self):
            return 1.0

        def add(self, genomes):
            pass

        def map_elites(self, generations, offspring, **_):
            return {"all": [0]}, []

        def frontier(self, archive):
            return [0]

        def choose(self, frontier):
            count = len(self.train)
            summary = select.stats(np.ones(count), [s["regime"] for s in self.train])
            summary.update(
                unservable_sizes=0, unservable_examples=[], missing_scores=0, unadmitted_sizes=0
            )
            return {
                "rows": [0],
                "local": [0],
                "E": np.ones((1, count)),
                "weights": np.full(count, 1 / count),
                "servable": np.ones(count, bool),
                "saturate": [],
                "refine": [],
                "train_regret": summary,
                "floor": 1 - self.targets["worst"],
            }

        def regret_on(self, found, chosen_rows, frontier):
            stratum = found[0]["stratum"]
            calls.append(stratum)
            self.last_unserved = self.last_missing_scores = 0
            self.last_unscored = np.zeros(len(found), bool)
            self.last_member_best = np.ones(len(found))
            regret = np.full(len(found), final_regret if stratum == "final_test" else 0.0)
            return regret, np.ones(len(found), bool), 1 - regret, np.ones(len(found))

        def dispatched_train(self, rows, frontier):
            return np.ones(len(self.train)), np.ones(len(self.train), bool), None

        def hunt(self, rows, frontier):
            calls.append("hunt")
            return {
                "unique_holes": 0,
                "hole_counts": {"dense": 0, "local": 0},
                "unserved": 0,
                "missing_scores": 0,
                "searched": 16,
                "sizes": [shapes.key(_size(2000 + i, "adversarial")) for i in range(16)],
                "worst": 0.0,
                "holes": [],
                "uncovered": 0,
                "uncovered_holes": [],
                "unscored_holes": [],
                "unservable_holes": [],
            }

        def evaluate_final_test(self, rows, frontier):
            calls.append("evaluate_final_test")
            return super().evaluate_final_test(rows, frontier)

        def write(self, rows, out_dir, **_):
            return tmp_path / "library.yaml", b"x: 1\n", {}, [7]

    def publish(target, data):
        target.write_bytes(data)
        return "f" * 64

    monkeypatch.setattr(synth, "Synthesis", Fake)
    monkeypatch.setattr(synth, "seed_genomes", lambda mode: [])
    monkeypatch.setattr(synth.always_on_module, "check_pins", lambda states, pins: None)
    monkeypatch.setattr(synth.advisor_library, "validate", lambda *_: {"status": "accepted"})
    monkeypatch.setattr(synth.advisor_library, "publish", publish)
    answer = {"status": "accepted"} if build_check is None else build_check
    monkeypatch.setattr(synth.oracle_module, "logic_check", lambda *_: dict(answer))
    record = synth.synthesize("gfxX", LABEL, LAYOUT, tmp_path, progress=lambda _message: None)
    return record, calls


def _job_reasons(record):
    from kintsugi.advisor.zeroshot import driver

    return driver.verdict({"libraries": [driver._summary(record)]})["reasons"]


def test_synthesize_evaluates_the_final_test_once_and_a_failure_fails_the_library(
    monkeypatch, tmp_path
):
    record, calls = _synthesize(monkeypatch, tmp_path, final_regret=0.2)
    # one clean round, then the one evaluation of the test sample
    assert calls == ["heldout", "hunt", "evaluate_final_test", "final_test"]
    certificate = record["selection_check"]
    assert certificate["stop"] == "selection check passed"  # the round's own certificate passed
    assert certificate["passes"] is False
    assert [r for r in certificate["reasons"] if r.startswith("final_test: worst 0.2000")]
    assert certificate["final_test"]["sizes"] == 40 and not certificate["final_test"]["passes"]
    assert certificate["missing_scores_by_split"]["train"] == 0
    # the library is written and loads, and the job is still not complete
    assert record["outcome"] == "built" and record["logic_file"]
    assert f"selection check {LABEL} {LAYOUT}: not passed" in _job_reasons(record)


def test_synthesize_passes_the_certificate_when_the_final_test_passes(monkeypatch, tmp_path):
    record, calls = _synthesize(monkeypatch, tmp_path, final_regret=0.0)
    assert calls.count("evaluate_final_test") == 1 and calls.count("final_test") == 1
    assert (
        record["selection_check"]["passes"] is True and record["selection_check"]["reasons"] == []
    )
    assert record["selection_check"]["final_test"]["passes"]
    assert f"selection check {LABEL} {LAYOUT}: not passed" not in _job_reasons(record)


def test_a_library_the_build_check_rejects_is_not_published(monkeypatch, tmp_path):
    """TensileLite's build-time check has the last word: the loader accepts this library and
    its certificate passes, the check rejects one solution, and no logic file is published."""
    answer = {"status": "rejected", "keep": 0, "reject": 1, "chip_id_failures": 0}
    record, _ = _synthesize(monkeypatch, tmp_path, final_regret=0.0, build_check=answer)
    assert record["selection_check"]["passes"] is True
    assert record["build_check"] == answer
    assert record["loader_check"] == {"status": "rejected", "reason": "build_check"}
    assert record["outcome"] == "failed" and record["logic_file"] is None
    assert list(tmp_path.glob("*.yaml")) == []
    assert _job_reasons(record) == ["no logic file was written"]
