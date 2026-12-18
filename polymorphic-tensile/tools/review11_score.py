#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_score.py EVALUATOR_REVISION PANEL ... (after public reveal)."""

from collections import Counter
from datetime import datetime
import json
from math import isclose, log1p
from pathlib import Path
import sys

from scipy.stats import spearmanr

from review9_clock import blob, git, require, sha
from review10_gate import batch, opening, same_arm
from review10_pool import audit as pool_audit
from review10_score import check_group, measurement, primary_interval, resolutions


def close(actual, reference):
    return isclose(actual, reference, abs_tol=1e-10, rel_tol=0)


def publication(revision, panel, prefix, trace):
    start = trace['start']
    receipt = start['commit']
    raw = blob(receipt, prefix + 'release.json')
    release = json.loads(raw)
    require(sha(raw) == start['freeze'] and raw == blob(revision, prefix + 'release.json'), 'changed release')
    plan = blob(receipt, prefix + 'plan.json')
    frame = json.loads(plan)
    require(sha(plan) == release['plan_sha256'] and plan == blob(revision, prefix + 'plan.json') and
            frame['primary'] == release['primary'] and frame['secondary'] == release['secondary'], 'plan drift')
    require(sha(blob(receipt, prefix + 'jobs.json')) == start['jobs_sha256'] and
            sha(blob(receipt, prefix + 'packets.tsv')) == release['packets_sha256'], 'timed packet drift')
    require(frame['forecasts'].keys() == release['peers'].keys() == start['prices'].keys(), 'peer set')
    windows = trace['windows']
    before, pool, after = windows['clock_bracket_s']
    first = min(datetime.fromisoformat(batch['started']).timestamp() for batch in trace['batches'].values())
    lower, upper = windows['first_batch_bracket']
    require(before <= after and all(abs(first + offset - pool - datetime.fromisoformat(stamp).timestamp()) < .0011
            for offset, stamp in ((before, lower), (after, upper))), 'clock correction')
    publication = start['publication']
    require(datetime.fromisoformat(publication['verified_at']).timestamp() <= before and
            publication['revision'] == receipt and datetime.fromisoformat(publication['pushed']) <
            datetime.fromisoformat(lower), 'timing before receipt')
    prices = {row['id']: {} for row in frame['rows']}
    for owner, peer in release['peers'].items():
        require(datetime.fromisoformat(peer['pushed']) <= datetime.fromisoformat(peer['verified_at']) <=
                datetime.fromisoformat(publication['committed']), 'forecast after evaluator freeze')
        name = peer['path'].removeprefix('polymorphic-tensile/')
        forecast = blob(peer['revision'], name)
        registry = json.loads(blob(peer['revision'], 'orchestration/ledger/frozen.json'))
        require(sha(forecast) == registry['polymorphic-tensile/' + name]['sha256'] == peer['sha256'] ==
                start['prices'][owner], 'forecast digest')
        document = json.loads(forecast)
        for case, item in document['rows'].items():
            vector = item['delta_pct']['gsu_strict']['edit']
            for key, value in zip(document['methods'], vector, strict=True):
                require(prices[case].setdefault(key, value) == value, 'different comparators')
    require(prices == release['rows'], 'price projection drift')
    reveal = json.loads(blob(revision, prefix + 'reveal.json'))
    pin = reveal['commitment']['revision']
    git('merge-base', '--is-ancestor', receipt, pin)
    git('merge-base', '--is-ancestor', pin, revision)
    committed = blob(pin, prefix + 'commitment.json')
    require(committed == blob(revision, prefix + 'commitment.json') and
            not git('ls-tree', '--name-only', pin, '--', ':(top)polymorphic-tensile/' + prefix + 'labels.jsonl'),
            'commitment not separate')
    commitment = json.loads(committed)
    require(commitment['timing_revision'] == receipt and commitment['receipt_sha256'] == sha(raw) and
            commitment['forecast_sha256'] == start['prices'] and panel in reveal['all_registered'], 'receipt mismatch')
    labels = blob(revision, prefix + 'labels.jsonl')
    require(sha(labels) == commitment['labels_sha256'], 'commitment broken')
    disclosed = git('log', '-1', '--diff-filter=A', '--format=%H', revision, '--',
                    ':(top)polymorphic-tensile/' + prefix + 'labels.jsonl').decode().strip()
    git('merge-base', '--is-ancestor', pin, disclosed + '^')
    plans = git('ls-tree', '--full-tree', '--name-only', disclosed + ':polymorphic-tensile/graph/eval11').decode().splitlines()
    plans = {name.removesuffix('-plan.json').upper() for name in plans if name.endswith('-plan.json')}
    require(plans == reveal['all_registered'].keys(), 'missing P7 panel')
    for cohort, witnesses in reveal['all_registered'].items():
        registry = 'graph/eval11/' + cohort.lower() + '-'
        saved = json.loads(blob(disclosed + '^', registry + 'release.json'))
        require(saved['peers'].keys() == witnesses.keys() == json.loads(blob(disclosed, registry + 'plan.json'))[
                'forecasts'].keys(), 'open forecast')
        for owner, witness in witnesses.items():
            require(all(witness[key] == saved['peers'][owner][key] for key in ('pushed', 'revision', 'sha256')),
                    'changed P7 witness')
    print('suite', windows['dispatch'], windows['suite_s'], 'idle', windows['idle_pct'], 'offset', windows['offset_s'])
    print(panel, 'receipt', receipt[:11], publication['pushed'], 'first', lower, 'seal', pin[:11],
          'labels', sha(labels), 'registered', sorted(reveal['all_registered']))
    return frame, prices, list(map(json.loads, labels.splitlines()))


def transcripts(revision, panel, prefix, folder):
    trace = pool_audit(revision, prefix + 'trace.json', folder)
    jobs = json.loads(blob(revision, prefix + 'jobs.json'))['jobs']
    for name in trace['batches']:
        info, stream = batch(folder / (name + '.json'))
        require(next(stream) == trace['device'], name)
        for case in info['cases']:
            row = trace['replicates' if info['replicate'] else 'rows'][case]
            require(row['gates'] == opening(stream, case, jobs[case]) and not row['failed'] and
                    next(stream) == 'PAIR ST', case)
            events, enqueues = row['pairs']['ST']
            require(len(events) == len(enqueues) == 32, case)
            for index, (event, enqueue) in enumerate(zip(events, enqueues, strict=True)):
                block, slot = divmod(index, 4)
                arm = int(slot in (1, 2)) ^ (block % 2)
                words = next(stream).split()
                require(words[:5] == ['SLOT', str(block), str(slot), str(arm), '48'] and
                        list(map(float, words[7:])) == [event, enqueue] and event > 0 and enqueue >= 0, case)
            for arm in 'ST':
                calls = next(stream).split()
                require(calls[:3] == ['CALLS', arm, '841'] and calls[3] in ('0', '841'), case)
            require(next(stream) == 'END ' + case, case)
        require(next(stream, None) is None, name)
    print(panel, 'raw transcripts verified')


def audit(revision, panel, archive=None):
    prefix = 'graph/eval11/' + panel.lower() + '-'
    trace = json.loads(blob(revision, prefix + 'trace.json'))
    frame, prices, labels = publication(revision, panel, prefix, trace)
    blind = json.loads(blob(revision, prefix + 'gate.json'))
    same_arm(blind, trace)
    start, end = trace['start'], trace['end']
    require(start['initial'] == end['codes'] == [0] * 8 and set(start['gpus']) == set(range(8)) and
            trace['device'] == blind['device'], 'machine or process failure')
    for meta in (start['before'], end['after']):
        require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], 'pool')
    first, repeats = [{key: measurement(row['pairs']['ST'][0]) for key, row in trace[field].items()}
                      for field in ('rows', 'replicates')]
    require(first.keys() == prices.keys() and sorted(repeats) == frame['replicate'] and all(
            trace['replicates'][case]['gpu'] == trace['rows'][case]['gpu'] for case in repeats), 'repeat binding')
    resolved = resolutions(first, repeats)
    for row, label in zip(frame['rows'], labels, strict=True):
        case = row['id']
        require(case == label['case'] and all(row[key] == label[key] for key in
                ('uid', 'symbol', 'problem', 'body', 'natural', 'parts', 'ga', 'logic_file')), 'label binding')
        require(close(label['observed'], first[case]['observed']) and close(label['floor_pp'], resolved[case]['combined'])
                and label['resolved'] == resolved[case]['resolved'], 'observation or noise drift')
    report = json.loads(blob(revision, prefix + 'score.json'))
    graph = json.loads(blob(revision, 'graph/edits/codex-eval11-' + panel.lower() + '.json'))
    require(graph['predicted_delta']['sha256'] == start['freeze'] and graph['measured_delta']['sha256'] ==
            sha(blob(revision, prefix + 'labels.jsonl')) and graph['measured_delta']['report_sha256'] ==
            sha(blob(revision, prefix + 'score.json')) and graph['measured_delta']['primary'] == report['primary'],
            'graph record drift')
    require(report['files'] == Counter(row['logic_file'] for row in frame['rows']) and
            report['bodies'] == len(first) and report['repeats'] == len(repeats), 'denominators')
    seed = frame['primary']['seed']
    require({cell for cell, stats in report['cells'].items() if stats['n']} ==
            {row['noise_cell'] for row in frame['rows']}, 'noise cells')
    for cell, stats in report['cells'].items():
        cases = [row['id'] for row in frame['rows'] if row['noise_cell'] == cell]
        if not cases:
            require(stats == dict(n=0, reason='untested: no supply'), 'unsupported cell')
            continue
        methods = set.intersection(*(set(prices[case]) for case in cases))
        check_group(cases, resolved, prices, methods, stats, True)
    for group, stats in report['summaries'].items():
        cases = [row['id'] for row in frame['rows'] if 'GA' + str(row['ga']) == group]
        actual = [log1p(first[case]['observed'] / 100) for case in cases]
        count = sum(resolved[case]['resolved'] for case in cases)
        require(stats['n'] == len(cases) and count == stats['resolved'] and
                close(count / len(cases), stats['resolved_fraction']), 'resolution')
        errors = check_group(cases, resolved, prices, stats['rank'], stats, False)
        for method, rank in stats['rank'].items():
            predicted = [log1p(prices[case][method] / 100) for case in cases]
            if min(len(set(predicted)), len(set(actual))) > 1:
                require(close(rank['rho'], spearmanr(predicted, actual)[0]), 'rank drift')
            else:
                require(rank['rho'] is None, 'constant rank')
        if group not in frame['primary']:
            continue
        left, right = frame['primary'][group]
        contrasts = [(right, report['primary'][group])]
        if right != 'zero':
            contrasts.append(('zero', stats['comparisons'][left + ' minus zero']))
        for other, published in contrasts:
            point, low, high, passed = primary_interval(errors, left, other, seed)
            require(all(close(value, expected) for value, expected in zip((point, low, high),
                    (published['difference'], *published['interval95']), strict=True)), 'paired interval')
            if other == right:
                require(published['upper_below_zero'] == passed and published['draws'] == 10000, 'decision')
            print(panel, group, count, '/', len(cases), left, other, point, low, high, stats['rank'][left]['rho'])
    if archive:
        transcripts(revision, panel, prefix, Path(archive).expanduser())


if __name__ == '__main__':
    for group in sys.argv[2:]:
        audit(sys.argv[1], *group.split(':', 1))
