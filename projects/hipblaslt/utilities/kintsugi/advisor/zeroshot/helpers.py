# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Helper processes of one zero-shot library: they compute beside the library's own process.

The library's process (the *owner*) keeps every decision: which requests to make, the order
their results are used in, every counter and every random draw. A helper only computes. It is
given a function by name (``install``), receives one argument at a time and returns the result,
and ``map`` places each result by the position of its argument, never by the order results
arrive in. A library's record is therefore the same with any number of helpers, none included,
as long as the installed function depends on its argument alone.

A helper is a spawned process that lives as long as the pool. It runs under its own
``guard.LibraryFree`` with the owner's rules and writes its audit beside the owner's. The pool
tracks every helper it started: ``close`` stops them, waits for them and reports each one's exit
and audit. A helper that died, failed or left no clean audit fails the request it was serving
and makes the report unclean. A helper whose owner goes away exits by itself.
"""

from __future__ import annotations

import collections
import contextlib
import multiprocessing
import os
import pickle
import signal
import time
from multiprocessing import connection as mp_connection
from pathlib import Path

from ..jobs import Cancelled
from . import guard as guard_module

POLL_SECONDS = 0.5  # how often a waiting owner looks at its cancellation flag
STOP_SECONDS = 60.0  # a helper finishes the calls it holds, then stops; killed after this long
# A call larger than this goes only to an idle helper: sent ahead to a busy one it could fill the
# pipe while that helper waits to send a result as large, and neither would move again.
AHEAD_BYTES = 32 * 1024
_PROTOCOL = pickle.HIGHEST_PROTOCOL


class HelperError(RuntimeError):
    """A helper died or failed, so the work it was given has no result."""


def _serve(channel, rules, audit_path):
    """A helper's life: install functions, answer calls in the order received, stop when told
    or when the owner's end of ``channel`` closes."""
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
            "library_free": not guard.violations,
        }
    with contextlib.suppress(OSError, ValueError):
        channel.send(("audit", audit))


class _Failed:
    """An installed function whose set-up failed: every call reports why."""

    def __init__(self, why):
        self.why = why

    def __call__(self, _argument):
        raise RuntimeError(f"set-up failed: {self.why}")


class _Helper:
    def __init__(self, index, process, channel, audit_path):
        self.index, self.process, self.channel = index, process, channel
        self.audit_path = audit_path
        self.load = 0  # calls sent and not yet answered
        self.audit = None
        self.exit = None


class HelperPool:
    """``count`` helper processes of one library.

    ``guard`` is the owner's ``guard.LibraryFree``: each helper runs under the same rules and
    writes ``<owner audit>.helper-<n>.json``. Without one the helpers are not guarded.
    ``cancelled`` is a callable that turns true when the job is cancelled; ``map`` then raises
    ``jobs.Cancelled``. Helpers start with the first ``install``.
    """

    def __init__(self, count, *, guard=None, cancelled=None):
        if type(count) is not int or count < 1:
            raise ValueError("a helper pool needs at least one helper")
        self.count = count
        self._rules = self._audit = None
        if guard is not None:
            self._rules = (list(guard.denied), list(guard.allowed))
            self._audit = guard.log_path
            if self._audit is None:
                raise ValueError("helpers of a guarded library need the owner's audit path")
        self._cancelled = cancelled
        self._helpers = []
        self._installed = []
        self._ticket = 0
        self._stopped = None  # why the pool takes no more work
        self._closed = False

    # --- owner side ------------------------------------------------------------------------

    def install(self, name, factory, *arguments):
        """Have every helper call ``factory(*arguments)`` once and keep the function it returns
        under ``name``. ``factory`` is a module-level function; a failure in it is reported by
        the first ``map`` of ``name``."""
        self._usable()
        self._installed.append(name)
        self._start()
        for helper in self._helpers:
            self._send(helper, pickle.dumps(("install", name, factory, arguments)))

    def map(self, name, arguments, local=None):
        """The results of ``name`` for each of ``arguments``, in their order.

        ``local`` computes one argument in this process, as the helpers' function does; with it
        the owner works beside its helpers instead of waiting for them. HelperError if a helper
        died or its function raised; no result of a failed ``map`` is used.
        """
        self._usable()
        if name not in self._installed:
            raise ValueError(f"no helper function {name!r} is installed")
        arguments = list(arguments)
        results = [None] * len(arguments)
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
                    results[position] = local(arguments[position])
                    self._collect(flying, results, 0)
                else:
                    self._collect(flying, results, POLL_SECONDS)
        except BaseException as error:
            self._stopped = f"{type(error).__name__}: {error}"
            raise
        return results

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
        """``{"expected", "helpers", "clean"}`` after ``close``: per helper its pid, exit code
        and audit summary. ``clean`` needs every expected helper to have exited with 0 and,
        under a guard, to have left an audit file without violations."""
        rows = [
            {"helper": h.index, "pid": h.process.pid, "exit": h.exit, "audit": h.audit}
            for h in self._helpers
        ]
        clean = len(rows) == (self.count if self._installed else 0) and all(
            row["exit"] == 0 and (self._rules is None or _clean(row["audit"])) for row in rows
        )
        return {"expected": self.count, "helpers": rows, "clean": clean}

    # --- internals -------------------------------------------------------------------------

    def _usable(self):
        if self._stopped is not None:
            raise HelperError(f"the helper pool takes no more work ({self._stopped})")

    def _start(self):
        if self._helpers:
            return
        context = multiprocessing.get_context("spawn")
        for index in range(1, self.count + 1):
            audit = None
            if self._audit is not None:
                audit = self._audit.with_name(f"{self._audit.stem}.helper-{index}.json")
            ours, theirs = context.Pipe()
            process = context.Process(target=_serve, args=(theirs, self._rules, audit), daemon=True)
            process.start()
            theirs.close()  # the helper holds the only other end: its death reads as end of file
            self._helpers.append(_Helper(index, process, ours, audit))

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
                    raise HelperError(f"{self._name(helper)} failed: {value}")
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

    def _name(self, helper):
        return f"helper {helper.index} (pid {helper.process.pid})"


def _clean(audit):
    return (
        isinstance(audit, dict)
        and audit.get("library_free") is True
        and not audit.get("violations")
        and Path(str(audit.get("file"))).is_file()
    )


def fold(audit, report):
    """Add a closed pool's ``report`` to its owner's ``library_free_audit``: the library is
    library-free only if the owner and every expected helper are."""
    audit["helpers"] = report["helpers"]
    audit["violations"] += sum(
        (row["audit"] or {}).get("violations", 0) for row in report["helpers"]
    )
    audit["library_free"] = bool(audit["library_free"] and report["clean"])
    return audit
