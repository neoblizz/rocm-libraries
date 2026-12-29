# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What the job-check tests run in worker processes: a check with a known answer, the
freeze's own check of a library behind a switch, and a stand-in for the MX artifact check.

A spawned process imports this module by name. A check is told ``how`` to behave, with a
``marker`` file where the test decides when it goes on:

- ``after``: in a worker process, the check goes on only once the marker is noted (a marker
  that is never noted leaves ``<marker>.missed`` behind, which fails the test). In the
  caller's own process it does not wait;
- ``die``: the check's process ends; ``die-after``: once the marker is noted. Never the
  caller's own process: there the check fails instead;
- ``raise``, ``after-raise``: the check fails; ``odd``: with an error that cannot be sent to
  another process; ``unsendable``: it reads the file ``marker`` names and answers with a
  value that cannot be sent.

The freeze's and the gate's checks take theirs from ``STEER`` (JSON, ``{name: how}`` with
``marker``, with ``notes`` to list the processes that ran a check, with ``sign`` to have a
refusal name the process that words it, and with ``edits``, ``{name: [[from, to], ...]}``:
files the caller's own process copies over others before it makes the check ``name``),
which the processes inherit.
"""

import json
import multiprocessing
import os
import shutil
import time
from pathlib import Path

from kintsugi.advisor.zeroshot import freeze, mx

STEER = "JOB_CHECKS_STEER"
PATIENCE = 300.0  # seconds a check waits for its marker before it fails
MISSED = ".missed"  # beside a marker: a check gave up waiting for it
ENDED = ".ended"  # after a position: the check has returned or raised
REAL_RECONCILE = freeze._reconcile


class Odd(Exception):
    """An error that cannot be rebuilt from what pickle keeps of it."""

    def __init__(self, check, why):
        super().__init__(f"check {check}: {why}")


def steer(monkeypatch, named):
    """Set ``STEER`` for the checks that run from now on, here and in new processes."""
    monkeypatch.setenv(STEER, json.dumps(named))


def _in_worker():
    return multiprocessing.parent_process() is not None


def _wait(marker):
    """In a worker process: go on once ``marker`` is noted. If it never is, that is noted
    beside it for the test to find, and the check fails."""
    if not _in_worker():
        return
    deadline = time.monotonic() + PATIENCE
    while not os.path.exists(marker):
        if time.monotonic() > deadline:
            _note(os.path.dirname(marker), os.path.basename(marker) + MISSED)
            raise RuntimeError(f"stub: nothing noted {marker}")
        time.sleep(0.01)


def _before(how, marker):
    if how in ("die", "die-after") and not _in_worker():
        raise RuntimeError("stub: a check that ends its process ran in the caller's")
    if how == "die":
        os._exit(70)
    if how in ("after", "after-raise", "die-after"):
        _wait(marker)
    if how == "die-after":
        os._exit(70)


def _note(directory, name):
    """One more mark in the note ``name``: a note holds as many as it was noted times."""
    with open(os.path.join(directory, str(name)), "a") as note:
        note.write(".")


def answer(position, how=None, marker=None, made=None):
    """A check that answers ``(position, pid)``; see the module for ``how``. ``made``: a
    directory in which a check made in a worker process notes its position when it starts,
    and again (``ENDED``) when it has returned or raised."""
    if made and _in_worker():
        _note(made, position)
    try:
        _before(how, marker)
        if how == "odd":
            raise Odd(position, "failed oddly")
        if how in ("raise", "after-raise"):
            raise ValueError(f"check {position} failed in process {os.getpid()}")
        if how == "unsendable":
            Path(marker).read_bytes()
            return position, lambda: os.getpid()
        return position, os.getpid()
    finally:
        if made and _in_worker():
            _note(made, f"{position}{ENDED}")


def read(path):
    """A check that reads a file: its text."""
    return Path(path).read_text()


def read_by(path, marker=None):
    """A check that reads a file: its text, and the process that read it. In a worker
    process it goes on only once ``marker``, if one is named, is noted."""
    if marker:
        _wait(marker)
    return Path(path).read_text(), os.getpid()


def read_then_wait(path, marker, made, position):
    """A check that reads a file, notes ``position`` in the directory ``made`` (and its
    process in the directory beside it, ``<made>.pids``), and then goes on only once
    ``marker`` is noted."""
    text = Path(path).read_text()
    os.makedirs(f"{made}.pids", exist_ok=True)
    _note(f"{made}.pids", os.getpid())
    _note(made, position)
    _wait(marker)
    return text, os.getpid()


def _steered(name):
    """``(how, marker, sign)`` of the check ``name`` from ``STEER``, its process noted."""
    found = json.loads(os.environ.get(STEER) or "{}")
    if found.get("notes"):
        _note(found["notes"], os.getpid())
    return found.get(name), found.get("marker"), found.get("sign")


def reconcile(root, row):
    """``freeze._reconcile`` in the process that runs it, as ``STEER`` says of the library
    (named as the freeze names it)."""
    how, marker, sign = _steered(freeze._name(row))
    _before(how, marker)
    if not _in_worker():
        edits = json.loads(os.environ.get(STEER) or "{}").get("edits") or {}
        for source, target in edits.get(freeze._name(row)) or ():
            shutil.copyfile(source, target)
    try:
        return REAL_RECONCILE(root, row)
    except freeze.FreezeError as error:
        if not sign:
            raise
        raise freeze.FreezeError(f"{error} (worded by process {os.getpid()})") from None


def artifact(arch, case, path, out_dir, attached=None, requested=()):
    """Stands in for ``mx.artifact_problem``, which needs the generator: None if the logic
    file is in the job, starts with the architecture's name and every attached field was
    requested, else why not, in words that name the process. Steered by the case's id."""
    how, marker, _ = _steered(mx.case_id(case))
    _before(how, marker)
    name = Path(path).name
    try:
        head = Path(path).read_text().splitlines()[0]
    except (OSError, IndexError) as error:
        return f"unreadable logic file {name}: {type(error).__name__}"
    if not Path(path).resolve().is_relative_to(out_dir):
        return f"logic file outside the job's directory: {name}"
    if head != f"ArchitectureName: {arch}":
        return f"logic file {name} is not {arch}: {head} (process {os.getpid()})"
    stray = sorted(set(attached or ()) - set(requested))
    return f"logic file {name}: {stray[0]} attached but not requested" if stray else None
