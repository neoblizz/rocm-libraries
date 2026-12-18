#!/usr/bin/env python3
"""Usage: from eval11.shadow_score import evaluate; only on the complete W disclosure. No forecasts built here."""

from contextlib import contextmanager
from importlib import import_module
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory

import numpy as np

from eval10.timed import blob
from eval11 import score, shadow, shadow_forecast, shadow_plan
from graph_origami.evidence import git, require, unique


W3C = 'b841f74aa3415b66a2237e05935ac57ce46d4234'


@contextmanager
def observer():
    """Load the pre-timing W1 observer and W3c scorer in an isolated package, not a builder's checkout."""
    git('merge-base', '--is-ancestor', W3C, shadow.BRANCH)
    require('cpu11' not in sys.modules, 'use a fresh interpreter for W3c')
    with TemporaryDirectory() as directory:
        package = Path(directory) / 'cpu11'
        package.mkdir()
        (package / '__init__.py').touch()
        for name in ('evaluate', 'forecast', 'wire', 'contrast', 'native', 'support', 'supply', 'instrument', 'panels'):
            source = f'polymorphic-tensile/tools/cpu11/{name}.py'
            raw = blob(W3C, source)
            if name in ('wire', 'contrast'):
                require(raw == blob(shadow_plan.PROGRAM, source), 'W1 observer drift')
            (package / (name + '.py')).write_bytes(raw)
        sys.path.insert(0, directory)
        try:
            method = import_module('cpu11.evaluate')
            require(all(Path(module.__file__).parent == package for module in
                        (method, method.contrast, method.wire, method.forecast)) and
                    method.primary(shadow.BOOTSTRAP) == shadow_plan.PRIMARY and
                    ['zero', *method.forecast.METHODS] == shadow_forecast.METHODS, 'wrong W3c observer')
            yield method
        finally:
            sys.path.pop(0)
            for name in list(sys.modules):
                if name == 'cpu11' or name.startswith('cpu11.'):
                    del sys.modules[name]


def labels(frame, records, method):
    rows = frame['rows']
    require(list(records.keys()) == list(shadow_plan.EVENTS) and
            all([record['id'] for record in group] == frame['replicate'] for group in records.values()),
            'missing W pass or reordered labels')
    result = []
    for case, first, repeat in zip(rows, records['first'], records['repeat'], strict=True):
        require(case['id'] == first['id'] == repeat['id'] and first['phase'] == 'first' and repeat['phase'] == 'repeat',
                'W pass mismatch')
        result.append(dict(case=case['id'], uid=case['uid'], body=case['body'], code=case['code'],
                           problem=case['problem'], logic_file=case['file'], index=case['index'],
                           first=method.contrast.measure(case, first), repeat=method.contrast.measure(case, repeat)))
    return result


def diagnostics(method, ids, grades, prices, pair, indices):
    rows = [grades[key][pair] for key in ids]
    actual = np.array([row['log_ratio'] for row in rows])
    estimates = {name: np.array([prices[key][pair][name] for key in ids]) for name in shadow_forecast.METHODS}
    comparisons = {name + ' minus ' + reference: method.paired_gap(actual, estimates[name], estimates[reference], indices)
                   for name in estimates for reference in shadow_plan.PRIMARY['references'] if name != reference}
    ranks = score.log_intervals(np.column_stack([actual, *estimates.values()]), list(estimates), shadow.BOOTSTRAP)
    return dict(rank=ranks, comparisons=comparisons, resolved_fraction=sum(row['resolved'] for row in rows) / len(rows),
                always_slower_hits=sum(row['resolved'] and row['log_ratio'] > 0 for row in rows),
                median_floor={field: median(row[field] for row in rows) for field in ('within', 'between', 'floor')})


def evaluate(frame, prices, projection, data, method):
    cases = frame['rows']
    ids = [row['id'] for row in cases]
    require([row['case'] for row in data] == ids and frame['primary'] == shadow_plan.PRIMARY, 'wrong W labels')
    first, repeat = [unique((row['case'], row[phase]) for row in data) for phase in shadow_plan.EVENTS]
    result = method.evaluate(cases, prices, first, repeat, shadow.BOOTSTRAP)
    grades = method.contrast.panel(first, repeat)['rows']
    indices = np.random.default_rng(shadow.BOOTSTRAP).integers(len(ids), size=(10000, len(ids)))
    for pair, summary in result['contrasts'].items():
        summary.update(diagnostics(method, ids, grades, projection, pair, indices))
        for name, row in summary['methods'].items():
            rank = summary['rank'][name]['rho']
            require(row['spearman'] == rank or (rank is not None and row['spearman'] is not None and
                    abs(row['spearman'] - rank) < 1e-12), 'W rank mismatch')
    primary = result['contrasts']['B/N']['comparisons']
    require(all(primary['total minus ' + key] == value for key, value in result['comparison'].items()) and
            result['passed'] == (result['controls_clear'] and all(value['interval'][1] < 0
                                for value in result['comparison'].values())), 'W paired statistic mismatch')
    return dict(schema='eval11/w-score/1', panel='W', bodies=len(cases), files=len({case['file'] for case in cases}),
                units='ln(after/before), positive slower; first pass for errors; no cross-node pooling', **result)
