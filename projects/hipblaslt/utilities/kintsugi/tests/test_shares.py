# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A zero-shot build made in shares on any hosts and merged into one job.

``--share K/N`` builds the K-th of N shares of a job's libraries into a directory of its
own beside the job; ``--merge-shares N`` makes the job from one complete attempt of every
share. Each command here is a real process of the driver's command with the stub generator
(``share_cases``): the tests kill it, hold it and bound their wait for it. What a merge
makes is held to the job one host builds, by the rules of ``parallel_harness``.
"""

import json
import os
import re
import signal

import pytest
from kintsugi.advisor.zeroshot import freeze

from . import share_cases as cases
from .advisor_cases import needs_generator

NAMES = cases.NAMES
REFUSED = cases.REFUSED
# One type with three forms; its base libraries are made without the default epilogue, so
# the two forms planned for them get libraries of their own once those are accepted.
FORMS = {"forms": {"names": ["Activation", "UseBias=1", "OutputAmaxD"], "epilogue": False}}
VARIANTS = ["--variant", "epilogue", "--variant", "amax"]
LATE = ["Activation", "UseBias=1"]


class Commands:
    """The commands of one test; whatever is left of them ends with it."""

    def __init__(self, directory):
        self.directory, self.started = directory, []

    def start(self, arguments, **options):
        log = self.directory / f"command-{len(self.started)}.log"
        process = cases.start(arguments, log.with_suffix(".json"), log=log, **options)
        process.log, process.result = log, log.with_suffix(".json")
        self.started.append(process)
        return process

    def finish(self, process, timeout=240.0):
        return cases.finish(process, process.result, process.log, timeout)

    def run(self, arguments, **options):
        return self.finish(self.start(arguments, **options))

    def end(self):
        left = []
        for process in self.started:
            try:
                cases.kill(process)
            except BaseException as error:  # noqa: BLE001 - the others are ended first
                left.append(error)
        if left:
            raise left[0]


@pytest.fixture
def run(tmp_path):
    commands = Commands(tmp_path)
    yield commands
    commands.end()


@pytest.fixture
def notes(tmp_path):
    """The directory the library processes of the test note their starts in."""
    directory = tmp_path / "notes"
    directory.mkdir()
    return directory


def _build(job, *more):
    """The arguments of the driver's command for ``job``, two libraries at a time."""
    return ["--arch", cases.ARCH, "--out", str(job), "--workers", "2", "--helpers", "0", *more]


def _share(job, share, of, *more):
    return _build(job, *more, cases.SHARE, f"{share}/{of}")


def _merge(job, of, *more):
    return _build(job, *more, cases.MERGE, str(of))


@pytest.fixture(scope="module")
def single(tmp_path_factory):
    """The job one host builds of NAMES: where it is, the status of its command, and
    ``cases.comparable`` of it."""
    directory = tmp_path_factory.mktemp("single")
    commands = Commands(directory)
    try:
        job = directory / "job"
        status = commands.run(_build(job))
        assert status != REFUSED and freeze.verify(job)["status"] == "verified"
        return job, status, cases.comparable(job)
    finally:
        commands.end()


def _shared(run, job, of, steer=None, last_first=True):
    """Build every share of ``job``, all at once, the last one started first; each then has
    one attempt, which is complete, and nothing of the job is there."""
    order = sorted(range(1, of + 1), reverse=last_first)
    started = {share: run.start(_share(job, share, of), steer=steer) for share in order}
    for share, process in started.items():
        assert run.finish(process) != REFUSED, cases.said(process.log)
        assert len(cases.attempts(job, share, of)) == len(cases.complete(job, share, of)) == 1
    assert not job.exists()
    return started


def _attempt(job, share, of):
    (found,) = cases.complete(job, share, of)
    return found


def _named(text, share, of):
    """Whether ``text`` names the share ``share`` of ``of``."""
    return re.search(rf"\b{share}(/| of |-of-){of}\b", text) is not None


def _refused(run, job, of, names=()):
    """A merge of ``job`` that must be refused: it makes no job, changes no file of a
    share, and says which shares (``names``) to build again."""
    before = cases.listing(cases.shares(job))
    merge = run.start(_merge(job, of))
    assert run.finish(merge) == REFUSED, cases.said(merge.log)
    assert not job.exists()
    assert cases.listing(cases.shares(job)) == before
    said = cases.said(merge.log)
    assert all(_named(said, share, of) for share in names), said
    return said


# --- the job is the one a host builds ----------------------------------------------------------


def test_two_builds_on_one_host_are_one_job_by_the_rules_a_merge_is_held_to(tmp_path, run, single):
    """What the comparison of this file leaves out is nothing two builds of one request
    differ in: the ground every other test stands on."""
    _, status, expected = single
    job = tmp_path / "job"
    assert run.run(_build(job)) == status
    assert cases.comparable(job) == expected


@needs_generator
def test_two_builds_with_late_form_libraries_are_one_job_by_those_rules(tmp_path, run):
    first, second = tmp_path / "first" / "job", tmp_path / "second" / "job"
    statuses = [run.run(_build(job, *VARIANTS), steer=FORMS) for job in (first, second)]
    assert statuses[0] == statuses[1] != REFUSED
    assert cases.comparable(first) == cases.comparable(second)
    assert _late(first) == sorted(LATE)


@pytest.mark.parametrize("of", [1, 2, 3, 5, 13])
def test_shares_built_in_any_order_and_merged_are_the_job_one_host_builds(
    tmp_path, run, notes, single, of
):
    """N shares, built at once and started last first, then merged (thirteen shares of
    twelve libraries: one is empty). Every library is in exactly one share and was started
    once, there; the shares differ by one library at most, as cards dealt round do; and
    the merged job is the job of one host: its record, every library record, every logic
    file, a freeze that verifies."""
    single_job, status, expected = single
    job = tmp_path / "job"
    started = _shared(run, job, of, steer={"notes": str(notes)})
    held = {share: cases.built(_attempt(job, share, of)) for share in started}
    # Each library in one share, which is where it was started, once.
    assert sorted(name for found in held.values() for name in found) == sorted(NAMES)
    ran = {share: cases.ran(notes, process.pid) for share, process in started.items()}
    assert ran == {share: dict.fromkeys(found, 1) for share, found in held.items()}
    sizes = [len(found) for found in held.values()]
    assert max(sizes) - min(sizes) <= 1 and sum(sizes) == len(NAMES)
    kept = cases.listing(cases.shares(job))
    assert run.run(_merge(job, of)) == status
    assert cases.comparable(job) == expected
    assert freeze.verify(job)["status"] == "verified"
    assert cases.record(job)["shards"] and "shards" not in cases.record(single_job)
    # The merge built no library of a share again, and left the shares as they were.
    assert cases.ran(notes) == dict.fromkeys(NAMES, 1)
    assert cases.listing(cases.shares(job)) == kept


def _late(job):
    """The forms of LATE that ``job`` has a library of."""
    types = {row["type"] for row in cases.record(job)["libraries"]}
    return sorted(name for name in LATE if any(found.endswith(f"+{name}") for found in types))


@needs_generator
def test_the_form_libraries_planned_after_the_first_are_built_by_the_merge(tmp_path, run):
    """A build on one host plans two form libraries only once its base libraries are
    accepted, and builds them in a second pass. No share builds them or holds them: the
    merge does, and its job is that build's."""
    alone, job = tmp_path / "alone" / "job", tmp_path / "shared" / "job"
    status = run.run(_build(alone, *VARIANTS), steer=FORMS)
    assert status != REFUSED and _late(alone) == sorted(LATE)
    for share in (2, 1):
        assert run.run(_share(job, share, 2, *VARIANTS), steer=FORMS) != REFUSED
    records = [json.loads(path.read_text()) for path in cases.shares(job).rglob("record_*.json")]
    assert records and not [r["type"] for r in records if r["type"].split("+")[-1] in LATE]
    assert run.run(_merge(job, 2, *VARIANTS), steer=FORMS) == status
    assert _late(job) == sorted(LATE)
    assert cases.comparable(job) == cases.comparable(alone)
    assert freeze.verify(job)["status"] == freeze.verify(alone)["status"] == "verified"


# --- what a merge refuses ------------------------------------------------------------------------


def _one(directory, pattern):
    """A file of an attempt, the first by name that matches ``pattern``."""
    found = sorted(path for path in directory.rglob(pattern) if path.is_file())
    assert found, (pattern, sorted(cases.listing(directory)))
    return found[0]


def _changed(path):
    with open(path, "ab") as file:
        file.write(b"\n")


CHANGED = {
    "a-logic-file-changed": lambda attempt: _changed(_one(attempt, "*.yaml")),
    "a-record-changed": lambda attempt: _changed(_one(attempt, "record_*.json")),
    "an-audit-changed": lambda attempt: _changed(_one(attempt, "audit/*.json")),
    "an-outcome-cut-short": lambda attempt: (attempt / cases.OUTCOME).write_bytes(
        (attempt / cases.OUTCOME).read_bytes()[:40]
    ),
    "an-outcome-that-is-no-json": lambda attempt: (attempt / cases.OUTCOME).write_text("{]\n"),
    "an-outcome-removed": lambda attempt: (attempt / cases.OUTCOME).unlink(),
    "a-file-its-outcome-does-not-list": lambda attempt: (attempt / "more.yaml").write_text(
        "a: 1\n"
    ),
}


@pytest.mark.parametrize("how", list(CHANGED))
def test_a_merge_refuses_a_share_that_is_not_what_its_outcome_says(tmp_path, run, how):
    """Both shares are built and complete; then one file of the first is changed, its
    outcome is cut short, made unreadable as JSON or removed, or a file is put beside the
    ones the outcome lists. The merge names that share, makes no job and changes no file."""
    job = tmp_path / "job"
    _shared(run, job, 2)
    CHANGED[how](_attempt(job, 1, 2))
    _refused(run, job, 2, names=[1])


def test_a_merge_refuses_when_a_share_was_never_built(tmp_path, run):
    job = tmp_path / "job"
    assert run.run(_share(job, 2, 2)) != REFUSED
    _refused(run, job, 2, names=[1])
    # Nor does it take the shares of another count for its own.
    _refused(run, job, 3, names=[1, 2, 3])


OTHER = {
    "another-scope": ["--type", "a"],
    "another-option": ["--pin", "StreamK=3"],
}


@pytest.mark.parametrize("what", list(OTHER))
def test_a_merge_refuses_a_share_of_another_request(tmp_path, run, what):
    """The first share was built for another request: other types, or another option of
    the search. It is complete, and its plan is not the merge's."""
    job = tmp_path / "job"
    assert run.run(_share(job, 2, 2)) != REFUSED
    assert run.run(_share(job, 1, 2, *OTHER[what])) != REFUSED
    assert len(cases.complete(job, 1, 2)) == 1
    _refused(run, job, 2, names=[1])


# --- one writer of the job -----------------------------------------------------------------------


@pytest.mark.parametrize("there", ["empty", "a-finished-job", "half-made"])
def test_a_merge_into_a_directory_that_exists_is_refused_before_it_reads_a_share(
    tmp_path, run, notes, single, there
):
    """The job directory exists: empty, the finished job of another build, or with a file
    in it. The merge is refused, opens and lists nothing of the shares, and changes
    nothing."""
    job = tmp_path / "job"
    _shared(run, job, 2)
    if there == "a-finished-job":
        assert run.run(_build(job)) == single[1]
    else:
        job.mkdir()
        if there == "half-made":
            (job / "scope.json").write_text("{}\n")
    before = cases.listing(job), cases.listing(cases.shares(job))
    steer = {"notes": str(notes), "watch": [str(cases.shares(job))]}
    merge = run.start(_merge(job, 2), steer=steer)
    assert run.finish(merge) == REFUSED, cases.said(merge.log)
    assert cases.watched(notes) == []
    assert (cases.listing(job), cases.listing(cases.shares(job))) == before


def test_two_merges_started_at_once_make_one_job(tmp_path, run, notes, single):
    """Both have read the shares and are held where they make the job directory, then go
    on together: one makes the job, the job of one host; the other is refused."""
    _, status, expected = single
    job = tmp_path / "job"
    _shared(run, job, 2)
    go = tmp_path / "go"
    steer = {"notes": str(notes), "pause": [str(job), str(go)]}
    merges = [run.start(_merge(job, 2), steer=steer) for _ in range(2)]
    cases.until(lambda: len(cases.paused(notes)) == 2, "both merges to come to the job directory")
    assert not job.exists()
    kept = cases.listing(cases.shares(job))
    go.touch()
    assert sorted(run.finish(merge) for merge in merges) == sorted([status, REFUSED])
    assert cases.comparable(job) == expected
    assert freeze.verify(job)["status"] == "verified"
    assert cases.listing(cases.shares(job)) == kept


# --- attempts ----------------------------------------------------------------------------------


def test_of_two_complete_attempts_of_a_share_the_first_by_name_is_merged(tmp_path, run, single):
    """The first share is built twice: two directories, both complete. The merge takes the
    one whose name sorts first, says so in the job record, and makes the job of one host."""
    _, status, expected = single
    job = tmp_path / "job"
    _shared(run, job, 2)
    assert run.run(_share(job, 1, 2)) != REFUSED
    first, second = cases.complete(job, 1, 2)
    assert run.run(_merge(job, 2)) == status
    section = json.dumps(cases.record(job)["shards"])
    assert first.name in section and second.name not in section
    assert cases.comparable(job) == expected
    assert freeze.verify(job)["status"] == "verified"


@pytest.mark.parametrize("alone", [True, False], ids=["the-command-alone", "its-whole-session"])
def test_a_share_that_was_killed_is_built_again_and_its_directory_is_never_read(
    tmp_path, run, notes, single, alone
):
    """The command of the first share is killed while its libraries run: by itself, its
    libraries living on, or with every process it started. It left no outcome: the merge
    names the share and makes nothing. The share is built again, in a new directory, and
    the merge makes the job of one host without opening anything of the dead one, in which
    a file cannot even be read."""
    _, status, expected = single
    job = tmp_path / "job"
    release = tmp_path / "release"
    assert run.run(_share(job, 2, 2)) != REFUSED
    held = {"notes": str(notes), "hold": NAMES, "release": str(release)}
    dying = run.start(_share(job, 1, 2), steer=held)
    cases.until(lambda: len(cases.held(notes, dying.pid)) == 2, "the share to hold two libraries")
    running = [note["pid"] for note in cases.held(notes, dying.pid)]
    cases.kill(dying, alone=alone)
    # Libraries that lost their command go on by themselves and end; then nothing of it runs.
    cases.until(lambda: not any(cases.alive(pid) for pid in running), "its libraries to end")
    cases.kill(dying)
    (dead,) = cases.attempts(job, 1, 2)
    assert not (dead / cases.OUTCOME).exists()
    _refused(run, job, 2, names=[1])
    assert run.run(_share(job, 1, 2)) != REFUSED
    (again,) = cases.complete(job, 1, 2)
    assert again != dead and len(cases.attempts(job, 1, 2)) == 2
    hidden = dead / "not-to-be-read.yaml"
    hidden.write_text("a: 1\n")
    hidden.chmod(0)
    watching = {"notes": str(notes), "watch": [str(dead)]}
    merge = run.start(_merge(job, 2), steer=watching)
    assert run.finish(merge) == status, cases.said(merge.log)
    # Whether the dead attempt has an outcome is all the merge may ask of it.
    assert [path for path in cases.watched(notes) if not path.endswith(f"/{cases.OUTCOME}")] == []
    assert cases.comparable(job) == expected
    assert freeze.verify(job)["status"] == "verified"


# --- the audit of a share's session ---------------------------------------------------------------


def test_a_read_a_share_s_session_was_refused_is_in_the_verdict_of_the_merged_job(
    tmp_path, run, notes
):
    """The command of one share opens a file its session guard denies. The merged job has
    the verdict status of a build on one host whose command did the same, is not
    library-free as that one is not, and names the file that was refused."""
    release = tmp_path / "release"
    steer = {"notes": str(notes), "hold": NAMES, "release": str(release)}
    alone, job = tmp_path / "alone" / "job", tmp_path / "shared" / "job"
    opening = {}
    for place in (alone, job):  # an earlier job beside each: what a session must not read
        denied = place.parent / "earlier-job" / "library.yaml"
        denied.parent.mkdir(parents=True)
        denied.write_text("a: 1\n")
        opening[place] = dict(steer, refuse=str(denied))
    commands = [
        run.start(_build(alone), steer=opening[alone]),
        run.start(_share(job, 1, 2), steer=opening[job]),
        run.start(_share(job, 2, 2), steer=steer),
    ]
    # Each command holds its libraries until the two that open the file have done it.
    cases.until(lambda: len(cases.refusals(notes)) == 2, "both sessions to be refused the file")
    assert [note["denied"] for note in cases.refusals(notes)] == ["PermissionError"] * 2
    release.touch()
    statuses = [run.finish(command) for command in commands]
    assert REFUSED not in statuses
    assert run.run(_merge(job, 2)) == statuses[0]

    def answer(found):
        verdict = cases.record(found)["verdict"]
        return verdict["status"], any(r.startswith("library-free") for r in verdict["reasons"])

    assert answer(job) == answer(alone) == (cases.record(alone)["verdict"]["status"], True)
    merged = cases.record(job)
    refused = opening[job]["refuse"]
    assert refused in json.dumps(merged["verdict"]) or refused in json.dumps(merged["shards"])


# --- the command ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "arguments",
    [
        [cases.SHARE, "0/2"],
        [cases.SHARE, "3/2"],
        [cases.SHARE, "1/0"],
        [cases.SHARE, "1"],
        [cases.SHARE, "a/b"],
        [cases.SHARE, "1/2/3"],
        [cases.SHARE, "-1/2"],
        [cases.MERGE, "0"],
        [cases.MERGE, "two"],
        [cases.SHARE, "1/2", cases.MERGE, "2"],
    ],
    ids=lambda arguments: " ".join(arguments).replace("--", "").replace("/", "-of-"),
)
def test_the_command_refuses_a_share_or_a_merge_it_cannot_mean(tmp_path, run, arguments):
    """A share is K/N with 1 <= K <= N, a merge has a count, and a command is one or the
    other. What is refused makes neither the job nor a directory of shares."""
    job = tmp_path / "job"
    assert run.run(_build(job, *arguments)) == REFUSED
    assert not job.exists() and not cases.shares(job).exists()


def test_a_share_writes_into_its_own_directory_and_nowhere_else(tmp_path, run):
    """Beside the directory of its attempt a share leaves the place it was started in as
    it found it; its outcome is the file written last."""
    work = tmp_path / "work"
    work.mkdir()
    (work / "kept.txt").write_text("as it was\n")
    job = work / "job"
    before = cases.listing(work)
    assert run.run(_share(job, 1, 2)) != REFUSED
    (attempt,) = cases.attempts(job, 1, 2)
    assert not job.exists()
    after = cases.listing(work)
    inside = f"{attempt.relative_to(work).as_posix()}/"
    assert {name: what for name, what in after.items() if not name.startswith(inside)} == before
    files = [path for path in attempt.rglob("*") if path.is_file()]
    newest = max(files, key=lambda path: (path.stat().st_mtime_ns, path.name == cases.OUTCOME))
    assert newest == attempt / cases.OUTCOME


def test_a_share_refuses_to_run_where_its_directory_cannot_be_made(tmp_path, run, notes):
    """The directory of the share's attempts cannot be written: the share is refused,
    starts no library and leaves no file."""
    job = tmp_path / "job"
    closed = cases.shares(job) / "1-of-2"
    closed.mkdir(parents=True)
    closed.chmod(0o500)
    try:
        share = run.start(_share(job, 1, 2), steer={"notes": str(notes)})
        assert run.finish(share) == REFUSED, cases.said(share.log)
        assert cases.starts(notes) == []
        assert cases.listing(cases.shares(job)) == {} and not job.exists()
    finally:
        closed.chmod(0o700)


def test_what_a_killed_command_left_is_ended_with_it(tmp_path, run, notes):
    """The fixtures' own promise: a command that is killed with its session leaves no
    process of it."""
    release = tmp_path / "never"
    steer = {"notes": str(notes), "hold": NAMES, "release": str(release)}
    build = run.start(_build(tmp_path / "job"), steer=steer)
    cases.until(lambda: len(cases.held(notes, build.pid)) == 2, "the build to hold two libraries")
    running = [note["pid"] for note in cases.held(notes, build.pid)]
    assert all(cases.alive(pid) for pid in running)
    os.kill(build.pid, signal.SIGSTOP)  # a stopped command is ended like a running one
    cases.kill(build)
    assert cases.members(build.pid) == [] and not any(cases.alive(pid) for pid in running)
