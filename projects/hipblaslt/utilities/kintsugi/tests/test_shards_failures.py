# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What a sharded zero-shot build does when its processes, its hosts and its files fail.

Every host is a real process of the worker command with a small CPU budget of its own, and
every sharded build a process of its own, so that a test can kill either and bounds its wait
for both. The libraries are the stub's; each library process notes its start
(``shard_failure_cases``), and the tests count those notes, not the rows a build published.
"""

import json
import signal

import pytest
from kintsugi.advisor.zeroshot import freeze

from . import parallel_harness as harness
from . import shard_failure_cases as failures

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


@pytest.fixture
def run(tmp_path):
    processes = Processes(tmp_path)
    yield processes
    for process in processes.started:
        failures.kill(process)


@pytest.fixture
def notes(tmp_path):
    """The directory the library processes of the test note their starts in."""
    directory = tmp_path / "notes"
    directory.mkdir()
    return directory


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    """``failures.comparable`` of the job one host builds of NAMES when nothing fails."""
    with pytest.MonkeyPatch.context() as patch:
        failures.install(patch)
        return failures.comparable(harness.build(tmp_path_factory.mktemp("single") / "job", 12))


def _built(result):
    assert "raised" not in result, result["raised"]
    return result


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


def _record(job, name):
    """The record file of a library in a job, or in the stage tree of an attempt."""
    label, layout = name.split()
    return job / label / f"record_{layout}.json"


def _started_once(job, notes, result):
    """The notes of the library processes that started, after checking them against the job
    record: no attempt started twice, on any host; each published attempt started once, in
    the session of the host the record names; the record in the job is that process's."""
    started = failures.starts(notes)
    keys = [note["attempt"] for note in started]
    assert all(keys) and len(set(keys)) == len(keys), sorted(keys)
    by_key = {note["attempt"]: note for note in started}
    tokens = _hosts(job)
    for task in _built(result)["shards"]["tasks"]:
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


@pytest.mark.parametrize("stale", [[], ["claims"]], ids=["listed", "stale-listings"])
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
    result = run.finish(build)
    assert [worker.wait(timeout=120) for worker in workers] == [0] * 4
    # Counted from the starts: one library process per library, whoever won its claim.
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    started = _started_once(job, notes, result)
    assert len({note["session"] for note in started}) == 5
    assert all(_outcomes(entries) == ["published"] for entries in _attempts(result).values())
    assert failures.comparable(result) == plain
    assert freeze.verify(job)["status"] == "verified"


# --- a library process that dies -------------------------------------------------------------


def test_a_library_process_that_dies_once_is_started_again_and_nothing_else_is(
    tmp_path, run, notes, plain
):
    steer = {"notes": str(notes), "die_first": ["a TN"]}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    # No lease runs out while this test waits: only the host of the dead process can have
    # said that it died, and a build that waited for a lease would not end in time.
    result = _built(run.build(job, steer=steer, shards={"lease_s": 3600.0}))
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
    # The job is the one of a build in which nothing died.
    assert failures.comparable(result) == plain
    assert freeze.verify(job)["status"] == "verified"


# --- a host that dies ------------------------------------------------------------------------


def test_what_a_dead_host_was_building_is_built_again_by_another(tmp_path, run, notes, plain):
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    # Its libraries write every file and then never end; the other hosts wait for that.
    never = dict(steer, hold=dict.fromkeys(NAMES, "after"), release=str(tmp_path / "never"))
    doomed = run.host(job, steer=never)
    other = run.host(job, steer=steer)
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})
    failures.until(
        lambda: len(failures.held(notes, doomed.pid)) == 2, "the host to hold two libraries"
    )
    lost = failures.held(notes, doomed.pid)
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
        built = json.loads(_record(job, note["library"]).read_text())
        assert left["library_free_audit"]["pid"] == note["pid"]
        assert built["library_free_audit"]["pid"] != note["pid"]
        assert {kernel["solution_uid"] for kernel in left.get("kernels", [])}.isdisjoint(
            kernel["solution_uid"] for kernel in built.get("kernels", [])
        )
        assert not published & {p.stat().st_ino for p in tree.rglob("*") if p.is_file()}
    assert failures.comparable(result) == plain
    assert freeze.verify(job)["status"] == "verified"


# --- a coordinator that dies -----------------------------------------------------------------


def _interrupted(tmp_path, run, notes, with_worker):
    """A build whose coordinator was killed during synthesis: eight libraries are published
    in the job, and the last four were held, two by the coordinator's own host (they died
    with it) and two by a worker host, which lives on if ``with_worker``.
    ``(job, steer, release, worker, coordinator)``: touching ``release`` ends the hold."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": dict.fromkeys(LAST, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    worker = run.host(job, steer=steer)
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S})
    first = [name for name in NAMES if name not in LAST]
    failures.until(
        lambda: all(_record(job, name).is_file() for name in first)
        and len(failures.held(notes)) == 4,
        "eight libraries to be published and four to be held",
    )
    failures.kill(build)
    if not with_worker:
        failures.kill(worker)
    assert not (job / "zero-shot-job.json").exists() and not (job / "shards" / "closed").exists()
    return job, steer, release, worker, build


def test_a_killed_coordinator_resumes_and_starts_no_finished_library_again(
    tmp_path, run, notes, plain
):
    job, steer, release, worker, dead = _interrupted(tmp_path, run, notes, with_worker=True)
    lost = {note["library"] for note in failures.held(notes, dead.pid)}
    assert len(lost) == 2 and failures.ran(notes) == dict.fromkeys(NAMES, 1)
    build = run.coordinate(job, steer=steer, shards={"lease_s": LEASE_S, "resume": True})
    release.touch()
    result = _built(run.finish(build))
    worker.wait(timeout=120)
    _started_once(job, notes, result)
    # Published before the stop, or still running on the live host: not started again. What
    # the dead coordinator's own host was building ran out with the lease.
    assert failures.ran(notes) == {name: 1 + (name in lost) for name in NAMES}
    attempts = _attempts(result)
    for name in lost:
        assert _outcomes(attempts.pop(name)) == ["dead", "published"], name
    assert all(_outcomes(entries) == ["published"] for entries in attempts.values())
    assert failures.comparable(result) == plain
    assert freeze.verify(job)["status"] == "verified"


REQUESTS = {
    "other-types": {"types": ["a"]},
    "other-options": {"options": {"seed": 7}},
    "other-libraries": {"labels": ["a", "b"]},
    "other-attempts": {"shards": {"attempts": 3}},
    "a-job-record": {},
    "a-finished-job": {},
}


@pytest.mark.parametrize("what", list(REQUESTS))
def test_a_resume_that_must_be_refused_changes_no_file(tmp_path, run, notes, what):
    """Another request (its types, its options, the libraries discovery finds, the attempts
    of the plan), a job that has a record, and a finished job."""
    if what == "a-finished-job":
        job, steer = tmp_path / "shards" / "job", {"notes": str(notes)}
        _built(run.build(job, steer=steer, shards={"lease_s": LEASE_S}))
    else:
        job, steer, release, _, _ = _interrupted(tmp_path, run, notes, with_worker=False)
        release.touch()  # a build that went on would hold nothing: it would end
    if what == "a-job-record":  # of a build that got past synthesis before it stopped
        (job / "zero-shot-job.json").write_text("{}\n")
    before, started = failures.snapshot(job), failures.starts(notes)
    settings = dict(REQUESTS[what])
    settings["shards"] = dict({"lease_s": LEASE_S, "resume": True}, **settings.get("shards", {}))
    build = run.coordinate(job, steer=steer, **settings)
    result = run.finish(build)
    assert build.returncode == failures.REFUSED, result.get("verdict") or result
    assert failures.starts(notes) == started
    after = failures.snapshot(job)
    assert {
        name: (before.get(name), after.get(name))
        for name in before.keys() | after.keys()
        if before.get(name) != after.get(name)
    } == {}


# --- a build on one host ---------------------------------------------------------------------


def test_a_job_built_on_one_host_has_no_shards_and_its_freeze_admits_no_file_there(
    tmp_path, monkeypatch
):
    failures.install(monkeypatch)
    job = tmp_path / "job"
    result = harness.build(job, 4)
    assert "shards" not in result
    assert "shards" not in json.loads((job / "zero-shot-job.json").read_text())
    assert not (job / "shards").exists() and freeze.verify(job)["status"] == "verified"
    # A directory named as the transport of a sharded build hides no logic file here.
    (job / "shards").mkdir()
    (job / "shards" / "extra.yaml").write_text("Solutions: []\n")
    check = freeze.verify(job)
    assert check["status"] == "mismatch" and "shards/extra.yaml" in check["detail"]


def test_a_build_on_one_host_does_not_freeze_a_job_with_a_logic_file_under_shards(
    tmp_path, monkeypatch
):
    failures.install(monkeypatch)
    job = tmp_path / "job"
    (job / "shards").mkdir(parents=True)
    (job / "shards" / "planted.yaml").write_text("Solutions: []\n")
    result = harness.build(job, 4)
    assert "shards" not in result
    assert result["freeze"]["status"] == "refused"
    assert "shards/planted.yaml" in result["freeze"]["reason"]
    assert result["verdict"]["status"] == "failed"
