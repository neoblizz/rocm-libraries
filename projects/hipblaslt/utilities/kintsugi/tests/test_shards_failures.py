# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What a sharded zero-shot build does when its processes, its hosts and its files fail.

Every host is a real process of the worker command with a small CPU budget of its own, and
every build, sharded or on one host, a process of its own, so that a test can kill either
and bounds its wait for both. The libraries are the stub's; each library process notes its
start (``shard_failure_cases``), and the tests count those notes, not the rows a build
published. A test waits on files and on processes, never for a time to pass.
"""

import contextlib
import copy
import json
import os
import shutil
import signal
import time

import pytest
from kintsugi.advisor.zeroshot import freeze

from . import budget_wiring_cases as wiring
from . import parallel_harness as harness
from . import shard_failure_cases as failures
from .test_budget_wiring import without_helpers

NAMES = failures.NAMES  # 12 libraries; every "refused" one fails
LEASE_S = 6.0  # of the builds in which a lease must run out
LAST = [name for name in NAMES if name.startswith("b ")]  # the last four tasks of a build


class Processes:
    """The hosts and the builds of one test; whatever is left of them ends with it."""

    def __init__(self, directory):
        self.directory, self.started = directory, []

    def host(self, job, **options):
        log = self.directory / f"host-{len(self.started)}.log"
        process = failures.start(job, log=log, **options)
        process.log = log
        self.started.append(process)
        return process

    def coordinate(self, job, **options):
        log = self.directory / f"build-{len(self.started)}.log"
        result = log.with_suffix(".json")
        process = failures.coordinate(job, result, log=log, **options)
        process.log, process.result = log, result
        self.started.append(process)
        return process

    def finish(self, process, timeout=240.0):
        return failures.finish(process, process.result, process.log, timeout)

    def build(self, job, **options):
        return self.finish(self.coordinate(job, **options))


def _end(processes):
    """End whatever is left of the hosts and builds of ``processes``, all of them."""
    left = []
    for process in processes.started:
        try:
            failures.kill(process)
        except BaseException as error:  # noqa: BLE001 - the others are ended first
            left.append(error)
    if left:
        raise left[0]


@pytest.fixture
def run(tmp_path):
    processes = Processes(tmp_path)
    yield processes
    _end(processes)


@pytest.fixture
def notes(tmp_path):
    """The directory the library processes of the test note their starts in."""
    directory = tmp_path / "notes"
    directory.mkdir()
    return directory


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    """``failures.comparable`` of the job one host builds of NAMES when nothing fails, on
    as many slots as the build of a sharded job here has: their records then agree in the
    slots too."""
    directory = tmp_path_factory.mktemp("single")
    processes = Processes(directory)
    try:
        return failures.comparable(_built(processes.build(directory / "job")))
    finally:
        _end(processes)


def _built(result):
    assert "raised" not in result, result["raised"]
    return result


def _parted(found):
    """A comparable job without its verdicts, and those verdicts: of the result, of the job
    record and of the freeze."""
    found = copy.deepcopy(found)
    verdicts = [found[name].pop("verdict", None) for name in ("result", "zero-shot-job.json")]
    verdicts.append(found.get("freeze.json", {}).pop("verdict", None))
    return found, verdicts


def _same(result, expected, but=()):
    """Check that the job of ``result`` is the job ``expected`` (``failures.comparable``),
    first without the verdicts, then the verdicts: a failure says which part differs.
    ``but``: names of files the job may hold beside those of ``expected``."""
    found, verdicts = _parted(failures.comparable(result))
    found["files"] = [name for name in found["files"] if name not in but]
    wanted, wanted_verdicts = _parted(expected)
    assert found == wanted
    assert verdicts == wanted_verdicts


def _attempts(result):
    """``{library: its attempts}`` from the ``shards`` section of a job record."""
    return {
        f"{task['type']} {task['layout']}": task["attempts"] for task in result["shards"]["tasks"]
    }


def _outcomes(entries):
    return [entry["outcome"] for entry in entries]


def _hosts(job):
    """``{pid: token}`` of the hosts that worked on the job, from their heartbeat files."""
    found = {}
    for path in (job / "shards" / "hosts").glob("*.json"):
        if not path.name.endswith(".audit.json"):
            document = json.loads(path.read_text())
            found[document["pid"]] = document["host"]
    return found


def _ended(*processes):
    """Wait, for a bounded time, until nothing is left of the sessions of ``processes``."""
    for process in processes:
        failures.until(
            lambda: not failures.members(process.pid), f"the session of {process.pid} to end", 30
        )


def _outcome(job, key):
    """The outcome file of the attempt ``key`` (``"<task>.<attempt>"``)."""
    return json.loads((job / "shards" / "outcome" / key).read_text())


def _unchanged(job, before):
    """Check that the job is as the snapshot ``before`` has it (``failures.snapshot``)."""
    after = failures.snapshot(job)
    assert {
        name: (before.get(name), after.get(name))
        for name in before.keys() | after.keys()
        if before.get(name) != after.get(name)
    } == {}


def _record(job, name):
    """The record file of a library in a job, or in the stage tree of an attempt."""
    label, layout = name.split()
    return job / label / f"record_{layout}.json"


def _started_once(job, notes, result, names=NAMES):
    """The notes of the library processes that started, after checking them against the job
    record: no attempt started twice, on any host; the record has one row for each library
    of the build and an entry for every attempt that started; each published attempt
    started once, in the session of the host the record names; the record in the job is
    that process's."""
    started = failures.starts(notes)
    keys = [note["attempt"] for note in started]
    assert all(keys) and len(set(keys)) == len(keys), sorted(keys)
    by_key = {note["attempt"]: note for note in started}
    tokens = _hosts(job)
    tasks = _built(result)["shards"]["tasks"]
    assert sorted(f"{task['type']} {task['layout']}" for task in tasks) == sorted(names)
    listed = {f"{task['task']}.{entry['attempt']}" for task in tasks for entry in task["attempts"]}
    assert set(keys) <= listed, sorted(set(keys) - listed)
    for task in tasks:
        name = f"{task['type']} {task['layout']}"
        published = [entry for entry in task["attempts"] if entry["outcome"] == "published"]
        assert len(published) <= 1, name
        for entry in published:
            note = by_key[f"{task['task']}.{entry['attempt']}"]
            assert note["library"] == name
            assert tokens[note["session"]] == entry["host"], name
            written = json.loads(_record(job, name).read_text())
            assert written["library_free_audit"]["pid"] == note["pid"], name
    return started


# --- exactly once ----------------------------------------------------------------------------


@pytest.mark.parametrize("stale", [{}, {"claims": "always"}], ids=["listed", "stale-listings"])
def test_hosts_that_race_for_every_library_start_each_once(tmp_path, run, notes, plain, stale):
    """Five hosts, the coordinator's among them, each hold as many libraries as they have
    slots before any library goes on: every host took part in the race for the claims. With
    ``stale`` a host's listing of the claims is empty, as a stale one is, so it tries every
    claim again whenever it has a free slot."""
    release = tmp_path / "release"
    steer = {
        "notes": str(notes),
        "hold": dict.fromkeys(NAMES, "before"),
        "release": str(release),
        "host": {"stale": stale},
    }
    job = tmp_path / "shards" / "job"
    workers = [run.host(job, steer=steer) for _ in range(4)]  # they wait for the plan
    build = run.coordinate(job, steer=steer, shards={"lease_s": 60.0})
    failures.until(
        lambda: all(len(failures.held(notes, each.pid)) == 2 for each in (build, *workers)),
        "every host to hold two libraries",
    )
    release.touch()

    def twice():
        keys = [note["attempt"] for note in failures.starts(notes)]
        return sorted({key for key in keys if keys.count(key) > 1})

    failures.until(lambda: build.poll() is not None or twice(), "the build to end")
    assert twice() == []  # no attempt started a second time, on any host
    result = run.finish(build)
    assert [worker.wait(timeout=120) for worker in workers] == [0] * 4
    # Counted from the starts: one library process per library, whoever won its claim.
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    started = _started_once(job, notes, result)
    assert len({note["session"] for note in started}) == 5
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


# --- a library process that dies -------------------------------------------------------------


FLAKY = dict.fromkeys(["batches", "claims", "offers", "outcome", "tasks"], "flaky")


@pytest.mark.parametrize(
    "stale, lease_s",
    [({}, 3600.0), (FLAKY, LEASE_S), ({"offers": "always"}, LEASE_S)],
    ids=["listed", "flaky-listings", "no-listing-of-offers"],
)
def test_a_library_process_that_dies_once_is_started_again_and_nothing_else_is(
    tmp_path, run, notes, plain, stale, lease_s
):
    """``listed``: no lease runs out while the test waits (an hour), so only the host of the
    dead process can have said that it died, and a build that waited for a lease would not
    end in time. ``flaky-listings``: in every process every other listing of a shard
    directory is empty, as a stale one is: listings only find work sooner.
    ``no-listing-of-offers``: no process ever sees a name in the directory of the offers,
    so the second attempt is found by opening the offer by its name, or not at all."""
    steer = {"notes": str(notes), "die_first": ["a TN"], "host": {"stale": stale}}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    build = run.coordinate(job, steer=steer, shards={"lease_s": lease_s})
    result = _built(run.finish(build, timeout=120.0))
    assert worker.wait(timeout=120) == 0
    started = _started_once(job, notes, result)
    assert failures.ran(notes) == {name: 1 + (name == "a TN") for name in NAMES}
    attempts = _attempts(result)
    first, second = attempts.pop("a TN")
    assert (first["outcome"], second["outcome"]) == ("dead", "published")
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    died = next(
        note for note in started if note["library"] == "a TN" and note["attempt"][-2:] == ".1"
    )
    assert _hosts(job)[died["session"]] == first["host"]
    # Its host said so, of a library process that ended under it.
    outcome = _outcome(job, died["attempt"])
    assert (outcome["state"], outcome["by"]) == ("dead", "host")
    assert outcome["error"]["type"] == "BrokenProcessPool"
    # The job is the one of a build in which nothing died.
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


# --- a host that dies ------------------------------------------------------------------------


@pytest.mark.parametrize("built", [False, True], ids=["it-had-built-none", "it-had-built"])
def test_what_a_dead_host_was_building_is_built_again_by_another(
    tmp_path, run, notes, plain, built
):
    """``built``: the host dies after libraries it built entered the job (it holds two of
    the last four), else while it builds its first two. Either way the job is the one of a
    build in which no host died."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    # Its held libraries write every file and then never end; the other hosts wait for that.
    held = LAST if built else NAMES
    never = dict(steer, hold=dict.fromkeys(held, "after"), release=str(tmp_path / "never"))
    doomed = run.host(job, steer=never)
    other = run.host(job, steer=steer)
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})

    def reached():
        waiting = {note["library"] for note in failures.held(notes)}
        return len(failures.held(notes, doomed.pid)) == 2 and all(
            _record(job, name).is_file() for name in set(NAMES) - waiting - set(held)
        )

    failures.until(reached, "the host to hold two libraries")
    lost = failures.held(notes, doomed.pid)
    mine = {note["library"] for note in failures.ended(notes) if note["session"] == doomed.pid}
    assert bool(mine - {note["library"] for note in lost}) == built
    failures.kill(doomed)  # the host with its libraries, as when its node goes down
    release.touch()
    result = _built(run.finish(build))
    assert doomed.returncode == -signal.SIGKILL and other.wait(timeout=120) == 0
    started = _started_once(job, notes, result)
    names = {note["library"] for note in lost}
    assert len(names) == 2
    assert failures.ran(notes) == {name: 1 + (name in names) for name in NAMES}
    # The dead attempts are in the sealed job record, with their host and the reason.
    sealed = json.loads((job / "zero-shot-job.json").read_text())
    assert sealed["shards"] == result["shards"]
    attempts, token = _attempts(sealed), _hosts(job)[doomed.pid]
    for name in names:
        first, second = attempts.pop(name)
        assert (first["outcome"], second["outcome"]) == ("dead", "published"), name
        assert first["host"] == token != second["host"] and first["reason"], name
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    for note in lost:  # given up by the coordinator: no host was left to say so
        outcome = _outcome(job, note["attempt"])
        assert (outcome["state"], outcome["by"]) == ("dead", "coordinator")
    assert {note["session"] for note in started if note["attempt"][-2:] == ".2"} <= {
        other.pid,
        build.pid,
    }
    # What they wrote is kept in their stages and is no file of the job.
    published = {
        path.stat().st_ino
        for path in job.rglob("*")
        if path.is_file() and path.relative_to(job).parts[0] != "shards"
    }
    for note in lost:
        tree = job / "shards" / "work" / note["attempt"] / "tree"
        left = json.loads(_record(tree, note["library"]).read_text())
        kept = json.loads(_record(job, note["library"]).read_text())
        assert left["library_free_audit"]["pid"] == note["pid"]
        assert kept["library_free_audit"]["pid"] != note["pid"]
        assert {kernel["solution_uid"] for kernel in left.get("kernels", [])}.isdisjoint(
            kernel["solution_uid"] for kernel in kept.get("kernels", [])
        )
        assert not published & {p.stat().st_ino for p in tree.rglob("*") if p.is_file()}
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"
    # The host that said no last word is in the sealed record as lost.
    listed = {host["host"]: host for host in sealed["shards"]["hosts"]}
    assert (listed[token]["state"], listed[token]["published"]) == ("lost", built)


@pytest.mark.parametrize("every", [False, True], ids=["the-host", "every-process"])
def test_a_host_that_is_told_to_stop_gives_its_libraries_back_at_once(
    tmp_path, run, notes, plain, every
):
    """SIGTERM to the host, or to every process of it as a scheduler sends it to a cancelled
    allocation. No lease runs out while the test waits (an hour): the host itself says that
    its libraries are dead."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    after = dict(steer, hold=dict.fromkeys(NAMES, "after"), release=str(tmp_path / "never"))
    stopped = run.host(job, steer=after)
    build = run.coordinate(job, steer=steer, shards={"lease_s": 3600.0})
    failures.until(
        lambda: len(failures.held(notes, stopped.pid)) == 2, "the host to hold two libraries"
    )
    lost = failures.held(notes, stopped.pid)
    for pid in failures.members(stopped.pid) if every else [stopped.pid]:
        with contextlib.suppress(ProcessLookupError):  # it ended with the one before it
            os.kill(pid, signal.SIGTERM)
    assert stopped.wait(timeout=120) == 4, stopped.log.read_text()[-400:]
    failures.until(lambda: not failures.members(stopped.pid), "its libraries to end", 30)
    release.touch()
    result = _built(run.finish(build))
    started = _started_once(job, notes, result)
    names = {note["library"] for note in lost}
    assert failures.ran(notes) == {name: 1 + (name in names) for name in NAMES}
    attempts, token = _attempts(result), _hosts(job)[stopped.pid]
    for name in names:
        first, second = attempts.pop(name)
        assert (first["outcome"], second["outcome"]) == ("dead", "published"), name
        assert first["host"] == token != second["host"], name
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    for note in lost:
        outcome = _outcome(job, note["attempt"])
        assert (outcome["state"], outcome["by"]) == ("dead", "host")
    assert stopped.pid not in {note["session"] for note in started if note not in lost}
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_a_host_that_is_told_to_stop_gives_back_libraries_that_do_not_listen(
    tmp_path, run, notes, plain
):
    """Its libraries do not look at the event that stops them, as a library deep in a
    derivation does not for a long time. The host says at once that they are dead: before
    the lease runs out, and before the scheduler, here the test, kills what is left of it."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    deaf = dict(steer, hold=dict.fromkeys(NAMES, "deaf"), release=str(tmp_path / "never"))
    stopped = run.host(job, steer=deaf)
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})
    failures.until(
        lambda: len(failures.held(notes, stopped.pid)) == 2, "the host to hold two libraries"
    )
    lost = failures.held(notes, stopped.pid)
    heartbeat = job / "shards" / "hosts" / f"{_hosts(job)[stopped.pid]}.json"
    before = json.loads(heartbeat.read_text())["beat"]
    os.kill(stopped.pid, signal.SIGTERM)
    outcomes = [job / "shards" / "outcome" / note["attempt"] for note in lost]
    failures.until(
        lambda: all(path.exists() for path in outcomes), "its libraries to be given back", 30
    )
    for note in lost:  # by the host itself: no lease was waited for
        outcome = _outcome(job, note["attempt"])
        assert (outcome["state"], outcome["by"]) == ("dead", "host")
    # A lease is four heartbeats: the host did not wait one out before it said so.
    assert json.loads(heartbeat.read_text())["beat"] - before <= 2
    failures.kill(stopped)
    release.touch()
    result = _built(run.finish(build))
    _started_once(job, notes, result)
    names = {note["library"] for note in lost}
    assert failures.ran(notes) == {name: 1 + (name in names) for name in NAMES}
    attempts = _attempts(result)
    for name in names:
        assert _outcomes(attempts.pop(name)) == ["dead", "published"], name
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_a_build_outlives_a_dead_library_a_dead_host_and_a_stopped_host_at_once(
    tmp_path, run, notes, plain
):
    """One host is killed and one gets SIGTERM while each builds two libraries, and the
    first process of another library dies: five attempts end dead, each is made again once,
    and the job is the one of a build in which nothing failed."""
    release = tmp_path / "release"
    steer = {
        "notes": str(notes),
        "die_first": ["b TT"],  # the last task: none of the first eight a host takes
        "hold": dict.fromkeys(NAMES, "before"),
        "release": str(release),
    }
    after = dict(steer, hold=dict.fromkeys(NAMES, "after"), release=str(tmp_path / "never"))
    job = tmp_path / "shards" / "job"
    doomed, stopped = run.host(job, steer=after), run.host(job, steer=after)
    other = run.host(job, steer=steer)
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S, "attempts": 3})
    failures.until(
        lambda: all(len(failures.held(notes, each.pid)) == 2 for each in (doomed, stopped)),
        "two hosts to hold two libraries each",
    )
    lost = [*failures.held(notes, doomed.pid), *failures.held(notes, stopped.pid)]
    failures.kill(doomed)
    os.kill(stopped.pid, signal.SIGTERM)
    assert stopped.wait(timeout=120) == 4, stopped.log.read_text()[-400:]
    release.touch()
    result = _built(run.finish(build))
    assert other.wait(timeout=120) == 0
    _started_once(job, notes, result)
    attempts = _attempts(result)
    again = {note["library"] for note in lost} | {"b TT"}
    assert len(again) == 5
    assert {name: _outcomes(entries) for name, entries in attempts.items()} == {
        name: ["dead", "published"] if name in again else ["published"] for name in NAMES
    }
    assert failures.ran(notes) == {name: 1 + (name in again) for name in NAMES}
    _ended(doomed, stopped, other, build)
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_the_status_command_does_not_call_a_dead_host_working(tmp_path, run, notes):
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    dead = run.host(job, steer=steer)
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})
    failures.until(
        lambda: all(len(failures.held(notes, each.pid)) == 2 for each in (dead, build)),
        "both hosts to hold two libraries",
    )
    tokens = _hosts(job)
    lost = [note["attempt"].split(".")[0] for note in failures.held(notes, dead.pid)]
    states = {host["host"]: host["state"] for host in failures.status(job)["hosts"]}
    assert states == {tokens[dead.pid]: "working", tokens[build.pid]: "working"}
    failures.kill(dead)
    # The coordinator gave its libraries up: its lease has run out.
    offers = job / "shards" / "offers"
    failures.until(
        lambda: all((offers / f"{task}.2").exists() for task in lost),
        "the libraries of the dead host to be offered again",
    )
    said = failures.status(job)
    states = {host["host"]: host["state"] for host in said["hosts"]}
    assert states[tokens[build.pid]] == "working"
    assert states[tokens[dead.pid]] != "working"
    # Its attempts ended, and none of it runs.
    ended = {(entry["task"], entry["attempt"]) for entry in said["ended_attempts"]}
    assert {(int(task), 1) for task in lost} <= ended
    assert tokens[dead.pid] not in {entry["host"] for entry in said["running"]}


# --- a coordinator that dies -----------------------------------------------------------------


# Of the driver's command.
CLI = ["--shards", "--workers", "2", "--helpers", "0", "--shard-lease", str(LEASE_S)]


def _interrupted(tmp_path, run, notes, with_worker, cli=False, built=True):
    """A build whose coordinator was killed during synthesis. A worker host and the
    coordinator's own host each hold two libraries (those of the coordinator died with it),
    and every library that is neither held nor one of the last four is published in the
    job. ``built``: the coordinator's own host built the published ones (the worker host
    held whatever it took); else the worker host built them and the coordinator's own held
    whatever it took. The worker host lives on if ``with_worker``. ``cli``: the coordinator
    was the driver's command. ``(job, steer, release, worker, coordinator)``: touching
    ``release`` ends the hold."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(LAST, "before"), "release": str(release)}
    every = dict(steer, hold=dict.fromkeys(NAMES, "before"))
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=every if built else steer)
    settings = {"cli": CLI} if cli else {"shards": {"lease_s": LEASE_S}}
    build = run.coordinate(job, steer=steer if built else every, **settings)

    def reached():
        held = {note["library"] for note in failures.held(notes)}
        counts = [len(failures.held(notes, each.pid)) for each in (build, worker)]
        return counts == [2, 2] and all(
            _record(job, name).is_file() for name in set(NAMES) - held - set(LAST)
        )

    failures.until(reached, "each host to hold two libraries and the others to be published")
    failures.kill(build)
    if not with_worker:
        failures.kill(worker)
    assert not (job / "zero-shot-job.json").exists() and not (job / "shards" / "closed").exists()
    return job, steer, release, worker, build


def _busy(build, result, job):
    """Whether ``build`` was refused for a coordinator at work on ``job``."""
    if build.returncode != failures.REFUSED:
        return False
    return "coordinator" in result["raised"][1].replace(str(job), "")


def _resume(run, job, steer, before=None):
    """The build that resumes ``job`` after its coordinator was killed. It is started again
    while it is refused for a coordinator at work: a layer may hold a job for its dead
    coordinator until a lease ran out. ``before()`` runs once the build is started."""
    deadline = time.monotonic() + 5 * LEASE_S
    while True:
        build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S, "resume": True})
        if before is not None:
            before()
        result = run.finish(build)
        if not _busy(build, result, job) or time.monotonic() > deadline:
            return _built(result)
        time.sleep(0.5)


@pytest.mark.parametrize("built", [False, True], ids=["its-host-built-none", "its-host-built"])
def test_a_killed_coordinator_resumes_and_starts_no_finished_library_again(
    tmp_path, run, notes, plain, built
):
    """``built``: whether libraries the killed coordinator's own host had built are in the
    job. Either way the resumed job is the one of a build that was not interrupted."""
    job, steer, release, worker, dead = _interrupted(tmp_path, run, notes, True, built=built)
    lost = {note["library"] for note in failures.held(notes, dead.pid)}
    assert len(lost) == 2 and set(failures.ran(notes).values()) == {1}
    # Whose libraries are in the job when the coordinator dies.
    assert {note["session"] for note in failures.ended(notes)} == {
        dead.pid if built else worker.pid
    }
    result = _resume(run, job, steer, before=release.touch)
    worker.wait(timeout=120)
    _started_once(job, notes, result)
    # Published before the stop, or still running on the live host: not started again. What
    # the dead coordinator's own host was building ran out with the lease.
    assert failures.ran(notes) == {name: 1 + (name in lost) for name in NAMES}
    attempts = _attempts(result)
    for name in lost:
        assert _outcomes(attempts.pop(name)) == ["dead", "published"], name
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"
    # The killed coordinator's own host said no last word: the sealed record lists it as lost.
    listed = {host["host"]: host for host in result["shards"]["hosts"]}
    gone = listed[_hosts(job)[dead.pid]]
    assert (gone["state"], gone["published"]) == ("lost", built)


# What a resume must be refused for, and what the refusal says.
REQUESTS = {
    "other-types": ({"types": ["a"]}, "another build"),
    "other-options": ({"options": {"seed": 7}}, "another build"),
    "other-libraries": ({"labels": ["a", "b"]}, "another build"),
    "other-layouts": ({"unserved": ["a TT"]}, "another build"),  # in the same scope
    "other-attempts": ({"shards": {"attempts": 3}}, "another build"),
    "a-job-record": ({}, "job record"),
    "a-finished-job": ({}, "job record"),
    # The driver's command: its refusal must leave the session audit alone too.
    "command-other-types": ({"cli": [*CLI, "--resume", "--type", "a"]}, "another build"),
    "command-other-attempts": (
        {"cli": [*CLI, "--resume", "--shard-attempts", "3"]},
        "another build",
    ),
}


@pytest.mark.parametrize("what", list(REQUESTS))
def test_a_resume_that_must_be_refused_changes_no_file(tmp_path, run, notes, what):
    """Another request (its types, its options, the libraries or the layouts discovery
    finds, the attempts of the plan), a job that has a record, and a finished job. No file
    of the job is changed, not even written again with the bytes it had."""
    request, cause = REQUESTS[what]
    if what == "a-finished-job":
        job, steer = tmp_path / "shards" / "job", {"notes": str(notes)}
        _built(run.build(job, steer=steer, shards={"lease_s": LEASE_S}))
    else:
        job, steer, release, _, _ = _interrupted(tmp_path, run, notes, False, cli="cli" in request)
        release.touch()  # a build that went on would hold nothing: it would end
    if what == "a-job-record":  # of a build that got past synthesis before it stopped
        (job / "zero-shot-job.json").write_text("{}\n")
    before, started = failures.snapshot(job), failures.starts(notes)
    settings = dict(request)
    if "cli" not in settings:
        resumed = {"lease_s": LEASE_S, "resume": True}
        settings["shards"] = dict(resumed, **settings.get("shards", {}))
    build = run.coordinate(job, steer=steer, **settings)
    result = run.finish(build)
    if "cli" in settings:
        assert result == {"exit": 2}, build.log.read_text()[-600:]
        assert cause in build.log.read_text()
    else:
        assert build.returncode == failures.REFUSED, result.get("verdict") or result
        assert cause in result["raised"][1]
    assert failures.starts(notes) == started
    _unchanged(job, before)


# --- a build on one host ---------------------------------------------------------------------


def test_a_job_built_on_one_host_has_no_shards_and_its_freeze_admits_no_file_there(tmp_path, run):
    job = tmp_path / "job"
    result = _built(run.build(job, cpus=4))
    assert "shards" not in result
    assert "shards" not in json.loads((job / "zero-shot-job.json").read_text())
    assert not (job / "shards").exists() and freeze.verify(job)["status"] == "verified"
    # A directory named as the transport of a sharded build hides no logic file here.
    (job / "shards").mkdir()
    (job / "shards" / "extra.yaml").write_text("Solutions: []\n")
    check = freeze.verify(job)
    assert check["status"] == "mismatch" and "shards/extra.yaml" in check["detail"]


def test_a_build_on_one_host_does_not_freeze_a_job_with_a_logic_file_under_shards(tmp_path, run):
    job = tmp_path / "job"
    (job / "shards").mkdir(parents=True)
    (job / "shards" / "planted.yaml").write_text("Solutions: []\n")
    result = _built(run.build(job, cpus=4))
    assert "shards" not in result
    assert result["freeze"]["status"] == "refused"
    assert "shards/planted.yaml" in result["freeze"]["reason"]
    assert result["verdict"]["status"] == "failed"


# --- libraries that fail ---------------------------------------------------------------------


def _row(result, name):
    label, layout = name.split()
    return next(
        row for row in result["libraries"] if (row["type"], row["layout"]) == (label, layout)
    )


def test_a_library_that_fails_is_a_result_and_is_not_started_again(
    tmp_path, monkeypatch, run, notes
):
    harness.steer(monkeypatch, failures={"b NT": "raise"})
    single = failures.comparable(_built(run.build(tmp_path / "single" / "job")))
    steer = {"notes": str(notes)}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    result = _built(run.build(job, steer=steer, shards={"lease_s": 3600.0}))
    assert worker.wait(timeout=120) == 0
    _started_once(job, notes, result)
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())
    row = _row(result, "b NT")
    assert row["outcome"] == "failed" and "stub: the library failed" in row["error"]
    _same(result, single)
    assert freeze.verify(job)["status"] == "verified"


@pytest.mark.parametrize("attempts", [2, 3])
def test_a_library_whose_every_process_dies_is_the_dead_worker_of_a_build_on_one_host(
    tmp_path, monkeypatch, run, notes, attempts
):
    harness.steer(monkeypatch, failures={"a TN": "die"})
    single = failures.comparable(_built(run.build(tmp_path / "single" / "job")))
    steer = {"notes": str(notes)}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    settings = {"lease_s": 3600.0, "attempts": attempts}
    result = _built(run.build(job, steer=steer, shards=settings))  # it ends: nothing hangs
    assert worker.wait(timeout=120) == 0
    _started_once(job, notes, result)
    assert failures.ran(notes) == {name: attempts if name == "a TN" else 1 for name in NAMES}
    found = _attempts(result)
    assert _outcomes(found.pop("a TN")) == ["dead"] * attempts
    assert all(_outcomes(entries) == ["published"] for entries in found.values())
    # The record of a dead worker, and the job a build on one host makes of it: every
    # library withdrawn for the audit that is missing.
    assert _row(result, "a TN")["error"].startswith("worker: BrokenProcessPool: ")
    assert result["verdict"] == {"status": "failed", "reasons": ["no library file was written"]}
    _same(result, single)


# --- a host that wakes too late --------------------------------------------------------------


def test_a_host_given_up_cannot_publish_what_its_libraries_finish_later(
    tmp_path, run, notes, plain
):
    release, late = tmp_path / "release", tmp_path / "late"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    # Its libraries write every file and wait for the test; the coordinator's wait for it.
    after = dict(steer, hold=dict.fromkeys(NAMES, "after"), release=str(late))
    zombie = run.host(job, steer=after)
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})
    failures.until(
        lambda: len(failures.held(notes, zombie.pid)) == 2, "the host to hold two libraries"
    )
    lost = failures.held(notes, zombie.pid)
    names = {note["library"] for note in lost}
    os.kill(zombie.pid, signal.SIGSTOP)  # the host only: its libraries live on
    for name in set(NAMES) - names:
        (tmp_path / f"release-{name.replace(' ', '-')}").touch()

    def offered_again():
        again = [note for note in failures.held(notes, build.pid) if note["library"] in names]
        return len(again) == 2 and all(note["attempt"][-2:] == ".2" for note in again)

    # The lease ran out, and the coordinator's own host holds the second attempts.
    failures.until(offered_again, "the libraries of the stopped host to be started again")
    given_up = {
        note["attempt"]: (job / "shards" / "outcome" / note["attempt"]).read_bytes()
        for note in lost
    }
    late.touch()
    failures.until(
        lambda: {note["pid"] for note in lost} <= {note["pid"] for note in failures.ended(notes)},
        "the libraries of the stopped host to return their records",
    )
    os.kill(zombie.pid, signal.SIGCONT)  # it wakes with two records and no attempt
    release.touch()
    result = _built(run.finish(build))
    zombie.wait(timeout=120)
    said = zombie.log.read_text()
    for key, outcome in given_up.items():
        # The host came back to the attempt (it says so twice: started, and how it ended),
        # and the outcome is still the one the coordinator wrote.
        assert said.count(f"task {key.split('.')[0]} attempt 1: ") >= 2, said[-600:]
        assert (job / "shards" / "outcome" / key).read_bytes() == outcome
        assert (_outcome(job, key)["state"], _outcome(job, key)["by"]) == ("dead", "coordinator")
    started = _started_once(job, notes, result)
    assert failures.ran(notes) == {name: 1 + (name in names) for name in NAMES}
    attempts, token = _attempts(result), _hosts(job)[zombie.pid]
    for note in lost:
        first, second = attempts.pop(note["library"])
        assert (first["outcome"], second["outcome"]) == ("dead", "published")
        assert first["host"] == token != second["host"]
        # What it finished stays in its stage.
        tree = job / "shards" / "work" / note["attempt"] / "tree"
        left = json.loads(_record(tree, note["library"]).read_text())
        kept = json.loads(_record(job, note["library"]).read_text())
        assert left["library_free_audit"]["pid"] == note["pid"]
        assert kept["library_free_audit"]["pid"] != note["pid"]
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    assert not [note for note in started if note["session"] == zombie.pid and note not in lost]
    # The job is exactly one build's files.
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


# --- what is not believed --------------------------------------------------------------------

CHEATS = [
    "another record",
    "outside its stage",
    "a linked directory",
    "another library's name",
    "a sibling's record",
    "a sibling's logic file",
    "a published sibling's logic file",
    "other bytes",
    "no sha256",
    "a wrong sha256",
    "an unnamed file",
    "a link for a file",
    "an unnamed link",
]
UNNAMED = ("an unnamed file", "an unnamed link")  # the attempt may stand without the file


def test_a_host_given_up_while_it_writes_the_outcome_of_a_record_cannot_publish_it(
    tmp_path, run, notes, plain
):
    """A host is held where it writes the outcome of the first library it built, a record,
    and is stopped there, as a suspended job is. After the lease the coordinator gives the
    attempt up and the library is built again. Then the host wakes and goes on with that
    write: the outcome stays the coordinator's, and the job holds the second build."""
    go = tmp_path / "go"
    steer = {"notes": str(notes)}
    job = tmp_path / "shards" / "job"
    zombie = run.host(job, steer=dict(steer, host={"pause": ["shards/outcome/", str(go)]}))
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})
    failures.until(
        lambda: zombie.pid in failures.paused(notes), "the host to come to its first outcome"
    )
    (key,) = [
        note["file"].split("/")[-1] for note in failures.pauses(notes) if note["pid"] == zombie.pid
    ]
    # The library returned its record: the host staged it, and its outcome is not written.
    outcome = job / "shards" / "outcome" / key
    assert (job / "shards" / "work" / key / "record.json").is_file() and not outcome.exists()
    os.kill(zombie.pid, signal.SIGSTOP)
    failures.until(lambda: failures.stopped(zombie.pid), "the host to stop")
    go.touch()  # once it wakes it goes on to write that outcome
    failures.until(outcome.exists, "the coordinator to give the attempt up")
    given_up = outcome.read_bytes()
    assert (_outcome(job, key)["state"], _outcome(job, key)["by"]) == ("dead", "coordinator")
    os.kill(zombie.pid, signal.SIGCONT)
    result = _built(run.finish(build))
    zombie.wait(timeout=120)
    assert outcome.read_bytes() == given_up
    started = _started_once(job, notes, result)
    name = next(note["library"] for note in started if note["attempt"] == key)
    assert failures.ran(notes)[name] == 2
    first, second = _attempts(result)[name]
    assert (first["outcome"], second["outcome"]) == ("dead", "published")
    assert first["host"] == _hosts(job)[zombie.pid] != second["host"]
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def _closed(build, result):
    """Whether a build failed closed: it raised ShardError, or its verdict is ``failed``."""
    assert build.returncode in (failures.BUILT, failures.REFUSED), result
    return "raised" in result or result["verdict"]["status"] == "failed"


@pytest.mark.parametrize("how", CHEATS, ids=[how.replace(" ", "-") for how in CHEATS])
def test_a_record_that_must_not_be_believed_is_not_published(tmp_path, run, notes, plain, how):
    """The first process of one library returns a record that disagrees with the file it
    staged, or names or leaves in its stage what is not its own (``failures._cheated``).
    That attempt is not published, or the build fails closed; either way neither what the
    cheat planted nor the library of that attempt is in the published tree. With the logic
    file of a sibling the record is in order but for that name, once before the sibling is
    published and once after it."""
    release = tmp_path / "release"
    late = how == "a published sibling's logic file"
    steer = {
        "notes": str(notes),
        "cheat_first": {"a NT": "a sibling's logic file" if late else how},
        # The sibling a cheat may name waits for the cheat's verdict; or the cheat's record
        # waits until the sibling is published.
        "hold": {"a NT": "after"} if late else {"a NN": "before"},
        "release": str(release),
    }
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    build = run.coordinate(job, steer=steer, shards={"lease_s": 3600.0})

    def settled():
        if build.poll() is not None:
            return True
        if late:
            return _record(job, "a NN").is_file()
        tasks = {
            note["attempt"].split(".")[0]
            for note in failures.starts(notes)
            if note["library"] == "a NT"
        }
        offers = job / "shards" / "offers"
        return _record(job, "a NT").is_file() or any(
            (offers / f"{task}.2").exists() for task in tasks
        )

    failures.until(settled, "the cheat's attempt to be settled, or its sibling published")
    release.touch()
    result = run.finish(build)
    worker.wait(timeout=120)
    (cheat,) = failures.cheats(notes)  # the first process of the library did return it
    assert (cheat["library"], cheat["attempt"][-2:]) == ("a NT", ".1")
    if not _closed(build, result):
        found = _attempts(result)["a NT"]
        if how not in UNNAMED:
            assert _outcomes(found)[0] != "published"
        assert _outcomes(found)[-1] == "published"
        _started_once(job, notes, result)
        assert failures.ran(notes) == {name: len(_attempts(result)[name]) for name in NAMES}
        _same(result, plain)
        assert freeze.verify(job)["status"] == "verified"
    # However the build ended.
    assert failures.tainted(job) == []
    if how not in UNNAMED:
        assert not failures.produced(notes, cheat["attempt"]) & failures.published_uids(job)


def _sealed(job):
    """The names of the files a job seals: those its record says its workers wrote, and
    those its freeze lists."""
    names = set(json.loads((job / "zero-shot-job.json").read_text()).get("written") or {})
    if (job / "freeze.json").is_file():
        frozen = json.loads((job / "freeze.json").read_text())
        names |= set(frozen["records"])
        names |= {item["file"] for item in frozen["published"] + frozen.get("mx_published", [])}
    return names


def test_a_library_that_writes_into_the_job_itself_gets_nothing_into_it(
    tmp_path, run, notes, plain
):
    """The first process of one library writes a file into the job, outside its stage, while
    its guard watches, as a mistaken path in a synthesis would. The guard of a staged
    library allows its stage alone: the attempt is refused, or its library is not
    library-free; and the file it wrote is no file the job seals."""
    steer = {"notes": str(notes), "trespass_first": ["a NT"]}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    result = _built(run.build(job, steer=steer, shards={"lease_s": 60.0}))
    worker.wait(timeout=120)
    (tried,) = failures.trespasses(notes)  # the synthesis did try to write it, once
    planted = f"a/{failures.MARK}.txt"
    assert os.path.basename(tried["file"]) == f"{failures.MARK}.txt"
    assert tried["denied"] is None or not (job / planted).exists()
    found = _attempts(result)["a NT"]
    refused = _outcomes(found)[0] != "published"
    assert refused or _row(result, "a NT")["library_free"] is not True
    if refused:  # and built again: the job is the one in which nothing of the kind happened
        assert _outcomes(found)[-1] == "published"
        _started_once(job, notes, result)
        _same(result, plain, but=[planted])  # a file that was written may lie there, unsealed
        assert freeze.verify(job)["status"] == "verified"
    assert planted not in _sealed(job)


GARBLED = [
    ("outcome", "not json"),
    ("outcome", "duplicate keys"),
    ("outcome", "another host"),
    ("outcome", "no guard summary"),
    ("outcome", "no violation count"),
    ("outcome", "a violation"),
    ("outcome", failures.PIPE),
    ("claim", "not json"),
    ("claim", "duplicate keys"),
]


@pytest.mark.parametrize("what, how", GARBLED, ids=["-".join(g).replace(" ", "-") for g in GARBLED])
def test_an_attempt_whose_claim_or_outcome_is_not_one_json_object_is_not_published(
    tmp_path, run, notes, plain, what, how
):
    """A host writes its first claim, or its first outcome, as bytes that are not JSON, or
    as an object that has one key twice; or its first outcome names another host than its
    claim, does not say what the host's own guard recorded, or says that it recorded a
    violation; or its first outcome is a named pipe, which nothing ever writes to."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    garbler = run.host(job, steer=dict(steer, host={"garble": [what, how]}))
    # The lease outlasts the garbled attempt by far: only what its files hold can end it.
    build = run.coordinate(job, steer=steer, shards={"lease_s": 20.0})
    failures.until(
        lambda: build.poll() is not None or len(failures.held(notes, garbler.pid)) == 2,
        "the host to hold two libraries",
    )
    release.touch()
    result = run.finish(build, timeout=120.0)
    garbler.wait(timeout=120)
    (key,) = failures.garbled(notes)
    task, attempt = (int(part) for part in key.split("."))
    assert os.path.lexists(job / "shards" / {"claim": "claims", "outcome": "outcome"}[what] / key)
    if not _closed(build, result):
        row = next(row for row in result["shards"]["tasks"] if row["task"] == task)
        entry = next(entry for entry in row["attempts"] if entry["attempt"] == attempt)
        assert entry["outcome"] != "published"
        assert _outcomes(row["attempts"])[-1] == "published"
        _started_once(job, notes, result)
        _same(result, plain)
        assert freeze.verify(job)["status"] == "verified"
    # However the build ended: the library of that attempt is not in the published tree.
    assert not failures.produced(notes, key) & failures.published_uids(job)


# --- who may work ----------------------------------------------------------------------------

REAL = {"manifest": "real"}  # the manifest the module computes, on every host of the test


def test_hosts_that_differ_from_the_plan_refuse_and_say_in_what(tmp_path, run, notes, plain):
    release = tmp_path / "release"
    steer = {
        "notes": str(notes),
        "hold": dict.fromkeys(NAMES, "before"),
        "release": str(release),
        "host": REAL,
    }
    job = tmp_path / "shards" / "job"

    def reads(**parts):
        return dict(steer, host=dict(REAL, reads=parts))

    different = {
        "KINTSUGI_OPERAND_BUDGET_BYTES": run.host(
            job, steer=steer, environment={"KINTSUGI_OPERAND_BUDGET_BYTES": "12345"}
        ),
        "package": run.host(job, steer=reads(package="README.md")),
        "python": run.host(job, steer=reads(python="3.99.0")),
        "numpy": run.host(job, steer=reads(numpy="0.0.1")),
        "cpu": run.host(job, steer=reads(cpu="another cpu")),
    }
    # It differs only in what a host may use, its CPUs and its memory per worker: it works.
    same = run.host(job, cpus=1, steer=steer, environment={"KINTSUGI_WORKER_MEMORY_MB": "256"})
    build = run.coordinate(job, steer=steer, shards={"lease_s": 60.0})
    failures.until(lambda: len(failures.held(notes, same.pid)) == 1, "the host to hold a library")
    release.touch()
    result = _built(run.finish(build))
    wrong = {}
    for part, host in different.items():
        status, said = host.wait(timeout=120), host.log.read_text()
        if status != 3 or part not in said:
            wrong[part] = (status, said[-400:])
    assert wrong == {}
    assert same.wait(timeout=120) == 0
    # The build went on without them: nothing started on them, no attempt is theirs.
    started = _started_once(job, notes, result)
    refused = {host.pid for host in different.values()}
    assert not refused & {note["session"] for note in started}
    assert same.pid in {note["session"] for note in started}
    tokens = _hosts(job)
    used = {entry["host"] for entries in _attempts(result).values() for entry in entries}
    assert not used & {token for pid, token in tokens.items() if pid in refused}
    assert result["shards"]["mixed_cpus"] is False
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_a_host_that_looked_too_early_finds_the_plan_and_the_batch_when_they_appear(
    tmp_path, run, notes, plain
):
    """The client of a network filesystem remembers a lookup that found nothing until the
    directory changes for it; the layer's remedy is to create and remove a file there. A
    host whose lookups are remembered that way waits for the plan and then for the batch,
    each of which appears after the host has looked for it: it must still join."""
    release, go = tmp_path / "release", tmp_path / "go"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    (job / "shards").mkdir(parents=True)  # as the coordinator makes it, before its discovery
    (job / "shards").chmod(0o700)
    waiting = run.host(job, steer=dict(steer, host={"cached": True}))
    failures.until(
        lambda: (notes / "missed-shards-plan.json").exists(), "the host to look for the plan"
    )
    late = dict(steer, host={"pause": ["shards/batches/1.json", str(go)]})
    build = run.coordinate(job, steer=late, shards={"lease_s": 60.0})
    failures.until(
        lambda: (notes / "missed-batches-1.json").exists(), "the host to look for the batch", 60
    )
    go.touch()
    failures.until(
        lambda: len(failures.held(notes, waiting.pid)) == 2, "the host to take two libraries", 60
    )
    release.touch()
    result = _built(run.finish(build))
    assert waiting.wait(timeout=120) == 0
    _started_once(job, notes, result)
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_a_host_whose_own_audit_is_not_clean_at_its_end_is_a_reason_in_the_verdict(
    tmp_path, run, notes, plain
):
    """Its libraries were accepted while its guard had recorded nothing. Then its guard
    records a violation and it stops: what it built stays in the job, and the verdict names
    the host whose last audit is not clean."""
    release, now = tmp_path / "release", tmp_path / "violate"
    steer = {"notes": str(notes), "hold": dict.fromkeys(LAST, "before"), "release": str(release)}
    every = dict(steer, hold=dict.fromkeys(NAMES, "before"))
    job = tmp_path / "shards" / "job"
    violator = run.host(job, steer=dict(steer, host={"violate": str(now)}))
    # The coordinator's own host holds what it takes: the published libraries are the host's.
    build = run.coordinate(job, steer=every, shards={"lease_s": LEASE_S})

    def reached():
        held = {note["library"] for note in failures.held(notes)}
        counts = [len(failures.held(notes, each.pid)) for each in (build, violator)]
        return counts == [2, 2] and all(
            _record(job, name).is_file() for name in set(NAMES) - held - set(LAST)
        )

    failures.until(reached, "the host to hold two libraries after it built the others")
    lost = {note["library"] for note in failures.held(notes, violator.pid)}
    now.touch()
    assert violator.wait(timeout=120) == 4, violator.log.read_text()[-400:]
    release.touch()
    result = _built(run.finish(build))
    _started_once(job, notes, result)
    assert failures.ran(notes) == {name: 1 + (name in lost) for name in NAMES}
    token = _hosts(job)[violator.pid]
    listed = {host["host"]: host for host in result["shards"]["hosts"]}
    assert listed[token]["published"] is True
    assert (listed[token].get("audit") or {}).get("violations") == 1
    # The job is the undisturbed one but for its verdict, which has one more reason.
    found, verdicts = _parted(failures.comparable(result))
    wanted, (verdict, _, _) = _parted(plain)
    assert found == wanted
    more = [reason for reason in verdicts[0]["reasons"] if reason not in verdict["reasons"]]
    assert len(more) == 1 and "library-free" in more[0] and token in more[0], more
    assert sorted(verdicts[0]["reasons"]) == sorted([*verdict["reasons"], *more])
    # The same verdict in the result, in the job record and in the freeze.
    assert verdicts == [{"status": "incomplete", "reasons": verdicts[0]["reasons"]}] * 3
    assert freeze.verify(job)["status"] == "verified"


def test_a_host_given_the_plan_of_another_job_writes_nothing_into_that_job(tmp_path, run, notes):
    steer = {"notes": str(notes)}
    job = tmp_path / "shards" / "job"
    _built(run.build(job, steer=steer, shards={"lease_s": LEASE_S}))
    # A directory that holds the plan of ``job``, which the operator did not name.
    given = tmp_path / "given" / "job"
    (given / "shards").mkdir(parents=True)
    (given / "shards").chmod(0o700)
    shutil.copy(job / "shards" / "plan.json", given / "shards" / "plan.json")
    before = failures.snapshot(job)
    host = run.host(given, steer=steer)
    assert host.wait(timeout=120) == 3, host.log.read_text()[-400:]
    after = failures.snapshot(job)
    assert sorted(after.keys() ^ before.keys()) == []
    assert after == before
    assert failures.starts(notes) and host.pid not in {n["session"] for n in failures.starts(notes)}


def test_a_host_of_another_cpu_model_cannot_let_itself_into_a_strict_plan(
    tmp_path, run, notes, plain
):
    steer = {"notes": str(notes), "host": REAL}
    other = dict(steer, host=dict(REAL, reads={"cpu": "another cpu"}))
    job = tmp_path / "shards" / "job"
    insisting = run.host(job, steer=other, arguments=["--mixed-cpus"])
    result = _built(run.build(job, steer=steer, shards={"lease_s": 60.0}))
    # Refused by the plan, or by a worker command that takes no such option.
    assert insisting.wait(timeout=120) in (2, 3), insisting.log.read_text()[-400:]
    started = _started_once(job, notes, result)
    assert insisting.pid not in {note["session"] for note in started}
    assert result["shards"]["mixed_cpus"] is False
    _same(result, plain)


def test_a_plan_that_allows_mixed_cpus_lets_the_host_work_and_says_so(tmp_path, run, notes, plain):
    release = tmp_path / "release"
    steer = {
        "notes": str(notes),
        "hold": dict.fromkeys(NAMES, "before"),
        "release": str(release),
        "host": REAL,
    }
    other = dict(steer, host=dict(REAL, reads={"cpu": "another cpu"}))
    job = tmp_path / "shards" / "job"
    mixed = run.host(job, steer=other)
    # Only the CPU model may differ: a host with another NumPy as well is not let in.
    wrong = dict(REAL, reads={"cpu": "another cpu", "numpy": "0.0.1"})
    refused = run.host(job, steer=dict(steer, host=wrong))
    build = run.coordinate(job, steer=steer, shards={"lease_s": 60.0, "mixed_cpus": True})
    failures.until(lambda: len(failures.held(notes, mixed.pid)) == 2, "the host to hold two")
    release.touch()
    result = _built(run.finish(build))
    assert mixed.wait(timeout=120) == 0
    assert refused.wait(timeout=120) == 3 and "numpy" in refused.log.read_text()
    started = _started_once(job, notes, result)
    assert mixed.pid in {note["session"] for note in started}
    assert refused.pid not in {note["session"] for note in started}
    assert result["shards"]["mixed_cpus"] is True
    assert json.loads((job / "zero-shot-job.json").read_text())["shards"]["mixed_cpus"] is True
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


# --- cancelling ------------------------------------------------------------------------------


def test_cancelling_a_build_ends_every_host_and_library_and_raises_as_on_one_host(
    tmp_path, run, notes
):
    cancel = tmp_path / "cancel"
    steer = {
        "notes": str(notes),
        "hold": dict.fromkeys(NAMES, "before"),
        "release": str(tmp_path / "never"),
    }
    job = tmp_path / "shards" / "job"
    workers = [run.host(job, steer=steer) for _ in range(2)]
    build = run.coordinate(job, steer=steer, cancel=str(cancel), shards={"lease_s": 60.0})
    everyone = [build, *workers]
    failures.until(
        lambda: all(len(failures.held(notes, each.pid)) == 2 for each in everyone),
        "every host to hold two libraries",
    )
    running = failures.starts(notes)
    assert len(running) == 6 and all(failures.alive(note["pid"]) for note in running)
    cancel.touch()
    result = run.finish(build)
    assert build.returncode == failures.CANCELLED, result
    assert [worker.wait(timeout=120) for worker in workers] == [0, 0]  # the job closed
    # Nothing is left: no library, no process of its group, none of a host's session.
    failures.until(
        lambda: not any(failures.alive(note["pid"]) for note in running),
        "the libraries to end",
        30,
    )
    _ended(*everyone)
    assert [failures.members(group=note["group"]) for note in running] == [[]] * 6
    assert failures.starts(notes) == running  # and nothing started after it
    # No library went on for another reason than its pool stopping it.
    assert {note["why"] for note in failures.unheld(notes)} <= {"stopped"}
    assert not (job / "zero-shot-job.json").exists()
    assert json.loads((job / "shards" / "closed").read_text())["reason"] == "cancelled"
    # A build on one host that is cancelled while its libraries run raises the same.
    alone, again = tmp_path / "alone", tmp_path / "cancel-again"
    alone.mkdir()
    single = run.coordinate(
        tmp_path / "single" / "job", steer=dict(steer, notes=str(alone)), cancel=str(again)
    )
    failures.until(lambda: len(failures.held(alone)) == 2, "its libraries to run")
    again.touch()
    raised = run.finish(single)
    assert single.returncode == failures.CANCELLED
    assert result["raised"] == raised["raised"] == ["Cancelled", "the job was cancelled"]


# --- files that fail once --------------------------------------------------------------------


def test_an_outcome_that_could_not_be_written_once_does_not_hang_the_build(
    tmp_path, run, notes, plain
):
    """The first write of an outcome fails on one host, which lives on and renews its
    heartbeat: the library it built must still get that outcome, from that host."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    late = run.host(job, steer=dict(steer, host={"garble": ["outcome", "an error"]}))
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})
    failures.until(lambda: len(failures.held(notes, late.pid)) == 2, "the host to hold two")
    release.touch()
    result = _built(run.finish(build, timeout=120.0))
    assert late.wait(timeout=120) == 0
    (key,) = failures.garbled(notes)
    started = _started_once(job, notes, result)
    assert next(note["session"] for note in started if note["attempt"] == key) == late.pid
    # No library was started again: the attempt whose outcome was late is the published one.
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_a_job_record_whose_write_was_answered_with_an_error_does_not_strand_the_job(
    tmp_path, run, notes, plain
):
    """The job record is written whole and the write is answered with an I/O error, once,
    as a link whose answer was lost is. The build finds its record in the file and ends
    built; or it fails, and the build that resumes the job ends it. Either way the job is
    the one of a build in which nothing failed."""
    steer = {"notes": str(notes)}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    unanswered = dict(steer, host={"lost": "zero-shot-job.json"})
    build = run.coordinate(job, steer=unanswered, shards={"lease_s": LEASE_S})
    result = run.finish(build)
    worker.wait(timeout=120)
    assert failures.lost(notes) == ["zero-shot-job.json"]
    if "raised" in result:
        result = _resume(run, job, steer)
    _started_once(job, notes, result)
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_an_outcome_the_coordinator_could_not_read_once_is_read_again(tmp_path, run, notes, plain):
    """A read that fails says nothing about the attempt: its outcome is a record, written
    whole by its host, and no other outcome can take its place."""
    steer = {"notes": str(notes)}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    settings = {"lease_s": LEASE_S}
    result = _built(run.build(job, steer=dict(steer, host={"unreadable": True}), shards=settings))
    assert worker.wait(timeout=120) == 0
    (key,) = failures.unread(notes)
    _started_once(job, notes, result)
    outcome = json.loads((job / "shards" / "outcome" / key).read_text())
    row = next(row for row in result["shards"]["tasks"] if row["task"] == int(key.split(".")[0]))
    entry = next(e for e in row["attempts"] if e["attempt"] == int(key.split(".")[1]))
    # The job record says of the attempt what its outcome file says.
    assert (outcome["state"], entry["outcome"]) == ("record", "published")
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    _same(result, plain)


@pytest.mark.parametrize(
    "crash",
    [failures.PUBLICATION, "shards/published/"],
    ids=["after-its-first-file", "after-its-journal"],
)
def test_a_coordinator_that_dies_while_it_publishes_a_library_is_resumed(
    tmp_path, run, notes, plain, crash
):
    """It ends after the first file of the first record it accepted entered the job, or
    after it noted that publication in its journal; the build that resumes the job
    publishes the files of that record which are not in the job."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(LAST, "before"), "release": str(release)}
    # Its own host builds nothing: the record it publishes is the worker host's.
    dying = dict(steer, hold=dict.fromkeys(NAMES, "before"), host={"crash": crash})
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    build = run.coordinate(job, steer=dying, shards={"lease_s": LEASE_S})
    assert build.wait(timeout=120) == failures.CRASHED, build.log.read_text()[-400:]
    failures.kill(build)  # with the libraries its own host had started
    lost = {note["library"] for note in failures.starts(notes) if note["session"] == build.pid}
    (first,) = failures.crashed(notes)
    assert (job / first).is_file() and not (job / "zero-shot-job.json").exists()
    # One publication had begun: of the files its journal names, the first is in the job
    # (and is the file after which the coordinator ended), or none is.
    (journal,) = (job / "shards" / "published").glob("[0-9]*")
    there = [name for name in json.loads(journal.read_text())["files"] if (job / name).exists()]
    assert there == ([first] if crash == failures.PUBLICATION else [])
    result = _resume(run, job, steer, before=release.touch)
    worker.wait(timeout=120)
    _started_once(job, notes, result)
    assert failures.ran(notes) == {name: 1 + (name in lost) for name in NAMES}
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_a_coordinator_that_dies_before_its_tasks_are_complete_leaves_nothing_to_build(
    tmp_path, run, notes, plain
):
    """It ends after it wrote six of the twelve tasks: no host takes a task of a batch that
    is not complete, and the build that resumes the job starts every library once."""
    steer = {"notes": str(notes)}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=dict(steer, host={"lookups": "noted"}))
    dying = dict(steer, host={"crash": "shards/tasks/5.json"})
    build = run.coordinate(job, steer=dying, shards={"lease_s": LEASE_S})
    assert build.wait(timeout=120) == failures.CRASHED, build.log.read_text()[-400:]
    failures.kill(build)
    # The worker host has the plan and has looked for the batch, which is not there.
    failures.until((notes / "missed-batches-1.json").exists, "the host to look for its work")
    tasks = (job / "shards" / "tasks").glob("[0-9]*.json")
    assert sorted(path.name for path in tasks) == [f"{number}.json" for number in range(6)]
    assert not list((job / "shards" / "claims").glob("[0-9]*")) and failures.starts(notes) == []
    result = _resume(run, job, steer)
    worker.wait(timeout=120)
    # Nor later: every claim is younger than the batch, by the clock of their filesystem.
    complete = (job / "shards" / "batches" / "1.json").stat().st_mtime_ns
    claims = list((job / "shards" / "claims").glob("[0-9]*"))
    assert len(claims) == len(NAMES)
    assert all(claim.stat().st_mtime_ns >= complete for claim in claims)
    _started_once(job, notes, result)
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


@pytest.mark.parametrize(
    "last, asked",
    [("shards/tasks/5.json", {"types": ["a"]}), ("shards/plan.json", {"options": {"seed": 7}})],
    ids=["other-types-after-six-tasks", "other-options-after-the-plan"],
)
def test_a_resume_with_another_request_is_refused_before_the_first_batch_too(
    tmp_path, run, notes, last, asked
):
    """The coordinator ended after the plan and six of its twelve tasks, or after the plan
    alone, before any batch was complete: what it stored of its request decides."""
    steer = {"notes": str(notes)}
    job = tmp_path / "shards" / "job"
    dying = dict(steer, host={"crash": last})
    build = run.coordinate(job, steer=dying, shards={"lease_s": LEASE_S})
    assert build.wait(timeout=120) == failures.CRASHED, build.log.read_text()[-400:]
    failures.kill(build)
    assert failures.crashed(notes) == [last]
    before = failures.snapshot(job)
    resumed = {"lease_s": LEASE_S, "resume": True}
    second = run.coordinate(job, steer=steer, shards=resumed, **asked)
    result = run.finish(second)
    assert second.returncode == failures.REFUSED, result.get("verdict") or result
    assert "another build" in result["raised"][1]
    assert failures.starts(notes) == []
    _unchanged(job, before)


def test_an_outcome_that_can_never_be_written_is_given_up(tmp_path, run, notes, plain):
    """Every write of one outcome fails on a host that lives on: the library it built is
    given up after the lease and built again; nothing waits for that outcome for ever."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    mute = run.host(job, steer=dict(steer, host={"garble": ["outcome", "errors"]}))
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})
    failures.until(lambda: len(failures.held(notes, mute.pid)) == 2, "the host to hold two")
    release.touch()
    result = _built(run.finish(build, timeout=120.0))
    assert mute.wait(timeout=120) == 0
    (key,) = failures.garbled(notes)
    given_up = _outcome(job, key)
    # By the coordinator, of a host that went on renewing its heartbeat.
    assert (given_up["state"], given_up["by"]) == ("dead", "coordinator")
    assert "quiet" not in given_up
    started = _started_once(job, notes, result)
    name = next(note["library"] for note in started if note["attempt"] == key)
    assert failures.ran(notes) == {each: 1 + (each == name) for each in NAMES}
    attempts = _attempts(result)
    assert _outcomes(attempts.pop(name)) == ["dead", "published"]
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_an_offer_no_coordinator_wrote_keeps_no_library_from_being_built(
    tmp_path, run, notes, plain
):
    """A file in ``offers`` that is no offer, named as a later attempt of the last task."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})
    failures.until(
        lambda: all(len(failures.held(notes, each.pid)) == 2 for each in (build, worker)),
        "both hosts to hold two libraries",
    )
    planted = job / "shards" / "offers" / "11.9"  # the last task has no attempt yet
    planted.write_text("no offer\n")
    planted.chmod(0o600)
    release.touch()
    result = _built(run.finish(build, timeout=120.0))
    assert worker.wait(timeout=120) == 0
    _started_once(job, notes, result)
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_a_link_an_attempt_kept_to_its_file_cannot_change_the_published_library(
    tmp_path, run, notes, plain
):
    """A library process keeps a second link to the logic file it staged, beside its tree.
    Whether or not its attempt stands, the file in the job is another file: what a process
    that outlived its attempt writes through the link changes nothing that was published."""
    steer = {"notes": str(notes), "cheat_first": {"a NT": "a kept link"}}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    result = _built(run.build(job, steer=steer, shards={"lease_s": 60.0}))
    assert worker.wait(timeout=120) == 0
    (cheat,) = failures.cheats(notes)
    kept = job / "shards" / "work" / cheat["attempt"] / "kept.yaml"
    published = job / "a" / f"{harness.ARCH}_Stub_a_NT.yaml"
    assert kept.is_file() and published.is_file()
    assert not os.path.samefile(kept, published)
    kept.chmod(0o644)
    with open(kept, "a", encoding="utf-8") as file:
        file.write(f"# {failures.PLANTED}\n")
    assert failures.tainted(job) == []
    assert freeze.verify(job)["status"] == "verified"
    _started_once(job, notes, result)
    _same(result, plain)


def test_a_coordinator_killed_after_it_withdrew_the_libraries_is_resumed_to_the_same_job(
    tmp_path, monkeypatch, run, notes
):
    """A library dies in every attempt, so the build withdraws every library for the audit
    that is missing; it is killed before it writes the job record. The build that resumes
    it starts nothing and ends with the job a build on one host makes of that failure."""
    harness.steer(monkeypatch, failures={"a TN": "die"})
    single = failures.comparable(_built(run.build(tmp_path / "single" / "job")))
    steer = {"notes": str(notes)}
    held = dict(steer, host={"pause": ["zero-shot-job.json", str(tmp_path / "never")]})
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    first = run.coordinate(job, steer=held, shards={"lease_s": LEASE_S})
    failures.until(lambda: failures.paused(notes), "the build to come to its job record")
    assert any((job / "withdrawn-audit").iterdir())
    failures.kill(first)
    assert worker.wait(timeout=120) == 0  # the job had closed for it
    before = failures.ran(notes)
    result = _resume(run, job, steer)
    assert failures.ran(notes) == before  # every library had its outcome
    _same(result, single)


def test_a_resume_does_not_hide_what_the_guard_of_the_stopped_coordinator_recorded(
    tmp_path, run, notes, plain
):
    """The guard of a coordinator's session records a violation; its own host then ends two
    more libraries, and the coordinator is killed. The build that resumes the job has a
    clean session of its own. If those two libraries are in its job as that host built
    them, the verdict says why it is not library-free; else they were built again, or the
    job failed closed."""
    release, now = tmp_path / "release", tmp_path / "violate"
    steer = {"notes": str(notes), "hold": dict.fromkeys(LAST, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    violating = dict(steer, host={"violate": str(now)})
    first = run.coordinate(job, steer=violating, shards={"lease_s": LEASE_S})
    failures.until(
        lambda: len(failures.held(notes, first.pid)) == 2
        and all(_record(job, name).is_file() for name in set(NAMES) - set(LAST)),
        "the coordinator's own host to hold two libraries after it built eight",
    )
    now.touch()
    failures.until((notes / "violated-host").exists, "the guard of the session to record it")
    late = {note["library"]: note for note in failures.held(notes, first.pid)}
    for name in late:  # they go on under a session whose guard has recorded a violation
        (tmp_path / f"release-{name.replace(' ', '-')}").touch()
    offers = job / "shards" / "offers"

    def settled(name):  # published by its coordinator, or refused by it and offered again
        task = late[name]["attempt"].split(".")[0]
        return _record(job, name).is_file() or (offers / f"{task}.2").exists()

    failures.until(
        lambda: first.poll() is not None or all(settled(name) for name in late),
        "the coordinator to settle the two libraries",
    )
    failures.kill(first)
    result = _resume(run, job, steer, before=release.touch)
    if result["verdict"]["status"] != "failed":
        _started_once(job, notes, result)
        again = all(
            json.loads(_record(job, name).read_text())["library_free_audit"]["pid"] != note["pid"]
            for name, note in late.items()
        )
        known = _parted(plain)[1][0]["reasons"]
        more = [reason for reason in result["verdict"]["reasons"] if reason not in known]
        assert again or any("library-free" in reason for reason in more), more
        assert freeze.verify(job)["status"] == "verified"


def test_a_resume_does_not_hide_what_the_guard_of_a_cancelled_coordinator_recorded(
    tmp_path, run, notes, plain
):
    """The own host of a coordinator builds eight libraries while the guard of its session
    has recorded nothing. Then that guard records a violation and the build is cancelled:
    its host says how it ended, with an audit that is not clean. The build that resumes
    the job has a clean session of its own. If libraries are in its job as that host built
    them, the verdict says why the job is not library-free; else they were built again, or
    the job failed closed."""
    release, now, cancel = tmp_path / "release", tmp_path / "violate", tmp_path / "cancel"
    steer = {"notes": str(notes), "hold": dict.fromkeys(LAST, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    violating = dict(steer, host={"violate": str(now)})
    first = run.coordinate(job, steer=violating, cancel=str(cancel), shards={"lease_s": LEASE_S})
    built = set(NAMES) - set(LAST)
    failures.until(
        lambda: len(failures.held(notes, first.pid)) == 2
        and all(_record(job, name).is_file() for name in built),
        "the coordinator's own host to hold two libraries after it built eight",
    )
    now.touch()
    failures.until((notes / "violated-host").exists, "the guard of the session to record it")
    cancel.touch()
    cancelled = run.finish(first)
    assert first.returncode == failures.CANCELLED, cancelled
    # Its own host said how it ended, and what the guard of its session had recorded.
    token = _hosts(job)[first.pid]
    said = json.loads((job / "shards" / "hosts" / f"{token}.json").read_text())
    assert said["state"] != "working" and said["audit"]["violations"] >= 1, said
    # The eight it built; the two it held went on when their pool stopped them.
    by = {note["library"]: note["pid"] for note in failures.ended(notes)}
    assert built <= set(by)
    result = _resume(run, job, {"notes": str(notes)})
    if result["verdict"]["status"] != "failed":
        _started_once(job, notes, result)
        kept = [
            name
            for name in sorted(built)
            if json.loads(_record(job, name).read_text())["library_free_audit"]["pid"] == by[name]
        ]
        known = _parted(plain)[1][0]["reasons"]
        more = [reason for reason in result["verdict"]["reasons"] if reason not in known]
        named = [reason for reason in more if "library-free" in reason and token in reason]
        assert not kept or named, (kept, more)
        # The same verdict in the result, in the job record and in the freeze.
        verdicts = _parted(failures.comparable(result))[1]
        assert verdicts == [verdicts[0]] * 3
        assert freeze.verify(job)["status"] == "verified"


def test_two_resumes_started_at_once_are_one_build(tmp_path, run, notes, plain):
    """Both are held where they write the file that makes the job theirs, each having
    found the stopped coordinator quiet, and go on together."""
    job, steer, release, _, _ = _interrupted(tmp_path, run, notes, False)
    lost = {note["library"] for note in failures.held(notes)}  # with the hosts that held them
    go = tmp_path / "go"
    both = dict(steer, host={"pause": ["shards/owner.1", str(go)]})
    resumed = {"lease_s": LEASE_S, "resume": True}
    builds = [run.coordinate(job, steer=both, shards=resumed) for _ in range(2)]
    failures.until(
        lambda: len(failures.paused(notes)) == 2, "both resumes to come to the file they take"
    )
    release.touch()
    go.touch()
    results = [run.finish(build) for build in builds]
    raised = [result["raised"] for result in results if "raised" in result]
    assert sorted(build.returncode for build in builds) == [
        failures.BUILT,
        failures.REFUSED,
    ], raised
    result = next(result for result in results if "raised" not in result)
    _started_once(job, notes, result)
    assert len(lost) == 4
    assert failures.ran(notes) == {name: 1 + (name in lost) for name in NAMES}
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_a_publication_that_takes_longer_than_the_lease_costs_no_healthy_attempt(
    tmp_path, run, notes, plain
):
    """One host runs every library and holds them all. The coordinator finds outcomes only
    when it checks leases (its listing of them is empty). After it published one library,
    and so has read every claim, it is held in the middle of publishing another for two
    leases, as over a slow link. The host renewed its heartbeat all along: none of its
    other attempts may be given up."""
    release, named, go = tmp_path / "release", tmp_path / "named", tmp_path / "go"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    small = {"KINTSUGI_WORKER_MEMORY_MB": "64"}  # twelve slots, whatever memory the node has
    worker = run.host(job, cpus=len(NAMES), steer=steer, environment=small)
    stalls = {"stale": {"outcome": "always"}, "stall": [str(named), str(go)]}
    build = run.coordinate(
        job, steer=dict(steer, host=stalls), others=True, shards={"lease_s": LEASE_S}
    )
    failures.until(
        lambda: len(failures.held(notes, worker.pid)) == len(NAMES), "the host to hold them all"
    )
    # By their task numbers: the host has tasks before the slow one and after it.
    order = sorted(failures.held(notes), key=lambda note: int(note["attempt"].split(".")[0]))
    first, slow, last = (order[at]["library"] for at in (-2, 2, -1))

    def let_go(name):
        (tmp_path / f"release-{name.replace(' ', '-')}").touch()

    def beat():
        heartbeat = job / "shards" / "hosts" / f"{_hosts(job)[worker.pid]}.json"
        return json.loads(heartbeat.read_text())["beat"]

    def again():
        return any(count > 1 for count in failures.ran(notes).values())

    let_go(first)
    failures.until(_record(job, first).is_file, "a first library to be published")
    named.write_text(_record(job, slow).relative_to(job).as_posix())
    let_go(slow)
    failures.until(lambda: failures.stalled(notes), "the coordinator to publish that library")
    since = beat()
    failures.until(lambda: beat() >= since + 8, "two leases of the host's heartbeats to pass")
    go.touch()
    # The coordinator publishes the last library only after it looked at the leases again.
    let_go(last)
    failures.until(
        lambda: _record(job, last).is_file() or again(), "the last library to be published"
    )
    release.touch()
    result = _built(run.finish(build))
    assert worker.wait(timeout=120) == 0
    _started_once(job, notes, result)
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


# --- one coordinator -------------------------------------------------------------------------


def test_a_job_is_not_resumed_while_its_coordinator_lives(tmp_path, run, notes, plain):
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})
    failures.until(lambda: len(failures.held(notes, build.pid)) == 2, "the build to hold two")
    second = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S, "resume": True})
    refused = run.finish(second, timeout=60.0)
    assert second.returncode == failures.REFUSED, refused
    assert second.pid not in {note["session"] for note in failures.starts(notes)}
    release.touch()
    result = _built(run.finish(build))
    _started_once(job, notes, result)
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_a_job_is_not_resumed_while_its_coordinator_is_about_to_write_the_job_record(
    tmp_path, run, notes, plain
):
    """Synthesis is over, every host has left, and the coordinator is held just before it
    writes the job record: it is alive, and a resume must be refused."""
    go = tmp_path / "go"
    steer = {"notes": str(notes)}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    held = dict(steer, host={"pause": ["zero-shot-job.json", str(go)]})
    build = run.coordinate(job, steer=held, shards={"lease_s": LEASE_S})
    failures.until(lambda: failures.paused(notes), "the build to come to its job record")
    assert worker.wait(timeout=120) == 0  # the job closed for it
    assert not (job / "zero-shot-job.json").exists()
    second = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S, "resume": True})
    refused = run.finish(second, timeout=60.0)
    assert second.returncode == failures.REFUSED, refused
    assert "coordinator" in refused["raised"][1]
    assert second.pid not in {note["session"] for note in failures.starts(notes)}
    go.touch()
    result = _built(run.finish(build))
    _started_once(job, notes, result)
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


@pytest.mark.parametrize(
    "ended", [True, False], ids=["the-resume-ended", "the-resume-at-its-job-record"]
)
def test_a_coordinator_that_slept_through_its_lease_at_its_job_record_leaves_one_build(
    tmp_path, run, notes, plain, ended
):
    """Synthesis is over and the coordinator, about to write the job record, is stopped as
    a suspended job is, for longer than its lease. A resume may take the job over (it then
    ends, or without ``ended`` is held where it writes its own job record) or be refused
    all along. Then the first coordinator wakes and can still make its one write. The job
    is never a mixed one that looks sealed: if its freeze verifies, one of the two builds
    ended built, the job is that build's and is the job of a build that was not disturbed,
    and a build that had ended was not changed by the one that woke. Only where both
    were about to write may nothing be sealed, and then the two did not both end built."""
    go, late = tmp_path / "go", tmp_path / "late"
    steer = {"notes": str(notes)}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    held = dict(steer, host={"pause": ["zero-shot-job.json", str(go)]})
    first = run.coordinate(job, steer=held, shards={"lease_s": LEASE_S})
    failures.until(
        lambda: first.pid in failures.paused(notes), "the build to come to its job record"
    )
    assert worker.wait(timeout=120) == 0  # the job closed for it
    os.kill(first.pid, signal.SIGSTOP)
    failures.until(lambda: failures.stopped(first.pid), "the coordinator to stop")
    go.touch()  # once it wakes it goes on to write its job record
    waits = steer if ended else dict(steer, host={"pause": ["zero-shot-job.json", str(late)]})

    def resumed():
        """The resume and what it returned, None while it is held at its job record. It
        is started again while it is refused for a coordinator at work, five leases long."""
        deadline = time.monotonic() + 5 * LEASE_S
        while True:
            build = run.coordinate(job, steer=waits, shards={"lease_s": LEASE_S, "resume": True})
            failures.until(
                lambda: build.poll() is not None or build.pid in failures.paused(notes),
                "the resume to end or to come to its job record",
            )
            if build.poll() is None:
                return build, None
            found = run.finish(build)
            if not _busy(build, found, job) or time.monotonic() > deadline:
                return build, found
            time.sleep(0.5)

    second, other = resumed()
    contended = other is None  # the resume has the job and is about to write its record
    before = failures.snapshot(job) if other is not None and "raised" not in other else None
    os.kill(first.pid, signal.SIGCONT)
    woken = run.finish(first)
    if contended:
        late.touch()
        other = run.finish(second)
    # A build that does not end built says so as the layer does, not with another error.
    for build, found in ((first, woken), (second, other)):
        assert build.returncode in (failures.BUILT, failures.REFUSED), found.get("raised")
    built = [found for found in (woken, other) if "raised" not in found]
    sealed = freeze.verify(job)["status"] == "verified"
    if contended and not sealed:
        # Both wrote, which files alone cannot exclude: then the job has no seal.
        assert len(built) < 2
        return
    # Else the job is sealed, and is one build's: the first one's if no resume took it.
    assert sealed and len(built) == 1, (woken.get("raised"), other.get("raised"))
    (result,) = built
    if before is not None:  # the resume had ended: nothing of its job is written again
        assert result is other
        after = failures.snapshot(job)
        assert {
            name: (before.get(name), after.get(name))
            for name in before.keys() | after.keys()
            if before.get(name) != after.get(name) and name.split("/")[0] != "shards"
        } == {}
    elif not contended:  # the resume was refused all along
        assert result is woken
    # The record in the job is the one that build wrote.
    record = json.loads((job / "zero-shot-job.json").read_text())
    assert (record["shards"], record["elapsed_s"]) == (result["shards"], result["elapsed_s"])
    _started_once(job, notes, result)
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    _same(result, plain)


def _listed(job):
    """``{name: (size, time of the last write)}`` of the files of a job. A name that begins
    with a dot is left out: a file a process makes and removes at once to ask a directory
    anew."""
    return {
        path.relative_to(job).as_posix(): (path.stat().st_size, path.stat().st_mtime_ns)
        for path in sorted(job.rglob("*"))
        if path.is_file() and not path.name.startswith(".")
    }


@pytest.mark.parametrize("first", ["alive", "ended", "killed"])
def test_a_second_coordinator_on_a_job_that_holds_a_plan_changes_no_file(
    tmp_path, run, notes, plain, first
):
    """A job directory that holds a plan has its coordinator: one at work, one that ended
    with the job built, or one that was killed. A second coordinator started there is
    refused before it changes a file: each has the size and the time it had."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    if first == "alive":
        # An hour's lease: nothing is renewed while the test looks, and every library is held.
        build = run.coordinate(job, steer=steer, shards={"lease_s": 3600.0})
        failures.until(lambda: len(failures.held(notes, build.pid)) == 2, "the build to hold two")
    elif first == "ended":
        release.touch()
        _built(run.build(job, steer=steer, shards={"lease_s": LEASE_S}))
    else:
        job, steer, release, _, _ = _interrupted(tmp_path, run, notes, False)
    assert (job / "shards" / "plan.json").is_file()
    before, started = _listed(job), failures.starts(notes)
    second = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})
    refused = run.finish(second, timeout=60.0)
    assert second.returncode == failures.REFUSED, refused
    assert failures.starts(notes) == started
    assert _listed(job) == before
    if first == "alive":  # and the build that has the job goes on to the job of one host
        release.touch()
        result = _built(run.finish(build))
        _started_once(job, notes, result)
        assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
        _same(result, plain)
    if first != "killed":
        assert freeze.verify(job)["status"] == "verified"


def test_two_builds_started_at_once_in_one_directory_are_one_build(tmp_path, run, notes, plain):
    """Both are held where they write the file that makes the directory theirs, each having
    found it free, and go on together."""
    go = tmp_path / "go"
    steer = {"notes": str(notes), "host": {"pause": ["shards/owner", str(go)]}}
    job = tmp_path / "shards" / "job"
    builds = [run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S}) for _ in range(2)]
    failures.until(
        lambda: len(failures.paused(notes)) == 2, "both builds to come to the file they take"
    )
    go.touch()
    results = [run.finish(build) for build in builds]
    raised = [result["raised"] for result in results if "raised" in result]
    assert sorted(build.returncode for build in builds) == [
        failures.BUILT,
        failures.REFUSED,
    ], raised
    result = next(result for result in results if "raised" not in result)
    _started_once(job, notes, result)
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


def test_a_host_whose_coordinator_died_finishes_what_it_runs_and_ends(tmp_path, run, notes, plain):
    job, steer, release, worker, dead = _interrupted(tmp_path, run, notes, True, built=False)
    kept = {note["library"] for note in failures.held(notes, worker.pid)}
    lost = {note["library"] for note in failures.held(notes, dead.pid)}
    release.touch()
    # No coordinator comes back: the host ends by itself once its libraries have ended.
    failures.until(lambda: worker.poll() is not None, "the host to end by itself", 10 * LEASE_S)
    # What it finished is there for the build that resumes the job.
    result = _resume(run, job, steer)
    _started_once(job, notes, result)
    assert len(kept) == len(lost) == 2
    assert failures.ran(notes) == {name: 1 + (name in lost) for name in NAMES}
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"


# --- what a build on one host takes ----------------------------------------------------------


def test_a_sharded_build_takes_the_deny_roots_a_build_on_one_host_takes(tmp_path, run, notes):
    """``build_all(deny=...)`` gets paths, as it may on one host."""
    denied, release = tmp_path / "denied", tmp_path / "release"
    denied.mkdir()
    single = _built(run.build(tmp_path / "single" / "job", deny=[str(denied)]))
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    settings = {"lease_s": 60.0}
    build = run.coordinate(job, steer=steer, deny=[str(denied)], shards=settings)
    failures.until(lambda: len(failures.held(notes, worker.pid)) == 2, "the host to hold two")
    release.touch()
    result = _built(run.finish(build))
    assert worker.wait(timeout=120) == 0
    _started_once(job, notes, result)
    # The roots reached every library, those of the worker host too.
    audits = sorted((job / "audit").glob("*.json"))
    assert len(audits) == len(NAMES)
    assert all(str(denied) in json.loads(path.read_text())["denied_roots"] for path in audits)
    _same(result, failures.comparable(single))
    assert freeze.verify(job)["status"] == "verified"


# --- helpers ---------------------------------------------------------------------------------


def _without_helpers(result):
    """``failures.comparable`` of a job without what says how many helpers each library ran
    (``without_helpers``), the helpers' audit files among its files included; and the rows."""
    found, rows = without_helpers(failures.comparable(result))
    found["files"] = [name for name in found["files"] if ".helper-" not in name]
    return found, rows


@pytest.mark.parametrize("dies", [False, True], ids=["nothing-dies", "a-library-dies"])
def test_a_host_lends_its_spare_slots_and_the_job_is_the_one_built_without_helpers(
    tmp_path, monkeypatch, run, notes, dies
):
    """The plan says ``spare``: a worker host lends the slots it has no library for to its
    running libraries, as helpers. The job is the one built on one host without helpers but
    for the rows that say how many helpers each library had. ``dies``: one of the host's
    libraries dies after its helpers started: none of them is left, and it is built again."""
    labels = ["b"]  # four libraries
    single = _built(run.build(tmp_path / "single" / "job", labels=labels))
    reference, none = _without_helpers(single)
    assert none == {}
    release, meet = tmp_path / "release", tmp_path / "meet"
    meet.mkdir()
    # A library goes on once eight processes are alive: every slot of the worker host is
    # taken, by its libraries and by the helpers it lent them.
    monkeypatch.setenv(wiring.STUB, json.dumps({"meet": [str(meet), 8]}))
    steer = {"notes": str(notes), "die_one": dies}
    # The coordinator's own host holds what it takes: the other libraries are the worker's.
    held = dict(steer, hold=dict.fromkeys(LAST, "before"), release=str(release))
    job = tmp_path / "shards" / "job"
    worker = run.host(job, cpus=8, steer=steer)
    settings = {"labels": labels, "helpers": "spare", "shards": {"lease_s": 60.0}}
    build = run.coordinate(job, steer=held, **settings)
    died = None
    if dies:
        failures.until(lambda: failures.dying(notes), "a library of the worker host to die")
        (died,) = failures.dying(notes)
        assert died["session"] == worker.pid
        again = job / "shards" / "offers" / f"{died['attempt'].split('.')[0]}.2"
        failures.until(again.exists, "its task to be offered again")
    else:
        failures.until(lambda: len(os.listdir(meet)) >= 8, "the host's eight slots to be taken")
    release.touch()
    result = _built(run.finish(build))
    assert worker.wait(timeout=120) == 0
    assert json.loads((job / "shards" / "plan.json").read_text())["helpers"] == "spare"
    started = _started_once(job, notes, result, LAST)
    dead = died["library"] if dies else None
    assert failures.ran(notes) == {name: 1 + (name == dead) for name in LAST}
    assert {name: _outcomes(entries) for name, entries in _attempts(result).items()} == {
        name: ["dead", "published"] if name == dead else ["published"] for name in LAST
    }
    noted = {int(name) for name in os.listdir(meet)}  # every library and every helper
    assert {note["pid"] for note in started} <= noted and len(noted) >= 8
    if dies:  # the library that died had helpers of its own when it did
        assert failures.offsprings(notes, died["pid"]) & noted
    # Nothing is left of any library or helper, a dead library's among them.
    _ended(worker, build)
    assert not [pid for pid in noted if failures.alive(pid)]
    # The job is the one built without helpers, but for the rows about the helpers; the
    # libraries of the worker host's first wave each had one or more.
    found, rows = _without_helpers(result)
    assert found == reference
    assert rows and all(failed is None for _, _, failed in rows.values())
    lent = {name for name, (expected, listed, _) in rows.items() if expected == len(listed) >= 1}
    first = {
        f"b/record_{note['library'].split()[1]}.json"
        for note in started
        if note["session"] == worker.pid and note["attempt"][-2:] == ".1" and note != died
    }
    assert first and first <= lent
    assert freeze.verify(job)["status"] == "verified"
