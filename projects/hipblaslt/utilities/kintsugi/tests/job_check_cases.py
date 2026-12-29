# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What the job-check tests run in worker processes: a check with a known answer, the
freeze's own check of a library behind a switch, and a stand-in for the MX artifact check.

A spawned process imports this module by name. Tests steer the checks through ``STEER``
(JSON, ``{name: how}``), which the processes inherit: ``slow`` delays the named check so that
later ones answer first, ``die`` ends its process. ``notes`` names a directory in which every
steered check notes the process that ran it.
"""

import json
import os
import time
from pathlib import Path

from kintsugi.advisor.zeroshot import freeze, mx

STEER = "JOB_CHECKS_STEER"
SLOW_S = 0.4
REAL_RECONCILE = freeze._reconcile


def steer(monkeypatch, named):
    """Set ``STEER`` for the checks that run from now on, here and in new processes."""
    monkeypatch.setenv(STEER, json.dumps(named))


def _steered(name):
    found = json.loads(os.environ.get(STEER) or "{}")
    if found.get("notes"):
        with open(os.path.join(found["notes"], str(os.getpid())), "a"):
            pass
    how = found.get(name)
    if how == "die":
        os._exit(70)
    if how == "slow":
        time.sleep(SLOW_S)


def answer(position, how=None):
    """A check that answers ``(position, pid)``. ``how``: ``slow`` delays it, ``raise`` and
    ``slow-raise`` fail it, ``die`` ends its process."""
    if how == "die":
        os._exit(70)
    if how in ("slow", "slow-raise"):
        time.sleep(SLOW_S)
    if how in ("raise", "slow-raise"):
        raise ValueError(f"check {position} failed")
    return position, os.getpid()


def reconcile(root, row):
    """``freeze._reconcile`` in the process that runs it, after what ``STEER`` says of the
    library (named as the freeze names it)."""
    _steered(freeze._name(row))
    return REAL_RECONCILE(root, row)


def artifact(arch, case, path, out_dir, attached=None, requested=()):
    """Stands in for ``mx.artifact_problem``, which needs the generator: None if the logic
    file starts with the architecture's name, else why not. Steered by the case's id."""
    _steered(mx.case_id(case))
    try:
        head = Path(path).read_text().splitlines()[0]
    except (OSError, IndexError) as error:
        return f"unreadable logic file {Path(path).name}: {type(error).__name__}"
    if head != f"ArchitectureName: {arch}":
        return f"logic file {Path(path).name} is not {arch}: {head}"
    return None
