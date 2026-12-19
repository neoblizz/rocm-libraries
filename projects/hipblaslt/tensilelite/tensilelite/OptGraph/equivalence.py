# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Independent groupings of incumbent solutions, never substitutions."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Fingerprint:
    solution_id: str
    active_signature: str | None
    code_object_sha256: str | None
    unsupported_reason: str | None = None

    @property
    def code_object_reason(self) -> str | None:
        if self.code_object_sha256 is None:
            return "No compiled code object supplied for this solution"
        return None


Dominance = Callable[[Fingerprint], str | None]


def equivalence_groups(
    solutions: Iterable[Fingerprint], dominance: Dominance | None = None
) -> list[dict]:
    """An optional external scorer supplies a group key or abstains with None."""
    groups = defaultdict(set)
    for solution in solutions:
        levels = {
            "code_object": solution.code_object_sha256,
            "active_signature": solution.active_signature,
            "dominance": dominance(solution) if dominance else None,
        }
        for level, key in levels.items():
            if key is not None:
                groups[level, key].add(solution.solution_id)
    return [
        {"level": level, "members": sorted(members)}
        for (level, _), members in sorted(groups.items())
    ]
