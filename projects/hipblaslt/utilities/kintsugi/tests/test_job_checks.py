# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A job's gate and freeze have the parses of the libraries' logic files made ahead in check
processes, and are the gate and the freeze of one process: their own code reads, hashes and
judges every file, and takes from a check process only the parse of the bytes it has read
itself.

Real spawned check processes (``job_check_cases``) on jobs of the stub harness
(``parallel_harness``) and of the fake workers. Where the order of events matters the test
fixes it from this process, with a marker file a parse waits for. No generator, scorer or
GPU.
"""

import contextlib
import datetime
import hashlib
import io
import json
import multiprocessing
import os
import stat
import tempfile
import threading
import time
import types
from pathlib import Path

import pytest
import yaml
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
MX_LABEL = "f8->bf16/f32"
MX_MODE = "BLOCK"  # a block scale mode, to the stubbed catalog below
WAIT = 60  # seconds a test waits for a thread before it fails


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
    """Every test ends without a live check process and without a journal directory of one,
    and with nothing stated on its thread."""
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    yield
    assert multiprocessing.active_children() == []
    assert list(scratch.glob("kintsugi-probes-*")) == []
    # No parse gave up waiting for its marker: no order of events went unobserved.
    assert list(tmp_path.rglob(f"*{cases.MISSED}")) == []
    assert getattr(coverage._STATED, "stated", None) is None
    assert getattr(coverage._STATED, "block", None) is None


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
    def watched(self, wanted=None, *more):
        claim = [wanted]
        found.append(claim)
        try:
            with slots(self, wanted, *more) as count:
                claim += [count, self._used]
                yield count
        finally:
            claim.append(self._used)

    monkeypatch.setattr(budget_module.Budget, "slots", watched)
    return found


@pytest.fixture
def taken(monkeypatch):
    """Whether each lookup of a block found a parse made ahead, in the lookups' order."""
    found, take = [], coverage._Ahead.take

    def watched(self, parse, data):
        answer = take(self, parse, data)
        found.append(answer[0])
        return answer

    monkeypatch.setattr(coverage._Ahead, "take", watched)
    return found


def _files(tmp_path, contents, name="file"):
    """Files that hold ``contents`` (bytes), in a directory of their own."""
    directory = tmp_path / name
    directory.mkdir(exist_ok=True)
    files = [directory / f"{index}.yaml" for index in range(len(contents))]
    for path, data in zip(files, contents):
        path.write_bytes(data)
    return files


def _parsed(workers, files, parse=cases.parse, **options):
    """``[parse(bytes) for each file]`` as a loop over a job's logic files makes them: each
    file read here, its parse looked up, where ``workers`` says."""
    stated = coverage.checking(workers) if workers is not None else contextlib.nullcontext()
    with stated, coverage.ahead(parse, files, **options):
        return [coverage.parsed(parse, Path(path).read_bytes()) for path in files]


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
    logic files parsed where ``workers`` says."""
    _thaw(root)
    result, sha256 = _sealed(root)
    stated = coverage.checking(workers) if workers is not None else contextlib.nullcontext()
    with stated:
        return freeze.freeze(root, result, sha256), *_state(root)


def _refusal(root, workers):
    """Why the job's freeze is refused; nothing may be written or made read-only."""
    _thaw(root)
    result, sha256 = _sealed(root)
    before = _state(root)
    stated = coverage.checking(workers) if workers is not None else contextlib.nullcontext()
    with stated, pytest.raises(freeze.FreezeError) as refused:
        freeze.freeze(root, result, sha256)
    assert _state(root) == before and not before[0]
    return str(refused.value)


def _row(root, label, layout):
    rows = _sealed(root)[0]["libraries"]
    return next(row for row in rows if (row["type"], row["layout"]) == (label, layout))


def _record(root, label, layout):
    return Path(_row(root, label, layout)["logic_file"]).parent / f"record_{layout}.json"


def _notes(tmp_path):
    notes = tmp_path / "notes"
    notes.mkdir(exist_ok=True)
    return notes


def _ran(notes):
    """The processes that noted a parse, and the notes removed."""
    found = {int(note.name) for note in notes.iterdir()}
    for note in notes.iterdir():
        note.unlink()
    return found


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


def _release(pipe):
    """Let go whoever still waits to open ``pipe``: a writer writes to nobody, a reader
    reads nothing."""
    held = []
    for how in (os.O_RDONLY, os.O_WRONLY):
        with contextlib.suppress(OSError):
            held.append(os.open(pipe, how | os.O_NONBLOCK))
    for descriptor in held:
        os.close(descriptor)


def _saved(value):
    """``value`` as a job record holds it: what two gates must agree on to the letter."""
    return json.dumps(value, sort_keys=True, default=str)


# --- parses made ahead: a function of the bytes, looked up by the bytes -----------------------


def test_nothing_stated_parses_in_place(tmp_path, monkeypatch):
    files = _files(tmp_path, [b"zero", b"one", b"two"])
    here = [cases.parse(path.read_bytes()) for path in files]
    assert {found["pid"] for found in here} == {os.getpid()}
    started = stages_module.launched()
    with _no_pool(monkeypatch):
        assert _parsed(None, files) == here  # nothing stated around the block
        assert _parsed(1, files) == here  # one process is this one
        assert _parsed(8, files[:1]) == here[:1]  # one file needs none either
        # Without a block, and for bytes no block was told of, a lookup is the parse.
        assert coverage.parsed(cases.parse, b"zero") == here[0]
        with coverage.checking(3):
            assert coverage.parsed(cases.parse, b"one") == here[1]
    assert stages_module.launched() == started


def test_a_parse_made_ahead_is_returned_for_the_same_bytes(tmp_path, taken):
    contents = [b"file %d " % index + b"x" * index for index in range(8)]
    files = _files(tmp_path, contents)
    here = [cases.parse(data) for data in contents]
    for workers in (2, 8, 20):
        found = _parsed(workers, files)
        # Every value is the parse of the file's bytes, made by a check process.
        assert [dict(value, pid=0) for value in found] == [dict(value, pid=0) for value in here]
        assert os.getpid() not in {value["pid"] for value in found}, workers
    assert taken == [True] * 24
    # Bytes the block was not told of, and bytes of another parse, are parsed here.
    with coverage.checking(3), coverage.ahead(cases.parse, files):
        assert coverage.parsed(cases.parse, b"other bytes")["pid"] == os.getpid()
        assert coverage.parsed(cases.words, "file 0 ")["pid"] == os.getpid()
        assert coverage.parsed(cases.parse, contents[0])["pid"] != os.getpid()
    assert taken[24:] == [False, False, True]


def test_a_file_changed_after_it_was_read_ahead_is_parsed_as_it_is_read(tmp_path, taken):
    files = _files(tmp_path, [b"first", b"second", b"third"])
    with coverage.checking(3), coverage.ahead(cases.parse, files):
        # The block has read the three files ahead. The second one changes before the
        # loop reads it: its parse is the parse of the bytes the loop reads, made here.
        files[1].write_bytes(b"second, changed")
        found = [coverage.parsed(cases.parse, path.read_bytes()) for path in files]
    assert [value["bytes"] for value in found] == [5, 15, 5]
    assert found[1] == cases.parse(b"second, changed") and found[1]["pid"] == os.getpid()
    assert os.getpid() not in (found[0]["pid"], found[2]["pid"])
    assert taken == [True, False, True]


def test_a_parse_that_raises_is_raised_by_this_process(tmp_path, taken):
    files = _files(tmp_path, [b"good", b"raise this", b"lambda", b"good too"])
    with coverage.checking(4), coverage.ahead(cases.parse, files):
        assert coverage.parsed(cases.parse, b"good")["pid"] != os.getpid()
        # The error, and its words, are the ones of the parse made here.
        with pytest.raises(ValueError, match=f"^no parse of these bytes in process {os.getpid()}$"):
            coverage.parsed(cases.parse, b"raise this")
        # A value that cannot be sent from a check process is made here too.
        assert coverage.parsed(cases.parse, b"lambda")() == os.getpid()
        assert coverage.parsed(cases.parse, b"good too")["pid"] != os.getpid()
    assert taken == [True, False, False, True]


def test_each_lookup_has_a_parse_of_its_own(tmp_path):
    files = _files(tmp_path, [b"list one", b"list two"])
    with coverage.checking(2), coverage.ahead(cases.parse, files):
        first, again = (coverage.parsed(cases.parse, b"list one") for _ in range(2))
        assert first == again and first is not again and first[0] != os.getpid()
        first.append("changed by its reader")
        assert coverage.parsed(cases.parse, b"list one") == again


def test_a_text_is_parsed_ahead_as_open_reads_it(tmp_path, taken):
    texts = ["one two\r\nthree\r\n", "café au lait\n", "plain words\n"]
    files = _files(tmp_path, [text.encode() for text in texts])
    here = []
    for path in files:
        with open(path) as handle:
            here.append(cases.words(handle))
    assert here[0]["words"] == ["one", "two", "three"] and here[0]["lines"] == 2
    with coverage.checking(3), coverage.ahead(cases.words, files, text=True):
        found = []
        for path in files:
            with open(path) as handle:
                found.append(coverage.loaded(cases.words, handle))
        # The same parse of the text open() reads, made by check processes.
        assert [dict(value, pid=0) for value in found] == [dict(value, pid=0) for value in here]
        assert os.getpid() not in {value["pid"] for value in found}
        # A text without a parse made ahead is parsed from the handle, from its start.
        files[2].write_text("other words\n")
        with open(files[2]) as handle:
            assert coverage.loaded(cases.words, handle) == cases.words("other words\n")
        # A text in hand is looked up like the text of a handle.
        assert coverage.parsed(cases.words, texts[1])["pid"] != os.getpid()
        # A handle that cannot go back to its start is parsed as it always was.
        reader, writer = os.pipe()
        with os.fdopen(writer, "w") as out:
            out.write(texts[1])
        with os.fdopen(reader) as handle:
            assert coverage.loaded(cases.words, handle)["pid"] == os.getpid()
    assert taken == [True, True, True, False, True]


def test_an_error_of_a_text_parse_is_the_one_of_the_handle(tmp_path, taken):
    files = _files(tmp_path, [b"Solutions: [1, 2\n", b" \n", b"good: yes\n"])

    def error(parse, path, **stated):
        try:
            with open(path) as handle:
                return coverage.loaded(parse, handle)
        except Exception as raised:  # noqa: BLE001 - what the parse says, with its type
            return type(raised), str(raised)

    alone = [error(yaml.safe_load, files[0]), error(cases.words, files[1])]
    assert alone[0][0] is yaml.parser.ParserError and str(files[0]) in alone[0][1]
    assert alone[1] == (ValueError, f"no words in {files[1]}")
    for parse, path, expected in (
        (yaml.safe_load, files[0], alone[0]),
        (cases.words, files[1], alone[1]),
    ):
        with coverage.checking(3), coverage.ahead(parse, files, text=True):
            # The words name the file, as when the parse reads the handle itself.
            assert error(parse, path) == expected
    assert taken == [False, False]


def test_what_is_read_ahead_never_waits_and_is_never_refused(tmp_path):
    tmp_path = tmp_path.resolve()
    inside = tmp_path / "job"
    inside.mkdir()
    plain, pipe, outside = inside / "plain.yaml", inside / "pipe.yaml", tmp_path / "outside.yaml"
    plain.write_bytes(b"plain\r\n")
    outside.write_bytes(b"outside\n")
    os.mkfifo(pipe)
    links = {name: inside / f"to-{name}" for name in ("plain", "pipe", "outside", "nothing")}
    links["plain"].symlink_to(plain)
    links["pipe"].symlink_to(pipe)
    links["outside"].symlink_to(outside)
    links["nothing"].symlink_to(inside / "nothing")
    kernels = inside / "TensileLibrary_stub.yaml"  # a name every guard refuses
    kernels.write_bytes(b"a library\n")
    read = coverage._read_ahead
    # A regular file in the job, also behind a link, is read: its bytes, or its text.
    assert read(plain, inside=inside) == read(links["plain"], inside=inside) == b"plain\r\n"
    assert read(plain, True, inside) == "plain\n" and read(outside) == b"outside\n"
    # Everything else is not: a file outside the job (also behind a link in it), a
    # directory, a name that leads nowhere.
    for other in (outside, links["outside"], inside, links["nothing"], inside / "none"):
        assert read(other, inside=inside) is None
    written = []

    def writer():  # waits for a reader of the pipe, then writes once
        with open(pipe, "w") as out:
            out.write("once\n")
        written.append(True)

    # A pipe, also behind a link, is never opened for its data: the writer that waits for
    # a reader goes on waiting, and what it writes reaches the reader that comes after.
    with _threads(writer) as (thread,):
        try:
            thread.start()
            assert read(pipe, inside=inside) is None and read(links["pipe"], inside=inside) is None
            assert thread.is_alive() and not written
            assert pipe.read_text() == "once\n"
        finally:
            _release(pipe)
    # Under a guard a path its rules deny is not opened at all: nothing is refused, and
    # nothing is counted for it; an allowed one is read.
    with fakes.session(tmp_path) as active:
        assert read(kernels, inside=inside) is None and read(tmp_path / "denied" / "x") is None
        assert read(plain, inside=inside) == b"plain\r\n"
    assert active.violations == [] and str(kernels) not in active.accessed
    assert str(plain) in active.accessed


def test_what_cannot_be_read_ahead_is_parsed_as_the_loop_reads_it(tmp_path, taken):
    files = _files(tmp_path, [b"zero", b"one", b"two"])
    pipe = tmp_path / "file" / "pipe.yaml"
    os.mkfifo(pipe)
    found = {}

    def writer():
        pipe.write_bytes(b"from a pipe")

    def loop():
        found["parses"] = _parsed(3, [files[0], pipe, files[1], files[2]])

    # The pipe is not read ahead: the loop is its only reader, and parses what it reads.
    with _threads(writer, loop) as threads:
        try:
            for thread in threads:
                thread.start()
            assert _until(lambda: "parses" in found)
        finally:
            _release(pipe)
    assert [value["bytes"] for value in found["parses"]] == [4, 11, 3, 3]
    assert found["parses"][1]["pid"] == os.getpid()
    assert taken == [True, False, True, True]


def test_a_check_process_that_dies_leaves_the_rest_to_this_process(tmp_path, taken):
    contents = [b"zero", b"one", b"die here", b"three", b"four", b"five"]
    files = _files(tmp_path, contents)
    here = [cases.parse(data) if index != 2 else None for index, data in enumerate(contents)]
    with fakes.session(tmp_path) as active:
        with coverage.checking(3), coverage.ahead(cases.parse, files):
            found = [
                coverage.parsed(cases.parse, data) if index != 2 else None
                for index, data in enumerate(contents)
            ]
    # The parses are the ones of one process, whoever made them; once the death is seen
    # nothing more is taken from the pool.
    assert [value and dict(value, pid=0) for value in found] == [
        value and dict(value, pid=0) for value in here
    ]
    assert found[-1]["pid"] == os.getpid() and not taken[-1]
    assert not all(taken)
    # The session's audit holds the processes, none of them as fully reported.
    assert active.children and not any(child["complete"] for child in active.children.values())
    assert not active.violations


def test_a_pool_that_cannot_be_made_or_started_changes_nothing(tmp_path, monkeypatch, taken):
    files = _files(tmp_path, [b"zero", b"one", b"two"])
    here = [cases.parse(path.read_bytes()) for path in files]

    def unmade(*_, **__):
        raise OSError("no descriptor is left for a pool")

    class Unstarted:
        guard = None

        def __init__(self, *_, **__):
            self.left = []

        def __enter__(self):
            return self

        def __exit__(self, kind, error, trace):
            self.left.append(kind)
            return False

        def submit(self, *_):
            raise OSError("no process can be started")

    for pool in (unmade, Unstarted):
        monkeypatch.setattr(discovery, "Probes", pool)
        assert _parsed(3, files) == here
    assert not any(taken)


def test_leaving_a_block_waits_for_the_parses_being_made(tmp_path):
    marker = tmp_path / "marker"
    files = _files(tmp_path, [b"wait %s\n%d" % (str(marker).encode(), index) for index in (0, 1)])
    files += _files(tmp_path, [b"never read ahead %d" % index for index in range(4)], "later")
    started = lambda: len(list(tmp_path.glob("started-*")))  # noqa: E731
    left = []

    def block():
        with fakes.session(tmp_path) as active:
            try:
                with coverage.checking(2), coverage.ahead(cases.parse, files):
                    assert _until(lambda: started() == 2)  # both processes parse, and wait
                    raise KeyError("the loop fails")
            except KeyError:
                left.append(active)

    # The block is left on an error while two parses are being made: it hands out nothing
    # more and waits for them, and ends no process.
    with _threads(block) as (thread,):
        try:
            thread.start()
            assert _until(lambda: started() == 2)
            assert not left and thread.is_alive()
        finally:
            marker.touch()
    assert len(left) == 1 and len(list(tmp_path.glob("ended-*"))) == 2
    # Both processes reported in full, and none of the four later files was parsed.
    children = left[0].children.values()
    assert len(children) == 2 and all(child["complete"] for child in children)


def test_the_check_processes_open_no_file_of_the_job(tmp_path):
    files = _files(tmp_path, [b"file %d" % index for index in range(6)])
    with fakes.session(tmp_path) as active:
        found = _parsed(3, files)
    assert os.getpid() not in {value["pid"] for value in found}
    # Each file was opened by this process alone: read ahead through its pinned
    # descriptor, and read by the loop. What the check processes opened is their own code.
    assert all(active.accessed[str(path)] == 2 for path in files)
    assert all(child["complete"] for child in active.children.values()) and not active.violations


def test_a_budget_lends_its_slots_for_the_block(tmp_path, monkeypatch, machine, grants, taken):
    shared = budget_module.Budget(6)
    files = _files(tmp_path, [b"0123456789%d" % index for index in range(6)])  # 11 bytes each

    def claim(most):  # as a build claims: within its own worker count
        return shared.slots(min(most, 4))

    monkeypatch.setattr(coverage, "POOLED_BYTES", 66)
    with fakes.session(tmp_path) as active:
        with coverage.checking(claim), coverage.ahead(cases.parse, files):
            assert grants == [[4, 4, 4]]  # asked for six, within its four
            found = [coverage.parsed(cases.parse, path.read_bytes()) for path in files]
    assert grants[0][1:] == [4, 4, 0]  # four slots held for the block, then none
    # Never more processes than slots, each under the session's rules and in its audit.
    pids = {value["pid"] for value in found}
    assert os.getpid() not in pids and pids <= set(active.children)
    assert 1 <= len(active.children) <= 4 and all(taken)
    assert all(child["complete"] for child in active.children.values())
    # A budget's own claim is asked for as many slots as there are files.
    monkeypatch.setattr(coverage, "POOLED_BYTES", 33)
    assert len(_parsed(shared.slots, files[:3])) == 3 and grants[1] == [3, 3, 3, 0]
    # The slots come back from a block that is left on an error.
    with pytest.raises(KeyError), coverage.checking(claim), coverage.ahead(cases.parse, files):
        raise KeyError("the loop fails")
    assert grants[2][1:] == [4, 4, 0]
    # Files too small to pay for processes: nothing is claimed, the parses are made here;
    # so are they on a claim that is granted one slot, which is given back at once.
    here = [cases.parse(path.read_bytes()) for path in files]
    monkeypatch.setattr(coverage, "POOLED_BYTES", 67)
    with _no_pool(monkeypatch):
        assert _parsed(claim, files) == here and len(grants) == 3
        monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
        with coverage.checking(lambda most: shared.slots(1)), coverage.ahead(cases.parse, files):
            assert grants[3] == [1, 1, 1, 0]
    with shared.slots() as free:
        assert free == 6


def test_a_block_waits_for_a_slot_and_holds_it_until_it_is_left(tmp_path, monkeypatch, machine):
    shared = budget_module.Budget(2)
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    marker = tmp_path / "marker"
    files = _files(tmp_path, [b"wait %s\n%d" % (str(marker).encode(), index) for index in (0, 1)])
    started = lambda: len(list(tmp_path.glob("started-*")))  # noqa: E731
    found = {}

    def block():
        found["parses"] = _parsed(shared.slots, files)

    def another_build():
        try:
            with shared.slots(1):
                found["ended before"] = len(list(tmp_path.glob("ended-*")))
        finally:
            marker.touch()

    with _threads(block, another_build) as (first, other):
        try:
            with shared.slots() as held:  # a build that holds both slots
                assert held == 2
                first.start()
                assert _until(lambda: len(shared._claims) == 1)  # the block's claim waits
                assert started() == 0 and "parses" not in found
            # Given the slots, both parses are being made. A build that asks for one slot
            # now waits as long as they are, although they do nothing but wait themselves.
            assert _until(lambda: started() == 2)
            other.start()
            assert _until(lambda: len(shared._claims) == 1)
            assert "ended before" not in found
        finally:
            marker.touch()
    # It was granted its slot only when both parses had ended and the block was left.
    assert found["ended before"] == 2
    assert os.getpid() not in {value["pid"] for value in found["parses"]}


def test_what_is_stated_is_stated_on_its_thread_only(tmp_path):
    files = _files(tmp_path, [b"zero", b"one", b"two"])
    here = [cases.parse(path.read_bytes()) for path in files]
    found = {}

    def elsewhere():
        found["thread"] = _parsed(None, files)

    assert _parsed(None, files) == here
    with coverage.checking(3):
        made = _parsed(None, files)
        with coverage.checking(1):
            assert _parsed(None, files) == here
        again = _parsed(None, files)
        with _threads(elsewhere) as (thread,):
            thread.start()
        # A block within a block makes nothing ahead: the outer one is the thread's.
        with coverage.ahead(cases.parse, files), coverage.ahead(cases.words, files):
            assert coverage.parsed(cases.parse, b"zero")["pid"] != os.getpid()
    for parses in (made, again):
        assert os.getpid() not in {value["pid"] for value in parses}
    assert found["thread"] == here and _parsed(None, files) == here
    with pytest.raises(KeyError), coverage.checking(3):
        raise KeyError("stated around an error")
    assert _parsed(None, files) == here  # restored after an error too


# --- the freeze --------------------------------------------------------------------------------


def test_a_freeze_is_the_same_bytes_with_its_parses_made_ahead(tmp_path, monkeypatch, taken):
    root, result = _job(tmp_path, monkeypatch, LABELS)
    built = (result["freeze"], *_state(root))
    assert result["freeze"]["status"] == "frozen" and built[1].keys() == set(FILES)
    assert stat.S_IMODE((root / freeze.RECORD).stat().st_mode) & 0o222 == 0
    notes = _notes(tmp_path)
    monkeypatch.setattr(freeze, "_solutions_of", cases.solutions)
    cases.steer(monkeypatch, {"notes": str(notes)})
    for workers in (None, 1, 2, 5):
        assert _refreeze(root, workers) == built, workers
        assert freeze.verify(root)["status"] == "verified"
        # Parsed here, or every published logic file by a check process.
        ran = _ran(notes)
        assert ran == {os.getpid()} if workers in (None, 1) else ran and os.getpid() not in ran
    assert taken == [True] * 16  # eight published libraries, twice with check processes
    # Rows that can be read once are not read ahead; the freeze is the same.
    _thaw(root)
    record, sha256 = _sealed(root)
    record["libraries"] = iter(record["libraries"])
    with coverage.checking(3), _no_pool(monkeypatch):
        assert (freeze.freeze(root, record, sha256), *_state(root)) == built
    # An edited library is still caught by verification.
    logic = Path(_row(root, "a", "NN")["logic_file"])
    logic.chmod(0o644)
    logic.write_bytes(logic.read_bytes() + b"# edited\n")
    assert freeze.verify(root)["status"] == "mismatch"


def test_a_freeze_of_base_and_mx_libraries_is_the_same_bytes(tmp_path, monkeypatch):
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
    monkeypatch.setattr(freeze, "_solutions_of", cases.solutions)
    cases.steer(monkeypatch, {"notes": str(notes)})
    for workers in (None, 2, 6):
        stated = coverage.checking(workers) if workers else contextlib.nullcontext()
        with stated:
            states.append((freeze.freeze(root, result, sha256), *_state(root)))
        assert freeze.verify(root)["status"] == "verified"
        ran = _ran(notes)
        assert ran == {os.getpid()} if workers is None else ran and os.getpid() not in ran
        _thaw(root)
    assert states[1] == states[0] and states[2] == states[0]
    frozen = json.loads(states[0][1][freeze.RECORD])
    assert len(frozen["published"]) == 4 and len(frozen["mx_published"]) == 2
    assert [item["mx"] for item in frozen["mx_published"]] == [plan["case"] for plan in plans]


def test_a_freeze_without_anything_stated_makes_no_process(tmp_path, monkeypatch, grants):
    root, result = _job(tmp_path, monkeypatch)
    built = (result["freeze"], *_state(root))
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    with _no_pool(monkeypatch):
        assert _refreeze(root, None) == built
    assert grants == []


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
def test_a_refused_freeze_is_refused_the_same_with_check_processes(
    tmp_path, monkeypatch, kind, reason
):
    root, _ = _job(tmp_path, monkeypatch)
    _thaw(root)
    for label, layout in (("a", "NT"), ("b", "TT")):  # the second library and the last
        _damage(root, label, layout, kind)
    serial = _refusal(root, None)
    assert serial.startswith(f"a NT: {reason}")
    for workers in (2, 8):
        assert _refusal(root, workers) == serial, workers


@pytest.mark.parametrize("kind", ["record", "logic"])
def test_an_error_that_is_no_refusal_is_the_same_error(tmp_path, monkeypatch, kind):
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
        stated = coverage.checking(workers) if workers else contextlib.nullcontext()
        with stated, pytest.raises((AttributeError, yaml.YAMLError)) as error:
            freeze.freeze(root, result, sha256)
        raised.append((type(error.value), str(error.value)))
        assert not any((root / name).exists() for name in FILES)
    assert raised[0] == raised[1] and raised[0][1]


def test_files_changed_while_a_job_is_frozen_are_judged_as_they_are_read(tmp_path, monkeypatch):
    root, _ = _job(tmp_path, monkeypatch)
    _thaw(root)
    first, second = _record(root, "a", "NN"), _record(root, "a", "NT")
    logic = Path(_row(root, "a", "TN")["logic_file"])
    saved = {path: tmp_path / f"saved-{index}" for index, path in enumerate((first, second, logic))}
    for path, copy in saved.items():
        copy.write_bytes(path.read_bytes())
    bad, edited = tmp_path / "bad.json", tmp_path / "edited.yaml"
    bad.write_text("no record\n")
    edited.write_bytes(logic.read_bytes() + b"# edited\n")
    monkeypatch.setattr(freeze, "_reconcile", cases.reconcile)

    def refusals(edits):
        found = []
        for workers in (None, 3):
            for path, copy in saved.items():  # as the build left the job
                path.write_bytes(copy.read_bytes())
            first.write_bytes(bad.read_bytes())  # the first row's record cannot be read
            cases.steer(monkeypatch, {"edits": edits})
            found.append(_refusal(root, workers))
        return found

    wrong = "unreadable record, audit or logic file: "
    # The first record is bad when the freeze starts, and stays so: refused there.
    alone = refusals({})
    assert alone[0] == alone[1] and alone[0].startswith(f"a NN: {wrong}")
    # Before the first row is reconciled its record is put right and the second row's is
    # spoiled: the first row passes and the second is refused, with check processes as
    # without, because the rows are read and judged by the same code in the same order.
    swapped = refusals({"a NN": [[str(saved[first]), str(first)], [str(bad), str(second)]]})
    assert swapped[0] == swapped[1] and swapped[0].startswith(f"a NT: {wrong}")
    # A logic file edited after it was read ahead, before its row is reconciled: its row
    # is judged on the edited bytes, whose parse is then made in place.
    edits = {"a NN": [[str(saved[first]), str(first)]], "a TN": [[str(edited), str(logic)]]}
    changed = refusals(edits)
    assert changed[0] == changed[1]
    assert (
        changed[0] == "a TN: the file's bytes are not the ones the worker validated and published"
    )


def test_a_freeze_goes_on_in_this_process_when_a_check_process_dies(tmp_path, monkeypatch, taken):
    root, result = _job(tmp_path, monkeypatch)
    built = (result["freeze"], *_state(root))
    logic = Path(_row(root, "a", "TN")["logic_file"])
    notes = _notes(tmp_path)
    monkeypatch.setattr(freeze, "_solutions_of", cases.solutions)
    cases.steer(
        monkeypatch,
        {"notes": str(notes), "die": [hashlib.sha256(logic.read_bytes()).hexdigest()]},
    )
    with fakes.session(tmp_path) as active:
        # The process that parses the third library's file ends: the freeze is the build's.
        assert _refreeze(root, 3) == built
    assert os.getpid() in _ran(notes) and not all(taken) and not taken[-1]
    assert active.children and not any(c["complete"] for c in active.children.values())
    assert not active.violations


# --- a build -----------------------------------------------------------------------------------


def test_a_build_parses_ahead_on_its_budget_and_gives_the_same_job(
    tmp_path, monkeypatch, machine, grants
):
    gated = []
    harness.install(monkeypatch, LABELS)
    harness.steer(monkeypatch, 0, {"b NT": "raise"})
    gate = coverage.report

    def report(*arguments, **options):
        gated.append((sorted(options), getattr(coverage._STATED, "stated", None)))
        return gate(*arguments, **options)

    def build(name):
        return harness.build(tmp_path / name / "job", 3)

    monkeypatch.setattr(coverage, "report", report)
    serial = build("serial")
    # A job this small claims nothing: its files are parsed in the build's process.
    assert grants == []
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    pooled = build("pooled")
    assert harness.comparable(pooled) == harness.comparable(serial)
    assert pooled["freeze"]["libraries"] == 7 and pooled["timing"]["freeze_check"] == "verified"
    # The freeze claimed the build's slots, as many as its seven libraries can use within
    # the build's three workers, and gave them back.
    assert grants == [[3, 3, 3, 0]]
    stage = {entry["stage"]: entry for entry in pooled["timing"]["stages"]}["freeze"]
    assert stage["processes_started"] in (None, 1, 2, 3) and stage["workers"] == 1
    before = {entry["stage"]: entry for entry in serial["timing"]["stages"]}["freeze"]
    assert before["processes_started"] in (None, 0)
    # The harness's gate reads no file. The same claim was stated around it, its arguments
    # are the ones it always had, and nothing stays stated after the build.
    options, claim = gated[-1]
    assert callable(claim) and "workers" not in options
    assert getattr(coverage._STATED, "stated", None) is None


def test_a_withdrawn_job_is_the_same(tmp_path, monkeypatch, grants):
    failures = {"a TN": "die"}  # a worker without an audit withdraws every library
    serial = _job(tmp_path, monkeypatch, failures=failures, name="serial")[1]
    monkeypatch.setattr(coverage, "POOLED_BYTES", 0)
    root, pooled = _job(tmp_path, monkeypatch, failures=failures, name="pooled")
    assert harness.comparable(pooled) == harness.comparable(serial)
    assert all(row["logic_file"] is None for row in pooled["libraries"])
    assert pooled["verdict"] == {"status": "failed", "reasons": ["no library file was written"]}
    assert "freeze" not in pooled and not any((root / name).exists() for name in FILES)
    assert grants == []  # no published library: nothing to parse


def test_a_build_with_a_refused_freeze_is_the_same(tmp_path, monkeypatch, machine, grants):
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
    assert saved[0] == saved[1] and saved[0]["freeze"] == pooled["freeze"]


# --- the gate ----------------------------------------------------------------------------------

LOGIC = {
    "nn.yaml": "DefaultSolution: {MXScaleFormat: NoSwizzle}\nSolutions:\n- {Name: one}\n- {Name: two}\n",
    "nt.yaml": "Solutions:\n- {Name: one, MXScaleFormat: HostPreSwizzle}\n",  # another layout
    "tn.yaml": "Solutions: [1, 2\n",  # not YAML
    "tt.yaml": "Solutions:\r\n- {Name: café, MXScaleFormat: InMemorySwizzle}\r\n",
    "empty.yaml": "Solutions: []\n",
}


def _case(layout, store="column"):
    return mx.Case(MX_LABEL, layout, MX_MODE, MX_MODE, store, "column")


def _mx_row(case):
    passed = {"status": "pass", "reason": ""}
    return {"case": mx.case_id(case), "status": "served", "stage": None, "stages": {"api": passed}}


def _catalog(monkeypatch):
    """The catalog without the generator: one type, and one scale mode that needs the
    natural scale layouts."""
    monkeypatch.setattr(coverage, "candidates", lambda: {MX_LABEL: {"key": ["F8", "F8", "B", "S"]}})
    monkeypatch.setattr(mx, "modes", lambda: {MX_MODE: {"need": "Natural"}})


def test_the_solutions_of_an_mx_library_are_judged_the_same(tmp_path, monkeypatch, taken):
    _catalog(monkeypatch)
    files = [tmp_path / name for name in LOGIC]
    for path in files:
        path.write_text(LOGIC[path.name], newline="")
    case = _case("NN")
    with _no_pool(monkeypatch):
        serial = [mx.solutions_problem(path, case) for path in [*files, tmp_path / "none.yaml"]]
    assert serial[0] is None and serial[3] is None
    assert serial[1].startswith("solutions declare MXScaleFormat ['HostPreSwizzle']")
    # The words of an unreadable file name it, as the parse of its handle does.
    assert serial[2].startswith("unreadable solutions: ") and str(files[2])[:40] in serial[2]
    assert serial[4].startswith("solutions declare MXScaleFormat nothing")
    assert serial[5].startswith("unreadable solutions: [Errno 2]")
    for workers in (2, 6):
        with coverage.checking(workers), coverage.ahead(yaml.safe_load, files, text=True):
            found = [mx.solutions_problem(path, case) for path in [*files, tmp_path / "none.yaml"]]
        assert found == serial, workers
    # Each readable file's parse came from a check process; the one that is no YAML was
    # parsed again here, for its words; the missing one is not parsed at all.
    assert taken == [True, True, False, True, True] * 2


def test_the_mx_gate_is_the_same_with_its_parses_made_ahead(tmp_path, monkeypatch, taken):
    _catalog(monkeypatch)
    root = (tmp_path / "job").resolve()
    root.mkdir()
    served = [_case(layout) for layout in LAYOUTS] + [_case("TN", "swizzled")]
    found = {MX_LABEL: ([_mx_row(case) for case in served], {})}

    def artifact(arch, case, path, out_dir, attached=None, requested=()):
        # Stands in for the header check, which needs the generator; the solutions are
        # judged by ``mx.solutions_problem`` itself.
        if not Path(path).resolve().is_relative_to(out_dir):
            return f"logic file outside the job's directory: {Path(path).name}"
        return mx.solutions_problem(path, case)

    monkeypatch.setattr(mx, "artifact_problem", artifact)

    def library(case, name, outcome="accepted"):
        (root / name).write_text(LOGIC[name], newline="")
        row = dict(type=MX_LABEL, layout=case.layout, mx=mx.case_id(case), outcome=outcome)
        return dict(row, logic_file=str(root / name))

    libraries = [
        library(served[0], "nn.yaml"),
        library(served[1], "nt.yaml"),  # solutions of another scale layout
        library(served[2], "tn.yaml"),  # not YAML
        library(served[3], "tt.yaml", outcome="failed"),  # not accepted: not judged
        library(served[4], "empty.yaml"),
    ]
    names = [mx.case_id(case) for case in served]
    with _no_pool(monkeypatch):
        serial = mx.section(ARCH, found, libraries, None, root)
        report = coverage.report(ARCH, [], libraries, out_dir=root, mx_rows=found)
    assert serial["covered"] == [names[0]]
    assert [item["case"] for item in serial["uncovered"]] == names[1:]
    assert serial["uncovered"][1]["problem"].startswith("unreadable solutions: ")
    assert report["mx"]["uncovered"] == serial["uncovered"] and not taken
    for workers in (2, 6):
        with coverage.checking(workers):
            whole = coverage.report(ARCH, [], libraries, out_dir=root, mx_rows=found)
        assert whole == report and _saved(whole) == _saved(report), workers
    # The three accepted files that are YAML were parsed by check processes, the one that
    # is not was parsed again by the gate, for its words; the failed library's was not read.
    assert taken == [True, True, False, True] * 2


def test_a_parse_made_ahead_is_the_parse_in_every_value(tmp_path, monkeypatch, taken):
    root, result = _job(tmp_path, monkeypatch)
    logic = [Path(row["logic_file"]) for row in result["libraries"] if row["logic_file"]]
    odd = _files(
        tmp_path,
        [
            b"a: &one [1, 2.5, 0x1F, 1e3, .inf]\nb: *one\nc: {x: ~, y: true, z: 2026-12-25}\n",
            b"things: !!set {one, two}\ntext: |\n  kept\r\n  lines\n",
            "café: [été, 'naïve']\n\ufeffbom: 1\n".encode(),
        ],
    )
    assert len(logic) >= 8
    # The solution UIDs of every logic file of a job, parsed here and by a check process.
    here = [freeze._solutions_of(path.read_bytes()) for path in logic]
    with coverage.checking(4), coverage.ahead(freeze._solutions_of, logic):
        assert [freeze._solutions_in(path.read_bytes()) for path in logic] == here
    assert taken == [True] * len(logic)
    # The whole document of every one, and of YAML with anchors, sets, dates, a byte order
    # mark and both kinds of line end, as yaml.safe_load reads the open file.
    files, documents = [*logic, *odd], []
    for path in files:
        with open(path) as handle:
            documents.append(yaml.safe_load(handle))
    with coverage.checking(4), coverage.ahead(yaml.safe_load, files, text=True):
        for path, document in zip(files, documents):
            with open(path) as handle:
                found = coverage.loaded(yaml.safe_load, handle)
            assert found == document and _typed(found) == _typed(document), path.name
    assert taken[len(logic) :] == [True] * len(files)


def _typed(value):
    """``value`` with the type of every part of it: equal values of other types differ."""
    if isinstance(value, dict):
        return sorted((repr(_typed(key)), _typed(item)) for key, item in value.items())
    if isinstance(value, (list, tuple, set, frozenset)):
        parts = [_typed(item) for item in value]
        return type(value).__name__, sorted(map(repr, parts)) if isinstance(value, set) else parts
    return type(value).__name__, repr(value)


def test_the_loaded_text_is_what_the_handle_holds(tmp_path):
    # The text a block reads ahead is the text open() gives the parse: one decoding and
    # one treatment of line ends, whatever the bytes.
    for data in (b"a\r\nb\rc\n", "\ufeffbom\n".encode(), b"\xff\xfe not text"):
        path = tmp_path / "text"
        path.write_bytes(data)
        try:
            with open(path) as handle:
                text = handle.read()
        except ValueError:
            text = None
        assert coverage._read_ahead(path, True) == text
        assert coverage._read_ahead(path) == data
    assert io.TextIOWrapper(io.BytesIO(b"a\r\n")).read() == "a\n"
