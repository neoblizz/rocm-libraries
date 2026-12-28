# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The generator's process state, kept to one derivation at a time.

TensileLite keeps its parameters, its ISA table and some notices in process globals. A
derivation runs inside ``generator_state``, which holds ``LOCK`` and puts every global back,
so neither the caller nor a concurrent derivation sees another's state. ``toolchain`` in
``logic_loader`` takes the same lock for its probe.

The generator is imported when a function here runs, not when this module is: a process can
share ``LOCK`` without loading the generator.
"""

from __future__ import annotations

import contextlib
import sys
import threading
from copy import deepcopy

LOCK = threading.RLock()
SILENT = "a check refused without a message"


@contextlib.contextmanager
def generator_state():
    """Hold ``LOCK`` with the generator's global parameters reset; put the caller's back after."""
    import rocisa

    from ..Common.GlobalParameters import globalParameters, restoreDefaultGlobalParameters
    from ..Common.ValidParameters import validParameters
    from ..SolutionStructs.Solution import _stinkyTuneAnnounced

    with LOCK:
        held = deepcopy(dict(globalParameters))
        listed = validParameters["ISA"]
        isa = rocisa.rocIsa.getInstance().getData()
        announced = set(_stinkyTuneAnnounced)
        try:
            restoreDefaultGlobalParameters()
            yield
        finally:
            globalParameters.clear()
            globalParameters.update(held)
            validParameters["ISA"] = listed
            rocisa.rocIsa.getInstance().setData(isa)
            _stinkyTuneAnnounced.clear()
            _stinkyTuneAnnounced.update(announced)


@contextlib.contextmanager
def rejections():
    """Collect the message of every rejection this thread's derivation makes.

    The patched ``reject`` still returns its own verdict, so the derivation is unchanged;
    only the reasons are kept, as the generator's own words for a refusal. A rejection
    made by another thread is passed through and not collected.
    """
    from ..SolutionStructs import Utilities

    real = Utilities.reject
    reasons: list[str] = []
    owner = threading.get_ident()

    def record(state, printSolutionRejectionReason=True, *args):
        rejected = real(state, printSolutionRejectionReason, *args)
        if rejected and threading.get_ident() == owner:
            reason = " ".join(map(str, args))
            if not reason and isinstance(printSolutionRejectionReason, str):
                reason = printSolutionRejectionReason  # a reason passed as the print flag
            reasons.append(reason or SILENT)
        return rejected

    root = real.__module__.partition(".")[0] + "."
    patched = [
        module
        for name, module in list(sys.modules.items())
        if name.startswith(root) and getattr(module, "reject", None) is real
    ]
    for module in patched:
        module.reject = record
    try:
        yield reasons
    finally:
        for module in patched:
            module.reject = real


def build_solution(request: dict, assembler, debug, capabilities: dict, outcome: dict):
    """Derive one solution as a benchmark step derives a fork permutation.

    Returns None for a refusal and for an error alike. ``outcome`` is filled with what tells
    them apart: the ``check`` that refused, or the ``error`` the step swallowed. A
    ``ConfigTypeError`` and a ``SystemExit`` pass through; what they mean is the caller's.
    """
    from ..BenchmarkProblems import _build_and_validate_solution

    return _build_and_validate_solution(
        request, assembler, debug, capabilities, silent=True, outcome=outcome
    )
