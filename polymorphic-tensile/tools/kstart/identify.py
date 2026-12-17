#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m kstart.identify ACQUISITION RAW [--write]."""

from math import expm1
import sys

from graph_origami.evidence import encode, publish, require, sha, verified
from guard import read
from kstart.acquire import checked
from kstart.contrast import contrast, identify
from kstart.frame import PATTERNS
from kstart.register import EDITS, graph
from kstart.registry import STORE
from kstart.worker import DESIGN, IDENTITY


def bitwise(outputs, arm):
    return dict(rows=outputs[f'rows:{arm}']['differences'], cols=outputs[f'cols:{arm}']['differences'])


def describe(values):
    for role in ('active', 'sham', 'adjusted', 'residual'):
        item = values[role]
        item.update(positive=sum(value > 0 for value in item['blocks']),
                    negative=sum(value < 0 for value in item['blocks']))
    return values


def summarize(row, data):
    record = {key: row[key] for key in IDENTITY}
    record.update(refusal=data['refusal'], axes={})
    if data['refusal'] is not None:
        return record
    original = row['launch'][8] >> 29
    outputs = data['outputs']
    require(set(data['blocks']) == {'M', 'N'} and data['packets'] == row['packets']
            and all(outputs[f'{pattern}:0'] == outputs[f'{pattern}:{2 + 2 * original}'] for pattern in PATTERNS),
            'not the registered probe')
    record.update(identity=data['identity'], version=data['version'], off=bitwise(outputs, 0), on=bitwise(outputs, 1),
                  original_axis='MN'[original], original_replayed=True,
                  host_at_least_event=sum(value >= 1 for value in data['host']))
    for position, name in enumerate('MN'):
        price = row['prices'][name]
        arm = 2 + position * 2
        require(all(outputs[f'{pattern}:1'] == outputs[f'{pattern}:{arm + 1}'] for pattern in PATTERNS),
                'one-start output mismatch')
        contrast_data = describe(contrast(data['blocks'][name], price['delta_pct']['ext']))
        record['axes'][name] = dict(contrast_data, spread=price['endpoints']['spread']['spread'],
                                    start_counts=price['endpoints']['spread']['starts'],
                                    spread_output=bitwise(outputs, arm), control_output=bitwise(outputs, arm + 1),
                                    control_equals_on=True)
    return record


def reduce(acquisition, publication):
    data = checked('probe', acquisition, publication)
    plan = read(STORE / 'probe.json')
    rows = [summarize(row, data[row['id']]) for row in plan['rows']]
    estimates = identify(rows)
    evidence = dict(design=DESIGN, acquisition=acquisition, raw=publication,
                    plan_sha256=sha(encode(plan)), raw_sha256=sha(verified(STORE / 'probe-raw.json', publication)))
    result = dict(schema='codex-kstart/identification/1', evidence=evidence, rows=rows, **estimates)
    observations = []
    for row in rows:
        for name in 'MN':
            item = dict(id=row['id'], uid=row['uid'], axis=name, refusal=row['refusal'])
            if row['refusal'] is None:
                axis = row['axes'][name]
                item.update(delta_pct=100 * expm1(axis['active']['log']), sham_pct=100 * expm1(axis['sham']['log']),
                            floor_log=axis['active']['floor'], adjusted_log=axis['adjusted']['log'],
                            residual_log=axis['residual']['log'], spread=axis['spread'])
            observations.append(item)
    edit = graph('identification', dict(evidence, detail='graph/origami/kstart/constants.json',
                                       detail_sha256=sha(encode(result))),
                 dict(registration='graph/edits/codex-kstart-probe.json', uncalibrated_pct=0,
                      path='StaggerU -> finite driver spread Q -> optional signed log-time correction'),
                 dict(pairs=observations, signed_log_rate_by_axis=result['rates'], null='no incremental price'))
    return result, edit


if __name__ == '__main__':
    require(len(sys.argv) in (3, 4) and sys.argv[3:] in ([], ['--write']), __doc__)
    result, evidence = reduce(*sys.argv[1:3])
    for path, payload in [(STORE / 'constants.json', result), (EDITS / 'codex-kstart-identification.json', evidence)]:
        publish(path, encode(payload), bool(sys.argv[3:]))
    print(result['decision'], result['axes'])
    for row in result['rows']:
        print(row['index'], row['refusal'] or ', '.join(
            '%s %+.4f%% / %.4f%% floor' % (name, 100 * axis['active']['log'], 100 * axis['active']['floor'])
            for name, axis in row['axes'].items()))
