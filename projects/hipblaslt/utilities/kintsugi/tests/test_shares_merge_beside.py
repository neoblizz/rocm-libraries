# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""The merge of a job's shares with check processes beside its check is the merge without.

Where a build states check processes (``coverage.checking``, as the driver's command line
does), a check process writes each record of a share down again and hashes it, from the
bytes the merge read (``shares._recorded``). The merge reads, hashes and decodes every file
itself, takes every record in the order it always did, decides, and copies every file
itself. The job, the refusals and their order are the ones of a merge that does everything
itself.
"""

import concurrent.futures
import hashlib
import itertools
import json
import multiprocessing
import re
import shutil
from pathlib import Path

import pytest
from kintsugi.advisor import jobs
from kintsugi.advisor.zeroshot import budget, coverage, driver, freeze, guard, provenance, shares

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
    """``[the record's library, what a check process made of the record]`` of every record
    the check of a merge took, in the order it took them."""
    found, real = [], coverage._Window.next

    def watched(self):
        state, made = real(self)
        if self.parse is shares._recorded:
            found.append([state, made])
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


def _merged(job, of, workers, merge=None, **request):
    """The merge of ``job`` as the driver's command line makes it: on ``workers`` slots,
    with check processes stated (none with one slot). ``merge``: the test's own."""
    with coverage.beside():
        return driver.build_all(
            harness.ARCH,
            job,
            workers=workers,
            progress=lambda _: None,
            attestation=lambda: dict(GUARDED),
            shares=merge or shares.Merge(job, of),
            **request,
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
    # Per library: the digests its record states for the files it wrote (its record file).
    stated = {
        row["task"]: set((_record(part, row).get("written") or {}).values())
        for part in parts
        for row in _outcome(part)["libraries"]
    }
    found = {}
    for workers in (1, 2, 6):
        del taken[:], pools[:]
        result = _merged(job, 2, workers)
        assert freeze.verify(job)["status"] == "verified"
        found[workers] = (
            _comparable(result),
            _held(job, trees),
            result["shards"],
            list(taken),
            list(pools),
        )
        # A job is made once: this one is moved out of the way of the next merge.
        job.rename(tmp_path / "merged" / f"on-{workers}")
    # The job of one host, whatever wrote the records down; every file of the shares' trees
    # is in the job with the bytes its share holds; and the job says the same of its shares
    # (the attempts taken, their digests, how many were complete).
    for workers in found:
        assert found[workers][0] == _comparable(single), workers
        assert found[workers][1] == trees, workers
        assert found[workers][2] == found[1][2], workers
        # Every record of both shares was taken once, each share's in plan order.
        numbers = [number for number, _ in found[workers][3]]
        assert sorted(numbers) == list(range(12)), workers
        assert numbers == [number for number, _ in found[1][3]], workers
    # One slot states no check process: the merge made every digest itself.
    assert all(not made for _, made in found[1][3]) and found[1][4] == []
    for workers in (2, 6):
        items, sizes = found[workers][3], found[workers][4]
        # The record of every library of both shares was written down by a check process:
        # what it made is the digest that library's record states for its record file.
        assert all(made and len(made[0]) == 64 for _, made in items), workers
        assert all(made[0] in stated[number] for number, made in items if stated[number])
        assert len({made[0] for _, made in items}) == 12 and any(stated.values()), workers
        # Never more check processes than the build has slots.
        assert sizes and max(sizes) <= workers, sizes


# --- the check ----------------------------------------------------------------------------------


@pooled
def test_the_first_refusal_of_the_check_is_the_one_of_a_merge_without_check_processes(
    tmp_path, stub, taken, pools
):
    """What a share holds is not what its outcome and its plan state: two files; one record
    that is not the record file its library wrote; two records of other libraries; a record
    of another library and, after it, one that is no JSON; and the reverse. With and without
    check processes the merge names the same one, the first in the order the check has
    always had, and creates nothing."""
    job = tmp_path / "job"
    part, _ = _share(job, 1, 1)
    path = part.root / shares.OUTCOME
    kept = path.read_bytes()
    rows = [row for row in json.loads(kept)["libraries"] if _record(part, row).get("logic_file")]
    originals = {index: (part.root / rows[index]["record"]).read_bytes() for index in (0, 1)}
    early, late = rows[0]["task"], rows[1]["task"]
    assert early < late

    def both():
        said = {workers: _refusal(job, 1, workers) for workers in (1, 8)}
        assert said[1] == said[8]
        return said[1]

    def rewritten(changes):
        """The records of ``rows`` replaced (``{row index: a change of the record, or the
        bytes in its place}``), each listed in the outcome with the digest of what it now
        holds."""
        outcome = json.loads(kept)
        for index, change in changes.items():
            data = change
            if callable(change):
                record = coverage._decode(json.loads(originals[index]))
                change(record)
                data = json.dumps(coverage._encode(record)).encode()
            (part.root / rows[index]["record"]).write_bytes(data)
            outcome["files"][rows[index]["record"]]["sha256"] = _digest(data)
        path.write_text(json.dumps(outcome))

    def made_for(number):
        """What check processes made of the record of library ``number``, merge by merge."""
        return [made for state, made in taken if state == number]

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
    # digest of what it is written down as tells. A check process made that digest, and
    # the merge refuses the record on its own.
    del taken[:], pools[:]
    rewritten({1: lambda record: record.update(more="said")})
    assert "its record is not the record file it wrote" in both()
    assert pools and made_for(late)[-1] and len(made_for(late)[-1][0]) == 64
    # Two records of other libraries: the earlier one in plan order is named.
    rewritten({0: lambda r: r.update(type="another"), 1: lambda r: r.update(layout="another")})
    assert f"its record of library {early} is of another library" in both()
    # The earlier record is of another library and the later one is no JSON: a check
    # process had the later one first, and the merge still names the earlier one.
    del taken[:]
    rewritten({0: lambda record: record.update(type="another"), 1: b"{no json"})
    said = both()
    assert f"its record of library {early} is of another library" in said
    assert "cannot be read" not in said
    assert made_for(early)[-1] and made_for(late) == []  # the later one was never judged
    # The reverse: the earlier one cannot be read, and is the one named.
    rewritten({0: b"{no json", 1: lambda record: record.update(layout="another")})
    said = both()
    assert f"the record of its library {early} cannot be read" in said
    assert "another library" not in said
    for index, data in originals.items():
        (part.root / rows[index]["record"]).write_bytes(data)
    path.write_bytes(kept)
    assert freeze.verify(Path(_merged(job, 1, 8)["out_dir"]))["status"] == "verified"


def test_what_a_check_process_does_not_answer_or_answers_wrongly_is_made_by_the_merge(
    tmp_path, stub, monkeypatch
):
    """Of every three records, what a check process made of one is lost and of one is
    another digest (wherever check processes run; elsewhere each has none or another
    one). The merge writes those records down itself: the job is the job of one host,
    and a record that is not its record file is refused as ever."""
    single = harness.build(tmp_path / "single" / "job", 12)
    job = tmp_path / "merged" / "job"
    part, _ = _share(job, 1, 1)
    tree, take, count = _tree(part), coverage._Window.next, itertools.count()
    how = [None]  # of every record: 0 lost, 1 another digest, 2 as it was made; None: in turn

    def spoiled(self):
        state, made = take(self)
        if self.parse is not shares._recorded:
            return state, made
        turn = next(count) % 3 if how[0] is None else how[0]
        return state, ((), ("0" * 64,), made)[turn]

    monkeypatch.setattr(coverage._Window, "next", spoiled)
    result = _merged(job, 1, 8)
    assert next(count) == 12  # every record of the share was taken once
    assert _comparable(result) == _comparable(single)
    assert _held(job, tree) == tree and freeze.verify(job)["status"] == "verified"
    job.rename(tmp_path / "merged" / "whole")
    # A record that says more than its record file, whatever is made of it beside the check.
    path = part.root / shares.OUTCOME
    outcome = json.loads(path.read_bytes())
    row = [row for row in outcome["libraries"] if _record(part, row).get("logic_file")][0]
    record = coverage._decode(json.loads((part.root / row["record"]).read_bytes()))
    data = json.dumps(coverage._encode(dict(record, more="said"))).encode()
    (part.root / row["record"]).write_bytes(data)
    outcome["files"][row["record"]]["sha256"] = _digest(data)
    path.write_text(json.dumps(outcome))
    for turn in (0, 1, 2):
        how[0] = turn
        assert "its record is not the record file it wrote" in _refusal(job, 1, 8)


def test_writing_a_record_down_again_opens_no_file(tmp_path, stub):
    """What a check process is asked for (``shares._recorded``), made here under a guard:
    the digest its library's record states for its record file, of the record's bytes
    alone. The guard has no file event to check (an open, a listing, a copy, a rename).
    Bytes that are no record give None, the same way."""
    job = tmp_path / "job"
    part, _ = _share(job, 1, 1)
    rows = [row for row in _outcome(part)["libraries"] if _record(part, row).get("written")]
    assert rows
    keyed = {"__items__": [[{"__tuple__": [1, 2]}, "a key that no record file can hold"]]}
    for data, stated in [
        *(
            ((part.root / row["record"]).read_bytes(), _record(part, row)["written"].values())
            for row in rows
        ),
        (b"{no json", [None]),
        (json.dumps(keyed).encode(), [None]),
    ]:
        with guard.LibraryFree() as active:
            made = shares._recorded(data)
        assert made in stated
        assert (active.events, active.accessed, active.violations) == (0, {}, [])


def test_a_claim_that_fails_is_the_build_s_and_no_reason_to_pass_a_share_over(
    tmp_path, stub, monkeypatch
):
    """The check asks the build's budget for the slots of its check processes. A budget
    that gives none fails the build, with what it raised; that is no reason against the
    attempt that was being checked, and no share is named to be built again. A job that
    is cancelled as the merge asks for its slots is cancelled. Nothing is created."""
    job = tmp_path / "job"
    _share(job, 1, 1)
    poolable, slots, asked = coverage.poolable, budget.Budget.slots, []
    monkeypatch.setattr(coverage, "poolable", lambda: True)  # the claim is made on any host

    def no_slot(self, wanted=None, cancelled=None):
        asked.append(wanted)
        raise OSError("no slot")

    def claimed(self, wanted=None, cancelled=None):
        asked.append(wanted)
        return slots(self, wanted, cancelled)

    monkeypatch.setattr(budget.Budget, "slots", no_slot)
    merge = shares.Merge(job, 1)
    said = "the check processes of this merge: OSError: no slot"
    with pytest.raises(RuntimeError, match=said) as failed:
        _merged(job, 1, 8, merge=merge)
    assert type(failed.value) is RuntimeError and type(failed.value.__cause__) is OSError
    # One claim, of no more slots than the build has; no attempt was passed over for it.
    assert len(asked) == 1 and 2 <= asked[0] <= 8
    assert merge.notes == [] and merge._taken is None and not job.exists()
    # The build hands the claim its own flag: cancelled as the merge asks, it ends there.
    del asked[:]
    monkeypatch.setattr(budget.Budget, "slots", claimed)
    merge = shares.Merge(job, 1)
    with pytest.raises(jobs.Cancelled):
        _merged(job, 1, 8, merge=merge, cancelled=lambda: bool(asked))
    assert len(asked) == 1 and merge.notes == [] and merge._taken is None and not job.exists()
    # Neither left anything in the way: with slots to have, the share is merged.
    monkeypatch.setattr(budget.Budget, "slots", slots)
    monkeypatch.setattr(coverage, "poolable", poolable)
    assert freeze.verify(Path(_merged(job, 1, 8)["out_dir"]))["status"] == "verified"


# --- the copy -----------------------------------------------------------------------------------


@pooled
def test_a_share_that_changes_under_a_merge_with_check_processes_ends_it(
    tmp_path, stub, taken, monkeypatch
):
    """Checked whole with check processes beside the check, then two libraries change
    before they are copied: the merge ends on the file of the first of them in plan order,
    with the words of a merge on one slot, and has copied the same files. What it made
    is no job, and holds neither changed file."""
    job = tmp_path / "job"
    part, _ = _share(job, 1, 1)
    tree, libraries = _tree(part), _outcome(part)["libraries"]
    rows = [row for row in libraries if _record(part, row).get("logic_file")]
    # The second and the third library that have a logic file: one is copied before them.
    logic = [
        Path(_record(part, row)["logic_file"]).relative_to(job).as_posix() for row in rows[1:3]
    ]
    kept, make = [(part.tree / name).read_bytes() for name in logic], shares.Merge.make
    before = [row for row in libraries if row["task"] < rows[1]["task"]]
    assert rows[0] in before and rows[1]["task"] < rows[2]["task"]

    def changed(self):
        make(self)
        for name, data in zip(logic, kept):
            (part.tree / name).write_bytes(data + b"# later\n")

    said, left = {}, {}
    for workers in (8, 1):
        monkeypatch.setattr(shares.Merge, "make", changed)
        del taken[:]
        match = f"{re.escape(logic[0])} of share 1 changed while the job was merged: remove"
        with pytest.raises(shares.ShareError, match=match) as refused:
            _merged(job, 1, workers)
        said[workers], left[workers] = str(refused.value), _held(job, tree)
        # What it made is taken for a job by nothing: it has no job record and is not
        # frozen, neither changed file is in it, and neither a merge nor a share goes on.
        assert job.is_dir() and not (job / "zero-shot-job.json").exists()
        assert not (job / logic[0]).exists() and not (job / logic[1]).exists()
        assert freeze.verify(job)["status"] == "not frozen"
        with pytest.raises(shares.ShareError, match="exists"):
            shares.Share(job, 1, 1).reserve()
        # Every library before the refused one is in the job, with the bytes its record states.
        for row in before:
            written = _record(part, row).get("written") or {}
            assert _held(job, written) == written
        # The check had its digests of check processes exactly where the build has slots.
        assert len(taken) == 12 and all(bool(made) == (workers > 1) for _, made in taken)
        monkeypatch.setattr(shares.Merge, "make", make)
        for name, data in zip(logic, kept):
            (part.tree / name).write_bytes(data)
        with pytest.raises(shares.ShareError, match="exists: a job is made once"):
            _merged(job, 1, workers)
        shutil.rmtree(job)
    # The same words, and file for file the same part of a job: the merge copies in plan
    # order, by itself, and nothing after the file it ends on.
    assert said[8] == said[1] and left[8] == left[1]
    assert any(left[8].values()) and not all(left[8].values())
    assert freeze.verify(Path(_merged(job, 1, 8)["out_dir"]))["status"] == "verified"


# --- the session's audit ------------------------------------------------------------------------


@pooled
def test_the_session_audit_of_a_merge_with_check_processes_holds_the_paths_of_one_without(
    tmp_path, monkeypatch
):
    """The driver's own command merges the same shares with check processes and then on
    one slot. Each check process ran under the session guard's rules and is listed in the
    session's audit, complete and without a refusal. The two audits hold the same paths
    of the job and of its shares, and the one with check processes every path of the
    other."""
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
    audits, libraries = [], []
    for workers in ("6", "1"):
        assert driver.main([*common, "--merge-shares", "2", "--workers", workers]) == 0
        assert freeze.verify(out)["status"] == "verified"
        audits.append(json.loads((out / "library-free-audit.json").read_text()))
        libraries.append(
            {
                path.relative_to(out).as_posix(): _digest(path.read_bytes())
                for path in out.glob("*/*")
                if path.is_file()
            }
        )
        out.rename(tmp_path / f"on-{workers}")
    beside, alone = audits
    assert libraries[0] == libraries[1] and libraries[0]
    assert beside["violations"] == alone["violations"] == []
    assert beside["clean"] is alone["clean"] is True
    assert "child_processes" not in alone
    children = beside["child_processes"]
    assert children and all(child["complete"] and not child["violations"] for child in children)
    # What a check process's guard checked is in the session's audit (a new process loads
    # the modules that tell its parser under its guard; a record is written down again
    # without a file, see above). None of it is a path of the job or of its shares: the
    # session holds the ones a merge on one slot holds, and no other.
    here = [{path for path in audit["paths"] if path.startswith(str(tmp_path))} for audit in audits]
    assert here[0] == here[1] and any(str(shares.home(out)) in path for path in here[0])
    # Nor does the merge on one slot open anything, anywhere, that the one with check
    # processes did not (it ran second: what a first use loads is loaded).
    assert set(alone["paths"]) <= set(beside["paths"])
