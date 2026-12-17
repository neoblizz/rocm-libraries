#!/usr/bin/env python3
"""Usage: cd polymorphic-tensile; PYTHONPATH=tools:tools/demand python3 -B -m detaxis.retro [--write]."""

import argparse
from collections import Counter
from struct import unpack_from

from detaxis.axis import AXES, EDGES, compare, predict
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from graph_origami.fresh import numeric
from usotail import facts


PIN = '692adbb1921626a684b8b8ef588452f5a85578d1'
SOURCE = 'graph/edits/codex-usotail-determinism.json'
OUTPUT = ROOT / 'graph/edits/codex-detaxis-retrospective.json'


def forecast(plan, row):
    kernel = plan['kernels'][row['uid']]
    key = facts.identity(plan, row)
    cell, size, launch = row['cell'], kernel['recipe']['size'], row['launch']
    require(row.get('body', row.get('text')) == key['body'] and len(launch) == 12
            and launch[:7] == [cell['M'], cell['N'], cell['K'], 'T', key['index'], numeric(key['uid']), key['symbol']],
            'unbound launch')
    prediction = predict(cell, size, launch[8])
    require(prediction['starts'] == row['starts'], 'start count drift')
    return dict(**key, mapping_sha256=kernel['mapping_sha256'], prediction=prediction)


def replay(data, label, row, observed):
    """Decode OFF independently of any previous expected-axis assertion."""
    identity = '-'
    sources = {'A6': ['A7'], 'K1': ['K3'], 'K8': ['K6', 'K8']}[label]
    for source, ref in zip(sources, observed['receipts'], strict=True):
        attempt = data[source]['attempts'][ref['attempt']]
        require(facts.reference(source, ref['attempt'], attempt) == ref, 'wrong receipt')
        raw = attempt['stdout']
        packet, = [bytes.fromhex(line.split()[-1]) for line in raw.splitlines() if line.startswith('BIND 0 ')]
        require(unpack_from('<I', packet, 4)[0] == row['launch'][8], 'actual OFF control changed')
        if source == 'A7':
            outputs, _ = facts.demand.validation(row, data['A6']['kernels'][row['uid']], raw)
            values = [[outputs[axis, arm][0] for axis in AXES] for arm in (0, 1)]
        else:
            stage = {'K3': 'probe', 'K6': 'gate', 'K8': 'measure'}[source]
            frame = facts.probe.decode(row, raw, stage, identity)
            identity = frame['identity']
            values = [[frame['outputs'][axis][arm][0] for axis in AXES] for arm in (0, 1)]
        for method, pair in zip(('off', 'uso1'), values, strict=True):
            require(dict(zip(AXES, pair)) == observed[method + '_differences'], 'changed axis count')
        require(values[1] == [0, 0], 'USO1 gate failed')
    return observed['off_differences']


def document():
    git('merge-base', '--is-ancestor', PIN, 'origin/polymorphic-tensile')
    raw = verified(SOURCE, PIN)
    archive = parse(raw)
    data, pins = facts.sources()
    require(all(archive['evidence'][key] == pin for key, pin in pins.items()), 'source pin drift')
    cases, totals = [], Counter()
    for label, plan_name, count in [('A6', 'A6', 111), ('K1', 'K1', 8), ('K8', 'K5', 19)]:
        plan, records = data[plan_name], archive['facts'][label]
        observations = unique((item['id'], item) for item in records['cases'] + records['unverified'])
        require(len(observations) == len(plan['rows']) == count and records['plan'] == plan_name, 'missing scope')
        for row in plan['rows']:
            case = forecast(plan, row)
            observed = observations.pop(case['id'])
            require(all(case[key] == observed[key] for key in ('uid', 'index', 'body', 'problem', 'symbol')),
                    'wrong case identity')
            prediction = case['prediction']
            if 'reason' in observed:
                require(label == 'K8' and observed['reason'] == facts.panel.REASON, 'unregistered loss')
                outcome = None
                bucket = 'missing'
            else:
                outcome = compare(prediction, replay(data, label, row, observed))
                bucket = '+'.join(outcome['failed']) or 'neither'
            group = prediction['driver'] if prediction['starts'] > 1 else 'inactive'
            totals[f'{label}/{group}/{bucket}'] += 1
            cases.append(dict(**case, frame=label, observed=outcome))
    for field in ('uid', 'body'):
        unique((case[field], case) for case in cases)
    valid = [case for case in cases if case['observed'] is not None]
    require(len(valid) == 129, 'partial support')
    violations = [case['id'] for case in valid if case['observed']['violations']]
    return dict(schema='codex-detaxis/retrospective/1', edit_ops=['retain OFF for invariant-axis request (hypothesis)'],
                nodes=['StaggerUMapping', 'SU_eff', 'K_START_SPREAD', 'ROW_UNIFORM', 'COL_UNIFORM'], edges=EDGES,
                regime='gfx942 TN, GSU=1, batch=1; A6 f16, K1/K8 bf16. Retrospective only.',
                predicted_delta=dict(path=EDGES, time=None, bitwise='zero differences on each preserved axis'),
                measured_delta=dict(time=None, tested=len(valid), missing=len(cases) - len(valid),
                                    violations=violations, counts=dict(totals)),
                evidence=dict(commit=PIN, path=SOURCE, sha256=sha(raw), join='facts[frame] by id, then receipts'),
                cases=cases)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = document()
    print(report['measured_delta'])
    publish(OUTPUT, encode(report), args.write)
