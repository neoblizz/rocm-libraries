# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Scoring on the helper processes of one zero-shot library (``helpers.HelperPool``).

``Synthesis._utility`` scores kernels at sizes one (kernel, size) pair at a time, and no pair
depends on another. A request of at least ``SPLIT_PAIRS`` pairs is cut into blocks of whole
kernels (rows of the result). The helpers and the library's own process score the blocks with
the same method, and the rows are stacked in the request's order. What the method changes
besides its arrays (the refusal counts and the scorer's call count) comes back with each block
and is applied by the library's process in block order. The arrays, the counters and the order
in which refusal reasons first appear are therefore those of the request scored in one piece,
for any number of helpers.

What the blocks of a request share (the sizes, the kernels' derived states and the scoring
state of the synthesis) is sent to each helper once per request. A block is two row numbers,
so the pool can queue blocks ahead and bounds the blocks in flight at two per helper.

A MAC library's fallback selection compares one trial set per open kernel in each greedy step
(``Trials``): the trials of a step are computed side by side and handed back in the kernels'
order, so the scan that picks the step's kernel is unchanged.
"""

from __future__ import annotations

import dataclasses
import pickle

import numpy as np

from .scoring import runtime_pick

# A request of fewer (kernel, size) pairs, or a greedy step of fewer (trial, size) pairs, stays
# in the library's process. Measured with 1, 3 and 7 helpers on one MI and one MAC library (8
# and 11 microseconds a pair in process, 3 to 7 a trial pair): helpers were faster for every
# request from 3,000 pairs up and slower below 1,000, where sending the request's sizes and
# kernels (about a millisecond) is not paid back.
SPLIT_PAIRS = 4_000
# A block is about this many pairs, less when that leaves a worker fewer than BLOCKS_PER_WORKER.
BLOCK_PAIRS = 16_000
MIN_BLOCK_PAIRS = 1_000
BLOCKS_PER_WORKER = 4
# What a scoring method reads of its synthesis. A helper's stand-in has these and a scorer.
VIEW = ("arch", "mode", "logic_type", "types", "device", "roofline")
_PROTOCOL = pickle.HIGHEST_PROTOCOL


def split(synth, certificates, shapes):
    """Whether ``synth`` scores this request in blocks: it has helpers and the request is large."""
    return (
        synth.helpers is not None
        and len(certificates) > 1
        and len(certificates) * len(shapes) >= SPLIT_PAIRS
    )


def block_rows(rows, columns, workers):
    """Kernels per block of a ``rows`` x ``columns`` request shared by ``workers`` processes."""
    pairs = rows * columns // (BLOCKS_PER_WORKER * workers)
    pairs = max(MIN_BLOCK_PAIRS, min(BLOCK_PAIRS, pairs))
    return max(1, min(rows, round(pairs / max(columns, 1))))


def utility(synth, method, certificates, shapes):
    """``getattr(synth, method)(certificates, shapes)`` computed in row blocks by the helpers of
    ``synth`` and by this process.

    ``method`` returns a tuple of arrays with one row per certificate. It may count refusals in
    ``synth.refusals`` and calls in ``synth.scorer.calls``. It must read nothing of ``synth``
    beyond ``VIEW``, its scorer and its other methods, and leave nothing else on it: a helper
    fails the request otherwise, because only the arrays and the two counts come back.
    """
    pool, scorer = synth.helpers, synth.scorer
    size = block_rows(len(certificates), len(shapes), pool.count + 1)
    blocks = [(start, start + size) for start in range(0, len(certificates), size)]
    state = (
        type(synth),
        {name: getattr(synth, name) for name in VIEW},
        type(scorer),
        scorer.module_path,
    )
    # A Solution object stays here: a method scores the derived state.
    kernels = [dataclasses.replace(item, solution=None) for item in certificates]
    pool.install(
        "score",
        _scorer,
        pickle.dumps(state, _PROTOCOL),
        method,
        pickle.dumps((kernels, shapes), _PROTOCOL),
    )

    def local(block):
        kept = synth.helpers, synth.refusals
        synth.helpers, synth.refusals = None, {}
        try:
            return getattr(synth, method)(certificates[slice(*block)], shapes), synth.refusals, 0
        finally:
            synth.helpers, synth.refusals = kept

    found = pool.map("score", blocks, local=local)
    for _, refusals, calls in found:
        for why, count in refusals.items():
            synth.refusals[why] = synth.refusals.get(why, 0) + count
        scorer.calls += calls
    return tuple(np.vstack(parts) for parts in zip(*(arrays for arrays, _, _ in found)))


_STAND_IN = [None, None]  # in a helper: the scoring state last received and its stand-in


def _scorer(state, method, request):
    """In a helper process: the function that scores one block (first row, end row) of a
    request and returns ``(arrays, refusals, scorer calls)``."""
    if _STAND_IN[0] != state:
        _STAND_IN[:] = state, _stand_in(*pickle.loads(state))
    synth = _STAND_IN[1]
    certificates, shapes = pickle.loads(request)
    score = getattr(synth, method)

    def block(rows):
        synth.refusals = {}
        before, calls = dict(vars(synth)), synth.scorer.calls
        arrays = score(certificates[slice(*rows)], shapes)
        left = sorted(n for n, value in vars(synth).items() if before.get(n, before) is not value)
        if left:
            raise RuntimeError(f"{method} left {', '.join(left)} on its synthesis")
        return arrays, synth.refusals, synth.scorer.calls - calls

    return block


def _stand_in(cls, view, scorer, module_path):
    """A synthesis that can only score: the owner's ``VIEW`` and a scorer built as
    ``Synthesis`` builds its own, from the same native module."""
    synth = object.__new__(cls)
    vars(synth).update(view, helpers=None, refusals={})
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
