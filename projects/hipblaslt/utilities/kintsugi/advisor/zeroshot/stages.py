# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Per-stage time, CPU, memory and process records of a zero-shot build (``kintsugi.stages/1``).

A ``Stages`` recorder splits a run into consecutive laps: ``lap(name)`` ends the open stage and
starts the next, ``close()`` ends the last one, ``record()`` returns the list. Each stage holds:

- ``wall_s``: elapsed time on the monotonic clock;
- ``cpu_s``: user and system CPU of this process, every thread included;
- ``thread_cpu_s``: CPU of the thread that recorded the stage;
- ``children_cpu_s``: CPU of descendant processes that ended and were waited for in the stage;
- ``peak_rss_mb`` and ``children_peak_rss_mb``: the largest resident set of this process, and of
  any waited-for descendant, so far (the kernel keeps no per-stage peak);
- ``processes_started``: processes this process launched through Python (``subprocess``,
  ``os.system``, ``os.spawn*``, ``os.posix_spawn``, ``os.fork``). Python raises no audit event
  for ``multiprocessing`` workers or for processes native code starts (rocisa's assembler
  probes); their CPU is in ``children_cpu_s`` once they are waited for;
- ``workers``: the processes the stage may run at once (1 for a serial stage);
- the change in each counter ``counting`` registered (synthesis: generator derivations and
  scorer calls).

Process-wide figures include every thread, so concurrent jobs in one server share them.
Linux and other POSIX systems only (``resource``).
"""

from __future__ import annotations

import os
import resource
import sys
import threading
import time

SCHEMA = "kintsugi.stages/1"
_LAUNCHES = frozenset(
    {"subprocess.Popen", "os.system", "os.spawn", "os.posix_spawn", "os.fork", "os.forkpty"}
)
_STATE = {"installed": False, "launched": 0}
_LOCK = threading.Lock()


def _count(event, _args):
    if event in _LAUNCHES:
        with _LOCK:
            _STATE["launched"] += 1


def launched():
    """Processes launched through Python in this process since the counter was installed."""
    with _LOCK:
        if not _STATE["installed"]:
            sys.addaudithook(_count)
            _STATE["installed"] = True
        return _STATE["launched"]


def cpus():
    """``{"available", "machine"}``: CPUs this process may run on, and CPUs of the machine."""
    try:
        available = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        available = os.cpu_count()
    return {"available": available, "machine": os.cpu_count()}


def _snapshot(counters=None):
    own = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {
        "t": time.monotonic(),
        "cpu": own.ru_utime + own.ru_stime,
        "thread": time.thread_time(),
        "children": children.ru_utime + children.ru_stime,
        "rss": own.ru_maxrss,
        "children_rss": children.ru_maxrss,
        "launched": launched(),
        "counters": counters() if counters is not None else {},
    }


def _megabytes(kilobytes):
    # ru_maxrss is in kilobytes on Linux, bytes on macOS
    return round(kilobytes / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)


def _span(start, end):
    return {
        "wall_s": round(end["t"] - start["t"], 3),
        "cpu_s": round(end["cpu"] - start["cpu"], 3),
        "thread_cpu_s": round(end["thread"] - start["thread"], 3),
        "children_cpu_s": round(end["children"] - start["children"], 3),
        "peak_rss_mb": _megabytes(end["rss"]),
        "children_peak_rss_mb": _megabytes(end["children_rss"]),
        "processes_started": end["launched"] - start["launched"],
        **{name: value - start["counters"].get(name, 0) for name, value in end["counters"].items()},
    }


class Stages:
    """Consecutive stages of one run, timed from construction."""

    def __init__(self):
        self.start = _snapshot()
        self.stages = []
        self._open = None
        self._counters = None

    def counting(self, counters):
        """Record per stage the change of ``counters()``, a mapping of names to integers that
        only grow. A stage open when this is called counts from zero."""
        self._counters = counters

    def lap(self, name, *, workers=1, **facts):
        """End the open stage and start ``name``. ``facts`` (JSON values) are kept with it."""
        now = _snapshot(self._counters)
        self._end(now)
        self._open = (dict(stage=name, workers=workers, **facts), now)

    def note(self, **facts):
        """Add ``facts`` to the open stage (a count known only when it ends)."""
        if self._open is not None:
            self._open[0].update(facts)

    def close(self):
        """End the open stage, if any."""
        self._end(_snapshot(self._counters))

    def _end(self, now):
        if self._open is not None:
            entry, began = self._open
            self.stages.append({**entry, **_span(began, now)})
            self._open = None

    def elapsed(self):
        """Monotonic seconds since the recorder was created."""
        return round(time.monotonic() - self.start["t"], 3)

    def record(self):
        """The ``kintsugi.stages/1`` record: the closed stages and the total since the start.
        The open stage, if any, is not included."""
        return {
            "schema": SCHEMA,
            "clock": "monotonic",
            "cpus": cpus(),
            "stages": [dict(entry) for entry in self.stages],
            "total": _span(self.start, _snapshot(self._counters)),
        }
