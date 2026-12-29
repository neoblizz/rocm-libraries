# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What the job-check tests have parsed in check processes: a parse with a known value, and
the freeze's own parse and reconciliation behind switches.

A spawned process imports this module by name. ``parse`` is told how to behave by the bytes
it is given (their first word): ``raise`` (it fails), ``die`` (its process ends; in the
caller's own process it fails instead), ``wait <marker>`` (in a check process it goes on only
once the marker file is noted; a marker that is never noted leaves ``<marker>.missed``
behind, which fails the test), ``lambda`` (its value cannot be sent to another process),
``list`` (its value can be changed).

The freeze's parse and reconciliation take theirs from ``STEER`` (JSON): ``notes``, a
directory in which every process that parses is noted; ``die``, the sha256 of bytes whose
parse ends its check process; ``edits``, ``{name: [[from, to], ...]}``, files the caller's
own process copies over others before it reconciles the library ``name``.
"""

import hashlib
import json
import multiprocessing
import os
import shutil
import time

from kintsugi.advisor.zeroshot import freeze

STEER = "JOB_CHECKS_STEER"
PATIENCE = 300.0  # seconds a parse waits for its marker before it fails
MISSED = ".missed"  # beside a marker: a parse gave up waiting for it
REAL_SOLUTIONS = freeze._solutions_of
REAL_RECONCILE = freeze._reconcile


def steer(monkeypatch, named):
    """Set ``STEER`` for what runs from now on, here and in new processes."""
    monkeypatch.setenv(STEER, json.dumps(named))


def _steered():
    return json.loads(os.environ.get(STEER) or "{}")


def _in_worker():
    return multiprocessing.parent_process() is not None


def _note(directory, name):
    """One more mark in the note ``name``: a note holds as many as it was noted times."""
    with open(os.path.join(directory, str(name)), "a") as note:
        note.write(".")


def _wait(marker):
    """In a check process: go on once ``marker`` is noted. If it never is, that is noted
    beside it for the test to find, and the parse fails."""
    if not _in_worker():
        return
    deadline = time.monotonic() + PATIENCE
    while not os.path.exists(marker):
        if time.monotonic() > deadline:
            _note(os.path.dirname(marker), os.path.basename(marker) + MISSED)
            raise RuntimeError(f"stub: nothing noted {marker}")
        time.sleep(0.01)


def parse(data):
    """A parse of bytes: ``{"sha256", "bytes", "pid"}``; see the module for the bytes that
    make it behave otherwise."""
    word, _, rest = bytes(data).partition(b" ")
    if word == b"raise":
        raise ValueError(f"no parse of these bytes in process {os.getpid()}")
    if word == b"die":
        if not _in_worker():
            raise RuntimeError("stub: a parse that ends its process ran in the caller's")
        os._exit(70)
    if word == b"wait":
        marker = rest.split(b"\n")[0].decode()
        if _in_worker():
            _note(os.path.dirname(marker), f"started-{os.getpid()}")
        _wait(marker)
        if _in_worker():
            _note(os.path.dirname(marker), f"ended-{os.getpid()}")
    if word == b"lambda":
        return lambda: os.getpid()
    if word == b"list":
        return [os.getpid(), len(data)]
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "pid": os.getpid()}


def words(source):
    """A parse of a text, or of an open text file: its words and lines, and the process
    that parsed it. A text without a word is no text to parse."""
    text = source.read() if hasattr(source, "read") else source
    if not text.split():
        raise ValueError(f"no words in {getattr(source, 'name', 'the text')}")
    return {"words": text.split(), "lines": text.count("\n"), "pid": os.getpid()}


def solutions(data):
    """``freeze._solutions_of`` in the process that runs it, noted as ``STEER`` says."""
    found = _steered()
    if found.get("notes"):
        _note(found["notes"], os.getpid())
    if _in_worker() and hashlib.sha256(data).hexdigest() in (found.get("die") or ()):
        os._exit(70)
    return REAL_SOLUTIONS(data)


def reconcile(root, row):
    """``freeze._reconcile``, before which the caller's own process makes the edits ``STEER``
    names for the library (named as the freeze names it)."""
    name = row.get("mx") or f"{row.get('type')} {row.get('layout')}"
    for source, target in (_steered().get("edits") or {}).get(name) or ():
        shutil.copyfile(source, target)
    return REAL_RECONCILE(root, row)
