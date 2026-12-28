# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Scoring on the helper processes of one zero-shot library (``helpers.HelperPool``).

``Synthesis._score`` scores every (kernel, size) pair on its own. ``blocks`` cuts a large
request into blocks of whole kernels, which the helpers and the library's process score with
that method. Rows are stacked in the request's order and the counts each block returns are
summed in block order, so reasons keep the order they first appear in: the result is that of
the request scored in one piece, for any number of helpers.

``Trials`` computes the trial sets of one greedy step of a MAC library's fallback selection
side by side and returns them in the kernels' order, for the caller's ordered scan.
"""

from __future__ import annotations

import dataclasses
import pickle

import numpy as np

from .scoring import runtime_pick

# A request is split only at or above both. Below SPLIT_PAIRS (kernel, size) pairs, sending the
# request costs more than the helpers save. Below SPLIT_SIZES sizes, a kernel's derived state,
# which every helper receives, costs more to send than the kernel's row costs to score.
SPLIT_PAIRS = 4_000
SPLIT_SIZES = 32
# A block: at most BLOCK_PAIRS pairs, at least MIN_BLOCK_PAIRS, and BLOCKS_PER_WORKER blocks
# for each process when the request allows, so the last blocks spread over every process.
BLOCK_PAIRS = 16_000
MIN_BLOCK_PAIRS = 1_000
BLOCKS_PER_WORKER = 4
# What ``Synthesis._score`` reads of its synthesis. A helper's stand-in has these and a scorer.
VIEW = ("arch", "mode", "logic_type", "types", "device", "roofline", "launch")
_PROTOCOL = pickle.HIGHEST_PROTOCOL


def split(synth, certificates, shapes):
    """Whether ``synth`` scores this request in blocks: it has helpers and the request is large."""
    return (
        synth.helpers is not None
        and len(certificates) > 1
        and len(shapes) >= SPLIT_SIZES
        and len(certificates) * len(shapes) >= SPLIT_PAIRS
    )


def block_rows(rows, columns, workers):
    """Kernels per block of a ``rows`` x ``columns`` request shared by ``workers`` processes."""
    pairs = rows * columns // (BLOCKS_PER_WORKER * workers)
    pairs = max(MIN_BLOCK_PAIRS, min(BLOCK_PAIRS, pairs))
    return max(1, min(rows, round(pairs / max(columns, 1))))


def blocks(synth, certificates, shapes):
    """``synth._score(certificates, shapes)`` computed in blocks of kernels by the helpers of
    ``synth`` and by this process: ``(arrays, tallies)``.

    ``_score`` returns arrays with one row per certificate and a tuple of count dictionaries.
    It must depend on ``VIEW`` and its arguments alone and change nothing of its synthesis but
    the scorer's call count, which is added here once every block has answered. A block that
    rebinds an attribute of its synthesis fails the request, in a helper and here; a change
    inside an attribute's value is not detected.
    """
    pool, scorer = synth.helpers, synth.scorer
    size = block_rows(len(certificates), len(shapes), pool.count + 1)
    rows = [(start, start + size) for start in range(0, len(certificates), size)]
    state = (
        type(synth),
        {name: getattr(synth, name) for name in VIEW},
        type(scorer),
        scorer.module_path,
    )
    # A Solution object stays here: scoring reads the derived state.
    kernels = [dataclasses.replace(item, solution=None) for item in certificates]
    pool.install(
        "score",
        _scorer,
        pickle.dumps(state, _PROTOCOL),
        pickle.dumps((kernels, shapes), _PROTOCOL),
    )

    def local(block):
        calls = scorer.calls
        try:
            return _block(synth, certificates[slice(*block)], shapes)
        finally:
            scorer.calls = calls

    found = pool.map("score", rows, local=local)
    scorer.calls += sum(calls for _, _, calls in found)
    arrays = tuple(np.vstack(parts) for parts in zip(*(item[0] for item in found)))
    return arrays, tuple(_summed(parts) for parts in zip(*(item[1] for item in found)))


def _block(synth, certificates, shapes):
    """One block's ``(arrays, tallies, scorer calls)``. RuntimeError if scoring rebound an
    attribute of ``synth``: its value would be that of one block, not of the request."""
    before, calls = dict(vars(synth)), synth.scorer.calls
    arrays, tallies = synth._score(certificates, shapes)
    left = sorted(n for n, value in vars(synth).items() if before.get(n, before) is not value)
    if left:
        raise RuntimeError(f"scoring a block left {', '.join(left)} on its synthesis")
    return arrays, tallies, synth.scorer.calls - calls


def _summed(tallies):
    """One count dictionary from those of successive blocks; keys in first-seen order."""
    total = {}
    for tally in tallies:
        for key, count in tally.items():
            total[key] = total.get(key, 0) + count
    return total


_STAND_IN = [None, None]  # in a helper: the scoring state last received and its stand-in


def _scorer(state, request):
    """In a helper process: the function that scores one block (first row, end row) of a
    request."""
    if _STAND_IN[0] != state:
        _STAND_IN[:] = state, _stand_in(*pickle.loads(state))
    synth = _STAND_IN[1]
    certificates, shapes = pickle.loads(request)
    return lambda rows: _block(synth, certificates[slice(*rows)], shapes)


def _stand_in(cls, view, scorer, module_path):
    """A synthesis that can only score: the owner's ``VIEW`` and a scorer built as
    ``Synthesis`` builds its own, from the same native module."""
    synth = object.__new__(cls)
    vars(synth).update(view, helpers=None)
    synth.scorer = scorer(view["arch"], view["logic_type"])
    if synth.scorer.module_path != module_path:
        raise RuntimeError(
            f"the helper loaded the scorer module {synth.scorer.module_path}, "
            f"its library's process {module_path}"
        )
    return synth


# --- the MAC fallback selection's trials -------------------------------------------------------


def served(order, efficiency, members):
    """The efficiency each size gets from the kernel the runtime launches of ``members``.

    ``order``: ``runtime_pick``'s inputs ``(latency, admitted, intensities, buffer_rank, sizes,
    shapes, occupancy, cus)``; ``efficiency``: kernels x sizes.
    """
    latency, admitted, intensities, buffer_rank, sizes, shapes, occupancy, cus = order
    picks = runtime_pick(
        latency,
        admitted,
        intensities,
        buffer_rank,
        sizes,
        shapes,
        members,
        occupancy=occupancy,
        cus=cus,
    )
    return np.array([efficiency[p, x] if p >= 0 else 0.0 for x, p in enumerate(picks)])


class Trials:
    """The trial sets of one greedy selection under the runtime's fallback order.

    ``pool`` (``helpers.HelperPool`` or None) computes the trials of a large step side by side.
    """

    def __init__(self, pool, order, efficiency):
        self.pool, self.order, self.efficiency = pool, order, efficiency
        self._installed = False

    def served(self, chosen, candidates):
        """``served`` of ``chosen + [candidate]`` for each candidate, in the candidates' order."""
        sizes = self.efficiency.shape[1]
        if self.pool is None or len(candidates) < 2 or len(candidates) * sizes < SPLIT_PAIRS:
            return (served(self.order, self.efficiency, chosen + [c]) for c in candidates)
        if not self._installed:
            self.pool.install(
                "trial", _trials, pickle.dumps((self.order, self.efficiency), _PROTOCOL)
            )
            self._installed = True
        size = block_rows(len(candidates), sizes, self.pool.count + 1)
        blocks = [
            (list(chosen), candidates[start : start + size])
            for start in range(0, len(candidates), size)
        ]
        found = self.pool.map("trial", blocks, local=self._block)
        return [row for block in found for row in block]

    def _block(self, block):
        return _served_block(self.order, self.efficiency, block)


def _served_block(order, efficiency, block):
    chosen, candidates = block
    return [served(order, efficiency, chosen + [candidate]) for candidate in candidates]


def _trials(inputs):
    """In a helper process: the function that computes one block of a step's trials."""
    order, efficiency = pickle.loads(inputs)
    return lambda block: _served_block(order, efficiency, block)
