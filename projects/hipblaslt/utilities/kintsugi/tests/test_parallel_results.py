# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A zero-shot job gives the same records and library files for any number of processes.

Real spawn-context processes run a stub synthesis (``parallel_harness``); no generator, scorer
or GPU. What may differ between runs is what the plan lists: times, solution UIDs and the hashes
that cover them, and the audit files' process details.
"""

import copy
import json

import pytest

from kintsugi.advisor.zeroshot import driver, freeze

from . import parallel_harness as harness
from . import zeroshot_fakes as fakes
from .derivation_cases import derive, derive_in_processes

LABELS = ("a", harness.REFUSE_ALL, "b")  # 12 libraries; every "refused" one fails
LAYOUTS = ("NN", "NT", "TN", "TT")


def _builds(tmp_path, monkeypatch, counts, failures=None, helpers=0, labels=LABELS, tag=""):
    """``{count: (result, completions)}`` of one job per worker count."""
    harness.install(monkeypatch, labels)
    harness.steer(monkeypatch, helpers, failures)
    found = {}
    for workers in counts:
        completions = []
        directory = tmp_path / f"{tag}w{workers}h{helpers}" / "job"
        found[workers] = (harness.build(directory, workers, completions), completions)
    return found


def _rows(result):
    return {(row["type"], row["layout"]): row for row in result["libraries"]}


# --- library workers -------------------------------------------------------------------------


def test_records_are_the_same_for_any_worker_count(tmp_path, monkeypatch):
    builds = _builds(tmp_path, monkeypatch, (1, 3, 12), failures={"b NT": "raise"})
    reference = harness.comparable(builds[1][0])
    for workers, (result, _) in builds.items():
        assert harness.comparable(result) == reference, workers
    result = builds[12][0]
    rows = _rows(result)
    assert [row["outcome"] for row in rows.values()].count("accepted") == 7
    assert all(rows[harness.REFUSE_ALL, layout]["outcome"] == "failed" for layout in LAYOUTS)
    assert "stub: the library failed" in rows["b", "NT"]["error"]
    assert result["verdict"]["status"] == "incomplete"
    # Completions came back in another order than submission, and the rows did not follow it.
    planned = [f"{label} {layout}" for label in LABELS for layout in LAYOUTS]
    assert builds[1][1] == planned
    assert builds[12][1].index("a NN") > builds[12][1].index("b TT")
    assert [f"{r['type']} {r['layout']}" for r in result["libraries"]] == planned


def test_stage_records_cover_the_job_and_every_library(tmp_path, monkeypatch):
    result, _ = _builds(tmp_path, monkeypatch, (2,), failures={"b NT": "raise"})[2]
    timing = result["timing"]
    assert timing["schema"] == "kintsugi.stages/1"
    names = [stage["stage"] for stage in timing["stages"]]
    assert names == ["discovery", "provenance", "synthesis", "gate", "record", "freeze", "verify"]
    synthesis = timing["stages"][2]
    assert synthesis["workers"] == 2 and synthesis["libraries"] == 12
    assert synthesis["processes_started"] in (2, None)  # the pool's workers; None before 3.12
    assert synthesis["children_cpu_s"] > 0  # the pool's processes ended inside the stage
    # each figure is rounded to the millisecond
    assert timing["to_verdict_s"] >= sum(stage["wall_s"] for stage in timing["stages"]) - 0.01
    assert timing["freeze_check"] == timing["stages"][-1]["freeze_check"] == "verified"
    sealed = fakes.load(tmp_path / "w2h0" / "job" / "zero-shot-job.json")
    assert [s["stage"] for s in sealed["timing"]["stages"]] == names[:4]
    assert "to_verdict_s" not in sealed["timing"]
    record = fakes.load(tmp_path / "w2h0" / "job" / "a" / "record_NN.json")
    stages = {stage["stage"]: stage for stage in record["timing"]["stages"]}
    assert list(stages) == ["setup", "seeds", "search", "write"]
    assert sum(stage["derivations"] for stage in stages.values()) == record["generator_derivations"]
    failed = fakes.load(tmp_path / "w2h0" / "job" / "b" / "record_NT.json")
    assert failed["outcome"] == "failed" and failed["timing"]["total"]["wall_s"] > 0


# --- a worker process that dies --------------------------------------------------------------


@pytest.mark.parametrize("workers", [1, 12])
def test_a_worker_that_dies_after_publishing_leaves_no_library(tmp_path, monkeypatch, workers):
    result, _ = _builds(tmp_path, monkeypatch, (workers,), failures={"a TN": "die-published"})[
        workers
    ]
    root = tmp_path / f"w{workers}h0" / "job"
    # The dead worker's file is on disk, without a record or an audit ...
    withdrawn = sorted(path.name for path in (root / "withdrawn-audit").iterdir())
    assert f"a__{harness.ARCH}_Stub_a_TN.yaml" in withdrawn
    assert not (root / "a" / "record_TN.json").exists()
    assert not (root / "audit" / "a_TN.json").exists()
    # ... and neither it nor any other library stays where a published one would be.
    assert freeze._logic_files(root) == []
    assert all(row["logic_file"] is None for row in result["libraries"])
    assert "BrokenProcessPool" in _rows(result)["a", "TN"]["error"]
    assert result["verdict"] == {"status": "failed", "reasons": ["no library file was written"]}
    assert result["timing"]["freeze_check"] == "skipped"
    assert "freeze" not in result and not (root / "FROZEN").exists()
    assert result["library_free"]["all_library_free"] is False


@pytest.mark.xfail(
    strict=True,
    reason="a worker process that dies breaks the whole pool: every library not finished by "
    "then fails, and which ones that are depends on the worker count",
)
def test_a_worker_that_dies_fails_the_same_libraries_for_any_worker_count(tmp_path, monkeypatch):
    builds = _builds(tmp_path, monkeypatch, (1, 12), failures={"a TN": "die"})
    assert harness.comparable(builds[12][0]) == harness.comparable(builds[1][0])


# --- helper processes of a library -----------------------------------------------------------


def test_derivations_are_the_same_in_any_number_of_helper_processes():
    batches = harness.stub_batches()
    flat = [item for batch in batches for item in batch]
    problem = {"label": "a", "layout": "NN"}
    record = harness.derivation_record(harness.StubOracle(harness.ARCH, problem), batches)
    # duplicates, ties on the digest and both kinds of refusal are all present
    distinct = {harness.oracle_module.genome_key(genome) for genome in flat}
    assert len(distinct) < len(flat) and record["derived"] == len(distinct)
    assert len(record["rows"]) < sum(legal for legal, _, _ in record["requests"])
    assert any(reason.startswith("codegen") for reason in record["refusals"])
    assert any(not reason.startswith("codegen") for reason in record["refusals"])
    for helpers in (1, 2, 4):
        oracle = harness.HelperStubOracle(harness.ARCH, problem).start(helpers)
        try:
            assert harness.derivation_record(oracle, batches) == record, helpers
        finally:
            oracle.stop()
    # each batch alone in a fresh process, last batch first
    spawned = derive_in_processes(
        harness.ARCH, problem, batches[::-1], 3, oracle=harness.StubOracle
    )[::-1]
    found = [[f["legal"], f["reasons"], f["digest"]] for batch in spawned for f in batch]
    assert found == record["requests"]
    assert derive(harness.ARCH, problem, flat, sessions="each", oracle=harness.StubOracle) == [
        f for batch in spawned for f in batch
    ]


@pytest.mark.parametrize(
    "failing, error", [(harness.RAISE, RuntimeError), (harness.DIE, harness.HelperDied)]
)
def test_a_failed_helper_fails_the_batch_whatever_else_it_held(failing, error):
    problem = {"label": "a", "layout": "NN"}
    batch = harness.stub_batches(batches=1)[0]
    for helpers in (1, 3):
        oracle = harness.HelperStubOracle(harness.ARCH, problem).start(helpers)
        try:
            with pytest.raises(error):
                oracle.derive_many(batch[:7] + [{"a": failing, "b": 1, "pad": 0}] + batch[7:])
        finally:
            oracle.stop()


def test_a_failed_helper_fails_its_library_the_same_for_any_helper_count(tmp_path, monkeypatch):
    labels, failures = ("a", "b"), {"a NT": "derive-raise", "b TN": "derive-die"}
    builds = {
        helpers: _builds(tmp_path, monkeypatch, (4,), failures, helpers, labels)[4][0]
        for helpers in (1, 2, 4)
    }
    reference = harness.comparable(builds[1])
    for helpers, result in builds.items():
        # result, ordered records, the freeze, the audits and every remaining file
        assert harness.comparable(result) == reference, helpers
        rows = _rows(result)
        assert rows["a", "NT"]["error"] == "RuntimeError: stub: the derivation failed"
        assert rows["b", "TN"]["error"].startswith("HelperDied: ")
        failed = [key for key, row in rows.items() if row["outcome"] != "accepted"]
        assert failed == [("a", "NT"), ("b", "TN")]
        assert result["verdict"]["status"] == "incomplete"
        assert result["freeze"]["libraries"] == 6
        assert result["library_free"]["all_library_free"] is True  # the failed ones are audited
    root = tmp_path / "w4h4" / "job"
    assert reference["audits"] == sorted(
        f"{label}_{layout}.json" for label in labels for layout in LAYOUTS
    )
    assert sorted(path.name for path in (root / "a").iterdir() if path.suffix == ".yaml") == [
        f"{harness.ARCH}_Stub_a_{layout}.yaml" for layout in ("NN", "TN", "TT")
    ]
    # A derivation that raises fails the library the same way without helpers.
    alone = _builds(tmp_path, monkeypatch, (4,), {"a NT": "derive-raise"}, 0, labels, "raise-")[4][
        0
    ]
    helped = _builds(tmp_path, monkeypatch, (4,), {"a NT": "derive-raise"}, 2, labels, "raise-")[4][
        0
    ]
    assert harness.comparable(alone) == harness.comparable(helped)


def test_helpers_do_not_change_a_job(tmp_path, monkeypatch):
    builds = [_builds(tmp_path, monkeypatch, (3,), helpers=n)[3][0] for n in (0, 1, 3)]
    assert builds[0]["verdict"]["status"] == "incomplete"  # the all-refused type
    assert harness.comparable(builds[1]) == harness.comparable(builds[0])
    assert harness.comparable(builds[2]) == harness.comparable(builds[0])


# --- the comparison itself -------------------------------------------------------------------


def test_the_comparison_refuses_solution_uids_shared_by_two_libraries(tmp_path, monkeypatch):
    # The fake worker names its UIDs by the label's first letter: "a1" and "a2" collide.
    fakes.install(monkeypatch, labels=("a1", "a2"), arch=harness.ARCH)
    result = harness.build(tmp_path / "job", 1)
    assert result["verdict"]["status"] == "complete"
    with pytest.raises(AssertionError, match="solution UID 0uaNN0 is in"):
        harness.comparable(result)


def test_the_comparison_sees_a_changed_hash_that_no_uid_feeds(tmp_path, monkeypatch):
    result, _ = _builds(tmp_path, monkeypatch, (2,), labels=("a",))[2]
    reference = harness.comparable(result)
    assert harness.comparable(copy.deepcopy(result)) == reference
    for path in (("provenance", "toolchain", "sha256"), ("provenance", "scorer", "module_sha256")):
        changed = copy.deepcopy(result)
        node = changed
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = "f" * 64
        assert harness.comparable(changed) != reference, path
    # ... and a freeze whose UIDs are not the record's is refused before anything is masked.
    root = tmp_path / "w2h0" / "job"
    frozen = json.loads((root / "freeze.json").read_text())
    frozen["published"][0]["solution_uids"][0] = "another"
    (root / "freeze.json").chmod(0o644)
    (root / "freeze.json").write_text(json.dumps(frozen))
    with pytest.raises(AssertionError, match="freeze UIDs differ"):
        harness.comparable(result)
    assert driver.final_verdict(result)["status"] == "failed"  # and the freeze no longer verifies
