#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.check --track L|P --at SCORE_COMMIT. CPU only."""

import argparse
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

import numpy as np

from graph_origami.evidence import encode, require, sha, verified
from splitx.audit import TARGET, folder, published
from splitx.protocol import canonical
from splitx.register import EDITS, METHODS, STRATA, blob
from splitx.score import UNITS, document, measured_edit


REVIEW = 'f4ee2de9746616c04b6596858c41104860daa617'


def reviewer():
    source = blob(REVIEW, 'tools/codex_review_score6.py')
    require(sha(source) == 'bde287bd209532f96211151ad59100b084d9b61f6d5300f091702754005def55', 'wrong scorer')
    with TemporaryDirectory() as directory:
        path = Path(directory) / 'review.py'
        path.write_bytes(source)
        return runpy.run_path(str(path))


def compare(expected, actual):
    require(expected.keys() == actual.keys(), 'review statistic set')
    for name, value in expected.items():
        match = actual[name] is value if value is None or actual[name] is None else np.allclose(
            actual[name], value, rtol=1.e-13, atol=1.e-14)
        require(match, 'review discrepancy: ' + name)


def table(review, rows, units):
    require(set(units) == (set(UNITS) if rows else set()), 'missing unit or empty-support estimate')
    count = 0
    for unit, estimates in units.items():
        models = estimates['models']
        require(set(models) == set(METHODS), 'not a common six-arm comparison')
        for method, model in models.items():
            for baseline in ('zero', 'p3_structure'):
                reference = review['score'](rows, method, unit, baseline=baseline)
                contrast = model['vs_' + baseline]
                compare(reference, dict(units=estimates['count'], loss=model['loss'], control=models[baseline]['loss'],
                                        gap=contrast['gap'], ci=contrast['ci'], rank=model['rank'],
                                        sign_resolved=model['sign']['resolved'], sign_accuracy=model['sign']['accuracy'],
                                        magnitude_resolved=model['magnitude']['resolved'],
                                        within_floor=model['magnitude']['accuracy']))
                count += 1
    return count


def check(track, pin):
    root = folder(track)
    data = canonical(verified(root / 'scores.json', pin))
    evidence = data['evidence']
    published(pin, evidence['score_pin'])
    if track == 'P':
        from splitx.primary import document as primary
        replay = primary(evidence['measure_pin'], evidence['score_pin'])
    else:
        replay = document(evidence['measure_pin'], evidence['score_pin'], track)
    require(encode(replay) == encode(data), 'score drift')
    edit = measured_edit(data)
    require(verified(EDITS / (edit['id'] + '.json'), pin) == encode(edit), 'outcome graph drift')
    accepted = canonical(verified(root / 'measure.json', evidence['measure_pin']))['passed']
    review = reviewer()
    rows = [row for row in data['rows'] if row['refusal'] is None]
    require({row['id'] for row in rows} == accepted.keys() and len(accepted) == len(rows), 'changed support')
    for row in rows:
        compare(review['paired'](accepted[row['id']]['blocks']),
                dict(observed=row['observed'], floor=row['floor'], sd=row['sd_pp']))
    groups = dict(overall=rows, floor_le_5pp=[row for row in rows if row['floor'] <= 5])
    groups.update({key: [row for row in rows if row['stratum'] == key] for key in STRATA})
    if track == 'P':
        groups.update({lane: [row for row in rows if row['lane'] == lane] for lane in ('bare', 'scheduled')})
    tables = data['panels'][TARGET[track]]
    require(groups.keys() == tables.keys(), 'wrong sensitivity frame')
    comparisons = sum(table(review, subset, tables[key]['units']) for key, subset in groups.items())
    print(TARGET[track], len(rows), 'pairs;', comparisons, 'method/unit/reference comparisons agreed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--at', required=True)
    parser.add_argument('--track', choices=TARGET, required=True)
    args = parser.parse_args()
    check(args.track, args.at)
