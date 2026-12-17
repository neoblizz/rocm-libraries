#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.score --track L|P --measure PIN [--write]. No repricing."""

import argparse
from collections import Counter
import math
from statistics import mean, median, stdev

import numpy as np

from graph_origami.evidence import ROOT, encode, git, publish, require, sha, verified
from graph_origami.score import bounds, spearman
from splitx.audit import TARGET, assemble, folder, published, timing_cases
from splitx.forecast import EDIT, NATIVE, cross_check, graph_edit, text
from splitx.protocol import PLAN, allocation, canonical, placement, plan
from splitx.register import BASE, EDITS, METHODS, STRATA, graph_record


SEED, DRAWS = 5105, 10000
UNITS = ('uid', 'problem', 'text_sha256')


def finite(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def paired(blocks, host):
    require(len(blocks) == 8 and len(host) == 32 and all(finite(value) and value > 0 for value in host)
            and all(len(block) == 2 and all(len(pair) == 2 and all(finite(value) and 0 < value < 1.e6
                    for value in pair) for pair in block) for block in blocks), 'incomplete or invalid blocks')
    ratios = [mean(split) / mean(clamp) for clamp, split in blocks]
    mirrors = [100 * median(abs(pair[0] - pair[1]) / mean(pair) for pair in (block[arm] for block in blocks))
               for arm in (0, 1)]
    return dict(observed=100 * (median(ratios) - 1), ratios=ratios, sd_pp=100 * stdev(ratios),
                mirror_pp=mirrors, floor=max(mirrors), median_us=[median(mean(block[arm]) for block in blocks)
                                                               for arm in (0, 1)],
                host_over_event_max=max(host), host_at_least_event=sum(value >= 1 for value in host))


def common(rows):
    require(rows and len({row['arch'] for row in rows}) == 1 and len({row['problem'] for row in rows}) == len(rows),
            'empty, mixed architecture or duplicate problem')
    for row in rows:
        require(all(isinstance(row[name], str) and row[name] for name in UNITS) and finite(row['floor'])
                and row['floor'] >= 0 and set(row['prices']) == set(METHODS) and row['prices']['zero'] == 0
                and all(finite(value) and value > -100 for value in (row['observed'], *row['prices'].values())),
                'incomplete common support')


def accuracy(resolved, hits, samples):
    total = float(resolved.sum())
    correct = float(hits.sum())
    denominator = resolved[samples].sum(axis=1)
    defined = denominator > 0
    conditional = hits[samples].sum(axis=1)[defined] / denominator[defined]
    return dict(resolved_mass=total, hit_mass=correct, resolved=total / len(resolved),
                resolved_ci=bounds(denominator / len(resolved)), accuracy=correct / total if total else None,
                accuracy_ci=bounds(conditional) if len(conditional) else None, defined_draws=len(conditional))


def score(rows, unit):
    common(rows)
    require(unit in UNITS, 'unknown unit')
    keys = sorted({row[unit] for row in rows})
    groups = [[index for index, row in enumerate(rows) if row[unit] == key] for key in keys]
    samples = np.random.default_rng(SEED).integers(len(keys), size=(DRAWS, len(keys)))

    def aggregate(values, reduce):
        return np.array([reduce(values[group]) for group in groups])

    observed = np.array([row['observed'] for row in rows])
    floors = np.array([row['floor'] for row in rows])
    sign, magnitude = abs(observed) > floors, abs(observed) > 2 * floors
    obs = aggregate(observed, np.median)
    losses, resampled, models = {}, {}, {}
    for name in METHODS:
        values = np.array([row['prices'][name] for row in rows])
        error = abs(np.log1p(values / 100) - np.log1p(observed / 100))
        costs = aggregate(error, np.median)
        losses[name] = float(np.median(costs))
        resampled[name] = np.median(costs[samples], axis=1)
        models[name] = dict(loss=losses[name], loss_ci=bounds(resampled[name]),
                            rank=spearman(aggregate(values, np.median), obs),
                            sign=accuracy(aggregate(sign, np.mean), aggregate(sign & (observed * values > 0), np.mean),
                                          samples),
                            magnitude=accuracy(aggregate(magnitude, np.mean),
                                               aggregate(magnitude & (abs(values - observed) <= floors), np.mean),
                                               samples))
    for name, model in models.items():
        for ref in ('zero', 'p3_structure'):
            model['vs_' + ref] = dict(gap=losses[name] - losses[ref], ci=bounds(resampled[name] - resampled[ref]))
    return dict(count=len(keys), models=models)


def panel(rows):
    require(rows and len({row['arch'] for row in rows}) == 1, 'invalid population')
    kept = [row for row in rows if row['refusal'] is None]
    refusals = Counter(row['refusal'] for row in rows if row['refusal'] is not None)
    return dict(registered=len(rows), complete=len(kept), refusals=refusals,
                units={unit: score(kept, unit) for unit in UNITS} if kept else {})


def panels(rows):
    result = dict(overall=panel(rows))
    arch = rows[0]['arch']
    for name in STRATA:
        result[name] = panel([row for row in rows if row['stratum'] == name])
    if arch == 'gfx942':
        for lane in ('bare', 'scheduled'):
            result[lane] = panel([row for row in rows if row['lane'] == lane])
    restricted = [row for row in rows if row['refusal'] is None and row['floor'] <= 5]
    result['floor_le_5pp'] = dict(count=len(restricted), units={
        unit: score(restricted, unit) for unit in UNITS} if restricted else {})
    return {arch: result}


def prices(frame, row, prediction, capture):
    require(all(prediction[key] == capture[key] == row[key] for key in ('uid', 'index', 'symbol'))
            and prediction['capture_sha256'] == sha(encode(capture)) and prediction['packets'] == capture['packets']
            and prediction['lane'] == capture['lane'] and prediction['text_sha256'] == text(frame, row)
            and capture['workspace'] == allocation(row), 'prediction/capture mismatch')
    estimates = prediction['delta_pct']
    require(set(estimates) == set(METHODS) and estimates['zero'] == 0
            and all(finite(value) and value > -100 for value in estimates.values())
            and prediction['ratio'] == {name: 1 + value / 100 for name, value in estimates.items()},
            'unpaired or nonfinite price')
    for method in NATIVE:
        left, right = [prediction[side]['cycles'][method] for side in ('before', 'after')]
        require(all(finite(value) and value > 0 for value in (left, right))
                and right - left == prediction['delta_cycles'][method]
                and estimates[method] == 100 * (right - left) / left, 'changed delta')
    return estimates


def join(frame, gate, freeze, measured):
    assignments = placement(frame)
    eligible = timing_cases(frame, gate, freeze, measured['track'])
    require(eligible == measured['passed'].keys() | measured['refused'].keys()
            and not measured['passed'].keys() & measured['refused'].keys(), 'incomplete or duplicate timing')
    rows = []
    for row in frame['rows']:
        if row['arch'] != freeze['timing_arch']:
            continue
        case = row['id']
        item = {key: row[key] for key in ('id', 'arch', 'problem', 'stratum', 'parts', 'uid', 'index', 'symbol')}
        item.update(text_sha256=text(frame, row), lane=assignments[case], prices=None, observed=None, floor=None,
                    refusal=None, K=row['cell']['K'], tiles=row['tiles'], slots=row['slots'], workspace=allocation(row))
        rows.append(item)
        if case in gate['refused']:
            item['refusal'] = 'gate:' + gate['refused'][case]
            continue
        capture = gate['passed'][case]
        item.update(prices=prices(frame, row, freeze['forecasts'][case], capture), device=capture['device'],
                    gate_receipt=capture['receipt_sha256'])
        if case in measured['refused']:
            item['refusal'] = 'measure:' + measured['refused'][case]
            continue
        accepted = measured['passed'][case]
        require(accepted['lane'] == capture['lane'] == item['lane'], 'changed environment')
        item.update(measure_receipt=accepted['receipt_sha256'], warning=accepted['warning'],
                    **paired(accepted['blocks'], accepted['host_over_event']))
    return rows


def document(measure_pin, score_pin, track):
    published(score_pin, measure_pin)
    frame = plan()
    path = folder(track)
    permit_pin = canonical(verified(path / 'measure.json', measure_pin))['permit_pin']
    measured = assemble('measure', measure_pin, permit_pin, track=track)
    freeze_pin = measured['permit']['code_pin']
    freeze = canonical(verified(path / 'freeze.json', freeze_pin))
    gate = canonical(verified(path / 'gate.json', freeze['gate_pin']))
    edit = EDIT if track == 'L' else EDITS / 'codex-splitx-primary.json'
    require(verified(edit, freeze_pin) == encode(graph_edit(frame, freeze))
            and freeze['drivers']['score'] == sha(verified('tools/splitx/score.py', score_pin))
            and freeze['admission']['demand'] == cross_check(frame), 'changed graph or peer registration')
    rows = join(frame, gate, freeze, measured)
    tables = panels(rows)
    units = tables[TARGET[track]]['overall']['units']
    gap = units['uid']['models']['all']['vs_zero'] if units else None
    evidence = dict(panel_sha256=PLAN, gate_pin=freeze['gate_pin'], freeze_pin=freeze_pin,
                    permit_pin=permit_pin, measure_pin=measure_pin, score_pin=score_pin,
                    scorer_sha256=freeze['drivers']['score'],
                    gate_sha256=sha(encode(gate)), freeze_sha256=sha(encode(freeze)),
                    measure_sha256=sha(encode(measured)), permit_sha256=sha(encode(measured['permit'])))
    return dict(schema='polymorphic-tensile/splitx-scores/1', track=track, evidence=evidence, rows=rows, panels=tables,
                primary=dict(contrast=TARGET[track] + ' overall UID all minus zero', gap=gap,
                             descriptive=track == 'L', confirmed=gap['ci'][1] < 0 if gap and track == 'P' else None),
                acquisition=dict(baseline_commit=BASE, candidate_commit=BASE, contrast='runtime GSU on identical code',
                                 repeat_count=frame['blocks'], warm=frame['warm'], hot=frame['hot'],
                                 clocks='observed, not pinned; raw SMI in receipts where available',
                                 pattern_check='skipped: database unavailable'),
                seed=SEED, draws=DRAWS, numpy=np.__version__)


def measured_edit(data):
    rows = []
    for row in data['rows']:
        rows.append({name: row[name] for name in ('id', 'uid', 'index', 'problem', 'K', 'arch', 'stratum', 'parts',
                                                  'tiles', 'slots', 'lane', 'refusal')} |
                    dict(predicted_delta_pct=row['prices'], measured_delta_pct=row['observed'], floor_pp=row['floor'],
                         allocation_bytes=row['workspace'], sd_pp=row.get('sd_pp')))
    base = folder(data['track']).relative_to(ROOT).as_posix()
    result = graph_record('local-measured' if data['track'] == 'L' else 'measured',
                          {base + '/scores.json': sha(encode(data)),
                           base + '/freeze.json': data['evidence']['freeze_sha256'],
                           base + '/measure.json': data['evidence']['measure_sha256']}, rows)
    result['nodes'].extend(['StaggerU', 'WORKSPACE'])
    result['edges'].extend(['req:SummationSplit->WORKSPACE', 'sub:SummationSplit~StaggerU'])
    result.update(primary=data['primary'], support='codex-splitx-support',
                  scope='USO1 plus split vs USO1, never vs USO off; not an enablement rule')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--track', choices=TARGET, required=True)
    parser.add_argument('--measure', required=True)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    path = folder(args.track) / 'scores.json'
    source = git('rev-parse', 'HEAD') if args.write else canonical(path.read_bytes())['evidence']['score_pin']
    result = document(args.measure, source, args.track)
    publish(path, encode(result), args.write)
    outcome = measured_edit(result)
    publish(EDITS / (outcome['id'] + '.json'), encode(outcome), args.write)
    print(result['primary'])
