#!/usr/bin/env python3
"""Usage: PYTHONPATH=$F2/tools:$EXT/py python3 -PBO tools/codex_review_bounds8.py [--keys]. CPU only."""

import argparse
from math import log
from statistics import median

from graph_origami.evidence import encode, parse, require, sha, verified
from underfill import model


REGISTRATION = 'ba0e51b3f138cc642c39656fae5872a5964f22c6'


def pairs():
    design = model.plan()
    graph = parse(verified(model.GRAPH, model.BASE))
    diagnostic = parse(verified(model.OUT / 'roofs.json', REGISTRATION))
    for name in ('model.py', 'design.py', 'roof.cpp'):
        verified('tools/underfill/' + name, REGISTRATION)
    bounds = {arch: {} for arch in model.ARCHES}
    for row in design['rows']:
        if row['role'] != 'panel':
            continue
        baseline, peak = [], []
        frozen = diagnostic['rows'][row['id']]
        for (item, roof), expected in zip(model.endpoints(design, row, graph), frozen, strict=True):
            cycles, post = item.pop('cycles'), item.pop('native_post')
            require(encode(item) == encode(expected) and (post > 0) == (item['parts'] > 1), 'endpoint drift')
            base = cycles['ext+cost']
            fastest = roof.price(base, item['terms']['peak_l2'])
            require(0 < fastest <= base == roof.price(base, item['share']), 'non-monotone endpoints')
            baseline.append(base)
            peak.append(fastest)
        require(len(baseline) == 2, 'missing arm')
        nominal = baseline[1] / baseline[0]
        low, high = peak[1] / baseline[0], baseline[1] / peak[0]
        bounds[row['arch']][row['id']] = dict(nominal=nominal, limits=[low, high],
            movement=max(log(high / nominal), log(nominal / low)), flippable=low <= 1 <= high)
    require(len(bounds['gfx942']) == 36 and len(bounds['gfx1201']) == 18, 'partial design')
    return bounds


def support(series):
    shifts = [item['movement'] for item in series.values()]
    return dict(rows=len(series), maximum_abs_log_shift=max(shifts), median_bound=median(shifts),
                at_least_floor=sum(value >= .02 for value in shifts),
                could_change_sign=sum(item['flippable'] for item in series.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--keys', action='store_true')
    args = parser.parse_args()
    report = pairs()
    summary = {arch: support(values) for arch, values in report.items()}
    print(encode(report if args.keys else dict(summary, sha256=sha(encode(report)))).decode(), end='')
