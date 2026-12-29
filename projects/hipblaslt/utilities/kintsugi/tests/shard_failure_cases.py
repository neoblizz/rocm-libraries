# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Failures injected into a sharded zero-shot build, in real processes over one directory.

The libraries are the stub's (``parallel_harness``) and the manifest is the fixed one of
``shard_cases``; this module adds what a failure needs. ``worker`` is the library of every
process started here: it notes each start and, where ``STEER`` says, dies on its first
attempt, holds until a test releases it, or returns a record that must not be believed.
``start`` runs a worker host and ``coordinate`` a build, each in a session of its own that a
test can kill (``python -m kintsugi.tests.shard_failure_cases work|build ...``).
``STEER["host"]`` makes such a process fail in a chosen way (``_inject``): stale listings, a
garbled claim or outcome, a write or a read that fails once, an end in the middle of a
publication, a violation of its own guard, lookups remembered as a network filesystem's
client remembers them, or the manifest the module computes with parts read differently.
"""

import contextlib
import errno
import hashlib
import json
import os
import platform
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import coverage, driver, provenance, shards

from . import budget_wiring_cases as wiring
from . import parallel_harness as harness
from . import shard_cases as cases

# JSON, see ``worker`` and ``_inject``: {"notes": directory, "die_first": [library],
# "die_one": true, "trespass_first": [library],
# "hold": {library: "before" | "after" | "deaf"}, "release": file,
# "cheat_first": {library: how}, "host": {"stale": {directory: "always" | "flaky"},
# "garble": [file, how], "unreadable": true, "crash": file, "stall": [named, release],
# "lost": file, "violate": file,
# "cached": true, "lookups": "noted", "pause": [file, release], "manifest": "real",
# "reads": {part: value}}}
STEER = "SHARD_FAILURE_CASES"
MODULE = "kintsugi.tests.shard_failure_cases"
MANIFEST = shards.manifest  # the module's own: ``cases.install`` puts the stub's in its place
LABELS = cases.LABELS
LAYOUTS = ("NN", "NT", "TN", "TT")
NAMES = [f"{label} {layout}" for label in LABELS for layout in LAYOUTS]
# What a cheat plants: a file named with MARK, or bytes that hold PLANTED. A refusal may
# quote the name; nothing quotes the bytes.
MARK = "not-what-the-worker-wrote"
PLANTED = "planted by a process that must not be believed"
SIBLING = {"NN": "TT", "NT": "NN", "TN": "NN", "TT": "NN"}  # another layout of a type
HOLD_S = 600.0  # a held library that no one releases goes on after this long
# Exit status of ``build``: the job was built, or what the build raised.
BUILT, CANCELLED, REFUSED, FAILED = 0, 7, 8, 9
CRASHED = 70  # of a build that ``STEER["host"]["crash"]`` ends
PUBLICATION = "a file of a library"  # a value of that ``crash``


def steering():
    return json.loads(os.environ.get(STEER) or "{}")


def _note(steer, name, document):
    """Write the note ``name``, whole, into the notes directory of the test."""
    if steer.get("notes"):
        path = Path(steer["notes"], name)
        hidden = path.with_name(f".{name}")
        hidden.write_text(json.dumps(document))
        os.replace(hidden, path)


def _first(steer, mark):
    """Whether this is the first call with ``mark`` over every process of the test."""
    try:
        os.close(os.open(Path(steer["notes"], mark), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        return False
    return True


def _hold(steer, mark, mine, deaf=False):
    """Wait until the test releases this library (the file ``release``, or that name with
    ``-label-layout`` for this library alone), its pool stops it, or its host is gone, and
    note which it was (``unheld``). ``deaf``: it does not listen to its pool, as a library
    deep in a derivation does not."""
    parent, deadline = os.getppid(), time.monotonic() + HOLD_S
    files = [steer["release"], f"{steer['release']}-{mine['library'].replace(' ', '-')}"]
    _note(steer, f"held-{mark}", mine)
    why = None
    while why is None:
        if any(os.path.exists(file) for file in files):
            why = "released"
        elif not deaf and driver._stopped():
            why = "stopped"
        elif os.getppid() != parent:
            why = "orphaned"
        elif time.monotonic() > deadline:
            why = "forgotten"
        else:
            time.sleep(0.02)
    _note(steer, f"unheld-{mark}", dict(mine, why=why))


def _marked(tree, awaited):
    """Write the mark the stub waits for into its stage, once the stub has made the tree."""
    deadline = time.monotonic() + harness.WAIT_S
    while not tree.is_dir() and time.monotonic() < deadline:
        time.sleep(0.01)
    with contextlib.suppress(OSError):
        (tree / ".stub-finished-{}-{}".format(*awaited)).write_text("")


def offspring():
    """The child processes of this process."""
    found, tasks = set(), list(Path("/proc/self/task").glob("*/children"))
    for path in tasks:
        with contextlib.suppress(OSError, ValueError):
            found.update(int(pid) for pid in path.read_text().split())
    if not tasks:  # a kernel that does not list them
        mine = os.getpid()
        found.update(pid for pid in _processes() if (_stat(pid) or (None, None))[1] == mine)
    return found


def _watched(steer, mark, mine):
    """Note the child processes of this process as they appear: a library's helpers."""
    seen = set()
    while True:
        found = offspring()
        if found - seen:
            seen |= found
            _note(steer, f"children-{mark}", dict(mine, children=sorted(seen)))
        time.sleep(0.02)


def _trespassing(steer, path):
    """Make the stub's synthesis in this process write the file ``path`` first: under the
    guard of its library, as a mistaken path in a real synthesis would be. A note says
    what the write did (``trespasses``)."""
    plain = harness.synthesize

    def synthesize(*arguments, **options):
        denied = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(PLANTED)
        except OSError as error:  # a guard that denies it raises
            denied = type(error).__name__
        _note(steer, f"trespass-{os.getpid()}", {"file": str(path), "denied": denied})
        return plain(*arguments, **options)

    harness.synthesize = synthesize


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _cheated(record, how, label, layout, options):
    """``record`` as a library process that must not be believed returns it, after planting
    in its stage what the record then names, or does not name. Each cheat is one fault: what
    it does not touch stays as the worker wrote it."""
    tree, slug = Path(options["stage"]), driver.slug(label)
    written = dict(record["written"])
    logic = f"{slug}/{Path(record['logic_file']).name}"
    if how == "another record":  # not the one its staged record file holds
        return dict(record, certificate=dict(record["certificate"], passes=False))
    if how == "outside its stage":
        (tree.parent / f"{MARK}.txt").write_text(PLANTED)
        written[f"{slug}/../../{MARK}.txt"] = _sha(PLANTED)
    elif how == "a linked directory":  # the library's own, moved out of the tree
        os.replace(tree / slug, tree.parent / "moved")
        (tree / slug).symlink_to(tree.parent / "moved", target_is_directory=True)
    elif how == "another library's name":
        other = "b" if slug != "b" else "a"
        (tree / other).mkdir(exist_ok=True)
        (tree / other / f"record_{layout}.json").write_text(json.dumps({"fake": PLANTED}))
        written[f"{other}/record_{layout}.json"] = _sha(json.dumps({"fake": PLANTED}))
    elif how == "a sibling's record":  # a name no library may give a file of its own
        (tree / slug / f"record_{SIBLING[layout]}.json").write_text(json.dumps({"fake": PLANTED}))
        written[f"{slug}/record_{SIBLING[layout]}.json"] = _sha(json.dumps({"fake": PLANTED}))
    elif how == "a sibling's logic file":
        # A record that is in order but for the name of its logic file, which is the one
        # another library of its type writes: the record file and ``written`` agree with it.
        name = Path(logic).name.replace(f"_{layout}.", f"_{SIBLING[layout]}.")
        os.replace(tree / logic, tree / slug / name)
        record = dict(record, logic_file=str(Path(record["logic_file"]).with_name(name)))
        stated = {key: value for key, value in record.items() if key != "written"}
        data = (json.dumps(stated, indent=1, default=str) + "\n").encode()
        (tree / slug / f"record_{layout}.json").write_bytes(data)
        written[f"{slug}/{name}"] = written.pop(logic)
        written[f"{slug}/record_{layout}.json"] = hashlib.sha256(data).hexdigest()
    elif how == "other bytes":  # than the ones the worker hashed
        with open(tree / logic, "a", encoding="utf-8") as file:
            file.write(f"# {PLANTED}\n")
    elif how == "no sha256":
        written[logic] = None
    elif how == "a wrong sha256":
        written[logic] = "0" * 64
    elif how == "an unnamed file":
        (tree / slug / f"{MARK}.txt").write_text(PLANTED)
    elif how == "a link for a file":  # to the same bytes, outside the tree
        elsewhere = tree.parent / "elsewhere.yaml"
        os.replace(tree / logic, elsewhere)
        (tree / logic).symlink_to(elsewhere)
    elif how == "an unnamed link":
        (tree / slug / "link.txt").symlink_to(tree / logic)
    elif how == "a kept link":  # to the staged logic file, beside the tree
        os.link(tree / logic, tree.parent / "kept.yaml")
    else:
        raise ValueError(how)
    return dict(record, written=written)


def worker(arch, label, layout, out_dir, deny, options):
    """``harness.worker`` in a library process, steered by the ``STEER`` of its host.

    ``notes``: a directory that gets a note per library process started (``starts``), per
    library held (``held``; ``unheld`` says why it went on), per record returned
    (``ended``, with the solution UIDs the process wrote) and per cheat, and the marks of
    what happens once. ``die_first``: libraries whose first process (over all hosts) dies
    as the stub's ``die`` failure does, before it publishes; ``die_one``: the first library
    process that is not held does. ``trespass_first``: libraries whose first process writes
    a file into the job itself, outside its stage, while its guard watches. ``hold``:
    libraries that wait, before synthesis (``deaf``: without listening to their pool) or
    after writing every file, until the test releases them (``_hold``). ``cheat_first``:
    ``{library: how}``, a record that must not be believed (``_cheated``), once.
    """
    steer, name = steering(), f"{label} {layout}"
    stage = options.get("stage")
    mine = {
        "library": name,
        "attempt": Path(stage).parent.name if stage else None,  # "<task>.<attempt>"
        "pid": os.getpid(),
        "group": os.getpgid(0),
        "session": os.getsid(0),
    }
    mark = f"{label}-{layout}.{os.getpid()}.{os.urandom(3).hex()}"  # of this call alone
    _note(steer, f"start-{mark}", mine)
    how = steer.get("hold", {}).get(name)
    if how in ("before", "deaf"):
        _hold(steer, mark, mine, deaf=how == "deaf")
    if (name in steer.get("die_first", ()) and _first(steer, f"died-{label}-{layout}")) or (
        steer.get("die_one") and _first(steer, "died-one")
    ):
        _note(steer, f"dying-{mark}", mine)
        threading.Thread(target=_watched, args=(steer, mark, mine), daemon=True).start()
        stub = json.loads(os.environ.get(harness.STUB_ENV) or "{}")
        stub["failures"] = dict(stub.get("failures") or {}, **{name: "die"})
        os.environ[harness.STUB_ENV] = json.dumps(stub)  # of this process only
    if name in steer.get("trespass_first", ()) and _first(steer, f"trespassed-{label}-{layout}"):
        _trespassing(steer, Path(out_dir, driver.slug(label), f"{MARK}.txt"))
    if stage and (label, layout) in harness.WAITS:
        # The stub waits for another library's mark, which no private stage ever gets.
        awaited = harness.WAITS[label, layout]
        threading.Thread(target=_marked, args=(Path(stage), awaited), daemon=True).start()
    # With helpers, the stub that derives on the pool its worker gives it.
    stub = wiring.worker if options.get("helpers") else harness.worker
    record = stub(arch, label, layout, out_dir, deny, options)
    uids = [kernel["solution_uid"] for kernel in record.get("kernels") or []]
    cheat = steer.get("cheat_first", {}).get(name)
    if cheat and stage and _first(steer, f"cheated-{label}-{layout}"):
        record = _cheated(record, cheat, label, layout, options)
        _note(steer, f"cheat-{mark}", dict(mine, how=cheat))  # the record is what it says
    if how == "after":
        _hold(steer, mark, mine)
    _note(steer, f"ended-{mark}", dict(mine, uids=uids))
    return record


def _notes(directory, kind):
    found = []
    for path in sorted(Path(directory).glob(f"{kind}-*")):
        with contextlib.suppress(ValueError):  # a mark holds nothing
            found.append(json.loads(path.read_text()))
    return [note for note in found if isinstance(note, dict)]


def starts(directory):
    """A note per library process that started: its library, its attempt (``"<task>.<attempt>"``
    of a sharded build, else None), its pid, its process group and its session, which is its
    host's (a host started here leads one)."""
    return _notes(directory, "start")


def held(directory, session=None):
    """The notes of the libraries held so far, of the host ``session`` if given."""
    return [note for note in _notes(directory, "held") if session in (None, note["session"])]


def unheld(directory):
    """The notes of the libraries that were held and went on: ``why`` is ``released`` (by
    the test), ``stopped`` (by its pool), ``orphaned`` (its host is gone) or ``forgotten``."""
    return _notes(directory, "unheld")


def dying(directory):
    """The notes of the library processes that were made to die."""
    return _notes(directory, "dying")


def offsprings(directory, pid):
    """The child processes the dying library process ``pid`` was seen to have."""
    return {
        child
        for note in _notes(directory, "children")
        if note["pid"] == pid
        for child in note["children"]
    }


def ended(directory):
    """The notes of the library processes that returned their record, each with the
    solution UIDs (``uids``) of the library it wrote."""
    return _notes(directory, "ended")


def cheats(directory):
    """The notes of the library processes that returned a record not to be believed."""
    return _notes(directory, "cheat")


def produced(directory, attempt):
    """The solution UIDs the library process of ``attempt`` wrote."""
    return {uid for note in ended(directory) if note["attempt"] == attempt for uid in note["uids"]}


def lost(directory):
    """The files, by their names in the job, whose write was made and answered with an
    error (``lost``)."""
    return [note["file"] for note in _notes(directory, "lost")]


def trespasses(directory):
    """A note per write a library tried in the job outside its stage: ``denied`` is the
    error it got, None if the file was written."""
    return _notes(directory, "trespass")


def pauses(directory):
    """A note per process that waits before it writes a file (``pause``): ``file`` is that
    file's name in the job."""
    return _notes(directory, "paused")


def stalled(directory):
    """The files, by their names in the job, after which a process waits in the middle of a
    publication (``stall``)."""
    return [note["file"] for note in _notes(directory, "stalled")]


def paused(directory):
    """The pids of the processes that wait before they write a file (``pause``)."""
    return [note["pid"] for note in _notes(directory, "paused")]


def garbled(directory):
    """The attempts (``"<task>.<attempt>"``) whose claim or outcome a host garbled."""
    return [note["attempt"] for note in _notes(directory, "garble")]


def crashed(directory):
    """The file, by its name in the job, after whose publication a build was ended."""
    return [note["file"] for note in _notes(directory, "crashed")]


def unread(directory):
    """The attempts whose outcome a process could not read once."""
    return [note["attempt"] for note in _notes(directory, "unread")]


def ran(directory):
    """``{library: library processes started}`` from the notes."""
    found = {}
    for note in starts(directory):
        found[note["library"]] = found.get(note["library"], 0) + 1
    return found


def install(monkeypatch, labels=LABELS):
    """``cases.install`` with this module's worker."""
    cases.install(monkeypatch, labels)
    monkeypatch.setattr(driver, "_worker", worker)


def comparable(result):
    """``cases.comparable`` of a job whose result went through JSON, or will be compared with
    one that did, and under ``files`` the name of every file of the job outside its shard
    directory (the stub's marks aside): a file too many, wherever it is, is a difference."""
    found = cases.comparable(json.loads(json.dumps(result, default=str)))
    root = Path(result["out_dir"])
    found["files"] = sorted(
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if not path.is_dir()
        and path.relative_to(root).parts[0] != shards.DIRECTORY
        and not path.name.startswith(".stub-finished-")
    )
    return found


def published_uids(job):
    """The solution UIDs in the logic files of the published tree of ``job``: the job
    without its shard directory and without what a build withdrew."""
    from kintsugi.advisor.zeroshot import freeze

    found, job = set(), Path(job)
    for path in job.rglob("*"):
        outside = path.relative_to(job).parts[0] in (shards.DIRECTORY, "withdrawn-audit")
        if not outside and path.suffix in freeze.LOGIC and path.is_file():
            with contextlib.suppress(Exception):  # not a logic file at all
                found.update(freeze._solution_uids(path))
    return found


def tainted(job):
    """The files of the published tree (the job without its shard directory) that a cheat
    planted: named with ``MARK``, holding ``PLANTED``, or a symbolic link; and what a cheat
    put beside the job."""
    job = Path(job)
    found = [path.name for path in job.parent.glob(f"*{MARK}*")]
    for path in sorted(job.rglob("*")):
        relative = path.relative_to(job)
        if relative.parts[0] == shards.DIRECTORY:
            continue
        if path.is_symlink() or MARK in path.name:
            found.append(relative.as_posix())
        elif path.is_file() and PLANTED.encode() in path.read_bytes():
            found.append(relative.as_posix())
    return found


def snapshot(job):
    """``{name: what it is}`` of everything under ``job``: a file by its mode, its sha256,
    its inode and when it was last written, so that a file written again with the bytes it
    had is a change too."""
    found = {}
    for path in sorted(Path(job).rglob("*")):
        name = path.relative_to(job).as_posix()
        if path.is_symlink():
            found[name] = ("link", os.readlink(path))
        elif path.is_dir():
            found[name] = ("directory", path.stat().st_mode & 0o777)
        else:
            digest, status = hashlib.sha256(path.read_bytes()).hexdigest(), path.stat()
            found[name] = (
                "file",
                status.st_mode & 0o777,
                digest,
                status.st_ino,
                status.st_mtime_ns,
            )
    return found


# --- processes -------------------------------------------------------------------------------


def _environment(cpus, steer, extra):
    """The environment of a process started here: this one's with ``cpus`` slots, and
    without the variables of a scheduler, whose allocation must not cap them."""
    environment = {n: value for n, value in os.environ.items() if not n.startswith("SLURM_")}
    environment["PYTHONPATH"] = os.pathsep.join(path for path in sys.path if path)
    environment["KINTSUGI_CPU_BUDGET"] = str(cpus)
    environment.update(extra or {})
    if steer is not None:
        environment[STEER] = json.dumps(steer)
    return environment


class _Kept(subprocess.Popen):
    """A process whose end is read without taking it out of the process table: until
    ``kill`` has ended its session, its number cannot become another session's."""

    _ended = _swept = None

    def poll(self):
        if self._ended is None:
            with contextlib.suppress(ChildProcessError):
                found = os.waitid(os.P_PID, self.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                if found is not None:
                    killed = found.si_code in (os.CLD_KILLED, os.CLD_DUMPED)
                    self._ended = -found.si_status if killed else found.si_status
        return self._ended

    def wait(self, timeout=None):
        deadline = None if timeout is None else time.monotonic() + timeout
        while self.poll() is None:
            if deadline is not None and time.monotonic() > deadline:
                raise subprocess.TimeoutExpired(self.args, timeout)
            time.sleep(0.02)
        return self._ended

    @property
    def returncode(self):
        return self._ended

    @returncode.setter
    def returncode(self, value):
        """Set by ``subprocess``, which this class does not ask how the process ended."""

    def reap(self):
        """Take the process, which ended, out of the process table."""
        with contextlib.suppress(ChildProcessError):
            os.waitpid(self.pid, 0)
        self._swept = True


def _run(command, environment, log):
    with open(log or os.devnull, "ab") as output:
        return _Kept(
            [sys.executable, "-m", MODULE, *command],
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )


def start(job, cpus=2, steer=None, arguments=(), log=None, environment=None):
    """A worker host of ``job`` in a session of its own, with ``cpus`` slots; ``steer`` is its
    ``STEER`` and ``environment`` what else its environment holds. Messages go to ``log``."""
    command = ["work", "--job", str(job), *arguments]
    return _run(command, _environment(cpus, steer, environment), log)


def coordinate(job, result, cpus=2, steer=None, log=None, environment=None, **settings):
    """A build of ``job`` in a session of its own; see ``_build`` for ``settings``. What it
    returned or raised goes to the file ``result`` (``finish`` reads it)."""
    command = ["build", str(job), str(result), json.dumps(dict(settings, workers=cpus))]
    return _run(command, _environment(cpus, steer, environment), log)


def _stat(pid):
    """``(state, parent, process group, session)`` of a process, None if it is gone."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_bytes().rsplit(b")", 1)[1].split()
        return fields[0].decode(), int(fields[1]), int(fields[2]), int(fields[3])
    except (OSError, IndexError, ValueError):
        return None


def _processes():
    return [int(name) for name in os.listdir("/proc") if name.isdigit()]


def members(session=None, group=None):
    """The live processes of the session ``session``, or of the process group ``group``."""
    found = []
    for pid in _processes():
        status = _stat(pid)
        if status and status[0] != "Z" and (status[3] == session or status[2] == group):
            found.append(pid)
    return sorted(found)


def stopped(pid):
    """Whether the process ``pid`` is stopped, as a suspended job is."""
    status = _stat(pid)
    return bool(status) and status[0] in ("T", "t")


def alive(pid):
    """Whether the process ``pid`` still runs (one that ended and waits to be reaped does
    not)."""
    status = _stat(pid)
    return bool(status) and status[0] != "Z"


def _killed(pid, session):
    """Kill the process ``pid`` if it is of ``session``: through a descriptor of that
    process, so that the signal cannot reach another one that got its number meanwhile."""
    try:
        descriptor = os.pidfd_open(pid)
    except OSError:
        return  # gone
    try:
        if (_stat(pid) or [None] * 4)[3] == session:
            signal.pidfd_send_signal(descriptor, signal.SIGKILL)
    except OSError:
        pass  # gone meanwhile
    finally:
        os.close(descriptor)


def kill(process):
    """End a process started here with everything of its session, as a host that dies
    does. The process leaves the process table last: while it is there its number names
    no other session, so every process of that session is one of its own."""
    if process._swept:
        return  # ended here before: its number may be another session's by now

    def swept():
        found = members(process.pid)
        for pid in found:
            _killed(pid, process.pid)
        return not found and process.poll() is not None

    until(swept, f"the session of process {process.pid} to end", 60)
    process.reap()


def until(condition, what, timeout=120.0):
    """Wait until ``condition()`` is true; fail the test after ``timeout`` seconds."""
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            pytest.fail(f"timed out waiting for {what}")
        time.sleep(0.05)


def status(job, timeout=60.0):
    """What the status command says of ``job``."""
    done = subprocess.run(
        [sys.executable, "-m", MODULE, "status", "--job", str(job)],
        env=_environment(1, None, None),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def finish(process, result, log=None, timeout=240.0):
    """What the build ``process`` (``coordinate``) returned: its result, or ``{"raised":
    [type, message]}``. A build that does not end in ``timeout`` seconds fails the test."""
    try:
        status = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill(process)
        pytest.fail(f"the build did not end in {timeout:g} s:\n{_tail(log)}")
    if status not in (BUILT, CANCELLED, REFUSED, FAILED) or not Path(result).is_file():
        pytest.fail(f"the build process ended with status {status}:\n{_tail(log)}")
    return json.loads(Path(result).read_text())


def _tail(log, lines=40):
    if not log or not Path(log).is_file():
        return ""
    return "\n".join(Path(log).read_text(errors="replace").splitlines()[-lines:])


# --- what a process started here does --------------------------------------------------------


def _edited(change):
    """A garbling that parses the document, changes it and writes it as the module does."""

    def garble(data):
        document = json.loads(data)
        change(document)
        return (json.dumps(document) + "\n").encode()

    return garble


def _failing(data):
    raise OSError(errno.EIO, "injected: the file could not be written")


GARBLE = {
    "not json": lambda data: b"{" + data,
    # One key twice: a parser that keeps the last one reads the document as it was.
    "duplicate keys": lambda data: b'{"task": -1, ' + data[1:],
    "another host": _edited(lambda document: document.update(host=f"{document['host']}-other")),
    "no guard summary": _edited(lambda document: document.pop("guard")),
    "no violation count": _edited(lambda document: document["guard"].pop("violations")),
    "a violation": _edited(lambda document: document["guard"].update(violations=1)),
    "an error": _failing,  # the write fails once, as on a filesystem that is late
    "errors": _failing,  # every write of that file fails
}
PIPE = "a pipe"  # in place of the file: who opens it to read waits for a writer


class _Nothing:
    """What ``os.scandir`` gives of a directory that holds nothing."""

    def __iter__(self):
        return self

    def __next__(self):
        raise StopIteration

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False

    def close(self):
        pass


def _inject(patch, host, steer, job=None):
    """Make this process the host ``STEER["host"]`` describes.

    ``stale``: ``{name: how}``, shard directories whose listing is empty here, as a stale
    one is: ``always``, or ``flaky`` (every other time it is listed). ``garble``: ``[file,
    how]``, the first ``claim`` or ``outcome`` this process writes is not the document it
    should be, fails (``GARBLE``), or is a named pipe (``PIPE``). ``unreadable``: the first
    read of an outcome by this process fails once. ``crash``: this process, the build of
    ``job``, ends at once after it gave a file its name (a link or a rename): the file of
    that name in the job, the first file of the directory of that name (one that ends in
    ``/``), or with ``PUBLICATION`` the first file that enters the job outside its shard
    directory, in the middle of a library's publication. ``stall``: ``[named,
    release]``, after it gave the file whose name in the job the file ``named`` holds its
    name, the process waits, once, until the file ``release`` exists. ``lost``: the write
    of the file of that name in the job is made whole and is then answered with an I/O
    error, once, as a write whose answer was lost is. ``violate``: once this
    file exists, the guard of this process records a violation. ``cached``: a lookup under
    the shard directory that finds nothing is remembered, and answered from memory, until
    this process itself changes that directory, as the client of a network filesystem does
    (``_remember``); ``lookups``: such a lookup is only noted. ``pause``: ``[file,
    release]``, this process writes the file of that name in the job (with a name that
    ends in ``/``: the first file it writes in that directory) only once the file
    ``release`` exists. ``manifest: "real"``: the manifest is the one ``shards.manifest``
    computes, with fixed digests for what the stub does not have, and ``reads`` gives what
    this host reads instead of its own Python version, NumPy version, CPU model or package
    file.
    """
    if host.get("stale"):
        plain_listdir, listed = os.listdir, {}

        def listdir(path="."):
            if isinstance(path, (str, os.PathLike)):
                found = Path(path)
                how = host["stale"].get(found.name)
                if how and found.parent.name == shards.DIRECTORY:
                    listed[found.name] = listed.get(found.name, 0) + 1
                    if how == "always" or listed[found.name] % 2:
                        return []
            return plain_listdir(path)

        plain_scandir = os.scandir

        def scandir(path="."):
            if isinstance(path, (str, os.PathLike)):
                found = Path(path)
                faulty = host["stale"].get(found.name) and found.parent.name == shards.DIRECTORY
                if faulty and not listdir(path):
                    return _Nothing()
            return plain_scandir(path)

        patch.setattr(os, "listdir", listdir)
        patch.setattr(os, "scandir", scandir)
    if host.get("garble"):
        from kintsugi import schema

        what, how = host["garble"]
        directory = {"claim": "claims", "outcome": "outcome"}[what]
        plain_write = schema.atomic_write

        failing = []  # with "errors": the file whose every write fails

        def atomic_write(path, data, *, overwrite):
            found = Path(path)
            if found in failing:
                _failing(data)
            if (
                found.parent.name != directory
                or found.parent.parent.name != shards.DIRECTORY
                or not re.fullmatch(r"\d+\.\d+", found.name)
                or Path(steer["notes"], f"garbled-{what}").exists()
            ):
                return plain_write(path, data, overwrite=overwrite)
            if how == PIPE:
                os.mkfifo(found, 0o600)  # FileExistsError: another host has it, as below
                changed = None
            else:
                try:
                    changed = GARBLE[how](data)
                finally:  # a write that is made to fail has happened, as far as the test goes
                    if how in ("an error", "errors") and _first(steer, f"garbled-{what}"):
                        failing.extend([found] if how == "errors" else [])
                        _note(steer, f"garble-{found.name}", {"file": what, "attempt": found.name})
                if changed == data:
                    raise AssertionError(f"{how!r} changes nothing in {data!r}")
                # Lost to another host's file: nothing was garbled, and the next one is.
                plain_write(path, changed, overwrite=overwrite)
            if _first(steer, f"garbled-{what}"):
                _note(steer, f"garble-{found.name}", {"file": what, "attempt": found.name})

        patch.setattr(schema, "atomic_write", atomic_write)
    if host.get("lost"):
        from kintsugi import schema

        answered, whole_write = Path(os.path.abspath(job)) / host["lost"], schema.atomic_write

        def unanswered(path, data, *, overwrite):
            whole_write(path, data, overwrite=overwrite)
            if Path(os.path.abspath(path)) == answered and _first(steer, "lost-answer"):
                _note(steer, "lost-write", {"file": host["lost"], "pid": os.getpid()})
                raise OSError(errno.EIO, "injected: the answer to the write was lost", str(path))

        patch.setattr(schema, "atomic_write", unanswered)
    if host.get("crash") or host.get("stall"):
        root, stalled = Path(os.path.abspath(job)), []

        def ending(name):
            plain_step = getattr(os, name)

            def step(source, target, **options):
                plain_step(source, target, **options)
                found = Path(os.path.abspath(target))
                if root not in found.parents:
                    return
                placed = found.relative_to(root).as_posix()
                published = not placed.startswith(f"{shards.DIRECTORY}/")
                crash = host.get("crash") or ""
                if (
                    placed == crash
                    or (crash == PUBLICATION and published)
                    or (crash.endswith("/") and os.path.dirname(placed) == crash[:-1])
                ):
                    _note(steer, "crashed-build", {"file": placed})
                    os._exit(CRASHED)
                if host.get("stall") and published and not stalled:
                    named, release = host["stall"]
                    with contextlib.suppress(OSError):
                        if Path(named).read_text() != placed:
                            return
                        stalled.append(placed)
                        _note(steer, f"stalled-{os.getpid()}", {"file": placed, "pid": os.getpid()})
                        deadline = time.monotonic() + HOLD_S
                        while not os.path.exists(release) and time.monotonic() < deadline:
                            time.sleep(0.02)

            return step

        for name in ("link", "rename", "replace"):  # the ways a file is given its name
            patch.setattr(os, name, ending(name))
    if host.get("cached") or host.get("lookups"):
        root = Path(os.path.abspath(job)) / shards.DIRECTORY
        _remember(patch, steer, root, remembered=bool(host.get("cached")))
    if host.get("pause"):
        from kintsugi import schema

        held, release = host["pause"]
        late_write, late_bytes = schema.atomic_write, Path.write_bytes
        root, first = Path(os.path.abspath(job)), []
        written = root / held

        def wait(path):
            found = Path(os.path.abspath(path))
            if found == written or (held.endswith("/") and found.parent == written and not first):
                first.append(found)
                name = found.relative_to(root).as_posix()
                _note(steer, f"paused-{os.getpid()}", {"file": name, "pid": os.getpid()})
                deadline = time.monotonic() + HOLD_S
                while not os.path.exists(release) and time.monotonic() < deadline:
                    time.sleep(0.02)

        def paused_write(path, data, *, overwrite):
            wait(path)
            return late_write(path, data, overwrite=overwrite)

        def paused_bytes(self, data):
            wait(self)
            return late_bytes(self, data)

        patch.setattr(schema, "atomic_write", paused_write)
        patch.setattr(Path, "write_bytes", paused_bytes)
    if host.get("violate"):

        def violate():
            while not os.path.exists(host["violate"]):
                time.sleep(0.02)
            with contextlib.suppress(OSError):  # a built library's name: the guard denies it
                open(Path(job, "TensileLibrary_stub.co")).close()
            _note(steer, "violated-host", {"pid": os.getpid()})

        threading.Thread(target=violate, daemon=True).start()
    if host.get("unreadable"):
        plain_open = os.open

        def opened(path, flags, *arguments, **options):
            if isinstance(path, (str, os.PathLike)) and not flags & (os.O_WRONLY | os.O_RDWR):
                found = Path(path)
                if (
                    found.parent.name == "outcome"
                    and found.parent.parent.name == shards.DIRECTORY
                    and re.fullmatch(r"\d+\.\d+", found.name)
                    and found.exists()
                    and _first(steer, "unread-outcome")
                ):
                    _note(steer, f"unread-{found.name}", {"attempt": found.name})
                    raise OSError(errno.EIO, "injected: the file could not be read", str(path))
            return plain_open(path, flags, *arguments, **options)

        patch.setattr(os, "open", opened)
    if host.get("manifest") == "real":
        from importlib import metadata

        reads = host.get("reads", {})
        patch.setattr(shards, "manifest", MANIFEST)
        patch.setattr(coverage, "toolchain_digest", lambda arch: "a" * 64)
        patch.setattr(coverage, "fp8_encodings", lambda arch: {"ocp"})
        patch.setattr(coverage, "generator_digest", lambda: "b" * 64)
        patch.setattr(coverage, "scorer_digest", lambda arch: "c" * 64)
        patch.setattr(coverage, "profile_digest", lambda arch: "d" * 64)
        if "python" in reads:
            patch.setattr(platform, "python_version", lambda: reads["python"])
        if "numpy" in reads:
            plain_version = metadata.version
            patch.setattr(
                metadata,
                "version",
                lambda name: reads["numpy"] if name == "numpy" else plain_version(name),
            )
        if "cpu" in reads:
            patch.setattr(shards, "cpu_model", lambda: reads["cpu"])
        if "package" in reads:  # a file of the package that holds other bytes here
            changed, plain_sha = provenance.PACKAGE / reads["package"], provenance.sha256_file
            patch.setattr(
                provenance,
                "sha256_file",
                lambda path: "0" * 64 if Path(path) == changed else plain_sha(path),
            )


def _remember(patch, steer, root, remembered=True):
    """Make this process remember the lookups under ``root`` that found nothing: opening or
    examining such a path again fails from memory until the process creates, removes,
    renames or links an entry of its directory. The first miss of a path leaves the mark
    ``missed-<dir>-<name>``; without ``remembered`` that mark is all there is."""
    missing, lock = set(), threading.Lock()
    changing = ("unlink", "mkdir", "rmdir", "rename", "replace", "link")  # of a directory
    plain = {name: getattr(os, name) for name in ("open", "stat", "lstat", *changing)}

    def inside(path):
        if not isinstance(path, (str, os.PathLike)):
            return None
        found = os.path.abspath(os.fspath(path))
        return found if found.startswith(f"{root}{os.sep}") else None

    def changed(found):
        with lock:
            parent = os.path.dirname(found)
            missing.difference_update({name for name in missing if os.path.dirname(name) == parent})

    def looked(name):
        def lookup(path, *arguments, **options):
            found = inside(path)
            if found:
                with lock:
                    known = found in missing
                if known:
                    raise FileNotFoundError(errno.ENOENT, "remembered: no such file", found)
            try:
                return plain[name](path, *arguments, **options)
            except FileNotFoundError:
                if found:
                    if remembered:
                        with lock:
                            missing.add(found)
                    place = Path(found)
                    _first(steer, f"missed-{place.parent.name}-{place.name}")
                raise

        return lookup

    def opened(path, flags, *arguments, **options):
        found = inside(path)
        if found and flags & os.O_CREAT:
            descriptor = plain["open"](path, flags, *arguments, **options)
            changed(found)
            return descriptor
        return looked("open")(path, flags, *arguments, **options)

    def changes(name):
        def change(*paths, **options):
            answer = plain[name](*paths, **options)
            for found in filter(None, map(inside, paths)):
                changed(found)
            return answer

        return change

    patch.setattr(os, "open", opened)
    patch.setattr(os, "stat", looked("stat"))
    patch.setattr(os, "lstat", looked("lstat"))
    for name in changing:
        patch.setattr(os, name, changes(name))


def _build(patch, job, result, settings):
    """One job of the stub built in this process: ``settings`` holds ``workers``, ``labels``
    (default ``LABELS``), ``unserved`` (libraries of those that discovery finds no kernel
    for), ``others`` (the coordinating process builds no library itself), ``helpers``,
    ``types``, ``options``, ``deny`` (roots, given to the build as paths), ``cancel`` (the
    build is cancelled once this file exists) and ``shards`` (settings of
    ``shards.Coordinator``; a build on one host without it). The result, or what the build
    raised, goes to the file ``result``. With ``cli`` (arguments) the job is built by the
    driver's command instead (``_command``)."""
    install(patch, settings.get("labels", LABELS))
    if settings.get("others"):
        cases.others_build(patch)
    for name in settings.get("unserved", ()):
        label, layout = name.split()
        row = next(row for row in coverage._MATRIX[harness.ARCH] if row["type"] == label)
        row["layouts"][layout] = {"status": "gap", "reason": "the test leaves it out"}
    _inject(patch, steering().get("host", {}), steering(), job)
    if "cli" in settings:
        return _command(patch, job, result, settings["cli"])
    flag, deny = settings.get("cancel"), [Path(root) for root in settings.get("deny", [])]
    Path(job).mkdir(parents=True, exist_ok=True)
    try:
        # Under a session guard, as the driver's command and a server run a build; its
        # audit goes beside the result, so that the job holds what a plain build writes.
        with driver._guard(job, deny, Path(result).with_suffix(".audit.json")):
            found = driver.build_all(
                harness.ARCH,
                job,
                workers=settings["workers"],
                helpers=settings.get("helpers", 0),
                deny=deny,
                types=settings.get("types"),
                options=settings.get("options"),
                progress=lambda message: print(message, file=sys.stderr, flush=True),
                cancelled=(lambda: os.path.exists(flag)) if flag else None,
                attestation=lambda: {"status": "guarded", "violations": 0},
                shards=settings.get("shards"),
            )
        status = BUILT
    except Exception as error:  # noqa: BLE001 - the test reads what the build raised
        found = {"raised": [type(error).__name__, str(error)]}
        status = (
            CANCELLED
            if isinstance(error, Cancelled)
            else REFUSED if isinstance(error, shards.ShardError) else FAILED
        )
        print(f"raised {type(error).__name__}: {error}", file=sys.stderr, flush=True)
    Path(result).write_text(json.dumps(found, default=str))
    return status


def _command(patch, job, result, arguments):
    """The driver's own command on ``job`` with the stub: ``{"exit": status}`` goes to the
    file ``result``, 2 being a command the driver refused."""
    patch.setattr(provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])})
    patch.setattr(coverage, "CACHE_DIR", None)
    patch.setattr(coverage, "_CACHE_DIR_SET", False)
    patch.delenv(coverage.CACHE_ENV, raising=False)
    try:
        status = driver.main(["--arch", harness.ARCH, "--out", str(job), *arguments])
    except SystemExit as stop:
        status = stop.code
    Path(result).write_text(json.dumps({"exit": status}))
    return BUILT


def main(argv=None):
    """``work --job DIR ...``: the worker command with the stub in place of the generator.
    ``build JOB RESULT SETTINGS``: a build (``_build``). Either is steered by ``STEER``."""
    from kintsugi.tests import shard_failure_cases as mine  # by its name: the libraries import it

    argv = list(sys.argv[1:] if argv is None else argv)
    with pytest.MonkeyPatch.context() as patch:
        if argv and argv[0] == "build":
            return mine._build(patch, argv[1], argv[2], json.loads(argv[3]))
        mine.install(patch, ())
        job = argv[argv.index("--job") + 1] if "--job" in argv else None
        mine._inject(patch, mine.steering().get("host", {}), mine.steering(), job)
        return shards.main(argv)


if __name__ == "__main__":
    sys.exit(main())
