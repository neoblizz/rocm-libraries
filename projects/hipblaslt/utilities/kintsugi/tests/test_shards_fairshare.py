# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""How the hosts of a sharded zero-shot build share its libraries.

Each host takes of a batch its share of the libraries, by the slots of the hosts that are
there, and beyond it only what no host took for the grace. Whatever the hosts take, the job
is the one a build on one host makes. The hosts and the builds are real processes
(``shard_failure_cases``); every library is held until the test has seen who took what.
"""

import collections
import contextlib
import json
import os
import re
import signal

import pytest
from kintsugi.advisor.zeroshot import freeze

from . import shard_failure_cases as failures
from .test_shards_failures import NAMES, Processes, _built, _end, _same, _started_once

LEASE_S = 60.0  # its grace is 15 s: no host goes beyond its share while a test looks
SMALL = {"KINTSUGI_WORKER_MEMORY_MB": "64"}  # as many slots as asked for, whatever the memory


@pytest.fixture
def run(tmp_path):
    processes = Processes(tmp_path)
    yield processes
    _end(processes)


@pytest.fixture
def notes(tmp_path):
    directory = tmp_path / "notes"
    directory.mkdir()
    return directory


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    """``failures.comparable`` of the job one host builds of NAMES."""
    directory = tmp_path_factory.mktemp("single")
    processes = Processes(directory)
    try:
        return failures.comparable(_built(processes.build(directory / "job")))
    finally:
        _end(processes)


def _waiting(job):
    """The slots of the hosts that have a place in the roster of ``job`` and said, beside
    it, that they wait for the plan."""
    found = []
    for path in (job / "shards" / "roster").glob("[0-9]*.beat"):
        with contextlib.suppress(OSError, ValueError):
            if json.loads(path.read_text()).get("state") == "waiting":
                found.append(json.loads(path.with_suffix("").read_text())["slots"])
    return sorted(found)


def _claims(job):
    """The attempts of ``job`` that a host has claimed."""
    names = os.listdir(job / "shards" / "claims")
    return sorted(name for name in names if re.fullmatch(r"\d+\.\d+", name))


def _took(notes):
    """``{host, by the pid that leads its session: libraries it holds}``."""
    return dict(collections.Counter(note["session"] for note in failures.held(notes)))


def _begun(tmp_path, run, notes, slots, **settings):
    """A build that is held before it publishes its plan until a worker host for each
    entry of ``slots``, with that many slots, said that it waits for it. Every library
    will be held. Returns the job, the hosts' steering, the files that release the
    libraries and the plan, the hosts and the build."""
    release, go = tmp_path / "release", tmp_path / "go"
    steer = {"notes": str(notes), "hold": dict.fromkeys(NAMES, "before"), "release": str(release)}
    job = tmp_path / "shards" / "job"
    workers = [run.host(job, cpus=each, steer=steer, environment=SMALL) for each in slots]
    held = dict(steer, host={"pause": ["shards/plan.json", str(go)]})
    sharded = dict({"lease_s": LEASE_S}, **settings.pop("shards", {}))
    build = run.coordinate(job, steer=held, shards=sharded, **settings)
    failures.until(lambda: _waiting(job) == sorted(slots), "every host to say that it waits")
    # Nothing of a waiting host is among the job's host files: those say what a host did.
    assert not list((job / "shards" / "hosts").glob("*.json"))
    return job, steer, release, go, workers, build


def _ends_as_on_one_host(run, job, notes, release, workers, build, plain):
    """Let the libraries go; the job is then the one a build on one host makes, of
    libraries that each started once."""
    release.touch()
    result = _built(run.finish(build))
    assert [worker.wait(timeout=120) for worker in workers] == [0] * len(workers)
    _started_once(job, notes, result)
    assert failures.ran(notes) == dict.fromkeys(NAMES, 1)
    _same(result, plain)
    assert freeze.verify(job)["status"] == "verified"
    return result


def test_hosts_with_more_slots_than_libraries_each_take_their_share(tmp_path, run, notes, plain):
    """Four hosts of eight slots wait when the plan of twelve libraries appears: each takes
    three, its share, although it has slots for eight."""
    job, _, release, go, workers, build = _begun(tmp_path, run, notes, [8] * 4, others=True)
    go.touch()
    failures.until(lambda: len(failures.held(notes)) == len(NAMES), "every library to be held")
    assert _took(notes) == {worker.pid: 3 for worker in workers}
    assert json.loads((job / "shards" / "plan.json").read_text())["share"] is True
    _ends_as_on_one_host(run, job, notes, release, workers, build, plain)


def test_hosts_with_fewer_slots_than_libraries_fill_every_slot(tmp_path, run, notes, plain):
    """The coordinator's own host and three more, of two slots each, for twelve libraries:
    a share is three, and each host fills its two slots at once, as it did without shares."""
    job, _, release, go, workers, build = _begun(tmp_path, run, notes, [2] * 3)
    go.touch()
    failures.until(lambda: len(failures.held(notes)) == 8, "every slot to hold a library")
    assert _took(notes) == {process.pid: 2 for process in (build, *workers)}
    _ends_as_on_one_host(run, job, notes, release, workers, build, plain)


def test_a_host_that_joins_late_takes_what_no_host_has(tmp_path, run, notes, plain):
    """Two hosts of four slots wait at the plan and fill their slots with eight of the
    twelve libraries. A third comes later: the other four are open, and within its share."""
    job, steer, release, go, workers, build = _begun(tmp_path, run, notes, [4] * 2, others=True)
    go.touch()
    failures.until(lambda: len(failures.held(notes)) == 8, "the two hosts to fill their slots")
    assert _took(notes) == {worker.pid: 4 for worker in workers}
    late = run.host(job, cpus=4, steer=steer, environment=SMALL)
    failures.until(lambda: len(failures.held(notes)) == len(NAMES), "the late host to take four")
    assert _took(notes) == {worker.pid: 4 for worker in (*workers, late)}
    _ends_as_on_one_host(run, job, notes, release, [*workers, late], build, plain)


def test_the_share_of_a_host_that_died_goes_to_the_others_after_the_grace(
    tmp_path, run, notes, plain
):
    """Three hosts of eight slots said that they wait; one dies before the plan appears.
    The two others take four libraries each, their shares of twelve among 24 slots, and
    the four of the dead host once no host took them for the grace. The lease is an hour:
    nothing but the grace gives them the dead host's share while the test waits."""
    settings = {"others": True, "shards": {"lease_s": 3600.0}}
    job, _, release, go, workers, build = _begun(tmp_path, run, notes, [8] * 3, **settings)
    dead = workers.pop()
    failures.kill(dead)
    go.touch()
    failures.until(lambda: len(failures.held(notes)) == 8, "the two hosts to hold their shares")
    assert _took(notes) == {worker.pid: 4 for worker in workers}
    assert len(_claims(job)) == 8
    said = [worker.log.read_text() for worker in workers]
    assert all("took its share, 4 of the 12 libraries" in text for text in said), said
    failures.until(
        lambda: len(failures.held(notes)) == len(NAMES), "the dead host's share to be taken"
    )
    assert dead.pid not in {note["session"] for note in failures.starts(notes)}
    _ends_as_on_one_host(run, job, notes, release, workers, build, plain)


@pytest.mark.parametrize("share", [True, False], ids=["its-share", "first-come"])
def test_the_plan_says_whether_a_host_takes_its_share_or_what_it_has_slots_for(
    tmp_path, run, notes, plain, share
):
    """Two hosts of eight slots wait at the plan of twelve libraries. One is stopped, as a
    suspended job is, and takes nothing for now. The other takes six, its share, and says
    so; with ``share`` off in the plan it takes eight, as many as it has slots for. The
    job is the same either way."""
    settings = {"others": True, "shards": {"share": share}}
    job, _, release, go, workers, build = _begun(tmp_path, run, notes, [8] * 2, **settings)
    first, second = workers
    os.kill(second.pid, signal.SIGSTOP)
    failures.until(lambda: failures.stopped(second.pid), "the host to stop")
    go.touch()
    expected = 6 if share else 8
    failures.until(
        lambda: len(failures.held(notes, first.pid)) == expected, "the host to hold what it takes"
    )
    if share:
        failures.until(
            lambda: "took its share, 6 of the 12 libraries" in first.log.read_text(),
            "the host to say that it has its share",
        )
    assert json.loads((job / "shards" / "plan.json").read_text())["share"] is share
    assert len(_claims(job)) == expected
    os.kill(second.pid, signal.SIGCONT)
    failures.until(
        lambda: len(failures.held(notes)) == len(NAMES), "the other host to take the rest"
    )
    assert _took(notes)[first.pid] >= expected
    _ends_as_on_one_host(run, job, notes, release, workers, build, plain)


def test_hosts_of_unequal_slots_take_shares_that_add_up_to_the_batch(tmp_path, run, notes, plain):
    """A host of fifteen slots and one of six wait at the plan of twelve libraries: by
    their slots the shares are 8.57 and 3.43, and the larger fraction gets the twelfth
    library. Nine and three, not ten and four, and not six each."""
    job, _, release, go, workers, build = _begun(tmp_path, run, notes, [15, 6], others=True)
    go.touch()
    failures.until(lambda: len(failures.held(notes)) == len(NAMES), "every library to be held")
    large, small = workers
    assert _took(notes) == {large.pid: 9, small.pid: 3}
    _ends_as_on_one_host(run, job, notes, release, workers, build, plain)


def test_the_command_switches_the_shares_off(tmp_path, run, notes):
    """``--shard-first-come`` is the plan's ``share`` set to false, and needs ``--shards``."""
    steer = {"notes": str(notes)}
    command = ["--workers", "2", "--helpers", "0", "--shard-first-come"]
    alone = run.build(tmp_path / "alone" / "job", steer=steer, cli=command)
    assert alone == {"exit": 2} and not (tmp_path / "alone" / "job" / "shards").exists()
    job = tmp_path / "shards" / "job"
    # Built: 1 is the command's status for a job whose verdict is not complete, the stub's.
    assert run.build(job, steer=steer, cli=["--shards", *command]) == {"exit": 1}
    assert json.loads((job / "shards" / "plan.json").read_text())["share"] is False
    assert freeze.verify(job)["status"] == "verified"
