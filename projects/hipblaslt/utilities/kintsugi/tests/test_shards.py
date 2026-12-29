# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A zero-shot job built by several hosts over one directory is the job one host builds.

Each host is a real process of the worker command with a small CPU budget of its own; the
libraries are the stub's (``parallel_harness``): no generator, scorer or GPU.
"""

import contextlib
import errno
import gc
import json
import os
import platform
import signal
import sys
import threading

import pytest

from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import attest, budget, coverage, driver, freeze, provenance, shards

from . import budget_wiring_cases as wiring
from . import parallel_harness as harness
from . import shard_cases as cases
from .test_budget_wiring import without_helpers

LABELS = cases.LABELS  # 12 libraries; every "refused" one fails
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


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    """``cases.comparable`` of the job one host builds of LABELS when nothing fails."""
    with pytest.MonkeyPatch.context() as patch:
        cases.install(patch, LABELS)
        return cases.comparable(harness.build(tmp_path_factory.mktemp("single") / "job", 12))


NAMES = [f"{label} {layout}" for label in LABELS for layout in LAYOUTS]


def _attempts(result):
    return {(task["type"], task["layout"]): task["attempts"] for task in result["shards"]["tasks"]}


def _outcomes(entries):
    return [entry["outcome"] for entry in entries]


def _task(result, label, layout):
    """The number of the task of a library."""
    rows = result["shards"]["tasks"]
    return next(row["task"] for row in rows if (row["type"], row["layout"]) == (label, layout))


def _claims(job, pid=None):
    """``{(task, attempt): claim}`` of the job, of the host process ``pid`` if given."""
    found = {}
    for path in (job / "shards" / "claims").glob("*"):
        key = shards._key(path.name)
        with contextlib.suppress(OSError, shards.ShardError):
            claim = shards._document(path)
            if key and pid in (None, claim["pid"]):
                found[key] = claim
    return found


def _outcome(job, key):
    return shards._document(job / "shards" / "outcome" / f"{key[0]}.{key[1]}")


def _meanwhile(action):
    """Run ``action`` beside the test; the function returned waits for it and raises what it
    raised (a failed wait included)."""
    raised = []

    def run():
        try:
            action()
        except BaseException as error:  # noqa: BLE001 - handed to the test's thread
            raised.append(error)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()

    def join():
        thread.join(300)
        assert not thread.is_alive(), "the action beside the test did not end"
        if raised:
            raise raised[0]

    return join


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
    # Its guard gave it its own stage and denied it the rest of the shard directory.
    audit = json.loads((job / "audit" / "a_NN.json").read_text())
    assert str(job / "shards") in audit["denied_roots"]
    stages = [root for root in audit["allowed_roots"] if root.startswith(str(job / "shards"))]
    assert len(stages) == 1 and stages[0].endswith("/tree")
    # One trace of the coordinator cannot show what other hosts read.
    with pytest.raises(attest.AttestError, match="sharded build"):
        attest._review(job, b"")


# --- a library process that dies -------------------------------------------------------------


def test_a_library_process_that_dies_costs_its_task_one_more_attempt(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    runs = tmp_path / "runs"
    runs.mkdir()
    cases.steer(monkeypatch, runs=str(runs), die_once=["a TN"])
    job = tmp_path / "shards" / "job"
    hosts(job)
    result = cases.build(job)
    assert cases.comparable(result) == plain
    attempts = _attempts(result)
    assert _outcomes(attempts.pop(("a", "TN"))) == ["dead", "published"]
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    # Its host said so at once: the process pool reported the death, no lease ran out.
    task = next(
        t["task"] for t in result["shards"]["tasks"] if (t["type"], t["layout"]) == ("a", "TN")
    )
    first = _outcome(job, (task, 1))
    assert first["by"] == "host" and first["error"]["type"] == "BrokenProcessPool"
    # No other library ran again: one process each, two for the one that died.
    assert cases.ran(runs) == {name.replace(" ", "-"): 1 + (name == "a TN") for name in NAMES}
    # What the dead attempt wrote stays in its stage; the job holds the second attempt's.
    dead = job / "shards" / "work" / f"{task}.1" / "tree" / "a"
    assert sorted(path.name for path in dead.iterdir()) == [
        f"{harness.ARCH}_Stub_a_TN.yaml",
        "record_TN.json",
    ]
    published = json.loads((job / "a" / "record_TN.json").read_text())["kernels"]
    left = json.loads((dead / "record_TN.json").read_text())["kernels"]
    assert {k["solution_uid"] for k in published}.isdisjoint(k["solution_uid"] for k in left)
    assert freeze.verify(job)["status"] == "verified"


@pytest.mark.parametrize("how", ["die", "die-published"])
def test_a_task_whose_every_attempt_dies_is_the_dead_worker_of_one_host(
    tmp_path, monkeypatch, hosts, how
):
    cases.install(monkeypatch, LABELS)
    harness.steer(monkeypatch, failures={"a TN": how})
    single = harness.build(tmp_path / "single" / "job", 12)
    job = tmp_path / "shards" / "job"
    hosts(job)
    result = cases.build(job)
    expected = cases.comparable(single)
    left = f"{harness.ARCH}_Stub_a_TN.yaml"
    if how == "die-published":
        # One host withdraws the dead worker's file from the job; here it never entered it.
        del expected[f"withdrawn-audit/a__{left}"]
    assert cases.comparable(result) == expected
    row = next(row for row in result["libraries"] if (row["type"], row["layout"]) == ("a", "TN"))
    assert row["error"].startswith("worker: BrokenProcessPool: A process in the process pool")
    assert result["verdict"] == {"status": "failed", "reasons": ["no library file was written"]}
    attempts = _attempts(result)
    assert _outcomes(attempts.pop(("a", "TN"))) == ["dead", "dead"]
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    task = next(
        t["task"] for t in result["shards"]["tasks"] if (t["type"], t["layout"]) == ("a", "TN")
    )
    stages = [
        job / "shards" / "work" / f"{task}.{attempt}" / "tree" / "a" / left for attempt in (1, 2)
    ]
    assert [path.is_file() for path in stages] == [how == "die-published"] * 2


# --- a host that dies, a host that wakes too late ----------------------------------------------


def test_the_libraries_of_a_host_that_dies_are_built_by_another(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    doomed = hosts(job, steer={"hang": NAMES})  # whatever it takes, it never finishes

    def kill():
        cases.until(lambda: len(_claims(job, doomed.pid)) == 2, "the host to take two libraries")
        os.killpg(doomed.pid, signal.SIGKILL)

    join = _meanwhile(kill)
    result = cases.build(job, lease_s=6.0)
    join()
    assert doomed.wait(timeout=60) == -signal.SIGKILL
    assert cases.comparable(result) == plain
    lost = _claims(job, doomed.pid)
    assert len(lost) == 2 and {attempt for _, attempt in lost} == {1}
    rows = {task["task"]: task["attempts"] for task in result["shards"]["tasks"]}
    for task, attempt in lost:
        declared = _outcome(job, (task, attempt))
        assert declared["by"] == "coordinator" and "renewed nothing for 6 s" in declared["reason"]
        first, second = rows.pop(task)
        assert (first["outcome"], second["outcome"]) == ("dead", "published")
        assert first["host"] == lost[task, attempt]["host"] != second["host"]
    assert all(_outcomes(entries) == ["published"] for entries in rows.values())
    assert freeze.verify(job)["status"] == "verified"


def test_a_host_that_wakes_after_its_lease_ran_out_publishes_nothing(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    # Its libraries take long enough to end while it is stopped, and they do end.
    late = hosts(job, steer={"slow": dict.fromkeys(NAMES, 2.0)})

    def freeze_it():
        cases.until(lambda: _claims(job, late.pid), "the host to take a library")
        os.kill(late.pid, signal.SIGSTOP)  # the host only: its libraries go on

    join = _meanwhile(freeze_it)
    result = cases.build(job, lease_s=6.0)
    join()
    assert cases.comparable(result) == plain
    lost = _claims(job, late.pid)
    rows = {task["task"]: task["attempts"] for task in result["shards"]["tasks"]}
    assert lost and all(_outcomes(rows[task]) == ["dead", "published"] for task, _ in lost)
    os.kill(late.pid, signal.SIGCONT)
    assert late.wait(timeout=120) in (0, 4)
    log = (tmp_path / "host-0.log").read_text()
    for task, attempt in lost:
        # It lost: the attempt had an outcome, and what it built stays in its stage.
        assert f"task {task} attempt {attempt}: " in log
        assert _outcome(job, (task, attempt))["by"] == "coordinator"
        assert (job / "shards" / "work" / f"{task}.{attempt}" / "tree").is_dir()
    assert "not published, the attempt already has an outcome" in log
    assert freeze.verify(job)["status"] == "verified"
    assert cases.comparable(result) == plain


# --- records that are not believed -------------------------------------------------------------


def test_a_record_that_is_not_its_attempts_own_is_refused_and_the_task_built_again(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    runs = tmp_path / "runs"
    runs.mkdir()
    cheats = {
        "a NT": ("another library", "its record is of another library"),
        "a TN": ("outside its library", "which is no file of its library"),
        "a TT": ("another library's file", "which is no file of its library"),
        "b NN": ("a file it did not write", "is not a file its worker wrote"),
        "b NT": ("other bytes", "is not the bytes its worker stated"),
    }
    cases.steer(monkeypatch, runs=str(runs), cheat_once={n: how for n, (how, _) in cheats.items()})
    job = tmp_path / "shards" / "job"
    hosts(job)
    result = cases.build(job)
    assert cases.comparable(result) == plain
    attempts = _attempts(result)
    for name, (_, reason) in cheats.items():
        first, second = attempts.pop(tuple(name.split()))
        assert (first["outcome"], second["outcome"]) == ("refused", "published"), name
        assert reason in first["reason"], name
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    assert not (tmp_path / "shards" / "escaped").exists() and not (job / "zz").exists()
    assert freeze.verify(job)["status"] == "verified"


def test_the_record_of_a_host_whose_own_guard_saw_a_violation_is_refused(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    violator = hosts(job, steer={"violate": True})
    result = cases.build(job)
    assert violator.wait(timeout=120) == 4  # it stopped working by itself
    assert "its own guard recorded 1 violations" in (tmp_path / "host-0.log").read_text()
    assert cases.comparable(result) == plain
    refused = [
        entries[0] for entries in _attempts(result).values() if _outcomes(entries) != ["published"]
    ]
    assert refused and all(entry["outcome"] in ("refused", "dead") for entry in refused)
    assert any("recorded 1 violations" in entry["reason"] for entry in refused)
    listed = {host["host"]: host for host in result["shards"]["hosts"]}
    assert listed[refused[0]["host"]]["guard"]["violations"] == 1
    # Nothing it built is in the job.
    published = {
        entry["host"]
        for entries in _attempts(result).values()
        for entry in entries
        if entry["outcome"] == "published"
    }
    assert refused[0]["host"] not in published


# --- stopping and resuming ---------------------------------------------------------------------


def _records(job):
    """The attempts whose outcome is a record."""
    found = set()
    for path in (job / "shards" / "outcome").glob("*"):
        key = shards._key(path.name)
        with contextlib.suppress(OSError, shards.ShardError):
            if key and shards._document(path)["state"] == "record":
                found.add(key)
    return found


def test_cancelling_the_build_stops_the_libraries_of_every_host(tmp_path, monkeypatch, hosts):
    cases.install(monkeypatch, LABELS)
    cases.steer(monkeypatch, hang=NAMES)  # every library runs until it is stopped
    job = tmp_path / "shards" / "job"
    worker = hosts(job)
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: len(_claims(job)) == 4)  # two hosts, two slots each
    assert worker.wait(timeout=120) == 0
    assert json.loads((job / "shards" / "closed").read_text())["reason"] == "cancelled"
    assert not (job / "zero-shot-job.json").exists()
    claims = _claims(job)
    assert len(claims) == 4 and len({claim["host"] for claim in claims.values()}) == 2
    for key in claims:  # each library was stopped by its own host, as the job closed
        outcome = _outcome(job, key)
        assert (outcome["state"], outcome["by"], outcome["closed"]) == ("dead", "host", True)


def test_a_stopped_build_resumes_and_builds_no_published_library_again(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    runs = tmp_path / "runs"
    runs.mkdir()
    cases.steer(monkeypatch, runs=str(runs))
    job = tmp_path / "shards" / "job"
    first = hosts(job)
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: len(_records(job)) >= 4)
    assert first.wait(timeout=120) == 0
    kept = _records(job)
    assert 4 <= len(kept) < 12 and not (job / "zero-shot-job.json").exists()
    # Only a build with the stored plan continues it.
    with pytest.raises(shards.ShardError, match="holds the plan of a sharded build"):
        cases.build(job)
    with pytest.raises(shards.ShardError, match="plan of another build: attempts differ"):
        cases.build(job, resume=True, attempts=3)
    with pytest.raises(shards.ShardError, match="plan of another build: its task 0 is not"):
        driver.build_all(
            harness.ARCH,
            job,
            workers=2,
            options={"seed": 7},
            progress=lambda _: None,
            shards={"lease_s": cases.LEASE_S, "resume": True},
        )
    with monkeypatch.context() as patch:
        patch.setenv(cases.STEER, json.dumps({"manifest": {"sources": "0" * 64}}))
        with pytest.raises(shards.ShardError, match="plan of another build: manifest differ"):
            cases.build(job, resume=True)
    assert _records(job) == kept
    # A worker started once the build is open again (the stopped one had closed the job).
    join = _meanwhile(
        lambda: cases.until(lambda: not (job / "shards" / "closed").exists(), "the resume")
        or hosts(job)
    )
    result = cases.build(job, resume=True)
    join()
    assert cases.comparable(result) == plain
    assert freeze.verify(job)["status"] == "verified"
    # A library published before the stop ran once; one stopped with the build ran again,
    # and that stop took none of its attempts.
    ran = cases.ran(runs)
    rows = {task["task"]: task for task in result["shards"]["tasks"]}
    for task, row in rows.items():
        name = f"{row['type']}-{row['layout']}"
        if (task, 1) in kept:
            assert ran[name] == 1 and _outcomes(row["attempts"]) == ["published"], name
        else:
            assert ran[name] <= 2 and row["attempts"][-1]["outcome"] == "published", name
            assert all(entry.get("uncounted") for entry in row["attempts"][:-1]), name
    # A job that has its record is not built again, with or without resume.
    for settings in ({}, {"resume": True}):
        with pytest.raises(shards.ShardError, match="holds a job record"):
            cases.build(job, **settings)
    assert freeze.verify(job)["status"] == "verified"


def test_a_killed_coordinator_is_resumed_beside_the_host_that_kept_working(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    runs = tmp_path / "runs"
    runs.mkdir()
    cases.steer(monkeypatch, runs=str(runs))
    job = tmp_path / "shards" / "job"
    worker = hosts(job)
    coordinator = cases.coordinate(job, lease_s=6.0, log=tmp_path / "coordinator.log")
    try:
        cases.until(lambda: len(_records(job)) >= 3, "three libraries to be built")
        # A job has one coordinator at a time: this one is at work.
        with pytest.raises(shards.ShardError, match="has a coordinator at work: process"):
            cases.build(job, resume=True, lease_s=6.0)
    finally:
        cases.stop(coordinator)  # with its own libraries: no closed file, no job record
    kept = _records(job)
    assert not (job / "shards" / "closed").exists() and not (job / "zero-shot-job.json").exists()
    result = cases.build(job, resume=True, lease_s=6.0)
    assert worker.wait(timeout=120) == 0  # it worked through the stop and saw the job close
    assert cases.comparable(result) == plain
    assert freeze.verify(job)["status"] == "verified"
    ran = cases.ran(runs)
    mine = {claim["host"] for claim in _claims(job, worker.pid).values()}
    again = []
    for row in result["shards"]["tasks"]:
        name = f"{row['type']}-{row['layout']}"
        if (row["task"], 1) in kept:  # built before the stop, or by the live host after it
            assert ran[name] == 1 and _outcomes(row["attempts"]) == ["published"], name
        if len(row["attempts"]) > 1:
            again.append(row["attempts"])
    # What the dead coordinator's own host was building ran out with the lease; nothing of
    # the live host did.
    assert again and all(_outcomes(entries) == ["dead", "published"] for entries in again)
    assert all("renewed nothing for 6 s" in entries[0]["reason"] for entries in again)
    assert not mine & {entries[0]["host"] for entries in again}


def test_a_coordinator_that_another_took_the_job_from_stops_without_closing_it(
    tmp_path, monkeypatch
):
    cases.install(monkeypatch, LABELS)
    cases.steer(monkeypatch, hang=NAMES)  # it stays in synthesis
    job = tmp_path / "shards" / "job"
    first = cases.coordinate(job, lease_s=4.0, log=tmp_path / "coordinator.log")
    try:
        cases.until(lambda: len(_claims(job)) == 2, "its own host to take two libraries")
        # What a coordinator that resumed the job on another node leaves there.
        mine = shards._document(job / "shards" / "coordinator.json")
        other = dict(mine, token="another-node-1-abcdef", node="another-node", beat=1)
        (job / "shards" / "coordinator.json").write_text(json.dumps(other))
        (job / "shards" / "coordinator.json").chmod(0o600)
        assert first.wait(timeout=120) == 1
    finally:
        cases.stop(first)
    assert "another coordinator took" in (tmp_path / "coordinator.log").read_text()
    # It wrote nothing more into the job: the job is not closed and has no record.
    assert not (job / "shards" / "closed").exists() and not (job / "zero-shot-job.json").exists()
    assert shards._document(job / "shards" / "coordinator.json") == other
    for key in _claims(job):  # its libraries stopped and are the new coordinator's to offer
        outcome = _outcome(job, key)
        assert outcome["state"] == "dead" and "another coordinator took" in outcome["reason"]


def test_a_filesystem_that_answers_late_costs_no_attempt(tmp_path, monkeypatch, plain):
    cases.install(monkeypatch, LABELS)
    read, failed = shards._read, []

    def late(path):
        name = str(path)
        if ("/outcome/" in name or name.endswith("record.json")) and len(failed) < 30:
            if len(failed) % 2 == 0 or len(failed) < 6:  # a few in a row, then every other
                failed.append(name)
                raise OSError(errno.EIO, "the server does not answer", name)
            failed.append(None)
        return read(path)

    monkeypatch.setattr(shards, "_read", late)
    result = cases.build(tmp_path / "shards" / "job")
    assert len(failed) == 30 and any(failed)
    assert cases.comparable(result) == plain
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())


def test_a_file_is_placed_by_a_move_where_links_stay_in_one_directory(tmp_path, monkeypatch):
    (tmp_path / "stage").mkdir()
    (tmp_path / "job").mkdir()
    source, target = tmp_path / "stage" / "x.yaml", tmp_path / "job" / "x.yaml"
    source.write_text("one")
    shards._place(source, target)
    assert target.read_text() == "one" and source.samefile(target)
    shards._place(source, target)  # the answer of the first link was lost: still this file
    other = tmp_path / "stage" / "y.yaml"
    other.write_text("two")
    with pytest.raises(FileExistsError):
        shards._place(other, target)
    assert target.read_text() == "one"

    def link(first, second):
        raise OSError(errno.EXDEV, "links stay within a directory here")

    monkeypatch.setattr(os, "link", link)
    with pytest.raises(FileExistsError):
        shards._place(other, target)
    moved = tmp_path / "job" / "y.yaml"
    shards._place(other, moved)
    assert moved.read_text() == "two" and not other.exists() and target.read_text() == "one"


# --- who may work ------------------------------------------------------------------------------


def test_a_host_that_would_build_other_libraries_refuses_and_says_what_differs(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    settings = {"KINTSUGI_OPERAND_BUDGET_BYTES": "1"}
    other = hosts(job, steer={"manifest": {"numpy": "1.0.0", "settings": settings}})
    cpu = hosts(job, steer={"manifest": {"cpu": "another cpu"}})
    allowed = hosts(job, steer={"manifest": {"cpu": "another cpu"}}, arguments=["--mixed-cpus"])
    result = cases.build(job)
    assert (other.wait(timeout=120), cpu.wait(timeout=120), allowed.wait(timeout=120)) == (3, 3, 0)
    said = [(tmp_path / f"host-{index}.log").read_text() for index in range(3)]
    assert "it differs in numpy, settings: KINTSUGI_OPERAND_BUDGET_BYTES\n" in said[0]
    assert "it differs in cpu\n" in said[1] and "refused" not in said[2]
    assert cases.comparable(result) == plain
    states = {}
    for path in (job / "shards" / "hosts").glob("*.json"):
        if not path.name.endswith(".audit.json"):
            found = json.loads(path.read_text())
            states[found["pid"]] = found
    assert states[other.pid]["state"] == states[cpu.pid]["state"] == "refused"
    assert "numpy" in states[other.pid]["detail"]
    used = {entry["host"] for entries in _attempts(result).values() for entry in entries}
    assert not {states[other.pid]["host"], states[cpu.pid]["host"]} & used
    assert result["shards"]["mixed_cpus"] is False


def test_a_build_that_allows_mixed_cpus_says_so_in_the_job(tmp_path, monkeypatch, hosts, plain):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    cpu = hosts(job, steer={"manifest": {"cpu": "another cpu"}})
    result = cases.build(job, mixed_cpus=True, local=False)
    assert cpu.wait(timeout=120) == 0
    assert cases.comparable(result) == plain
    assert result["shards"]["mixed_cpus"] is True
    assert json.loads((job / "zero-shot-job.json").read_text())["shards"]["mixed_cpus"] is True


def test_the_manifest_states_every_part_and_none_may_be_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(coverage, "toolchain_digest", lambda arch: "a" * 64)
    monkeypatch.setattr(coverage, "fp8_encodings", lambda arch: {"ocp"})
    monkeypatch.setattr(coverage, "generator_digest", lambda: "b" * 64)
    monkeypatch.setattr(coverage, "scorer_digest", lambda arch: "c" * 64)
    monkeypatch.setattr(coverage, "profile_digest", lambda arch: "d" * 64)
    for name in list(os.environ):
        if name.startswith("KINTSUGI_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("KINTSUGI_OPERAND_BUDGET_BYTES", "5")
    monkeypatch.setenv("KINTSUGI_SCORER", "/somewhere/origami-score")
    for name in shards.host_settings():  # what one host may use changes no library
        monkeypatch.setenv(name, "9")
    assert set(shards.host_settings()) >= {
        budget.LIMIT_VARIABLE,
        budget.WORKER_MEMORY_VARIABLE,
        coverage.CACHE_ENV,
    }
    found = shards.manifest("gfxX")
    assert found == {
        "toolchain": {"status": "ok", "sha256": "a" * 64, "fp8_encodings": ["ocp"]},
        "generator": "b" * 64,
        "sources": provenance.sources()["sha256"],
        "package": found["package"],
        "scorer": "c" * 64,
        "profile": "d" * 64,
        "python": platform.python_version(),
        "numpy": found["numpy"],
        "scipy": found["scipy"],
        "cpu": shards.cpu_model(),
        "settings": {
            "KINTSUGI_OPERAND_BUDGET_BYTES": "5",
            "KINTSUGI_SCORER": "/somewhere/origami-score",
        },
    }
    assert len(found["package"]) == 64 and found["numpy"] and found["scipy"] and found["cpu"]
    # The package digest covers data files, not only the Python sources.
    assert found["package"] != found["sources"]
    assert shards.differences(found, found) == []
    other = dict(found, cpu="another", scipy="0", settings={"KINTSUGI_SCORER": "elsewhere"})
    assert shards.differences(found, other) == [
        "cpu",
        "scipy",
        "settings: KINTSUGI_OPERAND_BUDGET_BYTES",
        "settings: KINTSUGI_SCORER",
    ]
    assert "cpu" not in shards.differences(found, other, mixed_cpus=True)
    # A part that cannot be read: no host could be compared with this one.
    monkeypatch.setattr(coverage, "generator_digest", lambda: None)
    monkeypatch.setattr(coverage, "scorer_digest", lambda arch: 1 / 0)
    with pytest.raises(shards.ShardError, match="cannot state its generator, scorer:"):
        shards.Coordinator("gfxX", tmp_path / "job")
    assert not (tmp_path / "job").exists()


# --- whose files are read ----------------------------------------------------------------------


def test_only_files_of_this_user_alone_are_read(tmp_path, monkeypatch, hosts):
    document = {"schema": shards.SCHEMA, "host": "one"}
    assert shards._publish(tmp_path / "1.1", document)
    assert (tmp_path / "1.1").stat().st_mode & 0o777 == 0o600
    assert shards._document(tmp_path / "1.1") == document
    (tmp_path / "1.1").chmod(0o620)
    with pytest.raises(shards.ShardError, match="not a file of this user alone"):
        shards._document(tmp_path / "1.1")
    (tmp_path / "1.2").symlink_to(tmp_path / "1.1")
    with pytest.raises(OSError):
        shards._read(tmp_path / "1.2")
    # A shard directory others can enter: the coordinator does not start, a host does not work.
    cases.install(monkeypatch, LABELS)
    open_job = tmp_path / "open" / "job"
    (open_job / "shards").mkdir(parents=True, mode=0o755)
    (open_job / "shards").chmod(0o755)
    with pytest.raises(shards.ShardError, match="mode 0700"):
        cases.build(open_job)
    assert not (open_job / "shards" / "plan.json").exists()
    job = tmp_path / "shards" / "job"
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: True)
    assert (job / "shards").stat().st_mode & 0o777 == 0o700
    (job / "shards" / "closed").unlink()
    (job / "shards").chmod(0o750)
    assert hosts(job).wait(timeout=120) == 3
    assert "mode 0700" in (tmp_path / "host-0.log").read_text()


# --- the command line --------------------------------------------------------------------------


def test_the_driver_cli_coordinates_a_sharded_build(tmp_path, monkeypatch, capsys):
    from . import zeroshot_fakes as fakes

    fakes.install(monkeypatch)  # the libraries are the fake pool's, built in this process
    monkeypatch.setattr(shards, "manifest", cases.manifest)
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.delenv(coverage.CACHE_ENV, raising=False)
    out = tmp_path / "job"
    arguments = ["--arch", harness.ARCH, "--out", str(out), "--shards"]
    assert driver.main([*arguments, "--shard-lease", "10", "--shard-attempts", "3"]) == 0
    assert "\nCOMPLETE: 4 libraries" in capsys.readouterr().out
    # The discovery cache is inside the job, outside what the freeze seals.
    assert coverage._cache_dir() == out / "shards" / "cache"
    assert freeze.verify(out)["status"] == "verified"
    job = json.loads((out / "zero-shot-job.json").read_text())
    assert (job["shards"]["lease_s"], job["shards"]["attempts"]) == (10.0, 3)
    assert [_outcomes(task["attempts"]) for task in job["shards"]["tasks"]] == [["published"]] * 4
    (host,) = job["shards"]["hosts"]
    assert host["local"] is True and host["guard"]["status"] == "guarded"
    assert job["library_free"]["session"]["violations"] == 0
    # A job with its record is not resumed; the options of a sharded build need --shards.
    audit = (out / "library-free-audit.json").read_bytes()
    for wrong, said in (
        ([*arguments, "--resume"], "holds a job record"),
        (arguments, "exists and is not an empty directory"),
        (["--arch", harness.ARCH, "--out", str(tmp_path / "new"), "--resume"], "need --shards"),
        (["--arch", harness.ARCH, "--out", str(tmp_path / "new"), "--mixed-cpus"], "need --shards"),
        ([*arguments[:3], str(tmp_path / "new"), "--shards", "--resume"], "no sharded build"),
    ):
        with pytest.raises(SystemExit) as stopped:
            driver.main(wrong)
        assert stopped.value.code == 2 and said in capsys.readouterr().err, wrong
    # A refused command leaves the finished job as it was.
    assert (out / "library-free-audit.json").read_bytes() == audit
    assert not (tmp_path / "new").exists() and freeze.verify(out)["status"] == "verified"


def test_the_shard_directory_is_private_before_discovery_caches_into_it(
    tmp_path, monkeypatch, capsys
):
    """The driver keeps its discovery cache in the shard directory: the first file there is
    the cache's, written long before the plan, under the caller's umask."""
    from . import zeroshot_fakes as fakes

    fakes.install(monkeypatch)
    monkeypatch.setattr(shards, "manifest", cases.manifest)
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.delenv(coverage.CACHE_ENV, raising=False)
    plain = driver.served_types

    def served_types(arch, progress=None, workers=1):
        cache = coverage._cache_dir()  # as the cache does when it stores what was probed
        cache.mkdir(parents=True, exist_ok=True)
        (cache / "matrix-stub.json").write_text("{}")
        return plain(arch, progress, workers)

    monkeypatch.setattr(driver, "served_types", served_types)
    out = tmp_path / "job"
    previous = os.umask(0o022)
    try:
        assert driver.main(["--arch", harness.ARCH, "--out", str(out), "--shards"]) == 0
    finally:
        os.umask(previous)
    assert "\nCOMPLETE: 4 libraries" in capsys.readouterr().out
    assert (out / "shards").stat().st_mode & 0o777 == 0o700
    assert (out / "shards" / "cache" / "matrix-stub.json").is_file()
    assert (out / "shards" / "plan.json").is_file() and freeze.verify(out)["status"] == "verified"


def test_a_build_that_ends_before_its_plan_closes_the_job_for_waiting_hosts(
    tmp_path, monkeypatch, hosts
):
    cases.install(monkeypatch, ())  # discovery finds no type to build
    job = tmp_path / "shards" / "job"
    waiting = hosts(job)
    with pytest.raises(ValueError, match="no served type in scope"):
        driver.build_all(harness.ARCH, job, progress=lambda _: None, shards={})
    gc.collect()  # the failed build is gone: its coordinator closes what it had opened
    assert json.loads((job / "shards" / "closed").read_text())["reason"] == "abandoned"
    assert not (job / "shards" / "plan.json").exists()
    assert waiting.wait(timeout=120) == 2
    assert "the job closed before it had a plan" in (tmp_path / "host-0.log").read_text()
    assert hosts(job).wait(timeout=120) == 2  # and one that starts later


def test_an_operators_coverage_cache_is_kept(tmp_path, monkeypatch):
    seen = {}

    def build_all(arch, out_dir, **options):
        seen.update(options, cache=coverage._cache_dir())
        raise shards.ShardError("stop here")

    monkeypatch.setattr(driver, "build_all", build_all)
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.setenv(coverage.CACHE_ENV, str(tmp_path / "cache"))
    arguments = ["--arch", harness.ARCH, "--out", str(tmp_path / "job"), "--shards"]
    with pytest.raises(SystemExit):
        driver.main([*arguments, "--shard-launch", "srun -N1", "--mixed-cpus"])
    assert seen["cache"] == tmp_path / "cache"
    assert seen["shards"] == {"resume": False, "launch": ["srun -N1"], "mixed_cpus": True}


def test_the_coordinator_starts_and_stops_the_workers_it_is_told_to_launch(
    tmp_path, monkeypatch, plain
):
    cases.install(monkeypatch, LABELS)
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(path for path in sys.path if path))
    monkeypatch.setenv(budget.LIMIT_VARIABLE, "2")
    job = tmp_path / "shards" / "job"
    prefix = f"{sys.executable} -m kintsugi.tests.shard_cases relay"
    result = cases.build(job, local=False, launch=[prefix, prefix])
    assert cases.comparable(result) == plain
    logs = sorted((job / "shards" / "launch").iterdir())
    assert [path.name for path in logs] == ["0.log", "1.log"]
    assert all("ended: the job closed" in path.read_text() for path in logs)
    assert len(result["shards"]["hosts"]) == 2


def test_the_status_command_says_what_the_shard_files_hold(tmp_path, monkeypatch, capsys):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    result = cases.build(job)
    assert shards.main(["status", "--job", str(job)]) == 0
    found = json.loads(capsys.readouterr().out)
    assert (found["tasks"], found["recorded"], found["unclaimed"]) == (12, 12, 0)
    assert found["closed"] == "built" and found["running"] == [] and found["dead_attempts"] == []
    assert found["coordinator"]["pid"] == os.getpid()
    assert [host["host"] for host in found["hosts"]] == [
        h["host"] for h in result["shards"]["hosts"]
    ]
    assert shards.main(["status", "--job", str(tmp_path / "nothing")]) == 1
    assert "shards:" in capsys.readouterr().err


# --- helpers on every host ---------------------------------------------------------------------


def test_a_host_lends_the_slots_it_has_no_library_for_to_its_libraries(
    tmp_path, monkeypatch, hosts
):
    cases.install(monkeypatch, ("b",))
    single = harness.build(tmp_path / "single" / "job", 4)
    reference, none = without_helpers(cases.comparable(single))
    assert none == {}
    meet = tmp_path / "meet"
    meet.mkdir()
    # Every library waits until eight processes are alive: four libraries, four helpers.
    monkeypatch.setenv(wiring.STUB, json.dumps({"meet": [str(meet), 8]}))
    job = tmp_path / "shards" / "job"
    worker = hosts(job, cpus=8)
    result = cases.build(job, helpers=driver.SPARE, local=False)
    assert worker.wait(timeout=120) == 0
    assert json.loads((job / "shards" / "plan.json").read_text())["helpers"] == driver.SPARE
    found, rows = without_helpers(cases.comparable(result))
    assert found == reference
    # The host took four libraries on eight slots and lent each the slot nothing waited for.
    assert len(os.listdir(meet)) >= 8 and len(rows) == 4
    for expected, listed, failed in rows.values():
        assert 1 <= expected == len(listed) <= driver.SPARE_MOST and failed is None
        assert [row["exit"] for row in listed] == [0] * expected
    # The helpers' audits came into the job with their libraries, and are sealed.
    helpers = sorted(path.name for path in (job / "audit").glob("*.helper-*.json"))
    assert len(helpers) >= 4 and helpers[0] == "b_NN.helper-1.json"
    assert all(f"audit/{name}" in result["written"] for name in helpers)
    assert freeze.verify(job)["status"] == "verified"


def test_a_host_too_small_for_the_helpers_of_the_plan_refuses(tmp_path, monkeypatch, hosts):
    cases.install(monkeypatch, ("b",))
    monkeypatch.setattr(budget, "_available", lambda: 8)
    monkeypatch.delenv(budget.LIMIT_VARIABLE, raising=False)
    monkeypatch.delenv("SLURM_JOB_ID", raising=False)
    job = tmp_path / "shards" / "job"
    small = hosts(job, cpus=2)
    result = cases.build(job, workers=None, helpers=3)  # four slots a library
    assert small.wait(timeout=120) == 3
    assert "need 4 slots, and the budget grants 2" in (tmp_path / "host-0.log").read_text()
    assert result["verdict"]["status"] == "complete"
    assert [host["local"] for host in result["shards"]["hosts"]] == [True]


# --- the build around the queue -----------------------------------------------------------------


@pytest.mark.parametrize("sharded", [False, True])
def test_forms_are_planned_against_the_accepted_libraries_in_planned_order(
    tmp_path, monkeypatch, sharded
):
    """The order libraries finish in must not decide which one serves a form."""
    from . import zeroshot_fakes as fakes

    fakes.install(monkeypatch, labels=("a", "b", "c"))
    monkeypatch.setattr(shards, "manifest", cases.manifest)
    seen = []

    def accepted_headers(records):
        seen.extend((record["type"], record["layout"]) for record in records)
        return {}

    monkeypatch.setattr(coverage, "accepted_headers", accepted_headers)
    driver.build_all(
        harness.ARCH,
        tmp_path / "job",
        variants="all",
        progress=lambda _: None,
        attestation=lambda: {"status": "guarded", "violations": 0},
        shards={} if sharded else None,
    )
    assert seen == [(label, layout) for label in ("a", "b", "c") for layout in LAYOUTS]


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
