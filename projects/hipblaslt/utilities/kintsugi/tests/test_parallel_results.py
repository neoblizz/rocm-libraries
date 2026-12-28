# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A zero-shot job gives the same records and library files for any number of worker processes.

Real spawn-context processes run a stub synthesis (``parallel_harness``); no generator, scorer
or GPU. What may differ between runs is what the plan lists: times, solution UIDs and the hashes
that cover them, and the audit files' process details.
"""

import pytest

from . import parallel_harness as harness

LABELS = ("a", harness.REFUSE_ALL, "b")  # 12 libraries; every "refused" one fails


def _builds(tmp_path, monkeypatch, counts, failures=""):
    harness.install(monkeypatch, LABELS)
    monkeypatch.setenv(harness.FAILURES_ENV, failures)
    found = {}
    for workers in counts:
        completions = []
        result = harness.build(tmp_path / f"w{workers}" / "job", workers, completions)
        found[workers] = (result, completions)
    return found


def test_records_are_the_same_for_any_worker_count(tmp_path, monkeypatch):
    builds = _builds(tmp_path, monkeypatch, (1, 3, 12), failures="b NT=raise")
    reference = harness.comparable(builds[1][0])
    for workers, (result, _) in builds.items():
        assert harness.comparable(result) == reference, workers
    result = builds[12][0]
    rows = {(row["type"], row["layout"]): row for row in result["libraries"]}
    assert rows[("a", "NN")]["outcome"] == "accepted"
    assert rows[(harness.REFUSE_ALL, "NN")]["outcome"] == "failed"
    assert "stub: the library failed" in rows[("b", "NT")]["error"]
    assert result["verdict"]["status"] == "incomplete"
    # Completions came back in another order than submission, and the rows did not follow it.
    planned = [f"{label} {layout}" for label in LABELS for layout in ("NN", "NT", "TN", "TT")]
    assert builds[1][1] == planned
    assert builds[12][1].index("a NN") > builds[12][1].index("b TT")
    assert [f"{r['type']} {r['layout']}" for r in result["libraries"]] == [
        f"{r['type']} {r['layout']}" for r in builds[1][0]["libraries"]
    ]


def test_stage_records_cover_the_job_and_every_library(tmp_path, monkeypatch):
    result, _ = _builds(tmp_path, monkeypatch, (2,), failures="b NT=raise")[2]
    timing = result["timing"]
    assert timing["schema"] == "kintsugi.stages/1"
    names = [stage["stage"] for stage in timing["stages"]]
    assert names == [
        "discovery",
        "provenance",
        "synthesis",
        "variants",
        "gate",
        "record",
        "freeze",
        "verify",
    ]
    synthesis = timing["stages"][2]
    assert synthesis["workers"] == 2 and synthesis["libraries"] == 12
    assert 1 <= synthesis["worker_processes"] <= 2
    assert synthesis["children_cpu_s"] > 0  # the pool's processes ended inside the stage
    # each figure is rounded to the millisecond
    assert timing["to_verdict_s"] >= sum(stage["wall_s"] for stage in timing["stages"]) - 0.01
    sealed = harness.zeroshot_fakes.load(tmp_path / "w2" / "job" / "zero-shot-job.json")
    assert [s["stage"] for s in sealed["timing"]["stages"]] == names[:5]
    record = harness.zeroshot_fakes.load(tmp_path / "w2" / "job" / "a" / "record_NN.json")
    stages = {stage["stage"]: stage for stage in record["timing"]["stages"]}
    assert list(stages) == ["setup", "seeds", "search", "write"]
    assert sum(stage["derivations"] for stage in stages.values()) == record["generator_derivations"]
    failed = harness.zeroshot_fakes.load(tmp_path / "w2" / "job" / "b" / "record_NT.json")
    assert failed["outcome"] == "failed" and failed["timing"]["total"]["wall_s"] > 0


@pytest.mark.xfail(
    strict=True,
    reason="a worker process that dies breaks the whole pool: every library not finished by "
    "then fails, and which ones that are depends on the worker count",
)
def test_a_worker_that_dies_fails_the_same_libraries_for_any_worker_count(tmp_path, monkeypatch):
    builds = _builds(tmp_path, monkeypatch, (1, 12), failures="a TN=die")
    assert harness.comparable(builds[12][0]) == harness.comparable(builds[1][0])


def test_the_stub_generator_gives_one_answer_per_candidate_in_any_process():
    from .derivation_cases import derive, derive_in_processes

    batches = harness.stub_batches()
    flat = [item for batch in batches for item in batch]
    problem = {"label": "a", "layout": "NN"}
    one = harness.StubOracle(harness.ARCH, problem)
    record = harness.derivation_record(one, batches)
    # duplicates, ties on the digest and both kinds of refusal are all present
    assert len({harness.oracle_module.genome_key(g) for g in flat}) < len(flat)
    assert record["derived"] == len({harness.oracle_module.genome_key(g) for g in flat})
    assert len(record["rows"]) < sum(legal for legal, _, _ in record["requests"])
    assert any(r.startswith("codegen") for r in record["refusals"])
    assert any(not r.startswith("codegen") for r in record["refusals"])
    # each batch alone in a fresh process, last batch first
    spawned = derive_in_processes(
        harness.ARCH, problem, batches[::-1], 3, oracle=harness.StubOracle
    )[::-1]
    found = [[f["legal"], f["reasons"], f["digest"]] for batch in spawned for f in batch]
    assert found == record["requests"]
    assert derive(harness.ARCH, problem, flat, sessions="each", oracle=harness.StubOracle) == [
        f for batch in spawned for f in batch
    ]
