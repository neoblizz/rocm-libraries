# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Build the libraries of one zero-shot job on any number of hosts that share its directory.

The job directory, on a filesystem every host reaches at the same path, is the only transport.
One coordinator (``driver.build_all(..., shards={...})``) plans a task per library: the
arguments of ``driver._worker``. Any number of hosts (``Host``; ``python -m
kintsugi.advisor.zeroshot.shards work --job DIR``), the coordinator's process among them,
claim tasks while their own CPU budget has room and run each through ``driver.library_pool``,
as a build on one host does. An attempt writes every file into a tree of its own (its
*stage*) and publishes one outcome: the record its worker returned, or that it is dead. The
coordinator holds a record to its claim, its task and the files of its stage, then copies
those files into the job; nothing else enters the job, so what a dead or late attempt writes
stays in its stage. A dead attempt's task is offered again, ``attempts`` times at most; after
that it is the dead worker of a build on one host.

What this handles is faults: a process or a host that dies or is late, a view of the
directory that is stale, a write that is interrupted or whose answer is lost, a record that
is not its attempt's own or does not agree with the files of its stage. What a record says
of its library is the worker's, as on one host: a generator that returns a wrong record
breaks the build there as here. It is no defence against a process that runs as the user who
owns the job and means harm: such a process can write anywhere in the job, here as in a
build on one host, and the checks of this module are not a boundary against it. What a build
on one host has stands here too: the freeze seals the bytes the workers reported.

Files under ``<job>/shards`` (mode 0700; a file is read only if it is this user's and no one
else can write it), all JSON without duplicate keys::

    plan.json          the build: architecture, deny roots, lease, attempts, helper mode and
                       the manifest every host must match (``manifest``)
    owner              the coordinator that began the build: of two that begin at once in
                       one directory, one
    owner.<r>          who has the job after its coordinator number r - 1 (0 began it): the
                       coordinator of resume r, or that earlier one, to write the job record;
                       of two that want it at once, one
    coordinator.json   the coordinator's heartbeat: a job has one coordinator at a time
    tasks/<n>.json     the arguments of task n; n counts on over the batches of a build
    batches/<b>.json   batch b, complete: the build's scope and the sha256 of each of its
                       task files, in order. A host takes tasks of complete batches only
    offers/<n>.<k>     attempt k > 1 of task n is open: attempt k - 1 died or was refused
    claims/<n>.<k>     the host that took attempt k of task n, and the nonce of its claim
    work/<n>.<k>/      that attempt's stage: ``tree/`` (the files, named as in the job) and
                       ``record.json`` (the record its worker returned)
    outcome/<n>.<k>    how the attempt ended: ``record`` or ``dead`` with the reason
    published/<n>.<k>  the journal of an accepted record: its claim and its files, written
                       before the first of them enters the job
    hosts/<host>.json  a host's heartbeat, replaced at a quarter of the lease; at its end,
                       what its own guard recorded
    closed             the coordinator takes no more outcomes: every host stops

A claim, an offer and an outcome are each written whole and linked into place, so the first
writer wins and no reader sees part of one. A host that renews no heartbeat for the lease
has lost its attempts: the coordinator publishes them dead, measured on its own clock from
what it reads. Directory listings only find work sooner (on NFS a listing can be stale):
every decision opens the file it is about or creates one exclusively.

The stopped build of a job without a job record can be resumed (``resume``): the plan, the
scope and every batch are computed again and must be the stored ones; outcomes are kept.
"""

from __future__ import annotations

import argparse
import contextlib
import errno
import hashlib
import json
import math
import os
import platform
import re
import shlex
import shutil
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
import weakref
from concurrent.futures import FIRST_COMPLETED, Future, wait
from pathlib import Path

SCHEMA = "kintsugi.shards/1"
DIRECTORY = "shards"
LEASE_S = 60.0  # a host that renews nothing for this long has lost its attempts
ATTEMPTS = 2  # times a task is given to a host before it is a dead worker's
PLAN_WAIT_S = 3600.0  # how long a host waits for the coordinator to publish the plan
STOP_WAIT_S = 30.0  # how long a closing coordinator waits for the workers it launched
GRACE_S = 15.0  # at most: how long a host leaves a library beyond its share to the others
MAX_FILE = 1 << 20  # bytes of a plan, claim, offer, outcome or heartbeat
MAX_RECORD = 1 << 28  # bytes of a task, a batch or a returned record
TEXT = 2000  # characters of a reason or an error text in a shard file
# No link is followed, and what is not a regular file (a pipe) is opened without waiting.
_READ = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)


class ShardError(RuntimeError):
    """A sharded build that cannot start or continue, or a file of one that cannot be used."""


class _Refused(ShardError):
    """A record outcome the coordinator does not publish."""


class _Superseded(ShardError):
    """Another coordinator took the job over: this one writes nothing more into it."""


class _Stop(Exception):
    """Leaves a host's library pool so that its running libraries stop."""


# --- files -----------------------------------------------------------------------------------


class _Files:
    """Where the files of a job's shards are. ``job`` is used as written, never resolved:
    hosts can reach the same directory through different links."""

    def __init__(self, job):
        self.job = Path(os.path.abspath(job))
        self.root = self.job / DIRECTORY
        self.plan = self.root / "plan.json"
        self.closed = self.root / "closed"
        self.coordinator = self.root / "coordinator.json"
        self.owner = self.root / "owner"
        self.tasks = self.root / "tasks"
        self.batches = self.root / "batches"
        self.offers = self.root / "offers"
        self.claims = self.root / "claims"
        self.outcomes = self.root / "outcome"
        self.published = self.root / "published"
        self.work = self.root / "work"
        self.hosts = self.root / "hosts"

    def task(self, task):
        return self.tasks / f"{task}.json"

    def batch(self, batch):
        return self.batches / f"{batch}.json"

    def offer(self, task, attempt):
        return self.offers / f"{task}.{attempt}"

    def claim(self, task, attempt):
        return self.claims / f"{task}.{attempt}"

    def outcome(self, task, attempt):
        return self.outcomes / f"{task}.{attempt}"

    def journal(self, task, attempt):
        return self.published / f"{task}.{attempt}"

    def takeover(self, number):
        """The file whose maker has the job after its coordinator number ``number - 1``
        (0 began it): the coordinator of resume ``number``, or that earlier one itself,
        which keeps the job to write its record."""
        return self.root / f"owner.{number}"

    def stage(self, task, attempt):
        return self.work / f"{task}.{attempt}"

    def host(self, token):
        return self.hosts / f"{token}.json"


def _owned(path):
    """ShardError unless ``path`` is a directory of this user that no one else can enter."""
    status = os.lstat(path)
    if not stat.S_ISDIR(status.st_mode) or status.st_uid != os.geteuid() or status.st_mode & 0o077:
        raise ShardError(f"{path} must be a directory of this user alone (mode 0700)")


def _private(path):
    """Make the directory ``path`` (mode 0700) unless it exists; ``_owned`` either way."""
    os.makedirs(path, mode=0o700, exist_ok=True)
    _owned(path)


def _read(path, most=MAX_FILE):
    """The bytes of ``path``. ShardError unless the opened file is a regular file of this
    user that no one else can write, of ``most`` bytes at most."""
    descriptor = os.open(path, _READ)
    try:
        status = os.fstat(descriptor)
        if (
            not stat.S_ISREG(status.st_mode)
            or status.st_uid != os.geteuid()
            or status.st_mode & 0o022
        ):
            raise ShardError(f"{path} is not a file of this user alone: not read")
        chunks, size = [], 0
        while chunk := os.read(descriptor, 1 << 20):
            size += len(chunk)
            if size > most:  # also of a file that grows while it is read
                raise ShardError(f"{path} holds more than {most} bytes: not read")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _object(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError("a key is given twice")
    return found


def _parsed(data, path):
    """The JSON object of this schema that ``data`` holds; ShardError otherwise."""
    try:
        document = json.loads(data, object_pairs_hook=_object)
    except ValueError as error:
        raise ShardError(f"{path} is not JSON: {error}") from None
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise ShardError(f"{path} is not a {SCHEMA} file")
    return document


def _document(path, most=MAX_FILE):
    """The JSON object a shard file holds; ShardError if it is not one of this schema."""
    return _parsed(_read(path, most), path)


def _data(document):
    return (json.dumps(document) + "\n").encode()


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _publish(path, document):
    """Create ``path`` holding ``document`` unless it exists; whether the file is this one.

    The file is written whole, then linked into place: the first writer wins. A link whose
    answer was lost reports the file it made as existing, so the file is read back: what a
    writer publishes holds something only it knows (a nonce, its own name).
    """
    from ...schema import atomic_write

    data = _data(document)
    try:
        atomic_write(path, data, overwrite=False)
        return True
    except FileExistsError:
        try:
            return _read(path, MAX_RECORD) == data
        except ShardError:
            return False


def _poke(directory, mark):
    """Change ``directory`` and change it back. The client of a network filesystem then asks
    its server again instead of answering from memory that a name is not there. The time of
    the change by the filesystem's clock, or None."""
    probe = Path(directory) / f".{mark}.{os.urandom(6).hex()}"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    with contextlib.suppress(OSError):
        descriptor = os.open(probe, flags, 0o600)  # a new file: no other one is removed
        try:
            return os.fstat(descriptor).st_mtime
        finally:
            os.close(descriptor)
            os.unlink(probe)
    return None


def _names(directory, mark):
    """The names in ``directory``, asked for anew (``_poke``): a hint, never a decision."""
    _poke(directory, mark)
    try:
        return set(os.listdir(directory))
    except OSError:
        return set()


def _key(name):
    """``(task, attempt)`` of a file named ``<task>.<attempt>``, else None."""
    found = re.fullmatch(r"(\d+)\.(\d+)", name)
    return (int(found[1]), int(found[2])) if found else None


def _token(kind="host"):
    """A name for this process in the files of a job: it says nothing of the machine."""
    return f"{kind}-{os.urandom(8).hex()}"


# --- values between hosts --------------------------------------------------------------------

_PLAIN = (type(None), bool, int, float, str)


def _fault(value, where):
    """The first part of ``value`` that JSON with tagged tuples cannot carry as it is, or
    None: only dictionaries, lists, tuples, text, numbers, booleans and None go, each of
    exactly that type."""
    if type(value) is dict:
        for key, item in value.items():
            found = _fault(key, f"a key of {where}") or _fault(item, f"{where}[{key!r}]")
            if found:
                return found
        return None
    if type(value) in (list, tuple):
        for index, item in enumerate(value):
            found = _fault(item, f"{where}[{index}]")
            if found:
                return found
        return None
    return None if type(value) in _PLAIN else f"{where} is a {type(value).__name__}"


def _encoded(value, what):
    """``value`` as JSON values that decode to it again, types included
    (``coverage._encode``: tuples and keys that are not text are tagged). ShardError names
    the part that would not."""
    from . import coverage

    fault = _fault(value, what)
    if fault is None:
        try:
            encoded = coverage._encode(value)
            text = json.dumps(encoded)
            if json.dumps(coverage._encode(coverage._decode(json.loads(text)))) == text:
                return encoded
        except (TypeError, ValueError) as error:
            fault = f"{what} does not survive JSON ({error})"
    raise ShardError(f"{what} cannot go to another host: {fault or 'it changes in JSON'}")


# --- what a host must share with the plan ------------------------------------------------------


def cpu_model():
    """The CPU model of this host as its kernel names it, else its machine type."""
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as lines:
            for line in lines:
                name, _, value = line.partition(":")
                if name.strip() in ("model name", "cpu model", "Processor") and value.strip():
                    return " ".join(value.split())
    except OSError:
        pass
    return platform.processor() or platform.machine() or None


def _package_digest():
    """sha256 over every file of the installed package (data files too), tests aside."""
    from .provenance import PACKAGE, sha256_file

    digest = hashlib.sha256()
    for path in sorted(PACKAGE.rglob("*")):
        relative = path.relative_to(PACKAGE)
        if {"tests", "__pycache__"} & set(relative.parts) or not path.is_file():
            continue
        digest.update(f"{relative.as_posix()}\0{sha256_file(path)}\0".encode())
    return digest.hexdigest()


def host_settings():
    """The ``KINTSUGI_*`` variables that only say what one host may use (its CPUs, its
    memory per worker, where its caches are): they change no library."""
    from . import budget, coverage, mx

    return (
        budget.LIMIT_VARIABLE,
        budget.WORKER_MEMORY_VARIABLE,
        coverage.CACHE_ENV,
        mx.WORKERS_ENV,
        "KINTSUGI_CACHE_DIR",
    )


def manifest(arch):
    """What a library's record depends on besides its task, as this host has it.

    ``{part: value}``: the toolchain (``provenance.toolchain``), the generator, the Kintsugi
    sources and every other file of the package, the scorer module and what its probe says of
    ``arch``, the Python, NumPy and SciPy versions, the CPU model, and the sha256 of every
    ``KINTSUGI_*`` variable but ``host_settings``. A part that cannot be read, a missing
    scorer included, is None.
    """
    from importlib import metadata

    from . import coverage, provenance

    def part(function, *arguments):
        try:
            return function(*arguments)
        except Exception:  # noqa: BLE001 - a part without a value is reported as missing
            return None

    def version(name):
        try:
            return metadata.version(name)
        except metadata.PackageNotFoundError:
            return None

    toolchain = part(provenance.toolchain, arch) or {}
    scorer = part(coverage.scorer_digest, arch)
    skipped = host_settings()
    found = {
        "toolchain": toolchain if toolchain.get("status") == "ok" else None,
        "generator": part(coverage.generator_digest),
        "sources": part(coverage.source_digest),
        "package": part(_package_digest),
        "scorer": None if scorer == "unavailable" else scorer,
        "profile": part(coverage.profile_digest, arch),
        "python": platform.python_version(),
        "numpy": version("numpy"),
        "scipy": version("scipy"),
        "cpu": cpu_model(),
        "settings": {
            name: _sha256(value.encode())
            for name, value in sorted(os.environ.items())
            if name.startswith("KINTSUGI_") and name not in skipped
        },
    }
    return json.loads(json.dumps(found))


def differences(mine, theirs, mixed_cpus=False):
    """The parts in which two manifests differ, a setting by its name; ``mixed_cpus`` leaves
    the CPU model out."""
    found = []
    for name in sorted(mine.keys() | theirs.keys()):
        first, second = mine.get(name), theirs.get(name)
        if first == second or (mixed_cpus and name == "cpu"):
            continue
        if isinstance(first, dict) and isinstance(second, dict):
            found += [
                f"{name}: {key}"
                for key in sorted(first.keys() | second.keys())
                if first.get(key) != second.get(key)
            ]
        else:
            found.append(name)
    return found


# --- a host ----------------------------------------------------------------------------------


def _guard_summary():
    """What the guard checking this process has recorded so far."""
    from . import guard as guard_module

    guard = guard_module.active()
    if guard is None:
        return {"status": "no guard", "violations": None}
    return {"status": "guarded", "violations": len(guard.violations)}


class Host:
    """One host of a sharded build: it claims tasks while ``budget`` (a ``budget.Budget``;
    this process's own if omitted) has room, within ``limit`` slots, runs each in a library
    process of its own (``driver.library_pool``) and publishes how it ended.

    ``local``: the host is the coordinator's process, which the plan's manifest was taken
    from and whose guard is the build's session. ``say`` receives one line per event.
    """

    def __init__(self, job, budget=None, *, limit=None, local=False, say=None):
        from . import budget as budget_module

        self.files = _Files(job)
        self.budget = budget or budget_module.Budget()
        self.limit = limit or None
        self.local = local
        self.token = _token()
        self.say = say or (lambda message: None)
        self.status = 0
        self._plan = self._digest = None
        self._lock = threading.Lock()
        self._live = {}  # (task, attempt) -> the future of its library
        self._nonces = {}  # every attempt this host ever went for -> the nonce of its claim
        self._unsure = set()  # those whose claim the filesystem gave no answer for
        self._late = {}  # attempt whose outcome could not be written -> since when
        self._reserved = set()  # attempts this host is taking: listed as running already
        self._trouble = {}  # what this host cannot do (read a batch, write a claim) -> since when
        self._void = set()  # files in the offer directory that are no offers of this plan
        self._offers = {}  # task -> its newest attempt known to be offered
        self._probed = 0.0  # when the offers were last asked for by their names
        self._tasks = {}  # task -> the sha256 of its file, from the complete batches
        self._batches = 0  # complete batches read so far
        self._ranges = []  # (first task, tasks) of each of them
        self._taken = set()  # the tasks this host claimed
        self._open_since = {}  # attempt that no host has claimed -> since when this one saw it
        self._peers = {}  # other host -> (its heartbeat count, when it rose here, its slots)
        self._looked = None  # when the other hosts' heartbeats were last read
        self._registered = False  # it said that it waits for the plan
        self._said = set()  # the batches, by their first task, it said it has its share of
        self._stop = threading.Event()  # the running libraries must stop
        self._quit = threading.Event()  # this host stops working
        self._closing = threading.Event()  # the job closed, told in this process
        self._ended = threading.Event()
        self._signalled = None  # why a signal asked this host to stop, until it has
        self._orphaned = False  # the coordinator went quiet: nothing new is claimed
        self._unreachable = False  # no heartbeat could be written: the directory is not trusted
        self._why = None
        self._beats = 0
        self._renewed = time.monotonic()

    # --- the plan ----------------------------------------------------------------------------

    def plan(self, wait_s=PLAN_WAIT_S):
        """The job's plan, waited for up to ``wait_s`` seconds; None if none appeared, or
        the job closed before it had one (``why`` says which)."""
        deadline = time.monotonic() + wait_s
        while True:
            _poke(self.files.root, self.token)  # else the plan may go unseen for a minute
            try:
                data = _read(self.files.plan)
                self._digest = _sha256(data)
                return _parsed(data, self.files.plan)
            except FileNotFoundError:
                pass
            if self.files.closed.exists():
                self._why = "the job closed before it had a plan"
                return None
            self._register()
            if time.monotonic() >= deadline or self._told() or self._quit.wait(1.0):
                self._why = self._why or f"no plan appeared in {self.files.root}"
                return None

    def _register(self):
        """Say, while this host waits for the plan, that it is there and how many slots it
        has: the hosts that see the plan first then leave it its share (``_due``). Only in
        a shard directory the coordinator has made; one that cannot be written is no
        matter, the host is counted once it works."""
        with contextlib.suppress(OSError, ShardError):
            _owned(self.files.root)
            with contextlib.suppress(FileExistsError):
                os.mkdir(self.files.hosts, 0o700)
            _owned(self.files.hosts)
            self._beat("waiting")
            self._registered = True

    @property
    def why(self):
        """Why this host ended, or did not start, if it said so."""
        return self._why

    def misplaced(self, plan):
        """Why the job this host was sent to is not the plan's, or None. Checked before the
        host writes anything; its files then go to the directory as the plan names it."""
        try:
            _owned(self.files.root)
            # The path as the coordinator wrote it: a resolved one can differ between hosts.
            if not os.path.samefile(str(plan.get("job")), self.files.job):
                raise ShardError(f"{plan.get('job')} is another directory here")
        except (OSError, ShardError) as error:
            return (
                f"the plan is of {plan.get('job')}, which every host must see at that path, "
                f"with the files of {self.files.job}: {error}"
            )
        self.files = _Files(plan["job"])
        return None

    def refusal(self, plan):
        """Why this host must not work on ``plan``, or None."""
        misplaced = self.misplaced(plan)
        if misplaced:
            return misplaced
        self._plan = plan
        if self.local:
            return None
        slots, each = self._slots()
        if each > slots:  # an exact helper count: a library would run more processes
            return (
                f"this host has {slots} CPU slots: a library of the plan needs {each}, its "
                f"own process and {each - 1} helpers"
            )
        differs = differences(
            manifest(plan["arch"]), plan.get("manifest") or {}, bool(plan.get("mixed_cpus"))
        )
        if differs:
            return (
                "this host would not build what the coordinator builds: it differs in "
                + ", ".join(differs)
            )
        return None

    # --- working -----------------------------------------------------------------------------

    def terminate(self, why="terminated"):
        """Ask this host to stop, from a signal handler: nothing is done here that takes a
        lock (an event's lock may be held by the thread the handler interrupts); the host
        stops at its next look (``_told``)."""
        self._signalled = why

    def _told(self):
        """Stop if a signal asked for it; whether this host is stopping."""
        if self._signalled and not self._quit.is_set():
            self.stop(self._signalled)
        return self._quit.is_set()

    def stop(self, why="stopped"):
        """Stop working: the running libraries stop and are published dead."""
        self._why = self._why or why
        self.status = self.status or 4
        self._quit.set()
        self._stop.set()

    def end(self):
        """The job closed: said in this process, by its coordinator."""
        self._closing.set()

    def run(self, plan=None, wait_s=PLAN_WAIT_S):
        """Work on the job until it closes.

        Returns 0 when the job closed, 2 if no plan appeared (in ``wait_s`` seconds, or
        before the job closed), 3 if this host must not work on it (``refusal``), 4 if it
        lost its lease, was stopped or its own guard recorded a violation (its libraries
        were stopped and published dead), 5 if the coordinator went quiet (it finished what
        it ran and took nothing new).
        """
        plan = plan or self.plan(wait_s)
        if plan is None:
            self.say(self._why)
            self.status = self.status or 2  # 4 if it was stopped while it waited
            if self._registered:  # no other host leaves it a share any longer
                with contextlib.suppress(OSError, ShardError):
                    self._beat("stopped", self._why)
            return self.status
        if self._digest is None:
            self._digest = _sha256(_read(self.files.plan))
        refusal = self.refusal(plan)
        if refusal:
            self._why = refusal
            self.say(f"refused: {refusal}")
            self.status = 3
            return 3
        for directory in (
            self.files.hosts,
            self.files.claims,
            self.files.outcomes,
            self.files.work,
        ):
            _private(directory)
        self._beat("working")
        threads = [
            threading.Thread(target=target, name=f"kintsugi-shard-{name}", daemon=True)
            for name, target in (("pulse", self._pulse), ("watch", self._watch))
        ]
        started = []
        try:
            for thread in threads:
                thread.start()
                started.append(thread)
            while not self._over() and not self.status:
                self._pool()
        finally:
            self._ended.set()
            for thread in started:
                thread.join(plan["lease_s"])  # one that waits in a write that never returns
        if not self.local:
            self.say(f"ended: {self._why or 'the job closed'}")
        return self.status

    def finish(self, audit=None):
        """Write this host's last heartbeat: how it ended and, for a host with a guard of its
        own, the audit that guard wrote (``audit``: its file, sha256 and violation count)."""
        if self._plan is None:
            return
        states = {0: "ended", 3: "refused", 5: "orphaned"}
        with contextlib.suppress(OSError, ShardError):
            _private(self.files.hosts)
            self._beat(states.get(self.status, "stopped"), self._why, audit)

    def _over(self):
        if self._quit.is_set() or self._closing.is_set():
            return True
        if self.local:
            return False  # its coordinator tells it in this process (``end``, ``stop``)
        _poke(self.files.root, self.token)
        return self.files.closed.exists()

    def _own(self):
        """The CPU slots this host works on."""
        return min(self.limit or self.budget.cpus, self.budget.cpus)

    def _slots(self):
        """``(slots, each)``: the CPU slots this host works on, and those a library of the
        plan asks for (``driver.helper_slots``: its own, and one for each of an exact helper
        count)."""
        from . import driver

        return self._own(), driver.helper_slots(self._plan.get("helpers") or 0)

    def _capacity(self):
        """Libraries this host starts at once."""
        slots, each = self._slots()
        return max(1, slots // min(each, slots))

    def _pool(self):
        """Claim and run libraries in one pool until the job closes or they must stop."""
        from ..jobs import Cancelled
        from . import driver

        self._renewed = time.monotonic()
        kept, stopped, closing = set(), {}, False
        try:
            with driver.library_pool(
                self.budget, self.limit, None, self._plan.get("helpers") or 0
            ) as submit:
                self._serve(submit)
                closing = not self._stop.is_set()  # the job closed under running libraries
                with self._lock:
                    # What ended before the stop is a result; the rest this host stops.
                    kept = {key for key, future in self._live.items() if future.done()}
                    stopped = {key: False for key in self._live if key not in kept}
                if not self._unreachable:
                    # Said first: whoever stops this host may not wait for its libraries.
                    self._give_up(stopped, closing)
                if stopped:
                    if not self.local:
                        # A library deep in a derivation does not look at the event that
                        # stops it. The coordinator's own host waits, as a build on one host.
                        _end_libraries()
                    raise _Stop()
        except (_Stop, Cancelled):
            pass
        except Exception:  # noqa: BLE001 - what a pool whose libraries were ended raises
            if not stopped:
                raise
        with self._lock:
            live, self._live = self._live, {}
        for key, future in live.items():
            if key in kept:
                self._report(key, future)
        self._give_up(stopped, closing)
        if self._stop.is_set() and not self._over():
            if self.local and not self._quit.is_set():
                self._stop.clear()  # the coordinator's own host goes on
                self._why, self._unreachable = None, False
            else:
                self.status = self.status or 4

    def _give_up(self, stopped, closing):
        """Publish dead the attempts of ``stopped`` (``{attempt: whether it was}``) that are
        not yet, as stopped by this host."""
        for key, said in stopped.items():
            if said:
                continue
            if closing:
                won = self._dead(key, "stopped by its host: the job closed", closed=True)
            else:
                won = self._dead(key, f"stopped by its host: {self._why}")
            stopped[key] = won is not None

    def _serve(self, submit):
        capacity = self._capacity()
        poll_s = _poll_s(self._plan["lease_s"])
        lending = [False]

        def lend(on):
            # The pool lends free slots to running libraries only while its owner allows it.
            if on != lending[0] and hasattr(submit, "lend"):
                submit.lend(on)
                lending[0] = on

        while True:
            with self._lock:
                finished = [(key, future) for key, future in self._live.items() if future.done()]
            for key, future in finished:
                if self._report(key, future) is None:  # not written: tried again
                    late = time.monotonic() - self._late.setdefault(key, time.monotonic())
                    if late <= self._plan["lease_s"]:
                        continue
                    # No longer listed as running: the coordinator then gives the attempt up.
                    self.say(
                        f"task {key[0]} attempt {key[1]}: given up, no outcome in {late:.0f} s"
                    )
                self._late.pop(key, None)
                with self._lock:
                    del self._live[key]
            if self._told() or self._stop.is_set() or self._over():
                return
            summary = _guard_summary()
            if summary["violations"] and not self.local:
                self._why = f"its own guard recorded {summary['violations']} violations"
                self.status = 4
                self._stop.set()
                return
            with self._lock:
                free = capacity - len(self._live)
                idle = not self._live
            if self._orphaned:
                if idle:
                    self._why = "the coordinator went quiet"
                    self.status = 5
                    return
                free = 0  # what runs is finished: its outcomes stay for a resume
            for task, attempt in self._open() if free > 0 else ():
                if self._told() or self._stop.is_set() or self._closing.is_set():
                    break  # told to stop meanwhile: nothing more is taken
                key = (task, attempt)
                if not self._due(key):
                    continue  # another host's share, for now
                with self._lock:
                    # Listed as running from before its claim exists: reading its task and
                    # starting it can take longer than two heartbeats on a slow filesystem.
                    self._reserved.add(key)
                try:
                    try:
                        if not self._claim(task, attempt):
                            self._trouble.pop(f"claim {task}.{attempt}", None)
                            continue
                    except OSError as error:
                        why = f"the claim of {task}.{attempt} cannot be written: {error}"
                        self._lasting(f"claim {task}.{attempt}", why)
                        break  # the filesystem is late: looked at again
                    self._trouble.pop(f"claim {task}.{attempt}", None)
                    self._taken.add(task)
                    if self._told() or self._stop.is_set() or self._closing.is_set():
                        # Not started: told to stop, or the job closed, while it was taken.
                        self._dead(key, f"stopped by its host: {self._why or 'the job closed'}")
                        break
                    try:
                        stage = self.files.stage(task, attempt)
                        os.mkdir(stage, 0o700)  # of this claim alone: an existing one is refused
                        arguments = self._arguments(task)
                        options = dict(arguments[5], stage=str(stage / "tree"))
                        lend(False)
                        future = submit(*arguments[:5], options)
                    except Exception as error:  # noqa: BLE001 - this attempt only
                        self._dead(key, f"{type(error).__name__}: {error}")
                        continue
                    with self._lock:
                        self._live[key] = future
                finally:
                    with self._lock:
                        self._reserved.discard(key)
                if not self.local:
                    self.say(f"task {task} attempt {attempt}: started")
                free -= 1
                if free <= 0:
                    break
            if free > 0:
                lend(True)  # nothing more to start now: the free slots may help what runs
            with self._lock:
                running = [future for future in self._live.values() if not future.done()]
            if running:
                wait(running, timeout=poll_s, return_when=FIRST_COMPLETED)
            else:
                self._quit.wait(poll_s)

    def _open(self):
        """The attempts this host may try to claim: of the tasks of complete batches, the
        ones no host has claimed by what the directories list, the longest task first (tasks
        are numbered in that order). A batch file is opened by its number."""
        _poke(self.files.batches, self.token)
        while True:
            try:
                batch = _document(self.files.batch(self._batches + 1), MAX_RECORD)
                if batch.get("plan") != self._digest:
                    raise ShardError("it is of another plan")
                first, digests = int(batch["first"]), list(batch["tasks"])
            except FileNotFoundError:
                self._trouble.pop("batch", None)
                break  # not complete yet
            except (OSError, ShardError, LookupError, TypeError, ValueError) as error:
                self._lasting("batch", f"batch {self._batches + 1} cannot be used: {error}")
                break
            self._trouble.pop("batch", None)
            self._tasks.update({first + index: digest for index, digest in enumerate(digests)})
            self._ranges.append((first, len(digests)))
            self._batches += 1
        offered = self._offers
        for name in _names(self.files.offers, self.token):
            key = _key(name)
            if key and key not in self._void:
                offered[key[0]] = max(key[1], offered.get(key[0], 1))
        if time.monotonic() - self._probed >= self._plan["lease_s"] / 4:
            # A listing can fail or lag for good: the next offer of each task by its name.
            self._probed = time.monotonic()
            for task in self._tasks:
                following = offered.get(task, 1) + 1
                while (task, following) not in self._void:
                    if not self.files.offer(task, following).exists():
                        break
                    offered[task], following = following, following + 1
        claimed = {_key(name) for name in _names(self.files.claims, self.token)}
        latest = [(task, offered.get(task, 1)) for task in sorted(self._tasks)]
        found = [
            key
            for key in latest
            if key in self._unsure or (key not in claimed and key not in self._nonces)
        ]
        now = time.monotonic()
        self._open_since = {key: self._open_since.get(key, now) for key in found}
        return found

    def _others(self):
        """The CPU slots of the other hosts that are there: those whose heartbeat says that
        they wait or work and whose count this host saw rise within the lease, by its own
        clock (a host seen for the first time counts from then). The heartbeats are read
        again after the grace; a listing that shows none leaves this host alone, which
        then takes what it has slots for."""
        now, lease_s = time.monotonic(), self._plan["lease_s"]
        if self._looked is None or now - self._looked >= min(lease_s / 4, GRACE_S):
            self._looked = now
            for name in _names(self.files.hosts, self.token):
                token = name[: -len(".json")]
                if not name.endswith(".json") or name.endswith(".audit.json"):
                    continue
                if token == self.token:
                    continue
                try:
                    found = _document(self.files.hosts / name)
                except (OSError, ShardError):
                    continue  # not to be read now: as it was last seen
                beat, slots = found.get("beat"), found.get("slots")
                if (
                    found.get("state") not in ("waiting", "working")
                    or type(beat) is not int
                    or type(slots) is not int
                    or slots < 1
                ):
                    self._peers.pop(token, None)  # it ended, or says nothing to count on
                    continue
                last = self._peers.get(token)
                rose = now if last is None or beat > last[0] else last[1]
                self._peers[token] = (beat, rose, slots)
        return sum(slots for _, rose, slots in self._peers.values() if now - rose <= lease_s)

    def _due(self, key):
        """Whether this host may go for the attempt ``key`` now. With the plan's ``share``
        a host takes of each batch its share of the tasks, by the slots of the hosts that
        are there (``_others``), rounded up; beyond that it takes an attempt no host has
        claimed since this one first saw it open, the grace ago (a quarter of the lease,
        ``GRACE_S`` at most): the share of a host that died or never came. A task it took
        before, a second attempt and a claim the filesystem gave no answer for are its
        own to take at once."""
        task, attempt = key
        if not self._plan.get("share") or attempt > 1 or task in self._taken:
            return True
        if key in self._unsure:
            return True
        now, grace = time.monotonic(), min(self._plan["lease_s"] / 4, GRACE_S)
        if now - self._open_since.get(key, now) > grace:
            return True
        first, count = next(
            ((first, count) for first, count in self._ranges if first <= task < first + count),
            (task, 1),
        )
        taken = sum(first <= mine < first + count for mine in self._taken)
        own = self._own()
        slots = own + self._others()
        if taken < math.ceil(count * own / slots):
            return True
        if first not in self._said:
            self._said.add(first)
            self.say(
                f"took its share, {taken} of the {count} libraries from task {first} on, by "
                f"its {own} of the {slots} slots of the hosts that are there: it leaves the "
                f"others to them for {grace:g} s"
            )
        return False

    def _lasting(self, what, why):
        """ShardError once ``what`` has failed for the whole lease without a success
        between: a host that can take nothing ends, and with the coordinator's own the
        build, instead of waiting where no other host may come."""
        since = self._trouble.setdefault(what, time.monotonic())
        if time.monotonic() - since > self._plan["lease_s"]:
            raise ShardError(f"this host can take no task: {why}")

    def _claim(self, task, attempt):
        """Whether this host took the attempt: gone for once in its life, with one nonce,
        and only while the attempt is open (its offer exists, it has no claim that this host
        can see and no outcome). A claim the filesystem gave no answer for (OSError) is
        published again, the same bytes: the file is this host's or it is not."""
        key = (task, attempt)
        unsure = key in self._unsure
        if key in self._nonces and not unsure:
            return False
        # One look instead of a claim written in vain, where every host wants the same task.
        if not unsure and self.files.claim(task, attempt).exists():
            return False
        if self.files.outcome(task, attempt).exists():
            self._unsure.discard(key)
            return False
        if attempt > 1:
            try:
                offer = _document(self.files.offer(task, attempt))
            except FileNotFoundError:
                self._offers.pop(task, None)  # none after all: found again if there is one
                return False
            except OSError as error:
                # Not to be read now: looked at again, for the lease at most.
                self._lasting(f"offer {task}.{attempt}", f"an offer cannot be read: {error}")
                return False
            except ShardError:
                offer = {}
            self._trouble.pop(f"offer {task}.{attempt}", None)
            if (offer.get("plan"), offer.get("task"), offer.get("attempt")) != (
                self._digest,
                task,
                attempt,
            ):
                # No offer of this plan: the task's offers are looked for again without it.
                self._void.add(key)
                self._offers.pop(task, None)
                return False
        nonce = self._nonces.get(key) or os.urandom(16).hex()
        document = {
            "schema": SCHEMA,
            "plan": self._digest,
            "task": task,
            "task_sha256": self._tasks.get(task),
            "attempt": attempt,
            "host": self.token,
            "nonce": nonce,
        }
        self._nonces[key] = nonce  # never another one, whatever the filesystem answers
        self._unsure.add(key)
        won = _publish(self.files.claim(task, attempt), document)
        self._unsure.discard(key)
        return won

    def _arguments(self, task):
        """The arguments of ``driver._worker`` for ``task``, as its coordinator wrote them."""
        from . import coverage

        data = _read(self.files.task(task), MAX_RECORD)
        if _sha256(data) != self._tasks[task]:
            raise ShardError(f"task {task} is not the one its batch names")
        document = _parsed(data, self.files.task(task))
        if document.get("plan") != self._digest or document.get("task") != task:
            raise ShardError(f"task {task} is not of this plan")
        arguments = coverage._decode(document["arguments"])
        if len(arguments) != 6 or arguments[3] != str(self.files.job):
            raise ShardError(f"task {task} is not a library of {self.files.job}")
        return arguments

    # --- outcomes ----------------------------------------------------------------------------

    def _report(self, key, future):
        """Publish the outcome of a library that ended: its record, or that it died. Whether
        the outcome is this host's; None if it could not be written now."""
        from ...schema import atomic_write

        task, attempt = key
        try:
            record = future.result()
        except Exception as error:  # noqa: BLE001 - the library's process died
            fault = {"type": type(error).__name__, "message": str(error)[:TEXT]}
            return self._dead(key, f"{fault['type']}: {fault['message']}", fault)
        path = self.files.stage(task, attempt) / "record.json"
        try:
            data = _data(dict(self._bound(key), record=_encoded(record, "the record")))
            if len(data) > MAX_RECORD:
                raise ShardError(f"the record holds more than {MAX_RECORD} bytes")
        except ShardError as error:
            return self._dead(key, f"{type(error).__name__}: {error}")
        try:
            with contextlib.suppress(FileExistsError):  # written by an earlier try
                atomic_write(path, data, overwrite=False)
            if _read(path, MAX_RECORD) != data:
                return self._dead(key, "ShardError: its stage holds another record")
        except ShardError as error:
            return self._dead(key, f"{type(error).__name__}: {error}")
        except OSError as error:
            self.say(f"task {task} attempt {attempt}: its record is not written yet: {error}")
            return None
        return self._outcome(key, state="record", record_sha256=_sha256(data))

    def _dead(self, key, reason, error=None, closed=False):
        extra = {**({"error": error} if error else {}), **({"closed": True} if closed else {})}
        return self._outcome(key, state="dead", reason=reason[:TEXT], **extra)

    def _bound(self, key):
        """What ties a file of an attempt to its claim: the plan, the task and its file, the
        attempt, this host and the nonce of the claim."""
        task, attempt = key
        return {
            "schema": SCHEMA,
            "plan": self._digest,
            "task": task,
            "task_sha256": self._tasks.get(task),
            "attempt": attempt,
            "host": self.token,
            "nonce": self._nonces.get(key),
        }

    def _outcome(self, key, **fields):
        task, attempt = key
        document = dict(self._bound(key), by="host", guard=_guard_summary(), **fields)
        try:
            won = _publish(self.files.outcome(task, attempt), document)
        except OSError as error:
            self.say(f"task {task} attempt {attempt}: its outcome is not written yet: {error}")
            return None
        state = fields["state"] + (f" ({fields['reason']})" if fields.get("reason") else "")
        if not (self.local and won and fields["state"] == "record"):
            self.say(
                f"task {task} attempt {attempt}: {state}"
                + ("" if won else "; not published, the attempt already has an outcome")
            )
        return won

    # --- the lease ---------------------------------------------------------------------------

    def _beat(self, state, detail=None, audit=None):
        from ...schema import atomic_write

        with self._lock:
            live = sorted(f"{task}.{attempt}" for task, attempt in {*self._live, *self._reserved})
        self._beats += 1
        slurm = os.environ.get("SLURM_JOB_ID")
        document = {
            "schema": SCHEMA,
            "plan": self._digest,
            "host": self.token,
            "node": socket.gethostname(),
            "pid": os.getpid(),
            "local": self.local,
            "cpus": self.budget.cpus,
            "slots": self._own(),
            "beat": self._beats,
            "state": state,
            "live": live,
            "guard": (
                {"status": "guarded", "violations": audit["violations"]}
                if audit
                else _guard_summary()
            ),
            **({"detail": detail} if detail else {}),
            **({"audit": audit} if audit else {}),
            **({"slurm_job": slurm} if slurm else {}),
        }
        atomic_write(self.files.host(self.token), _data(document), overwrite=True)

    def _pulse(self):
        """Renew the heartbeat, and read the coordinator's: once that has not changed for
        the lease, this host claims nothing new."""
        lease_s = self._plan["lease_s"]
        seen, since = None, time.monotonic()
        while not self._ended.wait(lease_s / 4):
            with contextlib.suppress(OSError):
                self._beat("working")
                self._renewed = time.monotonic()
            if self.local:
                continue
            try:
                found = _document(self.files.coordinator)
                found = (found.get("token"), found.get("beat"))
            except (OSError, ShardError):
                found = seen
            if found != seen:
                seen, since, self._orphaned = found, time.monotonic(), False
            elif time.monotonic() - since > lease_s:
                self._orphaned = True

    def _watch(self):
        """Stop the libraries once no heartbeat was renewed for half the lease: the
        coordinator gives them up at the full lease. Touches no file, so it cannot hang."""
        lease_s = self._plan["lease_s"]
        while not self._ended.wait(lease_s / 8):
            quiet = time.monotonic() - self._renewed
            if quiet > lease_s / 2 and self._live and not self._stop.is_set():
                self._why = f"it renewed nothing for {quiet:.0f} s"
                self._unreachable = True  # the libraries are stopped before anything is written
                self._stop.set()


def _end_libraries():
    """Kill the process groups the library workers of this process lead
    (``driver._start_worker``), with the helpers and tools in them."""
    import multiprocessing

    if not hasattr(os, "killpg"):
        return
    for child in multiprocessing.active_children():
        with contextlib.suppress(OSError):
            if os.getpgid(child.pid) == child.pid:
                os.killpg(child.pid, signal.SIGKILL)


def _poll_s(lease_s):
    """Seconds between two looks at the job directory."""
    return min(1.0, lease_s / 10)


# --- the coordinator -------------------------------------------------------------------------


def startable(job, resume=False):
    """ShardError unless a sharded build may start in the directory ``job``, or with
    ``resume`` continue there: nothing is written before this holds."""
    from . import freeze

    files = _Files(job)
    if (files.job / freeze.JOB).exists():
        raise ShardError(
            f"{files.job} holds a job record: its build got past synthesis, and only "
            "synthesis is resumed"
        )
    stored = files.plan.exists()
    if stored and not resume:
        raise ShardError(
            f"{files.job} holds the plan of a sharded build: resume it, or build in a new "
            "directory"
        )
    if resume and not stored:
        raise ShardError(f"{files.job} holds no sharded build to resume")


def _abandon(closed, plan, state):
    """End the heartbeat of a coordinator that is gone and, if it never closed the job it
    had made its own, close it: the hosts that wait for it stop waiting."""
    state["stop"].set()
    if state["heart"] is not None:
        state["heart"].join(10)  # it leaves no file half written
    if state["mine"] and not state["closed"] and not state["superseded"]:
        mine = {"reason": "abandoned", "coordinator": state["document"]["token"]}
        with contextlib.suppress(OSError, ShardError):
            _publish(closed, {"schema": SCHEMA, "plan": plan, **mine})


def _pulse(path, state):
    """Write a coordinator's next heartbeat and note when it set out to: for a while after
    that the job is its own (``Coordinator._fence``)."""
    from ...schema import atomic_write

    with state["lock"]:
        began = time.monotonic()
        state["beat"] += 1
        atomic_write(path, _data(dict(state["document"], beat=state["beat"])), overwrite=True)
        state["beat_at"] = began


def _taken(files, token, number):
    """Whether the job has passed from its coordinator ``number`` (0 began it; ``token``)
    to another: the file a resume takes it over with exists and is not this coordinator's
    own claim to the job record, or the one after that claim exists. Those files are made
    once, exclusively, and never change: a heartbeat can be overwritten by a late writer.
    OSError where one of them cannot be read: no answer is no leave to go on."""
    _poke(files.root, token)  # a name looked up before it existed may be remembered
    for following in (number + 1, number + 2):
        try:
            found = _document(files.takeover(following))
        except FileNotFoundError:
            return False
        except ShardError:
            return True
        if found.get("sealed") != token:
            return True
    return False


def _heartbeat(files, token, number, period, state):
    """Renew a coordinator's heartbeat until ``state["stop"]`` is set, or until the job has
    passed to another coordinator: ``state["superseded"]`` then says so."""
    while not state["stop"].wait(period):
        with contextlib.suppress(OSError):  # no answer, no heartbeat: asked again
            if _taken(files, token, number):
                state["superseded"] = True
                return
            _pulse(files.coordinator, state)


class _Task:
    def __init__(self, number, label, layout, plan, future, digest):
        from . import driver

        self.number, self.label, self.layout, self.future = number, label, layout, future
        self.digest = digest  # of its file
        self.case = plan["case"] if plan and not plan.get("base") else None
        self.slug, self.tag = driver.slug(label), driver._tag(layout, plan)
        self.batch = None  # set once its batch is complete: hosts may take it
        self.attempt = 1
        self.pending = True
        self.attempts = []  # what the job record says of each ended attempt
        # Of the current attempt: its claim once read, when that was, the heartbeat count
        # at which its host was first seen not to list it, and since when each thing done
        # for it has failed without a success between.
        self.claim = self.seen = self.unlisted = None
        self.trouble = {}
        self.offer = None  # the offer of the current attempt while it is not published
        self.unwritten = None  # its file's document while a resume has not written it yet
        self.planned = bool(plan)  # whether its library has an MX plan

    def row(self):
        return {
            "task": self.number,
            "type": self.label,
            "layout": self.layout,
            "mx": self.case,
            "attempts": self.attempts,
        }


def _raised(kind, message):
    """An exception that reads as the one a host saw: its type's name and its text."""
    name = kind if isinstance(kind, str) and kind.isidentifier() else "Dead"
    return type(name, (ShardError,), {})(message)


_BUILDS = threading.local()  # .made: lists of the coordinators of the builds in progress


def ended_with_build(build):
    """Decorate ``driver.build_all``: a coordinator the call made is ended when the call
    ends, however it ends (``Coordinator.abandon``), not when the object is collected."""
    import functools

    @functools.wraps(build)
    def run(*arguments, **options):
        made = []
        _BUILDS.__dict__.setdefault("made", []).append(made)
        try:
            return build(*arguments, **options)
        finally:
            _BUILDS.made.pop()
            for coordinator in made:
                coordinator.abandon()

    return run


class Coordinator:
    """The queue of one build's libraries, and the publisher of what the hosts build.

    ``batch()`` yields ``submit(arch, label, layout, out_dir, deny, options)``, as
    ``driver.library_pool`` does: a future of the record ``driver._worker`` returned on some
    host, or of the error that ended the last attempt. ``submit.lend()`` says that the batch
    is complete: only then is it published, and hosts take its tasks. ``budget``, ``limit``,
    ``helpers``, ``cancelled`` and ``progress`` are the build's. ``lease_s``: see
    ``LEASE_S``; ``attempts``: see ``ATTEMPTS``; ``resume``: continue the build stopped in
    ``job``; ``launch``: command prefixes, each started with the worker command appended and
    stopped with the build; ``mixed_cpus``: hosts of another CPU model may work (recorded);
    ``share``: each host takes its share of a batch's libraries (``Host._due``), else as
    many as it has slots for, first come first served.

    ShardError, before anything is written: a job that has a job record, a plan without
    ``resume`` or none with it, another build's plan, a coordinator at work on the job, a
    manifest with a missing part, or a ``shards`` directory that is not this user's alone.
    The directory is made here, before the build's discovery can cache into it.
    """

    works = True  # whether this process builds libraries too (a test may leave it to others)

    def __init__(
        self,
        arch,
        job,
        deny=(),
        *,
        budget=None,
        limit=None,
        helpers=0,
        cancelled=None,
        progress=None,
        lease_s=LEASE_S,
        attempts=ATTEMPTS,
        resume=False,
        launch=(),
        mixed_cpus=False,
        share=True,
        search=None,
    ):
        if type(lease_s) not in (int, float) or not math.isfinite(lease_s) or lease_s <= 0:
            raise ValueError("the shard lease must be a positive number of seconds")
        if type(attempts) is not int or attempts < 1:
            raise ValueError("the shard attempts must be a positive integer")
        self.files = _Files(job)
        self._budget, self._limit, self._cancelled = budget, limit or None, cancelled
        self._say = (
            (lambda message: progress(f"shards: {message}")) if progress else (lambda _: None)
        )
        self._launch, self._resume = list(launch), resume
        startable(self.files.job, resume)
        found = manifest(arch)
        missing = sorted(name for name, value in found.items() if value is None)
        if missing:
            raise ShardError(
                f"this host cannot state its {', '.join(missing)}: without each, no other "
                "host can be shown to build the same libraries"
            )
        self.plan = json.loads(
            json.dumps(
                {
                    "schema": SCHEMA,
                    "arch": arch,
                    "job": str(self.files.job),
                    "deny": [os.fspath(root) for root in deny],
                    "manifest": found,
                    "mixed_cpus": bool(mixed_cpus),
                    "lease_s": float(lease_s),
                    "attempts": attempts,
                    "helpers": helpers,
                    "share": bool(share),
                    # What every library is searched with: a resume with other settings is
                    # another build before it compares a task.
                    "search": search,
                }
            )
        )
        self.digest = _sha256(_data(self.plan))
        self.token = _token("coordinator")
        self._resumes = 0  # the build that began the job; a resume counts on (``_take_over``)
        # Hosts that are a coordinator's own process, under its session's guard: this one's
        # and, of a resumed build, the one's whose libraries the stopped coordinator took.
        self._own = set()
        try:
            self._begin(resume, lease_s)
        except OSError as error:  # refused like any other job that cannot be taken
            raise ShardError(f"the shard files of {self.files.job} cannot be used: {error}")
        self._lock = threading.Lock()
        self._tasks = []
        self._scope = None
        self._batch = 0  # complete batches of this build so far
        self._beats = {}  # host -> (its highest heartbeat count, when this process saw it rise)
        self._done = threading.Event()
        self._opened = self._closed = False
        self._failure = None  # the error that stopped the queue
        self._stopped = False  # cancelled: no submission is accepted any more
        self._thread = self._host_thread = None
        self._host = None
        if self.works:
            self._host = Host(self.files.job, budget, limit=self._limit, local=True, say=self._say)
            self._own.add(self._host.token)
        self._processes = []
        self._poll_s = _poll_s(lease_s)
        self._leases_at = 0.0
        # "mine": the job is this build's to write into and to close. A resumed one is, once
        # its first batch was found to be the stored one: a resume that is refused changes
        # no file. The heartbeat then runs until the build wrote its job record (``finish``)
        # or is gone; it holds no reference to this object.
        self._state = {
            "closed": False,
            "superseded": False,
            "stop": threading.Event(),
            "mine": not resume,
            "heart": None,
            "lock": threading.Lock(),
            "beat": 0,
            "beat_at": time.monotonic(),  # when its newest heartbeat set out
            "document": {
                "schema": SCHEMA,
                "plan": self.digest,
                "token": self.token,
                "host": self._host.token if self._host is not None else None,
            },
        }
        # Called at the end of the build that made this object, or when it is collected.
        self.abandon = weakref.finalize(self, _abandon, self.files.closed, self.digest, self._state)
        if getattr(_BUILDS, "made", None):
            _BUILDS.made[-1].append(self)
        self._wait_s = STOP_WAIT_S + lease_s  # the most the end waits for a thread of its own
        if not resume:
            self._own_it()

    def _begin(self, resume, lease_s):
        """Check that the job is this build's to begin, or to resume."""
        if resume:
            was = _document(self.files.plan)
            differs = sorted(
                name
                for name in was.keys() | self.plan.keys()
                if was.get(name) != self.plan.get(name)
            )
            if differs:
                raise ShardError(
                    f"{self.files.job} holds the plan of another build: "
                    f"{', '.join(differs)} differ"
                )
        # Before discovery, whose cache may be inside: the directory is this build's alone.
        _private(self.files.root)
        if resume:
            self._own |= self._take_over(lease_s)
        elif not _publish(self.files.owner, {"schema": SCHEMA, "coordinator": self.token}):
            raise ShardError(
                f"{self.files.job} has a coordinator at work, or had one: build in a new "
                "directory"
            )

    def _own_it(self):
        """Make the job this coordinator's and start its heartbeat. ShardError if another
        resume of the job did so first, the job got its record meanwhile, or the heartbeat
        cannot be written."""
        try:
            if self._resume:
                startable(self.files.job, True)  # before anything is written
                mine = {"schema": SCHEMA, "coordinator": self.token}
                if not _publish(self.files.takeover(self._resumes), mine):
                    raise ShardError(f"{self.files.job} has a coordinator at work")
            # Before anything else is done as its coordinator: the file names this one.
            _pulse(self.files.coordinator, self._state)
            if self._resume:
                # A coordinator taken for stopped may have written the job record since, or
                # another resume have taken the job while this one was held up.
                startable(self.files.job, True)
                if _taken(self.files, self.token, self._resumes):
                    raise ShardError(f"{self.files.job} has a coordinator at work")
            self._state["mine"] = True
        except OSError as error:
            raise ShardError(f"{self.files.job} cannot be made this build's: {error}") from None
        heart = threading.Thread(
            target=_heartbeat,
            args=(self.files, self.token, self._resumes, self.plan["lease_s"] / 4, self._state),
            name="kintsugi-shard-coordinator",
            daemon=True,
        )
        heart.start()
        self._state["heart"] = heart  # only one that runs is waited for

    # --- one coordinator at a time -----------------------------------------------------------

    def _take_over(self, lease_s):
        """The name of the stopped coordinator's own host, as a set (empty if it had none).
        ShardError if the coordinator this build is resumed from is still at work: it did
        not say it stopped, and its heartbeat changes within half the lease."""
        # Which resume of the job this one is: the next whose file no coordinator has made,
        # to take the job over or, at its end, to keep it (``finish``).
        self._resumes = 1
        while os.path.lexists(self.files.takeover(self._resumes)):
            self._resumes += 1
        try:
            was = _document(self.files.coordinator)
        except FileNotFoundError:
            return set()
        own = {was["host"]} if isinstance(was.get("host"), str) else set()
        with contextlib.suppress(OSError, ShardError):
            closed = _document(self.files.closed)
            newest = (
                self.files.takeover(self._resumes - 1) if self._resumes > 1 else self.files.owner
            )
            holder = _document(newest)
            # It stopped, and said so: the coordinator that has the job by the newest owner
            # file and that the heartbeat names, no earlier one. After "built" it may be
            # merging.
            said = closed.get("reason") != "built" and closed.get("coordinator") == was.get("token")
            if said and was.get("token") in (holder.get("coordinator"), holder.get("sealed")):
                return own
        deadline, read = time.monotonic() + lease_s / 2, False
        while time.monotonic() < deadline or not read:
            time.sleep(min(1.0, lease_s / 10))
            _poke(self.files.root, self.token)  # what the file holds now, not what is remembered
            try:
                now = _document(self.files.coordinator)
            except (OSError, ShardError) as error:
                if time.monotonic() > deadline + lease_s:  # no evidence that it stands still
                    raise ShardError(
                        f"the coordinator's heartbeat in {self.files.job} cannot be read: {error}"
                    ) from None
                read = False
                continue
            read = True  # the last look of the watch must be one that saw it
            if (now.get("token"), now.get("beat")) != (was.get("token"), was.get("beat")):
                raise ShardError(f"{self.files.job} has a coordinator at work")
        startable(self.files.job, True)  # it may have written the job record meanwhile
        return own

    def _mine(self, read=False):
        """_Superseded once the job has passed to another coordinator: as the heartbeat
        last found it, or (``read``) as the files say now (``_taken``)."""
        if read and self._state["mine"] and not self._state["superseded"]:
            if _taken(self.files, self.token, self._resumes):
                self._state["superseded"] = True
        if self._state["superseded"]:
            raise _Superseded(f"another coordinator took {self.files.job} over")

    def _fence(self):
        """_Superseded unless the job is this coordinator's now and for the moment a change
        of it takes. A resume takes a job over only after it watched the heartbeat stand
        still for half the lease, so a coordinator whose newest heartbeat set out less than
        a quarter of the lease ago has the job for another quarter. One whose heartbeat is
        older (it was stalled) asks the files and writes a heartbeat first."""
        self._mine()
        if time.monotonic() - self._state["beat_at"] >= self.plan["lease_s"] / 4:
            self._mine(True)
            _pulse(self.files.coordinator, self._state)

    # --- the build's side --------------------------------------------------------------------

    def scope(self, scope):
        """Take the build's scope, which every batch is published with. Whether the job's
        scope file holds it already and is to stay as it is: that of a resumed build, whose
        refusal changes no file. ShardError if a resumed build's scope is not the stored
        one."""
        self._scope = json.loads(json.dumps(scope))
        if not self._resume:
            return False
        stored = []
        try:
            # The stopped build wrote its scope before its plan; a complete batch holds it.
            _poke(self.files.job, self.token)  # asked anew: it must be there
            stored.append(json.loads((self.files.job / "scope.json").read_text()))
            with contextlib.suppress(FileNotFoundError):
                stored.append(_document(self.files.batch(1), MAX_RECORD).get("scope"))
        except (OSError, ValueError) as error:
            raise ShardError(f"the scope of {self.files.job} cannot be read: {error}") from None
        if any(found != self._scope for found in stored):
            raise ShardError(f"{self.files.job} holds the plan of another build: its scope differs")
        return True

    @contextlib.contextmanager
    def batch(self):
        """Yield ``submit`` for one batch of libraries; ``submit.lend()`` publishes it, and
        so does leaving the block, which then waits for its libraries. Leaving raises
        ``jobs.Cancelled`` once the build was cancelled, and ShardError if the queue failed.
        """
        from ..jobs import Cancelled

        def submit(arch, label, layout, out_dir, deny, options):
            return self._submit(arch, label, layout, out_dir, deny, options)

        def lend(on=True):
            # The pool's owner has no more to submit: the batch is complete. Each host
            # lends the slots it has no library for to its own libraries.
            if on:
                self._seal()

        submit.lend = lend
        try:
            yield submit
            self._seal()
            wait([task.future for task in self._tasks])
        except BaseException:
            self.close("failed")
            raise
        if self._failure is not None:
            self.close("failed")
            raise self._failure
        if self._stopped or (self._cancelled is not None and self._cancelled()):
            self.close("cancelled")
            raise Cancelled("the job was cancelled")

    def _submit(self, arch, label, layout, out_dir, deny, options):
        future = Future()
        with self._lock:
            self._open()
            number = len(self._tasks)
            arguments = [
                arch,
                label,
                layout,
                os.fspath(out_dir),
                [os.fspath(root) for root in deny],
                options,
            ]
            plan = options.get("mx")
            document = {
                "schema": SCHEMA,
                "plan": self.digest,
                "task": number,
                "type": label,
                "layout": layout,
                "mx": plan["case"] if plan and not plan.get("base") else None,
                "arguments": _encoded(arguments, f"the task of {label} {layout}"),
            }
            other = ShardError(
                f"{self.files.job} holds the plan of another build: its task {number} "
                f"is not {label} {layout} with these options"
            )
            unwritten = None
            if self._resume and not self._state["mine"]:
                # Read only: a resume writes nothing before the job is its own (``_seal``).
                try:
                    if _read(self.files.task(number), MAX_RECORD) != _data(document):
                        raise other
                except FileNotFoundError:
                    unwritten = document
            elif not _publish(self.files.task(number), document):
                raise other
            task = _Task(number, label, layout, plan, future, _sha256(_data(document)))
            task.unwritten = unwritten
            if self._stopped or self._failure is not None:
                task.pending = False
                future.cancel()
                future.set_running_or_notify_cancel()
            self._tasks.append(task)
        return future

    def _open(self):
        """Make the directories and publish the plan, once."""
        if self._opened:
            return
        self._opened = True
        for directory in (
            self.files.root,
            self.files.tasks,
            self.files.batches,
            self.files.offers,
            self.files.claims,
            self.files.outcomes,
            self.files.published,
            self.files.work,
            self.files.hosts,
        ):
            _private(directory)
        if not self._resume and not _publish(self.files.plan, self.plan):
            raise ShardError(f"{self.files.job} got the plan of another build meanwhile")

    def _seal(self):
        """Publish the tasks submitted since the last batch as one complete batch, then let
        the hosts work. A resumed build's batch must be the stored one: only then is the
        job opened again."""
        with self._lock:
            mine = [task for task in self._tasks if task.batch is None]
            if not mine:
                return
            document = {
                "schema": SCHEMA,
                "plan": self.digest,
                "batch": self._batch + 1,
                "scope": self._scope,
                "first": mine[0].number,
                "tasks": [task.digest for task in mine],
            }
            other = ShardError(
                f"{self.files.job} holds the plan of another build: its batch "
                f"{self._batch + 1} is not these {len(mine)} libraries in this scope"
            )
            path, stored = self.files.batch(self._batch + 1), False
            if self._resume and not self._state["mine"]:
                # Read only, as its tasks were: nothing is written before the job is taken.
                try:
                    stored = _read(path, MAX_RECORD) == _data(document)
                    if not stored:
                        raise other
                except FileNotFoundError:
                    pass
                for task in mine:
                    self._replay(task)
                self._own_it()  # its first batch is the stored one, or completes it
            for task in mine:
                if task.unwritten is not None and not _publish(
                    self.files.task(task.number), task.unwritten
                ):
                    raise other
                task.unwritten = None
            if not stored and not _publish(path, document):
                raise other
            self._batch += 1
            if self._resume:
                if self._batch > 1:
                    for task in mine:
                        self._replay(task)
                self._tidy(mine)
            for task in mine:
                task.batch = self._batch
            if self._resume:
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(self.files.closed)
            if self._thread is None:
                self._thread = threading.Thread(
                    target=self._watch, name="kintsugi-shards", daemon=True
                )
                self._thread.start()

    def _tidy(self, tasks):
        """Remove the copies a coordinator that stopped while it published left beside
        their places: only a coordinator makes them, and the job is this one's now."""
        places = {self.files.job / task.slug for task in tasks}
        for directory in places | {self.files.job / "audit", self.files.job}:
            for pattern in (".*.part", ".coordinator-*"):  # copies, and what asked anew
                with contextlib.suppress(OSError):
                    for path in list(directory.glob(pattern)):
                        with contextlib.suppress(OSError):
                            path.unlink()

    def _replay(self, task):
        """Take up a task of a resumed build at its latest offered attempt, with what the
        offers say of the attempts before it."""
        while True:
            path = self.files.offer(task.number, task.attempt + 1)
            try:
                offer = _document(path)
            except FileNotFoundError:
                return
            of = (offer.get("plan"), offer.get("task"), offer.get("attempt"))
            if of != (self.digest, task.number, task.attempt + 1) or not isinstance(
                offer.get("after"), dict
            ):
                raise ShardError(f"{path} is not an offer of this build")
            task.attempts.append(offer["after"])
            task.attempt += 1

    def _start_hosts(self):
        """Start this process's host and the launched workers."""
        if self._host is not None:
            self._host_thread = threading.Thread(
                target=self._work, name="kintsugi-shard-host", daemon=True
            )
            self._host_thread.start()
        command = [sys.executable, "-m", __name__, "work", "--job", str(self.files.job)]
        if self._launch:
            _private(self.files.root / "launch")
        for index, prefix in enumerate(self._launch):
            with open(self.files.root / "launch" / f"{index}.log", "ab") as log:
                self._processes.append(
                    subprocess.Popen(  # nosec B603 - the operator's own launch command
                        [*shlex.split(prefix), *command],
                        stdin=subprocess.DEVNULL,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                    )
                )
            self._say(f"launched worker {index}: it writes to shards/launch/{index}.log")

    def _work(self):
        try:
            code = self._host.run(self.plan)
        except BaseException as error:  # noqa: BLE001 - told to the watcher, which fails the build
            self._failure = self._failure or ShardError(
                f"the coordinator's own host failed: {type(error).__name__}: {error}"
            )
            return
        if not self._closed:
            # No other host may ever come: the build fails instead of waiting for one.
            self._failure = self._failure or ShardError(
                f"the coordinator's own host ended ({code}): {self._host.why}"
            )

    def close(self, reason=None):
        """Take no more outcomes: every host stops, the launched workers are stopped.
        ShardError, after synthesis ended well, if another coordinator took the job over."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            tasks = list(self._tasks)
        self._done.set()
        stuck = []
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(self._wait_s)
            if self._thread.is_alive():
                stuck.append("its watcher")
        unfinished = [task for task in tasks if not task.future.done()]
        for task in unfinished:
            task.future.cancel()
            task.future.set_running_or_notify_cancel()
        superseded = self._failure if isinstance(self._failure, _Superseded) else None
        if superseded is None and self._state["superseded"]:
            superseded = _Superseded(f"another coordinator took {self.files.job} over")
        self._state["closed"] = True
        built = reason is None and bool(tasks) and not unfinished
        if built and superseded is None and self._state["mine"]:
            try:
                self._mine(True)  # the merge changes the job: asked anew before it begins
            except _Superseded as error:
                superseded = error
            except OSError:
                pass  # no answer now: the shard section asks again before the record
        if superseded is not None or not built:
            self.finish()  # else the build goes on to its job record, and so does the heartbeat
        if superseded is None and self._state["mine"]:
            with contextlib.suppress(OSError, ShardError):
                _publish(
                    self.files.closed,
                    {
                        "schema": SCHEMA,
                        "plan": self.digest,
                        "reason": reason or ("built" if built else "stopped"),
                        "coordinator": self.token,
                    },
                )
        if self._host_thread is not None:
            # Told in this process: its end must not depend on the shared directory.
            if superseded is None:
                self._host.end()
            else:
                self._host.stop("another coordinator took the job over")  # which stays open
            since = None
            while self._host_thread.is_alive():
                self._host_thread.join(1.0)
                # Its libraries are waited for as a build on one host waits for them; what
                # it does after them is writing its last files.
                since = None if self._host._live else since or time.monotonic()
                if since is not None and time.monotonic() - since > self._wait_s:
                    stuck.append("its own host")
                    break
            session = _guard_summary()
            if session["status"] == "guarded":  # the build's session: its audit is the job's
                session = {
                    "sha256": None,
                    "violations": session["violations"],
                    "library_free": not session["violations"],
                }
                self._host.finish(session)
            else:
                self._host.finish()
        deadline = time.monotonic() + (0 if superseded else STOP_WAIT_S)
        for process in self._processes:
            try:
                process.wait(max(0.0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        if superseded is not None and reason is None:
            raise superseded
        ended = reason is None and superseded is None  # synthesis ended, however little it was
        if ended and self._resume and os.path.lexists(self.files.batch(self._batch + 1)):
            raise ShardError(
                f"{self.files.job} holds the plan of another build: it has a batch "
                f"{self._batch + 1}, which this build did not plan"
            )
        if stuck:
            raise ShardError(
                f"the shard queue of {self.files.job} did not end ({' and '.join(stuck)}): "
                "its directory does not answer"
            )

    def finish(self, record=None, data=None):
        """End this coordinator's heartbeat, after writing the job record if one is given
        (``record``: its file, which must not exist; ``data``: its bytes). Until then a
        resume finds a coordinator at work.

        The right to write the record is taken with the file a resume of the job would
        take it over with (``_Files.takeover``): one exclusive step decides between this
        coordinator and one that took it for stopped, so ShardError and no record if that
        one was first. The record is then written whole and linked into place
        (``schema.atomic_write``), never in place of another, with the mode the job's scope
        file has, behind the fence of a new heartbeat (``_fence``); a coordinator that was
        stalled in the write asks once more and removes a record it wrote in vain."""
        from ...schema import atomic_write

        try:
            if record is not None and not self._state["mine"]:
                # A resumed build that planned no library never took the stored job.
                raise ShardError(f"{self.files.job} is not this build's to write a record for")
            if record is not None:
                self._fence()
                sealed = {"schema": SCHEMA, "sealed": self.token}
                if not _publish(self.files.takeover(self._resumes + 1), sealed):
                    self._state["superseded"] = True
                self._fence()
                record = Path(record)
                try:
                    atomic_write(record, data, overwrite=False)
                except FileExistsError:
                    if record.read_bytes() != data:  # else the answer of a first try was lost
                        raise _Superseded(
                            f"{self.files.job} has another coordinator's job record"
                        ) from None
                except OSError:
                    # The link may have been made and its answer lost, or the clean-up
                    # after it failed: the record is there with these bytes, or it is not.
                    try:
                        made = record.read_bytes() == data
                    except OSError:
                        made = False
                    if not made:
                        raise
                with contextlib.suppress(OSError):  # as a build on one host leaves it
                    scope = os.stat(self.files.job / "scope.json")
                    os.chmod(record, stat.S_IMODE(scope.st_mode))
                if time.monotonic() - self._state["beat_at"] >= self.plan["lease_s"] / 4:
                    # It was stalled while it wrote: a resume may have the job since.
                    try:
                        self._mine(True)
                    except _Superseded:
                        with contextlib.suppress(OSError):
                            if record.read_bytes() == data:
                                os.unlink(record)
                        raise
        finally:
            self._state["stop"].set()
            if self._state["heart"] is not None:
                self._state["heart"].join(self._wait_s)  # it leaves no file half written

    def section(self):
        """The ``shards`` section of the job record: the attempts of each task (a published
        one with what its host's guard had recorded by then) and each host that took one,
        with how it ended and the audit its own guard wrote. A host that has not said how it
        ended is waited for, for the lease at most, and is then listed as lost with its last
        heartbeat: a killed host, or the own host of a coordinator that was stopped.
        ShardError if another coordinator took the job over since synthesis ended."""
        self._mine(True)
        with self._lock:
            tasks = list(self._tasks)
        published = {
            entry.get("host")
            for task in tasks
            for entry in task.attempts
            if entry["outcome"] == "published"
        }
        tokens = sorted({a["host"] for task in tasks for a in task.attempts if a.get("host")})
        deadline = time.monotonic() + self.plan["lease_s"]
        hosts = []
        for token in tokens:
            found, unread = {}, None
            while True:
                _poke(self.files.hosts, self.token)  # its newest heartbeat, not a remembered one
                try:
                    found, unread = _document(self.files.host(token)), None
                except FileNotFoundError:
                    found, unread = {}, None  # it left no heartbeat
                except (OSError, ShardError) as error:
                    unread = error  # not to be read now: no evidence either way
                ended = found.get("state") not in (None, "working")
                # A stopped coordinator's own host ended with it, and wrote nothing more.
                gone = token in self._own and (self._host is None or token != self._host.token)
                if (unread is None and (ended or gone)) or time.monotonic() >= deadline:
                    break
                time.sleep(self._poll_s)
            if unread is not None and token in published:
                # What its guard recorded by its end is not known: no job is sealed without.
                raise ShardError(f"the last heartbeat of the host {token} cannot be read: {unread}")
            audit = found.get("audit") if isinstance(found.get("audit"), dict) else None
            hosts.append(
                {
                    "host": token,
                    "local": token in self._own,
                    # The own host of this coordinator: its guard is the job's session.
                    "session": self._host is not None and token == self._host.token,
                    "published": token in published,
                    "cpus": found.get("cpus"),
                    "state": found.get("state") if ended else "lost",
                    "beat": found.get("beat"),
                    "guard": found.get("guard"),
                    "audit": audit,
                }
            )
        return {
            "schema": SCHEMA,
            "plan": self.digest,
            "lease_s": self.plan["lease_s"],
            "attempts": self.plan["attempts"],
            "mixed_cpus": self.plan["mixed_cpus"],
            "hosts": hosts,
            "tasks": [task.row() for task in tasks],
        }

    # --- the watcher -------------------------------------------------------------------------

    def _watch(self):
        troubled = None
        try:
            self._start_hosts()
            while not self._done.wait(self._poll_s):
                if self._cancelled is not None and self._cancelled():
                    self._end(None)
                    with contextlib.suppress(OSError, ShardError):  # the hosts stop at once
                        _publish(
                            self.files.closed,
                            {
                                "schema": SCHEMA,
                                "plan": self.digest,
                                "reason": "cancelled",
                                "coordinator": self.token,
                            },
                        )
                    return
                if self._failure is not None:
                    raise self._failure
                self._mine()
                try:
                    self._step()
                    troubled = None
                except OSError:
                    # The shared filesystem can stall: only a failure that lasts ends the build.
                    troubled = troubled or time.monotonic()
                    if time.monotonic() - troubled > self.plan["lease_s"]:
                        raise
        except BaseException as error:  # noqa: BLE001 - no future may wait for ever
            if not isinstance(error, ShardError):
                error = ShardError(f"the shard queue failed: {type(error).__name__}: {error}")
            self._failure = self._failure or error
            self._end(self._failure)

    def _end(self, error):
        """End every waiting future: cancelled, or with ``error``."""
        with self._lock:
            self._stopped = True
            tasks = [task for task in self._tasks if task.pending]
        for task in tasks:
            task.pending = False
            if error is None:
                task.future.cancel()
                task.future.set_running_or_notify_cancel()
            else:
                task.future.set_exception(error)

    def _step(self):
        """Publish the outcomes that arrived; give up the attempts whose host went quiet."""
        now = time.monotonic()
        leases = now >= self._leases_at
        if leases:
            self._leases_at = now + self.plan["lease_s"] / 4
        with self._lock:
            tasks = [task for task in self._tasks if task.pending and task.batch is not None]
        if not tasks:
            return
        outcomes = _names(self.files.outcomes, self.token)
        if leases:
            _poke(self.files.claims, self.token)  # the claims are opened by their names
        beats = {}
        for task in tasks:
            if task.offer is not None:
                self._offer(task)  # the filesystem failed when it was first written
            name = f"{task.number}.{task.attempt}"
            # A listing can lag: at each lease check the outcome is opened by its name.
            if name in outcomes or leases:
                self._settle(task)
            if leases and task.pending:
                self._lease(task, beats)

    def _lease(self, task, beats):
        """Publish the current attempt of ``task`` dead once its host has not raised its
        heartbeat count for the lease, counted from when this process first read the claim,
        or has written two more heartbeats that do not list the attempt as running. Times
        are taken when a file is read: a step that publishes can take long."""
        if task.claim is None:
            try:
                task.claim = _document(self.files.claim(task.number, task.attempt))
            except FileNotFoundError:
                return  # no claim yet
            except OSError:
                if not self._lasting(task, "claim"):
                    return  # not readable now
                task.claim = {}  # nor for the whole lease: no host can renew it
            except ShardError:
                task.claim = {}  # no host can renew it
            task.seen = time.monotonic()
        host = task.claim.get("host")
        if host not in beats:
            began = time.monotonic()  # what is read may be older than this, never newer
            try:
                found = _document(self.files.host(host))
                beats[host] = (found.get("beat"), found.get("live"), began, time.monotonic())
            except (OSError, ShardError, TypeError):
                beats[host] = (None, None, began, time.monotonic())
        beat, live, read, ended = beats[host]
        last = self._beats.get(host)
        # A new count was there when its reading ended; silence is measured up to when a
        # reading began.
        if type(beat) is int and (last is None or last[0] is None or beat > last[0]):
            last = self._beats[host] = (beat, ended)
        elif last is None:
            last = self._beats[host] = (None, ended)
        lease_s = self.plan["lease_s"]
        name, dropped = f"{task.number}.{task.attempt}", False
        # A heartbeat read before the claim was, or an older one than was seen already,
        # says nothing of the attempt.
        current = type(beat) is int and beat >= (last[0] or 0) and read >= task.seen
        if current and isinstance(live, list):
            if name in live:
                task.unlisted = None
            elif task.unlisted is None:
                task.unlisted = beat
            else:
                dropped = beat >= task.unlisted + 2
        # As of when the heartbeat was read: nothing is known of the host after that, and a
        # step that publishes meanwhile can take longer than the lease.
        quiet = read - max(task.seen, last[1]) > lease_s
        if not (quiet or dropped):
            return
        why = (
            f"its host {host} renewed nothing for {lease_s:g} s"
            if quiet
            else f"its host {host} does not run it and published no outcome"
        )
        document = {
            "schema": SCHEMA,
            "plan": self.digest,
            "task": task.number,
            "task_sha256": task.digest,
            "attempt": task.attempt,
            "host": host,
            "by": "coordinator",
            "coordinator": self.token,
            "state": "dead",
            "reason": why,
            # The heartbeat count its host stopped at: ``status`` calls the host lost.
            **({"quiet": last[0]} if quiet and type(last[0]) is int else {}),
        }
        try:
            _publish(self.files.outcome(task.number, task.attempt), document)
        except OSError as error:
            if self._lasting(task, "give up"):  # else the task would wait for ever
                raise ShardError(f"attempt {name} cannot be given up: {error}") from None
            return
        task.trouble.pop("give up", None)
        self._settle(task)  # the dead outcome, or the record its host published meanwhile

    def _settle(self, task):
        """Act on the outcome of the current attempt of ``task``, if it has one."""
        attempt = task.attempt
        entry = {"attempt": attempt}
        fault = {}
        try:
            outcome = _document(self.files.outcome(task.number, attempt))
            entry["host"] = outcome.get("host")
            if outcome.get("state") == "record":
                record = self._accept(task, attempt, outcome)
                # What its host's guard had recorded when it published: sealed with the job.
                task.attempts.append(dict(entry, outcome="published", guard=outcome.get("guard")))
                task.pending = False
                task.future.set_result(record)
                return
            of = (outcome.get("plan"), outcome.get("task"), outcome.get("attempt"))
            if of != (self.digest, task.number, attempt):
                raise _Refused("its outcome is not of this attempt")
            entry.update(outcome="dead", reason=str(outcome.get("reason"))[:TEXT])
            fault = outcome.get("error") if isinstance(outcome.get("error"), dict) else {}
            if outcome.get("closed") and self._resume:
                # Stopped when the build it is resumed from closed: no death of the library.
                entry["uncounted"] = True
        except FileNotFoundError as error:
            if str(error.filename) == str(self.files.outcome(task.number, attempt)):
                task.trouble.pop("outcome", None)
                return  # no outcome yet
            if not self._lasting(task, "outcome"):
                return
            reason = f"a file of its record is missing: {error}"
            entry.update(outcome="refused", reason=reason[:TEXT])
        except OSError as error:
            if task.claim is None or not self._lasting(task, "outcome"):
                return  # not taken yet, or the filesystem may be late: looked at again
            entry.update(outcome="refused", reason=f"its files cannot be read: {error}"[:TEXT])
        except (ValueError, LookupError, TypeError, AttributeError, ShardError) as error:
            if isinstance(error, _Superseded):
                raise
            entry.update(outcome="refused", reason=str(error)[:TEXT])
        if entry["outcome"] == "refused":
            try:
                self._retract(task, attempt)
            except OSError as error:
                if self._lasting(task, "retract"):  # in the way of every retry: no offer
                    raise ShardError(
                        f"what attempt {attempt} of task {task.number} left in the job "
                        f"cannot be removed: {error}"
                    ) from None
                return  # tried again
            fault = {"type": "Refused", "message": entry["reason"]}
        task.attempts.append(entry)
        name = f"task {task.number} ({task.label} {task.layout}) attempt {attempt}"
        if sum(not found.get("uncounted") for found in task.attempts) < self.plan["attempts"]:
            task.attempt = attempt + 1
            task.claim = task.seen = task.unlisted = None
            task.trouble = {}
            task.offer = {
                "schema": SCHEMA,
                "plan": self.digest,
                "task": task.number,
                "attempt": task.attempt,
                "coordinator": self.token,
                "after": entry,
            }
            self._say(f"{name} {entry['outcome']}: {entry['reason']}; offered again")
            self._offer(task)
            return
        self._say(f"{name} {entry['outcome']}: {entry['reason']}; no attempt is left")
        task.pending = False
        message = fault["message"] if "message" in fault else entry["reason"]
        task.future.set_exception(_raised(fault.get("type"), message))

    def _offer(self, task):
        """Publish the offer of the current attempt of ``task``. An OSError leaves it to the
        next step: no host takes an attempt without its offer. ShardError if the file holds
        something else."""
        path = self.files.offer(task.number, task.attempt)
        if len(_data(task.offer)) > MAX_FILE:
            raise ShardError(f"the offer of task {task.number} is too large for a host to read")
        if not _publish(path, task.offer):
            # An offer of a coordinator this one took the job from, or none: no host could
            # ever take the attempt.
            of = _document(path)
            if (of.get("plan"), of.get("task"), of.get("attempt")) != (
                self.digest,
                task.number,
                task.attempt,
            ):
                raise ShardError(f"{path} is not the offer of this attempt")
        task.offer = None

    def _lasting(self, task, what):
        """Whether ``what``, done for the current attempt of ``task``, has failed for the
        whole lease without a success between."""
        since = task.trouble.setdefault(what, time.monotonic())
        return time.monotonic() - since > self.plan["lease_s"]

    def _accept(self, task, attempt, outcome):
        """The record of a record outcome, after copying the files of its stage into the
        job. _Refused unless: the outcome and the record are of the claim that won the
        attempt (plan, task and its file, attempt, host, nonce); a host that is not this
        process states what its own guard had recorded, and that is no violation; the
        record is of the task's library and, without ``written``, serializes to the record
        file of its stage; and ``written`` names exactly the files such a library writes,
        each with its sha256, each a regular file under real directories of the stage with
        those bytes, none of a name the job has.

        The files are copied beside their places, the publication is noted (its journal),
        and only then are they linked into place; the stage's tree goes last. A coordinator
        that stopped anywhere in between left a state this method completes: an attempt
        that has a journal is taken up where it was.
        """
        from . import coverage, driver

        self._mine(True)
        stage = self.files.stage(task.number, attempt)
        claim = _document(self.files.claim(task.number, attempt))
        bound = {
            "plan": self.digest,
            "task": task.number,
            "task_sha256": task.digest,
            "attempt": attempt,
            "host": claim.get("host"),
            "nonce": claim.get("nonce"),
        }
        of = (claim.get("plan"), claim.get("task"), claim.get("task_sha256"), claim.get("attempt"))
        wanted = (self.digest, task.number, task.digest, attempt)
        if of != wanted or not bound["host"] or not bound["nonce"]:
            raise _Refused("its claim is not of this plan")
        if any(outcome.get(name) != value for name, value in bound.items()):
            raise _Refused("its outcome is not of the claim that took the attempt")
        journal, noted = self.files.journal(task.number, attempt), None
        _poke(self.files.published, self.token)  # a journal there, not one remembered absent
        with contextlib.suppress(FileNotFoundError):
            # A coordinator of this job began to publish the attempt before this one.
            noted = _document(journal, MAX_RECORD)
        if noted is not None:
            if any(noted.get(name) != value for name, value in bound.items()):
                raise _Refused("another publication of the attempt is recorded")
            if noted.get("own") is True:
                self._own.add(bound["host"])
        if self._host is None or bound["host"] != self._host.token:
            # This process's session is the job's, and its audit the job's session audit.
            # Every other host, the own host of a coordinator that stopped included, states
            # what the guard it ran under had recorded: it must have had one, without a
            # violation.
            guard = outcome.get("guard") if isinstance(outcome.get("guard"), dict) else {}
            if guard.get("status") != "guarded" or type(guard.get("violations")) is not int:
                raise _Refused(f"its host {bound['host']} states no guard of its own")
            if guard["violations"]:
                raise _Refused(
                    f"the guard of its host {bound['host']} recorded "
                    f"{guard['violations']} violations"
                )
        data = _read(stage / "record.json", MAX_RECORD)
        if _sha256(data) != outcome.get("record_sha256"):
            raise _Refused("its record is not the one its outcome names")
        document = _parsed(data, stage / "record.json")
        if any(document.get(name) != value for name, value in bound.items()):
            raise _Refused("its record is not of the claim that took the attempt")
        record = coverage._decode(document["record"])
        if (
            type(record) is not dict
            or record.get("type") != task.label
            or record.get("layout") != task.layout
            or (task.case and (record.get("mx") or {}).get("case") != task.case)
            or type(record.get("written")) is not dict
        ):
            raise _Refused("its record is of another library")
        try:
            summary = driver._summary(record)  # what the merge reads of it first
            if type(summary["kernels"]) not in (int, type(None)):
                raise TypeError("its kernel count is no number")
            kernels = record.get("kernels")
            if kernels is not None and not (
                type(kernels) is list and all(type(kernel) is dict for kernel in kernels)
            ):
                raise TypeError("its kernels are no list of records")
            if not task.planned and (record.get("mx") or record.get("mx_library")):
                raise TypeError("it states an MX case its task does not have")
        except Exception as error:  # noqa: BLE001 - whatever a malformed record raises
            why = f"its record cannot be merged: {type(error).__name__}: {error}"
            raise _Refused(why[:TEXT]) from None
        written = record["written"]
        expected = self._expected(task, record)
        if set(written) != expected:
            odd = sorted(set(written) ^ expected, key=str)
            why = f"its record does not name exactly the files of its library: {odd}"
            raise _Refused(why[:TEXT])
        if not all(type(v) is str and re.fullmatch(r"[0-9a-f]{64}", v) for v in written.values()):
            raise _Refused("its record states no sha256 for a file it names")
        stated = {key: value for key, value in record.items() if key != "written"}
        text = (json.dumps(stated, indent=1, default=str) + "\n").encode()
        if _sha256(text) != written[f"{task.slug}/record_{task.tag}.json"]:
            raise _Refused("its record is not the record file it wrote")
        if noted is not None and noted.get("files") != written:
            raise _Refused("another publication of the attempt is recorded")
        tree, targets = stage / "tree", {name: self.files.job / name for name in written}
        # Asked anew: a name looked up before it existed, or after it went, may be remembered.
        for place in {stage, *(target.parent for target in targets.values())}:
            _poke(place, self.token)
        try:
            os.lstat(tree)  # an error that is not its absence is tried again
            staged = True
        except FileNotFoundError:
            staged = False
        if noted is not None and not staged:
            # Published whole: the tree goes last. What the job holds of it must be those
            # bytes; a logic file may have been withdrawn since, with the job's audit.
            withdrawn = self.files.job / "withdrawn-audit"
            for name, target in targets.items():
                if os.path.lexists(target):
                    if target.is_symlink() or _hash(target) != written[name]:
                        raise _Refused(f"{name} is not the file that was published")
                else:
                    moved = withdrawn / target.name
                    if not moved.is_file() or moved.is_symlink() or _hash(moved) != written[name]:
                        gone = str(target)
                        raise FileNotFoundError(errno.ENOENT, "a published file is gone", gone)
            return record
        for name, target in targets.items():
            if os.path.lexists(target):
                # Only what this attempt's own publication left, in a job that has its journal.
                if noted is None or target.is_symlink() or _hash(target) != written[name]:
                    raise _Refused(f"{name} is published already, by another library")
        # A copy lies beside its place: a link within one directory works on every
        # filesystem. It has this coordinator's name: none touches another's.
        beside = {
            name: target.with_name(f".{target.name}.{self.token}.part")
            for name, target in targets.items()
        }
        parts = []
        try:
            for name, target in targets.items():
                if os.path.lexists(target):
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                _copy(tree, name, written[name], beside[name])
                parts.append((beside[name], target))
            if noted is None:
                note = {
                    "schema": SCHEMA,
                    **bound,
                    "coordinator": self.token,
                    "own": bound["host"] in self._own,
                    "files": written,
                }
                if not _publish(journal, note):
                    raise _Refused("another publication of the attempt is recorded")
            for part, target in parts:
                self._fence()  # before each: a coordinator superseded meanwhile links nothing
                try:
                    os.link(part, target)  # never in place of a file
                except FileExistsError:
                    if not os.path.samefile(part, target):  # else a first try's answer was lost
                        name = target.relative_to(self.files.job).as_posix()
                        raise _Refused(f"{name} is published already, by another library") from None
        finally:
            for part in beside.values():
                with contextlib.suppress(OSError):
                    os.unlink(part)
        os.rename(tree, stage / "published")  # in one step: without its tree it is complete
        shutil.rmtree(stage / "published", ignore_errors=True)
        return record

    def _retract(self, task, attempt):
        """Remove from the job what the publication of a refused attempt left there: the
        files its journal names that hold the bytes it names. Its task is offered again
        only then."""
        _poke(self.files.published, self.token)
        try:
            noted = _document(self.files.journal(task.number, attempt), MAX_RECORD)
        except (FileNotFoundError, ShardError):
            return  # nothing of it was linked: the journal comes first
        files = noted.get("files") if isinstance(noted.get("files"), dict) else {}
        for name, sha256 in files.items():
            if Path(str(name)).is_absolute() or ".." in Path(str(name)).parts:
                continue
            target = self.files.job / str(name)
            _poke(target.parent, self.token)  # what is there, not what is remembered
            if target.is_file() and not target.is_symlink() and _hash(target) == sha256:
                self._fence()  # before each: hashing takes time
                target.unlink()

    def _expected(self, task, record):
        """The names, relative to the job, of the files the library of ``record`` writes:
        its record, its audit, its helpers' audits and, if it has one, its logic file,
        which lies in the library's own directory."""
        audit = f"audit/{task.slug}_{task.tag}"
        names = {f"{task.slug}/record_{task.tag}.json", f"{audit}.json"}
        found = record.get("library_free_audit")
        if type(found) is not dict or found.get("file") != str(self.files.job / f"{audit}.json"):
            raise _Refused("its record does not name the audit of its library")
        for helper in found.get("helpers") or []:
            if type(helper) is dict and helper.get("audit"):
                if type(helper.get("helper")) is not int or helper["helper"] < 0:
                    raise _Refused("its record does not number the helpers of its library")
                names.add(f"{audit}.helper-{helper['helper']}.json")
        logic = record.get("logic_file")
        if logic:
            from . import freeze

            path, problem = Path(str(logic)), record.get("problem_type")
            if (
                path.parent != self.files.job / task.slug
                or path.suffix not in freeze.LOGIC
                or path.name.startswith("record_")
                # As the generator names it, where the record says of which problem it is.
                or (problem is not None and path.name != f"{self.plan['arch']}_{problem}.yaml")
            ):
                raise _Refused(f"its record names {logic}, which is no logic file of its library")
            names.add(f"{task.slug}/{path.name}")
        return names


def _hash(path):
    from .provenance import sha256_file

    return sha256_file(path)


def _copy(tree, name, sha256, part):
    """Copy the file ``name`` of a stage to the new file ``part``. _Refused unless every
    directory down to it is a real directory, it is a regular file of this user, and the
    bytes copied have that sha256: what enters the job is what was hashed, in a file of
    this process's making, whatever happens to the stage's file later."""
    path = Path(tree)
    try:
        for step in name.split("/"):
            if step in ("", ".", "..") or not stat.S_ISDIR(os.lstat(path).st_mode):
                raise _Refused(f"{name} is not under real directories of its stage")
            path = path / step
        source = os.open(path, _READ)
    except FileNotFoundError:
        raise _Refused(f"{name} is not a file its worker wrote") from None
    except OSError:
        if os.path.islink(path):
            raise _Refused(f"{name} is not a file its worker wrote") from None
        raise
    try:
        status = os.fstat(source)
        if not stat.S_ISREG(status.st_mode) or status.st_uid != os.geteuid():
            raise _Refused(f"{name} is not a file its worker wrote")
        with contextlib.suppress(FileNotFoundError):
            os.unlink(part)  # of a coordinator that was stopped here
        digest = hashlib.sha256()
        target = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
        try:
            size = 0
            while chunk := os.read(source, 1 << 20):
                size += len(chunk)
                if size > MAX_RECORD:
                    raise _Refused(f"{name} holds more than {MAX_RECORD} bytes")
                digest.update(chunk)
                view = memoryview(chunk)
                while view:
                    view = view[os.write(target, view) :]
            os.fsync(target)  # on its filesystem before the journal says it is published
        finally:
            os.close(target)
    finally:
        os.close(source)
    if digest.hexdigest() != sha256:
        raise _Refused(f"{name} is not the bytes its worker stated")


# --- command line ----------------------------------------------------------------------------


def status(job):
    """What the shard files of ``job`` say now: its tasks, attempts and hosts."""
    files = _Files(job)
    plan = _document(files.plan)
    tasks, batch = [], 1
    while True:
        try:
            found = _document(files.batch(batch), MAX_RECORD)
            tasks += range(int(found["first"]), int(found["first"]) + len(found["tasks"]))
        except (OSError, ShardError, LookupError, TypeError, ValueError):
            break
        batch += 1
    offered = {}
    for name in _names(files.offers, "status"):
        key = _key(name)
        if key:
            offered[key[0]] = max(key[1], offered.get(key[0], 1))
    recorded = unclaimed = spent = 0
    running, ended = [], []
    given_up = {}  # host -> the heartbeat count at which the coordinator gave it up
    for task in tasks:
        for attempt in range(1, offered.get(task, 1) + 1):
            last = attempt == offered.get(task, 1)
            try:
                host = _document(files.claim(task, attempt)).get("host")
            except (OSError, ShardError):
                unclaimed += last
                continue
            try:
                outcome = _document(files.outcome(task, attempt))
            except (OSError, ShardError):
                running.append({"task": task, "attempt": attempt, "host": host})
                continue
            if outcome.get("by") == "coordinator" and type(outcome.get("quiet")) is int:
                given_up[host] = max(outcome["quiet"], given_up.get(host, 0))
            if not last:  # the coordinator offered the task again after it
                state = "refused" if outcome.get("state") == "record" else "dead"
                ended.append({"task": task, "attempt": attempt, "host": host, "state": state})
            elif outcome.get("state") == "record":
                recorded += 1
            else:
                spent += 1
                ended.append({"task": task, "attempt": attempt, "host": host, "state": "dead"})
    hosts = []
    listed = sorted(_names(files.hosts, "status"))
    # The filesystem's clock where a file can be made here: two machines' clocks can differ.
    now = _poke(files.hosts, "status") or time.time()
    for name in listed:
        if name.endswith(".json") and not name.endswith(".audit.json"):
            with contextlib.suppress(OSError, ShardError):
                found = _document(files.hosts / name)
                keys = ("host", "node", "cpus", "state", "live", "beat", "detail")
                host = {key: found.get(key) for key in keys}
                if host["state"] == "working":
                    # Its last heartbeat says so. It is lost if that is the one at which the
                    # coordinator gave its attempts up, or is older than twice the lease.
                    age = now - os.stat(files.hosts / name).st_mtime
                    if type(host["beat"]) is int and host["beat"] <= given_up.get(host["host"], 0):
                        host["state"] = "lost (no heartbeat since the coordinator gave it up)"
                    elif age > 2 * float(plan.get("lease_s") or LEASE_S):
                        host["state"] = f"lost (no heartbeat for {age:.0f} s)"
                hosts.append(host)
    closed = coordinator = None
    with contextlib.suppress(OSError, ShardError):
        closed = _document(files.closed).get("reason")
    with contextlib.suppress(OSError, ShardError):
        coordinator = _document(files.coordinator).get("beat")
    return {
        "schema": SCHEMA,
        "job": str(files.job),
        "arch": plan.get("arch"),
        "coordinator_beat": coordinator,
        "closed": closed,
        "tasks": len(tasks),
        # Tasks whose latest attempt has a record: published, or about to be checked.
        "recorded": recorded,
        "running": running,
        # Tasks whose latest attempt, a retry included, no host has taken.
        "unclaimed": unclaimed,
        # Tasks whose latest attempt is dead: offered again soon, or none is left.
        "dead": spent,
        "ended_attempts": ended,
        "hosts": hosts,
    }


def _work(args):
    from . import budget as budget_module
    from . import driver

    budget_module.limit_threads()  # this process and every library it starts
    budget_module.raise_file_limit()  # before the budget is detected
    host = Host(
        args.job,
        budget_module.Budget(args.cpus),
        say=lambda message: print(f"shards: {message}", file=sys.stderr, flush=True),
    )
    signal.signal(signal.SIGTERM, lambda *_: host.terminate())
    plan = host.plan()
    misplaced = None if plan is None else host.misplaced(plan)
    if plan is None or misplaced:
        # Nothing is written: there is no plan, or it is not of the directory asked for.
        print(f"shards: {misplaced or host.why}", file=sys.stderr, flush=True)
        return 3 if misplaced else host.status or 2  # 4: stopped while it waited
    deny = [str(root) for root in plan.get("deny") or []]
    # The rules of the driver's own process: the job's, and this host's logic root if set.
    deny += [root for root in [os.environ.get("KINTSUGI_LOGIC_ROOT")] if root and root not in deny]
    _private(host.files.hosts)
    audit = host.files.hosts / f"{host.token}.audit.json"
    guard = driver._guard(plan["job"], deny, audit)
    with guard:
        code = host.run(plan)
    # After the guard wrote its audit: what it recorded in all, and the bytes that say so.
    host.finish(
        {
            "sha256": guard.log_sha256,
            "violations": len(guard.violations),
            "library_free": not guard.violations,
        }
    )
    return code


def count(text):
    """The value of an option that takes a positive integer."""
    try:
        value = int(text)
    except ValueError:
        value = 0
    if value < 1:
        raise argparse.ArgumentTypeError(f"a positive integer, not {text!r}")
    return value


def seconds(text):
    """The value of an option that takes a positive, finite number of seconds."""
    try:
        value = float(text)
    except ValueError:
        value = 0.0
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError(f"a positive number of seconds, not {text!r}")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.shards",
        description="Work on, or look at, a zero-shot build whose libraries are built by "
        "every host that shares its job directory (CPU only).",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    work = commands.add_parser(
        "work", help="build libraries of the job on this host until the job closes"
    )
    work.add_argument("--job", required=True, help="the job directory, at the coordinator's path")
    work.add_argument(
        "--cpus", type=count, help="the most CPUs to use (default: this host's budget)"
    )
    look = commands.add_parser("status", help="print what the job's shard files say now")
    look.add_argument("--job", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "work":
            return _work(args)
        print(json.dumps(status(args.job), indent=1))
        return 0
    except (OSError, ShardError) as error:
        print(f"shards: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
