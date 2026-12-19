# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Resolve automatic launch values only when the incumbent supplies enough information.

The parameter table validates resolver names without importing the generator or
native module. Load these dependencies only when binding or resolving a launch.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from math import prod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..SolutionStructs.Solution import Solution


@cache
def _native_calculator():
    try:
        from _tensilelite_gsu import calculate
    except ImportError:
        return None
    return calculate


class UnresolvedSplit(ValueError):
    """The unedited launch cannot be reconstructed for this exact problem."""


@dataclass(frozen=True)
class AutomaticSplit:
    """Launch data shared by every exact row of one ordinary GEMM solution."""

    tile_rows: int
    tile_columns: int
    depth_u: int
    threads: int
    compute_units: int
    synchronizer: int | None = None
    transpose_c01: bool = False

    @classmethod
    def bind(cls, solution: Solution, compute_units: int | None) -> AutomaticSplit:
        from ..Contractions import SizeMapping

        if compute_units is None:
            raise UnresolvedSplit("Logic has no CUCount; pass --compute-units N")
        problem = solution["ProblemType"]
        if (
            problem.get("OperationType") != "GEMM"
            or problem.get("GroupedGemm") is not False
            or problem.get("FusedA2A") != "Disabled"
            or problem.get("IndicesFree") != [0, 1]
            or problem.get("IndicesBatch") != [2]
            or problem.get("IndicesSummation") != [3]
            or {problem.get("Index01A"), problem.get("Index01B")} != {0, 1}
        ):
            raise UnresolvedSplit(
                "Expected an ordinary GEMM with one batch and one reduction index"
            )

        try:
            mapping = SizeMapping.FromOriginalState(solution.getAttributes())
        except (KeyError, IndexError, TypeError, ValueError, ArithmeticError) as error:
            raise UnresolvedSplit(f"Invalid launch mapping: {error}") from error
        if mapping.tileProcessingStrategy != "None" or mapping.packBatchDims:
            raise UnresolvedSplit("Cannot infer a persistent or packed grid from an exact row")

        if not isinstance(mapping.workGroup, (list, tuple)) or len(mapping.workGroup) != 3:
            raise UnresolvedSplit("Expected three workgroup dimensions")
        tile_rows, tile_columns = mapping.macroTile[:2]
        dimensions = (tile_rows, tile_columns, mapping.depthU, *mapping.workGroup)
        if any(type(size) is not int or not 0 < size < 2**32 for size in dimensions):
            raise UnresolvedSplit("Invalid tile, depth or workgroup dimensions")
        threads = prod(mapping.workGroup)
        if threads >= 2**32:
            raise UnresolvedSplit("Workgroup size exceeds the launch limit")
        synchronizer = None
        if mapping.globalAccumulation == 3:
            synchronizer = mapping.synchronizerSizePerWG
            if type(synchronizer) is not int or synchronizer <= 0:
                raise UnresolvedSplit("Invalid synchronizer size per workgroup")
        return cls(
            tile_rows=tile_rows,
            tile_columns=tile_columns,
            depth_u=mapping.depthU,
            threads=threads,
            compute_units=compute_units,
            synchronizer=synchronizer,
            transpose_c01=problem["Index01B"] == 0,
        )

    def resolve(self, rows: int, columns: int, batch: int, reduction: int) -> int:
        calculate = _native_calculator()
        if calculate is None:
            raise UnresolvedSplit(
                "Automatic split module not installed. From the TensileLite root, run "
                "cmake -S tensilelite/Kintsugi/native -B build/gsu && cmake --build build/gsu, "
                "then add build/gsu to PYTHONPATH"
            )
        try:
            return calculate(
                rows,
                columns,
                batch,
                reduction,
                tile_rows=self.tile_rows,
                tile_columns=self.tile_columns,
                depth_u=self.depth_u,
                threads=self.threads,
                compute_units=self.compute_units,
                synchronizer=self.synchronizer,
                transpose_c01=self.transpose_c01,
            )
        except (TypeError, ValueError, OverflowError) as error:
            raise UnresolvedSplit(f"Invalid automatic split launch: {error}") from error

    @staticmethod
    def record_changes(changes: dict, stored: int, resolved: int) -> None:
        """Describe the effective launch value, including the workspace predicate."""
        changes["AutoGSU"] = [stored, resolved]
        if "WorkspaceCheck" in changes:
            original, edited = changes["WorkspaceCheck"]
            if original[-1] == stored:
                changes["WorkspaceCheck"] = [[*original[:-1], resolved], edited]


AUTOMATIC_RESOLVERS = {"auto_gsu": AutomaticSplit}
