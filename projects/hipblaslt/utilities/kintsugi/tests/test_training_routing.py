# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The training replay of a library routed by arithmetic-intensity bands, on the CPU with fakes.

A vector (MAC) library may carry one arithmetic-intensity band per kernel. The emitted kernels
admit a size only inside their band, so the replay that certifies the training sizes has to
dispatch by the bands as well.
"""

import types

import numpy as np
from kintsugi.advisor import models
from kintsugi.advisor.zeroshot import select, synth

CUS = 304
REGIME = "balanced/compute/saturated"
# Cubes of these sides: the arithmetic intensity grows with the side.
LOW, HIGH = (8, 16, 32, 64), (128, 256, 512, 1024)
SPLIT = 100  # between the low and the high sides
# Kernel rows. The frontier leaves row 0 out, so a row is not its position in the frontier.
WIDE, SMALL = 1, 2
FRONTIER = [WIDE, SMALL]


def _sizes(sides, stratum="sobol"):
    return [
        {"m": side, "n": side, "k": side, "batch": 1, "stratum": stratum, "regime": REGIME}
        for side in sides
    ]


def _kernel(tile, depth, low):
    """A vector kernel that is efficient at the low sides (``low``) or at the high ones."""
    state = {"MacroTile0": tile, "MacroTile1": tile, "DepthU": depth}
    return types.SimpleNamespace(state=state, low=low)


def _model(kernels, sizes):
    """``Synthesis._utility`` of the fake kernels: no Origami score, every size admitted."""
    utility = np.array(
        [
            [1.0 if kernel.low == (size["m"] < SPLIT) else 0.4 for size in sizes]
            for kernel in kernels
        ]
    )
    return np.full(utility.shape, np.inf), np.ones(utility.shape, dtype=bool), utility


def _picks(search):
    """A stand-in for the scorer's pick, in the order ``rank_configs`` lists kernels: scored
    ones by latency (``search.lat`` at the training sizes), then the unscored by descending
    tile arithmetic intensity. The pick is the first member the size admits."""

    def intensity(state):
        m, n, k = state["MacroTile0"], state["MacroTile1"], state["DepthU"]
        return 2 * m * n * k / (m * k + n * k + m * n)

    def picks(solutions, shapes, admitted, members=None):
        members = range(len(solutions)) if members is None else list(members)
        scored = search.lat[FRONTIER] if len(shapes) == search.lat.shape[1] else None
        out = []
        for x in range(len(shapes)):
            order = sorted(
                members,
                key=lambda row: (
                    np.inf if scored is None else scored[row, x],
                    -intensity(solutions[row]),
                ),
            )
            out.append(next((row for row in order if admitted[row][x]), -1))
        return np.array(out)

    return picks


def _search():
    """A vector-kernel Synthesis without TensileLite or a scorer, scored on the training sizes.

    The wide kernel has the higher tile intensity, so without bands the runtime's fallback order
    launches it wherever it is admitted.
    """
    search = object.__new__(synth.Synthesis)
    search.mode = "mac"
    search.targets = dict(synth.DEFAULT_TARGETS)
    search.types = models.Types("S", "S", "S", "S")
    search.scorer = types.SimpleNamespace(compute_units=CUS, picks=_picks(search))
    search.kernels = [_kernel(64, 16, True), _kernel(128, 32, False), _kernel(32, 8, True)]
    search.train = _sizes(LOW + HIGH)
    search.heldout, search.final_test = [], []
    search.validation = _sizes((12, 24, 48, 192, 384, 768), "validation")
    search.lat, search.adm, search.util = _model(search.kernels, search.train)
    search._utility = _model
    search.bands = {}
    search._validation_cache = (None, None)
    search._fallback_local = []
    search.last_unserved = search.last_missing_scores = 0
    search.last_unscored = np.zeros(0, dtype=bool)
    return search


def _edge(search):
    """An intensity between the low and the high training sizes."""
    low, high = search.intensity(_sizes((LOW[-1], HIGH[0])))
    return float(np.sqrt(low * high))


def _train_summary(search, f, servable):
    return select.stats(f[servable], [s["regime"] for s, ok in zip(search.train, servable) if ok])


def _verdict(search, train):
    clean = select.stats(np.ones(len(search.train)), [REGIME] * len(search.train))
    return select.certificate_verdict(
        train=train, heldout=clean, targets=search.targets, uncovered={}, holes_above_target=0
    )


def test_the_training_replay_dispatches_by_the_routing_bands():
    search = _search()
    edge = _edge(search)
    search.bands = {SMALL: (-1, edge), WIDE: (edge, -1)}
    f, servable, picks = search.dispatched_train([WIDE, SMALL], FRONTIER)
    # positions in the frontier: each size goes to its band's kernel, the best one there
    assert picks.tolist() == [1] * len(LOW) + [0] * len(HIGH)
    assert servable.all() and f.tolist() == [1.0] * len(search.train)
    assert search.adm.all()  # the bands narrow the replay's copy, not the stored admission
    # Without the band mask the replay would launch the wide kernel at every size (regret 0.6 at
    # the low ones) and fail a certificate that the emitted library meets.
    assert _verdict(search, _train_summary(search, f, servable))["passes"]


def test_without_bands_the_training_replay_keeps_the_fallback_order():
    search = _search()
    f, servable, picks = search.dispatched_train([WIDE, SMALL], FRONTIER)
    assert picks.tolist() == [0] * len(search.train)
    assert f.tolist() == [0.4] * len(LOW) + [1.0] * len(HIGH)
    verdict = _verdict(search, _train_summary(search, f, servable))
    assert not verdict["passes"] and any(r.startswith("train: ") for r in verdict["reasons"])


def test_a_training_size_refused_by_its_band_kernel_is_served_by_nothing():
    search = _search()
    edge = _edge(search)
    search.bands = {SMALL: (-1, edge), WIDE: (edge, -1)}
    # The wide kernel is the best one everywhere, and the small kernel's size predicates refuse
    # the first size: the runtime finds no kernel there, since the wide one is out of its band.
    search.util[WIDE, :] = 1.0
    search.util[SMALL, :] = 0.98
    search.adm[SMALL, 0] = False
    search.util[SMALL, 0] = 0.0
    f, servable, picks = search.dispatched_train([WIDE, SMALL], FRONTIER)
    assert picks.tolist() == [-1] + [1] * (len(LOW) - 1) + [0] * len(HIGH)
    assert servable.all() and f[0] == 0.0
    assert f[1 : len(LOW)].tolist() == [0.98] * (len(LOW) - 1)
    # Without the band mask the replay would launch the wide kernel everywhere at regret 0 and pass.
    verdict = _verdict(search, _train_summary(search, f, servable))
    assert not verdict["passes"] and any(r.startswith("train: ") for r in verdict["reasons"])


def test_a_model_score_does_not_route_a_size_out_of_its_band():
    search = _search()
    edge = _edge(search)
    # Origami scores the small kernel at the last size, so the runtime ranks it first there.
    search.lat[SMALL, -1] = 5.0
    _, _, picks = search.dispatched_train([WIDE, SMALL], FRONTIER)
    assert picks.tolist() == [0] * (len(search.train) - 1) + [1]
    search.bands = {SMALL: (-1, edge), WIDE: (edge, -1)}
    _, _, picks = search.dispatched_train([WIDE, SMALL], FRONTIER)
    assert picks.tolist() == [1] * len(LOW) + [0] * len(HIGH)


def test_the_rows_may_come_in_any_order_and_as_an_iterator():
    search = _search()
    edge = _edge(search)
    search.bands = {SMALL: (-1, edge), WIDE: (edge, -1)}
    f, servable, picks = search.dispatched_train([WIDE, SMALL], FRONTIER)
    for rows in ([SMALL, WIDE], iter((WIDE, SMALL)), (row for row in (SMALL, WIDE))):
        again = search.dispatched_train(rows, FRONTIER)
        assert again[2].tolist() == picks.tolist()
        assert again[0].tolist() == f.tolist() and again[1].tolist() == servable.tolist()


def test_the_training_replay_agrees_with_the_replay_of_other_sizes():
    search = _search()
    edge = _edge(search)
    search.bands = {SMALL: (-1, edge), WIDE: (edge, -1)}
    search.util[SMALL, len(LOW) :] = 0.7
    search.adm[SMALL, 1] = False
    search.util[SMALL, 1] = 0.0
    stored = (search.lat[FRONTIER], search.adm[FRONTIER], search.util[FRONTIER])
    search._utility = lambda certificates, sizes: stored
    f, servable, _ = search.dispatched_train([WIDE, SMALL], FRONTIER)
    regret, servable_again, _, _ = search.regret_on(search.train, [WIDE, SMALL], FRONTIER)
    assert servable.tolist() == servable_again.tolist() == [True] * len(search.train)
    assert (1.0 - f).tolist() == regret.tolist()
    assert search.last_unserved == 1 and f[1] == 0.0


def test_a_round_certifies_the_training_regret_of_the_routing_it_chose():
    search = _search()
    choice = search.choose(FRONTIER)
    # The fallback order launches the wide kernel everywhere; two bands serve both halves.
    assert choice["refine"][-1]["used"] is True
    assert sorted(search.bands) == sorted(choice["rows"]) == FRONTIER
    assert search.bands[SMALL][0] == -1 and search.bands[WIDE][1] == -1
    assert search.bands[SMALL][1] == search.bands[WIDE][0] > 0
    f, servable, _ = search.dispatched_train(choice["rows"], FRONTIER)
    train = _train_summary(search, f, servable)
    assert train["all"] == choice["train_regret"]["all"]
    assert train["all"]["worst"] == 0.0
    assert _verdict(search, train)["passes"]
