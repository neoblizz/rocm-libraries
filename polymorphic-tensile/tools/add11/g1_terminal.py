#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.g1_terminal [--write] (E55 descriptive disclosure only)."""

import argparse
from datetime import datetime
from statistics import median

from add11 import g1_receipts as receipts, g1_replay, g1_score, replay
from graph_origami.evidence import encode, parse, publish, require, sha, unique
from perfwave9.panel import compact


SEAL = '40fc06cbd7eebfdc5146c0b50b257deb8074488b'
DISCLOSURE = '522b3e8d7df3f66640e20d71c198a9dd84b8e716'


def boundary(evidence, jobs):
    stop = evidence['terminal']
    cases = jobs['replicate']
    failure = stop['failure']
    require(evidence['schema'] == 'eval11/gf-interrupted/1' and stop['schema'] == 'eval11/gf-terminal/1' and
            stop['first'] == len(cases) == 229 and stop['repeat'] == 168 and stop['unsealed'] == 4 and
            stop['missing'] == 57 and stop['replaced'] == 11 and stop['locks'] == len(evidence['chunks']) == 34 and
            len(evidence['records']) == stop['sealed'] == 397, 'not the E53 terminal boundary')
    case = cases[stop['repeat'] + stop['unsealed']]
    require(failure['case'] == case and failure['phase'] == 'repeat' and failure['rc'] == -11 and
            evidence['records'][-1]['end_ns'] < failure['start_ns'] < failure['end_ns'] and
            failure['command_sha256'] == sha(jobs['jobs'][case]['command'].encode()) and
            failure['raw_sha256'] == sha(b'\nSTDERR\n'), 'wrong terminal invocation')
    return [('first', case) for case in cases] + [('repeat', case) for case in cases[:stop['repeat']]]


def audit(evidence, jobs, proof):
    start, stop = evidence['start'], evidence['terminal']
    order = boundary(evidence, jobs)
    artifacts = stop['artifacts']
    require(compact(stop) == replay.blob(SEAL, 'GF', 'terminal.json') == replay.blob(DISCLOSURE, 'GF', 'terminal.json')
            and start['commit'] == proof['timing'] and stop['commit'] == evidence['resolution']['commit'] and
            all(sha(compact(evidence[key])) == artifacts[key + '.json'] for key in ('start', 'continuation', 'resolution'))
            and sha(compact(stop['failure'])) == artifacts['nonzero.json'] and
            receipts.ledger_digest(evidence['chunks']) == artifacts['ledger/ledger.jsonl'] and
            sha(b''.join(map(compact, evidence['records']))) == stop['sealed_receipts_sha256'], 'E53 receipt drift')
    first_call = evidence['records'][0]['start_ns'] / 1.e9
    require(datetime.fromisoformat(proof['publication']).timestamp() <
            datetime.fromisoformat(start['publication']['pushed']).timestamp() < first_call, 'GF start chronology')
    epochs = g1_replay.epochs(proof, jobs, evidence)
    return receipts.check_order(evidence, jobs, proof['receipt_sha256'], order, **epochs)


def describe(plan, records, gates, raw):
    pairs = unique(((entry['phase'], entry['case']), g1_score.measurements(entry, gates[entry['case']]))
                   for entry in records)
    rows = []
    for source in plan['rows']:
        case = source['id']
        first, repeat = pairs['first', case], pairs.get(('repeat', case), {})
        rows.append(dict(case=case, uid=source['uid'], body=source['body'], logic_file=source['logic_file'],
                         observed=first['ST']['observed'], first=first['ST'], clone=first['SU'], descriptive_only=True,
                         repeat=repeat.get('ST'), clone_repeat=repeat.get('SU')))
    require(len(rows) == len({row['body'] for row in rows}) == 229 and
            sum(row['repeat'] is not None for row in rows) == 168 and b''.join(map(compact, rows)) == raw,
            'different E55 descriptive labels')
    return dict(descriptive_only=True, first=len(rows), sealed_repeats=168, missing_repeats=61,
                median_observed_pct=median(row['observed'] for row in rows),
                median_absolute_clone_pp=median(abs(row['clone']['observed']) for row in rows),
                file='graph/eval11/gf-labels.jsonl', sha256=sha(raw), field='observed; first ST only',
                units='100*(T/S-1), median paired ratio', score=None)


def run(write):
    proof, _, gates, jobs, _, record = g1_replay.released(DISCLOSURE, descriptive=True)
    samples = replay.blob(DISCLOSURE, 'GF', 'trace.json')
    raw = replay.blob(DISCLOSURE, 'GF', 'labels.jsonl')
    require(proof['commitment'] == SEAL and sha(samples) == proof['trace_sha256'] and
            sha(raw) == proof['labels_sha256'], 'different GF disclosure')
    evidence = parse(samples)
    locks = audit(evidence, jobs, proof)
    plan = parse(replay.blob(DISCLOSURE, 'GF', 'plan.json'))
    summary = describe(plan, evidence['records'], gates, raw)
    record.update(schema='add11/gf-descriptive/1', measured_delta=summary,
                  disposition='D23 terminal failure. No score, resolution, transfer claim, deployment or retry.')
    record['evidence'].update(prices=receipts.FREEZE, receipts=proof, sealed_locks=locks, terminal=evidence['terminal'],
                              replay='tools/add11/g1_terminal.py:boundary,audit,describe')
    publish(g1_replay.RESULT, encode(record), write)
    print('GF descriptive only:', summary, locks)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    run(parser.parse_args().write)
