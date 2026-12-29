# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What the budget-wiring tests run in spawned processes: a stub library that derives on the
helper pool its worker gives it, and what a worker of a budget's gate reads.

A spawned process imports this module by name. Tests steer the stub through ``STUB`` (JSON),
which the processes inherit:

- ``meet``: ``[directory, count]``. Every library and every helper notes itself in the
  directory, and a library goes on only once ``count`` processes are noted (or ``PATIENCE``
  has passed): they are then all alive together.
- ``die``: ``"label layout"`` of the library one of whose helpers ends while it derives.
- ``orphan``: ``["label layout", directory]``. That library's worker ends itself while its
  helpers derive candidates that never finish; each such helper notes itself in the directory
  first.

``leave_a_tool`` stands in for a library's worker that dies with a tool of its own running.
"""

import json
import os
import subprocess
import sys
import time

from kintsugi.advisor.zeroshot import budget as budget_module
from kintsugi.advisor.zeroshot import stages as stages_module
from kintsugi.advisor.zeroshot import synth

from . import parallel_harness as harness

STUB = "BUDGET_WIRING_STUB"
PATIENCE = 60.0  # seconds a process waits for the others before it goes on without them
ISA_DATA = "the stub's ISA data"
LINGER, END = 95, 96  # values of ``a``: a helper never finishes it; it ends the library's worker


def steering():
    return json.loads(os.environ.get(STUB) or "{}")


def note(directory):
    """Note this process in ``directory``."""
    with open(os.path.join(directory, str(os.getpid())), "w"):
        pass


def wait(condition):
    """Whether ``condition()`` turned true within ``PATIENCE``."""
    deadline = time.monotonic() + PATIENCE
    while not condition():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.02)
    return True


class Oracle(harness.StubOracle):
    """The harness's stub generator with what a helper pool hands its helpers
    (``Oracle.use_helpers``): a toolchain and ISA data, here two names. A helper builds its
    own from them, and notes itself when the test has the processes meet."""

    def _setup(self):
        super()._setup()
        self.assembler, self.capabilities = self._toolchain or ("the stub's assembler", {})
        self._isa_data = ISA_DATA
        meet = steering().get("meet")
        if meet and self._toolchain is not None:  # built in a helper, from its library's
            note(meet[0])

    @staticmethod
    def _load_isa(data):
        if data != ISA_DATA:
            raise RuntimeError("the helper was not given its library's ISA data")

    def _derive(self, genome):
        orphan = steering().get("orphan")
        if orphan and genome["a"] == LINGER and self._toolchain is not None:
            note(orphan[1])  # a helper, computing from now on
            time.sleep(2 * PATIENCE)
        if orphan and genome["a"] == END and self._toolchain is None:
            if wait(lambda: os.listdir(orphan[1])):  # its helpers are computing
                os._exit(71)
            raise RuntimeError("stub: no helper started computing")
        return super()._derive(genome)


def synthesize(
    arch,
    label,
    layout,
    out_dir,
    *,
    progress=print,
    helpers=None,
    targets=None,
    seed=20261225,
    generations=40,
    offspring=48,
    taken_uids=(),
    always_on=None,
    stages=None,
):
    """``harness.synthesize`` deriving on ``helpers``, the pool of the library's worker, as
    ``synth.synthesize`` does: the stub generator behind ``Oracle.derive_many``."""
    stages = stages or stages_module.Stages()
    stages.lap("setup")
    oracle = Oracle(arch, {"label": label, "layout": layout})
    if helpers is not None:
        oracle.use_helpers(helpers)
    found = steering()
    if found.get("meet"):
        directory, count = found["meet"]
        note(directory)

        def met():
            if helpers is not None:
                helpers.grow()  # starts the helpers this library has been lent by now
            return len(os.listdir(directory)) >= count

        if not wait(met):
            raise RuntimeError("stub: the processes of the job did not meet")
    if (found.get("orphan") or [None])[0] == f"{label} {layout}":
        if not wait(lambda: helpers.grow() > 0):
            raise RuntimeError("stub: the library was lent no helper")
        # The helpers take the first of a batch, the worker its last: it ends itself there.
        lingering = [{"a": LINGER, "b": b, "pad": 0} for b in range(1, 2 * helpers.grow() + 1)]
        oracle.derive_many(lingering + [{"a": END, "b": 1, "pad": 0}])
    if found.get("die") == f"{label} {layout}":
        if not wait(lambda: helpers.grow() > 0):
            raise RuntimeError("stub: the library was lent no helper")
        # The first of a batch goes to a helper: it ends that process.
        poison = {"a": harness.DIE, "b": 1, "pad": 0}
        oracle.derive_many([poison] + [{"a": 1, "b": b, "pad": 0} for b in range(1, 9)])
    return harness._synthesize(
        oracle, arch, label, layout, out_dir, targets, seed, generations, offspring, stages
    )


def worker(arch, label, layout, out_dir, deny, options):
    """``driver._worker`` with the stub synthesis above, in the process that runs it."""
    synth.synthesize = synthesize
    return harness.REAL_WORKER(arch, label, layout, out_dir, deny, options)


TOOL = """import os, sys, time
deadline = time.monotonic() + float(sys.argv[2])
while not os.path.exists(sys.argv[1]) and time.monotonic() < deadline:
    time.sleep(0.02)
"""


def leave_a_tool(arch, label, layout, out_dir, deny, options):
    """In place of ``driver._worker``: the library "dies" starts a tool that runs until the
    file ``end`` is in ``out_dir`` (``PATIENCE`` at most), notes it in ``out_dir``/tools and
    ends its process without a word. Any other library returns its label."""
    if label != "dies":
        return label
    tool = subprocess.Popen(  # joins this worker's process group
        [sys.executable, "-c", TOOL, os.path.join(out_dir, "end"), str(PATIENCE)]
    )
    with open(os.path.join(out_dir, "tools", str(tool.pid)), "w"):
        pass
    os._exit(71)


def divide(dividend):
    """A helper function that raises for one argument, in a helper as in its owner."""
    return lambda divisor: dividend // divisor


def lent_at_least(wanted):
    """In a worker of a budget's gate: what the budget lends its call, read once that is
    ``wanted`` or ``PATIENCE`` has passed."""
    wait(lambda: budget_module.lent() >= wanted)
    return budget_module.lent()
