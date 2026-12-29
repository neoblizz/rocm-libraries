# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Build the libraries of one zero-shot job on any number of hosts that share its directory.

The job directory, on a filesystem every host mounts at the same path, is the only transport.
One coordinator (``driver.build_all(..., shards={...})``) plans a task per library: the
arguments of ``driver._worker``. Any number of hosts (``Host``; ``python -m
kintsugi.advisor.zeroshot.shards work --job DIR``), the coordinator's process among them,
claim tasks while their own CPU budget has a free slot and run each through
``driver.library_pool``, as a build on one host does. An attempt writes every file into a
tree of its own (its *stage*) and publishes one outcome: the record its worker returned, or
that it is dead. The coordinator checks the files of a record against the sha256 its worker
stated and links them into the job; nothing else enters the job, so what a dead or late
attempt writes stays in its stage. A dead attempt's task is offered again, ``attempts`` times
at most; after that it is the dead worker of a build on one host.

Files under ``<job>/shards`` (mode 0700; a file is read only if it is this user's and no one
else can write it), all JSON::

    plan.json          the build: architecture, deny roots, lease, attempts, helper mode and
                       the manifest every host must match (``manifest``)
    tasks/<n>.json     the arguments of task n; n counts on over the batches of a build
    offers/<n>.<k>     attempt k > 1 of task n is open: attempt k - 1 died or was refused
    claims/<n>.<k>     the host that took attempt k of task n
    work/<n>.<k>/      that attempt's stage: ``tree/`` (the files, named as in the job) and
                       ``record.json`` (the record its worker returned)
    outcome/<n>.<k>    how the attempt ended: ``record`` or ``dead`` with the reason
    hosts/<host>.json  a host's heartbeat, replaced at a quarter of the lease
    coordinator.json   the coordinator's heartbeat: a job has one coordinator at a time
    closed             the coordinator takes no more outcomes: every host stops

A claim, an offer and an outcome are each written whole and linked into place, so the first
writer wins and no reader sees part of one. A host that renews no heartbeat for the lease
has lost its attempts: the coordinator publishes them dead, measured on its own clock from
what it reads. Directory listings only find work sooner (on NFS a listing can be stale):
every decision opens the file it is about or creates one exclusively.

The stopped build of a job without a job record can be resumed (``resume``): the plan and the
tasks are computed again and must be the stored ones; published outcomes are kept.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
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
from pathlib import Path, PurePosixPath

SCHEMA = "kintsugi.shards/1"
DIRECTORY = "shards"
LEASE_S = 60.0  # a host that renews nothing for this long has lost its attempts
ATTEMPTS = 2  # hosts a task is given to before it is a dead worker's
PLAN_WAIT_S = 3600.0  # how long a host waits for the coordinator to publish the plan
STOP_WAIT_S = 30.0  # how long a closing coordinator waits for the workers it launched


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
    """Where the files of a job's shards are."""

    def __init__(self, job):
        self.job = Path(job)
        self.root = self.job / DIRECTORY
        self.plan = self.root / "plan.json"
        self.closed = self.root / "closed"
        self.coordinator = self.root / "coordinator.json"
        self.tasks = self.root / "tasks"
        self.offers = self.root / "offers"
        self.claims = self.root / "claims"
        self.outcomes = self.root / "outcome"
        self.work = self.root / "work"
        self.hosts = self.root / "hosts"

    def task(self, task):
        return self.tasks / f"{task}.json"

    def offer(self, task, attempt):
        return self.offers / f"{task}.{attempt}"

    def claim(self, task, attempt):
        return self.claims / f"{task}.{attempt}"

    def outcome(self, task, attempt):
        return self.outcomes / f"{task}.{attempt}"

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


def _read(path):
    """The bytes of ``path``. ShardError unless the opened file is a regular file of this
    user that no one else can write."""
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        status = os.fstat(descriptor)
        if (
            not stat.S_ISREG(status.st_mode)
            or status.st_uid != os.geteuid()
            or status.st_mode & 0o022
        ):
            raise ShardError(f"{path} is not a file of this user alone: not read")
        chunks = []
        while chunk := os.read(descriptor, 1 << 20):
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _document(path):
    """The JSON object a shard file holds; ShardError if it is not one of this schema."""
    try:
        document = json.loads(_read(path))
    except ValueError as error:
        raise ShardError(f"{path} is not JSON: {error}") from None
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise ShardError(f"{path} is not a {SCHEMA} file")
    return document


def _data(document):
    return (json.dumps(document) + "\n").encode()


def _publish(path, document):
    """Create ``path`` holding ``document`` unless it exists; whether the file is this one.

    The file is written whole, then linked into place: the first writer wins. A link whose
    answer was lost reports the file it made as existing, so the file is read back.
    """
    from ...schema import atomic_write

    data = _data(document)
    try:
        atomic_write(path, data, overwrite=False)
        return True
    except FileExistsError:
        try:
            return _read(path) == data
        except (OSError, ShardError):
            return False


def _place(source, target):
    """Give the file ``source`` the name ``target`` as well, never in place of a file: a
    link or, on a filesystem that links only within one directory, a move."""
    try:
        os.link(source, target)
    except FileExistsError:
        if not os.path.samefile(source, target):  # else the answer of a first try was lost
            raise
    except OSError:
        if os.path.lexists(target):
            raise FileExistsError(str(target)) from None
        os.rename(source, target)


def _names(directory, mark):
    """The names in ``directory``: a hint, never a decision. The directory is touched first,
    which makes an NFS client read it again instead of answering from its cache."""
    probe = Path(directory) / f".{mark}"
    with contextlib.suppress(OSError):
        os.close(os.open(probe, os.O_WRONLY | os.O_CREAT, 0o600))
        os.unlink(probe)
    try:
        return set(os.listdir(directory))
    except OSError:
        return set()


def _key(name):
    """``(task, attempt)`` of a file named ``<task>.<attempt>``, else None."""
    found = re.fullmatch(r"(\d+)\.(\d+)", name)
    return (int(found[1]), int(found[2])) if found else None


def _token():
    """A name for this process as a host of a job: its node, its pid and a random part."""
    node = re.sub(r"[^A-Za-z0-9_-]+", "-", socket.gethostname()) or "host"
    return f"{node}-{os.getpid()}-{os.urandom(3).hex()}"


# --- values between hosts --------------------------------------------------------------------


def _same(first, second):
    """Whether two values are equal, a NaN being equal to a NaN in the same place."""
    if isinstance(first, dict) and isinstance(second, dict):
        return first.keys() == second.keys() and all(
            _same(first[key], second[key]) for key in first
        )
    if isinstance(first, (list, tuple)) and type(first) is type(second):
        return len(first) == len(second) and all(map(_same, first, second))
    return first == second or (first != first and second != second)


def _fault(value, where):
    """The first part of ``value`` that JSON with tagged tuples cannot carry, or None."""
    if isinstance(value, dict):
        for key, item in value.items():
            found = _fault(key, f"a key of {where}") or _fault(item, f"{where}[{key!r}]")
            if found:
                return found
        return None
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            found = _fault(item, f"{where}[{index}]")
            if found:
                return found
        return None
    if value is None or isinstance(value, (str, int, float)):
        return None
    return f"{where} is a {type(value).__name__}"


def _encoded(value, what):
    """``value`` as JSON values that decode to it again (``coverage._encode``: tuples and
    keys that are not text are tagged). ShardError names the part that would not."""
    from . import coverage

    try:
        encoded = coverage._encode(value)
        if _same(coverage._decode(json.loads(json.dumps(encoded))), value):
            return encoded
    except (TypeError, ValueError):
        pass
    fault = _fault(value, what) or f"{what} does not survive JSON"
    raise ShardError(f"{what} cannot go to another host: {fault}")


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
    ``arch``, the Python, NumPy and SciPy versions, the CPU model, and every ``KINTSUGI_*``
    variable but ``host_settings``. A part that cannot be read is None.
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
    skipped = host_settings()
    found = {
        "toolchain": toolchain if toolchain.get("status") == "ok" else None,
        "generator": part(coverage.generator_digest),
        "sources": part(coverage.source_digest),
        "package": part(_package_digest),
        "scorer": part(coverage.scorer_digest, arch),
        "profile": part(coverage.profile_digest, arch),
        "python": platform.python_version(),
        "numpy": version("numpy"),
        "scipy": version("scipy"),
        "cpu": cpu_model(),
        "settings": {
            name: value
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
    return {
        "status": "guarded",
        "violations": len(guard.violations),
        "audit_file": str(guard.log_path) if guard.log_path else None,
    }


class Host:
    """One host of a sharded build: it claims tasks while ``budget`` (a ``budget.Budget``;
    this process's own if omitted) has a free slot, at most ``limit`` at once, runs each in a
    library process of its own (``driver.library_pool``) and publishes how it ended.

    ``mixed_cpus``: work although this host's CPU model is not the plan's. ``local``: the
    host is the coordinator's process, which the plan's manifest was taken from. ``say``
    receives one line per event.
    """

    def __init__(self, job, budget=None, *, limit=None, mixed_cpus=False, local=False, say=None):
        from . import budget as budget_module

        self.files = _Files(os.path.abspath(job))
        self.budget = budget or budget_module.Budget()
        self.limit = limit
        self.mixed_cpus = mixed_cpus
        self.local = local
        self.token = _token()
        self.say = say or (lambda message: None)
        self.node = socket.gethostname()
        self._plan = self._digest = None
        self._lock = threading.Lock()
        self._live = {}  # (task, attempt) -> the future of its library
        self._stop = threading.Event()  # the running libraries must stop
        self._quit = threading.Event()  # this host stops working
        self._ended = threading.Event()
        self._why = None
        self._status = 0
        self._beats = 0
        self._renewed = time.monotonic()

    # --- the plan ----------------------------------------------------------------------------

    def plan(self, wait_s=PLAN_WAIT_S):
        """The job's plan, waited for up to ``wait_s`` seconds; None if none appeared."""
        deadline = time.monotonic() + wait_s
        while True:
            try:
                self._digest = hashlib.sha256(_read(self.files.plan)).hexdigest()
                return _document(self.files.plan)
            except FileNotFoundError:
                pass
            if self.files.closed.exists():
                self._why = "the job closed before it had a plan"
                return None
            if time.monotonic() >= deadline or self._quit.wait(1.0):
                self._why = self._why or f"no plan appeared in {self.files.root}"
                return None

    def refusal(self, plan):
        """Why this host must not work on ``plan``, or None."""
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
        try:
            self._capacity()
        except ValueError as error:  # an exact helper count this host's budget cannot hold
            return str(error)
        if self.local:
            return None
        mixed = bool(plan.get("mixed_cpus") or self.mixed_cpus)
        differs = differences(manifest(plan["arch"]), plan.get("manifest") or {}, mixed)
        if differs:
            return (
                "this host would not build what the coordinator builds: it differs in "
                + ", ".join(differs)
            )
        return None

    # --- working -----------------------------------------------------------------------------

    def stop(self, why="stopped"):
        """Stop working: the running libraries stop and are published dead."""
        self._why = self._why or why
        self._quit.set()
        self._stop.set()

    def run(self, plan=None, wait_s=PLAN_WAIT_S):
        """Work on the job until it closes.

        Returns 0 when the job closed, 2 if no plan appeared (in ``wait_s`` seconds, or
        before the job closed), 3 if this host must not work on it (``refusal``), 4 if it
        lost its lease or was stopped: its libraries were stopped and published dead.
        """
        plan = plan or self.plan(wait_s)
        if plan is None:
            self.say(self._why)
            return 2
        if self._digest is None:
            self._digest = hashlib.sha256(_read(self.files.plan)).hexdigest()
        self._plan = plan
        refusal = self.refusal(plan)
        if refusal:
            self.say(f"refused: {refusal}")
            with contextlib.suppress(OSError, ShardError):
                _private(self.files.hosts)
                self._beat("refused", refusal)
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
        for thread in threads:
            thread.start()
        try:
            while not self._over() and not self._status:
                self._pool()
        finally:
            self._ended.set()
            for thread in threads:
                thread.join()
            with contextlib.suppress(OSError, ShardError):
                self._beat("stopped" if self._status else "ended", self._why)
        if not self.local:
            self.say(f"ended: {self._why or 'the job closed'}")
        return self._status

    def _over(self):
        if self._quit.is_set():
            return True
        _names(self.files.root, self.token)
        return self.files.closed.exists()

    def _capacity(self):
        """Libraries this host starts at once: each on the slots ``driver.helper_slots``
        gives it (its own, and those of an exact helper count)."""
        from . import driver

        each = driver.helper_slots(self._plan.get("helpers") or 0, self.budget, self.limit)
        return max(1, self.budget.workers(1 << 30, self.limit) // each)

    def _pool(self):
        """Claim and run libraries in one pool until the job closes or they must stop."""
        from ..jobs import Cancelled
        from . import driver

        self._stop.clear()
        self._renewed = time.monotonic()
        kept = set()
        try:
            with driver.library_pool(
                self.budget, self.limit, None, self._plan.get("helpers") or 0
            ) as submit:
                self._serve(submit)
                closing = not self._stop.is_set()  # the job closed under running libraries
                with self._lock:
                    # What ended before the stop is a result; the rest this host stopped.
                    kept = {key for key, future in self._live.items() if future.done()}
                    stopping = bool(self._live)
                if stopping:
                    raise _Stop()
        except (_Stop, Cancelled):
            pass
        with self._lock:
            live, self._live = self._live, {}
        for key, future in live.items():
            if key in kept:
                self._report(key, future)
            elif closing:
                self._dead(key, "stopped by its host: the job closed", closed=True)
            else:
                self._dead(key, f"stopped by its host: {self._why}")
        if self._stop.is_set() and not self._quit.is_set() and not self._over():
            if self.local:
                self._why = None  # the coordinator's own host goes on
            else:
                self._status = 4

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
                if self._report(key, future) is not None:  # else: not written, tried again
                    with self._lock:
                        del self._live[key]
            if self._stop.is_set() or self._over():
                return
            summary = _guard_summary()
            if summary["violations"] and not self.local:
                self._why = f"its own guard recorded {summary['violations']} violations"
                self._status = 4
                self._stop.set()
                return
            with self._lock:
                free = capacity - len(self._live)
            for task, attempt in self._open() if free > 0 else ():
                try:
                    if not self._claim(task, attempt):
                        continue
                except OSError:
                    break  # the filesystem is late: looked at again
                key = (task, attempt)
                try:
                    stage = self.files.stage(task, attempt)
                    _private(stage)
                    arguments = self._arguments(task)
                    options = dict(arguments[5], stage=str(stage / "tree"))
                    lend(False)
                    future = submit(*arguments[:5], options)
                except Exception as error:  # noqa: BLE001 - this attempt only
                    self._dead(key, f"{type(error).__name__}: {error}")
                    continue
                with self._lock:
                    self._live[key] = future
                if not self.local:
                    self.say(f"task {task} attempt {attempt}: started")
                free -= 1
                if free <= 0:
                    break
            if free > 0:
                lend(True)  # nothing more to start now: the free slots may help what runs
            with self._lock:
                running = list(self._live.values())
            if running:
                wait(running, timeout=poll_s, return_when=FIRST_COMPLETED)
            else:
                self._quit.wait(poll_s)

    def _open(self):
        """The attempts no host has claimed, by what the directories list: the longest task
        first (tasks are numbered in that order)."""
        tasks = sorted(
            int(name[:-5])
            for name in _names(self.files.tasks, self.token)
            if name.endswith(".json") and name[:-5].isdigit()
        )
        offered = {}
        for name in _names(self.files.offers, self.token):
            key = _key(name)
            if key:
                offered[key[0]] = max(key[1], offered.get(key[0], 1))
        claimed = {_key(name) for name in _names(self.files.claims, self.token)}
        return [
            (task, offered.get(task, 1))
            for task in tasks
            if (task, offered.get(task, 1)) not in claimed
        ]

    def _claim(self, task, attempt):
        return _publish(
            self.files.claim(task, attempt),
            {
                "schema": SCHEMA,
                "plan": self._digest,
                "task": task,
                "attempt": attempt,
                "host": self.token,
                "node": self.node,
                "pid": os.getpid(),
            },
        )

    def _arguments(self, task):
        """The arguments of ``driver._worker`` for ``task``, as its coordinator wrote them."""
        from . import coverage

        document = _document(self.files.task(task))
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
            fault = {"type": type(error).__name__, "message": str(error)}
            return self._dead(key, f"{fault['type']}: {fault['message']}", fault)
        path = self.files.stage(task, attempt) / "record.json"
        try:
            data = _data(
                {
                    "schema": SCHEMA,
                    "plan": self._digest,
                    "task": task,
                    "attempt": attempt,
                    "host": self.token,
                    "record": _encoded(record, "the record"),
                }
            )
        except ShardError as error:
            return self._dead(key, f"{type(error).__name__}: {error}")
        try:
            with contextlib.suppress(FileExistsError):  # written by an earlier try
                atomic_write(path, data, overwrite=False)
            if _read(path) != data:
                return self._dead(key, "ShardError: its stage holds another record")
        except OSError as error:
            self.say(f"task {task} attempt {attempt}: its record is not written yet: {error}")
            return None
        return self._outcome(key, state="record", record_sha256=hashlib.sha256(data).hexdigest())

    def _dead(self, key, reason, error=None, closed=False):
        extra = {**({"error": error} if error else {}), **({"closed": True} if closed else {})}
        return self._outcome(key, state="dead", reason=reason, **extra)

    def _outcome(self, key, **fields):
        task, attempt = key
        document = {
            "schema": SCHEMA,
            "plan": self._digest,
            "task": task,
            "attempt": attempt,
            "host": self.token,
            "by": "host",
            "local": self.local,
            "guard": _guard_summary(),
            **fields,
        }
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

    def _beat(self, state, detail=None):
        from ...schema import atomic_write

        with self._lock:
            live = sorted(f"{task}.{attempt}" for task, attempt in self._live)
        self._beats += 1
        document = {
            "schema": SCHEMA,
            "host": self.token,
            "node": self.node,
            "pid": os.getpid(),
            "local": self.local,
            "cpus": self.budget.cpus,
            "beat": self._beats,
            "state": state,
            "live": live,
            "guard": _guard_summary(),
            **({"detail": detail} if detail else {}),
            **({"slurm_job": os.environ["SLURM_JOB_ID"]} if os.environ.get("SLURM_JOB_ID") else {}),
        }
        atomic_write(self.files.host(self.token), _data(document), overwrite=True)

    def _pulse(self):
        """Renew the heartbeat; stop the libraries if one of them was declared dead."""
        period = self._plan["lease_s"] / 4
        while not self._ended.wait(period):
            try:
                self._beat("working")
                self._renewed = time.monotonic()
            except OSError:
                continue
            with self._lock:
                running = [item for item in self._live.items() if not item[1].done()]
            # An outcome this host did not publish: it publishes only for an ended library.
            lost = [
                key
                for key, future in running
                if self.files.outcome(*key).exists() and not future.done()
            ]
            if lost and not self._stop.is_set():
                self._why = f"attempt {lost[0][0]}.{lost[0][1]} was declared dead"
                self._stop.set()

    def _watch(self):
        """Stop the libraries once no heartbeat was renewed for half the lease: the
        coordinator gives them up at the full lease. Touches no file, so it cannot hang."""
        lease_s = self._plan["lease_s"]
        while not self._ended.wait(lease_s / 8):
            quiet = time.monotonic() - self._renewed
            if quiet > lease_s / 2 and self._live and not self._stop.is_set():
                self._why = f"it renewed nothing for {quiet:.0f} s"
                self._stop.set()


def _poll_s(lease_s):
    """Seconds between two looks at the job directory."""
    return min(1.0, lease_s / 10)


# --- the coordinator -------------------------------------------------------------------------


def startable(job, resume=False):
    """ShardError unless a sharded build may start in the directory ``job``, or with
    ``resume`` continue there: nothing is written before this holds."""
    from . import freeze

    files = _Files(os.path.abspath(job))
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
    """Close a job whose coordinator is gone without closing it: its hosts stop waiting."""
    if not state["closed"]:
        with contextlib.suppress(OSError, ShardError):
            _publish(closed, {"schema": SCHEMA, "plan": plan, "reason": "abandoned"})


class _Task:
    def __init__(self, number, label, layout, plan, future):
        from . import driver

        self.number, self.label, self.layout, self.future = number, label, layout, future
        self.case = plan["case"] if plan and not plan.get("base") else None
        self.slug, self.tag = driver.slug(label), driver._tag(layout, plan)
        self.attempt = 1
        self.pending = True
        self.attempts = []  # what the job record says of each ended attempt
        # Of the current attempt: when its claim was read, its host, since when reading fails.
        self.seen = self.host = self.troubled = None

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


class Coordinator:
    """The queue of one build's libraries, and the publisher of what the hosts build.

    ``batch()`` yields ``submit(arch, label, layout, out_dir, deny, options)``, as
    ``driver.library_pool`` does: a future of the record ``driver._worker`` returned on some
    host, or of the error that ended the last attempt. ``budget``, ``limit``, ``helpers``,
    ``cancelled`` and ``progress`` are the build's. ``lease_s``: see ``LEASE_S``;
    ``attempts``: see ``ATTEMPTS``; ``resume``: continue the build stopped in ``job``;
    ``launch``: command prefixes, each started with the worker command appended and stopped
    with the build; ``mixed_cpus``: hosts of another CPU model may work (recorded);
    ``local``: whether this process works on tasks too.

    ShardError, before anything is written: a job that has a job record, a plan without
    ``resume`` or none with it, another build's plan, a manifest with a missing part, or a
    ``shards`` directory that is not this user's alone. The directory is made here, before
    the build's discovery can cache into it.
    """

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
        local=True,
    ):
        if isinstance(lease_s, bool) or not isinstance(lease_s, (int, float)) or lease_s <= 0:
            raise ValueError("the shard lease must be a positive number of seconds")
        if type(attempts) is not int or attempts < 1:
            raise ValueError("the shard attempts must be a positive integer")
        self.files = _Files(os.path.abspath(job))
        self._budget, self._limit, self._cancelled = budget, limit, cancelled
        self._say = (
            (lambda message: progress(f"shards: {message}")) if progress else (lambda _: None)
        )
        self._launch, self._local, self._resume = list(launch), local, resume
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
                    "deny": [str(root) for root in deny],
                    "manifest": found,
                    "mixed_cpus": bool(mixed_cpus),
                    "lease_s": float(lease_s),
                    "attempts": attempts,
                    "helpers": helpers,
                }
            )
        )
        self._bytes = _data(self.plan)
        self.digest = hashlib.sha256(self._bytes).hexdigest()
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
        self.token, self._beat = _token(), 0
        if resume:
            self._take_over(lease_s)
        self._renew()
        # A build that ends before it could close (discovery failed) still tells the hosts.
        self._state = {"closed": False}
        weakref.finalize(self, _abandon, self.files.closed, self.digest, self._state)
        self._lock = threading.Lock()
        self._tasks = []
        self._offered = {}  # task -> its latest offered attempt, of a resumed build
        self._beats = {}  # host -> (its last heartbeat, when this process first read it)
        self._done = threading.Event()
        self._opened = self._closed = False
        self._failure = None  # the error that stopped the queue
        self._stopped = False  # cancelled: no submission is accepted any more
        self._thread = self._host = self._host_thread = None
        self._processes = []
        self._poll_s = _poll_s(lease_s)
        self._leases_at = 0.0

    # --- one coordinator at a time -----------------------------------------------------------

    def _take_over(self, lease_s):
        """ShardError if the coordinator this build is resumed from is still at work: its
        process is alive on this node, or its heartbeat changes within half the lease."""
        try:
            was = _document(self.files.coordinator)
        except FileNotFoundError:
            return
        with contextlib.suppress(OSError, ShardError):
            if _document(self.files.closed).get("reason") != "built":
                return  # it stopped, and said so; after "built" it may be merging
        if was.get("node") == socket.gethostname():
            try:
                os.kill(int(was.get("pid")), 0)
            except (ProcessLookupError, TypeError, ValueError):
                return  # gone
            except PermissionError:
                pass  # alive, and another user's
            raise ShardError(
                f"{self.files.job} has a coordinator at work: process {was.get('pid')} on "
                "this node"
            )
        deadline = time.monotonic() + lease_s / 2
        while time.monotonic() < deadline:
            time.sleep(min(1.0, lease_s / 10))
            if _document(self.files.coordinator).get("beat") != was.get("beat"):
                raise ShardError(f"{self.files.job} has a coordinator at work on {was.get('node')}")

    def _renew(self):
        """Write this coordinator's heartbeat. ShardError if another one has taken the job
        over meanwhile: this one must not publish or merge any more."""
        from ...schema import atomic_write

        if self._beat:
            try:
                token = _document(self.files.coordinator).get("token")
            except (OSError, ShardError):
                token = self.token  # unreadable now: written again below
            if token != self.token:
                raise _Superseded(f"another coordinator took {self.files.job} over")
        self._beat += 1
        document = {
            "schema": SCHEMA,
            "plan": self.digest,
            "token": self.token,
            "node": socket.gethostname(),
            "pid": os.getpid(),
            "beat": self._beat,
        }
        atomic_write(self.files.coordinator, _data(document), overwrite=True)

    # --- the build's side --------------------------------------------------------------------

    @contextlib.contextmanager
    def batch(self):
        """Yield ``submit`` for one batch of libraries. Leaving raises ``jobs.Cancelled``
        once the build was cancelled, and ShardError if the queue failed."""
        from ..jobs import Cancelled

        def submit(arch, label, layout, out_dir, deny, options):
            return self._submit(arch, label, layout, out_dir, deny, options)

        # A pool's owner says when it has no more to submit; here each host says so to its own.
        submit.lend = lambda on=True: None
        try:
            yield submit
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
            task = _Task(number, label, layout, options.get("mx"), future)
            arguments = [arch, label, layout, str(out_dir), list(deny), options]
            document = {
                "schema": SCHEMA,
                "plan": self.digest,
                "task": number,
                "type": label,
                "layout": layout,
                "mx": task.case,
                "arguments": _encoded(arguments, f"the task of {label} {layout}"),
            }
            if not _publish(self.files.task(number), document):
                raise ShardError(
                    f"{self.files.job} holds the plan of another build: its task {number} "
                    f"is not {label} {layout} with these options"
                )
            task.attempt = self._offered.get(number, 1)
            for attempt in range(2, task.attempt + 1):  # of a resumed build
                with contextlib.suppress(OSError, ShardError):
                    task.attempts.append(_document(self.files.offer(number, attempt))["after"])
            if self._stopped or self._failure is not None:
                task.pending = False
                future.cancel()
                future.set_running_or_notify_cancel()
            self._tasks.append(task)
        return future

    def _open(self):
        """Publish the plan and start the watcher, this process's host and the launched
        workers, once."""
        if self._opened:
            return
        self._opened = True
        _private(self.files.root)
        for directory in (
            self.files.tasks,
            self.files.offers,
            self.files.claims,
            self.files.outcomes,
            self.files.work,
            self.files.hosts,
        ):
            _private(directory)
        if self._resume:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(self.files.closed)
            for name in _names(self.files.offers, "coordinator"):
                key = _key(name)
                if key:
                    self._offered[key[0]] = max(key[1], self._offered.get(key[0], 1))
        elif not _publish(self.files.plan, self.plan):
            raise ShardError(f"{self.files.job} got the plan of another build meanwhile")
        self._thread = threading.Thread(target=self._watch, name="kintsugi-shards", daemon=True)
        self._thread.start()

    def _start_hosts(self):
        """Start this process's host and the launched workers. The watcher does it at its
        first look, so that a resumed build whose first tasks are refused starts none."""
        if self._local:
            self._host = Host(
                self.files.job, self._budget, limit=self._limit, local=True, say=self._say
            )
            self._host_thread = threading.Thread(
                target=self._work, name="kintsugi-shard-host", daemon=True
            )
            self._host_thread.start()
        command = [sys.executable, "-m", __name__, "work", "--job", str(self.files.job)]
        if self.plan["mixed_cpus"]:
            command.append("--mixed-cpus")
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
            self._say(f"launched a worker: {prefix} ...")

    def _work(self):
        try:
            self._host.run(self.plan)
        except BaseException as error:  # noqa: BLE001 - told to the watcher, which fails the build
            self._failure = self._failure or ShardError(
                f"the coordinator's own host failed: {type(error).__name__}: {error}"
            )

    def close(self, reason=None):
        """Take no more outcomes: every host stops, the launched workers are stopped.
        ShardError, after synthesis ended well, if another coordinator took the job over."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            tasks = list(self._tasks)
        self._state["closed"] = True
        self._done.set()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join()
        unfinished = [task for task in tasks if not task.future.done()]
        for task in unfinished:
            task.future.cancel()
            task.future.set_running_or_notify_cancel()
        if not self._opened:
            return
        superseded = self._failure if isinstance(self._failure, _Superseded) else None
        if reason is None and not unfinished and self._failure is None:
            try:
                self._renew()  # before the merge
            except _Superseded as error:
                superseded = error
        if superseded is None:
            with contextlib.suppress(OSError):
                _publish(
                    self.files.closed,
                    {
                        "schema": SCHEMA,
                        "plan": self.digest,
                        "reason": reason or ("stopped" if unfinished else "built"),
                    },
                )
        elif self._host is not None:
            self._host.stop("another coordinator took the job over")  # which stays open
        if self._host_thread is not None:
            self._host_thread.join()  # its libraries have stopped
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

    def section(self):
        """The ``shards`` section of the job record: each host that took an attempt, with
        what its own guard had recorded at its last heartbeat, and the attempts of each task."""
        with self._lock:
            tasks = list(self._tasks)
        tokens = sorted({a["host"] for task in tasks for a in task.attempts if a.get("host")})
        hosts = []
        for token in tokens:
            try:
                found = _document(self.files.host(token))
            except (OSError, ShardError):
                found = {}
            hosts.append(
                {
                    "host": token,
                    "node": found.get("node"),
                    "local": found.get("local"),
                    "cpus": found.get("cpus"),
                    "guard": found.get("guard"),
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
            if not self._done.wait(min(self._poll_s, 0.2)):
                self._start_hosts()
            while not self._done.wait(self._poll_s):
                if self._cancelled is not None and self._cancelled():
                    self._end(None)
                    with contextlib.suppress(OSError):  # the hosts stop at once
                        _publish(
                            self.files.closed,
                            {"schema": SCHEMA, "plan": self.digest, "reason": "cancelled"},
                        )
                    return
                if self._failure is not None:
                    raise self._failure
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
            self._renew()
        with self._lock:
            tasks = [task for task in self._tasks if task.pending]
        if not tasks:
            return
        outcomes = _names(self.files.outcomes, "coordinator")
        beats = {}
        for task in tasks:
            name = f"{task.number}.{task.attempt}"
            # A listing can lag: at each lease check the outcome is opened by its name.
            if name in outcomes or leases:
                self._settle(task)
            if leases and task.pending:
                self._lease(task, now, beats)

    def _lease(self, task, now, beats):
        """Publish the current attempt of ``task`` dead once its host renewed nothing for
        the lease, counted from when this process first read the claim."""
        if task.seen is None:
            try:
                task.host = _document(self.files.claim(task.number, task.attempt)).get("host")
            except OSError:
                return  # no claim yet, or not readable now
            except ShardError:
                task.host = None  # no host can renew it
            task.seen = now
        host = task.host
        if host not in beats:
            try:
                beats[host] = _document(self.files.host(host)).get("beat")
            except (OSError, ShardError, TypeError):
                beats[host] = None
        if host not in self._beats or self._beats[host][0] != beats[host]:
            self._beats[host] = (beats[host], now)
        lease_s = self.plan["lease_s"]
        if now - max(task.seen, self._beats[host][1]) <= lease_s:
            return
        _publish(
            self.files.outcome(task.number, task.attempt),
            {
                "schema": SCHEMA,
                "plan": self.digest,
                "task": task.number,
                "attempt": task.attempt,
                "host": host,
                "by": "coordinator",
                "state": "dead",
                "reason": f"its host {host} renewed nothing for {lease_s:g} s",
            },
        )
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
                task.attempts.append(dict(entry, outcome="published"))
                task.pending = False
                task.future.set_result(record)
                return
            entry.update(outcome="dead", reason=str(outcome.get("reason")))
            fault = outcome.get("error") if isinstance(outcome.get("error"), dict) else {}
            if outcome.get("closed") and self._resume:
                # Stopped when the build it is resumed from closed: no death of the library.
                entry["uncounted"] = True
        except FileNotFoundError as error:
            if str(error.filename) == str(self.files.outcome(task.number, attempt)):
                return  # no outcome yet
            if not self._lasting(task):
                return
            entry.update(outcome="refused", reason=f"a file of its record is missing: {error}")
        except OSError as error:
            if not self._lasting(task):
                return  # the filesystem may be late: looked at again
            entry.update(outcome="refused", reason=f"its files cannot be read: {error}")
        except (ValueError, LookupError, TypeError, ShardError) as error:
            entry.update(outcome="refused", reason=str(error))
        if entry["outcome"] == "refused":
            fault = {"type": "Refused", "message": entry["reason"]}
        task.attempts.append(entry)
        name = f"task {task.number} ({task.label} {task.layout}) attempt {attempt}"
        if sum(not found.get("uncounted") for found in task.attempts) < self.plan["attempts"]:
            task.attempt, task.seen, task.host, task.troubled = attempt + 1, None, None, None
            _publish(
                self.files.offer(task.number, task.attempt),
                {
                    "schema": SCHEMA,
                    "plan": self.digest,
                    "task": task.number,
                    "attempt": task.attempt,
                    "after": entry,
                },
            )
            self._say(f"{name} {entry['outcome']}: {entry['reason']}; offered again")
            return
        self._say(f"{name} {entry['outcome']}: {entry['reason']}; no attempt is left")
        task.pending = False
        task.future.set_exception(
            _raised(fault.get("type"), fault.get("message") or entry["reason"])
        )

    def _lasting(self, task):
        """Whether reading the current attempt of ``task`` has failed for the whole lease."""
        task.troubled = task.troubled or time.monotonic()
        return time.monotonic() - task.troubled > self.plan["lease_s"]

    def _accept(self, task, attempt, outcome):
        """The record of a record outcome, after linking the files of its stage into the
        job. _Refused, with nothing published, if the record is not of this attempt and
        library, its host's guard recorded a violation, a file is not the bytes its worker
        stated, or a name it wrote is taken by another file."""
        from . import coverage
        from .provenance import sha256_file

        stage = self.files.stage(task.number, attempt)
        host = outcome.get("host")
        if _document(self.files.claim(task.number, attempt)).get("host") != host:
            raise _Refused("its record is not of the host that claimed the attempt")
        guard = outcome.get("guard") if isinstance(outcome.get("guard"), dict) else {}
        # This process's own host runs under the session's guard, which the job records.
        mine = self._host is not None and host == self._host.token
        if guard.get("violations") and not mine:
            raise _Refused(
                f"the guard of its host {host} recorded {guard['violations']} violations"
            )
        data = _read(stage / "record.json")
        if hashlib.sha256(data).hexdigest() != outcome.get("record_sha256"):
            raise _Refused("its record is not the one its outcome names")
        document = json.loads(data)
        if any(document.get(n) != outcome.get(n) for n in ("plan", "task", "attempt", "host")):
            raise _Refused("its record is of another attempt")
        if (document["plan"], document["task"], document["attempt"]) != (
            self.digest,
            task.number,
            attempt,
        ):
            raise _Refused("its record is of another attempt")
        record = coverage._decode(document["record"])
        if (
            not isinstance(record, dict)
            or record.get("type") != task.label
            or record.get("layout") != task.layout
            or (task.case and (record.get("mx") or {}).get("case") != task.case)
            or not isinstance(record.get("written"), dict)
        ):
            raise _Refused("its record is of another library")
        tree, audits = stage / "tree", f"audit/{task.slug}_{task.tag}."
        named = [record.get("logic_file"), (record.get("library_free_audit") or {}).get("file")]
        for path in filter(None, named):
            if os.path.relpath(str(path), self.files.job) not in record["written"]:
                raise _Refused(f"its record names {path}, which is no file it wrote in the job")
        links = []
        for name, sha256 in record["written"].items():
            parts = PurePosixPath(name).parts if isinstance(name, str) else ()
            mine = len(parts) > 1 and parts[0] == task.slug
            if ".." in parts or not (mine or (len(parts) == 2 and name.startswith(audits))):
                raise _Refused(f"its record names {name!r}, which is no file of its library")
            links.append((name, sha256))
        if (tree / task.slug).is_dir():
            # What the worker wrote without naming it is in the job of a build on one host.
            for path in sorted((tree / task.slug).rglob("*")):
                name = path.relative_to(tree).as_posix()
                if name not in record["written"] and not path.is_dir():
                    links.append((name, None))
        todo = []
        for name, sha256 in links:
            source, target = tree / name, self.files.job / name
            if target.is_symlink() or target.exists():
                if sha256 is None or target.is_symlink() or sha256_file(target) != sha256:
                    raise _Refused(f"{name} is published already, by another library")
                continue  # linked before this build was resumed
            if source.is_symlink() or not source.is_file():
                raise _Refused(f"{name} is not a file its worker wrote")
            if sha256 is not None and sha256_file(source) != sha256:
                raise _Refused(f"{name} is not the bytes its worker stated")
            todo.append((source, target))
        placed = []
        try:
            for source, target in todo:
                target.parent.mkdir(parents=True, exist_ok=True)
                _place(source, target)
                placed.append((source, target))
        except OSError as error:
            for source, target in placed:  # back to where nothing of it is in the job
                with contextlib.suppress(OSError):
                    if source.exists():
                        target.unlink()
                    else:
                        os.rename(target, source)
            if isinstance(error, FileExistsError):
                raise _Refused(f"{error} is published already, by another library") from None
            raise
        shutil.rmtree(tree, ignore_errors=True)  # the job holds them now
        return record


# --- command line ----------------------------------------------------------------------------


def status(job):
    """What the shard files of ``job`` say now: its tasks, attempts and hosts."""
    files = _Files(os.path.abspath(job))
    plan = _document(files.plan)
    tasks = sorted(
        int(name[:-5])
        for name in _names(files.tasks, "status")
        if name.endswith(".json") and name[:-5].isdigit()
    )
    claims = {_key(name) for name in _names(files.claims, "status")} - {None}
    states, running = {}, []
    for key in sorted(claims):
        try:
            states[key] = _document(files.outcome(*key)).get("state")
        except FileNotFoundError:
            with contextlib.suppress(OSError, ShardError):
                running.append(
                    {
                        "task": key[0],
                        "attempt": key[1],
                        "host": _document(files.claim(*key))["host"],
                    }
                )
        except (OSError, ShardError):
            states[key] = "unreadable"
    hosts = []
    for name in sorted(_names(files.hosts, "status")):
        if name.endswith(".json") and not name.endswith(".audit.json"):
            with contextlib.suppress(OSError, ShardError):
                found = _document(files.hosts / name)
                hosts.append(
                    {k: found.get(k) for k in ("host", "node", "cpus", "state", "live", "beat")}
                )
    closed = coordinator = None
    with contextlib.suppress(OSError, ShardError):
        closed = _document(files.closed).get("reason")
    with contextlib.suppress(OSError, ShardError):
        found = _document(files.coordinator)
        coordinator = {name: found.get(name) for name in ("node", "pid", "beat")}
    recorded = {task for (task, _), state in states.items() if state == "record"}
    return {
        "schema": SCHEMA,
        "job": str(files.job),
        "arch": plan.get("arch"),
        "coordinator": coordinator,
        "closed": closed,
        "tasks": len(tasks),
        "recorded": len(recorded),
        "running": running,
        "unclaimed": len([task for task in tasks if not any(key[0] == task for key in claims)]),
        "dead_attempts": sorted(f"{t}.{a}" for (t, a), state in states.items() if state == "dead"),
        "hosts": hosts,
    }


def _work(args):
    from . import budget as budget_module
    from . import driver

    budget_module.limit_threads()  # this process and every library it starts
    host = Host(
        args.job,
        budget_module.Budget(args.cpus),
        mixed_cpus=args.mixed_cpus,
        say=lambda message: print(f"shards: {message}", file=sys.stderr, flush=True),
    )
    signal.signal(signal.SIGTERM, lambda *_: host.stop("terminated"))
    plan = host.plan()
    if plan is None:
        return host.run()  # says why, and returns 2
    deny = [str(root) for root in plan.get("deny") or []]
    # The rules of the driver's own process: the job's, and this host's logic root if set.
    deny += [root for root in [os.environ.get("KINTSUGI_LOGIC_ROOT")] if root and root not in deny]
    audit = _Files(plan["job"]).hosts / f"{host.token}.audit.json"
    with driver._guard(plan["job"], deny, audit):
        return host.run(plan)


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
    work.add_argument("--cpus", type=int, help="the most CPUs to use (default: this host's budget)")
    work.add_argument(
        "--mixed-cpus",
        action="store_true",
        help="work although this host's CPU model is not the coordinator's",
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
