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
    if not hasattr(module, "rank_latency"):
        raise ValueError(
            f"{candidates[0]} predates rank_latency: rebuild origami-score from shared/origami"
        )
    return module, str(candidates[0])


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

    def matrix(self, solutions, shapes):
        """Latency array (kernels x sizes), ``inf`` where the model rejects; and the reasons."""
        prepared = [runtime_fields(solution) for solution in solutions]
        out = np.full((len(prepared), len(shapes)), np.inf)
        reasons = {}
        for row, solution in enumerate(prepared):
            for column, shape in enumerate(shapes):
                value, why = self.latency(solution, shape)
                if value is None:
                    reasons[why] = reasons.get(why, 0) + 1
                else:
                    out[row, column] = value
        return out, reasons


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


def runtime_order(latency_column, intensities, buffer_rank, sizes, problem):
    """The order ``rank_configs_analytical`` lists kernels in for one problem (indexes).

    Scored kernels by latency, ties (equal within 1e-9) by buffer preference, tile arithmetic
    intensity, the problem's long dimension and the larger tile; then rejected kernels by tile
    arithmetic intensity, stable in library order.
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
            same.sort(key=lambda index: (-sizes[index][0], -sizes[index][1], -sizes[index][2]))
            tied = same + others
        valid = tied + rest
    invalid.sort(key=lambda index: -intensities[index])
    return valid + invalid


def runtime_pick(latency, admitted, intensities, buffer_rank, sizes, shapes, members):
    """For each size, the kernel of ``members`` the runtime launches (or -1)."""
    members = list(members)
    picks = np.full(len(shapes), -1, dtype=int)
    if not members:
        return picks
    sub_intensity = [intensities[k] for k in members]
    sub_buffer = [buffer_rank[k] for k in members]
    sub_sizes = [sizes[k] for k in members]
    for column, shape in enumerate(shapes):
        order = runtime_order(latency[members, column], sub_intensity, sub_buffer, sub_sizes, shape)
        for position in order:
            kernel = members[position]
            if admitted[kernel, column]:
                picks[column] = kernel
                break
    return picks
