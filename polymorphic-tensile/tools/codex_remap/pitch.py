#!/usr/bin/env python3
"""Usage: python3 -B pitch.py   (CPU only; predict a single additional leading dimension)."""

from collections import Counter
from fractions import Fraction

from panels import CASES, GAP, PERIOD, UNITS, model, tile_order


def leading_b(case):
    return case.depth + GAP // 2


def peak(case, cohort, arm):
    """Loop-amortized charge, not the literal number of distinct first-step reads."""
    panels = {tile for tile, _ in cohort}
    shares = Counter(column for _, column in cohort)
    buckets = Counter()
    for tile in panels:
        buckets[tile * GAP % PERIOD] += case.height
    for tile, column in cohort:
        if arm == 'on':
            buckets[(tile % 32) * GAP % PERIOD] += Fraction(case.width, shares[column])
        elif arm == 'panel':
            buckets[0] += Fraction(case.width, shares[column])
        elif arm == 'pitch':
            for index in range(column * case.width, (column + 1) * case.width):
                buckets[2 * leading_b(case) * index % PERIOD] += Fraction(1, shares[column])
        else:
            raise ValueError(arm)
    assert sum(buckets.values()) == len(panels) * case.height + len(shares) * case.width
    return max(buckets.values())


def distinct_start(case):
    order = list(tile_order(case.rows // case.height, case.tokens // case.width))[:UNITS]
    buckets = Counter()
    for tile in {tile for tile, _ in order}:
        buckets[tile * GAP % PERIOD] += case.height
    slices = {(column, tile % 32) for tile, column in order}
    for _, start in slices:
        buckets[start * GAP % PERIOD] += case.width
    return len(slices), max(buckets.values())


def predict(case, capacity=UNITS):
    model(case)
    assert case.width % (PERIOD // GAP) == 0
    order = list(tile_order(case.rows // case.height, case.tokens // case.width))
    total = 0
    extra = Counter()
    peaks = set()
    for first in range(0, len(order), capacity):
        cohort = order[first : first + capacity]
        read = case.depth * (len({tile for tile, _ in cohort}) * case.height
                             + len({column for _, column in cohort}) * case.width)
        total += read + len(cohort) * case.height * case.width
        reference, previous, proposed = [peak(case, cohort, arm) for arm in ('on', 'panel', 'pitch')]
        peaks.add((len(cohort), reference, previous, proposed))
        for arm, amount in [('panel', previous), ('pitch', proposed)]:
            extra[arm] += read * Fraction(2 * case.unroll, case.depth) * (Fraction(amount, reference) - 1)
    panel = 1 + extra['panel'] / total
    pitch = 1 + extra['pitch'] / total
    return sorted(peaks), tuple(float(100 * (factor - 1)) for factor in (panel, pitch, pitch / panel))


if __name__ == '__main__':
    print('problem cohort ldb  panel/on  pitch/on  pitch/panel  peaks[groups:on/panel/pitch]')
    for name, case in CASES.items():
        print(name, 'literal step 0 on, B slices and peak:', *distinct_start(case))
        for capacity in (UNITS, UNITS // 2):
            peaks, deltas = predict(case, capacity)
            print(name, capacity, leading_b(case), *(f'{change:+.3f}%' for change in deltas),
                  *(f'{count}:{float(base):g}/{previous}/{proposed}' for count, base, previous, proposed in peaks))
