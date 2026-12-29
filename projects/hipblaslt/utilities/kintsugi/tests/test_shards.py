# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A zero-shot job built by several hosts over one directory is the job one host builds.

Each host is a real process of the worker command with a small CPU budget of its own; the
libraries are the stub's (``parallel_harness``): no generator, scorer or GPU.
"""

import json

import pytest

from kintsugi.advisor.zeroshot import freeze, shards

from . import parallel_harness as harness
from . import shard_cases as cases

LABELS = ("a", harness.REFUSE_ALL, "b")  # 12 libraries; every "refused" one fails
LAYOUTS = ("NN", "NT", "TN", "TT")


@pytest.fixture
def hosts(tmp_path):
    """Start worker hosts (``cases.start``); each is ended with the test."""
    started = []

    def start(job, **options):
        log = tmp_path / f"host-{len(started)}.log"
        started.append(cases.start(job, log=log, **options))
        return started[-1]

    yield start
    for process in started:
        cases.stop(process)


def _attempts(result):
    return {(task["type"], task["layout"]): task["attempts"] for task in result["shards"]["tasks"]}


# --- identity --------------------------------------------------------------------------------


@pytest.mark.parametrize("workers, local", [(0, True), (1, True), (2, True), (3, False)])
def test_a_job_built_by_any_number_of_hosts_is_the_job_of_one(
    tmp_path, monkeypatch, hosts, workers, local
):
    cases.install(monkeypatch, LABELS)
    harness.steer(monkeypatch, failures={"b NT": "raise"})
    single = harness.build(tmp_path / "single" / "job", 12)
    job = tmp_path / "shards" / "job"
    started = [hosts(job) for _ in range(workers)]  # they wait for the plan
    result = cases.build(job, local=local)
    assert cases.comparable(result) == cases.comparable(single)
    assert result["verdict"]["status"] == "incomplete"  # the failed libraries, as on one host
    assert freeze.verify(job)["status"] == "verified"
    # Every library was built once, each by a host that says what its guard recorded.
    attempts = _attempts(result)
    assert sorted(attempts) == sorted((label, layout) for label in LABELS for layout in LAYOUTS)
    assert all(
        [entry["outcome"] for entry in entries] == ["published"] for entries in attempts.values()
    )
    used = {entry["host"] for entries in attempts.values() for entry in entries}
    listed = {host["host"]: host for host in result["shards"]["hosts"]}
    assert used == set(listed) and len(used) >= min(2, workers + local)
    assert [host["local"] for host in listed.values()].count(True) == (1 if local else 0)
    assert all(host["cpus"] == 2 for host in listed.values() if not host["local"])
    assert all(
        host["guard"]["status"] == "guarded" for host in listed.values() if not host["local"]
    )
    # The job closed: every host ended by itself, and no stage holds a published file.
    assert [process.wait(timeout=120) for process in started] == [0] * workers
    assert json.loads((job / "shards" / "closed").read_text())["reason"] == "built"
    assert not list((job / "shards" / "work").glob("*/tree"))
    # The record a worker wrote under its stage names the job's paths.
    record = json.loads((job / "a" / "record_NN.json").read_text())
    assert record["logic_file"] == str(job / "a" / f"{harness.ARCH}_Stub_a_NN.yaml")
    assert record["library_free_audit"]["file"] == str(job / "audit" / "a_NN.json")
    audit = json.loads((job / "audit" / "a_NN.json").read_text())
    assert str(job / "shards") in audit["denied_roots"]
    assert any(root.startswith(str(job / "shards" / "work")) for root in audit["allowed_roots"])


# --- one writer ------------------------------------------------------------------------------


def test_a_claim_and_an_outcome_have_one_writer_under_contention(tmp_path):
    names = [f"{task}.1" for task in range(40)]
    won = cases.race(tmp_path, names, writers=8)
    winners = {name: [w for w, found in won.items() if name in found] for name in names}
    assert all(len(found) == 1 for found in winners.values()), winners
    assert len({found[0] for found in winners.values()}) > 1  # it was a race
    for name, (writer,) in winners.items():
        assert shards._document(tmp_path / name)["writer"] == writer
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(names)  # no file left over


def test_publishing_again_what_a_file_holds_is_not_a_loss(tmp_path):
    """A link whose answer was lost reports the file it made as existing."""
    first = {"schema": shards.SCHEMA, "host": "one"}
    assert shards._publish(tmp_path / "3.1", first) is True
    assert shards._publish(tmp_path / "3.1", first) is True
    assert shards._publish(tmp_path / "3.1", dict(first, host="two")) is False
    assert shards._document(tmp_path / "3.1") == first
