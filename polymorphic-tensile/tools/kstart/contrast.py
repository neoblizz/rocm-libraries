#!/usr/bin/env python3
"""Usage: imported by kstart.identify and kstart.score; dimensionless natural logarithms."""

from math import isfinite, log, log1p
from statistics import mean, median, stdev

import numpy as np

from guard import check
from kstart.frame import BLOCKS


SEED = 94217
DRAWS = 20000
MINIMUM = log1p(.01)


def direction(values, floor):
    center = median(values)
    sign = (center > floor) - (center < -floor)
    return sign if sum(value * sign > 0 for value in values) >= 10 else 0


def estimate(values, mirror):
    noise = stdev(values)
    floor = max(MINIMUM, noise, *mirror)
    return dict(log=median(values), sd=noise, floor=floor, resolved=direction(values, floor), blocks=values)


def contrast(blocks, ext_pct):
    check(len(blocks) == BLOCKS and all(len(block) == 4 and all(len(pair) == 2 and all(
        type(value) in (float, int) and isfinite(value) and value > 0 for value in pair) for pair in block)
        for block in blocks), 'invalid mirror set')
    check(isfinite(ext_pct) and ext_pct > -100, 'unpriced baseline')
    mirror = [median(abs(log(block[role][1] / block[role][0])) for block in blocks) for role in range(4)]
    times = [[mean(pair) for pair in block] for block in blocks]
    active = [log(clamped / spread) for spread, clamped, _, _ in times]
    sham = [log(repeat / single) for _, _, single, repeat in times]
    adjusted = [signal - null for signal, null in zip(active, sham, strict=True)]
    shared = [*mirror, abs(median(sham))]
    corrected = estimate(adjusted, shared)
    residual = estimate([value - log1p(ext_pct / 100) for value in adjusted], shared)
    return dict(active=estimate(active, mirror[:2]), sham=estimate(sham, mirror[2:]),
                adjusted=corrected, residual=residual, mirror=mirror,
                median_us=[median(series) for series in zip(*times, strict=True)])


def identify(rows):
    check(len(rows) == 8 and all(len({row[key] for row in rows}) == 8 for key in ('uid', 'body', 'problem')),
          'incomplete or repeated calibration')
    if any(row['refusal'] is not None for row in rows):
        return dict(rates=dict(M=None, N=None), axes=None, decision='incomplete')
    axes = {}
    draws = np.random.default_rng(SEED).integers(8, size=(DRAWS, 8))
    for name in ('M', 'N'):
        data = [row['axes'][name] for row in rows]
        check(all(0 < item['spread'] <= 1 for item in data), 'missing structural contrast')
        slopes = np.array([item['residual']['log'] / item['spread'] for item in data])
        center = float(np.median(slopes))
        low, high = np.quantile(np.median(slopes[draws], axis=1), [.025, .975]).tolist()
        sign = (low > 0) - (high < 0)
        informative = ['active', 'adjusted', 'residual']
        concordant = sum(all(item[key]['resolved'] == sign != 0 for key in informative) for item in data)
        contrary = sum(any(item[key]['resolved'] * sign < 0 for key in informative) for item in data)
        shams = sum(item['sham']['resolved'] != 0 for item in data)
        admitted = bool(sign and concordant >= 6 and not contrary and not shams)
        axes[name] = dict(median=center, ci=[low, high], concordant=concordant, contrary=contrary,
                          resolved_shams=shams, admitted=admitted, rate=center if admitted else None)
    return dict(rates={key: item['rate'] for key, item in axes.items()}, axes=axes, decision='complete')
