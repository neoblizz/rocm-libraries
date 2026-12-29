# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""The merge of a job's shares with check processes beside it is the merge without them.

Where a build states check processes (``coverage.checking``, as the driver's command line
does), a check process writes each record of a share down again and hashes it, from the
bytes the merge read (``shares._recorded``), and check processes copy the libraries
(``shares._copied``); the merge reads and hashes every file itself, takes every record and
library in the order it always did, and decides. The job, the refusals and their order are
the ones of a merge that does everything itself.
"""

import concurrent.futures
import errno
import hashlib
import json
import multiprocessing
import os
import pickle
import shutil
from pathlib import Path

import pytest
from kintsugi.advisor import jobs
from kintsugi.advisor.zeroshot import coverage, driver, freeze, provenance, shares

from . import parallel_harness as harness
from . import zeroshot_fakes as fakes
from .test_shares_merge import (  # noqa: F401 - no_coverage_cache is a fixture of every test
    GUARDED,
    LABELS,
    _comparable,
    _host,
    _in,
    _outcome,
    _record,
    _share,
    _staged,
    _worker,
    no_coverage_cache,
)

NONCE = "0123456789abcdef"  # the attempt of the share a test of the copy makes by hand
# Check processes are started only where a pool of them can be (``coverage.poolable``); the
# merge is the plain one elsewhere, and what a test says of real processes is skipped.
pooled = pytest.mark.skipif(
    not coverage.poolable(),
    reason="no check process is started here (an older Python, small pipes, or a long path)",
)


@pytest.fixture(autouse=True)
def nothing_left_behind():
    """Every test ends without a live check process and with nothing stated on its thread."""
    yield
    assert multiprocessing.active_children() == []
    assert not coverage.stated() and not getattr(coverage._STATED, "running", False)


@pytest.fixture
def stub(monkeypatch):
    """The stub generator over LABELS in real library processes, on a host of 8 CPUs; a
    merge of these twelve small libraries asks for its check processes at once."""
    harness.install(monkeypatch, LABELS)
    monkeypatch.setattr(driver, "_worker", _worker)
    _host(monkeypatch)
    fakes.machine(monkeypatch)
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)


@pytest.fixture
def taken(monkeypatch):
    """``[what was asked, the item, what a check process made of it]`` of every item a
    loop of a merge took, in the order it took them."""
    found, real = [], coverage._Window.next

    def watched(self):
        state, made = real(self)
        found.append([self.parse.__name__, state, made])
        return state, made

    monkeypatch.setattr(coverage._Window, "next", watched)
    return found


@pytest.fixture
def pools(monkeypatch):
    """The number of processes of every pool of check processes that is made."""
    found, real = [], concurrent.futures.ProcessPoolExecutor

    class Counted(real):
        def __init__(self, max_workers=None, **options):
            found.append(max_workers)
            super().__init__(max_workers=max_workers, **options)

    monkeypatch.setattr(concurrent.futures, "ProcessPoolExecutor", Counted)
    return found


class Pool:
    """In place of a pool of check processes: every call is made in this process, in the
    order the test says. ``hold(data)``: a copy that is made only once ``after(data)`` was
    true of a copy that has been made (or when the pool is asked to look at its processes,
    or ends). ``answer(data)``: what a copy answers instead of being made, if not None."""

    hold = after = staticmethod(lambda data: False)
    answer = staticmethod(lambda data: None)
    made = None  # the data of the copies, in the order they ended

    def __init__(self, max_workers=None, **options):
        self.kept = []

    def _make(self, future, function, arguments):
        copy = function is coverage._answer and arguments[1] is shares._copied
        said = type(self).answer(arguments[2]) if copy else None
        try:
            future.set_result(function(*arguments) if said is None else said)
        except Exception as error:  # noqa: BLE001 - as a process returns it
            future.set_exception(error)
        if copy:
            type(self).made.append(arguments[2])

    def _release(self):
        kept, self.kept = self.kept, []
        for call in kept:
            self._make(*call)

    def submit(self, function, *arguments):
        future = concurrent.futures.Future()
        copy = function is coverage._answer and arguments[1] is shares._copied
        if copy and type(self).hold(arguments[2]):
            self.kept.append((future, function, arguments))
            return future
        self._make(future, function, arguments)
        if not copy or type(self).after(arguments[2]):
            self._release()
        return future

    def shutdown(self, wait=True, cancel_futures=False):
        self._release()


@pytest.fixture
def stand_in(monkeypatch):
    """``Pool`` in place of the pool of check processes, wherever a pool can be made or not:
    a test orders the copies and what they answer."""
    monkeypatch.setattr(concurrent.futures, "ProcessPoolExecutor", Pool)
    monkeypatch.setattr(coverage, "poolable", lambda: True)
    monkeypatch.setattr(Pool, "made", [])
    return Pool


def _merged(job, of, workers):
    """The merge of ``job`` as the driver's command line makes it: on ``workers`` slots,
    with check processes stated (none with one slot)."""
    with coverage.beside():
        return driver.build_all(
            harness.ARCH,
            job,
            workers=workers,
            progress=lambda _: None,
            attestation=lambda: dict(GUARDED),
            shares=shares.Merge(job, of),
        )


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _tree(part):
    """``{name in the job: sha256}`` of every file of the tree of a share."""
    return {
        path.relative_to(part.tree).as_posix(): _digest(path.read_bytes())
        for path in sorted(part.tree.rglob("*"))
        if path.is_file()
    }


def _held(job, names):
    """``{name: sha256}`` of the files ``names`` as the job holds them (None: it has none)."""
    return {
        name: _digest((job / name).read_bytes()) if (job / name).is_file() else None
        for name in names
    }


def _refusal(job, of, workers):
    """What a merge that must be refused says; it has created nothing."""
    with pytest.raises(shares.ShareError) as refused:
        _merged(job, of, workers)
    assert not job.exists()
    return str(refused.value)


# --- the job ------------------------------------------------------------------------------------


@pooled
def test_a_merge_is_the_same_job_on_one_slot_and_with_check_processes(tmp_path, stub, taken, pools):
    single = harness.build(tmp_path / "single" / "job", 12)
    job = tmp_path / "merged" / "job"
    parts = [_share(job, share, 2)[0] for share in (1, 2)]
    trees = {name: sha256 for part in parts for name, sha256 in _tree(part).items()}
    found = {}
    for workers in (1, 2, 6):
        del taken[:], pools[:]
        result = _merged(job, 2, workers)
        assert freeze.verify(job)["status"] == "verified"
        found[workers] = (
            _comparable(result),
            _held(job, trees),
            result["shards"],
            [item for item in taken if item[0] in ("_recorded", "_copied")],
            list(pools),
        )
        # A job is made once: this one is moved out of the way of the next merge.
        job.rename(tmp_path / "merged" / f"on-{workers}")
    # The job of one host, whatever wrote the records down and copied; every file of the
    # shares' trees is in the job with the bytes its share holds; and the job says the
    # same of its shares (the attempts taken, their digests, how many were complete).
    for workers in found:
        assert found[workers][0] == _comparable(single), workers
        assert found[workers][1] == trees, workers
        assert found[workers][2] == found[1][2], workers
    # One slot states no check process: the merge made every digest and every copy itself.
    assert all(not made for _, _, made in found[1][3]) and found[1][4] == []
    for workers in (2, 6):
        items, sizes = found[workers][3], found[workers][4]
        # The record of every library of both shares was written down by a check process,
        # and every library was copied by one, without a problem.
        recorded = {state for name, state, made in items if name == "_recorded" and made}
        assert recorded == set(range(12))
        assert all(made and made[0] for name, _, made in items if name == "_recorded")
        copied = [(state, made) for name, state, made in items if name == "_copied" and state[3]]
        assert len([state for state, _ in copied if state[2] is not None]) == 12
        assert all(state[4] and made and made[0][1] is None for state, made in copied)
        assert [made[0][0] for state, made in copied] == [len(state[3]) for state, _ in copied]
        # Never more check processes than the build has slots.
        assert sizes and max(sizes) <= workers, sizes


# --- the check ----------------------------------------------------------------------------------


@pooled
def test_the_first_refusal_of_the_check_is_the_one_of_a_merge_without_check_processes(
    tmp_path, stub, taken, pools
):
    """What a share holds is not what its outcome and its plan state: two files, then one
    record that is not the record file its library wrote, then two records of other
    libraries. With and without check processes the merge names the same one, the first
    in the order the check has always had, and creates nothing."""
    job = tmp_path / "job"
    part, _ = _share(job, 1, 1)
    path = part.root / shares.OUTCOME
    kept = path.read_bytes()
    rows = [row for row in json.loads(kept)["libraries"] if _record(part, row).get("logic_file")]
    originals = {index: (part.root / rows[index]["record"]).read_bytes() for index in (0, 1)}

    def both():
        said = {workers: _refusal(job, 1, workers) for workers in (1, 8)}
        assert said[1] == said[8]
        return said[1]

    def rewritten(changes):
        """The records of ``rows`` changed (``{row index: change of the record}``), each
        listed in the outcome with the digest of what it now holds."""
        outcome = json.loads(kept)
        for index, change in changes.items():
            record = coverage._decode(json.loads(originals[index]))
            change(record)
            data = json.dumps(coverage._encode(record)).encode()
            (part.root / rows[index]["record"]).write_bytes(data)
            outcome["files"][rows[index]["record"]]["sha256"] = _digest(data)
        path.write_text(json.dumps(outcome))

    # Two files of two libraries with other bytes: the first by its name.
    files = [Path(_record(part, row)["logic_file"]).relative_to(job).as_posix() for row in rows[:2]]
    bytes_of = {name: (part.tree / name).read_bytes() for name in files}
    for name, data in bytes_of.items():
        (part.tree / name).write_bytes(data + b"# other\n")
    first = min(_in(part, name) for name in files)
    assert f"{first} is not the bytes its outcome states" in both()
    for name, data in bytes_of.items():
        (part.tree / name).write_bytes(data)
    # A record that says one thing more than the record file its library wrote: only the
    # digest of what it is written down as tells. A check process made that digest.
    del taken[:], pools[:]
    rewritten({1: lambda record: record.update(more="said")})
    assert "its record is not the record file it wrote" in both()
    made = [made for name, state, made in taken if name == "_recorded" and state == rows[1]["task"]]
    assert pools and made[-1] and len(made[-1][0]) == 64
    # Two records of other libraries: the earlier one in plan order is named.
    assert rows[0]["task"] < rows[1]["task"]
    rewritten({0: lambda r: r.update(type="another"), 1: lambda r: r.update(layout="another")})
    assert f"its record of library {rows[0]['task']} is of another library" in both()
    for index, data in originals.items():
        (part.root / rows[index]["record"]).write_bytes(data)
    path.write_bytes(kept)
    assert freeze.verify(Path(_merged(job, 1, 8)["out_dir"]))["status"] == "verified"


# --- the copy -----------------------------------------------------------------------------------


def _checked(tmp_path, libraries, left=None):
    """A merge that has checked the one share of its job and made the job: the share's tree
    holds the files of ``libraries`` (``{name: bytes}`` of each, in plan order) and
    ``left``, and nothing else is of it. ``(merge, tree)``."""
    job = tmp_path / "job"
    merge = shares.Merge(job, 1)
    tree = shares.home(job) / "1-of-1" / NONCE / shares.TREE / job.name
    for name, data in [item for files in [*libraries, left or {}] for item in files.items()]:
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        (tree / name).write_bytes(data)
    merge.tasks = [("a type", f"layout {number}") for number in range(len(libraries))]
    merge._taken = {
        1: {
            "place": merge._steps(1, NONCE),
            "libraries": [
                (number, {"library": number}, {name: _digest(data) for name, data in files.items()})
                for number, files in enumerate(libraries)
            ],
            "left": {name: _digest(data) for name, data in (left or {}).items()},
        }
    }
    os.mkdir(job)
    return merge, tree


def _take(merge, workers=4, cancelled=None):
    """``merge.take()`` as a build of the driver's command line makes it on ``workers``
    slots; None: with nothing stated."""
    if workers is None:
        return merge.take()
    with coverage.beside(), coverage.checking(workers, cancelled):
        return merge.take()


def _names(data):
    """The names of the files a copy was handed."""
    return [name for name, _ in data[5]]


LIBRARIES = [
    {f"a/x{number}.yaml": b"x%d" % number, f"a/r{number}.json": b"r"} for number in range(5)
]


def test_the_copy_of_a_checked_share_is_the_same_files_with_and_without_check_processes(
    tmp_path, stand_in
):
    whole = {name: _digest(data) for files in LIBRARIES for name, data in files.items()}
    whole["left.txt"] = _digest(b"left")
    for count, workers in enumerate((None, 4)):
        merge, _ = _checked(tmp_path / str(count), LIBRARIES, {"left.txt": b"left"})
        assert _take(merge, workers) == [{"library": number} for number in range(5)]
        assert _held(merge.job, whole) == whole
        there = sorted(p.relative_to(merge.job).as_posix() for p in merge.job.rglob("*.*"))
        assert there == sorted(whole)
    # With check processes every library, and what else the tree holds, was a copy of one.
    assert [_names(data) for data in stand_in.made] == [
        *(sorted(files) for files in LIBRARIES),
        ["left.txt"],
    ]


def test_the_first_changed_library_in_plan_order_ends_the_merge_whatever_ended_first(
    tmp_path, stand_in, monkeypatch
):
    """Two libraries change after the check. The copy of the later one ends before the copy
    of the earlier one, and both before the merge takes either: the merge still ends on
    the earlier one's file, with the words of a merge without check processes, and
    neither changed file is in the job."""
    said = {}
    for workers in (None, 4):
        merge, tree = _checked(tmp_path / str(workers), LIBRARIES)
        for number in (1, 2):
            (tree / f"a/x{number}.yaml").write_bytes(b"changed")
        monkeypatch.setattr(stand_in, "hold", lambda data: "a/x1.yaml" in _names(data))
        monkeypatch.setattr(stand_in, "after", lambda data: "a/x2.yaml" in _names(data))
        monkeypatch.setattr(stand_in, "made", [])
        with pytest.raises(shares.ShareError) as refused:
            _take(merge, workers)
        said[workers] = str(refused.value).replace(str(tmp_path / str(workers)), "")
        assert "a/x1.yaml of share 1 changed while the job was merged: remove" in said[workers]
        assert not (merge.job / "a/x1.yaml").exists() and not (merge.job / "a/x2.yaml").exists()
        # The library before it is in the job whole.
        assert _held(merge.job, LIBRARIES[0]) == {n: _digest(d) for n, d in LIBRARIES[0].items()}
        if workers:  # the later library's copy ended first, and before the merge took any
            ended = [_names(data)[0] for data in stand_in.made]
            assert ended.index("a/r2.json") < ended.index("a/r1.json")
        else:  # by itself the merge copies nothing after the one it ends on
            assert not (merge.job / "a/r2.json").exists()
    assert said[None] == said[4]


def test_a_file_two_libraries_name_is_made_by_the_earlier_one_whatever_ends_first(
    tmp_path, stand_in
):
    """Libraries 0 and 2 name one file, and so do 1 and 3. Only the earlier of each pair is
    handed to a check process; the later one is copied by the merge in its turn, which
    finds the file there: the error names the same file with and without check processes."""
    libraries = [{"a/x.yaml": b"x"}, {"a/y.yaml": b"y"}, {"a/x.yaml": b"x"}, {"a/y.yaml": b"y"}]
    for workers in (None, 4):
        merge, _ = _checked(tmp_path / str(workers), libraries)
        with pytest.raises(FileExistsError) as refused:
            _take(merge, workers)
        assert refused.value.filename == str(merge.job / "a/x.yaml")
        assert (merge.job / "a/y.yaml").read_bytes() == b"y"
    assert [_names(data) for data in stand_in.made] == [["a/x.yaml"], ["a/y.yaml"]]


def test_a_copy_that_does_not_say_what_it_copied_ends_the_merge(tmp_path, stand_in, monkeypatch):
    """A check process that is asked for a copy and answers nothing, or was interrupted:
    the merge ends, and copies nothing of that library itself. What the file system said
    to a copy is raised as it was. A job that was cancelled is cancelled."""

    def taking(name, answer):
        """A checked share whose second library's copy answers ``answer(merge, audit)``."""
        merge, _ = _checked(tmp_path / name, LIBRARIES)
        audit = {"pid": os.getpid(), "events": 0, "paths": [], "violations": []}
        monkeypatch.setattr(
            stand_in,
            "answer",
            lambda data: answer(merge, audit) if "a/x1.yaml" in _names(data) else None,
        )
        return merge

    def said(value):
        """As ``coverage._answer`` returns the parse ``value`` of a check process."""
        return coverage._fingerprint(), pickle.dumps(value)

    # No answer at all: the merge does not copy the library itself.
    merge = taking("unsaid", lambda merge, audit: (None, audit))
    with pytest.raises(shares.ShareError, match="did not say what it copied of share 1") as lost:
        _take(merge)
    assert "(from a/r1.json on)" in str(lost.value) and f"remove {merge.job}" in str(lost.value)
    assert not (merge.job / "a/x1.yaml").exists() and not (merge.job / "a/r1.json").exists()
    assert (merge.job / "a/x0.yaml").read_bytes() == b"x0"
    # Interrupted after its first file: the same, from the file it was at.
    merge = taking("interrupted", lambda merge, audit: (said((1, ["interrupted"])), audit))
    with pytest.raises(shares.ShareError, match=r"did not say .* \(from a/x1.yaml on\)"):
        _take(merge)
    # The file system refused a copy: the error it gave, with its number and its path.
    merge = taking(
        "full",
        lambda merge, audit: (
            said((1, ["error", errno.ENOSPC, "no room", str(merge.job / "a/x1.yaml")])),
            audit,
        ),
    )
    with pytest.raises(OSError) as refused:
        _take(merge)
    assert (refused.value.errno, refused.value.strerror) == (errno.ENOSPC, "no room")
    assert refused.value.filename == str(merge.job / "a/x1.yaml")
    # A file of that name is in the job: the error a copy by the merge itself gives.
    merge = taking("there", lambda merge, audit: None)  # the copy is made, and finds it
    (merge.job / "a").mkdir()
    (merge.job / "a/x1.yaml").write_bytes(b"another's")
    with pytest.raises(FileExistsError) as refused:
        _take(merge)
    assert refused.value.filename == str(merge.job / "a/x1.yaml")
    assert (merge.job / "a/x1.yaml").read_bytes() == b"another's"
    # The job is cancelled while the copy is under way: its answer is not taken.
    flag = []
    merge = taking("cancelled", lambda merge, audit: (flag.append(1), (None, audit))[1])
    with pytest.raises(jobs.Cancelled):
        _take(merge, cancelled=lambda: bool(flag))
    assert not (merge.job / "a/x1.yaml").exists()


@pooled
def test_check_processes_copy_a_checked_share_as_the_merge_does(tmp_path):
    """Real check processes: the same files, and a changed library ends the merge on its
    file."""
    whole = {name: _digest(data) for files in LIBRARIES for name, data in files.items()}
    merge, tree = _checked(tmp_path / "whole", LIBRARIES)
    assert len(_take(merge)) == 5 and _held(merge.job, whole) == whole
    merge, tree = _checked(tmp_path / "changed", LIBRARIES)
    (tree / "a/x3.yaml").write_bytes(b"changed")
    with pytest.raises(shares.ShareError, match="a/x3.yaml of share 1 changed while the job"):
        _take(merge)
    assert not (merge.job / "a/x3.yaml").exists()
    shutil.rmtree(merge.job)


# --- the session's audit ------------------------------------------------------------------------


@pooled
def test_the_session_audit_of_a_merge_with_check_processes_holds_the_paths_of_one_without(
    tmp_path, monkeypatch
):
    """The driver's own command merges the same shares with check processes and then on
    one slot. Each check process ran under the session guard's rules, is listed in the
    session's audit, complete and without a refusal, and what it opened is counted there:
    the two audits hold the same paths of the job and of its shares."""
    fakes.install(monkeypatch, labels=("a", "b"))
    fakes.machine(monkeypatch)
    monkeypatch.setattr(fakes.Pool, "worker", _staged(fakes.Pool.worker))
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    _host(monkeypatch)
    out = tmp_path / "jobs" / "job"
    common = ["--arch", harness.ARCH, "--out", str(out)]
    for share in ("1/2", "2/2"):
        assert driver.main([*common, "--share", share]) == 0
    audits, copies = [], []
    for workers in ("6", "1"):
        assert driver.main([*common, "--merge-shares", "2", "--workers", workers]) == 0
        assert freeze.verify(out)["status"] == "verified"
        audits.append(json.loads((out / "library-free-audit.json").read_text()))
        copies.append(
            {
                path.relative_to(out).as_posix(): _digest(path.read_bytes())
                for path in out.glob("*/*")
                if path.is_file()
            }
        )
        out.rename(tmp_path / f"on-{workers}")
    beside, alone = audits
    assert copies[0] == copies[1] and copies[0]
    assert beside["violations"] == alone["violations"] == []
    assert beside["library_free"] is alone["library_free"] is True
    assert "child_processes" not in alone
    children = beside["child_processes"]
    assert children and all(child["complete"] and not child["violations"] for child in children)
    # The copies were made under guards that reported: their opens are in the session's
    # count, and the session holds the paths of the job and of its shares that a merge
    # which opened them all itself holds, and no other.
    assert sum(child["events_checked"] for child in children) > 0
    here = [{path for path in audit["paths"] if path.startswith(str(tmp_path))} for audit in audits]
    assert here[0] == here[1] and any(str(shares.home(out)) in path for path in here[0])
