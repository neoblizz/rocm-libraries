# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Observe explicit state reads during a single TensileLite derivation."""

from contextlib import contextmanager
from dataclasses import dataclass, field
from types import FrameType
from typing import Iterator

from ..SolutionStructs.Solution import _TrackedState
from ..SolutionStructs.Utilities import reject


@dataclass
class Trace:
    """An edge connects named reads since the previous write to the next write or reject."""

    reads: set[str] = field(default_factory=set)
    derivations: set[tuple[str, str]] = field(default_factory=set)
    legality: set[tuple[str, str]] = field(default_factory=set)
    components: dict[str, set[str]] = field(default_factory=dict)
    reject_reasons: list[str] = field(default_factory=list)
    _pending: set[str] = field(default_factory=set, repr=False)

    def read(self, key: str, caller: FrameType) -> None:
        self.reads.add(key)
        self._pending.add(key)
        module = caller.f_globals["__name__"]
        if ".Components." in module or module.endswith(".Component"):
            self.components.setdefault(module, set()).add(key)

    def write(self, key: str, caller: FrameType) -> None:
        if caller.f_code is reject.__code__:
            reason = " ".join(map(str, caller.f_locals["args"]))
            self.reject_reasons.append(reason)
            self.legality.update((source, reason) for source in self._pending)
        else:
            self.derivations.update((source, key) for source in self._pending)
        self._pending.clear()


@contextmanager
def track(state: dict, *, enabled: bool = True) -> Iterator[tuple[dict, Trace]]:
    """Yield the derivation input and its trace, never installing a process-wide hook."""
    trace = Trace()
    if not enabled:
        yield state, trace
        return

    problem = state["ProblemType"]
    problem.state = _TrackedState(problem.state, trace, "ProblemType.")
    state["InternalSupportParams"] = _TrackedState(
        state["InternalSupportParams"], trace, "InternalSupportParams."
    )
    tracked = _TrackedState(state, trace)
    try:
        yield tracked, trace
    finally:
        state.clear()
        state.update(tracked)
        problem.state = dict(problem.state)
        if state["ProblemType"] is not problem:
            state["ProblemType"].state = dict(state["ProblemType"].state)
        state["InternalSupportParams"] = dict(state["InternalSupportParams"])
