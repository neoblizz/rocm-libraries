# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Origami's ranking latency of a kernel at a size, as the hipBLASLt runtime computes it.

At run time an Origami (Prediction) library ranks its kernels with ``origami::rank_configs``:
each kernel's latency from ``compute_total_latency``, kernels whose tile does not fit or that
the model rejects listed after the others by tile arithmetic intensity, and the first kernel in
that order whose size predicates admit the problem is launched. ``RuntimeScorer`` computes the
same latency in-process with the ``rank_latency`` entry of the scorer's native module (built
with ``origami-score``), and ``runtime_pick`` replays the runtime's order, so that a library
chosen here is the library the runtime will select from in the same way.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import math
import os
import shutil
from pathlib import Path

import numpy as np

# The binding generation the synthesis needs: runtime config, runtime hardware and rank_order.
RANK_PARITY = 2

ACCUMULATION = {
    None: 0,
    "None": 0,
    "SingleBuffer": 1,
    "MultipleBuffer": 2,
    "MultipleBufferSingleKernel": 3,
    "PartialsBuffer": 4,
}


def native_module(executable=None):
    """The ``_origami_edit_delta`` module beside the ``origami-score`` executable.

    Raises ValueError when the executable or a module with ``rank_latency`` is missing.
    """
    name = executable or os.environ.get("KINTSUGI_SCORER", "origami-score")
    found = shutil.which(name)
    if not found:
        raise ValueError(f"{name} is not installed: build origami-score and set KINTSUGI_SCORER")
    directory = Path(found).resolve().parent
    candidates = sorted(directory.glob("_origami_edit_delta*.so"))
    if not candidates:
        raise ValueError(f"no _origami_edit_delta module beside {found}")
    loader = importlib.machinery.ExtensionFileLoader("_origami_edit_delta", str(candidates[0]))
    spec = importlib.util.spec_from_file_location(
        "_origami_edit_delta", str(candidates[0]), loader=loader
    )
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    if getattr(module, "RANK_PARITY", 0) < RANK_PARITY or not hasattr(module, "rank_order"):
        raise ValueError(
            f"{candidates[0]} predates the runtime-parity rank_latency/rank_order bindings: "
            "rebuild origami-score from shared/origami"
        )
    return module, str(candidates[0])


def probe_native(executable=None, *, arch):
    """Whether the scorer's native module can serve zero-shot synthesis on ``arch``, by calling it.

    Returns ``{"available", "module", "detail", "runtime_profile"}``. Presence of the executable
    is not enough: an older module lacks the runtime-parity entry points, and that is reported as
    unavailable. ``runtime_profile`` is what the module reports about its device profile for
    ``arch`` (``runtime_profile_source``), else ``unknown``; it is never inferred from the name.
    """
    try:
        module, path = native_module(executable)
        result = module.rank_latency(
            arch,
            {"DataType": 4, "DestDataType": 4, "ComputeDataType": 0},
            {
                "MacroTile0": 64,
                "MacroTile1": 64,
                "DepthU": 32,
                "MatrixInstruction": [16, 16, 16, 1],
                "GlobalReadVectorWidthA": 8,
                "GlobalReadVectorWidthB": 8,
                "StoreVectorWidth": 4,
                "VectorWidthA": 1,
                "VectorWidthB": 1,
                "WavefrontSize": 32,
                "MIWaveGroup": [2, 2],
                "PrefetchGlobalRead": 2,
                "CUOccupancy": 1,
                "WorkGroupMapping": 8,
                "CUCount": None,
            },
            {"m": 1024, "n": 1024, "k": 1024, "batch": 1},
        )
    except Exception as error:  # noqa: BLE001 - reported, never raised
        return {
            "available": False,
            "module": None,
            "detail": str(error),
            "runtime_profile": {"status": "unknown", "detail": "no scorer module"},
        }
    ok = result.get("status") == "ok" and "mi_known" in result
    return {
        "available": bool(ok),
        "module": path,
        "detail": "" if ok else f"rank_latency probe returned {result}",
        "runtime_profile": runtime_profile(module, arch),
    }


def runtime_profile(module, arch):
    """``{"status": "reported", "source": ...}`` if the module says which device profile it uses
    for ``arch`` (exact or nominal), else ``{"status": "unknown"}``."""
    report = getattr(module, "runtime_profile_source", None)
    if report is None:
        return {"status": "unknown", "detail": "the scorer does not report its profile source"}
    try:
        source = report(arch)
    except Exception as error:  # noqa: BLE001 - reported, never raised
        return {"status": "unknown", "detail": f"runtime_profile_source failed: {error}"}
    return {"status": "reported", "source": str(source)}


def runtime_fields(solution):
    """The solution's fields as the runtime's makeOrigamiConfig reads them."""
    from tensilelite.ExecutionPolicy import hasDynamicAssignment, hasHybridAssignment, isStreamK

    fields = dict(solution)
    try:
        stream = isStreamK(fields)
        fields["StreamK"] = (
            (4 if hasDynamicAssignment(fields) else 5 if hasHybridAssignment(fields) else 3)
            if stream
            else 0
        )
    except (KeyError, TypeError, ValueError):
        fields["StreamK"] = 0
    fields["_GlobalAccumulation"] = ACCUMULATION.get(fields.get("_GlobalAccumulation"), 0)
    support = fields.get("InternalSupportParams") or {}
    fields["_PerTileExtraIters"] = int(bool(support.get("SupportStreamKPerTileExtraIters", False)))
    return fields


def tile_intensity(solution):
    """The arithmetic intensity of a kernel's macro tile, as rank_configs breaks ties with it."""
    m, n, k = solution["MacroTile0"], solution["MacroTile1"], solution["DepthU"]
    traffic = m * k + n * k + m * n
    return 2.0 * m * n * k / traffic if traffic else 0.0


class RuntimeScorer:
    """Score kernels at sizes with the runtime's Origami ranking latency."""

    def __init__(self, arch, problem_type, executable=None):
        self.arch = arch
        self.problem_type = problem_type
        self.native, self.module_path = native_module(executable)
        self.calls = 0
        self._compute_units = None

    @property
    def compute_units(self):
        """The CU count of the scorer's hardware profile of the arch.

        ``rank_configs`` divides the tile grid by it in its last tie-break. A logic file's
        ``CUCount`` never replaces it: the scorer refuses a file whose count differs.
        """
        if self._compute_units is None:
            self._compute_units = int(self.native.hardware_profile(self.arch)["N_CU"])
        return self._compute_units

    def probe(self, solution, shape):
        """The native result: ``status``, ``us``, ``detail`` and ``mi_known``."""
        self.calls += 1
        return self.native.rank_latency(self.arch, self.problem_type, solution, shape)

    def latency(self, solution, shape):
        """``(microseconds, None)`` or ``(None, reason)``."""
        self.calls += 1
        result = self.native.rank_latency(self.arch, self.problem_type, solution, shape)
        if result["status"] == "ok":
            return result["us"], None
        return None, result["detail"] or result["status"]

    def matrix(self, solutions, shapes, require_known=False):
        """Latency array (kernels x sizes), ``inf`` where the model rejects; and the reasons.

        With ``require_known`` a latency computed for a matrix instruction the hardware profile
        does not know (a placeholder cost) is treated as no score.
        """
        prepared = [runtime_fields(solution) for solution in solutions]
        out = np.full((len(prepared), len(shapes)), np.inf)
        reasons = {}
        for row, solution in enumerate(prepared):
            for column, shape in enumerate(shapes):
                self.calls += 1
                result = self.native.rank_latency(self.arch, self.problem_type, solution, shape)
                if result["status"] != "ok":
                    why = result["detail"] or result["status"]
                elif require_known and not result.get("mi_known"):
                    why = "matrix instruction unknown to the hardware profile"
                else:
                    out[row, column] = result["us"]
                    continue
                reasons[why] = reasons.get(why, 0) + 1
        return out, reasons

    def native_order(self, solutions, shape):
        """origami::rank_configs' own order of ``solutions`` at ``shape`` (indexes)."""
        prepared = [runtime_fields(solution) for solution in solutions]
        return [
            int(item[0])
            for item in self.native.rank_order(self.arch, self.problem_type, prepared, shape)
        ]


def admits(solutions, shapes, problem_type):
    """Boolean array: the kernel's own size predicates admit the size (advisor models)."""
    from tensilelite.ExecutionPolicy import isStreamK

    from ..models import Types, not_applicable

    types = Types.of(problem_type)
    out = np.zeros((len(solutions), len(shapes)), dtype=bool)
    for row, solution in enumerate(solutions):
        try:
            stream = bool(isStreamK(solution))
        except (KeyError, TypeError, ValueError):
            stream = False
        for column, shape in enumerate(shapes):
            out[row, column] = (
                not_applicable(solution, shape, types, problem_type, stream_k=stream) is None
            )
    return out


def runtime_order(latency_column, intensities, buffer_rank, sizes, problem, occupancy=None, *, cus):
    """The order ``rank_configs_analytical`` lists kernels in for one problem (indexes).

    Scored kernels by latency, ties (equal within 1e-9) by buffer preference, tile arithmetic
    intensity, the problem's long dimension, the larger tile and, for identical tiles, the
    occupancy closest to the grid's waves per CU; then rejected kernels by tile arithmetic
    intensity, stable in library order. ``cus`` is the CU count of the scorer's hardware
    profile (``RuntimeScorer.compute_units``); it has no default, so no caller ranks for
    another device's count.
    """
    m, n = problem["m"], problem["n"]
    valid = [index for index, value in enumerate(latency_column) if math.isfinite(value)]
    invalid = [index for index, value in enumerate(latency_column) if not math.isfinite(value)]
    if not valid:
        valid, invalid = invalid, []
        latencies = {index: float("inf") for index in valid}
    else:
        latencies = {index: float(latency_column[index]) for index in valid}
    valid.sort(key=lambda index: latencies[index])
    if len(valid) > 1:
        best = latencies[valid[0]]
        tied = [
            index
            for index in valid
            if latencies[index] == best or abs(latencies[index] - best) < 1e-9
        ]
        rest = valid[len(tied) :]

        def dimension(index):
            mt_m, mt_n, mt_k = sizes[index]
            if m > n:
                return (-mt_m, -mt_n)
            if n > m:
                return (-mt_n, -mt_m)
            return (0, 0)

        tied.sort(key=lambda index: buffer_rank[index])
        tied.sort(key=lambda index: -intensities[index])
        if len(tied) > 1:
            top = intensities[tied[0]]
            same = [index for index in tied if abs(intensities[index] - top) < 1e-6]
            others = tied[len(same) :]
            # The dimension sort, then the final larger-tile sort that decides all but exact
            # macro-tile ties (rank_configs_analytical applies them in this order).
            same.sort(key=dimension)

            def occupancy_fit(index):
                # Bit-identical macro tiles: the occupancy closest to the grid's waves per CU.
                if occupancy is None:
                    return 0.0
                mt_m, mt_n, _ = sizes[index]
                tiles = (
                    -(-m // max(mt_m, 1)) * -(-n // max(mt_n, 1)) * max(problem.get("batch", 1), 1)
                )
                need = min(max(math.ceil(tiles / max(cus, 1)), 1.0), 4.0)
                return abs(max(occupancy[index], 1) - need)

            same.sort(
                key=lambda index: (
                    -sizes[index][0],
                    -sizes[index][1],
                    -sizes[index][2],
                    occupancy_fit(index),
                )
            )
            tied = same + others
        valid = tied + rest
    invalid.sort(key=lambda index: -intensities[index])
    return valid + invalid


def runtime_pick(
    latency, admitted, intensities, buffer_rank, sizes, shapes, members, occupancy=None, *, cus
):
    """For each size, the kernel of ``members`` the runtime launches (or -1).

    ``cus``: see ``runtime_order``.
    """
    members = list(members)
    sub_occupancy = None if occupancy is None else [occupancy[k] for k in members]
    picks = np.full(len(shapes), -1, dtype=int)
    if not members:
        return picks
    sub_intensity = [intensities[k] for k in members]
    sub_buffer = [buffer_rank[k] for k in members]
    sub_sizes = [sizes[k] for k in members]
    for column, shape in enumerate(shapes):
        order = runtime_order(
            latency[members, column],
            sub_intensity,
            sub_buffer,
            sub_sizes,
            shape,
            sub_occupancy,
            cus=cus,
        )
        for position in order:
            kernel = members[position]
            if admitted[kernel, column]:
                picks[column] = kernel
                break
    return picks
