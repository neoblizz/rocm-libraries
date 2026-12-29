# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Helper processes of one zero-shot library: they compute beside the library's own process.

The library's process (the *owner*) installs a function by name and maps it over arguments;
results come back by the position of their argument. The function must depend on its argument
alone, and the owner keeps every counter, tie-break and random draw.

A helper is a spawned process under ``guard.LibraryFree`` with the owner's rules and an audit
file of its own. The owner must ``close`` the pool (or use it as a context manager) and check
its report: which helpers ran, their exit codes, their audits and any failure.
"""

from __future__ import annotations

import collections
import contextlib
import json
import multiprocessing
import os
import pickle
import signal
import threading
import time
from multiprocessing import connection as mp_connection
from pathlib import Path

from ..jobs import Cancelled
from . import budget as budget_module
from . import guard as guard_module
from . import names

POLL_SECONDS = 0.5  # how often a waiting owner looks at its cancellation flag
STOP_SECONDS = 60.0  # a helper finishes the calls it holds, then stops; killed after this long
# A call larger than this goes only to an idle helper: sent ahead to a busy one it could fill the
# pipe while that helper waits to send a result as large, and neither would move again.
AHEAD_BYTES = 32 * 1024
_PROTOCOL = pickle.HIGHEST_PROTOCOL
_NONE = object()  # in a map's results: not computed yet


class HelperError(RuntimeError):
    """A helper died or failed, so the work it was given has no result."""


def _end_with_owner():
    """Watch this helper's owner: when that process is gone, the helper ends within
    ``POLL_SECONDS``, whatever it is computing. It was started as the owner's child and is
    another process's once the owner has died. One that is an orphan already ends here."""
    owner = multiprocessing.parent_process()
    if owner is None or not hasattr(os, "getppid"):
        return

    def watch():
        while os.getppid() == owner.pid:
            time.sleep(POLL_SECONDS)
        os._exit(1)

    if os.getppid() != owner.pid:
        os._exit(1)
    threading.Thread(target=watch, name="kintsugi-owner", daemon=True).start()


def _serve(channel, rules, audit_path):
    """A helper's life: install functions, answer calls in the order received, stop when told
    or when the owner's end of ``channel`` closes."""
    _end_with_owner()
    budget_module.limit_threads()  # a helper is one CPU: before any math library is loaded
    os.environ.setdefault("HIP_VISIBLE_DEVICES", "-1")
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # the owner decides when a helper stops
    guard = None
    if rules is not None:
        guard = guard_module.LibraryFree.recorded(*rules)
        guard.log_path = Path(audit_path)
    functions = {}
    with guard or contextlib.nullcontext():
        while True:
            try:
                message = channel.recv()
            except (EOFError, OSError):
                break
            if message[0] == "stop":
                break
            if message[0] == "install":
                _, name, factory, arguments = message
                try:
                    functions[name] = factory(*arguments)
                except (Exception, SystemExit) as error:  # noqa: BLE001 - reported on first use
                    functions[name] = _Failed(f"{type(error).__name__}: {error}"[:2000])
                continue
            _, ticket, name, argument = message
            try:
                reply = pickle.dumps((ticket, True, functions[name](argument)), _PROTOCOL)
            except (Exception, SystemExit) as error:  # noqa: BLE001 - the owner fails the request
                reply = pickle.dumps((ticket, False, f"{type(error).__name__}: {error}"[:2000]))
            try:
                channel.send_bytes(reply)
            except (OSError, ValueError):
                break
    audit = None
    if guard is not None:
        audit = {
            "file": str(audit_path),
            "violations": len(guard.violations),
            "distinct_paths": len(guard.accessed),
            "clean": not guard.violations,
            "sha256": guard.log_sha256,  # of the audit file, for the freeze
        }
    with contextlib.suppress(OSError, ValueError):
        channel.send(("audit", audit))


class _Failed:
    """An installed function whose set-up failed: every call reports why."""

    def __init__(self, why):
        self.why = why

    def __call__(self, _argument):
        raise RuntimeError(f"set-up failed: {self.why}")


class _CallFailed(Exception):
    """A helper answered that its function raised for the argument at ``position``."""

    def __init__(self, helper, position, why):
        super().__init__(why)
        self.helper, self.position, self.why = helper, position, why


class _Helper:
    def __init__(self, index, process, channel, audit_path):
        self.index, self.process, self.channel = index, process, channel
        self.pid = process.pid  # kept: the process object is let go once it is joined
        self.audit_path = audit_path
        self.load = 0  # calls sent and not yet answered
        self.audit = None
        self.exit = None


class HelperPool:
    """``count`` helper processes of one library.

    ``guard`` is the owner's ``guard.LibraryFree``: each helper runs under the same rules and
    writes ``<owner audit>.helper-<n>.json``. Without one the helpers are not guarded.
    ``cancelled`` is a callable that turns true when the job is cancelled; ``map`` then raises
    ``jobs.Cancelled``. Helpers start with the first ``install``. In a process with an active
    guard the pool must be given that guard: ValueError otherwise, before any helper starts.
    Leaving the pool as a context manager closes it.

    ``allowed`` makes the pool one that grows: a callable that says how many helpers may run
    now (a CPU budget's ``lent``). Such a pool starts none by itself: ``grow`` starts those
    allowed and not yet running, ``count`` at most, and none stops before ``close``. Having
    none is its normal state, so its ``map`` needs ``local``.
    """

    def __init__(self, count, *, guard=None, cancelled=None, allowed=None):
        if type(count) is not int or count < 1:
            raise ValueError("a helper pool needs at least one helper")
        self.count = count
        self._allowed = allowed
        self._rules = self._audit = None
        if guard is not None:
            self._rules = (list(guard.denied), list(guard.allowed))
            self._audit = guard.log_path
            if self._audit is None:
                raise ValueError("helpers of a guarded library need the owner's audit path")
        self._cancelled = cancelled
        self._helpers = []  # those that started
        self._wanted = 0  # helpers ``grow`` last set out to have running
        self._attempted = 0  # helpers a start was attempted for
        self._incomplete = False  # a helper did not start, or was not given what is installed
        self._installed = {}  # name -> its latest install, for the helpers that start later
        self._ticket = 0
        self._stopped = None  # why the pool takes no more work
        self._failed = None  # the helper failure that stopped it, if one did
        self._closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
        return False

    # --- owner side ------------------------------------------------------------------------

    def install(self, name, factory, *arguments):
        """Have every helper call ``factory(*arguments)`` once and keep the function it returns
        under ``name``. ``factory`` is a module-level function; a failure in it is reported by
        the first ``map`` of ``name``. A helper that starts later is given the latest
        ``install`` of each name."""
        self._usable()
        message = pickle.dumps(("install", name, factory, arguments))
        running = list(self._helpers)  # one started below has it from ``_start``
        self._installed[name] = message
        if self._allowed is None:
            self.grow()
        try:
            for helper in running:
                self._send(helper, message)
        except HelperError as error:  # some helpers have it and some do not: no more work
            self._incomplete = True
            self._failed = self._stopped = str(error)
            raise

    def available(self):
        """How many helpers ``grow`` would leave running now, without starting any: all of a
        pool of a fixed size; of one that grows, those running and those it may start."""
        if self._allowed is None:
            return self.count
        return max(len(self._helpers), min(self.count, self._allowed()))

    def grow(self):
        """Start the helpers that may run now and are not running (``available``), and return
        how many are running.

        Call it before work is divided among the helpers (blocks cut, a batch sent): ``map``
        uses the helpers that are running. HelperError if one does not start; the pool then
        takes no more work.
        """
        self._usable()
        self._wanted = self.available()
        if self._wanted > len(self._helpers):
            self._start()
        return len(self._helpers)

    def map(self, name, arguments, local=None):
        """The results of ``name`` for each of ``arguments``, in their order.

        ``local`` computes one argument in this process, as the helpers' function does; with it
        the owner works beside its helpers instead of waiting for them, and computes everything
        when none is running. HelperError if a helper died or its function raised, or if there
        is neither a helper nor ``local``; no result of a failed ``map`` is used.

        With a ``local``, a call that raises fails the ``map`` as it fails one process that
        computes the arguments in order: the owner computes what has no result yet, in order
        up to the argument that raised, and the first error it meets is the one raised. Only
        if it meets none is a helper's report the helper's own failure (``HelperError``).

        ``local.replay``, a function ``local`` may carry, takes the place of that: the caller's
        whole request as this process alone computes it, counters included, called when a call
        has raised. What it raises is what the ``map`` raises, so a failed request leaves what
        it leaves without helpers. A helper that died is its own failure: nothing is computed
        again for it.
        """
        self._usable()
        replay = getattr(local, "replay", None)
        if name not in self._installed:
            raise ValueError(f"no helper function {name!r} is installed")
        if not self._helpers and local is None:
            raise HelperError(f"no helper is running to compute {name!r}, and no local function")
        arguments = list(arguments)
        results = [_NONE] * len(arguments)
        todo = collections.deque(range(len(arguments)))
        flying = {}  # ticket -> (helper, position)
        workers = len(self._helpers) + (local is not None)
        ahead = True
        try:
            while todo or flying:
                if self._cancelled is not None and self._cancelled():
                    raise Cancelled("the job was cancelled")
                # Two calls ahead while there is plenty, so a helper never waits for the owner
                # to finish its own; one at the end, so the last calls spread over everyone.
                depth = 2 if ahead and len(todo) >= 2 * workers else 1
                for helper in self._helpers:
                    while len(todo) > (local is not None) and helper.load < depth:
                        call = ("call", self._ticket + 1, name, arguments[todo[0]])
                        data = pickle.dumps(call, _PROTOCOL)
                        if helper.load and len(data) > AHEAD_BYTES:
                            ahead = False
                            break
                        self._send(helper, data)
                        self._ticket += 1
                        flying[self._ticket] = (helper, todo.popleft())
                        helper.load += 1
                if todo and local is not None:
                    position = todo.pop()
                    try:
                        results[position] = local(arguments[position])
                    except Cancelled:
                        raise
                    except (Exception, SystemExit) as error:  # what a helper reports too
                        self._stopped = f"{type(error).__name__}: {error}"
                        # An earlier one, or the request's own failure as one process has it.
                        self._again(replay, local, arguments, results, position)
                        raise
                    self._collect(flying, results, 0)
                else:
                    self._collect(flying, results, POLL_SECONDS)
        except _CallFailed as failure:
            reported = f"{self._name(failure.helper)} failed: {failure.why}"
            self._failed = self._stopped = reported
            if local is not None:
                # The owner's own error, if it has one: a library's record must not depend
                # on which process was given which argument. Else the failure is the helper's.
                self._again(replay, local, arguments, results, failure.position + 1)
            raise HelperError(reported) from None
        except HelperError as error:
            self._failed = self._stopped = str(error)
            raise
        except BaseException as error:
            self._stopped = f"{type(error).__name__}: {error}"
            raise
        return results

    @staticmethod
    def _again(replay, local, arguments, results, end):
        """After a call that raised: ``replay()`` if the caller has one, else compute in the
        owner, in order, the arguments before ``end`` that have no result. The first error
        is the one a single process would have raised."""
        if replay is not None:
            replay()
            return
        for position in range(end):
            if results[position] is _NONE:
                local(arguments[position])

    def close(self):
        """Stop every helper, wait for it and return ``report()``. Safe to call twice."""
        if not self._closed:
            self._closed = True
            self._stopped = self._stopped or "closed"
            for helper in self._helpers:
                with contextlib.suppress(OSError, ValueError):
                    helper.channel.send(("stop",))
            deadline = time.monotonic() + STOP_SECONDS
            for helper in self._helpers:
                self._finish(helper, deadline)
        return self.report()

    def report(self):
        """``{"expected", "helpers", "failed", "clean"}`` after ``close``.

        ``expected`` is the number of helpers that had to start: all of a pool of a fixed
        size once something is installed or a start was tried (0 before), and of a pool that
        grows those it set out to start (what it may run and never tried to is not among
        them). ``helpers`` lists each one that started with its pid, exit code and audit
        summary. ``failed`` is the ``HelperError`` that stopped the pool, if one did.
        ``clean`` needs every expected helper to have started, been given what was installed,
        exited with 0 and, under a guard, left an audit file without violations; a helper
        whose function raised can still be clean."""
        rows = [
            {"helper": h.index, "pid": h.pid, "exit": h.exit, "audit": h.audit}
            for h in self._helpers
        ]
        if self._allowed is not None:
            expected = self._attempted
        else:
            expected = self.count if self._installed or self._attempted else 0
        clean = (
            not self._incomplete
            and len(rows) == expected
            and all(
                row["exit"] == 0 and (self._rules is None or _clean(row["audit"])) for row in rows
            )
        )
        return {"expected": expected, "helpers": rows, "failed": self._failed, "clean": clean}

    # --- internals -------------------------------------------------------------------------

    def _usable(self):
        if self._stopped is not None:
            raise HelperError(f"the helper pool takes no more work ({self._stopped})")

    def _start(self):
        """Start helpers until ``_wanted`` are running; each is given what is installed."""
        active = guard_module.active()
        if active is not None and (
            self._rules != (list(active.denied), list(active.allowed))
            or self._audit != active.log_path
        ):
            raise ValueError(
                "this process runs under a file-read guard: its helpers need the same "
                "guard (HelperPool(count, guard=...)) so that their file access is audited"
            )
        context = multiprocessing.get_context("spawn")
        first = len(self._helpers)
        for index in range(first + 1, self._wanted + 1):
            self._attempted = index
            audit = None
            if self._audit is not None:
                audit = audit_path(self._audit, index)
            ours = theirs = None
            try:
                ours, theirs = context.Pipe()
                process = context.Process(
                    target=_serve, args=(theirs, self._rules, audit), daemon=True
                )
                process.start()
            except Exception as error:  # noqa: BLE001 - no helper: the library fails, audited
                if ours is not None:
                    ours.close()
                self._incomplete = True
                self._failed = self._stopped = f"helper {index} did not start: {error}"
                raise HelperError(self._failed) from None
            finally:
                if theirs is not None:
                    theirs.close()  # the helper holds the only other end: its death is EOF
            self._helpers.append(_Helper(index, process, ours, audit))
        try:
            for helper in self._helpers[first:]:  # all started: they set up side by side
                for message in self._installed.values():
                    self._send(helper, message)
        except HelperError as error:  # one that is gone before it was set up did not start
            self._incomplete = True
            self._failed = self._stopped = str(error)
            raise

    def _send(self, helper, data):
        try:
            helper.channel.send_bytes(data)
        except (OSError, ValueError) as error:
            raise HelperError(f"{self._name(helper)} is gone: {error}") from None

    def _collect(self, flying, results, timeout):
        """Place the results that have arrived, waiting up to ``timeout`` for the first."""
        busy = {helper.channel: helper for helper, _ in flying.values()}
        if not busy:
            return
        for channel in mp_connection.wait(list(busy), timeout):
            helper = busy[channel]
            while helper.load:
                try:
                    if not channel.poll():
                        break
                    ticket, ok, value = channel.recv()
                except (EOFError, OSError):
                    raise HelperError(f"{self._name(helper)} died while computing") from None
                except Exception as error:  # noqa: BLE001 - a result this process cannot load
                    raise HelperError(
                        f"{self._name(helper)} sent a result that cannot be read: {error}"
                    ) from None
                sent = flying.pop(ticket, None)
                if sent is None or sent[0] is not helper:
                    raise HelperError(f"{self._name(helper)} answered a call it was not sent")
                if not ok:
                    raise _CallFailed(helper, sent[1], value)
                helper.load -= 1
                results[sent[1]] = value

    def _finish(self, helper, deadline):
        """Read the helper's audit summary, then wait for its exit; kill it at the deadline."""
        channel, process = helper.channel, helper.process
        try:
            while channel.poll(max(0.0, deadline - time.monotonic())):
                message = channel.recv()
                if message[0] == "audit":
                    helper.audit = message[1]
                    break
        except Exception:  # noqa: BLE001 - gone or unreadable: no audit, and it is stopped below
            pass
        process.join(max(0.0, deadline - time.monotonic()))
        if process.is_alive():
            process.terminate()
            process.join(5.0)
        if process.is_alive():
            process.kill()
            process.join()
        helper.exit = process.exitcode
        channel.close()
        budget_module.let_go(process)  # its exit is recorded: the handle is not kept
        helper.process = None

    def _name(self, helper):
        return f"helper {helper.index} (pid {helper.pid})"


def _clean(audit):
    return (
        isinstance(audit, dict)
        and audit.get("clean") is True
        and not audit.get("violations")
        and Path(str(audit.get("file"))).is_file()
    )


def audit_path(owner, index):
    """The audit file of helper ``index`` of the process whose audit file is ``owner``."""
    owner = Path(owner)
    return owner.with_name(f"{owner.stem}.helper-{index}.json")


def fold(audit, report):
    """Add a closed pool's ``report`` to its owner's ``file_read_audit``: the library's audit
    is clean only if the owner's and every expected helper's are. ``helpers_failed`` keeps a
    helper failure apart from the guard's evidence."""
    audit["helpers_expected"] = report["expected"]
    audit["helpers"] = report["helpers"]
    audit["helpers_failed"] = report["failed"]
    audit["violations"] += sum(
        (row["audit"] or {}).get("violations", 0) for row in report["helpers"]
    )
    audit["clean"] = bool(audit["clean"] and report["clean"])
    return audit


def unaccounted(audit, owner=None):
    """Why the helpers a ``file_read_audit`` lists are not all accounted for on disk now,
    or None (also for a library that had no helpers).

    Each of the ``helpers_expected`` helpers must be listed once with exit code 0, and its audit
    file beside the owner's (``owner``, default ``audit["file"]``) must be the audit of that
    process and hold no violation.
    """
    if "helpers" not in audit and "helpers_expected" not in audit:
        return None
    rows, expected = audit.get("helpers"), audit.get("helpers_expected")
    if type(expected) is not int or not isinstance(rows, list) or len(rows) != expected:
        return "the helpers listed are not the helpers expected"
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict) or row.get("helper") != index:
            return f"helper {index} is not listed"
        if row.get("exit") != 0:
            return f"helper {index} exited with {row.get('exit')}"
        path = audit_path(owner or str(audit.get("file")), index)
        recorded = (row.get("audit") or {}).get("file")
        if not recorded or Path(str(recorded)).name != path.name:
            return f"helper {index} recorded no audit {path.name}"
        try:
            document = names.current("audit", json.loads(path.read_text()))
        except (OSError, ValueError):
            return f"helper {index} has no readable audit {path.name}"
        if (
            not isinstance(document, dict)
            or document.get("clean") is not True
            or document.get("violations")
        ):
            return f"the audit of helper {index} is not clean"
        if type(row.get("pid")) is not int or document.get("pid") != row["pid"]:
            return f"the audit of helper {index} is of another process"
    return None
