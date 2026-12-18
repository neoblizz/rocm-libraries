"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_crosscheck. Independent W3 arithmetic check."""

from statistics import median

import numpy as np

from cpu11 import heldout, wire
from graph_origami.evidence import require


def centers(durations, order):
    """Decode the two rotations as 12-by-12 matrices, without the W1 scheduler or observer."""
    require(sorted(order) == list(range(6)), 'wrong initial order')
    events = np.asarray(durations, dtype=float).reshape(12, 12)
    require(np.all(np.isfinite(events) & (events > 0)), 'nonpositive or nonfinite event')
    blocks = np.arange(12)[:, None]
    rotation = np.where(blocks < 6, 1, -1)
    indices = np.asarray(order)[(blocks + rotation * np.arange(6)) % 6]
    columns = np.argsort(indices, axis=1)
    left = np.log(events[blocks, columns])
    right = np.log(events[blocks, 11 - columns])
    return (left + right) / 2, np.median(np.abs(left - right), axis=0)


def observation(row, order, measured):
    center, jitter = centers(row['event_us'], order)
    pairs = {pair: tuple('NBGHJU'.index(name) for name in pair.split('/')) for pair in wire.PAIRS}
    changes = {pair: center[:, after] - center[:, before] for pair, (after, before) in pairs.items()}
    placebo = changes['U/N']
    levels = [np.std(placebo, ddof=1), np.median(np.abs(placebo))]
    for pair, (after, before) in pairs.items():
        expected = measured['deltas'][pair]
        reference = [np.median(changes[pair]), max(*levels, jitter[after], jitter[before])]
        require(np.allclose(reference, [expected['log_ratio'], expected['floor']], atol=1e-13, rtol=0),
                'different mirror median or floor: ' + pair)
    return float(np.median(changes['B/N']))


def midpoint(population):
    """The two middle order statistics of each 96-body bootstrap sample."""
    ordered = np.sort(population, axis=1)
    return (ordered[:, 47] + ordered[:, 48]) / 2


def primary(labels, estimates, score):
    contract = heldout.PRIMARY
    require(score['primary'] == contract and len(labels) == len(estimates) == contract['n'] == 96,
            'wrong W3 population or primary')
    draws = np.random.default_rng(contract['seed']).integers(96, size=(10000, 96))
    loss = {method: np.abs(np.subtract(labels, [item[method] for item in estimates]))
            for method in ('total', 'zero', 'issue')}
    total = midpoint(loss['total'][draws])
    for name in ('zero', 'issue'):
        ordered = np.sort(total - midpoint(loss[name][draws]))
        low, high = np.interp([.025 * 9999, .975 * 9999], np.arange(10000), ordered)
        point = median(loss['total']) - median(loss[name])
        result = score['comparison'][name]
        require(np.allclose([point, low, high], [result['gap'], *result['interval']], atol=1e-13, rtol=0),
                'different first-pass paired statistic: ' + name)
        require(result['passed'] == (result['interval'][1] < 0), 'nonstrict comparison')
    require(score['passed'] == (score['controls_clear'] and all(row['passed'] for row in score['comparison'].values())),
            'wrong overall decision')
