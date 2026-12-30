# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The freeze of a job whose libraries were built with helpers is read ahead like any other.
The audits of a library's helpers are read with the library's own files, where the plain loop
reads them, while check processes parse the logic files; what the audits say is taken in the
library's turn. The files are the ones the plain loop opens, once and in its order; a refusal
is the plain loop's, at the same library; the freeze is the same bytes.

Real files (the libraries of the fake workers, each with the audits of its helpers beside its
worker's) and real spawned check processes, stated as ``test_job_checks`` states them. No
generator, scorer or GPU.
"""

import collections
import contextlib
import datetime
import hashlib
import json
import multiprocessing
import os
import stat
import tempfile
import types
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import coverage, driver, freeze, guard, helpers, provenance

from . import job_check_cases as cases
from . import parallel_harness as harness
from . import zeroshot_fakes as fakes
from .test_job_checks import FILES, WAIT, _notes, _state, _stating, _thaw, _threads, pooled

ARCH = harness.ARCH
LAYOUTS = ("NN", "NT", "TN", "TT")
MANY = tuple("abcdefghijkl")  # 48 libraries
MX_LABEL = "f8->b8/f32"
MX_MODE = "BLOCK"
PID = 4200  # the helpers of a library are the processes PID + 1, PID + 2, ...
UNACCOUNTED = "a helper's file-read audit is missing or not clean"


@pytest.fixture(autouse=True)
def one_time(monkeypatch):
    """A freeze records when it was made: every freeze of a test is made at one time."""
    when = datetime.datetime(2026, 12, 25, 12, tzinfo=datetime.timezone.utc)

    class Clock(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return when

    clock = types.SimpleNamespace(datetime=Clock, timezone=datetime.timezone)
    monkeypatch.setattr(freeze, "datetime", clock)


@pytest.fixture(autouse=True)
def nothing_left_behind(tmp_path, monkeypatch):
    """Every test ends without a live check process and with nothing stated on its thread."""
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    yield
    assert multiprocessing.active_children() == []
    assert not coverage.stated()
    assert not getattr(coverage._STATED, "beside", False)
    assert not getattr(coverage._STATED, "running", False)


@pytest.fixture
def taken(monkeypatch):
    """Whether each row a freeze with check processes stated judged had the parse of its
    logic file from one, in the rows' order."""
    found, real = [], coverage._Window.made

    def watched(self, future):
        answer = real(self, future)
        found.append(bool(answer))
        return answer

    monkeypatch.setattr(coverage._Window, "made", watched)
    return found


def _name(row):
    return row.get("mx") or f"{row.get('type')} {row.get('layout')}"


def _helped(root, record, count):
    """Make ``record``, as a fake worker returned it, the record of a library built with
    ``count`` helpers: it lists them, the audit of each is beside the worker's, and the
    worker reports having written them. The helpers' audit files, in their order."""
    audit, found = Path(record["file_read_audit"]["file"]), []
    for index in range(1, count + 1):
        found.append(helpers.audit_path(audit, index))
        found[-1].write_text(json.dumps({"clean": True, "violations": [], "pid": PID + index}))
    record["file_read_audit"].update(
        helpers_expected=count,
        helpers=[
            {"helper": index, "exit": 0, "pid": PID + index, "audit": {"file": str(path)}}
            for index, path in enumerate(found, 1)
        ],
        helpers_failed=None,
    )
    stored = next(root / name for name in record["written"] if Path(name).match("record_*.json"))
    stored.write_text(json.dumps({key: record[key] for key in record if key != "written"}))
    for path in (stored, *found):
        record["written"][path.relative_to(root).as_posix()] = provenance.sha256_file(path)
    return found


def _job(tmp_path, labels=("a", "b"), helped=2, mx=False):
    """A job of the fake workers' libraries, the four layouts of each label (``mx``: and two
    MX libraries of the first), with its job record: ``root``, ``result``, ``sha256``, the
    ``names`` of its rows in their order and, for each, the ``files`` its turn reads, in the
    order the plain loop reads them: its logic file, the worker's record and audit, the
    audits of its helpers. ``helped``: how many helpers each library was built with, or
    ``{row: how many}`` for the rows that had any."""
    root = (tmp_path / "job").resolve()
    work = fakes.worker()
    records = [work(ARCH, label, layout, root, [], {}) for label in labels for layout in LAYOUTS]
    if mx:
        case = f"{labels[0]} {{}} {MX_MODE}+{MX_MODE} column/column"
        plans = [{"case": case.format(layout), "base": False} for layout in ("TN", "TT")]
        records += [
            work(ARCH, labels[0], plan["case"].split(" ")[1], root, [], {"mx": plan})
            for plan in plans
        ]
    rows, files = [], {}
    for record in records:
        row = driver._summary(record)
        count = helped.get(_name(row), 0) if isinstance(helped, dict) else helped
        audits = _helped(root, record, count) if count else []
        rows.append(row)
        own = [Path(record["logic_file"])]
        own += [root / name for name in record["written"] if Path(name).match("record_*.json")]
        own.append(Path(record["file_read_audit"]["file"]))
        files[_name(row)] = [path.relative_to(root).as_posix() for path in (*own, *audits)]
    result = {
        "arch": ARCH,
        "libraries": [row for row in rows if not row["mx"]],
        "mx_libraries": [row for row in rows if row["mx"]],
        "written": {name: sha for record in records for name, sha in record["written"].items()},
        "coverage": {"passes": True, "reasons": []},
    }
    data = (json.dumps(result, indent=1) + "\n").encode()
    (root / freeze.JOB).write_bytes(data)
    return types.SimpleNamespace(
        root=root,
        result=result,
        sha256=hashlib.sha256(data).hexdigest(),
        names=[_name(row) for row in rows],
        files=files,
    )


def _frozen(job, workers):
    """``(outcome, freeze files, modes)`` of freezing the job with the check processes
    ``workers`` states (None: nothing is stated)."""
    with _stating(workers):
        return freeze.freeze(job.root, job.result, job.sha256), *_state(job.root)


def _refused(job, workers):
    """Why the job's freeze is refused; nothing may be written or made read-only."""
    before = _state(job.root)
    with _stating(workers), pytest.raises(freeze.FreezeError) as refused:
        freeze.freeze(job.root, job.result, job.sha256)
    assert _state(job.root) == before and not before[0]
    return str(refused.value)


class _Watch(guard.LibraryFree):
    """A session guard over a test's directory that also keeps what this process does with
    a job, as it happens: ``("open", name)`` for every open of a file of the job, by its
    name there, and ``("judged", row)`` when a row is reconciled."""

    def __init__(self, work_dir, root):
        super().__init__(denied_roots=[str(work_dir / "denied")], allowed_roots=[str(work_dir)])
        self.inside, self.seen = str(root) + os.sep, []

    def _hook(self, event, args):
        path = guard._path(args[0]) if event == "open" and args else None
        if path is not None and os.path.abspath(path).startswith(self.inside):
            self.seen.append(("open", os.path.abspath(path)[len(self.inside) :]))
        super()._hook(event, args)


@contextlib.contextmanager
def _watched(tmp_path, job, monkeypatch):
    """Within the block this process is watched (``_Watch``)."""
    active, real = _Watch(tmp_path, job.root), freeze._reconcile

    def reconcile(root, row, read=None, made=()):
        active.seen.append(("judged", _name(row)))
        return real(root, row, read, made)

    with monkeypatch.context() as patched, active:
        patched.setattr(freeze, "_reconcile", reconcile)
        yield active


def _opens(active):
    return [name for what, name in active.seen if what == "open"]


def _judged(active):
    return [name for what, name in active.seen if what == "judged"]


def _turns(job, names, count):
    """What a loop that reads ``count`` rows ahead of the row it judges does with the rows
    ``names``: the files of each as it is read, each row's judgement in its turn."""
    found, read = [], collections.deque()
    for name in names:
        found += [("open", path) for path in job.files[name]]
        read.append(name)
        if len(read) == count:
            found.append(("judged", read.popleft()))
    return found + [("judged", name) for name in read]


def _parses(notes):
    """``{process: how many logic files it parsed}`` since this was last asked."""
    found = {int(note.name): note.stat().st_size for note in notes.iterdir()}
    for note in notes.iterdir():
        note.unlink()
    return found


def _noting(tmp_path, monkeypatch):
    """Every parse of a logic file is noted from now on, by the process that makes it."""
    notes = _notes(tmp_path)
    monkeypatch.setattr(freeze, "_solutions_in", cases.solutions)
    cases.steer(monkeypatch, {"notes": str(notes)})
    return notes


# --- parsed beside the loop ----------------------------------------------------------------


@pooled
def test_the_logic_files_of_a_job_built_with_helpers_are_parsed_by_check_processes(
    tmp_path, monkeypatch, taken
):
    job = _job(tmp_path, MANY)  # every library was built with two helpers
    count, notes = len(job.names), _noting(tmp_path, monkeypatch)
    plain = _frozen(job, None)
    assert plain[0]["status"] == "frozen" and plain[0]["libraries"] == count == 48
    assert _parses(notes) == {os.getpid(): count}
    sealed = json.loads(plain[1][freeze.RECORD])["records"]
    assert sum(".helper-" in name for name in sealed) == 2 * count
    for workers in (2, 5):
        _thaw(job.root)
        with fakes.session(tmp_path) as active:
            assert _frozen(job, workers) == plain
        assert freeze.verify(job.root)["status"] == "verified"
        found = _parses(notes)
        here = found.pop(os.getpid(), 0)
        assert here == 0, f"{here} of {count} logic files were parsed in the freeze's own process"
        assert sum(found.values()) == count and 1 <= len(found) <= workers
        # Every check process reported all it opened, and none of them a file of the job.
        assert not active.violations
        assert active.children and all(child["complete"] for child in active.children.values())
        assert {active.accessed.get(str(job.root / name)) for name in sealed} == {2}
    assert taken == [True] * (2 * count)


@pooled
def test_a_freeze_of_base_and_mx_libraries_built_with_helpers_is_the_same_bytes(
    tmp_path, monkeypatch
):
    job = _job(tmp_path, (MX_LABEL,), mx=True)
    notes, states = _noting(tmp_path, monkeypatch), []
    for workers in (None, 1, 2, 6):
        states.append(_frozen(job, workers))
        assert freeze.verify(job.root)["status"] == "verified"
        found = _parses(notes)
        if workers in (None, 1):
            assert found == {os.getpid(): 6}
        else:
            assert os.getpid() not in found and sum(found.values()) == 6
        _thaw(job.root)
    assert states[0][0]["status"] == "frozen" and states[0][1].keys() == set(FILES)
    assert all(state == states[0] for state in states[1:])
    frozen = json.loads(states[0][1][freeze.RECORD])
    assert len(frozen["published"]) == 4 and len(frozen["mx_published"]) == 2
    assert [item["mx"] for item in frozen["mx_published"]] == job.names[4:]
    assert sum(".helper-" in name for name in frozen["records"]) == 12


@pooled
def test_a_build_with_helpers_under_the_command_line_has_its_freeze_parsed_beside(
    tmp_path, monkeypatch, taken
):
    pytest.importorskip("numpy")
    from .test_helpers import GUARDED
    from .test_helpers import _job as stubbed
    from .test_helpers import _saved

    fakes.machine(monkeypatch)
    stubbed(monkeypatch)  # the driver's real worker and real helper processes, a stub synthesis
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    # A build that is not the command line's states nothing: its freeze is the plain loop.
    plain = driver.build_all(ARCH, tmp_path / "plain", workers=6, helpers=2, **GUARDED)
    assert plain["freeze"]["status"] == "frozen" and taken == []
    with coverage.beside():
        beside = driver.build_all(ARCH, tmp_path / "beside", workers=6, helpers=2, **GUARDED)
    # The command line's: each of the four libraries lists the two helpers its worker had,
    # and the logic file of each was parsed by a check process.
    assert beside["freeze"]["status"] == "frozen" and taken == [True] * 4
    assert beside["verdict"] == plain["verdict"] and not coverage.stated()
    for name in ("plain", "beside"):
        sealed = json.loads((tmp_path / name / freeze.RECORD).read_text())["records"]
        assert sum(".helper-" in record for record in sealed) == 8
        assert freeze.verify(tmp_path / name)["status"] == "verified"
    assert _saved(tmp_path / "plain") == _saved(tmp_path / "beside")


# --- the files, in the plain loop's order --------------------------------------------------


@pooled
def test_the_files_are_opened_once_and_in_the_plain_loop_s_order_while_read_ahead(
    tmp_path, monkeypatch, taken
):
    helped = {"a NT": 1, "a TN": 2, "b NN": 1, "b TT": 3}  # and four rows without helpers
    job = _job(tmp_path, helped=helped)
    names = job.names
    assert names == [f"{label} {layout}" for label in ("a", "b") for layout in LAYOUTS]
    # ``_reconcile`` alone, row by row: a row's logic file, the worker's record and audit,
    # then the audit of each of its helpers.
    with _watched(tmp_path, job, monkeypatch) as alone:
        entries = [freeze._reconcile(job.root, row) for row in job.result["libraries"]]
    order = _opens(alone)
    assert order == [path for name in names for path in job.files[name]]
    assert len(order) == len(set(order)) == 8 * 3 + 7
    with _watched(tmp_path, job, monkeypatch) as plain:
        frozen = _frozen(job, None)
    assert _opens(plain)[: len(order)] == order
    assert json.loads(frozen[1][freeze.RECORD])["published"] == entries
    _thaw(job.root)
    with _watched(tmp_path, job, monkeypatch) as ahead:
        assert _frozen(job, 3) == frozen
    # With three check processes this process opens the same files as often and in the same
    # order, the helpers' audits where the plain loop opens them ...
    assert _opens(ahead) == _opens(plain)
    assert not ahead.violations
    assert [ahead.accessed.get(str(job.root / name)) for name in order] == [
        plain.accessed.get(str(job.root / name)) for name in order
    ]
    assert not [path for path in ahead.accessed if path.startswith("/proc/self/fd")]
    assert ahead.children and all(child["complete"] for child in ahead.children.values())
    # ... while it reads three rows ahead of the row it judges, past the rows with helpers,
    # and every logic file is parsed by a check process.
    loop = len(order) + len(names)
    assert ahead.seen[:loop] == _turns(job, names, 3)
    assert taken == [True] * 8


@pooled
def test_a_refused_freeze_of_a_job_built_with_helpers_has_read_one_row_per_process_more(
    tmp_path, monkeypatch
):
    job = _job(tmp_path)  # eight rows, two helpers each
    names = job.names
    stored = job.root / job.files["a NT"][1]
    record = json.loads(stored.read_text())
    stored.write_text(json.dumps(dict(record, kernels=record["kernels"][:-1])))
    found = {}
    for workers in (None, 3, 8):
        with _watched(tmp_path, job, monkeypatch) as active:
            found[workers] = _refused(job, workers), _opens(active), _judged(active)
        assert not active.violations
    reason = "a NT: the kernel counts of the row, the worker record and its kernel list differ"
    # The second row is refused when it is judged. The plain loop has read two rows by then;
    # with check processes the rows a process each could be parsing have been read, each
    # with the audits of its helpers, and none after them.
    for workers, rows in ((None, 2), (3, 4), (8, 8)):
        opened = [path for name in names[:rows] for path in job.files[name]]
        assert found[workers] == (reason, opened, names[:2]), workers


# --- a helper that is not accounted for ----------------------------------------------------


def _damaged(path, kind):
    """Change a helper's audit, after its worker returned, in a way the freeze refuses."""
    stored = json.loads(path.read_text())
    if kind == "missing":
        path.unlink()
    elif kind == "not clean":
        path.write_text(json.dumps(dict(stored, clean=False)))
    elif kind == "with a refusal":
        path.write_text(json.dumps(dict(stored, violations=[{"path": "/elsewhere"}])))
    elif kind == "of another process":
        path.write_text(json.dumps(dict(stored, pid=stored["pid"] + 1)))
    elif kind == "unreadable":
        path.write_text("{")
    else:
        path.write_bytes(b"\xff\xfe" + path.read_bytes())  # "not text"


@pooled
@pytest.mark.parametrize(
    "kind",
    ["missing", "not clean", "with a refusal", "of another process", "unreadable", "not text"],
)
def test_a_helper_that_is_not_accounted_for_is_refused_at_its_library_s_turn(
    tmp_path, monkeypatch, taken, kind
):
    job = _job(tmp_path)  # eight rows, two helpers each
    names = job.names
    _damaged(job.root / job.files["a TN"][3], kind)  # the first helper of the third row
    found = []
    for workers in (None, 3, 8):
        with _watched(tmp_path, job, monkeypatch) as active:
            found.append((_refused(job, workers), _opens(active), _judged(active)))
        assert not active.violations
    # The plain loop refuses the third row when it is judged: it has read the two rows
    # before it, and of the third its own files and the audit of its first helper.
    opened = [path for name in names[:2] for path in job.files[name]] + job.files["a TN"][:4]
    assert found[0] == (f"a TN: {UNACCOUNTED}", opened, names[:3])
    # With check processes: the same refusal, in the third row's turn, of the same files in
    # the same order. No row after it is read, however many processes could parse one.
    assert found[1] == found[0] and found[2] == found[0]
    # The two rows before it were parsed by check processes, each time.
    assert taken == [True] * 4


@pooled
@pytest.mark.parametrize("kind", ["a helper's row", "the audit"])
def test_an_error_of_asking_after_the_helpers_is_the_same_error_in_the_same_turn(
    tmp_path, monkeypatch, taken, kind
):
    job = _job(tmp_path)
    names = job.names
    stored = job.root / job.files["a TN"][1]
    record = json.loads(stored.read_text())
    if kind == "a helper's row":
        record["file_read_audit"]["helpers"][1]["audit"] = "none"  # asked for its file
    else:
        record["file_read_audit"] = 5  # asked whether it lists helpers
    stored.write_text(json.dumps(record))
    found = []
    for workers in (None, 3):
        raised = pytest.raises((AttributeError, TypeError))
        with _watched(tmp_path, job, monkeypatch) as active, _stating(workers), raised as error:
            freeze.freeze(job.root, job.result, job.sha256)
        assert not any((job.root / name).exists() for name in FILES)
        found.append((type(error.value), str(error.value), _opens(active), _judged(active)))
    # No refusal of the freeze: the error itself, raised when the third row is judged, after
    # the same reads (the audit of a first helper that is listed as it should be).
    read = 4 if kind == "a helper's row" else 3
    opened = [path for name in names[:2] for path in job.files[name]] + job.files["a TN"][:read]
    assert found[0][1] and found[0][2:] == (opened, names[:3])
    assert found[1] == found[0]
    assert taken == [True, True]


@pooled
def test_a_helper_s_audit_changed_after_it_was_read_ahead_is_not_sealed(tmp_path, monkeypatch):
    job = _job(tmp_path)
    helper = job.root / job.files["a TN"][3]  # the first helper of the third row
    kept, edited = tmp_path / "kept.json", tmp_path / "edited.json"
    kept.write_bytes(helper.read_bytes())
    edited.write_text(json.dumps(dict(json.loads(kept.read_text()), clean=False)))
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)
    cases.steer(monkeypatch, {"judged": {"a NN": [[str(edited), str(helper)]]}})
    # Without check processes the third row is read when the second has been judged: the
    # audit is read as it was changed while the first was judged, and the row is refused.
    assert _refused(job, None) == f"a TN: {UNACCOUNTED}"
    # With three check processes it had been read by then, and was clean. The audit about
    # to be sealed is not the one the worker wrote: the freeze is refused all the same.
    helper.write_bytes(kept.read_bytes())
    name = helper.relative_to(job.root).as_posix()
    assert _refused(job, 3) == f"{name}: not the bytes its worker wrote"


# --- what could keep a reader waiting ------------------------------------------------------


@pooled
def test_a_helper_s_audit_that_is_no_regular_file_is_read_in_its_library_s_turn(
    tmp_path, monkeypatch, taken
):
    job = _job(tmp_path)
    names, row = job.names, job.files["b NN"]  # the fifth row
    helper = job.root / row[3]
    helper.unlink()
    helper.mkdir()
    serial = _refused(job, None)
    assert serial == f"b NN: {UNACCOUNTED}"
    with _watched(tmp_path, job, monkeypatch) as active:
        assert _refused(job, 3) == serial
    # The four rows before it were read ahead and parsed by check processes. Its own
    # reading stopped at what is no regular file: it was read once more in its turn, by
    # the plain statements, when no check process was left; no row after it was read.
    before = [path for name in names[:4] for path in job.files[name]]
    assert _opens(active) == before + row[:4] + row[:4]
    assert _judged(active) == names[:5] and taken == [True] * 4
    assert active.children and all(child["complete"] for child in active.children.values())


@pooled
def test_a_helper_s_audit_that_is_a_link_to_a_check_process_s_pipe_is_read_as_without_one(
    tmp_path, monkeypatch, taken
):
    job = _job(tmp_path)
    helper = job.root / job.files["b NN"][3]  # the first helper of the fifth row
    start, linked, found = coverage._Window.start, [], {}

    def started(self):
        start(self)
        if self.pool is not None and not linked:
            # The check processes run: the audit becomes a link to the pipe on which this
            # process waits for the first of them to end. Reading it would wait too.
            linked.append(next(iter(self.started.values())).sentinel)
            helper.unlink()
            helper.symlink_to(f"/proc/self/fd/{linked[0]}")

    def refused(workers):  # the job holds a link that names nothing: only the freeze reads it
        with _stating(workers), pytest.raises(freeze.FreezeError) as error:
            freeze.freeze(job.root, job.result, job.sha256)
        assert not any((job.root / name).exists() for name in FILES)
        return str(error.value)

    def frozen():
        found["refusal"] = refused(3)

    monkeypatch.setattr(coverage._Window, "start", started)
    with _threads(frozen) as (thread,):
        thread.start()
        thread.join(WAIT)
        assert not thread.is_alive(), "the freeze waits for its own check process"
    monkeypatch.setattr(coverage._Window, "start", start)
    # The four rows before it were parsed by check processes. The row itself was read in
    # its turn, when no check process was left: the audit names no open file.
    assert linked and taken == [True] * 4
    try:
        left = stat.S_ISFIFO(os.fstat(linked[0]).st_mode)
    except OSError:
        left = False
    assert not left  # the pipe is not left open
    # Without check processes the audit names a descriptor that never is one: the same
    # refusal.
    helper.unlink()
    helper.symlink_to("/proc/self/fd/999999999")
    serial = refused(None)
    assert serial == f"b NN: {UNACCOUNTED}" and found["refusal"] == serial


def _outcome(call):
    try:
        return call()
    except Exception as error:  # noqa: BLE001 - compared with another call's
        return type(error), str(error)


def test_a_helper_s_audit_is_read_ahead_as_the_plain_loop_reads_it(tmp_path):
    owner, helper = tmp_path / "a_NN.json", tmp_path / "a_NN.helper-1.json"
    listed = {"helper": 1, "exit": 0, "pid": PID, "audit": {"file": str(helper)}}
    audit = {"file": str(owner), "helpers_expected": 1, "helpers": [listed]}
    clean = json.dumps({"clean": True, "violations": [], "pid": PID}).encode()
    contents = {
        None: clean,
        "the audit of helper 1 is not clean": clean.replace(b"true", b"false"),
        "the audit of helper 1 is of another process": clean.replace(b"4200", b"4201"),
        "helper 1 has no readable audit a_NN.helper-1.json": b"\xff" + clean,
    }
    contents = [*contents.items(), (None, clean.replace(b", ", b",\r\n")), (None, b"\n" + clean)]
    for reason, data in contents:
        helper.write_bytes(data)
        # The text, or the error, of ``read_text``; and what the audit says of the helper.
        assert _outcome(lambda: freeze._text_of(helper)) == _outcome(helper.read_text)
        assert helpers.unaccounted(audit, owner) == reason
        assert helpers.unaccounted(audit, owner, freeze._text_of) == reason
        assert helpers.unaccounted(audit, text=freeze._text_of) == reason
    helper.unlink()
    assert _outcome(lambda: freeze._text_of(helper)) == _outcome(helper.read_text)
    assert _outcome(helper.read_text)[0] is FileNotFoundError
    missing = "helper 1 has no readable audit a_NN.helper-1.json"
    assert helpers.unaccounted(audit, owner, freeze._text_of) == missing
    assert helpers.unaccounted(audit, owner) == missing
    # A pipe nobody writes to, a link to it, a directory: none is read, and none waited
    # for. That is the loop's to see, where an error of a read is the helper's.
    pipe = tmp_path / "pipe"
    os.mkfifo(pipe)
    for other in ("pipe", "link", "directory"):
        if other == "link":
            helper.symlink_to(pipe)
        elif other == "directory":
            helper.mkdir()
        with pytest.raises(freeze._Other):
            freeze._text_of(pipe if other == "pipe" else helper)
        if other != "pipe":
            with pytest.raises(freeze._Other):
                helpers.unaccounted(audit, owner, freeze._text_of)
        if other == "link":
            helper.unlink()
        elif other == "directory":
            helper.rmdir()
