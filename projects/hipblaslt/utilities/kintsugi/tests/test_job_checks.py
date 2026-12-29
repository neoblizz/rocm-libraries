# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A job's gate and freeze check the libraries' files in any number of worker processes with
the result of one: the freeze files byte for byte for the same job, record and time, every
refusal with its text, and the first one in the libraries' order.

Real spawned check processes (``job_check_cases``) on jobs of the stub harness
(``parallel_harness``) and of the fake workers. Where the order of events matters the test
fixes it from this process: a check waits for a marker that is noted when an answer has
arrived here, when this process has read some, or when the job's flag is read as cancelled.
Failures that real processes do not produce on demand come from a scripted pool. No
generator, scorer or GPU.
"""

import concurrent.futures
import contextlib
import datetime
import hashlib
import json
import multiprocessing
import os
import pickle
import stat
import tempfile
import threading
import time
import types
from concurrent.futures import Future
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

import pytest
import yaml
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import budget as budget_module
from kintsugi.advisor.zeroshot import coverage, discovery, driver, freeze, mx
from kintsugi.advisor.zeroshot import stages as stages_module

from . import job_check_cases as cases
from . import parallel_harness as harness
from . import zeroshot_fakes as fakes

ARCH = harness.ARCH
FILES = (freeze.LIST, freeze.RECORD, freeze.MARK)
LABELS = ("a", harness.REFUSE_ALL, "b")  # 12 libraries; every "refused" one fails
LAYOUTS = ("NN", "NT", "TN", "TT")
DIED = "not checked: a check process died or could not start"
LOST = "not checked: 2 CPU slots stay held for calls whose end could not be confirmed"
MX_LABEL = "f8->bf16/f32"
MX_MODE = "BLOCK"  # a block scale mode, to the stubbed catalog below
WAIT = 60  # seconds a test waits for a thread before it fails
SUBMIT = discovery.Probes.submit
WAIT_FOR = concurrent.futures.wait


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
    """Every test ends without a live check process and without a journal directory of one."""
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    yield
    assert multiprocessing.active_children() == []
    assert list(scratch.glob("kintsugi-probes-*")) == [] == list(scratch.glob("kintsugi-checks-*"))
    # No check gave up waiting for its marker: no order of events went unobserved.
    assert list(tmp_path.rglob(f"*{cases.MISSED}")) == []


@pytest.fixture
def machine(monkeypatch):
    """A machine with 8 usable CPUs, plenty of memory and descriptors and no operator or Slurm
    setting."""
    monkeypatch.setattr(budget_module, "_available", lambda: 8)
    monkeypatch.setattr(budget_module, "_memory_mb", lambda environ: 1 << 20)
    monkeypatch.setattr(budget_module, "_files", lambda: None)
    for name in (budget_module.LIMIT_VARIABLE, budget_module.WORKER_MEMORY_VARIABLE):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("SLURM_JOB_ID", raising=False)


@pytest.fixture
def grants(monkeypatch):
    """Every claim of a budget's slots: ``[wanted, granted, held meanwhile, held after]``."""
    found, slots = [], budget_module.Budget.slots

    @contextlib.contextmanager
    def watched(self, wanted=None, cancelled=None):
        claim = [wanted]
        found.append(claim)
        try:
            with slots(self, wanted, cancelled) as count:
                claim += [count, self._used]
                yield count
        finally:
            claim.append(self._used)

    monkeypatch.setattr(budget_module.Budget, "slots", watched)
    return found


def _checked(workers, function, calls, files=()):
    """``[function(*call) for call in calls]`` as a loop over a job's libraries makes them:
    ahead in ``workers`` processes, or where ``coverage.checking`` states for None."""
    calls = list(calls)
    paths = dict(zip(map(id, calls), files))
    stated = coverage.checking(workers) if workers is not None else contextlib.nullcontext()
    with stated:
        check = coverage.ahead(function, lambda: calls, file=lambda call: paths.get(id(call)))
    return [check(*call) for call in calls]


def _job(tmp_path, monkeypatch, labels=("a", "b"), failures=None, workers=4, name="job"):
    """``(root, result)`` of a job of the stub harness, built by real library workers."""
    harness.install(monkeypatch, labels)
    harness.steer(monkeypatch, 0, failures)
    result = harness.build(tmp_path / name / "job", workers)
    return Path(result["out_dir"]), result


def _thaw(root):
    """Undo the freeze of a test's own job: writable again, without the freeze files."""
    for path in [root, *root.rglob("*")]:
        path.chmod(path.stat().st_mode | stat.S_IWUSR)
    for name in FILES:
        (root / name).unlink(missing_ok=True)


def _sealed(root):
    """The job record the build wrote and its sha256: what its freeze was given."""
    data = (root / freeze.JOB).read_bytes()
    return json.loads(data), hashlib.sha256(data).hexdigest()


def _state(root):
    """The bytes of the freeze files, and the mode of everything in the job."""
    files = {name: (root / name).read_bytes() for name in FILES if (root / name).exists()}
    modes = {
        path.relative_to(root).as_posix(): stat.S_IMODE(path.stat().st_mode)
        for path in sorted(root.rglob("*"))
    }
    return files, modes


def _refreeze(root, workers):
    """``(outcome, freeze files, modes)`` of freezing the job again from its record, its
    libraries checked where ``workers`` says."""
    _thaw(root)
    result, sha256 = _sealed(root)
    with coverage.checking(workers):
        return freeze.freeze(root, result, sha256), *_state(root)


def _refusal(root, workers):
    """Why the job's freeze is refused; nothing may be written or made read-only."""
    _thaw(root)
    result, sha256 = _sealed(root)
    before = _state(root)
    with coverage.checking(workers), pytest.raises(freeze.FreezeError) as refused:
        freeze.freeze(root, result, sha256)
    assert _state(root) == before and not before[0]
    return str(refused.value)


def _row(root, label, layout):
    rows = _sealed(root)[0]["libraries"]
    return next(row for row in rows if (row["type"], row["layout"]) == (label, layout))


def _notes(tmp_path):
    notes = tmp_path / "notes"
    notes.mkdir(exist_ok=True)
    return notes


def _ran(notes):
    """The processes that noted a check, and the notes removed."""
    found = {int(note.name) for note in notes.iterdir()}
    for note in notes.iterdir():
        note.unlink()
    return found


def _marker(tmp_path, name="marker"):
    """A marker no check has noted yet."""
    marker = tmp_path / name
    marker.unlink(missing_ok=True)
    return str(marker)


def _note_when_answered(monkeypatch, positions, marker):
    """Note ``marker`` when the answers of the calls at ``positions`` (one, or several) of
    the next pool have all arrived in this process, read or not."""
    wanted = {positions} if isinstance(positions, int) else set(positions)
    seen, arrived = [], set()

    def submit(self, function, *arguments):
        future = SUBMIT(self, function, *arguments)
        position = len(seen)
        seen.append(future)
        if position in wanted:

            def done(_):
                arrived.add(position)
                if arrived == wanted:
                    Path(marker).touch()

            future.add_done_callback(done)
        return future

    monkeypatch.setattr(discovery.Probes, "submit", submit)


def _made(directory, ended=False):
    """The positions of the checks that worker processes started (``ended``: that returned
    or raised there), each as many times as it did."""
    notes = [note for note in directory.iterdir() if note.name.endswith(cases.ENDED) == ended]
    return sorted(
        int(note.name.removesuffix(cases.ENDED))
        for note in notes
        for _ in range(note.stat().st_size)
    )


def _until(condition):
    """Wait, up to ``WAIT`` seconds, until ``condition()`` holds; whether it does."""
    deadline = time.monotonic() + WAIT
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return bool(condition())


@contextlib.contextmanager
def _threads(*targets):
    """A thread per target, for the test to start; the started ones are joined at the end
    and none may be left running."""
    threads = [threading.Thread(target=target, daemon=True) for target in targets]
    try:
        yield threads
    finally:
        for thread in threads:
            if thread.ident is not None:
                thread.join(WAIT)
        assert not any(thread.is_alive() for thread in threads)


@contextlib.contextmanager
def _no_pool(monkeypatch):
    """Within the block no pool of check processes may be made."""
    with monkeypatch.context() as patched:
        patched.setattr(
            discovery, "Probes", lambda *_, **__: pytest.fail("a pool of check processes was made")
        )
        yield


def _scripted(monkeypatch, script, order=None, closes=True):
    """A pool whose calls answer, by position, as ``script`` says: ``answer`` (made ahead),
    ``raise`` (the call raised in its process), ``unsent`` (it could not be sent to one),
    ``die`` (a process died), ``lost`` (its audit cannot be counted), ``no start`` (no
    process could start for it). One answer arrives each time this process waits for one:
    in ``order`` (positions), else as the calls were handed out; ``failed``: the call raised
    in its process an error that can be sent. Returns ``left`` (how each pool was left: the
    kind of error, or None), ``unanswered`` (for each call handed out, how many handed out
    before it had no answer yet) and ``waiting`` (how many had none when a pool was left).
    ``closes`` false: a pool left on an error cannot close either."""
    left, unanswered, waiting, pending = [], [], [], {}
    order = list(range(len(script))) if order is None else list(order)

    class Scripted:
        guard = None

        def __init__(self, workers, setup=None, args=()):
            self.position = 0

        def __enter__(self):
            return self

        def __exit__(self, kind, error, trace):
            left.append(kind)
            waiting.append(len(pending))
            if kind is not None and not closes:
                raise RuntimeError("cannot join thread before it is started")
            return False

        def submit(self, function, *arguments):
            how = script[self.position]
            if how == "no start":
                raise OSError("no process can be started")
            future = Future()
            future.how, future.position = how, self.position
            unanswered.append(len(pending))
            pending[self.position] = future
            self.position += 1
            return future

        def _count(self, future):
            if future.how == "lost":
                raise RuntimeError("the audit cannot be counted")
            if future.how == "failed":
                return (False, pickle.dumps(ValueError("failed there"))), None, []
            made = future.how == "answer"
            return (made, pickle.dumps((AHEAD, future.position)) if made else None), None, []

    def arrive(futures, timeout=None, return_when=concurrent.futures.ALL_COMPLETED):
        position = next((found for found in order if found in pending), None)
        if position is not None:
            future = pending.pop(position)
            if future.how == "die":
                future.set_exception(BrokenProcessPool("a process died"))
            elif future.how == "unsent":
                future.set_exception(TypeError("cannot pickle the call"))
            else:
                future.set_result(None)
        return WAIT_FOR(futures, timeout, return_when)

    monkeypatch.setattr(discovery, "Probes", Scripted)
    monkeypatch.setattr(concurrent.futures, "wait", arrive)
    return types.SimpleNamespace(left=left, unanswered=unanswered, waiting=waiting)


def _release(pipe):
    """Let go whoever still waits to open ``pipe``: a writer writes to nobody, a reader
    reads nothing."""
    held = []
    for how in (os.O_RDONLY, os.O_WRONLY):
        with contextlib.suppress(OSError):
            held.append(os.open(pipe, how | os.O_NONBLOCK))
    for descriptor in held:
        os.close(descriptor)


# --- the checks: answers by position, in processes on a budget's slots ------------------------


def test_answers_are_placed_by_position_not_by_completion(tmp_path, monkeypatch):
    here = [(index, os.getpid()) for index in range(8)]
    plain = [(index,) for index in range(8)]
    started = stages_module.launched()
    with _no_pool(monkeypatch):
        for workers in (None, 1):
            assert _checked(workers, cases.answer, plain) == here
        # One call needs no process either.
        assert _checked(8, cases.answer, plain[2:3]) == here[2:3]
        assert _checked(8, cases.answer, []) == [] and stages_module.launched() == started
    for workers in (2, 8, 20):
        marker = _marker(tmp_path)
        # The first check starts only when the answer of the last one has arrived here.
        _note_when_answered(monkeypatch, 7, marker)
        found = _checked(workers, cases.answer, [(0, "after", marker), *plain[1:]])
        assert [position for position, _ in found] == list(range(8)), workers
        assert os.getpid() not in {pid for _, pid in found}


@pytest.mark.parametrize("workers", [None, 1, 4])
def test_the_error_raised_is_the_one_of_the_first_call_in_order(tmp_path, monkeypatch, workers):
    marker = _marker(tmp_path)
    # The first failure in order (2) happens after a later one (4) has reached this process.
    _note_when_answered(monkeypatch, 4, marker)
    calls = [(0,), (1,), (2, "after-raise", marker), (3,), (4, "raise"), (5,)]
    # It is raised by this process, which makes the failed call again: the words are its own.
    with pytest.raises(ValueError, match=f"^check 2 failed in process {os.getpid()}$"):
        _checked(workers, cases.answer, calls)


@pytest.mark.parametrize("workers", [None, 3])
def test_an_error_that_cannot_cross_processes_is_raised_as_it_is(workers):
    with pytest.raises(cases.Odd, match="^check 1: failed oddly$"):
        _checked(workers, cases.answer, [(0,), (1, "odd"), (2, "raise"), (3,)])


def test_a_check_that_cannot_be_sent_to_a_process_is_made_by_the_caller():
    here = [(index, os.getpid()) for index in range(3)]
    # A function defined here has no name a worker process could import.
    assert _checked(3, lambda index: (index, os.getpid()), [(0,), (1,), (2,)]) == here


def test_after_the_first_failure_no_more_calls_are_handed_out(tmp_path, monkeypatch):
    made, marker = _notes(tmp_path), _marker(tmp_path)
    # Two processes, so two calls at a time: the first fails once the second is being
    # made, which ends only once that failure has arrived here. The six after them are
    # never handed out.
    _note_when_answered(monkeypatch, 0, marker)
    calls = [(0, "after-raise", str(made / "1"), str(made)), (1, "after", marker, str(made))]
    calls += [(index, None, None, str(made)) for index in range(2, 8)]
    with pytest.raises(ValueError, match=f"^check 0 failed in process {os.getpid()}$"):
        _checked(2, cases.answer, calls)
    # The call that was being made was waited for; each was made once.
    assert _made(made) == [0, 1] and _made(made, ended=True) == [0, 1]


def test_no_more_calls_are_handed_out_than_there_are_processes(monkeypatch):
    pool = _scripted(monkeypatch, ["answer"] * 8)
    calls = [(index,) for index in range(8)]
    with coverage.checking(2):
        check = coverage.ahead(cases.answer, lambda: calls)
    assert [check(*call) for call in calls] == [(AHEAD, index) for index in range(8)]
    # Two processes: each call after the first is handed out while exactly one handed
    # out before it has no answer yet, whenever the answers arrive.
    assert pool.unanswered == [0, 1, 1, 1, 1, 1, 1, 1] and pool.left == [None]


def test_an_answer_that_cannot_be_sent_back_is_made_by_the_caller(tmp_path):
    evidence = tmp_path / "evidence.txt"
    evidence.write_text("read by the check\n")
    with fakes.session(tmp_path) as active:
        found = _checked(3, cases.answer, [(0,), (1, "unsendable", str(evidence)), (2,)])
    assert [answer[0] for answer in found] == [0, 1, 2] and found[0][1] != os.getpid()
    assert found[1][1]() == os.getpid()  # this process's own answer
    # The process that could not send its answer still reported what it had opened: the
    # file is in the session's audit once for that process and once for this one.
    opened = [count for path, count in active.accessed.items() if Path(path).name == evidence.name]
    assert opened == [2]
    assert all(child["complete"] for child in active.children.values())


def test_a_check_process_opens_regular_files_only(tmp_path, monkeypatch):
    plain, pipe, missing = (tmp_path / name for name in ("plain.yaml", "pipe.yaml", "none.yaml"))
    plain.write_text("plain\n")
    os.mkfifo(pipe)
    found, marker = {}, _marker(tmp_path)
    # A link to a regular file is no reason to leave a check: check processes read it.
    link = tmp_path / "link.yaml"
    link.symlink_to(plain)
    linked = _checked(2, cases.read_by, [(str(link),), (str(link),)])
    assert [text for text, _ in linked] == ["plain\n"] * 2
    assert os.getpid() not in {pid for _, pid in linked}

    def writer():  # writes once, to the first process that opens the pipe
        pipe.write_text("once\n")

    def checks():
        found["answers"] = _checked(3, cases.read_by, [(str(plain),), (str(pipe),), (str(plain),)])

    def refused():
        try:
            _checked(3, cases.read_by, [(str(missing), marker), (str(pipe),), (str(plain),)])
        except FileNotFoundError as error:
            found["error"] = error

    # No check process opens the pipe: what is written to it once reaches this process,
    # which makes that check itself, as it would without check processes.
    with _threads(writer, checks) as threads:
        try:
            for thread in threads:
                thread.start()
            assert _until(lambda: "answers" in found)
        finally:
            _release(pipe)
    texts, pids = zip(*found["answers"])
    assert texts == ("plain\n", "once\n", "plain\n")
    assert pids[1] == os.getpid() and pids[0] != os.getpid()
    # A pipe nobody writes to holds no check process either. The call before it fails only
    # once the answer of the pipe's check has arrived here; its error is then raised as one
    # process would raise it, which never reaches the pipe.
    _note_when_answered(monkeypatch, 1, marker)
    with _threads(refused) as (thread,):
        try:
            thread.start()
            assert _until(lambda: "error" in found)
        finally:
            _release(pipe)


def test_what_a_check_process_opens_is_a_regular_file_by_its_descriptor(tmp_path):
    plain, pipe = tmp_path / "plain", tmp_path / "pipe"
    plain.write_text("plain\n")
    os.mkfifo(pipe)
    links = {name: tmp_path / f"to-{name}" for name in ("plain", "pipe")}
    links["plain"].symlink_to(plain)
    links["pipe"].symlink_to(pipe)
    # A regular file, also behind a link, is opened as the caller would open it.
    for path in (plain, links["plain"]):
        descriptor = coverage._regular(path, os.O_RDONLY)
        try:
            assert os.read(descriptor, 16) == b"plain\n"
        finally:
            os.close(descriptor)
    with pytest.raises(FileNotFoundError):
        coverage._regular(tmp_path / "none", os.O_RDONLY)
    found = {}

    def opened():
        for name, other in (("pipe", pipe), ("link", links["pipe"])):
            try:
                os.close(coverage._regular(other, os.O_RDONLY))
            except coverage._Left as left:
                found[name] = str(left)

    # A pipe nobody writes to, also behind a link, is opened without waiting for a writer
    # and found to be no regular file by its own descriptor: not by its name, which can be
    # given to something else between a look at it and the open. It is left to the caller.
    with _threads(opened) as (thread,):
        try:
            thread.start()
            assert _until(lambda: len(found) == 2)
        finally:
            _release(pipe)
    assert all("regular files only" in text for text in found.values())


def test_a_check_process_that_dies_fails_the_checks_closed(tmp_path, monkeypatch):
    files = [tmp_path / f"{index}.yaml" for index in range(5)]
    marker = _marker(tmp_path)
    # The third check's process ends once the answers of the first two have arrived here.
    calls = [(0,), (1,), (2, "die-after", marker), (3,), (4,)]
    with fakes.session(tmp_path) as active:
        _note_when_answered(monkeypatch, (0, 1), marker)
        with pytest.raises(coverage.CheckDied) as died:
            _checked(3, cases.answer, calls, files)
    assert died.value.position == 2 and isinstance(died.value, coverage.CoverageError)
    assert str(died.value) == f"{files[2]} was {DIED}"
    # The session's audit holds the processes, none of them as fully reported.
    assert 1 <= len(active.children) <= 3
    assert not any(child["complete"] for child in active.children.values())


AHEAD, HERE, DEAD = "made ahead", "made here", "not checked"


@pytest.mark.parametrize(
    "processes, script, order, outcome, left",
    [
        # No process can start for a call: the answers before it are handed out, it is named.
        (3, ["no start", "answer"], None, [DEAD], True),
        (3, ["answer", "answer", "no start", "answer"], None, [AHEAD, AHEAD, DEAD], True),
        # A call that raised in its process is made here; when that succeeds, an answer made
        # ahead after it is still handed out, and the call left without one is named.
        (4, ["answer", "raise", "answer", "no start"], None, [AHEAD, HERE, AHEAD, DEAD], True),
        (3, ["answer", "raise", "die", "answer"], None, [AHEAD, HERE, DEAD], True),
        (3, ["answer", "die", "raise"], None, [AHEAD, DEAD], True),
        (3, ["die", "answer", "answer"], None, [DEAD], True),
        # The first answer makes room for a third call, for which no process can start.
        (2, ["answer", "raise", "no start", "die"], None, [AHEAD, HERE, DEAD], True),
        # The failure arrives first: no third call is handed out, so nothing fails to start.
        (2, ["answer", "raise", "no start", "die"], [1, 0], [AHEAD, HERE, HERE, HERE], False),
        (2, ["raise", "answer", "answer"], None, [HERE, AHEAD, HERE], False),
        # A call that could not be sent: made here, like the calls not handed out after it.
        (2, ["answer", "unsent", "answer", "answer"], None, [AHEAD, HERE, AHEAD, HERE], False),
        (4, ["answer", "unsent", "answer", "answer"], None, [AHEAD, HERE, AHEAD, AHEAD], False),
    ],
)
def test_a_death_or_a_failed_start_names_the_first_call_it_left_unanswered(
    tmp_path, monkeypatch, processes, script, order, outcome, left
):
    how_left = _scripted(monkeypatch, script, order).left
    files = [tmp_path / f"{index}.yaml" for index in range(len(script))]
    calls = [(index,) for index in range(len(script))]
    with coverage.checking(processes):
        check = coverage.ahead(cases.answer, lambda: calls, file=lambda call: files[call[0]])
    found = []
    for index, call in enumerate(calls):
        try:
            answer = check(*call)
        except coverage.CheckDied as died:
            assert died.position == index and str(died) == f"{files[index]} was {DIED}"
            found.append(DEAD)
            break
        found.append(AHEAD if answer == (AHEAD, index) else HERE)
        assert answer in ((AHEAD, index), (index, os.getpid()))
    assert found == outcome
    # After a death or a failed start the pool is left as on an error, which ends its
    # processes; else as usual.
    assert len(how_left) == 1 and (how_left[0] is not None) == left


def test_a_pool_that_cannot_be_made_or_closed_fails_the_checks_closed(tmp_path, monkeypatch):
    files = [tmp_path / f"{index}.yaml" for index in range(3)]
    calls = [(index,) for index in range(3)]

    def first():
        with coverage.checking(3):
            return coverage.ahead(cases.answer, lambda: calls, file=lambda call: files[call[0]])

    def unmade(*_, **__):
        raise OSError("no descriptor is left for a pool")

    # No pool at all, and a pool that could start no thread and cannot close either.
    monkeypatch.setattr(discovery, "Probes", unmade)
    checks = [first()]
    how_left = _scripted(monkeypatch, ["no start"], closes=False).left
    checks.append(first())
    assert len(how_left) == 1 and how_left[0] is not None
    for check in checks:
        with pytest.raises(coverage.CheckDied) as died:
            check(*calls[0])
        assert died.value.position == 0 and str(died.value) == f"{files[0]} was {DIED}"


def test_an_audit_that_cannot_be_counted_is_not_passed_over(monkeypatch):
    # The first call raised in its process; the audit of the second, which was being made,
    # cannot be counted: that error is raised, not the answer of a caller that goes on.
    pool = _scripted(monkeypatch, ["raise", "lost", "answer"])
    with coverage.checking(3), pytest.raises(RuntimeError, match="audit cannot be counted"):
        coverage.ahead(cases.answer, lambda: [(0,), (1,), (2,)])
    # The third call, being made then, was waited for before the pool was left on the error.
    assert pool.left == [RuntimeError] and pool.waiting == [0]


def test_a_flag_that_fails_is_raised_once_the_calls_being_made_have_answered(monkeypatch):
    pool, asked = _scripted(monkeypatch, ["answer"] * 4), []

    def cancelled():  # fails the fourth time it is read: two calls are being made then
        asked.append(None)
        if len(asked) == 4:
            raise RuntimeError("the flag failed")
        return False

    with coverage.checking(2, cancelled), pytest.raises(RuntimeError, match="the flag failed"):
        coverage.ahead(cases.answer, lambda: [(index,) for index in range(4)])
    # No further call was handed out, both answers were read, then the pool was left.
    assert pool.unanswered == [0, 1] and pool.left == [RuntimeError] and pool.waiting == [0]


def test_a_call_that_raised_in_its_process_is_not_passed_by_agreeing_later(monkeypatch):
    _scripted(monkeypatch, ["answer", "failed", "answer"])
    calls = [(index,) for index in range(3)]
    with coverage.checking(3):
        check = coverage.ahead(cases.answer, lambda: calls)
    assert check(0) == (AHEAD, 0)
    # Made again here the call raises nothing: what it read has changed since its process
    # read it, and the error raised there stands.
    with pytest.raises(ValueError, match="^failed there$"):
        check(1)


def test_a_call_out_of_the_order_made_ahead_is_made_by_the_caller(tmp_path):
    calls = [(index,) for index in range(4)]
    here = [(index, os.getpid()) for index in range(4)]
    with coverage.checking(3):
        check = coverage.ahead(cases.answer, lambda: calls)
        # A function that cannot say what the loop will call leaves the loop as it is.
        assert coverage.ahead(cases.answer, lambda: 1 / 0) is cases.answer
    assert coverage.ahead(cases.answer, lambda: calls) is cases.answer  # nothing stated
    first = check(0)
    assert first[0] == 0 and first[1] != os.getpid()
    # Another call than the next one made ahead, and every call after it, are made here.
    assert [check(2), check(1), check(2), check(3)] == [here[2], here[1], here[2], here[3]]


def test_a_budget_lends_the_checks_its_slots_only_while_they_run(
    tmp_path, monkeypatch, machine, grants
):
    shared = budget_module.Budget(6)
    files = [tmp_path / f"{index}.yaml" for index in range(6)]
    for path in files:
        path.write_bytes(b"0123456789")
    calls = [(index,) for index in range(6)]
    here = [(index, os.getpid()) for index in range(6)]

    def claim(most, cancelled=None):  # as a build claims: within its own cap
        return shared.slots(min(most, 4), cancelled)

    monkeypatch.setattr(coverage, "POOLED_BYTES", 60)
    with fakes.session(tmp_path) as active:
        found = _checked(claim, cases.answer, calls, files)
    assert [position for position, _ in found] == list(range(6))
    assert grants == [[4, 4, 4, 0]]  # four slots held while the processes ran, then none
    # Never more processes than slots, each under the session's rules and in its audit.
    pids = {pid for _, pid in found}
    assert os.getpid() not in pids and pids <= set(active.children)
    assert 1 <= len(active.children) <= 4
    assert all(child["complete"] for child in active.children.values())
    assert not active.violations
    # A budget's own claim is asked for as many slots as there are checks.
    monkeypatch.setattr(coverage, "POOLED_BYTES", 30)  # what three of the files hold
    assert len(_checked(shared.slots, cases.answer, calls[:3], files)) == 3
    assert grants[1] == [3, 3, 3, 0]
    # The slots come back from checks that fail and from a process that dies.
    with pytest.raises(ValueError, match="check 1 failed"):
        _checked(claim, cases.answer, [(0,), (1, "raise"), (2,)], files)
    with pytest.raises(coverage.CheckDied):
        _checked(claim, cases.answer, [(0, "die"), (1,), (2,)], files)
    assert grants[2:] == [[3, 3, 3, 0], [3, 3, 3, 0]]
    # Files too small to pay for processes: nothing is claimed, the checks run here.
    monkeypatch.setattr(coverage, "POOLED_BYTES", 61)  # one byte more than the six hold
    started = stages_module.launched()
    with _no_pool(monkeypatch):
        assert _checked(claim, cases.answer, calls, files) == here
        assert len(grants) == 4 and stages_module.launched() == started
        # A claim that is granted one slot starts no process: the checks run here.
        monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
        assert _checked(lambda most, _: shared.slots(1), cases.answer, calls, files) == here
        assert grants[4] == [1, 1, 1, 0] and stages_module.launched() == started
    with shared.slots() as free:
        assert free == 6


def test_a_budget_whose_slots_are_lost_fails_the_checks_closed(tmp_path, monkeypatch, machine):
    root, _ = _job(tmp_path, monkeypatch)
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    files = [tmp_path / f"{index}.yaml" for index in range(3)]
    calls = [(index,) for index in range(3)]
    lost = budget_module.Budget(2)
    assert lost.cpus == 2
    lost._lose(2)  # both slots stay held for calls whose end could not be confirmed
    with _no_pool(monkeypatch):
        # No check is made, here or in a process: the first one is refused with the reason.
        with pytest.raises(coverage.CheckDied) as refused:
            _checked(lost.slots, cases.answer, calls, files)
        assert refused.value.position == 0 and str(refused.value) == f"{files[0]} was {LOST}"
        # A claim that was waiting when the slots were lost fails the same way.
        shared, found = budget_module.Budget(2), {}

        def checks():
            try:
                _checked(shared.slots, cases.answer, calls, files)
            except coverage.CheckDied as died:
                found["error"] = str(died)

        with _threads(checks) as (thread,):
            with shared.slots() as held:  # another build holds both slots
                assert held == 2
                thread.start()
                assert _until(lambda: len(shared._claims) == 1)  # the checks' claim waits
                shared._lose(2)
                assert _until(lambda: not thread.is_alive())
        assert found == {"error": f"{files[0]} was {LOST}"}
        # The freeze of a job is refused for it, naming the first library; nothing is frozen.
        assert _refusal(root, lost.slots) == f"a NN: {LOST}"


def test_checks_wait_for_their_slots_and_hold_them_while_they_run(
    tmp_path, monkeypatch, machine, grants
):
    shared = budget_module.Budget(2)
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    made, marker = _notes(tmp_path), _marker(tmp_path)
    calls = [(index, "after", marker, str(made)) for index in range(2)]
    asked, found = {"checks": 0, "other": 0}, {}

    def waiting(who):  # the flag a claim reads before it waits, and twice a second after
        def flag():
            asked[who] += 1
            return False

        return flag

    def checks():
        with coverage.checking(shared.slots, waiting("checks")):
            found["answers"] = _checked(None, cases.answer, calls)

    def another_build():
        try:
            with shared.slots(1, waiting("other")):
                found["ended before"] = _made(made, ended=True)
        finally:
            Path(marker).touch()

    with _threads(checks, another_build) as (checking, other):
        try:
            with shared.slots() as held:  # a build that holds both slots
                assert held == 2
                checking.start()
                # The checks' claim waits behind it: its flag is read again and again.
                assert _until(lambda: asked["checks"] >= 4)
                assert _made(made) == [] and "answers" not in found
            # Given the slots, both checks are being made. A build that asks for one slot
            # now waits as long as they are, although they do nothing but wait themselves.
            assert _until(lambda: len(_made(made)) == 2)
            other.start()
            assert _until(lambda: asked["other"] >= 3)
            assert "ended before" not in found and _made(made, ended=True) == []
        finally:
            Path(marker).touch()
    # It was granted its slot only when both checks had ended.
    assert found["ended before"] == [0, 1]
    assert [position for position, _ in found["answers"]] == [0, 1]
    assert grants[0][:3] == [None, 2, 2] and grants[1][:3] == [2, 2, 2]


def test_what_is_stated_around_a_check_is_its_worker_count_on_that_thread_only():
    calls = [(index,) for index in range(4)]
    here = [(index, os.getpid()) for index in range(4)]
    found = {}

    def elsewhere():
        found["thread"] = _checked(None, cases.answer, calls)

    assert _checked(None, cases.answer, calls) == here  # nothing stated: in process
    with coverage.checking(3):
        pooled = _checked(None, cases.answer, calls)
        assert _checked(1, cases.answer, calls) == here  # a count the caller names
        with coverage.checking(None):
            assert _checked(None, cases.answer, calls) == here
        again = _checked(None, cases.answer, calls)
        with _threads(elsewhere) as (thread,):
            thread.start()
    for answers in (pooled, again):
        assert [position for position, _ in answers] == list(range(4))
        assert os.getpid() not in {pid for _, pid in answers}
    assert found["thread"] == here and _checked(None, cases.answer, calls) == here
    with pytest.raises(ValueError), coverage.checking(3):
        _checked(None, cases.answer, [(0,), (1, "raise")])
    assert _checked(None, cases.answer, calls) == here  # restored after an error too


def test_a_job_cancelled_while_its_checks_wait_for_a_slot_makes_none(
    tmp_path, monkeypatch, machine
):
    shared, made = budget_module.Budget(2), _notes(tmp_path)
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    calls = [(index, None, None, str(made)) for index in range(3)]
    asked, cancel, found = [], threading.Event(), {}

    def cancelled():  # the job's own flag
        asked.append(cancel.is_set())
        return cancel.is_set()

    def checks():
        try:
            with coverage.checking(shared.slots, cancelled):
                _checked(None, cases.answer, calls)
        except Cancelled as error:
            found["error"] = error

    with _threads(checks) as (thread,):
        try:
            with shared.slots() as held:  # another build holds every slot
                assert held == 2
                thread.start()
                # The claim waits: the flag was read before the wait and is read during it.
                assert _until(lambda: len(asked) >= 4)
                assert thread.is_alive() and not any(asked) and found == {}
                cancel.set()
                assert _until(lambda: not thread.is_alive())  # while the slots are still held
        finally:
            cancel.set()
    assert isinstance(found.get("error"), Cancelled)
    with shared.slots() as free:
        assert free == 2
    # A job cancelled before its checks start makes none either.
    with coverage.checking(3, lambda: True), pytest.raises(Cancelled):
        _checked(None, cases.answer, calls)
    assert _made(made) == []


def test_a_job_cancelled_while_its_checks_run_waits_for_them(
    tmp_path, monkeypatch, machine, grants
):
    shared = budget_module.Budget(3)
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    made, marker = _notes(tmp_path), _marker(tmp_path)
    # Three processes: the job is cancelled once the first three checks are being made, and
    # they end only once its flag has been read as cancelled. Three more are left.
    calls = [(index, "after", marker, str(made)) for index in range(3)]
    calls += [(index, None, None, str(made)) for index in (3, 4, 5)]
    with fakes.session(tmp_path) as active:
        seen = []

        def cancelled():
            if len(_made(made)) < 3:
                return False
            if not seen:  # what the session's audit holds of the processes at that moment
                children = active.children.values()
                seen.append([(child["complete"], child["events_checked"]) for child in children])
                Path(marker).touch()
            return True

        with coverage.checking(shared.slots, cancelled), pytest.raises(Cancelled):
            _checked(None, cases.answer, calls)
    # The three processes were in the session's audit from their start, as not fully
    # reported, before any had answered: a session that ended there would say so.
    assert seen == [[(False, 0)] * 3]
    assert len(active.children) == 3 and all(c["complete"] for c in active.children.values())
    # The checks being made were waited for, each made once; no other was handed out.
    assert _made(made) == [0, 1, 2] and _made(made, ended=True) == [0, 1, 2]
    assert grants == [[6, 3, 3, 0]]  # and the slots came back
    with shared.slots() as free:
        assert free == 3


def test_a_job_cancelled_between_two_answers_hands_out_no_more_calls(tmp_path):
    made = _notes(tmp_path)
    # Each of the first two checks goes on once the other is being made.
    calls = [(index, "after", str(made / str(1 - index)), str(made)) for index in (0, 1)]
    calls += [(index, None, None, str(made)) for index in range(2, 8)]
    with fakes.session(tmp_path) as active:

        def answered():  # an answer has been read here: its process's audit is counted
            return any(child["events_checked"] for child in active.children.values())

        # Cancelled as soon as an answer has been read: no wait ran out.
        with coverage.checking(2, answered), pytest.raises(Cancelled):
            _checked(None, cases.answer, calls)
    # Two processes were making a call each; both ended, and no other call was made.
    assert _made(made) == [0, 1] and _made(made, ended=True) == [0, 1]


def test_a_cancelled_job_stops_its_checks_and_its_audit_holds_what_they_read(tmp_path, monkeypatch):
    made, never = _notes(tmp_path), _marker(tmp_path, "never")
    evidence = tmp_path / "evidence.txt"
    evidence.write_text("read by a check\n")
    # Two checks read a file and then wait for a marker nobody notes.
    calls = [(str(evidence), never, str(made), index) for index in range(2)]
    mkdir, noted = os.mkdir, []
    with fakes.session(tmp_path) as active:

        def note(path, *arguments, **named):
            # The directory a check process waits for before it makes a check: when the
            # build makes it, the session's audit holds the process, as not fully
            # reported, and the process has not started a check.
            name = os.path.basename(str(path))
            if name.isdigit() and "kintsugi-checks-" in str(path):
                child = active.children.get(int(name), {})
                started = (Path(f"{made}.pids") / name).exists()
                noted.append((child.get("complete"), child.get("events_checked"), started))
            return mkdir(path, *arguments, **named)

        monkeypatch.setattr(os, "mkdir", note)
        # Cancelled once both are being made: they are told to stop, and do.
        with coverage.checking(2, lambda: len(_made(made)) == 2), pytest.raises(Cancelled):
            _checked(None, cases.read_then_wait, calls)
        written = tmp_path / "session-audit.json"
        active.write(written)
    assert noted == [(False, 0, False)] * 2
    # The session's audit, as it is written: both processes fully reported, with the file
    # each had read before it was stopped, and nothing refused.
    audit = json.loads(written.read_text())
    assert [child["complete"] for child in audit["child_processes"]] == [True, True]
    assert all(child["events_checked"] for child in audit["child_processes"])
    assert str(evidence) in audit["paths"] and active.accessed[str(evidence)] == 2
    assert audit["library_free"] is True and audit["violations"] == []


def test_a_cancelled_job_makes_no_check_in_its_own_process_either(tmp_path):
    made, cancel = _notes(tmp_path), threading.Event()
    calls = [(0, None, None, str(made)), (1, "raise", None, str(made)), (2, None, None, str(made))]
    with coverage.checking(3, cancel.is_set):
        check = coverage.ahead(cases.answer, lambda: calls)
    assert check(*calls[0])[0] == 0
    # The second call raised in its process; the job is cancelled before the caller makes it.
    cancel.set()
    with pytest.raises(Cancelled):
        check(*calls[1])


def test_a_read_a_process_is_refused_is_answered_as_in_the_callers_process(tmp_path):
    kernels = tmp_path / "TensileLibrary_stub.yaml"  # a name every guard refuses
    kernels.write_text("a library\n")
    plain = tmp_path / "plain.yaml"
    plain.write_text("plain\n")
    calls = [(str(plain),), (str(kernels),), (str(plain),)]
    # No guard in the caller: nothing is refused there, whatever a process's guard says.
    assert _checked(None, cases.read, calls) == ["plain\n", "a library\n", "plain\n"]
    assert _checked(3, cases.read, calls) == ["plain\n", "a library\n", "plain\n"]
    # Under a guard the read is refused, in the caller's own words, and counted once: a
    # check process leaves a read the rules deny to its caller, which attempts it as one
    # process would. The session's audit is the same with and without check processes.
    refusals, audits = [], []
    for workers in (None, 3):
        with fakes.session(tmp_path) as active, pytest.raises(PermissionError) as refused:
            _checked(workers, cases.read, calls)
        refusals.append(str(refused.value))
        audits.append([(found["event"], found["path"]) for found in active.violations])
    assert audits[0] == audits[1] == [("open", str(kernels))]
    assert refusals[0] == refusals[1] and "a built kernel library file" in refusals[0]


# --- the freeze --------------------------------------------------------------------------------


def test_a_freeze_is_the_same_bytes_in_any_number_of_processes(tmp_path, monkeypatch):
    root, result = _job(tmp_path, monkeypatch, LABELS, {"b NT": "raise"}, workers=3)
    built = (result["freeze"], *_state(root))
    assert built[0]["libraries"] == 7 and sorted(built[1]) == sorted(FILES)
    notes, marker = _notes(tmp_path), _marker(tmp_path)
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)
    cases.steer(monkeypatch, {"notes": str(notes), "marker": marker, "a NN": "after"})
    for workers in (None, 1, 2, 5):
        _marker(tmp_path)
        # The first library is reconciled only when the answer of the last one has arrived.
        _note_when_answered(monkeypatch, 6, marker)
        assert _refreeze(root, workers) == built, workers
        assert freeze.verify(root)["status"] == "verified"
        ran = _ran(notes)
        if workers in (None, 1):
            assert ran == {os.getpid()}
        else:
            assert ran and os.getpid() not in ran and len(ran) <= workers
    # Rows that can be read once only are left to the loop, in this process.
    _thaw(root)
    record, sha256 = _sealed(root)
    record["libraries"] = iter(record["libraries"])
    with coverage.checking(5):
        assert (freeze.freeze(root, record, sha256), *_state(root)) == built
    assert _ran(notes) == {os.getpid()}
    # What a process sealed is what verification finds: an edited file is still caught.
    logic = Path(_row(root, "b", "TT")["logic_file"])
    logic.chmod(0o600)
    logic.write_bytes(logic.read_bytes() + b"# edited\n")
    assert freeze.verify(root)["detail"] == f"{logic.relative_to(root).as_posix()}: content changed"


def test_a_freeze_of_base_and_mx_libraries_is_the_same_bytes_in_processes(tmp_path, monkeypatch):
    root = (tmp_path / "job").resolve()
    work, label = fakes.worker(), "f8->b8/f32"
    plans = [
        {"case": f"{label} {layout} {MX_MODE}+{MX_MODE} column/column", "base": False}
        for layout in ("TN", "TT")
    ]
    records = [work(ARCH, label, layout, root, [], {}) for layout in LAYOUTS]
    records += [
        work(ARCH, label, plan["case"].split(" ")[1], root, [], {"mx": plan}) for plan in plans
    ]
    rows = [driver._summary(record) for record in records]
    result = {
        "arch": ARCH,
        "libraries": [row for row in rows if not row["mx"]],
        "mx_libraries": [row for row in rows if row["mx"]],
        "written": {name: sha for record in records for name, sha in record["written"].items()},
        "coverage": {"passes": True, "reasons": []},
    }
    data = (json.dumps(result, indent=1) + "\n").encode()
    (root / freeze.JOB).write_bytes(data)
    sha256, states, notes = hashlib.sha256(data).hexdigest(), [], _notes(tmp_path)
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)
    cases.steer(monkeypatch, {"notes": str(notes)})
    for workers in (None, 2, 6):
        with coverage.checking(workers):
            states.append((freeze.freeze(root, result, sha256), *_state(root)))
        assert freeze.verify(root)["status"] == "verified"
        # The six rows were reconciled here, or all of them in check processes.
        ran = _ran(notes)
        assert ran == {os.getpid()} if workers is None else ran and os.getpid() not in ran
        _thaw(root)
    assert states[1] == states[0] and states[2] == states[0]
    frozen = json.loads(states[0][1][freeze.RECORD])
    assert len(frozen["published"]) == 4 and len(frozen["mx_published"]) == 2
    assert [item["mx"] for item in frozen["mx_published"]] == [plan["case"] for plan in plans]


def test_a_row_refused_in_its_process_stays_refused_when_the_files_change(tmp_path, monkeypatch):
    root, _ = _job(tmp_path, monkeypatch)
    _thaw(root)
    first, second = (
        Path(_row(root, "a", layout)["logic_file"]).parent / f"record_{layout}.json"
        for layout in ("NN", "NT")
    )
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_bytes(first.read_bytes())
    bad.write_text("no record\n")
    first.write_bytes(bad.read_bytes())  # the first row's record cannot be read
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)
    cases.steer(monkeypatch, {})
    serial = _refusal(root, None)
    assert serial.startswith("a NN: unreadable record, audit or logic file: ")
    # With check processes: once they have read both rows, and before this process
    # reconciles the first row again, that record is put right and the second row's is
    # spoiled. No process reading the rows in order could find the first right and the
    # second as its check process read it: the first row is refused as it was read.
    edits = [[str(good), str(first)], [str(bad), str(second)]]
    cases.steer(monkeypatch, {"edits": {"a NN": edits}})
    assert _refusal(root, 3) == serial
    assert first.read_bytes() == good.read_bytes() and second.read_bytes() == bad.read_bytes()


def test_a_file_changed_after_its_row_was_reconciled_ahead_is_not_sealed(tmp_path, monkeypatch):
    root, _ = _job(tmp_path, monkeypatch)
    record = Path(_row(root, "a", "NT")["logic_file"]).parent / "record_NT.json"
    listed = freeze._logic_files

    def edited(directory):  # the freeze lists the logic files once its rows are reconciled
        record.write_bytes(record.read_bytes() + b"\n")
        return listed(directory)

    monkeypatch.setattr(freeze, "_logic_files", edited)
    # Hashed again at the seal, the record is not the bytes its check process hashed:
    # the freeze is refused, where it would seal a digest of bytes that are gone.
    name = record.relative_to(root).as_posix()
    assert _refusal(root, 3) == f"{name}: not the bytes that were reconciled"


def test_a_callers_freeze_runs_in_its_own_process(tmp_path, monkeypatch, grants):
    root, result = _job(tmp_path, monkeypatch)
    built = (result["freeze"], *_state(root))
    notes = _notes(tmp_path)
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    cases.steer(monkeypatch, {"notes": str(notes)})
    _thaw(root)
    record, sha256 = _sealed(root)
    started = stages_module.launched()
    # Nothing is stated around the call: no claim, no process, whatever the job's size.
    with _no_pool(monkeypatch):
        assert (freeze.freeze(root, record, sha256), *_state(root)) == built
    assert _ran(notes) == {os.getpid()} and grants == []
    assert stages_module.launched() == started


def _damage(root, label, layout, kind):
    """Edit a published library after its worker returned, in one of the ways a freeze refuses."""
    logic = Path(_row(root, label, layout)["logic_file"])
    record = logic.parent / f"record_{layout}.json"
    audit = root / "audit" / f"{label}_{layout}.json"
    if kind == "bytes":
        logic.write_bytes(logic.read_bytes() + b"# edited\n")
    elif kind == "record":
        record.unlink()
    elif kind == "kernels":
        stored = json.loads(record.read_text())
        stored["kernels"] = stored["kernels"][:-1]
        record.write_text(json.dumps(stored))
    else:
        stored = json.loads(audit.read_text())
        audit.write_text(json.dumps(dict(stored, library_free=False)))


@pytest.mark.parametrize(
    "kind, reason",
    [
        ("bytes", "the file's bytes are not the ones the worker validated and published"),
        ("record", "unreadable record, audit or logic file: [Errno 2] No such file or directory"),
        ("kernels", "the kernel counts of the row, the worker record and its kernel list differ"),
        ("audit", "the worker's library-free audit is not clean"),
    ],
)
def test_a_refused_freeze_names_the_first_library_in_any_number_of_processes(
    tmp_path, monkeypatch, kind, reason
):
    root, _ = _job(tmp_path, monkeypatch)
    _thaw(root)
    for label, layout in (("a", "NT"), ("b", "TT")):  # the second library and the last
        _damage(root, label, layout, kind)
    marker = _marker(tmp_path)
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)
    cases.steer(monkeypatch, {"marker": marker, "a NT": "after", "sign": True})
    serial = _refusal(root, None)
    # The refusal is worded by this process, whichever process found it first.
    assert serial.startswith(f"a NT: {reason}")
    assert serial.endswith(f"(worded by process {os.getpid()})")
    for workers in (1, 2, 8):
        _marker(tmp_path)
        # The second library is reconciled only when the last one's refusal has arrived.
        _note_when_answered(monkeypatch, 7, marker)
        assert _refusal(root, workers) == serial, workers


@pytest.mark.parametrize("kind", ["record", "logic"])
def test_an_error_that_is_no_refusal_is_the_same_error_from_a_process(tmp_path, monkeypatch, kind):
    root, _ = _job(tmp_path, monkeypatch)
    _thaw(root)
    logic = Path(_row(root, "a", "NT")["logic_file"])
    if kind == "record":
        (logic.parent / "record_NT.json").write_text("[]")  # no record of a library
    else:
        logic.write_text("Solutions: [1, 2\n")  # not YAML
    result, sha256 = _sealed(root)
    raised = []
    for workers in (None, 3):
        with coverage.checking(workers), pytest.raises((AttributeError, yaml.YAMLError)) as error:
            freeze.freeze(root, result, sha256)
        raised.append((type(error.value), str(error.value)))
        assert not any((root / name).exists() for name in FILES)
    assert raised[0] == raised[1] and raised[0][1]


def test_a_row_that_is_no_record_is_reported_after_the_rows_before_it(tmp_path, monkeypatch):
    root, _ = _job(tmp_path, monkeypatch)
    _thaw(root)
    result, sha256 = _sealed(root)
    result["libraries"].insert(2, None)
    for workers in (None, 3):
        # The rows before it agree: the freeze fails on the row itself.
        with coverage.checking(workers), pytest.raises(AttributeError, match="'NoneType'"):
            freeze.freeze(root, result, sha256)
    _damage(root, "a", "NT", "bytes")
    for workers in (None, 3):
        # A row before it does not agree: that refusal comes first, as in one process.
        with coverage.checking(workers), pytest.raises(freeze.FreezeError, match="^a NT: "):
            freeze.freeze(root, result, sha256)
    assert not any((root / name).exists() for name in FILES)


def test_a_check_process_that_dies_refuses_the_freeze(tmp_path, monkeypatch):
    root, result = _job(tmp_path, monkeypatch)
    built = (result["freeze"], *_state(root))
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)
    cases.steer(monkeypatch, {"a NN": "die"})
    assert _refusal(root, 3) == f"a NN: {DIED}"
    # The fifth library's process ends once the answers of the first four have arrived
    # here: the refusal names the first library, in order, that was left without one.
    marker = _marker(tmp_path)
    cases.steer(monkeypatch, {"b NN": "die-after", "marker": marker})
    with fakes.session(tmp_path) as active:
        _note_when_answered(monkeypatch, range(4), marker)
        assert _refusal(root, 8) == f"b NN: {DIED}"
    assert active.children and not any(c["complete"] for c in active.children.values())
    assert not active.violations
    # The death left nothing behind: the job freezes as its build froze it.
    cases.steer(monkeypatch, {})
    assert _refreeze(root, 3) == built


# --- a build -----------------------------------------------------------------------------------


def test_a_build_checks_its_libraries_on_its_budget_and_gives_the_same_job(
    tmp_path, monkeypatch, machine, grants
):
    gated = []
    harness.install(monkeypatch, LABELS)
    harness.steer(monkeypatch, 0, {"b NT": "raise"})
    gate = coverage.report

    def report(*arguments, **options):
        gated.append((sorted(options), getattr(coverage._CHECKING, "stated", None)))
        return gate(*arguments, **options)

    def build(name):
        return harness.build(tmp_path / name / "job", 3)

    monkeypatch.setattr(coverage, "report", report)
    serial = build("serial")
    # A job this small claims nothing: its files are checked in the build's process.
    assert grants == []
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    pooled = build("pooled")
    assert harness.comparable(pooled) == harness.comparable(serial)
    assert pooled["freeze"]["libraries"] == 7 and pooled["timing"]["freeze_check"] == "verified"
    # The freeze claimed the build's slots, as many as its seven libraries can use within
    # the build's cap of three, and gave them back.
    assert grants == [[3, 3, 3, 0]]
    stage = {entry["stage"]: entry for entry in pooled["timing"]["stages"]}["freeze"]
    assert stage["processes_started"] in (None, 1, 2, 3) and stage["workers"] == 1
    before = {entry["stage"]: entry for entry in serial["timing"]["stages"]}["freeze"]
    assert before["processes_started"] in (None, 0)
    # The harness's gate reads no file. The same claim was stated around it, its arguments
    # are the ones it always had, and nothing stays stated after the build.
    options, (claim, cancelled) = gated[-1]
    assert callable(claim) and cancelled is None and "workers" not in options
    assert getattr(coverage._CHECKING, "stated", (None, None)) == (None, None)


def test_a_withdrawn_job_is_the_same_with_its_checks_on_the_budget(tmp_path, monkeypatch, grants):
    failures = {"a TN": "die"}  # a worker without an audit withdraws every library
    serial = _job(tmp_path, monkeypatch, failures=failures, name="serial")[1]
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    root, pooled = _job(tmp_path, monkeypatch, failures=failures, name="pooled")
    assert harness.comparable(pooled) == harness.comparable(serial)
    assert all(row["logic_file"] is None for row in pooled["libraries"])
    assert pooled["verdict"] == {"status": "failed", "reasons": ["no library file was written"]}
    assert "freeze" not in pooled and not any((root / name).exists() for name in FILES)
    assert grants == []  # no published library: nothing to check


def test_a_build_records_the_refusal_of_a_check_process(tmp_path, monkeypatch, machine, grants):
    # Fake library workers, real check processes: the second library's record disagrees.
    fakes.install(monkeypatch, ("a", "b"), overrides={("a", "NT"): {"kernel_count": 3}}, arch=ARCH)
    serial = harness.build(tmp_path / "serial" / "job", 3)
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    pooled = harness.build(tmp_path / "pooled" / "job", 3)
    reason = "a NT: the kernel counts of the row, the worker record and its kernel list differ"
    assert pooled["freeze"] == serial["freeze"] == {"status": "refused", "reason": reason}
    failed = {"status": "failed", "reasons": [f"freeze: {reason}"]}
    assert pooled["verdict"] == serial["verdict"] == failed
    assert grants == [[3, 3, 3, 0]]  # claimed by the freeze, and given back by its refusal
    root = Path(pooled["out_dir"])
    assert not any((root / name).exists() for name in FILES)
    assert fakes.load(root / freeze.JOB)["freeze"] == pooled["freeze"]
    # The job as it is saved is the one of a build without check processes (what differs
    # between two runs of one request is masked, as the harness does).
    saved = [
        harness._masked(
            fakes.load(Path(job["out_dir"]) / freeze.JOB),
            str(job["out_dir"]),
            (freeze.JOB,),
            harness.VOLATILE,
        )
        for job in (pooled, serial)
    ]
    assert saved[0] == saved[1]


# --- the gate ----------------------------------------------------------------------------------


def _saved(value):
    """``value`` as a job record holds it: what two gates must agree on to the letter."""
    return json.dumps(value, sort_keys=True, default=str)


def _case(layout, store="column"):
    return mx.Case(MX_LABEL, layout, MX_MODE, MX_MODE, store, "column")


def _mx_row(case):
    passed = {"status": "pass", "reason": ""}
    return {"case": mx.case_id(case), "status": "served", "stage": None, "stages": {"api": passed}}


def test_the_mx_gate_is_the_same_in_any_number_of_processes(tmp_path, monkeypatch):
    # The catalog without the generator: one type and one block scale mode.
    monkeypatch.setattr(coverage, "candidates", lambda: {MX_LABEL: {"key": ["F8", "F8", "B", "S"]}})
    monkeypatch.setattr(mx, "modes", lambda: {MX_MODE: {}})
    monkeypatch.setattr(mx, "artifact_problem", cases.artifact)
    root = (tmp_path / "job").resolve()
    root.mkdir()
    served = [_case(layout) for layout in LAYOUTS] + [_case("TN", "swizzled")]
    found = {MX_LABEL: ([_mx_row(case) for case in served], {})}
    scaled = {"fields": {"UseScaleAB": "Scalar"}}

    def library(case, name, arch=ARCH, outcome="accepted", **more):
        (root / name).write_text(f"ArchitectureName: {arch}\nSolutions: []\n")
        row = dict(type=MX_LABEL, layout=case.layout, mx=mx.case_id(case), outcome=outcome)
        return dict(row, logic_file=str(root / name), **more)

    libraries = [
        library(served[0], "nn.yaml", always_on=scaled),
        library(served[1], "nt.yaml", arch="another"),  # refused by the check
        dict(library(served[2], "tn.yaml"), logic_file=str(root / "nn.yaml")),  # the first's file
        library(served[3], "tt.yaml", outcome="failed"),  # not accepted: not checked
        library(mx.Case(MX_LABEL, "NN", None, None, "swizzled", "column"), "other.yaml"),
        library(served[4], "swizzled.yaml"),
    ]
    names = [mx.case_id(case) for case in served]
    notes, marker = _notes(tmp_path), _marker(tmp_path)
    cases.steer(monkeypatch, {"notes": str(notes), "marker": marker, names[0]: "after"})
    settings = {"in_process": {}, "post_selection": ["UseScaleAB"]}
    started = stages_module.launched()
    with _no_pool(monkeypatch):
        serial = mx.section(ARCH, found, libraries, None, root, settings)
    assert _ran(notes) == {os.getpid()}
    assert serial["covered"] == [names[0], names[4]]
    # A problem is worded by this process, whichever process found it.
    refused = f"logic file nt.yaml is not {ARCH}: ArchitectureName: another (process {os.getpid()})"
    assert serial["uncovered"] == [
        {"case": names[1], "outcome": "accepted", "problem": refused},
        {
            "case": names[2],
            "outcome": "accepted",
            "problem": f"logic file shared with another library: {root / 'nn.yaml'}",
        },
        {"case": names[3], "outcome": "failed"},
    ]
    assert serial["reasons"][-1] == (
        f"MX library {libraries[4]['mx']}: not an MX case of the job's scope"
    )
    # Without the job's settings the first library's attached field was not requested, and
    # the third library is then the first to hold that file.
    with _no_pool(monkeypatch):
        unrequested = mx.section(ARCH, found, libraries, None, root)
        # The whole report, in this process: no process is started for it.
        report = coverage.report(ARCH, [], libraries, out_dir=root, mx_rows=found)
    assert unrequested["covered"] == [names[2], names[4]]
    assert "UseScaleAB attached but not requested" in unrequested["uncovered"][0]["problem"]
    assert report["mx"]["uncovered"] == unrequested["uncovered"]
    assert _ran(notes) == {os.getpid()} and stages_module.launched() == started

    def ran_where(workers):
        # The libraries with a problem are checked again here; the others in processes only.
        ran = _ran(notes)
        return ran == {os.getpid()} if workers == 1 else len(ran) > 1 and os.getpid() in ran

    for workers in (1, 2, 6):
        with coverage.checking(workers):
            for settled, expected in ((settings, serial), (None, unrequested)):
                _marker(tmp_path)
                # The first library is checked only when the last one's answer has arrived.
                _note_when_answered(monkeypatch, 3, marker)
                section = mx.section(ARCH, found, libraries, None, root, settled)
                assert section == expected and _saved(section) == _saved(expected)
                assert ran_where(workers)
            _marker(tmp_path)
            _note_when_answered(monkeypatch, 3, marker)
            whole = coverage.report(ARCH, [], libraries, out_dir=root, mx_rows=found)
            assert whole == report and _saved(whole) == _saved(report)
            assert ran_where(workers)
    # A check process that dies fails the gate, naming the file it left unchecked.
    cases.steer(monkeypatch, {names[0]: "die"})
    with coverage.checking(3), pytest.raises(coverage.CheckDied, match=f"nn.yaml was {DIED}$"):
        mx.section(ARCH, found, libraries, None, root)
