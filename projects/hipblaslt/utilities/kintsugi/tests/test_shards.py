# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A zero-shot job built by several hosts over one directory is the job one host builds.

Each host is a real process of the worker command with a small CPU budget of its own; the
libraries are the stub's (``parallel_harness``): no generator, scorer or GPU.
"""

import contextlib
import errno
import hashlib
import json
import os
import platform
import signal
import sys
import threading
import time
from concurrent.futures import Future

import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import (
    always_on,
    attest,
    budget,
    coverage,
    driver,
    freeze,
    provenance,
    shards,
)

from . import budget_wiring_cases as wiring
from . import parallel_harness as harness
from . import shard_cases as cases
from . import zeroshot_fakes as fakes
from .test_budget_wiring import without_helpers

LABELS = cases.LABELS  # 12 libraries; every "refused" one fails
# What ``cases.build`` passes a coordinator besides its own settings: one made by hand to
# resume such a build must have the same plan.
SAME = {
    "lease_s": cases.LEASE_S,
    "search": driver.search_configuration(),
    "request": driver._asked(),
}
LAYOUTS = ("NN", "NT", "TN", "TT")
NAMES = [f"{label} {layout}" for label in LABELS for layout in LAYOUTS]


@pytest.fixture
def hosts(tmp_path):
    """Start worker hosts (``cases.start``); each is ended with the test, with whatever it
    started."""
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


def _attempts(result):
    return {(task["type"], task["layout"]): task["attempts"] for task in result["shards"]["tasks"]}


def _outcomes(entries):
    return [entry["outcome"] for entry in entries]


def _task(result, label, layout):
    """The number of the task of a library."""
    rows = result["shards"]["tasks"]
    return next(row["task"] for row in rows if (row["type"], row["layout"]) == (label, layout))


def _outcome(job, key):
    return shards._document(job / "shards" / "outcome" / f"{key[0]}.{key[1]}")


def _records(job):
    """The attempts whose outcome is a record."""
    found = set()
    for path in (job / "shards" / "outcome").glob("*"):
        key = shards._key(path.name)
        with contextlib.suppress(OSError, shards.ShardError):
            if key and shards._document(path)["state"] == "record":
                found.add(key)
    return found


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
    if not local:
        cases.others_build(monkeypatch)
    meet = tmp_path / "meet"
    meet.mkdir()
    cases.steer(monkeypatch, meet=[str(meet), workers + local])  # every host builds a library
    job = tmp_path / "shards" / "job"
    started = [hosts(job) for _ in range(workers)]  # they wait for the plan
    result = cases.build(job)
    # The job closed: every host ended by itself.
    assert [process.wait(timeout=120) for process in started] == [0] * workers
    assert json.loads((job / "shards" / "closed").read_text())["reason"] == "built"
    assert cases.comparable(result) == cases.comparable(single)
    # Left out of that comparison: the worker count and CPU budget of the coordinator alone.
    assert (result["workers"], result["cpu_budget"]["cpus"], single["workers"]) == (2, 2, 12)
    assert result["verdict"]["status"] == "incomplete"  # the failed libraries, as on one host
    assert result["verdict"]["reasons"] == single["verdict"]["reasons"]
    assert freeze.verify(job)["status"] == "verified"
    # Every library was built once: a failed library is a result, not offered again.
    attempts = _attempts(result)
    assert sorted(attempts) == sorted((label, layout) for label in LABELS for layout in LAYOUTS)
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    # Every host built some, and the job says what the guard of each recorded in all.
    used = {entry["host"] for entries in attempts.values() for entry in entries}
    listed = {host["host"]: host for host in result["shards"]["hosts"]}
    assert used == set(listed) and len(used) == workers + local
    assert [host["local"] for host in listed.values()].count(True) == (1 if local else 0)
    published = [entry for entries in attempts.values() for entry in entries]
    assert all(entry["guard"]["violations"] in (0, None) for entry in published)
    for host in listed.values():
        assert host["published"] is True and host["state"] == "ended"
        if not host["local"]:
            assert host["cpus"] == 2 and host["guard"] == {"status": "guarded", "violations": 0}
            assert host["audit"]["library_free"] is True and host["audit"]["violations"] == 0
            written = job / "shards" / "hosts" / f"{host['host']}.audit.json"
            assert hashlib.sha256(written.read_bytes()).hexdigest() == host["audit"]["sha256"]
    # A host is named by a random word: the sealed job says nothing of the machines.
    assert all(name.startswith("host-") and len(name) == 21 for name in listed)
    assert platform.node() not in (job / "zero-shot-job.json").read_text()
    # No stage holds a published file, and each publication was recorded before it.
    assert not list((job / "shards" / "work").glob("*/tree"))
    assert len(list((job / "shards" / "published").iterdir())) == 12
    # The batches of the job end with a file that says so.
    ended = shards._document(job / "shards" / "batches" / "2.json")
    assert ended["end"] is True and not (job / "shards" / "batches" / "3.json").exists()
    # The record a worker wrote under its stage names the job's paths.
    record = json.loads((job / "a" / "record_NN.json").read_text())
    assert record["logic_file"] == str(job / "a" / f"{harness.ARCH}_Stub_a_NN.yaml")
    assert record["library_free_audit"]["file"] == str(job / "audit" / "a_NN.json")
    # Its guard gave it its own stage and denied it the rest of the job.
    audit = json.loads((job / "audit" / "a_NN.json").read_text())
    assert str(job) in audit["denied_roots"]
    stages = [root for root in audit["allowed_roots"] if root.startswith(str(job))]
    assert len(stages) == 1 and stages[0].endswith("/tree")
    # The freeze takes no file of the transport for a record of the job.
    (job / "shards" / "record_extra.json").write_text("{}")
    assert freeze.verify(job)["status"] == "verified"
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
    worker = hosts(job)
    result = cases.build(job)
    assert worker.wait(timeout=120) == 0
    assert cases.comparable(result) == plain
    attempts = _attempts(result)
    assert _outcomes(attempts.pop(("a", "TN"))) == ["dead", "published"]
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    # Its host said so at once: the process pool reported the death, no lease ran out.
    task = _task(result, "a", "TN")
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
    assert freeze.verify(job)["status"] == "verified"  # with a logic file left in a stage


@pytest.mark.parametrize("how", ["die", "die-published"])
def test_a_task_whose_every_attempt_dies_is_the_dead_worker_of_one_host(
    tmp_path, monkeypatch, hosts, how
):
    cases.install(monkeypatch, LABELS)
    harness.steer(monkeypatch, failures={"a TN": how})
    single = harness.build(tmp_path / "single" / "job", 12)
    job = tmp_path / "shards" / "job"
    worker = hosts(job)
    result = cases.build(job)
    assert worker.wait(timeout=120) == 0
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
    task = _task(result, "a", "TN")
    stages = [
        job / "shards" / "work" / f"{task}.{attempt}" / "tree" / "a" / left for attempt in (1, 2)
    ]
    assert [path.is_file() for path in stages] == [how == "die-published"] * 2


def test_one_attempt_is_the_rule_of_a_build_on_one_host(tmp_path, monkeypatch):
    cases.install(monkeypatch, LABELS)
    runs = tmp_path / "runs"
    runs.mkdir()
    cases.steer(monkeypatch, runs=str(runs), die_once=["a TN"])
    result = cases.build(tmp_path / "shards" / "job", attempts=1)
    assert _outcomes(_attempts(result)["a", "TN"]) == ["dead"]
    assert result["verdict"] == {"status": "failed", "reasons": ["no library file was written"]}
    assert cases.ran(runs) == {name.replace(" ", "-"): 1 for name in NAMES}


# --- a host that dies, a host that wakes too late ----------------------------------------------


def test_the_libraries_of_a_host_that_dies_are_built_by_another(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    doomed = hosts(job, steer={"hang": NAMES})  # whatever it takes, it never finishes

    def kill():
        cases.until(lambda: len(cases.claims(job, doomed.pid)) == 2, "the host to take two")
        cases.stop(doomed)  # with its libraries

    join = _meanwhile(kill)
    result = cases.build(job, lease_s=6.0)
    join()
    assert doomed.wait(timeout=60) == -signal.SIGKILL
    assert cases.comparable(result) == plain
    lost = cases.claims(job, doomed.pid)
    assert len(lost) == 2 and {attempt for _, attempt in lost} == {1}
    rows = {task["task"]: task["attempts"] for task in result["shards"]["tasks"]}
    for task, attempt in lost:
        declared = _outcome(job, (task, attempt))
        assert declared["by"] == "coordinator" and "renewed nothing for 6 s" in declared["reason"]
        first, second = rows.pop(task)
        assert (first["outcome"], second["outcome"]) == ("dead", "published")
        assert first["host"] == lost[task, attempt]["host"] != second["host"]
    assert all(_outcomes(entries) == ["published"] for entries in rows.values())
    # The dead host is listed as lost, with its last heartbeat: no matter of the verdict.
    dead = next(h for h in result["shards"]["hosts"] if h["host"] == cases.tokens(job)[doomed.pid])
    assert (dead["state"], dead["audit"]) == ("lost", None) and type(dead["beat"]) is int
    # The status command says so too: the coordinator gave it up at its last heartbeat.
    states = {host["host"]: host["state"] for host in shards.status(job)["hosts"]}
    assert states.pop(dead["host"]).startswith("lost (") and set(states.values()) == {"ended"}
    assert freeze.verify(job)["status"] == "verified"


def test_a_host_that_wakes_after_its_lease_ran_out_publishes_nothing(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    # A library of it waits two seconds before it builds: once one has started, it ends
    # while its host is stopped, and it does end.
    runs = tmp_path / "runs"
    runs.mkdir()
    late = hosts(job, steer={"slow": dict.fromkeys(NAMES, 2.0), "runs": str(runs)})

    def freeze_it():
        cases.until(lambda: list(runs.iterdir()), "a library of the host to start")
        os.kill(late.pid, signal.SIGSTOP)  # the host only: its libraries go on

    join = _meanwhile(freeze_it)
    result = cases.build(job, lease_s=6.0)
    join()
    assert cases.comparable(result) == plain
    lost = cases.claims(job, late.pid)
    rows = {task["task"]: task["attempts"] for task in result["shards"]["tasks"]}
    assert lost and all(_outcomes(rows[task]) == ["dead", "published"] for task, _ in lost)
    os.kill(late.pid, signal.SIGCONT)
    assert late.wait(timeout=120) in (0, 4)
    log = (tmp_path / "host-0.log").read_text()
    for task, attempt in lost:  # each was given up by the coordinator
        assert _outcome(job, (task, attempt))["by"] == "coordinator"
    started = {_task(result, *path.name.split(".")[0].split("-")) for path in runs.iterdir()}
    assert started and started <= {task for task, _ in lost}
    for task in started:
        # It lost: the attempt had an outcome, and what its library built stays in its stage.
        assert f"task {task} attempt 1: started" in log
        assert (job / "shards" / "work" / f"{task}.1" / "tree").is_dir()
    assert "not published, the attempt already has an outcome" in log
    assert freeze.verify(job)["status"] == "verified"
    assert cases.comparable(result) == plain


def test_one_reading_of_a_heartbeat_is_no_silence_however_long_the_step_takes(
    tmp_path, monkeypatch
):
    """One reading of a host's heartbeat serves a whole step of the coordinator, and a step
    that publishes a library over a slow link can take longer than the lease."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: True)  # the plan and one complete batch
    host = shards.Host(job)
    assert host.refusal(host.plan(0)) is None
    key = max(host._open())
    assert host._claim(*key) is True
    host._live[key] = Future()  # a library that runs
    host._beat("working")
    queue = shards.Coordinator(harness.ARCH, job, resume=True, **SAME)
    digest = hashlib.sha256((job / "shards" / "tasks" / f"{key[0]}.json").read_bytes())
    task = shards._Task(key[0], "a", "NN", None, Future(), digest.hexdigest())
    beats = {}
    queue._lease(task, beats)
    assert task.claim["host"] == host.token and host.token in beats
    later = shards.time.monotonic() + 2 * cases.LEASE_S
    with monkeypatch.context() as patch:
        patch.setattr(shards.time, "monotonic", lambda: later)
        queue._lease(task, beats)  # the step goes on with that reading: no silence
        assert not (job / "shards" / "outcome" / f"{key[0]}.{key[1]}").exists()
        queue._lease(task, {})  # a new reading without a new heartbeat: the lease ran out
    declared = _outcome(job, key)
    assert declared["by"] == "coordinator" and "renewed nothing for 10 s" in declared["reason"]
    queue.close("stopped")


# --- records that are not believed -------------------------------------------------------------


def test_a_record_that_is_not_its_attempts_own_is_refused_and_the_task_built_again(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    runs = tmp_path / "runs"
    runs.mkdir()
    unnamed = "its record does not name exactly the files of its library"
    cheats = {
        "a NT": ("another library", "its record is of another library"),
        "a TN": ("outside its library", unnamed),
        "a TT": ("another library's file", unnamed),
        "b NN": ("a file it did not write", unnamed),
        "b NT": ("other bytes", "is not the bytes its worker stated"),
        "b TN": ("another verdict", "its record is not the record file it wrote"),
        "b TT": ("no sha256", "its record states no sha256 for a file it names"),
    }
    cases.steer(monkeypatch, runs=str(runs), cheat_once={n: how for n, (how, _) in cheats.items()})
    job = tmp_path / "shards" / "job"
    worker = hosts(job)
    result = cases.build(job)
    assert worker.wait(timeout=120) == 0
    assert cases.comparable(result) == plain
    attempts = _attempts(result)
    for name, (_, reason) in cheats.items():
        first, second = attempts.pop(tuple(name.split()))
        assert (first["outcome"], second["outcome"]) == ("refused", "published"), name
        assert reason in first["reason"], (name, first["reason"])
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    assert not (tmp_path / "shards" / "escaped").exists() and not (job / "zz").exists()
    assert not (job / "a" / "record_unwritten.json").exists()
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
    mine = listed[refused[0]["host"]]
    assert mine["audit"]["violations"] == 1 and mine["audit"]["library_free"] is False
    # Nothing it built is in the job, so its audit is no matter of the verdict.
    assert mine["published"] is False


def test_an_outcome_must_be_of_the_claim_that_took_the_attempt(tmp_path, monkeypatch):
    """A host takes an attempt once in its life, and what it publishes carries its claim."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: True)  # the plan and one complete batch
    (job / "shards" / "closed").unlink()
    plan = shards._document(job / "shards" / "plan.json")
    first, second = shards.Host(job), shards.Host(job)
    for host in (first, second):
        assert host.refusal(host.plan(0)) is None  # as a host that is not the coordinator's
    # What the cancelled build's own host had not taken is open, to both alike.
    assert len(first._open()) >= 2 and first._open() == second._open()
    key = max(first._open())  # one the cancelled build's host never took
    assert first._claim(*key) is True
    claim = shards._document(job / "shards" / "claims" / f"{key[0]}.{key[1]}")
    assert claim["host"] == first.token and len(claim["nonce"]) == 32
    assert claim["plan"] == hashlib.sha256(shards._data(plan)).hexdigest()
    assert key not in first._open() and key not in second._open()
    # Not twice, by anyone: not even by itself when the claim is gone from the directory.
    assert second._claim(*key) is False and key not in second._nonces  # it looked, wrote nothing
    (job / "shards" / "claims" / f"{key[0]}.{key[1]}").unlink()
    assert first._claim(*key) is False and key not in first._open()
    # An attempt is open only with its offer, and never once it has an outcome.
    assert second._claim(key[0], 2) is False
    other = min(first._open())
    shards._publish(job / "shards" / "outcome" / f"{other[0]}.{other[1]}", {"schema": "x"})
    assert first._claim(*other) is False
    # A file among the offers that is no offer of this plan is looked past.
    (job / "shards" / "offers" / f"{other[0]}.7").write_text("{}")
    assert (other[0], 7) in second._open() and second._claim(other[0], 7) is False
    assert other in second._open() and (other[0], 7) not in second._open()
    # A retry is found by the name of its offer where the offers cannot be listed.
    listed = shards._names
    monkeypatch.setattr(
        shards,
        "_names",
        lambda directory, mark: (
            set() if os.path.basename(directory) == "offers" else listed(directory, mark)
        ),
    )
    offer = {"schema": shards.SCHEMA, "plan": claim["plan"], "task": key[0], "attempt": 2}
    assert shards._publish(job / "shards" / "offers" / f"{key[0]}.2", offer)
    third = shards.Host(job)
    assert third.refusal(third.plan(0)) is None
    assert (key[0], 2) in third._open() and third._claim(key[0], 2) is True
    # What a host publishes names the claim: plan, task file, attempt, host and nonce.
    bound = first._bound(key)
    task = (job / "shards" / "tasks" / f"{key[0]}.json").read_bytes()
    assert bound["task_sha256"] == hashlib.sha256(task).hexdigest()
    assert (bound["host"], bound["nonce"]) == (first.token, claim["nonce"])


# --- stopping and resuming ---------------------------------------------------------------------


def test_cancelling_the_build_stops_the_libraries_of_every_host(tmp_path, monkeypatch, hosts):
    cases.install(monkeypatch, LABELS)
    cases.steer(monkeypatch, hang=NAMES)  # every library runs until it is stopped
    job = tmp_path / "shards" / "job"
    worker = hosts(job)
    deadline = shards.time.monotonic() + 120  # cancelled in any case: no library ever ends
    with pytest.raises(Cancelled):
        cases.build(  # two hosts, two each
            job,
            cancelled=lambda: len(cases.claims(job)) == 4 or shards.time.monotonic() > deadline,
        )
    assert worker.wait(timeout=120) == 0
    assert json.loads((job / "shards" / "closed").read_text())["reason"] == "cancelled"
    assert not (job / "zero-shot-job.json").exists()
    claims = cases.claims(job)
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
    with fakes.session(tmp_path):  # the coordinator's session, as the command line has one
        with pytest.raises(Cancelled):
            cases.build(job, cancelled=lambda: len(_records(job)) >= 4)
        assert first.wait(timeout=120) == 0
        kept = _records(job)
        assert 4 <= len(kept) < 12 and not (job / "zero-shot-job.json").exists()
        scope = (job / "scope.json").read_bytes()
        # Only a build with the stored plan, scope and libraries continues it, and one that
        # is refused changes nothing.
        with pytest.raises(shards.ShardError, match="holds the plan of a sharded build"):
            cases.build(job)
        with pytest.raises(shards.ShardError, match="plan of another build: attempts differ"):
            cases.build(job, resume=True, attempts=3)
        resumed = {"lease_s": cases.LEASE_S, "resume": True}
        with pytest.raises(shards.ShardError, match="plan of another build: request differ"):
            driver.build_all(
                harness.ARCH, job, types=["a"], progress=lambda _: None, shards=resumed
            )
        attached = {"post_selection": ["UseBias"]}
        with pytest.raises(shards.ShardError, match="plan of another build: request differ"):
            driver.build_all(
                harness.ARCH, job, always_on=attached, progress=lambda _: None, shards=resumed
            )
        with pytest.raises(shards.ShardError, match="plan of another build: search differ"):
            driver.build_all(
                harness.ARCH, job, options={"seed": 7}, progress=lambda _: None, shards=resumed
            )
        with monkeypatch.context() as patch:
            patch.setenv(cases.STEER, json.dumps({"manifest": {"sources": "0" * 64}}))
            with pytest.raises(shards.ShardError, match="plan of another build: manifest differ"):
                cases.build(job, resume=True)
        assert _records(job) == kept and (job / "scope.json").read_bytes() == scope
        assert json.loads((job / "shards" / "closed").read_text())["reason"] == "cancelled"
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
    for row in result["shards"]["tasks"]:
        name = f"{row['type']}-{row['layout']}"
        if (row["task"], 1) in kept:
            assert ran[name] == 1 and _outcomes(row["attempts"]) == ["published"], name
        else:
            assert ran[name] <= 2 and row["attempts"][-1]["outcome"] == "published", name
            assert all(entry.get("uncounted") for entry in row["attempts"][:-1]), name
    # A job that has its record is not built again, with or without resume.
    for settings in ({}, {"resume": True}):
        with pytest.raises(shards.ShardError, match="holds a job record"):
            cases.build(job, **settings)
    assert freeze.verify(job)["status"] == "verified"


def test_a_resume_is_held_to_the_scope_the_stopped_build_wrote(tmp_path, monkeypatch):
    """Also where its coordinator stopped before a batch was complete."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: True)
    (job / "shards" / "batches" / "1.json").unlink()  # as if it had stopped before that
    scope = json.loads((job / "scope.json").read_text())
    resumed = shards.Coordinator(harness.ARCH, job, resume=True, **SAME)
    with pytest.raises(shards.ShardError, match="its scope differs"):
        resumed.scope(dict(scope, types=scope["types"][:1]))
    resumed.scope(scope)
    resumed.close("stopped")


def test_a_job_with_nothing_but_its_plan_is_resumed_by_the_same_request_only(tmp_path, monkeypatch):
    """The plan holds what was asked of the build: its types, forms and MX cases, its pins
    and attachments, its request and a scorer profile the caller gave. A coordinator that
    stopped right after its plan left no task to compare a resume with."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    attached = always_on.parse({"post_selection": ["UseBias"]})
    asked = driver._asked(settings=attached, mx_cases={"required": ["b", "a"], "excluded": []})
    first = shards.Coordinator(harness.ARCH, job, **dict(SAME, request=asked))
    first._open()  # its plan, and nothing after it
    first.close("stopped")
    assert shards._document(job / "shards" / "plan.json")["request"]["always_on"] == {
        "in_process": {},
        "post_selection": ["UseBias"],
    }
    before = {path: path.read_bytes() for path in job.rglob("*") if path.is_file()}
    others = [
        driver._asked(),
        driver._asked(settings=attached),
        driver._asked(["a"], settings=attached, mx_cases={"required": ["a", "b"], "excluded": []}),
        dict(asked, request={"constraints": {"sizes": [1]}}),
        dict(asked, profile={"device": "another"}),
        dict(asked, variants={"all": True, "classes": [], "forms": []}),
    ]
    for other in others:
        with pytest.raises(shards.ShardError, match="plan of another build: request differ"):
            shards.Coordinator(harness.ARCH, job, **dict(SAME, resume=True, request=other))
    assert {path: path.read_bytes() for path in job.rglob("*") if path.is_file()} == before
    # The same request in another order of its MX cases is the same request.
    same = driver._asked(settings=attached, mx_cases={"excluded": [], "required": ["a", "b"]})
    shards.Coordinator(harness.ARCH, job, **dict(SAME, resume=True, request=same)).close("stopped")


def test_a_resume_watches_also_for_a_heartbeat_that_is_not_to_be_seen(tmp_path, monkeypatch):
    """Only what a coordinator said itself spares a resume the watch: where its heartbeat
    cannot be seen the resume waits for half the lease, and gives way to one that appears."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: True, lease_s=4.0)
    heartbeat = job / "shards" / "coordinator.json"
    was = heartbeat.read_bytes()
    heartbeat.unlink()
    settings = dict(SAME, lease_s=4.0, resume=True)
    began = time.monotonic()
    shards.Coordinator(harness.ARCH, job, **settings).close("stopped")
    assert time.monotonic() - began >= 2.0
    join = _meanwhile(lambda: (time.sleep(0.5), heartbeat.write_bytes(was)))
    with pytest.raises(shards.ShardError, match="has a coordinator at work"):
        shards.Coordinator(harness.ARCH, job, **settings)
    join()


def test_a_late_batch_the_stopped_build_planned_is_found_by_the_file_that_ends_them(
    tmp_path, monkeypatch
):
    """A resume that plans no late batch closes the job's batches with a file of its own
    making: it is refused by the batch that is there, whatever a look for it answers."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    with fakes.session(tmp_path):
        with pytest.raises(Cancelled):
            cases.build(job, cancelled=lambda: len(_records(job)) >= 4)
        first = shards._document(job / "shards" / "batches" / "1.json", shards.MAX_RECORD)
        late = dict(first, batch=2, first=len(first["tasks"]), tasks=["0" * 64])
        assert shards._publish(job / "shards" / "batches" / "2.json", late)
        seen = os.path.lexists

        def unseen(path):  # what a look for the file answers when its directory does not
            return not str(path).endswith("batches/2.json") and seen(path)

        monkeypatch.setattr(os.path, "lexists", unseen)
        with pytest.raises(shards.ShardError, match="a batch 2, which this build did not plan"):
            cases.build(job, resume=True)
    assert not (job / "zero-shot-job.json").exists()
    assert shards._document(job / "shards" / "batches" / "2.json", shards.MAX_RECORD) == late


def test_a_resume_that_plans_no_library_takes_no_job_and_writes_no_record(tmp_path, monkeypatch):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: True)  # the plan and one complete batch
    resumed = shards.Coordinator(harness.ARCH, job, resume=True, **SAME)
    resumed.scope(json.loads((job / "scope.json").read_text()))
    with resumed.batch() as submit:
        submit.lend()  # its discovery planned nothing
    with pytest.raises(shards.ShardError, match="which this build did not plan"):
        resumed.close()
    with pytest.raises(shards.ShardError, match="is not this build's"):
        resumed.finish(job / "zero-shot-job.json", b"{}")
    assert not (job / "zero-shot-job.json").exists()
    assert not (job / "shards" / "owner.1").exists()


def test_a_last_heartbeat_that_cannot_be_read_is_no_lost_host(tmp_path, monkeypatch):
    """What the guard of a host with a library in the job recorded by its end must be read."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    section, read = shards.Coordinator.section, shards._read

    def unread(path, *limit):
        if os.path.basename(os.path.dirname(path)) == "hosts":
            raise OSError(errno.EIO, "the server does not answer", str(path))
        return read(path, *limit)

    def sealing(self):
        monkeypatch.setattr(shards, "_read", unread)
        return section(self)

    monkeypatch.setattr(shards.Coordinator, "section", sealing)
    with pytest.raises(shards.ShardError, match="last heartbeat of the host .* cannot be read"):
        cases.build(job, lease_s=4.0)
    assert not (job / "zero-shot-job.json").exists()


def test_what_a_stopped_coordinators_host_built_under_a_violation_is_built_again(
    tmp_path, monkeypatch, plain
):
    """The session of a coordinator that stopped is in no job record: what its own host
    built stands on what each outcome states of that session's guard."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    journals = job / "shards" / "published"
    with fakes.session(tmp_path):
        with pytest.raises(Cancelled):
            cases.build(job, cancelled=lambda: len(list(journals.glob("*"))) >= 2)
        name = sorted(path.name for path in journals.iterdir())[0]
        path = job / "shards" / "outcome" / name
        outcome = json.loads(path.read_text())
        assert outcome["guard"] == {"status": "guarded", "violations": 0}
        path.write_text(json.dumps(dict(outcome, guard={"status": "guarded", "violations": 1})))
        result = cases.build(job, resume=True)
    rows = {f"{row['task']}.1": row["attempts"] for row in result["shards"]["tasks"]}
    first, second = rows[name]
    assert (first["outcome"], second["outcome"]) == ("refused", "published")
    assert "recorded 1 violations" in first["reason"]
    # What it had published left the job before the library was built again.
    assert cases.comparable(result) == plain
    assert freeze.verify(job)["status"] == "verified"


def test_a_build_whose_own_host_ends_fails_instead_of_waiting(tmp_path, monkeypatch):
    cases.install(monkeypatch, LABELS)
    monkeypatch.setattr(shards.Host, "misplaced", lambda self, plan: "another directory here")
    with pytest.raises(shards.ShardError, match="the coordinator's own host ended"):
        cases.build(tmp_path / "shards" / "job")


def test_a_build_whose_own_host_ends_without_a_word_fails_too(tmp_path, monkeypatch):
    cases.install(monkeypatch, LABELS)
    monkeypatch.setattr(shards.Host, "run", lambda self, plan=None, wait_s=0: 0)
    with pytest.raises(shards.ShardError, match=r"the coordinator's own host ended \(0\)"):
        cases.build(tmp_path / "shards" / "job")


def test_a_journal_whose_files_are_gone_is_no_publication(tmp_path, monkeypatch, plain):
    """A coordinator that resumes a job holds a finished publication to the job's files."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    journals = job / "shards" / "published"
    with fakes.session(tmp_path):
        with pytest.raises(Cancelled):
            cases.build(job, lease_s=4.0, cancelled=lambda: len(list(journals.glob("*"))) >= 2)
        name = sorted(path.name for path in journals.iterdir())[0]
        files = shards._document(journals / name)["files"]
        (job / next(file for file in files if "/record_" in file)).unlink()
        result = cases.build(job, lease_s=4.0, resume=True)
    rows = {f"{row['task']}.1": row["attempts"] for row in result["shards"]["tasks"]}
    first, second = rows[name]
    assert (first["outcome"], second["outcome"]) == ("refused", "published")
    assert "a file of its record is missing" in first["reason"]
    # What was left of it went out of the job before the library was built again.
    assert cases.comparable(result) == plain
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
    # Its own libraries never end: it holds two of them when it is killed.
    held = {"runs": str(runs), "hang": NAMES}
    coordinator = cases.coordinate(job, lease_s=6.0, steer=held, log=tmp_path / "coordinator.log")
    try:
        cases.until(lambda: len(_records(job)) >= 3, "three libraries to be built")
        # A job has one coordinator at a time: this one is at work.
        with pytest.raises(shards.ShardError, match="has a coordinator at work"):
            cases.build(job, resume=True, lease_s=6.0)
        gone = cases.tokens(job)[coordinator.pid]
    finally:
        cases.stop(coordinator)  # with its own libraries: no closed file, no job record
    kept = _records(job)
    assert not (job / "shards" / "closed").exists() and not (job / "zero-shot-job.json").exists()
    result = cases.build(job, resume=True, lease_s=6.0)
    assert worker.wait(timeout=120) == 0  # it worked through the stop and saw the job close
    assert freeze.verify(job)["status"] == "verified"
    ran = cases.ran(runs)
    mine = {claim["host"] for claim in cases.claims(job, worker.pid).values()}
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
    # The job is that of an unbroken build. What the killed coordinator had published is
    # not judged again: its own host is listed as a coordinator's, as this build's is.
    assert cases.comparable(result) == plain
    listed = {host["host"]: host for host in result["shards"]["hosts"]}
    assert listed[gone]["local"] is True and listed[gone]["state"] == "lost"
    assert type(listed[gone]["beat"]) is int and listed[gone]["audit"] is None
    assert all(listed[host]["local"] is False for host in mine)


def test_a_coordinator_that_another_took_the_job_from_stops_without_closing_it(
    tmp_path, monkeypatch
):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    first = cases.coordinate(
        job, lease_s=4.0, steer={"hang": NAMES}, log=tmp_path / "coordinator.log"
    )
    try:
        cases.until(lambda: len(cases.claims(job)) == 2, "its own host to take two libraries")
        # What a coordinator that resumed the job on another node leaves there: the file
        # that makes the job its own, then its heartbeat.
        mine = shards._document(job / "shards" / "coordinator.json")
        other = dict(mine, token="coordinator-0123456789abcdef", beat=1)
        taken = {"schema": shards.SCHEMA, "coordinator": other["token"]}
        assert shards._publish(job / "shards" / "owner.1", taken)
        for _ in range(240):  # until it has read it: it may have been writing its own
            (job / "shards" / "coordinator.json").write_text(json.dumps(other))
            with contextlib.suppress(Exception):
                first.wait(timeout=0.5)
                break
        assert first.wait(timeout=120) == 1
    finally:
        cases.stop(first)
    assert "another coordinator took" in (tmp_path / "coordinator.log").read_text()
    # It wrote nothing more into the job: the job is not closed and has no record.
    assert not (job / "shards" / "closed").exists() and not (job / "zero-shot-job.json").exists()
    assert shards._document(job / "shards" / "coordinator.json") == other
    for key in cases.claims(job):  # its libraries stopped: the new coordinator's to offer
        outcome = _outcome(job, key)
        assert outcome["state"] == "dead" and "another coordinator took" in outcome["reason"]


def test_a_coordinator_superseded_during_its_merge_writes_no_job_record(tmp_path, monkeypatch):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    report, pause = coverage.report, threading.Event()

    def taken(*arguments, **options):
        # What a coordinator that resumed the job elsewhere leaves, while this one merges.
        path = job / "shards" / "coordinator.json"
        other = dict(shards._document(path), token="coordinator-0123456789abcdef", beat=1)
        taken = {"schema": shards.SCHEMA, "coordinator": other["token"]}
        assert shards._publish(job / "shards" / "owner.1", taken)
        for _ in range(400):  # until this one's heartbeat has read it, 20 s at most
            if "kintsugi-shard-coordinator" not in {t.name for t in threading.enumerate()}:
                break
            path.write_text(json.dumps(other))
            pause.wait(0.05)
        return report(*arguments, **options)

    monkeypatch.setattr(coverage, "report", taken)
    with pytest.raises(shards.ShardError, match="another coordinator took"):
        cases.build(job, lease_s=4.0)
    assert not (job / "zero-shot-job.json").exists()
    assert shards._document(job / "shards" / "coordinator.json")["token"].endswith("abcdef")


@pytest.mark.parametrize("how", ["removed", "changed"])
def test_a_job_changed_under_its_coordinator_is_not_frozen(tmp_path, monkeypatch, how):
    """The fence of a coordinator rests on time. One that was stopped between its fence and
    the step after it, for longer than half a lease, while the job was resumed, wakes and
    takes that step in a job that is another coordinator's now. What both wrote is not
    sealed: the freeze of that job fails."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    report = coverage.report

    def late(*arguments, **options):
        found = report(*arguments, **options)
        # The step the stopped coordinator had pending lands after the library was accepted.
        target = job / "a" / "record_NN.json"
        if how == "removed":
            target.unlink()
        else:
            target.write_text(target.read_text() + " ")
        return found

    monkeypatch.setattr(coverage, "report", late)
    result = cases.build(job)
    assert result["freeze"]["status"] == "refused"
    assert "a/record_NN.json" in result["freeze"]["reason"]
    assert freeze.verify(job)["status"] != "verified"


def test_two_builds_that_begin_at_once_in_one_directory_are_one(tmp_path, monkeypatch):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    first = shards.Coordinator(harness.ARCH, job)
    with pytest.raises(shards.ShardError, match="has a coordinator at work"):
        shards.Coordinator(harness.ARCH, job)
    assert shards._document(job / "shards" / "owner")["coordinator"] == first.token
    first.close()


def test_two_resumes_that_begin_at_once_in_one_directory_are_one(tmp_path, monkeypatch):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: True)
    settings = dict(SAME, resume=True)
    # Both find a coordinator that stopped; the job is the one's that takes it first.
    first = shards.Coordinator(harness.ARCH, job, **settings)
    second = shards.Coordinator(harness.ARCH, job, **settings)
    first._own_it()
    with pytest.raises(shards.ShardError, match="has a coordinator at work"):
        second._own_it()
    assert shards._document(job / "shards" / "owner.1")["coordinator"] == first.token
    assert shards._document(job / "shards" / "coordinator.json")["token"] == first.token
    first.close("stopped")
    second.close("stopped")
    third = shards.Coordinator(harness.ARCH, job, **settings)  # the next resume of the job
    third._own_it()
    assert shards._document(job / "shards" / "owner.2")["coordinator"] == third.token
    third.close("stopped")


def test_a_resume_takes_a_job_only_from_the_heartbeat_it_watched(tmp_path, monkeypatch):
    """Discovery and planning lie between the watch of a resume and its takeover. A
    coordinator that was only held up and has gone on since keeps its job, and the resume
    changes no file."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: True)
    resume = shards.Coordinator(harness.ARCH, job, **dict(SAME, resume=True))
    heartbeat = job / "shards" / "coordinator.json"
    was = shards._document(heartbeat)
    heartbeat.write_text(json.dumps(dict(was, beat=was["beat"] + 1)))  # it wakes and goes on
    before = {path: path.read_bytes() for path in job.rglob("*") if path.is_file()}
    with pytest.raises(shards.ShardError, match="has a coordinator at work"):
        resume._own_it()
    assert {path: path.read_bytes() for path in job.rglob("*") if path.is_file()} == before
    assert not (job / "shards" / "owner.1").exists()
    resume.close("stopped")


def test_a_heartbeat_written_after_the_job_passed_on_gives_no_leave(tmp_path, monkeypatch):
    """A resume makes its owner file and then reads the heartbeat; a coordinator writes its
    heartbeat and then asks for an owner file. Whichever comes second sees the other."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    first = shards.Coordinator(harness.ARCH, job, lease_s=600.0)  # no heartbeat of its own soon
    at, beat = first._state["beat_at"], first._state["beat"]
    taken = {"schema": shards.SCHEMA, "coordinator": "coordinator-0123456789abcdef"}
    assert shards._publish(job / "shards" / "owner.1", taken)
    assert not shards._pulse(first.files, first.token, 0, first._state)
    assert first._state["superseded"] and first._state["beat_at"] == at
    assert shards._document(job / "shards" / "coordinator.json")["beat"] == beat + 1
    with pytest.raises(shards.ShardError, match="another coordinator took"):
        first._fence()
    first.close("stopped")
    assert not (job / "shards" / "closed").exists()  # the job is not its own to close


def test_a_coordinator_that_lost_its_job_unnoticed_does_not_close_it(tmp_path, monkeypatch):
    """``closed`` stops the hosts of a job: those of the coordinator that took it go on."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    first = shards.Coordinator(harness.ARCH, job, lease_s=600.0)  # its heartbeat looks late
    taken = {"schema": shards.SCHEMA, "coordinator": "coordinator-0123456789abcdef"}
    assert shards._publish(job / "shards" / "owner.1", taken)
    first.close("cancelled")
    assert not (job / "shards" / "closed").exists()


def test_the_last_heartbeat_of_a_host_is_written_again_until_it_is_there(tmp_path, monkeypatch):
    """It says what the host's guard had recorded by its end: one failed write must not
    make a host with a violation a lost one."""
    host = shards.Host(tmp_path / "job")
    host._plan, host._digest = {"lease_s": 5.0}, "0" * 64
    beat, failed = host._beat, []

    def late(*arguments):
        if not failed:
            failed.append(arguments)
            raise OSError(errno.EIO, "no answer")
        return beat(*arguments)

    monkeypatch.setattr(host, "_beat", late)
    audit = {"sha256": "1" * 64, "violations": 2, "library_free": False}
    host.finish(audit)
    found = shards._document(host.files.host(host.token))
    assert failed and found["state"] == "ended" and found["audit"] == audit
    assert found["guard"] == {"status": "guarded", "violations": 2}


def test_a_link_to_a_directory_in_a_job_is_not_entered(tmp_path):
    """Neither the freeze nor the withdrawal of unreported files enters one, as neither did
    before a sharded job's transport was left out of them."""
    job, other = tmp_path / "job", tmp_path / "other"
    (job / "a").mkdir(parents=True)
    other.mkdir()
    (job / "a" / "x.yaml").write_text("x")
    (other / "y.yaml").write_text("y")
    (job / "link").symlink_to(other, target_is_directory=True)
    assert freeze._logic_files(job) == ["a/x.yaml"]
    assert freeze._logic_under(job, freeze.unfrozen(True)) == ["a/x.yaml"]
    quarantine = job / "withdrawn-audit"
    quarantine.mkdir()
    driver._withdraw_unreported(job, quarantine, [{"logic_file": str(job / "a" / "x.yaml")}])
    assert (other / "y.yaml").read_text() == "y" and list(quarantine.iterdir()) == []


def test_a_host_whose_coordinator_went_quiet_finishes_and_leaves(tmp_path, monkeypatch, hosts):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    runs = tmp_path / "runs"
    runs.mkdir()
    worker = hosts(job, steer={"runs": str(runs), "slow": dict.fromkeys(NAMES, 1.0)})
    coordinator = cases.coordinate(
        job, lease_s=4.0, steer={"hang": NAMES}, log=tmp_path / "coordinator.log"
    )
    try:
        cases.until(lambda: cases.claims(job, worker.pid), "the host to take a library")
    finally:
        cases.stop(coordinator)
    # No coordinator renews its heartbeat: the host ends what it runs, takes nothing new.
    assert worker.wait(timeout=120) == 5
    assert "the coordinator went quiet" in (tmp_path / "host-0.log").read_text()
    mine = cases.claims(job, worker.pid)
    assert mine and all(_outcome(job, key)["state"] == "record" for key in mine)
    assert sum(cases.ran(runs).values()) == len(mine) < 12
    assert not (job / "shards" / "closed").exists()


def test_a_filesystem_that_answers_late_costs_no_attempt(tmp_path, monkeypatch, plain):
    cases.install(monkeypatch, LABELS)
    read, failed = shards._read, []

    def late(path, *limit):
        name = str(path)
        if ("/outcome/" in name or name.endswith("record.json")) and len(failed) < 30:
            if len(failed) % 2 == 0 or len(failed) < 6:  # a few in a row, then every other
                failed.append(name)
                raise OSError(errno.EIO, "the server does not answer", name)
            failed.append(None)
        return read(path, *limit)

    monkeypatch.setattr(shards, "_read", late)
    result = cases.build(tmp_path / "shards" / "job")
    assert len(failed) == 30 and any(failed)
    assert cases.comparable(result) == plain
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())


def test_a_claim_or_an_offer_the_filesystem_failed_on_is_written_again(
    tmp_path, monkeypatch, plain
):
    """With one host nobody else takes what it could not claim, and no host takes a retry
    whose offer is not there."""
    cases.install(monkeypatch, LABELS)
    runs = tmp_path / "runs"
    runs.mkdir()
    cases.steer(monkeypatch, runs=str(runs), die_once=["a TN"])
    publish = shards._publish
    failed, most = {"claims": [], "offers": []}, {"claims": 4, "offers": 1}

    def failing(path, document):
        kind, name = os.path.basename(os.path.dirname(path)), str(path)
        if kind in failed and name not in failed[kind] and len(failed[kind]) < most[kind]:
            failed[kind].append(name)
            if kind == "claims" and len(failed[kind]) % 2 == 0:
                publish(path, document)  # the file was made, and the answer was lost
            raise OSError(errno.EIO, "the server does not answer", name)
        return publish(path, document)

    monkeypatch.setattr(shards, "_publish", failing)
    result = cases.build(tmp_path / "shards" / "job")
    assert {kind: len(names) for kind, names in failed.items()} == most
    assert cases.comparable(result) == plain
    attempts = _attempts(result)
    assert _outcomes(attempts.pop(("a", "TN"))) == ["dead", "published"]
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    # Every library ran once and the one that died twice: no claim was lost or taken twice.
    assert cases.ran(runs) == {name.replace(" ", "-"): 1 + (name == "a TN") for name in NAMES}


def test_a_library_whose_outcome_is_never_written_is_given_up_and_built_again(
    tmp_path, monkeypatch, plain
):
    cases.install(monkeypatch, LABELS)
    outcome, stuck = shards.Host._outcome, []

    def unwritten(self, key, **fields):
        if not stuck:
            stuck.append(key)
        if key == stuck[0]:
            return None  # as where the filesystem refuses this file for good
        return outcome(self, key, **fields)

    monkeypatch.setattr(shards.Host, "_outcome", unwritten)
    result = cases.build(tmp_path / "shards" / "job", lease_s=4.0)
    assert cases.comparable(result) == plain
    rows = {task["task"]: task["attempts"] for task in result["shards"]["tasks"]}
    # Its host stopped listing it after the lease, and the coordinator gave it up.
    first, second = rows.pop(stuck[0][0])
    assert (first["outcome"], second["outcome"]) == ("dead", "published")
    assert "does not run it and published no outcome" in first["reason"]
    assert all(_outcomes(entries) == ["published"] for entries in rows.values())


def test_a_job_is_not_resumed_while_its_coordinator_writes_the_job_record(tmp_path, monkeypatch):
    """Synthesis ended and the job closed for the hosts, but its coordinator is at work."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    report, merging, release = coverage.report, threading.Event(), threading.Event()

    def held(*arguments, **options):
        merging.set()
        assert release.wait(120)
        return report(*arguments, **options)

    monkeypatch.setattr(coverage, "report", held)

    def resume():
        assert merging.wait(120)
        try:
            assert json.loads((job / "shards" / "closed").read_text())["reason"] == "built"
            with pytest.raises(shards.ShardError, match="has a coordinator at work"):
                cases.build(job, lease_s=4.0, resume=True)
        finally:
            release.set()

    join = _meanwhile(resume)
    cases.build(job, lease_s=4.0)
    join()
    assert freeze.verify(job)["status"] == "verified"
    # Its heartbeat ended with the job record, which no resume gets past.
    assert "kintsugi-shard-coordinator" not in {thread.name for thread in threading.enumerate()}
    with pytest.raises(shards.ShardError, match="holds a job record"):
        cases.build(job, lease_s=4.0, resume=True)


def test_a_published_file_is_a_copy_that_its_stage_cannot_change(tmp_path):
    tree = tmp_path / "stage" / "tree"
    (tree / "a").mkdir(parents=True)
    staged, part = tree / "a" / "x.yaml", tmp_path / ".x.yaml.part"
    staged.write_text("one")
    stated = hashlib.sha256(b"one").hexdigest()
    with open(staged, "r+") as writer:  # a worker that kept its file open
        shards._copy(tree, "a/x.yaml", stated, part)
        writer.write("two")
    assert part.read_text() == "one" and not part.samefile(staged)
    # Other bytes than the record states, a link, a way out of the stage, a pipe: refused,
    # and the pipe is not waited for.
    with pytest.raises(shards.ShardError, match="is not the bytes its worker stated"):
        shards._copy(tree, "a/x.yaml", stated, part)
    (tree / "a" / "link.yaml").symlink_to(staged)
    with pytest.raises(shards.ShardError, match="is not a file its worker wrote"):
        shards._copy(tree, "a/link.yaml", stated, part)
    with pytest.raises(shards.ShardError, match="is not under real directories of its stage"):
        shards._copy(tree, "a/../a/x.yaml", stated, part)
    os.mkfifo(tree / "a" / "pipe.yaml")
    with pytest.raises(shards.ShardError, match="is not a file its worker wrote"):
        shards._copy(tree, "a/pipe.yaml", stated, part)
    with pytest.raises(shards.ShardError, match="is not a file of this user alone"):
        shards._read(tree / "a" / "pipe.yaml")


# --- who may work ------------------------------------------------------------------------------


def test_a_host_that_would_build_other_libraries_refuses_and_says_what_differs(
    tmp_path, monkeypatch, hosts, plain
):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    settings = {"KINTSUGI_OPERAND_BUDGET_BYTES": "8" * 64}
    other = hosts(job, steer={"manifest": {"numpy": "1.0.0", "settings": settings}})
    cpu = hosts(job, steer={"manifest": {"cpu": "another cpu"}})
    result = cases.build(job)
    assert (other.wait(timeout=120), cpu.wait(timeout=120)) == (3, 3)
    said = [(tmp_path / f"host-{index}.log").read_text() for index in range(2)]
    # It names the variable that differs, not its value.
    assert "it differs in numpy, settings: KINTSUGI_OPERAND_BUDGET_BYTES\n" in said[0]
    assert "8" * 8 not in said[0] and "it differs in cpu\n" in said[1]
    assert cases.comparable(result) == plain
    states = {}
    for path in (job / "shards" / "hosts").glob("host-*.json"):
        if not path.name.endswith(".audit.json"):
            found = json.loads(path.read_text())
            states[found["pid"]] = found
    assert states[other.pid]["state"] == states[cpu.pid]["state"] == "refused"
    assert "numpy" in states[other.pid]["detail"]
    used = {entry["host"] for entries in _attempts(result).values() for entry in entries}
    assert not {states[other.pid]["host"], states[cpu.pid]["host"]} & used
    assert result["shards"]["mixed_cpus"] is False
    # The plan decides, not the host: the worker command has no option to differ.
    with pytest.raises(SystemExit):
        shards.main(["work", "--job", str(job), "--mixed-cpus"])


def test_a_build_that_allows_mixed_cpus_says_so_in_the_job(tmp_path, monkeypatch, hosts, plain):
    cases.install(monkeypatch, LABELS)
    cases.others_build(monkeypatch)
    job = tmp_path / "shards" / "job"
    cpu = hosts(job, steer={"manifest": {"cpu": "another cpu"}})
    result = cases.build(job, mixed_cpus=True)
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
        # The digest of each value: a plan shows no path or setting of the operator.
        "settings": {
            "KINTSUGI_OPERAND_BUDGET_BYTES": hashlib.sha256(b"5").hexdigest(),
            "KINTSUGI_SCORER": hashlib.sha256(b"/somewhere/origami-score").hexdigest(),
        },
    }
    assert len(found["package"]) == 64 and found["numpy"] and found["scipy"] and found["cpu"]
    assert shards.differences(found, found) == []
    other = dict(found, cpu="another", scipy="0", settings={"KINTSUGI_SCORER": "elsewhere"})
    assert shards.differences(found, other) == [
        "cpu",
        "scipy",
        "settings: KINTSUGI_OPERAND_BUDGET_BYTES",
        "settings: KINTSUGI_SCORER",
    ]
    assert "cpu" not in shards.differences(found, other, mixed_cpus=True)
    # A part that cannot be read, or no scorer: no host could be compared with this one.
    monkeypatch.setattr(coverage, "generator_digest", lambda: None)
    monkeypatch.setattr(coverage, "scorer_digest", lambda arch: "unavailable")
    monkeypatch.setattr(coverage, "profile_digest", lambda arch: 1 / 0)
    with pytest.raises(shards.ShardError, match="cannot state its generator, profile, scorer:"):
        shards.Coordinator("gfxX", tmp_path / "job")
    assert not (tmp_path / "job").exists()
    # The package digest covers data files, not only the Python sources.
    package = tmp_path / "package"
    (package / "data").mkdir(parents=True)
    (package / "module.py").write_text("x = 1\n")
    (package / "data" / "table.json").write_text("{}")
    monkeypatch.setattr(provenance, "PACKAGE", package)
    before = shards._package_digest()
    (package / "data" / "table.json").write_text("[]")
    assert shards._package_digest() != before


def test_values_go_between_hosts_as_they_are_or_not_at_all(tmp_path):
    value = {"a": (1, 2.5, None, True), 3: [{"__x": "y"}], "nan": float("nan")}
    encoded = shards._encoded(value, "the record")
    back = coverage._decode(json.loads(json.dumps(encoded)))
    assert repr(back) == repr(value) and type(back["a"]) is tuple and 3 in back

    class Width(int):
        pass

    for odd, said in (
        ({"a": [1, Width(2)]}, r"the record\['a'\]\[1\] is a Width"),
        ({"path": tmp_path}, r"the record\['path'\] is a PosixPath"),
        ({"set": {1}}, r"the record\['set'\] is a set"),
        ({(1, Width(2)): 1}, "a key of the record"),
    ):
        with pytest.raises(shards.ShardError, match=said):
            shards._encoded(odd, "the record")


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
    # Not a key twice, not more than a file of its kind may hold, not another schema.
    (tmp_path / "twice").write_text('{"schema": "kintsugi.shards/1", "a": 1, "a": 2}')
    with pytest.raises(shards.ShardError, match="a key is given twice"):
        shards._document(tmp_path / "twice")
    (tmp_path / "long").write_text(json.dumps(dict(document, pad="x" * shards.MAX_FILE)))
    with pytest.raises(shards.ShardError, match="holds more than"):
        shards._document(tmp_path / "long")
    (tmp_path / "other").write_text('{"schema": "kintsugi.shards/0"}')
    with pytest.raises(shards.ShardError, match="is not a kintsugi.shards/1 file"):
        shards._document(tmp_path / "other")
    # A shard directory others can enter: the coordinator does not start, a host does not work.
    cases.install(monkeypatch, LABELS)
    open_job = tmp_path / "open" / "job"
    (open_job / "shards").mkdir(parents=True)
    (open_job / "shards").chmod(0o755)
    with pytest.raises(shards.ShardError, match="mode 0700"):
        cases.build(open_job)
    assert list((open_job / "shards").iterdir()) == [] and not (open_job / "scope.json").exists()
    job = tmp_path / "shards" / "job"
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: True)
    assert (job / "shards").stat().st_mode & 0o777 == 0o700
    (job / "shards" / "closed").unlink()
    (job / "shards").chmod(0o750)
    before = sorted(path.name for path in (job / "shards" / "hosts").iterdir())
    assert hosts(job).wait(timeout=120) == 3
    assert "mode 0700" in (tmp_path / "host-0.log").read_text()
    # It refused before it wrote anything, its own audit included.
    assert sorted(path.name for path in (job / "shards" / "hosts").iterdir()) == before


def test_a_job_built_on_one_host_keeps_its_freeze_rule_for_a_shards_directory(
    tmp_path, monkeypatch
):
    fakes.install(monkeypatch)
    result = driver.build_all(
        harness.ARCH,
        tmp_path / "job",
        progress=lambda _: None,
        attestation=lambda: {"status": "guarded", "violations": 0},
    )
    assert "shards" not in result and freeze.verify(tmp_path / "job")["status"] == "verified"
    (tmp_path / "job" / "shards").mkdir()
    (tmp_path / "job" / "shards" / "extra.yaml").write_text("Solutions: []\n")
    check = freeze.verify(tmp_path / "job")
    assert check["status"] == "mismatch" and "shards/extra.yaml" in check["detail"]


# --- the command line --------------------------------------------------------------------------


@pytest.fixture
def cli(monkeypatch):
    """The driver's command line over the CPU fakes, their worker honouring its stage."""
    fakes.install(monkeypatch)
    fakes.Pool.worker = cases.staged(fakes.Pool.worker)
    monkeypatch.setattr(shards, "manifest", cases.manifest)
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.delenv(coverage.CACHE_ENV, raising=False)


def test_the_driver_cli_coordinates_a_sharded_build(tmp_path, cli, capsys):
    out = tmp_path / "job"
    arguments = ["--arch", harness.ARCH, "--out", str(out), "--shards"]
    more = ["--shard-lease", "10", "--shard-attempts", "3", "--workers", "0"]
    assert driver.main([*arguments, *more]) == 0
    assert "\nCOMPLETE: 4 libraries" in capsys.readouterr().out
    assert coverage._cache_dir() is None  # the caller's cache setting is back
    assert freeze.verify(out)["status"] == "verified"
    job = json.loads((out / "zero-shot-job.json").read_text())
    assert (job["shards"]["lease_s"], job["shards"]["attempts"]) == (10.0, 3)
    assert [_outcomes(task["attempts"]) for task in job["shards"]["tasks"]] == [["published"]] * 4
    (host,) = job["shards"]["hosts"]
    assert host["local"] is True and host["guard"] == {"status": "guarded", "violations": 0}
    assert job["library_free"]["session"]["violations"] == 0
    # A job with its record is not resumed; the options of a sharded build need --shards
    # and take what they say they take.
    audit = (out / "library-free-audit.json").read_bytes()
    new = ["--arch", harness.ARCH, "--out", str(tmp_path / "new")]
    for wrong, said in (
        ([*arguments, "--resume"], "holds a job record"),
        (arguments, "exists and is not an empty directory"),
        ([*new, "--resume"], "need --shards"),
        ([*new, "--mixed-cpus"], "need --shards"),
        ([*new, "--shards", "--resume"], "no sharded build"),
        ([*new, "--shards", "--shard-lease", "nan"], "a positive number of seconds"),
        ([*new, "--shards", "--shard-lease", "0"], "a positive number of seconds"),
        ([*new, "--shards", "--shard-attempts", "0"], "a positive integer"),
    ):
        with pytest.raises(SystemExit) as stopped:
            driver.main(wrong)
        assert stopped.value.code == 2 and said in capsys.readouterr().err, wrong
    # A refused command leaves the finished job as it was.
    assert (out / "library-free-audit.json").read_bytes() == audit
    assert not (tmp_path / "new").exists() and freeze.verify(out)["status"] == "verified"


def test_the_shard_directory_is_private_before_discovery_caches_into_it(tmp_path, cli, capsys):
    """The driver keeps its discovery cache in the shard directory: the first file there is
    the cache's, written long before the plan, under the caller's umask."""
    plain = driver.served_types
    seen = []

    def served_types(arch, progress=None, workers=None):
        cache = coverage._cache_dir()  # as the cache does when it stores what was probed
        seen.append(cache)
        cache.mkdir(parents=True, exist_ok=True)
        (cache / "matrix-stub.json").write_text("{}")
        return plain(arch, progress, workers)

    out = tmp_path / "job"
    previous = os.umask(0o022)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(driver, "served_types", served_types)
            assert driver.main(["--arch", harness.ARCH, "--out", str(out), "--shards"]) == 0
    finally:
        os.umask(previous)
    assert "\nCOMPLETE: 4 libraries" in capsys.readouterr().out
    assert seen == [out / "shards" / "cache"]
    assert (out / "shards").stat().st_mode & 0o777 == 0o700
    assert (out / "shards" / "cache" / "matrix-stub.json").is_file()
    assert (out / "shards" / "plan.json").is_file() and freeze.verify(out)["status"] == "verified"


def test_a_refused_resume_leaves_the_session_audit_of_the_stopped_build(
    tmp_path, cli, capsys, monkeypatch
):
    out = tmp_path / "job"
    arguments = ["--arch", harness.ARCH, "--out", str(out), "--shards"]
    stop = {"now": True}
    plain = driver.build_all
    monkeypatch.setattr(
        driver,
        "build_all",
        lambda *a, **options: plain(*a, cancelled=lambda: stop["now"], **options),
    )
    with pytest.raises(Cancelled):
        driver.main(arguments)
    audit = (out / "library-free-audit.json").read_bytes()
    scope = (out / "scope.json").read_bytes()
    stop["now"] = False
    with pytest.raises(SystemExit) as stopped:
        driver.main([*arguments, "--resume", "--shard-attempts", "5"])
    assert stopped.value.code == 2 and "attempts differ" in capsys.readouterr().err
    assert (out / "library-free-audit.json").read_bytes() == audit
    assert (out / "scope.json").read_bytes() == scope
    # Nor does a resume that cannot read the stored plan: it took nothing over.
    read = shards._read

    def unread(path, *limit):
        if os.path.basename(path) == "plan.json":
            raise OSError(errno.EIO, "the server does not answer", str(path))
        return read(path, *limit)

    with monkeypatch.context() as patch:
        patch.setattr(shards, "_read", unread)
        with pytest.raises(SystemExit) as stopped:
            driver.main([*arguments, "--resume"])
    assert stopped.value.code == 2 and "cannot be used" in capsys.readouterr().err
    assert (out / "library-free-audit.json").read_bytes() == audit
    assert driver.main([*arguments, "--resume"]) == 0
    assert (out / "library-free-audit.json").read_bytes() != audit  # the session that built it
    assert freeze.verify(out)["status"] == "verified"


def test_a_build_that_ends_before_its_plan_closes_the_job_for_waiting_hosts(
    tmp_path, monkeypatch, hosts
):
    cases.install(monkeypatch, ())  # discovery finds no type to build
    job = tmp_path / "shards" / "job"
    waiting = hosts(job)
    with pytest.raises(ValueError, match="no served type in scope"):
        driver.build_all(harness.ARCH, job, progress=lambda _: None, shards={})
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
    assert seen["cache"] == tmp_path / "cache" == coverage._cache_dir()
    assert seen["shards"] == {"resume": False, "launch": ["srun -N1"], "mixed_cpus": True}
    assert not (tmp_path / "job" / "library-free-audit.json").exists()  # of a refused build


def test_the_coordinator_starts_and_stops_the_workers_it_is_told_to_launch(
    tmp_path, monkeypatch, plain
):
    cases.install(monkeypatch, LABELS)
    cases.others_build(monkeypatch)
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(path for path in sys.path if path))
    monkeypatch.setenv(budget.LIMIT_VARIABLE, "2")
    meet = tmp_path / "meet"
    meet.mkdir()
    cases.steer(monkeypatch, meet=[str(meet), 2])
    job = tmp_path / "shards" / "job"
    prefix = f"{sys.executable} -m kintsugi.tests.shard_cases relay"
    said = []
    result = cases.build(job, completions=said, launch=[prefix, prefix])
    assert cases.comparable(result) == plain
    logs = sorted((job / "shards" / "launch").iterdir())
    assert [path.name for path in logs] == ["0.log", "1.log"]
    assert all("ended: the job closed" in path.read_text() for path in logs)
    assert len(result["shards"]["hosts"]) == 2
    assert not any(prefix in message for message in said)  # an operator's command is not shown


def test_the_status_command_says_what_the_shard_files_hold(tmp_path, monkeypatch, capsys):
    cases.install(monkeypatch, LABELS)
    runs = tmp_path / "runs"
    runs.mkdir()
    cases.steer(monkeypatch, runs=str(runs), die_once=["a TN"])
    job = tmp_path / "shards" / "job"
    result = cases.build(job)
    assert shards.main(["status", "--job", str(job)]) == 0
    found = json.loads(capsys.readouterr().out)
    assert (found["tasks"], found["recorded"], found["unclaimed"], found["dead"]) == (12, 12, 0, 0)
    assert found["closed"] == "built" and found["running"] == []
    (host,) = result["shards"]["hosts"]
    task = _task(result, "a", "TN")
    assert found["ended_attempts"] == [
        {"task": task, "attempt": 1, "host": host["host"], "state": "dead"}
    ]
    assert [(h["host"], h["state"]) for h in found["hosts"]] == [(host["host"], "ended")]
    assert type(found["coordinator_beat"]) is int
    assert shards.main(["status", "--job", str(tmp_path / "nothing")]) == 1
    assert "shards:" in capsys.readouterr().err


# --- helpers on every host ---------------------------------------------------------------------


def test_a_host_lends_the_slots_it_has_no_library_for_to_its_libraries(
    tmp_path, monkeypatch, hosts
):
    cases.install(monkeypatch, ("b",))
    cases.others_build(monkeypatch)
    single = harness.build(tmp_path / "single" / "job", 4)
    reference, none = without_helpers(cases.comparable(single))
    assert none == {}
    meet = tmp_path / "meet"
    meet.mkdir()
    # Every library waits until eight processes are alive: four libraries, four helpers.
    monkeypatch.setenv(wiring.STUB, json.dumps({"meet": [str(meet), 8]}))
    job = tmp_path / "shards" / "job"
    worker = hosts(job, cpus=8)
    result = cases.build(job, helpers=driver.SPARE)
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
    said = (tmp_path / "host-0.log").read_text()
    assert "this host has 2 CPU slots: a library of the plan needs 4" in said
    assert result["verdict"]["status"] == "complete"
    assert [host["local"] for host in result["shards"]["hosts"]] == [True]


# --- the build around the queue -----------------------------------------------------------------


@pytest.mark.parametrize("sharded", [False, True])
def test_forms_are_planned_against_the_accepted_libraries_in_planned_order(
    tmp_path, monkeypatch, sharded
):
    """The order libraries finish in must not decide which one serves a form."""
    fakes.install(monkeypatch, labels=("a", "b", "c"))
    fakes.Pool.worker = cases.staged(fakes.Pool.worker)
    monkeypatch.setattr(shards, "manifest", cases.manifest)
    seen = []

    def accepted_headers(records):
        seen.extend((record["type"], record["layout"]) for record in records)
        return {}

    monkeypatch.setattr(coverage, "accepted_headers", accepted_headers)
    result = driver.build_all(
        harness.ARCH,
        tmp_path / "job",
        variants="all",
        progress=lambda _: None,
        attestation=lambda: {"status": "guarded", "violations": 0},
        shards={} if sharded else None,
    )
    planned = [(label, layout) for label in ("a", "b", "c") for layout in LAYOUTS]
    assert seen == planned
    # And what the libraries wrote is listed in that order too, each file once.
    records = [name for name in result["written"] if "/record_" in name]
    assert records == [f"{label}/record_{layout}.json" for label, layout in planned]


def test_a_file_two_libraries_report_is_sealed_for_neither(tmp_path, monkeypatch):
    fakes.install(monkeypatch)
    plain = fakes.Pool.worker

    def worker(arch, label, layout, out_dir, deny, options):
        record = plain(arch, label, layout, out_dir, deny, options)
        if layout == "TT":  # also claims the record of another library
            record["written"]["a/record_NN.json"] = "0" * 64
        return record

    fakes.Pool.worker = worker
    result = driver.build_all(
        harness.ARCH,
        tmp_path / "job",
        progress=lambda _: None,
        attestation=lambda: {"status": "guarded", "violations": 0},
    )
    assert result["written"]["a/record_NN.json"] is None
    assert (
        result["freeze"]["status"] == "refused" and "a/record_NN.json" in result["freeze"]["reason"]
    )
    assert result["verdict"]["status"] == "failed"


# --- one writer ------------------------------------------------------------------------------


def test_a_claim_and_an_outcome_have_one_writer_under_contention(tmp_path):
    names = [f"{task}.1" for task in range(40)]
    won = cases.race(tmp_path, names, writers=8)
    winners = {name: [w for w, found in won.items() if name in found] for name in names}
    assert all(len(found) == 1 for found in winners.values()), winners
    for name, (writer,) in winners.items():
        assert shards._document(tmp_path / name)["writer"] == writer
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(names)  # no file left over


def test_publishing_again_what_a_file_holds_is_not_a_loss(tmp_path):
    """A link whose answer was lost reports the file it made as existing."""
    first = {"schema": shards.SCHEMA, "host": "one", "nonce": "a"}
    assert shards._publish(tmp_path / "3.1", first) is True
    assert shards._publish(tmp_path / "3.1", first) is True
    assert shards._publish(tmp_path / "3.1", dict(first, nonce="b")) is False
    assert shards._document(tmp_path / "3.1") == first
