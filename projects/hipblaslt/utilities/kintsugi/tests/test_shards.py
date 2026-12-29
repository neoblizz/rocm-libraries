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
import types
from concurrent.futures import Future

import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import attest, budget, coverage, driver, freeze, provenance, shards

from . import budget_wiring_cases as wiring
from . import parallel_harness as harness
from . import shard_cases as cases
from . import zeroshot_fakes as fakes
from .test_budget_wiring import without_helpers

LABELS = cases.LABELS  # 12 libraries; every "refused" one fails
ACCEPTED = ("a", "b")  # 8 libraries that are all accepted: a retry of any of them is published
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


@pytest.fixture(scope="module")
def accepted(tmp_path_factory):
    """``cases.comparable`` of the job one host builds of ACCEPTED when nothing fails."""
    with pytest.MonkeyPatch.context() as patch:
        cases.install(patch, ACCEPTED)
        return cases.comparable(harness.build(tmp_path_factory.mktemp("accepted") / "job", 8))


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


@pytest.mark.parametrize("most", [2, 3])
def test_a_retry_that_ends_failed_leaves_its_task_a_dead_workers(tmp_path, monkeypatch, most):
    """A retry stands for the attempts before it only as an accepted library, whose record
    lists every size the search scored. One that ends failed shows nothing of what a dead
    attempt scored: its task is a dead worker's, as on one host, whatever attempts are left."""
    cases.install(monkeypatch, LABELS)
    runs = tmp_path / "runs"
    runs.mkdir()
    doomed = f"{harness.REFUSE_ALL} NN"  # it fails, as a result, and its first process dies
    cases.steer(monkeypatch, runs=str(runs), die_once=[doomed])
    job = tmp_path / "shards" / "job"
    result = cases.build(job, attempts=most)
    first, second = _attempts(result)[harness.REFUSE_ALL, "NN"]
    assert (first["outcome"], second["outcome"]) == ("dead", "refused")
    assert "stands for no attempt before it (it ended as 'failed')" in second["reason"]
    task = _task(result, harness.REFUSE_ALL, "NN")
    assert not (job / "shards" / "offers" / f"{task}.3").exists()
    assert cases.ran(runs)[doomed.replace(" ", "-")] == 2
    # Nothing of the retry entered the job, and the job is what a dead worker leaves of it.
    assert (job / "shards" / "work" / f"{task}.2" / "tree").is_dir()
    assert not (job / harness.REFUSE_ALL / "record_NN.json").exists()
    row = next(
        row
        for row in result["libraries"]
        if (row["type"], row["layout"]) == (harness.REFUSE_ALL, "NN")
    )
    assert row["error"].startswith("worker: Dead: a retry that does not end as an accepted")
    assert result["verdict"] == {"status": "failed", "reasons": ["no library file was written"]}
    assert result["library_free"]["all_library_free"] is False
    assert all(row["logic_file"] is None for row in result["libraries"])
    # The same library failing in its first attempt is a result, as on one host.
    for layout in ("NT", "TN", "TT"):
        assert _outcomes(_attempts(result)[harness.REFUSE_ALL, layout]) == ["published"]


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
    tmp_path, monkeypatch, hosts, accepted
):
    cases.install(monkeypatch, ACCEPTED)
    job = tmp_path / "shards" / "job"
    doomed = hosts(job, steer={"hang": NAMES})  # whatever it takes, it never finishes

    def kill():
        cases.until(lambda: len(cases.claims(job, doomed.pid)) == 2, "the host to take two")
        cases.stop(doomed)  # with its libraries

    join = _meanwhile(kill)
    result = cases.build(job, lease_s=6.0)
    join()
    assert doomed.wait(timeout=60) == -signal.SIGKILL
    assert cases.comparable(result) == accepted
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


def test_a_stopped_host_kills_nothing_and_its_libraries_end_with_it(
    tmp_path, monkeypatch, hosts, accepted
):
    """A host that is told to stop (SIGTERM) gives its attempts up at once and lists them
    as running no longer; it kills no library, so one deep in a derivation goes on, and
    the host's process with it. Then the host process alone is killed, as a scheduler ends
    it: its libraries end by themselves, with nothing left to tell them."""
    cases.install(monkeypatch, ACCEPTED)
    runs = tmp_path / "runs"
    runs.mkdir()
    job = tmp_path / "shards" / "job"
    doomed = hosts(job, steer={"busy": NAMES, "runs": str(runs)})
    seen = {}

    def stop_then_kill():
        cases.until(lambda: len(list(runs.glob("busy-*"))) == 2, "two libraries to be busy")
        seen["libraries"] = [int(path.name.rsplit(".", 1)[1]) for path in runs.glob("busy-*")]
        mine = cases.claims(job, doomed.pid)
        doomed.send_signal(signal.SIGTERM)
        cases.until(
            lambda: all((job / "shards" / "outcome" / f"{n}.{k}").exists() for n, k in mine),
            "the stopped host to give its attempts up",
            timeout=30,
        )
        seen["outcomes"] = [_outcome(job, key) for key in mine]
        heartbeat = job / "shards" / "hosts" / f"{cases.tokens(job)[doomed.pid]}.json"
        cases.until(lambda: shards._document(heartbeat)["live"] == [], "it to list none")
        seen["alive"] = (doomed.poll(), [cases.running(pid) for pid in seen["libraries"]])
        os.kill(doomed.pid, signal.SIGKILL)  # the host alone: no library is signalled
        cases.until(
            lambda: not any(cases.running(pid) for pid in seen["libraries"]),
            "its libraries to end with it",
            timeout=30,
        )

    join = _meanwhile(stop_then_kill)
    result = cases.build(job, lease_s=6.0)
    join()
    assert doomed.wait(timeout=60) == -signal.SIGKILL
    assert len(seen["outcomes"]) == 2
    for outcome in seen["outcomes"]:
        assert (outcome["by"], outcome["state"]) == ("host", "dead")
        assert outcome["reason"] == "stopped by its host: terminated"
    assert seen["alive"] == (None, [True, True])  # stopped, and nothing of it was killed
    assert cases.comparable(result) == accepted
    rows = {task["task"]: task["attempts"] for task in result["shards"]["tasks"]}
    assert sorted(_outcomes(entries) for entries in rows.values()) == [
        *[["dead", "published"]] * 2,
        *[["published"]] * 6,
    ]
    assert freeze.verify(job)["status"] == "verified"


def test_a_host_stopped_while_it_takes_an_attempt_starts_no_library(tmp_path, monkeypatch):
    """Taking an attempt and reading its task take time: a host asks once more whether it
    was stopped right before it starts the library."""
    cases.install(monkeypatch, LABELS)
    runs = tmp_path / "runs"
    runs.mkdir()
    cases.steer(monkeypatch, runs=str(runs))
    job = tmp_path / "shards" / "job"
    read, stopped = shards.Host._arguments, []

    def late(self, task):
        found = read(self, task)
        if not stopped:
            stopped.append(task)
            self.terminate()  # as a signal that arrives now
        return found

    monkeypatch.setattr(shards.Host, "_arguments", late)
    with pytest.raises(shards.ShardError, match="own host ended"):
        cases.build(job)
    outcome = _outcome(job, (stopped[0], 1))
    assert (outcome["state"], outcome["reason"]) == ("dead", "stopped by its host: terminated")
    assert not list(runs.iterdir())  # no library process was started


def test_a_host_that_wakes_after_its_lease_ran_out_publishes_nothing(
    tmp_path, monkeypatch, hosts, accepted
):
    cases.install(monkeypatch, ACCEPTED)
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
    assert cases.comparable(result) == accepted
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
    assert cases.comparable(result) == accepted


def test_one_reading_of_a_heartbeat_is_no_silence_however_long_the_step_takes(
    tmp_path, monkeypatch
):
    """One reading of a host's heartbeat serves a whole step of the coordinator, and a step
    that publishes a library over a slow link can take longer than the lease."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    queue = shards.Coordinator(harness.ARCH, job, lease_s=cases.LEASE_S)
    queue._submit(harness.ARCH, "a", "NN", job, [], {})  # the plan and a task, not yet offered
    (task,) = queue._tasks
    key = (task.number, 1)
    host = shards.Host(job)
    assert host.refusal(host.plan(0)) is None
    host._tasks[task.number] = task.digest  # as its batch would name it
    assert host._claim(*key) is True
    host._live[key] = Future()  # a library that runs
    host._beat("working")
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


def test_a_heartbeat_from_before_the_claim_says_nothing_of_the_attempt(tmp_path, monkeypatch):
    """A claim names the heartbeat count from which on its host lists the attempt: only
    two later ones without it say that the host dropped it."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    queue = shards.Coordinator(harness.ARCH, job, lease_s=cases.LEASE_S)
    queue._submit(harness.ARCH, "a", "NN", job, [], {})
    (task,) = queue._tasks
    key = (task.number, 1)
    host = shards.Host(job)
    assert host.refusal(host.plan(0)) is None
    host._tasks[task.number] = task.digest
    host._beat("working")  # one it wrote before it went for the attempt
    assert host._claim(*key) is True
    assert shards._document(job / "shards" / "claims" / "0.1")["beat"] == 2
    gone = job / "shards" / "outcome" / "0.1"
    for count in (2, 3, 4):  # the attempt is listed in none of them: it never ran
        host._beat("working")
        assert shards._document(host.files.host(host.token))["beat"] == count
        queue._lease(task, {})
        assert not gone.exists(), count  # 2 is no later one; 3 is the first, 4 not two more
    host._beat("working")
    queue._lease(task, {})
    declared = shards._document(gone)
    assert declared["host"] == host.token and "does not run it" in declared["reason"]
    queue.close("stopped")


def test_an_attempt_is_charged_only_to_a_claim_that_was_read(tmp_path, monkeypatch):
    """Claims that cannot be read end the build with an error after the lease. No attempt
    is given up or offered again on the strength of a claim no one saw."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    read = shards._document

    def unread(path, *limit):
        if os.path.basename(os.path.dirname(path)) == "claims":
            raise OSError(errno.EIO, "the server does not answer", str(path))
        return read(path, *limit)

    monkeypatch.setattr(shards, "_document", unread)
    with pytest.raises(shards.ShardError, match="the claim of attempt .* cannot be read"):
        cases.build(job, lease_s=2.0)
    monkeypatch.setattr(shards, "_document", read)
    outcomes = [read(path) for path in (job / "shards" / "outcome").iterdir()]
    assert outcomes and all(outcome["by"] == "host" for outcome in outcomes)
    assert not list((job / "shards" / "offers").iterdir())
    assert not (job / "zero-shot-job.json").exists()


def test_a_file_that_is_no_claim_ends_the_build(tmp_path, monkeypatch):
    """No host can be held to it, and what its writer builds could not be told from a retry."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    claim, garbled = shards.Host._claim, []

    def garble(self, task, attempt):
        if garbled:
            return claim(self, task, attempt)
        garbled.append((task, attempt))
        self._nonces[task, attempt] = "0" * 32
        self.files.claim(task, attempt).write_text("not json")
        return True  # as a host that believes what it wrote

    monkeypatch.setattr(shards.Host, "_claim", garble)
    with pytest.raises(shards.ShardError, match="is no claim a host wrote"):
        cases.build(job, lease_s=4.0)
    assert not (job / "zero-shot-job.json").exists()


def test_who_took_an_attempt_is_what_its_claim_says(tmp_path, monkeypatch, plain):
    """An outcome that names another host than its claim is refused, and the sealed
    history names the host of the claim: no host is named by what an outcome says."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    publish, forged = shards._publish, []

    def forge(path, document):
        if path.parent.name == "outcome" and document.get("state") == "record" and not forged:
            task = job / "shards" / "tasks" / f"{document['task']}.json"
            if shards._document(task, shards.MAX_RECORD)["type"] == "a":  # one that is accepted
                forged.append(path.name)
                document = dict(document, host="host-0123456789abcdef")
        return publish(path, document)

    monkeypatch.setattr(shards, "_publish", forge)
    result = cases.build(job)
    rows = {f"{row['task']}.1": row["attempts"] for row in result["shards"]["tasks"]}
    first, second = rows[forged[0]]
    (own,) = (host["host"] for host in result["shards"]["hosts"])
    assert (first["outcome"], second["outcome"]) == ("refused", "published")
    assert first["host"] == second["host"] == own
    assert "not of the claim that took the attempt" in first["reason"]
    assert cases.comparable(result) == plain


def test_an_outcome_is_held_to_its_claim_whatever_it_says_it_is(tmp_path, monkeypatch):
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    queue = shards.Coordinator(harness.ARCH, job)
    queue._submit(harness.ARCH, "a", "NN", job, [], {})
    (task,) = queue._tasks
    claim = {"host": "host-0123456789abcdef", "nonce": "1" * 32}
    bound = {
        "plan": queue.digest,
        "task": task.number,
        "task_sha256": task.digest,
        "attempt": 1,
        "host": claim["host"],
    }
    mine = dict(bound, by="host", nonce=claim["nonce"])
    for state in ("record", "dead"):
        queue._valid(task, claim, dict(mine, state=state))
    queue._valid(task, claim, dict(bound, by="coordinator", coordinator=queue.token, state="dead"))
    for wrong in (
        dict(mine, state="closed"),
        dict(mine, state="dead", nonce="2" * 32),
        dict(mine, state="dead", host="host-fedcba9876543210"),
        dict(mine, state="dead", task_sha256="0" * 64),
        dict(mine, state="dead", attempt=2),
        dict(bound, state="dead"),
        dict(bound, by="coordinator", coordinator="coordinator-0123456789abcdef", state="dead"),
        dict(bound, by="coordinator", coordinator=queue.token, state="record"),
    ):
        with pytest.raises(shards._Refused):
            queue._valid(task, claim, wrong)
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
    tmp_path, monkeypatch, hosts, accepted
):
    cases.install(monkeypatch, ACCEPTED)
    job = tmp_path / "shards" / "job"
    violator = hosts(job, steer={"violate": True})
    result = cases.build(job)
    assert violator.wait(timeout=120) == 4  # it stopped working by itself
    assert "its own guard recorded 1 violations" in (tmp_path / "host-0.log").read_text()
    assert cases.comparable(result) == accepted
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


# --- stopping -----------------------------------------------------------------------------------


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
        assert (outcome["state"], outcome["by"]) == ("dead", "host")
        assert outcome["reason"] == "stopped by its host: the job closed"


def test_a_directory_that_holds_a_sharded_build_is_never_continued(tmp_path, monkeypatch):
    """A job has one coordinator for its whole life: a second build in its directory is
    refused before it changes a file, whether the first one stopped or finished."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    with pytest.raises(Cancelled):
        cases.build(job, cancelled=lambda: len(_records(job)) >= 4)
    assert 4 <= len(_records(job)) < 12 and not (job / "zero-shot-job.json").exists()
    stopped = {path: path.read_bytes() for path in job.rglob("*") if path.is_file()}
    with pytest.raises(shards.ShardError, match="holds the plan of a sharded build"):
        cases.build(job)
    assert {path: path.read_bytes() for path in job.rglob("*") if path.is_file()} == stopped
    assert json.loads((job / "shards" / "closed").read_text())["reason"] == "cancelled"
    done = tmp_path / "shards" / "done"
    cases.build(done)
    # Its heartbeat ended with the job record.
    assert "kintsugi-shard-coordinator" not in {thread.name for thread in threading.enumerate()}
    finished = {path: path.read_bytes() for path in done.rglob("*") if path.is_file()}
    with pytest.raises(shards.ShardError, match="holds a job record"):
        cases.build(done)
    assert {path: path.read_bytes() for path in done.rglob("*") if path.is_file()} == finished
    assert freeze.verify(done)["status"] == "verified"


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


@pytest.mark.parametrize("how", ["removed", "changed"])
def test_a_job_changed_under_its_coordinator_is_not_frozen(tmp_path, monkeypatch, how):
    """The freeze seals what the accepted records state, byte for byte: a published file
    that is removed or changed after its library was accepted is not sealed."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    report = coverage.report

    def late(*arguments, **options):
        found = report(*arguments, **options)
        # After the library was accepted, before the freeze.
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


def test_a_host_says_how_it_ended_once_in_a_file_that_is_never_replaced(tmp_path, monkeypatch):
    """What its guard had recorded by its end is evidence. It does not rest on the heartbeat
    file, which a failed write leaves at an older heartbeat, and it is written again until
    it is there."""
    host = shards.Host(tmp_path / "job")
    host._plan, host._digest = {"lease_s": 1.0}, "0" * 64
    shards._private(host.files.hosts)
    host._beat("working")
    publish, failed = shards._publish, []

    def late(path, document):
        if path.name.endswith(".end.json") and not failed:
            failed.append(path)
            raise OSError(errno.EIO, "no answer")
        return publish(path, document)

    def never(*arguments):
        raise OSError(errno.EIO, "no answer")

    monkeypatch.setattr(shards, "_publish", late)
    monkeypatch.setattr(host, "_beat", never)  # its heartbeat file takes nothing more
    audit = {"sha256": "1" * 64, "violations": 2, "library_free": False}
    host.finish(audit)
    said = shards._document(host.files.ended(host.token))
    assert failed and (said["state"], said["audit"]) == ("ended", audit)
    assert said["guard"] == {"status": "guarded", "violations": 2} and said["pid"] == os.getpid()
    assert shards._document(host.files.host(host.token))["state"] == "working"
    host.finish({"sha256": "2" * 64, "violations": 0, "library_free": True})  # said once
    assert shards._document(host.files.ended(host.token)) == said


def test_no_violation_a_file_of_a_host_stated_is_lost(tmp_path, monkeypatch):
    """The job lists for each host the most violations any of its files stated, whatever a
    later file says; of a host that did not live to say how it ended, the audit its guard
    wrote is read where there is one. Each is a reason in the verdict for a host with a
    library in the job."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    queue = shards.Coordinator(harness.ARCH, job, lease_s=1.0)
    hosts = []
    for layout in ("NN", "NT", "TN"):
        queue._submit(harness.ARCH, "a", layout, job, [], {})
        host = shards.Host(job)
        host._plan, host._digest = queue.plan, queue.digest
        queue._tasks[-1].attempts.append({"attempt": 1, "host": host.token, "outcome": "published"})
        hosts.append(host)
    clean, killed, gone = hosts
    # One ended clean, but a heartbeat of it had stated a violation while it worked.
    queue._note(clean.token, {"status": "guarded", "violations": 1})
    clean.finish({"sha256": "1" * 64, "violations": 0, "library_free": True})
    # One was killed after its guard wrote its audit: it never said how it ended.
    killed._beat("working")
    report = {"violations": [{"path": "x"}, {"path": "y"}], "library_free": False}
    killed.files.audit(killed.token).write_text(json.dumps(report))
    # One was killed outright: a heartbeat, and nothing else.
    gone._beat("working")
    found = {host["host"]: host for host in queue.section()["hosts"]}
    assert (found[clean.token]["state"], found[clean.token]["violations"]) == ("ended", 1)
    assert found[clean.token]["audit"]["violations"] == 0
    assert (found[killed.token]["state"], found[killed.token]["violations"]) == ("lost", 2)
    written = killed.files.audit(killed.token).read_bytes()
    assert found[killed.token]["audit"] == {
        "sha256": hashlib.sha256(written).hexdigest(),
        "violations": 2,
        "library_free": False,
        "read": "by the coordinator",
    }
    assert (found[gone.token]["state"], found[gone.token]["audit"]) == ("lost", None)
    assert found[gone.token]["violations"] == 0 and type(found[gone.token]["beat"]) is int
    result = {"libraries": [{"logic_file": "a"}], "shards": {"hosts": list(found.values())}}
    reasons = driver.verdict(result)["reasons"]
    for host in (clean, killed):
        assert f"library-free: the guard of the host {host.token} recorded a violation" in reasons
    assert not any(gone.token in reason for reason in reasons)
    queue.close("stopped")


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
    tmp_path, monkeypatch, accepted
):
    cases.install(monkeypatch, ACCEPTED)
    outcome, stuck = shards.Host._outcome, []

    def unwritten(self, key, **fields):
        if not stuck:
            stuck.append(key)
        if key == stuck[0]:
            return None  # as where the filesystem refuses this file for good
        return outcome(self, key, **fields)

    monkeypatch.setattr(shards.Host, "_outcome", unwritten)
    result = cases.build(tmp_path / "shards" / "job", lease_s=4.0)
    assert cases.comparable(result) == accepted
    rows = {task["task"]: task["attempts"] for task in result["shards"]["tasks"]}
    # Its host stopped listing it after the lease, and the coordinator gave it up.
    first, second = rows.pop(stuck[0][0])
    assert (first["outcome"], second["outcome"]) == ("dead", "published")
    assert "does not run it and published no outcome" in first["reason"]
    assert all(_outcomes(entries) == ["published"] for entries in rows.values())


def test_a_staged_file_that_is_not_to_be_seen_for_a_moment_costs_no_attempt(
    tmp_path, monkeypatch, plain
):
    """A file of an attempt's stage that cannot be opened by its name now may be there at
    the next look: the attempt is refused for it only once that has lasted the lease."""
    cases.install(monkeypatch, LABELS)
    opened, missed = os.open, []

    def unseen(path, flags, *more, **options):
        if flags == shards._READ and "/tree/" in str(path) and not missed:
            missed.append(str(path))
            raise FileNotFoundError(errno.ENOENT, "not to be seen", str(path))
        return opened(path, flags, *more, **options)

    monkeypatch.setattr(os, "open", unseen)
    result = cases.build(tmp_path / "shards" / "job")
    assert missed and cases.comparable(result) == plain
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())


def test_a_retraction_is_over_only_when_its_files_are_seen_to_be_gone(tmp_path, monkeypatch):
    """What a refused publication put into the job is removed before its task is offered
    again: each file this process began to publish, if it holds the bytes it copied, and
    only a look that asked the filesystem anew counts as having seen it gone."""
    cases.install(monkeypatch, LABELS)
    job = tmp_path / "shards" / "job"
    queue = shards.Coordinator(harness.ARCH, job)
    queue._submit(harness.ARCH, "a", "NN", job, [], {})
    (task,) = queue._tasks
    (job / "a").mkdir()
    mine, other = job / "a" / "record_NN.json", job / "a" / "kept.yaml"
    mine.write_text("what the refused attempt published")
    other.write_text("another library's")
    task.journal = {
        "a/record_NN.json": hashlib.sha256(mine.read_bytes()).hexdigest(),
        "a/kept.yaml": "0" * 64,  # the name is taken by other bytes: not this attempt's
        "audit/a_NN.json": "1" * 64,  # never got there
    }
    fresh, unlink = shards._fresh, type(mine).unlink

    def unanswered(directory, mark):
        raise OSError(errno.EIO, "the server does not answer", str(directory))

    with monkeypatch.context() as patch:
        patch.setattr(shards, "_fresh", unanswered)
        with pytest.raises(OSError, match="does not answer"):
            queue._retract(task, 1)  # no look, no knowledge: nothing counts as gone
    with monkeypatch.context() as patch:
        patch.setattr(type(mine), "unlink", lambda self: None)  # a removal that did not take
        with pytest.raises(OSError, match="still there"):
            queue._retract(task, 1)
    assert mine.exists() and (fresh, unlink) == (shards._fresh, type(mine).unlink)
    queue._retract(task, 1)
    assert not mine.exists() and other.read_text() == "another library's"
    queue._retract(task, 1)  # again: nothing is left of it
    queue.close("stopped")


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
    resolved, compiler = shards._compiler, {"name": "the-compiler", "sha256": "e" * 64}
    monkeypatch.setattr(shards, "_compiler", lambda: compiler)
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
        "compiler": compiler,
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
        "guard": {"deny_paths": [], "logic_root": None},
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
    # What a guard denies is compared as the host resolves it: one text, two directories.
    monkeypatch.setenv("KINTSUGI_DENY_PATHS", os.pathsep.join(["logic", "/elsewhere/logic"]))
    monkeypatch.setenv("KINTSUGI_LOGIC_ROOT", "trees/logic")
    (tmp_path / "here").mkdir()
    (tmp_path / "there").mkdir()
    monkeypatch.chdir(tmp_path / "here")
    here = shards.manifest("gfxX")
    assert here["guard"] == {
        "deny_paths": ["/elsewhere/logic", str(tmp_path / "here" / "logic")],
        "logic_root": str(tmp_path / "here" / "trees" / "logic"),
    }
    monkeypatch.chdir(tmp_path / "there")
    assert shards.differences(here, shards.manifest("gfxX")) == ["guard"]
    monkeypatch.delenv("KINTSUGI_DENY_PATHS")
    monkeypatch.delenv("KINTSUGI_LOGIC_ROOT")
    # The compiler is the file the generator's loader resolves, through its links.
    real = tmp_path / "bin" / "clang-99"
    real.parent.mkdir()
    real.write_bytes(b"a compiler")
    (tmp_path / "the-driver").symlink_to(real)
    loader = types.ModuleType("tensilelite.Kintsugi.logic_loader")
    loader.ToolchainDefaults = types.SimpleNamespace(CXX_COMPILER="the-driver")
    loader.validateToolchain = lambda name: str(tmp_path / name)
    generator = types.ModuleType("tensilelite.Kintsugi")
    generator.logic_loader = loader
    with monkeypatch.context() as patch:
        patch.setitem(sys.modules, "tensilelite", types.ModuleType("tensilelite"))
        patch.setitem(sys.modules, "tensilelite.Kintsugi", generator)
        patch.setitem(sys.modules, "tensilelite.Kintsugi.logic_loader", loader)
        assert resolved() == {
            "name": "clang-99",
            "sha256": hashlib.sha256(b"a compiler").hexdigest(),
        }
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


def test_the_driver_cli_coordinates_a_sharded_build(tmp_path, cli, capsys):
    out = tmp_path / "job"
    arguments = ["--arch", harness.ARCH, "--out", str(out), "--shards"]
    more = ["--shard-lease", "10", "--shard-attempts", "3", "--workers", "0"]
    assert driver.main([*arguments, *more]) == 0
    assert "\nCOMPLETE: 4 libraries" in capsys.readouterr().out
    assert freeze.verify(out)["status"] == "verified"
    assert (out / "shards").stat().st_mode & 0o777 == 0o700
    job = json.loads((out / "zero-shot-job.json").read_text())
    assert (job["shards"]["lease_s"], job["shards"]["attempts"]) == (10.0, 3)
    assert [_outcomes(task["attempts"]) for task in job["shards"]["tasks"]] == [["published"]] * 4
    (host,) = job["shards"]["hosts"]
    assert host["local"] is True and host["guard"] == {"status": "guarded", "violations": 0}
    assert job["library_free"]["session"]["violations"] == 0
    # A directory that holds a job is not built in again, and there is no option to
    # continue one; the options of a sharded build need --shards and take what they say.
    audit = (out / "library-free-audit.json").read_bytes()
    new = ["--arch", harness.ARCH, "--out", str(tmp_path / "new")]
    for wrong, said in (
        (arguments, "exists and is not an empty directory"),
        ([*arguments, "--resume"], "unrecognized arguments: --resume"),
        ([*new, "--mixed-cpus"], "need --shards"),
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


def test_the_driver_cli_hands_its_shard_settings_to_the_build(tmp_path, monkeypatch):
    seen = {}

    def build_all(arch, out_dir, **options):
        seen.update(options)
        raise shards.ShardError("stop here")

    monkeypatch.setattr(driver, "build_all", build_all)
    arguments = ["--arch", harness.ARCH, "--out", str(tmp_path / "job"), "--shards"]
    with pytest.raises(SystemExit):
        driver.main([*arguments, "--shard-launch", "srun -N1", "--mixed-cpus"])
    assert seen["shards"] == {"launch": ["srun -N1"], "mixed_cpus": True}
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
