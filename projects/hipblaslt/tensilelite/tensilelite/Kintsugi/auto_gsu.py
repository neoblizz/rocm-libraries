# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Resolve the unoverridden split of an ordinary exact-key GEMM on CPU.

Sources relative to projects/hipblaslt/tensilelite at 04ea93860a3:
* src/ContractionSolution.cpp:1815-1843: -1 sentinel, uint32_t, minimum 1,
  CU limit and K/DepthU/3.0. Lines 1845-1854: workgroup and K limits.
* src/ContractionSolution.cpp:1862-1874: accumulation 3 uses the whole
  non-grouped buffer. include/Tensile/ContractionSolution.hpp:106,113
  define GsuSynchronizerElements and SynchronizerGroupedSlots.
* src/ContractionSolution.cpp:1876-1886: uint32_t grid and final clamp.
* From repo root, shared/origami/edit_delta/bindings.cpp:17-18,159-161
  binds the offline gfx942 profile and checks the logic's CU restriction.
"""

from __future__ import annotations

from ctypes import c_float
from dataclasses import dataclass
from math import ceil, prod

from ..Contractions import SizeMapping
from ..SolutionStructs.Solution import Solution

_CU_COUNTS = {"gfx942": 304}
_UINT32_MAX = (1 << 32) - 1
_MAX_WORKGROUP_NUMBER = 16777216
_GSU_SYNCHRONIZER_CAPACITY = 409600 * 16


def _float_div(numerator, denominator) -> float:
    """The C++ divisions round each float operand and result, not just the final floor."""
    return c_float(c_float(numerator).value / c_float(denominator).value).value


@dataclass(frozen=True)
class AutoGSU:
    """Launch inputs invariant across exact rows of one supported automatic incumbent."""

    mt0: int
    mt1: int
    depth_u: int
    threads: int
    compute_units: int
    synchronizer_per_wg: int | None = None
    transpose_c01: bool = False

    @classmethod
    def bind(cls, solution: Solution, arch: str) -> AutoGSU | None:
        """Use the serializer's mapping, including the derived MBSK size, not YAML guesses."""
        units = _CU_COUNTS.get(arch)
        restriction = solution.get("CUCount")
        if units is None or solution["GlobalSplitU"] != -1:
            return None
        if restriction is not None and (type(restriction) is not int or restriction != units):
            return None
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
            return None
        try:
            mapping = SizeMapping.FromOriginalState(solution.getAttributes())
        except (KeyError, IndexError, TypeError, ValueError, ArithmeticError):
            return None
        if mapping.tileProcessingStrategy != "None" or mapping.packBatchDims != 0:
            return None
        mt0, mt1 = mapping.macroTile[:2]
        sync = None
        if mapping.globalAccumulation == 3:
            sync = mapping.synchronizerSizePerWG
            if type(sync) is not int or sync <= 0:
                return None
        if not isinstance(mapping.workGroup, (list, tuple)) or len(mapping.workGroup) != 3:
            return None
        sizes = (mt0, mt1, mapping.depthU, *mapping.workGroup)
        if not all(type(dim) is int and 0 < dim <= _UINT32_MAX for dim in sizes):
            return None
        threads = prod(mapping.workGroup)
        if threads > _UINT32_MAX:
            return None
        return cls(mt0, mt1, mapping.depthU, threads, units, sync, problem["Index01B"] == 0)

    def _tiles(self, free_x: int, free_y: int, batch: int) -> int:
        groups_x = (free_x + self.mt0 - 1) // self.mt0
        groups_y = (free_y + self.mt1 - 1) // self.mt1
        return (groups_x * groups_y * batch) & _UINT32_MAX

    def resolve(self, dim_m: int, dim_n: int, batch: int, dim_k: int) -> int | None:
        """Port calculateAutoGSU for a single free index per operand and one batch.

        src/ContractionSolution.cpp:1430-1462 folds batch into Z and swaps X/Y
        for transposeC01 (src/ContractionProblem.cpp:1122-1129). The static
        getNumTiles(mapping, 1) at :830-860 does neither: multiply by B once.
        packBatchDims is 0 in tensilelite/Contractions.py:1153 and
        src/msgpack/SolutionState.cpp:1687. CeilDivide: include/Tensile/Utils.hpp:125.
        """
        if not all(0 <= dim <= _UINT32_MAX for dim in (dim_m, dim_n, batch, dim_k)):
            return None
        tiles = self._tiles(dim_m, dim_n, batch)
        groups = self._tiles(dim_n, dim_m, batch) if self.transpose_c01 else tiles
        if groups == 0:
            return 1

        cu_limit = max(1, self.compute_units // groups)
        loops = _float_div(dim_k, self.depth_u)
        split = min(cu_limit, max(1, int(loops / 3.0)))
        if split > 1:
            limit = _float_div(_MAX_WORKGROUP_NUMBER, ceil(_float_div(dim_m, self.mt0)))
            limit = _float_div(limit, ceil(_float_div(dim_n, self.mt1)))
            split = min(split, int(_float_div(limit, batch)))
        if split > 1:
            split = min(split, ceil(loops))

        if split > 1 and self.synchronizer_per_wg is not None:
            usage = (self.synchronizer_per_wg * tiles) & _UINT32_MAX
            if usage > _GSU_SYNCHRONIZER_CAPACITY:
                split = 1

        if not tiles or dim_m + self.mt0 - 1 > _UINT32_MAX or dim_n + self.mt1 - 1 > _UINT32_MAX:
            return None
        grid_limit = (_UINT32_MAX // self.threads) // tiles
        return max(1, min(split, grid_limit))
