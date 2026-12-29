# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""The merge of a job's shares with check processes beside it is the merge without them.

Where a build states check processes (``coverage.checking``, as the driver's command line
does), they read and hash the files of the shares, decode their records and copy the
libraries (``shares._read``, ``shares._copy``); the merge takes every file, record and
library in the order it always did and decides. The job, the refusals and their order, and
what exists after a refusal of the check are the ones of a merge that does everything itself.
"""

import concurrent.futures
import hashlib
import itertools
import json
import multiprocessing
import re
import shutil
import sys
import time
from pathlib import Path

import pytest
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

WAIT = 120  # seconds a test waits for a check process before it fails
# Check processes are started only on such a Python and with pipes of the usual size; the
# merge is the plain one elsewhere, and what a test says of the processes is skipped.
pooled = pytest.mark.skipif(
    sys.version_info < coverage.POOLED_PYTHON or coverage._pipe_bytes() < coverage.PIPE_BYTES,
    reason="no check process is started on a Python older than 3.12 or with small pipes",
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
def made(monkeypatch):
    """``[what was asked, whether its check process made it]`` of every item a merge
    handed a check process, in the order it took them."""
    found, real = [], coverage._Window.made

    def watched(self, future):
        answer = real(self, future)
        if future is not None:
            found.append([self.parse.__name__, bool(answer)])
        return answer

    monkeypatch.setattr(coverage._Window, "made", watched)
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


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tree(part):
    """``{name in the job: sha256}`` of every file of the tree of a share."""
    return {
        path.relative_to(part.tree).as_posix(): _digest(path)
        for path in sorted(part.tree.rglob("*"))
        if path.is_file()
    }


def _taken(job, names):
    """``{name: sha256}`` of the files ``names`` as the job holds them (None: it has none)."""
    return {name: _digest(job / name) if (job / name).is_file() else None for name in names}


def _published(part):
    """``{name in the job: sha256}`` of every file the libraries of a share wrote."""
    return {
        name: sha256
        for row in _outcome(part)["libraries"]
        for name, sha256 in _record(part, row)["written"].items()
    }


def _refusal(job, of, workers):
    """What a merge that must be refused says; it has created nothing."""
    with pytest.raises(shares.ShareError) as refused:
        _merged(job, of, workers)
    assert not job.exists()
    return str(refused.value)


@pooled
def test_a_merge_is_the_same_job_on_one_slot_and_with_check_processes(tmp_path, stub, made, pools):
    single = harness.build(tmp_path / "single" / "job", 12)
    job = tmp_path / "merged" / "job"
    parts = [_share(job, share, 2)[0] for share in (1, 2)]
    trees = {name: sha256 for part in parts for name, sha256 in _tree(part).items()}
    stated = {name: sha256 for part in parts for name, sha256 in _published(part).items()}
    assert stated.items() <= trees.items()
    found = {}
    for workers in (1, 2, 6):
        del made[:], pools[:]
        result = _merged(job, 2, workers)
        assert freeze.verify(job)["status"] == "verified"
        found[workers] = (_comparable(result), _taken(job, trees), list(made), list(pools))
        # A job is made once: this one is moved out of the way of the next merge.
        job.rename(tmp_path / "merged" / f"on-{workers}")
    # The job of one host, whatever read, decoded and copied; and every file of the
    # shares' trees is in the job with the bytes its share holds.
    for workers in found:
        assert found[workers][0] == _comparable(single), workers
        assert found[workers][1] == trees, workers
    # One slot states no check process: the merge read and copied everything itself.
    assert found[1][2] == [] and found[1][3] == []
    for workers in (2, 6):
        sizes = found[workers][3]
        asked = [item for item in found[workers][2] if item[0] in ("_read", "_copy")]
        # Every chunk of files and every record that was read ahead, and every library
        # that was copied, was a check process's: a record is an item of its own.
        assert all(beside for _, beside in asked)
        assert sum(name == "_copy" for name, _ in asked) >= 12
        assert sum(name == "_read" for name, _ in asked) >= 12
        # Never more check processes than the build has slots.
        assert sizes and max(sizes) <= workers, sizes


@pooled
def test_the_first_changed_library_in_plan_order_ends_the_merge_whatever_ended_first(
    tmp_path, stub, monkeypatch
):
    """Two libraries change after the check. The check process of the later one has ended
    before the earlier one is taken: the merge still ends on the earlier one's file, with
    the words of a merge without check processes, and neither changed file is in the job."""
    job = tmp_path / "job"
    part, _ = _share(job, 1, 1)
    rows = [row for row in _outcome(part)["libraries"] if _record(part, row).get("logic_file")]
    early, late = rows[0], rows[1]
    assert 0 < late["task"] - early["task"] < 8  # the later one is copied ahead
    logic = [Path(_record(part, row)["logic_file"]).relative_to(job).as_posix() for row in rows[:2]]
    keys = [frozenset(_record(part, row)["written"]) for row in (early, late)]
    kept = [(part.tree / name).read_bytes() for name in logic]
    make, hand, take = shares.Merge.make, coverage._Window.hand, coverage._Window.made
    futures, waited = {}, []

    def changed(self):
        make(self)
        for name, data in zip(logic, kept):
            (part.tree / name).write_bytes(data + b"# later\n")

    def handed(self, data):
        future = hand(self, data)
        if self.parse is shares._copy and data is not None:
            futures[frozenset(name for name, _ in data[5])] = future
        return future

    def taken(self, future):
        if future is not None and future is futures.get(keys[0]):
            later, deadline = futures[keys[1]], time.monotonic() + WAIT
            while not later.done() and time.monotonic() < deadline:
                time.sleep(0.01)
            waited.append(later.done())
        return take(self, future)

    monkeypatch.setattr(shares.Merge, "make", changed)
    monkeypatch.setattr(coverage._Window, "hand", handed)
    monkeypatch.setattr(coverage._Window, "made", taken)
    said = f"{re.escape(logic[0])} of share 1 changed while the job was merged: remove"
    with pytest.raises(shares.ShareError, match=said) as beside:
        _merged(job, 1, 8)
    assert waited == [True]
    # What it made is no job, and holds neither file with bytes its record does not state.
    assert job.is_dir() and not (job / "zero-shot-job.json").exists()
    assert not (job / logic[0]).exists() and not (job / logic[1]).exists()
    assert freeze.verify(job)["status"] == "not frozen"
    # Every library before the refused one is in the job whole, as without check processes.
    stated = _published(part)
    before = [row for row in _outcome(part)["libraries"] if row["task"] < early["task"]]
    for row in before:
        names = _record(part, row)["written"]
        assert _taken(job, names) == {name: stated[name] for name in names}
    # Without check processes: the same words, and the same two files left out.
    shutil.rmtree(job)
    for name, data in zip(logic, kept):
        (part.tree / name).write_bytes(data)
    with pytest.raises(shares.ShareError, match=said) as alone:
        _merged(job, 1, 1)
    assert str(alone.value) == str(beside.value)
    assert not (job / logic[0]).exists() and not (job / logic[1]).exists()
    # As it was, the share is merged.
    shutil.rmtree(job)
    monkeypatch.setattr(shares.Merge, "make", make)
    for name, data in zip(logic, kept):
        (part.tree / name).write_bytes(data)
    assert freeze.verify(Path(_merged(job, 1, 8)["out_dir"]))["status"] == "verified"


def test_the_first_refusal_of_the_check_is_the_one_of_a_merge_without_check_processes(
    tmp_path, stub
):
    """Two files, then two records, of one share are not what its outcome and its plan
    state. With and without check processes the merge names the same one, the first in the
    order the check has always had, and creates nothing."""
    job = tmp_path / "job"
    part, _ = _share(job, 1, 1)
    path = part.root / shares.OUTCOME
    kept = path.read_bytes()
    rows = [row for row in json.loads(kept)["libraries"] if _record(part, row).get("logic_file")]
    # Two files of two libraries with other bytes: the first by its name.
    files = [Path(_record(part, row)["logic_file"]).relative_to(job).as_posix() for row in rows[:2]]
    bytes_of = {name: (part.tree / name).read_bytes() for name in files}
    for name, data in bytes_of.items():
        (part.tree / name).write_bytes(data + b"# other\n")
    said = {workers: _refusal(job, 1, workers) for workers in (1, 8)}
    assert said[1] == said[8]
    assert (
        f"{min(_in(part, name) for name in files)} is not the bytes its outcome states" in said[1]
    )
    for name, data in bytes_of.items():
        (part.tree / name).write_bytes(data)
    # Two records, each listed with the digest of what it now holds: the earlier one in
    # plan order is of another library, the later one is no JSON.
    outcome = json.loads(kept)
    for row, data in ((rows[0], None), (rows[1], b"{no json")):
        copy = part.root / row["record"]
        if data is None:
            record = dict(coverage._decode(json.loads(copy.read_bytes())), type="another")
            data = json.dumps(coverage._encode(record)).encode()
        copy.write_bytes(data)
        outcome["files"][row["record"]]["sha256"] = hashlib.sha256(data).hexdigest()
    path.write_text(json.dumps(outcome))
    assert rows[0]["task"] < rows[1]["task"]
    said = {workers: _refusal(job, 1, workers) for workers in (1, 8)}
    assert said[1] == said[8]
    assert f"its record of library {rows[0]['task']} is of another library" in said[1]
    assert "cannot be read" not in said[1]


@pooled
def test_what_a_check_process_did_not_answer_is_made_by_the_merge_itself(
    tmp_path, stub, monkeypatch
):
    """Every other answer of a check process is lost after its process has ended: the
    merge reads those files itself, and takes what such a process copied only where the
    job holds the bytes stated for it. A file that was not written whole ends the merge."""
    single = harness.build(tmp_path / "single" / "job", 12)
    job = tmp_path / "merged" / "job"
    part, _ = _share(job, 1, 1)
    take, count = coverage._Window.next, itertools.count()

    def lost(self):
        state, answer = take(self)
        return state, (() if next(count) % 2 else answer)

    monkeypatch.setattr(coverage._Window, "next", lost)
    result = _merged(job, 1, 8)
    assert next(count) > 12  # answers of both loops were lost
    assert _comparable(result) == _comparable(single)
    assert _taken(job, _tree(part)) == _tree(part) and freeze.verify(job)["status"] == "verified"
    job.rename(tmp_path / "merged" / "whole")
    # The first library a check process copied is not heard of, and one of its files is
    # cut short before the merge looks.
    cut = []

    def partial(self):
        state, answer = take(self)
        if self.parse is shares._copy and answer and not cut:
            cut.append(state[2][5][0][0])
            (job / cut[0]).write_bytes(b"")
            return state, ()
        return state, answer

    monkeypatch.setattr(coverage._Window, "next", partial)
    with pytest.raises(shares.ShareError, match="was not written whole by a process of") as said:
        _merged(job, 1, 8)
    assert cut and str(said.value).startswith(f"{cut[0]} was not written whole")
    assert (job / cut[0]).read_bytes() == b"" and not (job / "zero-shot-job.json").exists()


@pooled
def test_the_session_audit_of_a_merge_with_check_processes_holds_the_paths_of_one_without(
    tmp_path, monkeypatch
):
    """The driver's own command merges the same shares with check processes and then on
    one slot. Each check process ran under the session guard's rules, is listed in the
    session's audit, complete and without a refusal, and what it opened is counted there:
    the audit holds every path of the merge that did everything itself, and no other path
    of the job or of its shares."""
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
            {p.relative_to(out).as_posix(): _digest(p) for p in out.glob("*/*") if p.is_file()}
        )
        out.rename(tmp_path / f"on-{workers}")
    beside, alone = audits
    assert copies[0] == copies[1] and copies[0]
    assert beside["violations"] == alone["violations"] == []
    assert beside["library_free"] is alone["library_free"] is True
    assert "child_processes" not in alone
    children = beside["child_processes"]
    assert children and all(child["complete"] and not child["violations"] for child in children)
    more = set(beside["paths"]) - set(alone["paths"])
    assert set(alone["paths"]) <= set(beside["paths"])
    assert not sorted(path for path in more if path.startswith(str(tmp_path)))
