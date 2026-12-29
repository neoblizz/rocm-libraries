# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""One CPU budget for everything a zero-shot process runs at once.

A slot is one CPU and one live worker process. A library's worker holds a slot from before it
is spawned until after it has exited; a build starts a library only when a slot is free, so
several builds in one server share the CPUs and the memory instead of each sizing a pool of
its own. The budget changes when work runs, never what it computes: a library's record does
not depend on the number of slots.

Slots nothing waits for can be lent to running calls (``Gate.submit``'s ``most``, switched on
with ``Gate.lend``): a library's worker reads how many it holds (``lent``) and runs that many
helper processes. The accounting stays here: a lent slot is a held slot until its call ends.

A call's slots are free when nothing it started still runs: its executor has closed and, if
the executor can tell (``left``), what its worker left behind is gone. Until then they stay
charged to the budget (``Budget.quarantined``), though the call's outcome is published.
"""

from __future__ import annotations

import collections
import contextlib
import functools
import os
import struct
import tempfile
import threading
from concurrent.futures import CancelledError, Future, InvalidStateError, wait

try:
    import fcntl
    import resource
except ImportError:  # not POSIX: no build-check turns and no descriptor limit
    fcntl = resource = None

# Operator settings, read at detection: the most CPUs to use, and the memory of one worker.
LIMIT_VARIABLE = "KINTSUGI_CPU_BUDGET"
WORKER_MEMORY_VARIABLE = "KINTSUGI_WORKER_MEMORY_MB"
# Memory one library's worker process is budgeted, in MB.
WORKER_MEMORY_MB = 512
# CPUs one TensileLite build check occupies: it starts a thread per supported ISA.
BUILD_CHECK_CPUS = 24
# Descriptors the parent holds per live worker process (its executor's pipes), and those it
# keeps for everything else.
WORKER_FILES = 8
RESERVED_FILES = 128
# Threads a worker gives each math library and the solver: a slot is one CPU.
THREADS = 1
# How often a wait for a slot looks at its cancellation flag, in seconds.
WAIT_POLL_S = 0.5
THREAD_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
)

_WORKER = {"build_checks": None, "lent": None}


def _positive(value, name):
    """``value`` as a positive integer, None if unset; ValueError names ``name`` otherwise."""
    if value is None or value == "":
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = 0
    if number < 1 or isinstance(value, (bool, float)):
        raise ValueError(f"{name} must be a positive integer, not {value!r}")
    return number


def cap(limit):
    """``limit`` as the most slots something may hold: None for no cap (None or 0), else a
    positive integer. ValueError for anything else, a number in text included."""
    if limit is None or (type(limit) is int and limit == 0):
        return None
    if type(limit) is not int or limit < 0:
        raise ValueError(f"the worker limit must be a positive integer, not {limit!r}")
    return limit


def _available():
    """CPUs this process may use: TensileLite's count (affinity mask, cgroup quota, pod request)
    or, without the generator, the affinity mask."""
    try:
        from tensilelite.Common.Parallel import availableCPUCount
    except ImportError:
        if hasattr(os, "sched_getaffinity"):
            return max(1, len(os.sched_getaffinity(0)))
        return os.cpu_count() or 1
    return availableCPUCount()


def _slurm(environ, *names):
    """The first of Slurm's variables ``names`` that holds a positive integer, inside a job."""
    if not environ.get("SLURM_JOB_ID"):
        return None
    for name in names:
        value = environ.get(name, "")
        if value.isdigit() and int(value) > 0:
            return int(value)
    return None


def _cgroup_memory_mb():
    """The memory limit of this process's cgroup in MB, as TensileLite reads it; None without
    a limit or without the generator."""
    try:
        # TensileLite's reader has no public name, and giving it one would change the
        # generator's sources, which the recorded evidence of the space tests is bound to.
        from tensilelite.Common.Parallel import _cgroupMemoryLimit
    except ImportError:
        return None
    limit = _cgroupMemoryLimit()
    return None if limit is None else limit // 2**20


def _memory_mb(environ):
    """Memory this process may use, in MB: the smallest of the machine's, its cgroup's limit
    and what Slurm allocated."""
    found = []
    try:
        found.append(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 2**20)
    except (AttributeError, OSError, ValueError):
        pass
    found.append(_cgroup_memory_mb())
    per_node = _slurm(environ, "SLURM_MEM_PER_NODE")
    per_cpu = _slurm(environ, "SLURM_MEM_PER_CPU")
    cpus = _slurm(environ, "SLURM_CPUS_PER_TASK", "SLURM_CPUS_ON_NODE")
    found.append(per_node or (per_cpu * cpus if per_cpu and cpus else None))
    found = [value for value in found if value is not None]
    return min(found) if found else None


def _files():
    """Worker processes the parent can hold open descriptors for, None without a limit."""
    if resource is None:
        return None
    soft = resource.getrlimit(resource.RLIMIT_NOFILE)[0]
    if soft == resource.RLIM_INFINITY:
        return None
    return max(1, (soft - RESERVED_FILES) // WORKER_FILES)


def raise_file_limit():
    """Raise this process's soft limit on open descriptors to what a worker on every CPU
    needs (``_files``), its hard limit at most: under the usual soft limit of 1024 the
    descriptors cap the budget at 112 slots. For an entry point to call once at start, before
    the budget is detected; its workers and tools inherit the limit."""
    if resource is None:
        return
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    wanted = RESERVED_FILES + WORKER_FILES * _available()
    if hard != resource.RLIM_INFINITY:
        wanted = min(wanted, hard)
    if soft == resource.RLIM_INFINITY or soft >= wanted:
        return
    try:
        resource.setrlimit(resource.RLIMIT_NOFILE, (wanted, hard))
    except (OSError, ValueError):  # not allowed here: the descriptors keep capping the budget
        pass


def settings(limit=None, *, environ=None):
    """The operator's settings, checked: ``(CPU limit, MB of memory per worker)``.

    The limit is the smaller of ``limit`` and ``LIMIT_VARIABLE``, None if neither is set; the
    memory is ``WORKER_MEMORY_VARIABLE``, else ``WORKER_MEMORY_MB``. ValueError names a
    setting that is not a positive integer.
    """
    environ = os.environ if environ is None else environ
    # The caller's limit is a number (``cap``); the environment's is text.
    stated = [
        value
        for value in (cap(limit), _positive(environ.get(LIMIT_VARIABLE), LIMIT_VARIABLE))
        if value
    ]
    worker_mb = _positive(environ.get(WORKER_MEMORY_VARIABLE), WORKER_MEMORY_VARIABLE)
    return (min(stated) if stated else None), worker_mb or WORKER_MEMORY_MB


def detect(limit=None, *, environ=None):
    """The CPU budget of this process and what bounds it.

    ``cpus`` is the smallest of: the CPUs the process may use; the CPUs Slurm allocated to its
    task, else to the job on this node; the operator's limit; the workers that fit in memory
    (see ``settings`` for both); and the workers the descriptor limit allows. ``bound_by``
    names the first of those that sets it.
    """
    environ = os.environ if environ is None else environ
    operator, worker_mb = settings(limit, environ=environ)
    memory = _memory_mb(environ)
    limits = {
        "available": _available(),
        "slurm": _slurm(environ, "SLURM_CPUS_PER_TASK", "SLURM_CPUS_ON_NODE"),
        "operator": operator,
        "memory": None if memory is None else max(1, memory // worker_mb),
        "files": _files(),
    }
    bound_by = min((name for name in limits if limits[name] is not None), key=limits.get)
    return {
        "cpus": max(1, limits[bound_by]),
        "bound_by": bound_by,
        "limits": limits,
        "worker_memory_mb": worker_mb,
        "threads_per_worker": THREADS,
    }


def cpus(limit=None):
    """The number of CPU slots ``detect`` finds."""
    return detect(limit)["cpus"]


def shares(cpus, count):
    """Slots for each of ``count`` tasks, the task's own process included.

    With at least as many tasks as slots every task gets one. Otherwise the slots are split
    evenly and the first tasks get the remainder, so pass the tasks longest first.
    """
    if count < 1 or count >= cpus:
        return [1] * max(0, count)
    base, extra = divmod(cpus, count)
    return [base + (index < extra) for index in range(count)]


def longest_first(tasks, cost):
    """``tasks`` by descending ``cost(task)``; equal costs keep their order."""
    return sorted(tasks, key=cost, reverse=True)


def limit_threads():
    """Give the math libraries of this process, and of every process it starts, ``THREADS``
    threads each. Call it before they are imported: the server and the driver CLI do at
    start, a worker in its initializer."""
    for name in THREAD_VARIABLES:
        os.environ[name] = str(THREADS)


class _BuildChecks:
    """The build-check slots of a budget: byte ranges of one unnamed file.

    A worker locks a byte for the length of its check. The kernel makes the others wait and
    frees the byte when its holder exits, however it exits. The file has no name, so no guard
    rule can deny it; a worker inherits the descriptor when it is spawned.
    """

    def __init__(self, slots, inherited=None):
        self.slots = slots
        if inherited is not None:
            self._file = os.fdopen(inherited.detach(), "r+b", buffering=0)
        elif hasattr(os, "memfd_create"):
            self._file = os.fdopen(os.memfd_create("kintsugi-build-checks"), "r+b", buffering=0)
        else:
            self._file = tempfile.TemporaryFile(buffering=0)

    def __reduce__(self):
        from multiprocessing import reduction

        return _BuildChecks, (self.slots, reduction.DupFd(self._file.fileno()))

    @contextlib.contextmanager
    def slot(self):
        """Hold a slot: the first free one, else wait for one."""
        descriptor, held = self._file.fileno(), None
        for index in range(self.slots):
            try:
                fcntl.lockf(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB, 1, index)
            except OSError:
                continue
            held = index
            break
        if held is None:
            held = os.getpid() % self.slots
            fcntl.lockf(descriptor, fcntl.LOCK_EX, 1, held)
        try:
            yield
        finally:
            fcntl.lockf(descriptor, fcntl.LOCK_UN, 1, held)


class _Lent:
    """The slots a budget lends its running calls, one integer per call, in an unnamed file
    their worker processes inherit (no guard rule can deny it). The budget's process writes
    a cell, the call's worker reads it."""

    CELL = struct.calcsize("i")

    def __init__(self, inherited=None):
        if inherited is not None:
            self._file = os.fdopen(inherited.detach(), "r+b", buffering=0)
        elif hasattr(os, "memfd_create"):
            self._file = os.fdopen(os.memfd_create("kintsugi-lent-slots"), "r+b", buffering=0)
        else:
            self._file = tempfile.TemporaryFile(buffering=0)

    def __reduce__(self):
        from multiprocessing import reduction

        return _Lent, (reduction.DupFd(self._file.fileno()),)

    def write(self, cell, slots):
        """Set ``cell``; OSError if it was not written whole."""
        data = struct.pack("i", slots)
        if os.pwrite(self._file.fileno(), data, cell * self.CELL) != len(data):
            raise OSError("the cell of a call's lent slots was not written whole")

    def read(self, cell):
        data = os.pread(self._file.fileno(), self.CELL, cell * self.CELL)
        return struct.unpack("i", data)[0] if len(data) == self.CELL else 0  # never written


def cells():
    """Integers in an unnamed file for worker processes to write and their parent to read
    (``write(cell, value)``, ``read(cell)``: 0 for one never written); None if it cannot be
    made here."""
    if fcntl is None:
        return None
    try:
        return _Lent()
    except (OSError, ValueError):
        return None


def start_worker(build_checks=None, lent=None):
    """Initializer of a budget's worker process (``Budget.pool_options``)."""
    limit_threads()
    _WORKER["build_checks"] = build_checks
    _WORKER["lent"] = lent


def lent():
    """The slots the budget lends this worker's call now, on top of those it started with:
    the processes it may run beside its own. 0 in a process no budget started, for a call
    that takes none (``Gate.submit``) and once the budget is gone."""
    read = _WORKER["lent"]
    try:
        return max(0, read()) if read is not None else 0
    except (OSError, ValueError):
        return 0


@contextlib.contextmanager
def build_check_slot():
    """Hold one of the budget's build-check slots around a TensileLite build check, waiting
    for it as long as it takes. In a process no budget started the check runs at once."""
    slots = _WORKER["build_checks"]
    if slots is None:
        yield
        return
    with slots.slot():
        yield


class _Claim:
    """What one build or one ``Budget.slots`` block holds and waits for."""

    def __init__(self, limit=None):
        self.limit = limit
        self.held = 0
        self.served = 0  # the budget's grant count when this claim last got slots
        self.waiting = collections.deque()  # (slots, start, future, grant)
        self.spare = 0  # free slots a ``slots`` block takes with its first
        self.lending = False  # whether its running calls may be lent slots (``Gate.lend``)
        self.error = None  # why the request of a ``slots`` block failed, if it did


class _Grant:
    """The slots of one call of a gate, from the moment it holds them until it frees them."""

    def __init__(self, claim, slots, most):
        self.claim, self.slots, self.most = claim, slots, most
        self.lent = 0  # slots lent on top of ``slots``
        self.cell = None  # where its worker reads ``lent``, while it may be lent any
        self.held = False


class Budget:
    """The CPU slots of one process, shared by everything it runs at once.

    ``limit`` is the operator's (``settings``, which raises ValueError here for a bad one);
    the CPUs and the memory are detected at the first use. A free slot goes to the waiting
    build that holds the fewest; among equals, to the one served least recently.
    """

    def __init__(self, limit=None):
        settings(limit)
        self._limit = limit
        self._lock = threading.Lock()
        self._record = None
        self._build_checks = None
        self._used = 0
        self._grants = 0
        self._claims = []  # claims with a waiting request
        self._changed = threading.Condition(self._lock)
        self._starter = None  # the thread that starts requests, while any waits
        self._lent = None  # what the running calls are lent, for their workers to read
        self._cells = []  # free cells of ``_lent``
        self._borrowers = []  # grants that may be lent slots, in the order they started
        self._quarantined = 0  # slots of ended calls not known to have left nothing running
        self._lost = 0  # those of them that nothing will confirm
        self._kept = None  # the thread kept for what finds none of its own (``_aside``)
        self._asides = collections.deque()  # what waits for it

    @property
    def record(self):
        """``detect``'s result and ``build_checks``, the build checks that may run at once."""
        with self._lock:
            if self._record is None:
                found = detect(self._limit)
                found["build_checks"] = max(1, found["cpus"] // BUILD_CHECK_CPUS)
                self._record = found
            return {**self._record, "limits": dict(self._record["limits"])}

    @property
    def cpus(self):
        return self.record["cpus"]

    @property
    def quarantined(self):
        """Slots still charged for calls that have ended: what they started may still run,
        or nothing could confirm that it ended (``_quarantine``)."""
        with self._lock:
            return self._quarantined

    def workers(self, count, limit=None):
        """The most of ``count`` one-slot tasks that run at once, ``limit`` at most."""
        return max(1, min(count, self.cpus, limit or count))

    def pool_options(self, lent=None):
        """``ProcessPoolExecutor`` arguments for every pool of this budget's workers: each
        worker limits its threads and takes the budget's build-check slots. ``lent``: what a
        gate hands the executor of a call it may lend slots, for the worker's ``lent``."""
        allowed = self.record["build_checks"]
        with self._lock:
            if self._build_checks is None and fcntl is not None:
                self._build_checks = _BuildChecks(allowed)
            extra = () if lent is None else (lent,)
            return {"initializer": start_worker, "initargs": (self._build_checks, *extra)}

    def gate(self, pool, limit=None):
        """Calls behind this budget (``Gate``); ``limit`` is the most slots they may hold
        (``cap``: None or 0 for no limit of its own)."""
        return Gate(self, pool, cap(limit))

    @contextlib.contextmanager
    def slots(self, wanted=None, cancelled=None):
        """Hold slots for code that takes a plain worker count; yields how many.

        Waits for one slot, then takes the free ones up to ``wanted`` (every slot by default)
        unless another build is waiting. ``cancelled``: a callable read twice a second while
        waiting; once true, ``jobs.Cancelled`` is raised and nothing is held.
        """
        from ..jobs import Cancelled

        claim, granted = _Claim(), threading.Event()
        # Taken with the first slot, before any is lent.
        claim.spare = (cap(wanted) or self.cpus) - 1
        try:
            if cancelled is not None and cancelled():
                raise Cancelled("the job was cancelled")
            self._request(claim, 1, granted.set)
            while not granted.wait(None if cancelled is None else WAIT_POLL_S):
                if cancelled():
                    raise Cancelled("the job was cancelled")
            if cancelled is not None and cancelled():  # cancelled as the slot came free
                raise Cancelled("the job was cancelled")
            if claim.error is not None:  # the request can never start
                raise claim.error
            yield claim.held
        finally:
            try:
                self._withdraw(claim)
            finally:
                self._release(claim, claim.held)

    def _fit(self, claim, slots):
        """``slots`` cut to what the budget, and the claim's limit, can ever grant."""
        return max(1, min(slots, self.cpus, claim.limit or slots))

    def _request(self, claim, slots, start, future=None, grant=None):
        """Call ``start()`` once ``slots`` slots are held for ``claim``; ``grant`` is the
        record of a gate's call, which frees them with ``_free``. RuntimeError, and no
        request, if a thread it needs cannot start or the lost slots (``_lose``) leave no
        room for it."""
        slots = self._fit(claim, slots)
        with self._lock:  # made whole or not at all: no thread sees a request that is refused
            if slots > self._record["cpus"] - self._lost:
                raise self._unconfirmed()
            claim.waiting.append((slots, start, future, grant))
            if claim not in self._claims:
                self._claims.append(claim)
            try:
                self._threads()
            except RuntimeError:
                claim.waiting.pop()
                if not claim.waiting:
                    self._claims.remove(claim)
                raise
            finally:
                self._changed.notify_all()

    def _release(self, claim, slots):
        with self._lock:
            claim.held -= slots
            self._used -= slots
            self._lend()
        self._grant()

    def _drop(self, grant, quarantined=False):
        """Under the lock: take every slot of ``grant``, its own and the lent ones, off its
        claim, once; return how many. They are free, or with ``quarantined`` stay charged to
        the budget."""
        if not grant.held:
            return 0
        grant.held = False
        slots, grant.lent = grant.slots + grant.lent, 0
        grant.claim.held -= slots  # the accounting first: nothing below can undo it
        if quarantined:
            self._quarantined += slots
        else:
            self._used -= slots
        cell, grant.cell = grant.cell, None
        if cell is not None:
            with contextlib.suppress(ValueError):
                self._borrowers.remove(grant)
            try:
                self._lent.write(cell, 0)
                self._cells.append(cell)
            except (OSError, ValueError):
                pass  # a cell that cannot be cleared is not given to another call
        return slots

    def _free(self, grant):
        """Free every slot ``grant`` holds; once, whoever asks, and not if they are
        quarantined."""
        with self._lock:
            self._drop(grant)
            self._lend()
        self._grant()

    def _quarantine(self, grant, gone=None):
        """Keep the slots of ``grant`` charged though its call has ended: something it
        started may still run on them. They leave its claim, so its gate does not wait for
        them, and are free once ``gone()`` has returned. Without ``gone``, or if it fails or
        no thread can wait for it, nothing confirms the end: the slots are lost (``_lose``).
        """
        with self._lock:
            slots = self._drop(grant, quarantined=True)
        if not slots:
            return

        def watch():
            try:
                gone()
            except BaseException:
                self._lose(slots)
                return
            with self._lock:
                self._quarantined -= slots
                self._used -= slots
                self._lend()
            self._grant()

        watcher = None
        if gone is not None:
            watcher = threading.Thread(target=watch, name="kintsugi-budget-quarantine", daemon=True)
            try:
                watcher.start()
            except RuntimeError:
                watcher = None
        if watcher is None:
            self._lose(slots)
        self._grant()

    def _lose(self, slots):
        """Count ``slots`` quarantined slots as never coming back, and fail the waiting
        requests they leave no room for: those would wait for ever."""
        with self._lock:
            self._lost += slots
            room, stranded = self._record["cpus"] - self._lost, []
            for claim in list(self._claims):
                for request in [found for found in claim.waiting if found[0] > room]:
                    claim.waiting.remove(request)
                    stranded.append((claim, *request))
                if not claim.waiting:
                    self._claims.remove(claim)
            error = self._unconfirmed()
        if stranded:
            self._aside(self._fail, stranded, error)
        self._grant()

    def _unconfirmed(self):
        return RuntimeError(
            f"{self._lost} CPU slots stay held for calls whose end could not be confirmed"
        )

    def _fail(self, requests, error):
        """Fail ``requests``, ``(claim, slots, start, future, grant)`` that hold nothing: a
        gate's through its future, a ``slots`` block's in its own thread."""
        for claim, _, start, future, _ in requests:
            if future is not None:
                _settle(future, error)
            else:
                claim.error = error
                start()

    def _undo(self, claim, slots, future, grant, error):
        """Give back what a request that failed to start was charged, then fail it."""
        if grant is not None:
            self._free(grant)
        else:
            self._release(claim, slots)
        if future is not None:
            _settle(future, error)

    def _aside(self, function, *arguments):
        """Run ``function(*arguments)`` on a thread of its own or, with none to be had, on
        the one the budget keeps (``_run_asides``): never on the calling thread. What a
        future's callbacks do must not hold up the thread that starts requests, or an
        executor's: a callback that asks the budget for slots would wait for that very
        thread. For use while something is held or the starter runs: the kept thread lives
        that long."""
        thread = threading.Thread(
            target=function, args=arguments, name="kintsugi-budget-outcome", daemon=True
        )
        try:
            thread.start()
        except RuntimeError:
            with self._lock:
                self._asides.append(functools.partial(function, *arguments))
                self._changed.notify_all()

    def _run_asides(self):
        """The kept thread: run what ``_aside`` found no thread for, until nothing is held,
        nothing waits and no request is being started."""
        while True:
            with self._lock:
                while not self._asides:
                    if not self._claims and not self._used and self._starter is None:
                        self._kept = None
                        return
                    self._changed.wait()
                run = self._asides.popleft()
            try:
                run()
            except BaseException:  # the others still need this thread
                pass

    def _withdraw(self, claim):
        """Drop the requests of ``claim`` that have not started; return their futures."""
        with self._lock:
            dropped = [request[2] for request in claim.waiting if request[2] is not None]
            claim.waiting.clear()
            if claim in self._claims:
                self._claims.remove(claim)
            self._lend()
        self._grant()
        return dropped

    def _lending(self, claim, on):
        with self._lock:
            claim.lending = bool(on)
            self._lend()

    def _lend(self):
        """Under the lock: lend each free slot to the running call that holds the fewest
        (the earliest started of equals), up to its ``most`` and its gate's limit.

        Only calls of a gate that lends and has nothing waiting are lent any, and no slot is
        lent while a request could take it: queued work comes first. A slot is charged before
        the call's worker is told of it. A lent slot comes back when its call ends, so a
        request that arrives later waits for a call to end.
        """
        if not self._borrowers or self._ready():
            return
        while self._used < self._record["cpus"]:
            open_ = [
                grant
                for grant in self._borrowers
                if grant.claim.lending
                and not grant.claim.waiting
                and grant.lent < grant.most
                and (grant.claim.limit is None or grant.claim.held < grant.claim.limit)
            ]
            if not open_:
                return
            grant = min(open_, key=lambda found: found.slots + found.lent)
            grant.lent += 1
            grant.claim.held += 1
            self._used += 1
            try:
                self._lent.write(grant.cell, grant.lent)
            except (OSError, ValueError):
                # The worker may or may not see the slot: it stays charged to the call until
                # it ends, and the call is lent no more.
                grant.most = grant.lent

    def _idle(self, claim):
        """Wait until ``claim`` holds no slot."""
        with self._lock:
            self._changed.wait_for(lambda: claim.held == 0)

    def _ready(self):
        """Under the lock: the waiting claims whose own limit allows their next request."""
        return [
            claim
            for claim in self._claims
            if claim.limit is None or claim.held + claim.waiting[0][0] <= claim.limit
        ]

    def _next(self):
        """Under the lock: take the slots of the next request and return it, ``(claim, slots,
        start, future, grant)``.

        While the first request in line does not fit, nothing behind it starts.
        """
        ready = self._ready()
        if not ready:
            return None
        claim = min(ready, key=lambda found: (found.held, found.served))
        slots, start, future, grant = claim.waiting[0]
        if self._used + slots > self._record["cpus"]:
            return None
        if grant is not None and grant.most and fcntl is not None:
            self._borrow(grant)  # before anything is charged
        claim.waiting.popleft()
        if not claim.waiting:
            self._claims.remove(claim)
        self._grants += 1
        claim.served = self._grants
        claim.held += slots
        self._used += slots
        if claim.spare and not self._ready():
            spare = max(0, min(claim.spare, self._record["cpus"] - self._used))
            claim.held += spare
            self._used += spare
        if grant is not None:
            grant.held = True
            if grant.cell is not None:
                self._borrowers.append(grant)
        return claim, slots, start, future, grant

    def _borrow(self, grant):
        """Under the lock: give ``grant`` a cell, set to 0, that its worker reads what it is
        lent from. Without one (no descriptor left, a write that fails) it is lent nothing."""
        try:
            if self._lent is None:
                self._lent = _Lent()
                self._cells = list(range(self._record["cpus"]))[::-1]  # a live call holds a slot
            if self._cells:
                self._lent.write(self._cells[-1], 0)
                grant.cell = self._cells.pop()
        except (OSError, ValueError):
            grant.cell = None

    def _threads(self):
        """Under the lock: start the two threads waiting requests need, unless they run: the
        starter, and the one kept for what finds none of its own (``_aside``). RuntimeError
        if one cannot start."""
        if self._kept is None:
            self._kept = self._thread(self._run_asides, "kintsugi-budget-aside")
        if self._starter is None:
            self._starter = self._thread(self._start_requests, "kintsugi-budget")

    def _grant(self):
        """Have the starter thread, and whoever waits for a claim, look again. It never
        raises: giving slots back must not fail for want of a thread."""
        with self._lock:
            if self._claims:
                with contextlib.suppress(RuntimeError):  # the next request tries again
                    self._threads()
            self._changed.notify_all()

    @staticmethod
    def _thread(target, name):
        thread = threading.Thread(target=target, name=name, daemon=True)
        thread.start()
        return thread

    def _start_requests(self):
        """Start each request when it fits, until none waits.

        Requests start on this thread only. A pool runs a future's callbacks under its own
        lock when a worker dies, so a callback that submitted to a pool could wait forever.
        A request that fails to start fails alone. If the line of requests itself cannot be
        read, every waiting request fails with that error, and the next one made gets a
        starter of its own.
        """
        try:
            while True:
                with self._lock:
                    try:
                        request = self._next()
                        while request is None:
                            self._lend()  # nothing can start: the free slots are spare
                            if not self._claims:
                                self._starter = None
                                self._changed.notify_all()
                                return
                            self._changed.wait()
                            request = self._next()
                    except BaseException as error:  # nothing is charged for what waits
                        failed = [
                            (claim, *found) for claim in self._claims for found in claim.waiting
                        ]
                        for claim in self._claims:
                            claim.waiting.clear()
                        self._claims.clear()
                        self._asides.append(functools.partial(self._fail, failed, error))
                        self._starter = None
                        self._changed.notify_all()
                        return
                claim, slots, start, future, grant = request
                try:
                    start()
                except BaseException as error:  # this request fails; the others still start
                    self._aside(self._undo, claim, slots, future, grant, error)
        finally:
            with self._lock:  # however this thread ends, the next request gets a starter
                if self._starter is threading.current_thread():
                    self._starter = None
                self._changed.notify_all()


def _settle(future, error):
    """Fail ``future`` with ``error`` unless it has an outcome."""
    with contextlib.suppress(InvalidStateError):
        future.set_exception(error)


def _publish(future, done):
    """Give ``future`` the outcome of ``done``."""
    try:
        error = done.exception()
    except CancelledError as cancelled:
        error = cancelled
    with contextlib.suppress(InvalidStateError):  # failed already: no thread to close it on
        if error is None:
            future.set_result(done.result())
        else:
            future.set_exception(error)


class Gate:
    """Calls that start when the budget has slots for them.

    ``pool`` is an executor, or a function that makes one. With a function every call gets
    an executor, and so a worker process, of its own, closed before the call's slots are
    free: live workers never outnumber the slots, each returns its memory when its call
    ends, and one that dies fails its own call only.

    ``submit`` takes the place of an executor's: it returns a future at once, starts the call
    when its slots are free and frees them when the call has ended. Leaving the block cancels
    the calls that have not started and, if the gate makes the executors, waits for the
    running ones.

    A call submitted with ``most`` may be lent free slots while it runs, once ``lend`` has
    said so; they are freed with its own, after its executor has closed.

    An executor the gate makes may have a method ``left()``, called once it has closed: None
    if nothing the call started still runs, else a function that returns when nothing does.
    The call's slots stay charged to the budget until then (``Budget.quarantined``); its
    outcome is published and the gate does not wait for them. If an executor fails to close,
    nothing confirms that its worker has ended: the call fails with that error, and its
    slots are not given out again.
    """

    def __init__(self, budget, pool, limit=None):
        self._budget = budget
        self._pool = pool
        self._own = callable(pool)
        self._claim = _Claim(limit)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for future in self._budget._withdraw(self._claim):
            future.cancel()
            future.set_running_or_notify_cancel()  # tells wait() and as_completed()
        if self._own:
            self._budget._idle(self._claim)
        return False

    def lend(self, on=True):
        """Let the budget lend the running calls of this gate the slots nothing waits for
        (``submit``'s ``most``), or with ``on`` false stop it lending them more. Turn it on
        when everything is submitted: a lent slot is not taken back before its call ends, so
        a call submitted later waits for one to end."""
        self._budget._lending(self._claim, on)

    def submit(self, function, *args, slots=1, most=0):
        """Run ``function(*args)`` while holding ``slots`` slots.

        ``most``: the most slots the budget may lend the call on top while it runs (``lend``).
        The gate must make the executors: that of such a call is made by ``pool(lent)``, and
        its worker, started with ``Budget.pool_options(lent)``, reads what the call is lent
        with ``lent()``. ``lent`` is None for a call that cannot be told what it is lent: it
        is lent nothing.
        """
        budget, claim, future = self._budget, self._claim, Future()
        if type(slots) is not int or slots < 1:
            raise ValueError("slots must be a positive integer")
        if type(most) is not int or most < 0:
            raise ValueError("most must be a non-negative integer")
        if most and not self._own:
            raise ValueError("only a gate that makes an executor for each call lends it slots")
        slots = budget._fit(claim, slots)
        grant = _Grant(claim, slots, most)

        def end(pool, inner, error=None):
            """The one end of a call that started: close its executor (behind a shared one,
            wait out a call nothing watches), settle its slots, then publish its outcome, so
            that whoever waits for the future may ask the budget for the slots at once.
            ``error``: why the call did not start."""
            left = None
            try:
                if not self._own:
                    if error is not None and inner is not None and not inner.cancel():
                        wait([inner])  # submitted all the same: it has ended after this
                elif pool is not None:
                    pool.__exit__(None, None, None)  # the worker has exited after this
                    left = getattr(pool, "left", None)
                    left = left() if left is not None else None
            except BaseException as failure:  # nothing confirms that it has ended
                error = error or failure
                budget._quarantine(grant)
            if left is not None:
                budget._quarantine(grant, left)
            budget._free(grant)  # unless they are quarantined
            if error is not None:
                _settle(future, error)
            else:
                _publish(future, inner)

        def start():
            if not future.set_running_or_notify_cancel():
                budget._free(grant)
                return
            pool = inner = None
            try:
                if not self._own:
                    pool = self._pool
                elif not grant.most:
                    pool = self._pool().__enter__()
                else:  # None without a cell: the call is lent nothing
                    lent = None
                    if grant.cell is not None:
                        lent = functools.partial(budget._lent.read, grant.cell)
                    pool = self._pool(lent).__enter__()
                inner = pool.submit(function, *args)
                # Never ended on the executor's thread, which cannot close it, or published
                # there: a callback may wait for slots.
                inner.add_done_callback(lambda done: budget._aside(end, pool, done))
            except BaseException as error:  # a broken or closed pool: the caller reads it
                budget._aside(end, pool, inner, error)

        budget._request(claim, slots, start, future, grant)
        return future
