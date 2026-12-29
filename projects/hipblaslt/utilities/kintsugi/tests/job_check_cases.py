# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What the job-check tests run in worker processes: a check with a known answer, the
freeze's own check of a library behind a switch, and a stand-in for the MX artifact check.

A spawned process imports this module by name. A check is told ``how`` to behave, with a
``marker`` file where two checks must meet:

- ``mark``: the check notes the marker when it is done (also when it fails);
- ``after``: in a worker process, the check starts only once the marker is noted, so it
  answers after the check that notes it. In the caller's own process it does not wait;
- ``die``: the check's process ends; ``die-after``: once the marker is noted;
- ``raise``, ``after-raise``, ``mark-raise``: the check fails; ``odd``: with an error that
  cannot be sent to another process.

The freeze's and the gate's checks take theirs from ``STEER`` (JSON, ``{name: how}`` with
``marker`` and, to list the processes that ran a check, ``notes``), which the processes inherit.
"""

import json
import multiprocessing
import os
import time
from pathlib import Path

from kintsugi.advisor.zeroshot import freeze, mx

STEER = "JOB_CHECKS_STEER"
PATIENCE = 60.0  # seconds a check waits for its marker before it fails
SETTLE_S = 0.2  # after the marker: the check that noted it has answered by then
REAL_RECONCILE = freeze._reconcile


class Odd(Exception):
    """An error that cannot be rebuilt from what pickle keeps of it."""

    def __init__(self, check, why):
        super().__init__(f"check {check}: {why}")


def steer(monkeypatch, named):
    """Set ``STEER`` for the checks that run from now on, here and in new processes."""
    monkeypatch.setenv(STEER, json.dumps(named))


def _wait(marker):
    """In a worker process: go on once ``marker`` is noted; RuntimeError if it never is."""
    if multiprocessing.parent_process() is None:
        return
    deadline = time.monotonic() + PATIENCE
    while not os.path.exists(marker):
        if time.monotonic() > deadline:
            raise RuntimeError(f"stub: nothing noted {marker}")
        time.sleep(0.01)
    time.sleep(SETTLE_S)


def _before(how, marker):
    if how == "die":
        os._exit(70)
    if how in ("after", "after-raise", "die-after"):
        _wait(marker)
    if how == "die-after":
        os._exit(70)


def _note(directory):
    with open(os.path.join(directory, str(os.getpid())), "a"):
        pass


def answer(position, how=None, marker=None):
    """A check that answers ``(position, pid)``; see the module for ``how``."""
    _before(how, marker)
    try:
        if how == "odd":
            raise Odd(position, "failed oddly")
        if how in ("raise", "after-raise", "mark-raise"):
            raise ValueError(f"check {position} failed")
        return position, os.getpid()
    finally:
        if how in ("mark", "mark-raise"):
            Path(marker).touch()


def read(path):
    """A check that reads a file: its text."""
    return Path(path).read_text()


def _steered(name):
    """``(how, marker)`` of the check ``name`` from ``STEER``, its process noted."""
    found = json.loads(os.environ.get(STEER) or "{}")
    if found.get("notes"):
        _note(found["notes"])
    return found.get(name), found.get("marker")


def reconcile(root, row):
    """``freeze._reconcile`` in the process that runs it, as ``STEER`` says of the library
    (named as the freeze names it)."""
    how, marker = _steered(freeze._name(row))
    _before(how, marker)
    try:
        return REAL_RECONCILE(root, row)
    finally:
        if how == "mark":
            Path(marker).touch()


def artifact(arch, case, path, out_dir, attached=None, requested=()):
    """Stands in for ``mx.artifact_problem``, which needs the generator: None if the logic
    file starts with the architecture's name and every attached field was requested, else
    why not. Steered by the case's id."""
    how, marker = _steered(mx.case_id(case))
    _before(how, marker)
    try:
        name = Path(path).name
        try:
            head = Path(path).read_text().splitlines()[0]
        except (OSError, IndexError) as error:
            return f"unreadable logic file {name}: {type(error).__name__}"
        if not Path(path).resolve().is_relative_to(out_dir):
            return f"logic file outside the job's directory: {name}"
        if head != f"ArchitectureName: {arch}":
            return f"logic file {name} is not {arch}: {head}"
        stray = sorted(set(attached or ()) - set(requested))
        return f"logic file {name}: {stray[0]} attached but not requested" if stray else None
    finally:
        if how == "mark":
            Path(marker).touch()
