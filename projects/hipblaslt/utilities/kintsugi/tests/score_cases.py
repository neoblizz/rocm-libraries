# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What scoring-helper tests run in their helpers: a synthesis whose scorer is arithmetic.

A spawned helper imports this module by name, so everything a test's helpers need lives here.
"""

import multiprocessing
import os
import threading
import time

import numpy as np
from kintsugi.advisor.zeroshot import oracle as oracle_module
from kintsugi.advisor.zeroshot import score_helpers, synth

DIE, BOOM = 97, 98  # tiles that kill a helper and raise in one


def in_helper():
    return multiprocessing.parent_process() is not None


class StubScorer:
    """Latency by arithmetic on a kernel's tile and a size: no native module.

    Some pairs are refused, and which reasons a kernel meets depends on its tile, so later
    kernels of a request bring reasons the earlier ones did not. Low tiles answer last.
    """

    module_path = "the stub scorer"
    compute_units = 8

    def __init__(self, arch, problem_type):
        self.arch, self.problem_type, self.calls = arch, problem_type, 0

    def matrix(self, solutions, shapes, require_known=False):
        out = np.full((len(solutions), len(shapes)), np.inf)
        reasons = {}
        for row, solution in enumerate(solutions):
            tile = solution["Tile"]
            if in_helper() and tile == DIE:
                os._exit(3)
            if in_helper() and tile == BOOM:
                raise RuntimeError("boom")
            time.sleep(0.004 if tile < 4 else 0.0)
            for column, shape in enumerate(shapes):
                self.calls += 1
                if (tile * 7 + shape["m"]) % 11 < 3:
                    why = f"tile class {tile % 5} does not fit"
                    reasons[why] = reasons.get(why, 0) + 1
                elif require_known and (tile + shape["k"]) % 13 == 0:
                    reasons["unknown"] = reasons.get("unknown", 0) + 1
                else:
                    out[row, column] = (tile + 1) * 0.37 + shape["m"] / (shape["k"] + tile)
        return out, reasons


class StubSynthesis(synth.Synthesis):
    """A synthesis with only what scoring and the fallback selection read: no generator."""

    def __init__(self, pool=None):
        self.arch, self.mode, self.logic_type = "stub", "mi", {"Type": "stub"}
        self.types = self.device = self.roofline = None
        self.scorer = StubScorer(self.arch, self.logic_type)
        self.refusals = {"refused before scoring": 2}
        self.helpers = pool

    def _utility(self, certificates, shapes):
        """The shape of ``Synthesis._utility`` on the stub scorer."""
        if score_helpers.split(self, certificates, shapes):
            return score_helpers.utility(self, "_utility", certificates, shapes)
        solutions = [self._stored(item) for item in certificates]
        admitted = np.array(
            [[(s["Tile"] + shape["n"]) % 4 != 0 for shape in shapes] for s in solutions], dtype=bool
        )
        latency, reasons = self.scorer.matrix(solutions, shapes, require_known=True)
        for why, count in reasons.items():
            self.refusals[f"origami: {why}"] = self.refusals.get(f"origami: {why}", 0) + count
        ideal = np.array([shape["ideal_us"] for shape in shapes])
        utility = np.where(admitted & np.isfinite(latency), ideal[None, :] / latency, 0.0)
        return latency, admitted, utility

    def _keeps(self, certificates, shapes):
        """A scoring method that also leaves an array of the request on its synthesis."""
        if score_helpers.split(self, certificates, shapes):
            return score_helpers.utility(self, "_keeps", certificates, shapes)
        latency, _ = self.scorer.matrix([self._stored(item) for item in certificates], shapes)
        self.last_latency = latency
        return (latency,)


def kernels(tiles):
    """Legal certificates with the given tiles; their Solution objects cannot be pickled."""
    return [
        oracle_module.Certificate(
            {"x": index},
            True,
            [],
            {"Tile": tile, "MacroTile0": 16 * (1 + tile % 4), "MacroTile1": 32, "DepthU": 64},
            threading.Lock(),
            f"digest-{index}",
        )
        for index, tile in enumerate(tiles)
    ]


def sizes(count, offset=0):
    return [
        {
            "m": 3 + offset + 5 * index,
            "n": 1 + (index * 7) % 23,
            "k": 2 + (index * 3 + offset) % 17,
            "batch": 1,
            "ideal_us": 1.0 + index / 8,
        }
        for index in range(count)
    ]
