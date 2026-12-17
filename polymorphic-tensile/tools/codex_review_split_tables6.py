#!/usr/bin/env python3
"""Usage: tools/codex_review_split_tables6.py L|P SCORE_COMMIT. Rebuild all tables from the separate receipts."""

import argparse
from collections import Counter
from math import isclose

import numpy as np

from codex_review_score6 import score
from codex_review_split6 import (FREEZE_L, FREEZE_P, ISSUED_P, LOCAL, PERMIT_L, PERMIT_P, PREFIX, PRIMARY,
                                 REMOTE, SPLIT, assignments, blob, encode, git, parse, primary, require, scheduled,
                                 sha, staged, timing, unique)


def compare(actual, expected, label):
    if isinstance(expected, dict):
        require(isinstance(actual, dict) and actual.keys() == expected.keys(), label + ' fields')
        for key, value in expected.items():
            compare(actual[key], value, label + '.' + key)
    elif isinstance(expected, list):
        require(isinstance(actual, list) and len(actual) == len(expected), label + ' length')
        for index, value in enumerate(expected):
            compare(actual[index], value, f'{label}[{index}]')
    elif isinstance(expected, float):
        require(type(actual) in (int, float) and isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-14), label)
    else:
        require(type(actual) is type(expected) and actual == expected, label)


def estimate(rows, method, unit):
    result = score(rows, method, unit, counts=True)
    other = score(rows, method, unit, baseline='p3_structure')
    model = dict(loss=result['loss'], loss_ci=result['loss_ci'], rank=result['rank'],
                 vs_zero=dict(gap=result['gap'], ci=result['ci']),
                 vs_p3_structure=dict(gap=other['gap'], ci=other['ci']))
    for name, accuracy in [('sign', 'sign_accuracy'), ('magnitude', 'within_floor')]:
        model[name] = dict(**result[name + '_counts'], accuracy=result[accuracy], resolved=result[name + '_resolved'],
                           accuracy_ci=result[name + '_accuracy_ci'], resolved_ci=result[name + '_ci'])
    return model


def tables(rows, observed, methods, arch):
    groups = dict(overall=rows)
    for label in ('full', 'near', 'under'):
        groups[label] = [row for row in rows if row['stratum'] == label]
    if arch == REMOTE:
        for lane in ('bare', 'scheduled'):
            groups[lane] = [row for row in rows if row['lane'] == lane]
    groups['floor_le_5pp'] = [row for row in rows if row['id'] in observed and observed[row['id']]['floor'] <= 5]
    reports = {}
    for name, group in groups.items():
        kept = [observed[row['id']] for row in group if row['id'] in observed]
        excluded = Counter(row['refusal'] for row in group if row['refusal'] is not None)
        units = {}
        if kept:
            for unit in ('uid', 'problem', 'text_sha256'):
                models = {method: estimate(kept, method, unit) for method in methods}
                units[unit] = dict(count=len({item[unit] for item in kept}), models=models)
        reports[name] = (dict(count=len(kept), units=units) if name == 'floor_le_5pp' else
                         dict(registered=len(group), complete=len(kept), refusals=dict(excluded), units=units))
    return {arch: reports}


def reconcile(frame, gate, frozen, measured, observed, scored, edit):
    arch = frozen['timing_arch']
    lanes = assignments(frame)
    registered = [row for row in frame['rows'] if row['arch'] == arch]
    graph_rows = []
    for row, item in zip(registered, scored['rows'], strict=True):
        case, cell = row['id'], row['cell']
        refusal = None
        if case in gate['refused']:
            refusal = 'gate:' + gate['refused'][case]
        elif case in measured['refused']:
            refusal = 'measure:' + measured['refused'][case]
        require((case in observed) == (refusal is None), 'receipt disposition ' + case)
        metadata = {key: row[key] for key in ('id', 'index', 'uid', 'problem', 'arch', 'parts', 'tiles', 'slots',
                                               'stratum')}
        metadata.update(K=cell['K'], lane=lanes[case], refusal=refusal)
        workspace = 4 * row['parts'] * row['tiles'] * cell['MT0'] * cell['MT1']
        prices = frozen['forecasts'][case]['delta_pct'] if case in gate['passed'] else None
        obs = observed.get(case, {})
        text = frame['panels'][arch]['kernels'][row['uid']]['abi']['text_sha256']
        expected = dict(**metadata, prices=prices, observed=obs.get('observed'), floor=obs.get('floor'),
                        workspace=workspace, symbol=row['symbol'], text_sha256=text)
        require(encode(item['prices']) == encode(prices), 'price drift ' + case)
        if prices is not None:
            expected.update(device=gate['passed'][case]['device'], gate_receipt=gate['passed'][case]['receipt_sha256'])
        if obs:
            pair = measured['passed'][case]
            blocks = np.asarray(pair['blocks'])
            means = blocks.mean(axis=2)
            expected.update(measure_receipt=pair['receipt_sha256'], sd_pp=obs['sd'], warning=pair['warning'],
                            ratios=(means[:, 1] / means[:, 0]).tolist(), median_us=np.median(means, axis=0).tolist(),
                            mirror_pp=(100 * np.median(np.ptp(blocks, axis=2) / means, axis=0)).tolist(),
                            host_over_event_max=obs['host_max'], host_at_least_event=sum(
                                value >= 1 for value in pair['host_over_event']))
        compare(item, expected, case)
        graph_rows.append(dict(**metadata, measured_delta_pct=obs.get('observed'), predicted_delta_pct=prices,
                               floor_pp=obs.get('floor'), sd_pp=obs.get('sd'), allocation_bytes=workspace))
    compare(edit['rows'], graph_rows, 'graph')
    reports = tables(graph_rows, observed, frame['methods'], arch)
    compare(scored['panels'], reports, 'panels')
    units = reports[arch]['overall']['units']
    gap = units['uid']['models']['all']['vs_zero'] if units else None
    decision = dict(contrast=arch + ' overall UID all minus zero', gap=gap, descriptive=arch == LOCAL,
                    confirmed=gap['ci'][1] < 0 if gap and arch == REMOTE else None)
    compare(scored['primary'], decision, 'primary')
    compare(edit['primary'], decision, 'graph.primary')
    return dict(registered=len(registered), complete=len(observed), primary=decision,
                groups={name: report.get('complete', report.get('count')) for name, report in reports[arch].items()})


def replay(track, pin):
    pin = git('rev-parse', pin)
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-splitx')
    _, receipts = staged()
    options = {}
    if track == 'P':
        receipts, support = scheduled(receipts)
        primary(FREEZE_P, support)
        root, freeze_pin, permit_pin, suffix = PRIMARY, FREEZE_P, PERMIT_P, 'measured'
        options = dict(prefix=root, freeze_pin=freeze_pin, permit_pin=permit_pin, issued=ISSUED_P, arch=REMOTE)
    else:
        root, freeze_pin, permit_pin, suffix = PREFIX, FREEZE_L, PERMIT_L, 'local-measured'
    raw = blob(pin, root + 'scores.json')
    scored = parse(raw)
    require(raw == encode(scored) and scored['track'] == track and (scored['seed'], scored['draws']) == (5105, 10000),
            'wrong report, seed or draw count')
    edit = parse(blob(pin, 'graph/edits/codex-splitx-' + suffix + '.json'))
    evidence = scored['evidence']
    measurement, scorer = evidence['measure_pin'], evidence['score_pin']
    git('merge-base', '--is-ancestor', measurement, scorer)
    git('merge-base', '--is-ancestor', scorer, pin)
    frozen = parse(blob(freeze_pin, root + 'freeze.json'))
    frame = parse(blob(SPLIT, PREFIX + 'plan.json'))
    require(measurement != pin and evidence['panel_sha256'] == sha(encode(frame))
            and evidence['scorer_sha256'] == frozen['drivers']['score'] == sha(blob(scorer, 'tools/splitx/score.py')),
            'unbound score')
    hashes = {root + 'scores.json': sha(raw)}
    for name, source in [('measure', measurement), ('freeze', freeze_pin), ('gate', frozen['gate_pin']),
                         ('permit', permit_pin)]:
        path = root + name + '.json'
        digest = sha(blob(source, path))
        require(evidence[name + '_pin'] == source and evidence[name + '_sha256'] == digest == sha(blob(pin, path)),
                'unbound ' + name)
        if name in ('measure', 'freeze'):
            hashes[path] = digest
    require(edit['evidence'] == hashes, 'graph evidence')
    observations, _ = timing(measurement, receipts, **options)
    observed = unique((row['id'], row) for row in observations)
    return reconcile(frame, parse(blob(pin, root + 'gate.json')), frozen, parse(blob(pin, root + 'measure.json')),
                     observed, scored, edit)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('track', choices=['L', 'P'])
    parser.add_argument('pin')
    args = parser.parse_args()
    print(encode(replay(args.track, args.pin)).decode(), end='')
