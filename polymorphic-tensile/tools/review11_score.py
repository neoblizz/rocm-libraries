#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_score.py EVALUATOR_REVISION {--signs | --files | PANEL ...} (after public reveal)."""

from collections import Counter, defaultdict
from datetime import datetime
import json
from math import isclose, log1p
from pathlib import Path
import sys

import numpy as np
from scipy.stats import spearmanr

from review9_clock import blob, git, require, sha
from review10_gate import batch, opening, same_arm
from review10_pool import audit as pool_audit
from review10_pressure import bootstrap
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
    packets = 'packets.json' if panel == 'L15' else 'packets.tsv'
    for filename, digest in [('jobs.json', start['jobs_sha256']), (packets, release['packets_sha256'])]:
        require(sha(blob(receipt, prefix + filename)) == digest == sha(blob(revision, prefix + filename)),
                'timed packet drift: ' + filename)
    if panel == 'L15':
        stream_release(receipt, prefix, release, raw)
    require(frame['forecasts'].keys() == release['peers'].keys() == start['prices'].keys(), 'peer set')
    if panel == 'GF':
        lower = datetime.fromtimestamp(trace['records'][0]['start_ns'] / 1e9).astimezone().isoformat()
        require(datetime.fromisoformat(start['publication']['verified_at']) < datetime.fromisoformat(lower),
                'unverified local run')
    else:
        lower = corrected(trace)
    publication = start['publication']
    require(publication['revision'] == receipt and datetime.fromisoformat(publication['pushed']) <
            datetime.fromisoformat(lower), 'timing before receipt')
    return projections(revision, panel, prefix, trace, release, frame, lower, raw)


def stream_release(receipt, prefix, release, raw):
    registration = release['registration']
    timeline = [registration['k4'], registration, registration['admission'], release['peers']['codex-sk11']]
    for event, pin in zip(timeline, ['359f4dadf66', 'f647b5253a4', '08307130c5a', '64281460328'], strict=True):
        require(event['revision'] == git('rev-parse', pin).decode().strip(), 'changed L15 pin')
    for earlier, later in zip(timeline, timeline[1:]):
        require(datetime.fromisoformat(earlier['pushed']) <= datetime.fromisoformat(later['committed']),
                'L15 registration order')
    frozen = json.loads(blob(receipt, 'orchestration/ledger/frozen.json'))
    require(sha(raw) == frozen['polymorphic-tensile/' + prefix + 'release.json']['sha256'] and
            all(sha(blob(receipt, name)) == value for name, value in release['staged'].items()), 'L15 snapshot')
    for file in ('plan', 'jobs', 'packets', 'screen', 'gate'):
        path = prefix + file + '.json'
        require(blob(receipt, path) == blob('08307130c5a', path), 'changed L15 admission')


def corrected(trace):
    windows = trace['windows']
    before, pool, after = windows['clock_bracket_s']
    first = min(datetime.fromisoformat(batch['started']).timestamp() for batch in trace['batches'].values())
    lower, upper = windows['first_batch_bracket']
    require(before <= after and all(abs(first + offset - pool - datetime.fromisoformat(stamp).timestamp()) < .0011
            for offset, stamp in ((before, lower), (after, upper))), 'clock correction')
    require(datetime.fromisoformat(trace['start']['publication']['verified_at']).timestamp() <= before,
            'timing before verification')
    print('suite', windows['dispatch'], windows['suite_s'], 'idle', windows['idle_pct'], 'offset', windows['offset_s'])
    return lower


def projections(revision, panel, prefix, trace, release, frame, lower, raw):
    start = trace['start']
    receipt, publication = start['commit'], start['publication']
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
        if cohort == 'L12':
            withdrawal(disclosed, registry, witnesses)
            continue
        if cohort == 'W':
            require(set(witnesses) == {'codex-cpu11'}, 'W peer')
            witness = witnesses['codex-cpu11']
            name = 'graph/cpu11/held-w.json'
            raw_price = blob('b841f74aa34', name)
            registry_entry = json.loads(blob('b841f74aa34', 'orchestration/ledger/frozen.json'))
            reveal_time = int(git('show', '-s', '--format=%ct', disclosed))
            require(witness['revision'].startswith('b841f74aa34') and witness['sha256'] == sha(raw_price) ==
                    registry_entry['polymorphic-tensile/' + name]['sha256'] and json.loads(raw_price)['plan_sha256'] ==
                    sha(blob(disclosed + '^', registry + 'plan.json')) and datetime.fromisoformat(witness['pushed']) <=
                    datetime.fromisoformat(witness['verified_at']) and
                    datetime.fromisoformat(witness['verified_at']).timestamp() <= reveal_time, 'W forecast not closed')
            continue
        saved = json.loads(blob(disclosed + '^', registry + 'release.json'))
        require(saved['peers'].keys() == witnesses.keys() == json.loads(blob(disclosed, registry + 'plan.json'))[
                'forecasts'].keys(), 'open forecast')
        for owner, witness in witnesses.items():
            require(all(witness[key] == saved['peers'][owner][key] for key in ('pushed', 'revision', 'sha256')),
                    'changed P7 witness')
    print(panel, 'receipt', receipt[:11], publication['pushed'], 'first', lower, 'seal', pin[:11],
          'labels', sha(labels), 'registered', sorted(reveal['all_registered']))
    return frame, prices, list(map(json.loads, labels.splitlines()))


def withdrawal(disclosed, registry, witnesses):
    pin = '2cba5dff966'
    git('merge-base', '--is-ancestor', pin, disclosed + '^')
    raw = blob(pin, registry + 'terminal.json')
    terminal = json.loads(raw)
    frozen = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    require(sha(raw) == witnesses['terminal_sha256'] == frozen['polymorphic-tensile/' + registry + 'terminal.json'][
            'sha256'] and raw == blob(disclosed, registry + 'terminal.json') and witnesses['revision'].startswith(pin),
            'withdrawal not frozen')
    require(all(terminal[key] == witnesses[key] for key in ('plan', 'refusal', 'owner', 'request', 'steering',
            'status', 'timed_slots')) and terminal['timed_slots'] == 0 and not terminal['scored'], 'withdrawal drift')
    for field in ('plan', 'refusal', 'multiples'):
        require(sha(blob(disclosed, registry + field + '.json')) == terminal[field], 'retired evidence')
    for suffix in ('gate.json', 'release.json', 'commitment.json', 'trace.json', 'labels.jsonl', 'score.json'):
        require(not git('ls-tree', '--name-only', disclosed, '--', ':(top)polymorphic-tensile/' + registry + suffix),
                'retired panel used')


def transcripts(revision, panel, prefix, folder, *, replay=None):
    trace = pool_audit(*(replay or (revision, prefix + 'trace.json')), folder)
    jobs = json.loads(blob(revision, prefix + 'jobs.json'))['jobs']
    if panel == 'L15':
        packets = json.loads(blob(revision, prefix + 'packets.json'))
        counts = {(case, arm): len(pair[arm]['launches']) for case, pair in packets.items() for arm in 'ST'}
    else:
        counts = Counter()
        for line in blob(revision, prefix + 'packets.tsv').decode().splitlines():
            case, arm, _, _, stage, *_ = line.split()
            require(int(stage) == counts[case, arm], 'packet order: ' + case)
            counts[case, arm] += 1
    require(counts.keys() == {(case, arm) for case in jobs for arm in 'ST'} and
            set(counts.values()) <= {1, 2}, 'unexpected launch set')
    visits = Counter()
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
                helpers = counts[case, arm] - 1
                require(next(stream) == f'CALLS {arm} 841 {841 * helpers}', 'helper count: ' + case + arm)
                visits[arm] += helpers
            require(next(stream) == 'END ' + case, case)
        require(next(stream, None) is None, name)
    print(panel, 'raw transcripts verified', len(trace['batches']), len(trace['rows']), len(trace['replicates']),
          'helper visits', dict(visits))
    return trace


def workstation(frame, labels, blind, trace, revision, prefix):
    from review10_timed import snapshot

    records = trace['records']
    planned = [(phase, row['id']) for phase in ('first', 'repeat') for row in frame['rows']]
    seal = json.loads(blob('40fc06cbd7e', prefix + 'commitment.json'))
    require(seal['descriptive_only'] and seal['trace_sha256'] == sha(blob(revision, prefix + 'trace.json')) and
            seal['labels_sha256'] == sha(blob(revision, prefix + 'labels.jsonl')) and not git(
                'ls-tree', '--name-only', revision, '--', ':(top)polymorphic-tensile/' + prefix + 'score.json'),
            'interrupted GF must remain unscored')
    terminal = json.loads(blob('40fc06cbd7e', prefix + 'terminal.json'))
    require(trace['terminal'] == terminal and terminal['failure']['rc'] == -11 and
            [(item['phase'], item['case']) for item in records] == planned[:397] and len(trace['chunks']) == 34,
            'wrong sealed population')
    graph = json.loads(blob(revision, 'graph/edits/codex-eval11-gf.json'))['measured_delta']
    require(graph['descriptive_only'] and graph['sha256'] == seal['labels_sha256'] and
            graph['first'] == 229 and graph['sealed_repeats'] == 168, 'GF graph')
    controllers = {0: 'start', 138: 'continuation', 289: 'resolution'}
    gates = {row['case']: row for row in blind['records']}
    offset = 0
    encoded_rows = b''
    for chunk in trace['chunks']:
        if offset in controllers:
            controller = trace[controllers.pop(offset)]
            proof = controller['publication']
            previous = records[offset - 1]['end_ns'] if offset else 0
            require(controller['commit'] == proof['revision'] and controller['freeze'] == trace['start']['freeze'] and
                    previous < datetime.fromisoformat(proof['verified_at']).timestamp() * 1e9 < records[offset]['start_ns'],
                    'controller boundary')
        count = chunk['count']
        batch_rows = records[offset:offset+count]
        encoded = ''.join(json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n' for row in batch_rows)
        encoded_rows += encoded.encode()
        require(chunk['commit'] == controller['commit'] and 0 < count <= 12 and chunk['offset'] == offset
                and 0 < chunk['lock_s'] < 300 and
                sha(encoded.encode()) == chunk['receipts_sha256'] and chunk['freeze'] == trace['start']['freeze'] and
                all(row['phase'] == chunk['phase'] for row in batch_rows), 'chunk binding')
        for field in ('before_gap', 'initial', 'final'):
            snapshot(chunk[field])
        offset += count
        if offset == 289:
            require(sha(encoded_rows) == json.loads(blob('27c4d3fcb5e', prefix + 'resolution.json'))['receipts_sha256'],
                    'changed 289 records')
    require(not controllers and offset == len(records) and sha(encoded_rows) == terminal['sealed_receipts_sha256'],
            'unlogged dispatch')
    measured = {}
    end = 0
    for item in records:
        case = item['case']
        require(end < item['start_ns'] < item['end_ns'] and item['rc'] == 0 and not item['failed'] and
                all(item[field] == gates[case][field] for field in ('command_sha256', 'device', 'gates')) and
                set(item['pairs']) == {'ST', 'SU'}, case)
        end = item['end_ns']
        measured[item['phase'], case] = {arm: measurement(pair[0]) for arm, pair in item['pairs'].items()}
    for row, label in zip(frame['rows'], labels, strict=True):
        case = label['case']
        require(case == row['id'] and label['descriptive_only'] and 'resolved' not in label and
                close(label['observed'], measured['first', case]['ST']['observed']), 'GF descriptive label')
        for phase, clone in [('first', 'clone'), ('repeat', 'clone_repeat')]:
            for field, pair in [(phase, 'ST'), (clone, 'SU')]:
                if (phase, case) not in measured:
                    require(label[field] is None, 'unsealed disclosure')
                else:
                    require(close(label[field]['observed'], measured[phase, case][pair]['observed']), 'GF observation')
    print('local locks', len(trace['chunks']), 'longest', max(row['lock_s'] for row in trace['chunks']))


def audit(revision, panel, archive=None):
    prefix = 'graph/eval11/' + panel.lower() + '-'
    trace = json.loads(blob(revision, prefix + 'trace.json'))
    frame, prices, labels = publication(revision, panel, prefix, trace)
    blind = json.loads(blob(revision, prefix + 'gate.json'))
    start = trace['start']
    if panel == 'GF':
        return workstation(frame, labels, blind, trace, revision, prefix)
    else:
        first, repeats = pool(blueprint=frame, blind=blind, trace=trace, prices=prices)
        resolved = resolutions(first, repeats)
    check_labels(panel, revision, prefix, frame, labels, resolved, first, repeats, start, prices)
    if panel == 'L15':
        endpoint_errors(trace, labels)
    if archive:
        transcripts(revision, panel, prefix, Path(archive).expanduser())


def pool(blueprint, blind, trace, prices):
    same_arm(blind, trace)
    start, end = trace['start'], trace['end']
    require(start['initial'] == end['codes'] == [0] * 8 and set(start['gpus']) == set(range(8)) and
            trace['device'] == blind['device'], 'machine or process failure')
    for meta in (start['before'], end['after']):
        require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], 'pool')
    first, repeats = [{key: measurement(row['pairs']['ST'][0]) for key, row in trace[field].items()}
                      for field in ('rows', 'replicates')]
    require(first.keys() == prices.keys() and sorted(repeats) == blueprint['replicate'] and all(
            trace['replicates'][case]['gpu'] == trace['rows'][case]['gpu'] for case in repeats), 'repeat binding')
    return first, repeats


def stream_rows(start, prefix, frame, labels):
    packets = json.loads(blob(start['commit'], prefix + 'packets.json'))
    helpers = Counter()
    require(frame['primary'] == {'seed': 11015, 'draws': 10000, 'GA4': ['F0', 'zero']} and
            frame['secondary'] == ['tree', 'parallel'] and len(labels) == 256, 'L15 design')
    for row, label in zip(frame['rows'], labels, strict=True):
        arms = [packets[row['id']][arm] for arm in 'ST']
        require(label['gsu'] == [arm['gsu'] for arm in arms] == [0, 0] and
                label['workspace_bytes'] == [arm['workspace'] for arm in arms] and
                label['workspace_bytes'][0] > label['workspace_bytes'][1] == 0 and
                label['launches'] == [len(arm['launches']) for arm in arms] == [1 + (row['kind'] == 'parallel'), 1]
                and label['kind'] == row['noise_cell'] == row['kind'] and label['cell'] == 'GA4/' + row['kind']
                and label['direction'] == 'GA4/workspace-removal', 'L15 edit')
        if row['kind'] == 'parallel':
            height, width, batch, _ = row['shape']
            elements = height * width * batch
            helper = arms[0]['launches'][1]
            vector = 2 if elements > 2048 and height % 2 == 0 else 1
            scalar_groups = (elements + 255) // 256
            groups = (scalar_groups + vector - 1) // vector
            require(helper['raw'][16:20] == [height, width, batch, row['parts']] and
                    helper['width'] == 256 and helper['groups'] == groups, 'L15 Double conversion geometry')
            helpers.update(parallel=1, different_grid=groups != scalar_groups,
                           different_rounds=(groups + 303) // 304 != (scalar_groups + 303) // 304)
        yield dict(row, ga=4, natural=row['parts'], parts=1, noise_cell=label['cell'])
    print('L15 serialized conversion vs scalar PostGSU proxy', dict(helpers))


def endpoint_errors(trace, labels):
    """Post hoc model-clock levels, not the registered median of within-block ratios."""
    held = json.loads(blob('64281460328', 'graph/sk11/held-l15.json'))['rows']
    groups = defaultdict(list)
    for label in labels:
        case = label['case']
        blocks = np.reshape(trace['rows'][case]['pairs']['ST'][0], (8, 4))
        paired = np.column_stack((blocks[:, 0] + blocks[:, 3], blocks[:, 1] + blocks[:, 2])) / 2
        paired[1::2] = paired[1::2, ::-1].copy()
        levels = np.median(paired, axis=0)
        require(np.allclose(levels, label['first']['median_us'], atol=1e-10, rtol=0), 'endpoint median')
        model = np.array([held[case]['cycles'][arm][0] for arm in 'ST']) / 2100
        require(close(model[1] - model[0], held[case]['F0']['delta_ns_at_model_clock'] / 1000), 'model clock')
        groups[label['kind']].append(model / levels)
    for kind, values in groups.items():
        ratios = np.asarray(values)
        print('L15 model / measured S,T', kind, len(values), np.median(ratios, axis=0),
              'over', np.sum(ratios > 1, axis=0), 'minimum', ratios.min(axis=0))


def stream_bias(cases, resolved, prices, stats, seed, errors):
    actual = np.array([resolved[case]['observed'] for case in cases])
    forecast = np.array([prices[case]['F0'] for case in cases])
    values = {'log': np.log1p(actual / 100) - np.log1p(forecast / 100), 'pp': actual - forecast}
    samples = bootstrap(values, seed)
    for unit, residual in values.items():
        saved = stats['observed_minus_F0'][unit]
        require(close(saved['median'], np.median(residual)) and
                np.allclose(saved['interval95'], np.percentile(samples[unit], [2.5, 97.5]), rtol=0, atol=1e-10) and
                [saved[key] for key in ('negative', 'ties', 'positive')] ==
                [sum(residual < 0), sum(residual == 0), sum(residual > 0)], 'L15 signed bias')
    contrast = stats['comparisons']['F0 minus zero']
    point, lower, upper, _ = primary_interval(errors, 'F0', 'zero', seed)
    require(np.allclose([contrast['difference'], *contrast['interval95']], [point, lower, upper], rtol=0, atol=1e-10),
            'L15 contrast')
    print('GA4', len(cases), 'contrast', point, lower, upper, 'bias', stats['observed_minus_F0']['log'],
          'gains', stats['methods']['F0']['gains'], 'closer than zero', sum(errors['F0'] < errors['zero']))


def check_labels(panel, revision, prefix, frame, labels, resolved, first, repeats, start, prices):
    if panel == 'L15':
        frame = dict(frame, rows=list(stream_rows(start, prefix, frame, labels)))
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
        errors = check_group(cases, resolved, prices, methods, stats, True)
        if panel == 'L15':
            stream_bias(cases, resolved, prices, stats, seed, errors)
    summaries = {'GA4': report['population']} if panel == 'L15' else report['summaries']
    for group, stats in summaries.items():
        cases = [row['id'] for row in frame['rows'] if 'GA' + str(row['ga']) == group]
        if not cases:
            require(stats == dict(n=0, reason='untested: no supply') and group not in report['primary'],
                    'unsupported group')
            continue
        actual = [log1p(first[case]['observed'] / 100) for case in cases]
        count = sum(resolved[case]['resolved'] for case in cases)
        require(stats['n'] == len(cases) and count == stats['resolved'] and
                close(count / len(cases), stats['resolved_fraction']), 'resolution')
        errors = check_group(cases, resolved, prices, stats['rank'], stats, False)
        if panel == 'L15':
            stream_bias(cases, resolved, prices, stats, seed, errors)
            layouts = np.array([row['layout'] for row in frame['rows']])
            for layout in sorted(set(layouts)):
                keep = layouts != layout
                print('post hoc gap without', layout,
                      np.median(errors['F0'][keep]) - np.median(errors['zero'][keep]))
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


def file_sensitivity(revision):
    """Delete one logic file at a time, not one body; no new pass criterion."""
    baseline = {row.get('logic_file') or row['filename'] for panel in ('l', 'l2')
                for row in json.loads(blob(revision, f'graph/eval10/{panel}-coverage.json'))['rows'].values()}
    exposure = Counter()
    retired = json.loads(blob(revision, 'graph/eval11/l12-plan.json'))['rows']
    excluded = {key: {row[key] for row in retired} for key in ('id', 'uid', 'symbol', 'body', 'problem')}
    seen = {key: set() for key in excluded}
    for panel in 'a l3 l4 l5 l6 l7 l8 l11 l9 l13 l14 l15'.split():
        prefix = 'graph/eval11/' + panel + '-'
        labels = blob(revision, prefix + 'labels.jsonl')
        release = blob(revision, prefix + 'release.json')
        seal = json.loads(blob(revision, prefix + 'commitment.json'))
        require(sha(labels) == seal['labels_sha256'] and sha(release) == seal['receipt_sha256'], panel)
        frozen = json.loads(release)
        rows = list(map(json.loads, labels.splitlines()))
        plan = json.loads(blob(revision, prefix + 'plan.json'))['rows']
        require(len(rows) == len(plan) and {row['case']: row['logic_file'] for row in rows} ==
                {row['id']: row['logic_file'] for row in plan}, 'plan/label coverage: ' + panel)
        for key, prior in seen.items():
            values = {row[key] for row in plan}
            require(len(values) == len(plan) and values.isdisjoint(prior) and values.isdisjoint(excluded[key]),
                    (panel, key, 'duplicate or retired identity'))
            prior.update(values)
        primary = json.loads(blob(revision, prefix + 'score.json'))['primary']
        require(primary.keys() == {key for key in frozen['primary'] if key.startswith('GA')}, 'primary set')
        for cell, result in primary.items():
            methods = frozen['primary'][cell]
            selected = [row for row in rows if 'GA' + str(row['ga']) == cell]
            files = np.array([row['logic_file'] for row in selected])
            errors = np.array([[abs(log1p(frozen['rows'][row['case']][method] / 100) - log1p(row['observed'] / 100))
                                for method in methods] for row in selected])

            def gap(mask):
                left, right = np.median(errors[mask], axis=0)
                return left - right

            require(len(selected) == result['n'] and close(gap(slice(None)), result['difference']), 'file mask')
            names, counts = np.unique(files, return_counts=True)
            individual = [gap(files == name) for name in names]
            omitted = [gap(files != name) for name in names] if len(names) > 1 else []
            novel = set(names) - baseline - exposure.keys()
            print(panel, cell, len(files), 'largest', max(counts), 'negative within file',
                  sum(value < 0 for value in individual), '/', len(names), 'new files', len(novel),
                  'new-file bodies', sum(name in novel for name in files), 'pooled', result['difference'],
                  'delete one range', (min(omitted), max(omitted)) if omitted else None)
        exposure.update(row['logic_file'] for row in rows)
    print('bodies', sum(exposure.values()), 'files', len(exposure), 'baseline', len(baseline),
          'overlap', len(baseline & exposure.keys()), 'cumulative', len(baseline | exposure.keys()),
          'top 20 bodies', sum(count for _, count in exposure.most_common(20)))


def signs(revision):
    """Reconstruct S30 (with A) and S33 (without A) and show panel sensitivity."""
    totals, panels, files = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    for name in 'a l3 l4 l5 l6 l7 l8 l9 l11 l13 l14'.split():
        prefix = 'graph/eval11/' + name + '-'
        labels = blob(revision, prefix + 'labels.jsonl')
        release = blob(revision, prefix + 'release.json')
        seal = json.loads(blob(revision, prefix + 'commitment.json'))
        require(sha(labels) == seal['labels_sha256'] and sha(release) == seal['receipt_sha256'], name)
        prices = json.loads(release)['rows']
        for label in map(json.loads, labels.splitlines()):
            price = prices.pop(label['case'])
            observed, resolved = label['observed'], label['resolved']
            removal = label['natural'] > 1
            require((removal and label['parts'] == 1) or (not removal and label['parts'] > 1), 'direction')
            direction = 'remove' if removal else 'add'
            row = Counter(n=1, resolved=int(resolved), gains=int(resolved and observed < 0))
            totals['all', direction].update(row)
            if name == 'a':
                continue
            for method in ('F0', 'Fp', 'F2+GA3'):
                call = price[method] < 0
                diff = int(resolved and price[method] * observed > 0) - int(resolved and observed > 0)
                data = Counter(row, calls=int(call), wins=int(call and resolved and observed < 0),
                               losses=int(call and resolved and observed > 0), unresolved=int(call and not resolved),
                               net=diff)
                totals[method, direction, label['ga']].update(data)
                if removal and method == 'Fp':
                    require(call == (price['F0'] < 0), 'different F0 and Fp removal calls')
                    panels[name].update(data)
                    files[label['logic_file']].update(data)
        require(not prices, 'missing observations')
    for key, counts in totals.items():
        print(*key, dict(counts))
    overall = Counter()
    for name, counts in panels.items():
        overall.update(counts)
        print(name, 'removals', dict(counts))
    print('pooled removals', dict(overall))
    for groups in (panels, files):
        net = [overall['net'] - item['net'] for item in groups.values()]
        print('leave one out', len(groups), min(net), max(net))


if __name__ == '__main__':
    if sys.argv[2:] == ['--files']:
        file_sensitivity(sys.argv[1])
    elif sys.argv[2:] == ['--signs']:
        signs(sys.argv[1])
    else:
        for group in sys.argv[2:]:
            audit(sys.argv[1], *group.split(':', 1))
