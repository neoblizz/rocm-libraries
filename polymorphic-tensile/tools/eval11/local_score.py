#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.local_score seal|reveal|score [--write]  # E27."""

import argparse
import math
from statistics import median
import subprocess

from eval10 import score as legacy
from eval11 import audit, gf, local_release, local_run, score, timed
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import trace
from perfwave9.noise import uid_drifts
from perfwave9.panel import compact, save
from perfwave9.worker import PTQ


MIN_LOG_FLOOR = .035


def resolution(case, first, repeat, drifts):
    others = [gap for key, gap in drifts.items() if key != case]
    require(others, 'no independent GF floor')
    between = max(MIN_LOG_FLOOR, median(others))

    def threshold(run):
        edit, clone = run['ST'], run['SU']
        effect = legacy.log_ratio(edit['observed'])
        log_floor = max(between, abs(legacy.log_ratio(clone['observed'])))
        mirror = max(edit['floor'], clone['floor'])
        signed_limit = math.copysign(log_floor, effect)
        floor = max(mirror, 100 * abs(math.expm1(signed_limit)))
        return floor, abs(effect) > log_floor and abs(edit['observed']) > mirror

    floor, above = threshold(first)
    replica_floor, replica_above = threshold(repeat)
    cost = first['ST']['observed']
    small = abs(cost) < 3
    confirmed = replica_above and cost * repeat['ST']['observed'] > 0
    return dict(between_log=between, between_pp=100 * math.expm1(between), floor_pp=floor,
                repeat_floor_pp=replica_floor, small=small, confirmed=confirmed, resolved=above and (not small or confirmed))


def labels(frame, evidence, config):
    pairs = {(row['phase'], row['case']): {pair: legacy.measure(samples) for pair, samples in row['pairs'].items()}
             for row in evidence['records']}
    cases = frame['replicate']
    require(len(pairs) == 2 * len(cases) == len(evidence['records']) and cases == [row['id'] for row in frame['rows']],
            'GF needs all independent repeats')
    drifts = uid_drifts(dict(case=case, dp_pct=pairs['first', case]['ST']['observed'],
                             repeat_pct=pairs['repeat', case]['ST']['observed']) for case in cases)
    records = []
    for row in frame['rows']:
        case = row['id']
        first, repeat = pairs['first', case], pairs['repeat', case]
        name, arms, order = trace.decode(config['jobs'][case]['command'])
        require(name == case and set(order) == {'ST', 'SU'}, 'wrong GF comparison')
        identity = {key: row[key] for key in ('uid', 'body', 'code', 'index', 'symbol', 'problem', 'ga', 'logic_file',
                                             'natural', 'parts', 'dtype', 'layout', 'size_class')}
        records.append(dict(case=case, **identity, gpu=0, pair='ST', cell=row['noise_cell'], direction=legacy.direction(row),
                            observed=first['ST']['observed'], first=first['ST'], repeat=repeat['ST'],
                            clone=first['SU'], clone_repeat=repeat['SU'], drift_log=drifts[case],
                            launches=[len(arms[arm][2]) for arm in 'ST'], workspace_bytes=[int(arms[arm][1]) for arm in 'ST'],
                            **resolution(case, first, repeat, drifts)))
    return b''.join(map(compact, records))


def validate(evidence):
    start = evidence['start']
    pin = start['commit']
    receipt = local_release.check(pin)
    timed.order(receipt, start['publication'])
    require(git('log', '-1', '--no-walk', '--format=%cI', pin) == start['publication']['committed']
            and start['freeze'] == sha(compact(receipt)) and start['prices'] == {
                name: peer['sha256'] for name, peer in receipt['peers'].items()}, 'GF timing before freeze')
    frame, digest, _ = gf.plan(receipt['registration']['revision'])
    require(digest == receipt['plan_sha256'], 'changed GF plan')
    config = parse(verified(gf.path('jobs.json'), pin))
    gate = parse(verified(gf.path('gate.json'), pin))
    local_run.verify('measure', evidence, config, {item['case']: item['gates'] for item in gate['records']})
    return frame, receipt, labels(frame, evidence, config)


def disclose(reveal):
    witness = audit.permission('GF') if reveal else None
    evidence = local_run.collect('measure')
    _, _, raw = validate(evidence)
    private = local_run.folder('measure') / 'labels.jsonl'
    record = audit.commitment('GF', evidence, raw)
    require(not gf.path('labels.jsonl').exists() and not gf.path('trace.json').exists(), 'already disclosed')
    require(max(len(raw), len(compact(evidence))) < 5_000_000, 'oversized GF evidence')
    save(gf.path('commitment.json'), compact(record), not reveal)
    save(private, raw, not reveal)
    if reveal:
        save(gf.path('reveal.json'), compact(witness), True)
        save(gf.path('trace.json'), compact(evidence), True)
        save(gf.path('labels.jsonl'), raw, True)
    print('GF labels SHA-256', sha(raw))


def windows(evidence):
    chunks, records = evidence['chunks'], evidence['records']
    return dict(suite_s=(records[-1]['end_ns'] - records[0]['start_ns']) / 1.e9,
                calls_s=sum(item['end_ns'] - item['start_ns'] for item in records) / 1.e9,
                locks=len(chunks), lock_s=sum(item['lock_s'] for item in chunks),
                longest_lock_s=max(item['lock_s'] for item in chunks), idle_pct=None,
                reason='WSL has no GPU busy samples. Suite spans first to last process including unlocked gaps.')


def publish(write):
    witness = parse(gf.path('reveal.json').read_bytes())
    publication = witness['commitment']
    commitment = parse(verified(gf.path('commitment.json'), publication['revision']))
    trace_raw = gf.path('trace.json').read_bytes()
    evidence = parse(trace_raw)
    frame, receipt, raw = validate(evidence)
    require(publication['branch'] == gf.PUBLISHER and 'GF' in witness['all_registered']
            and commitment == audit.commitment('GF', evidence, raw)
            and raw == gf.path('labels.jsonl').read_bytes(), 'GF commitment or disclosure mismatch')
    observations = [parse(line) for line in raw.splitlines()]
    for item in observations:
        item['predicted_pct'] = receipt['rows'][item['case']]
    start = evidence['start']
    source = dict(labels_sha256=sha(raw), trace_sha256=sha(trace_raw), release_sha256=start['freeze'],
                  forecasts=start['prices'], receipt_commit=start['commit'], commitment_commit=publication['revision'])
    report = dict(score.evaluate(frame, observations), source=source, windows=windows(evidence),
                  noise=dict(minimum_log=MIN_LOG_FLOOR, median_drift_log=median(row['drift_log'] for row in observations),
                             median_absolute_clone_pp=median(abs(row['clone']['observed']) for row in observations)))
    data = compact(report)
    target = gf.path('score.json')
    save(target, data, write)
    measured = dict(file='graph/eval11/gf-labels.jsonl', sha256=sha(raw), bodies=len(observations),
                    key='case, observed; first-pass ST median of paired block ratios', units='100 * (T / S - 1)',
                    report_sha256=sha(data), primary=report['primary'])
    graph = local_release.EDIT
    updated = compact(local_release.edit(receipt, measured))
    if write:
        require(graph.read_bytes() == compact(local_release.edit(receipt)), 'GF graph drift before reveal')
        graph.write_bytes(updated)
        entry = dict(session='codex-eval11', kind='eval11_score', panel='GF', evidence=str(target.relative_to(ROOT)),
                     bodies=len(observations), sha256=sha(data), elapsed_s=report['windows']['suite_s'], **local_run.GPU,
                     summary='GF: automatic GA2 ST and A/A, both passes on all bodies', **source)
        subprocess.run([PTQ, 'ledger-add', compact(entry).decode()], check=True)
    require(graph.read_bytes() == updated, 'GF measured graph drift')
    print('GF report', sha(data), report['primary'], report['windows'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('seal', 'reveal', 'score'))
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.action == 'score':
        publish(args.write)
    else:
        require(not args.write, 'only score takes --write')
        disclose(args.action == 'reveal')
