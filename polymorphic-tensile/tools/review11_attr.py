#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_attr.py ATTR_REV EVAL_REV [--t19] [REVEALED_PANEL ...]."""

from collections import Counter, defaultdict
from datetime import datetime
import json
from math import log1p
from pathlib import Path
import sys

from review9_clock import blob, require, sha


def span(meta):
    return datetime.fromisoformat(meta['start']['started']), datetime.fromisoformat(meta['end']['ended'])


def widths(controls, kind):
    require(len(controls) == 8, 'lane calibration coverage')
    for control in controls.values():
        ratios = []
        for sample in control['copy_controls']:
            counts = sample['counts']
            if kind == 'R':
                total, wide, narrow = counts[4:7]
                require(wide + narrow <= total, 'read widths')
                volume = 64 * (total + wide) - 32 * narrow
            else:
                total, wide = counts[6:8]
                require(kind == 'W' and wide <= total, 'write widths')
                volume = 32 * (total + wide)
            ratios.append(volume / sample['size'])
        require(len(ratios) == 4 and ratios == control['bytes_over_copy'] and
                control['bytes_ok'] == all(.95 <= ratio <= 1.05 for ratio in ratios), 'copy calibration')


def byte_ranks(revision, panel, plan):
    from scipy.stats import spearmanr

    prefix = 'graph/attr11/t19/' + panel.lower()
    observed = {row['case']: log1p(row['observed'] / 100) for row in map(json.loads, blob(
        plan['evidence']['reveal'], 'graph/eval11/l8-labels.jsonl').splitlines()) if row['ga'] == 2}
    prices = {row['case']: row for row in map(json.loads, blob(revision, plan['path']).splitlines())}
    values = defaultdict(dict)
    for kind in ('r', 'w'):
        for row in map(json.loads, blob(revision, prefix + '-' + kind + '.jsonl').splitlines()):
            if row['invalid'] or row['sizes'] is None:
                continue
            case, sizes = row['case'], row['sizes']
            require(set(sizes) == {'S', 'T', 'Tp'}, 'L8A post')
            scale = 512 / prices[case]['padded']
            values[kind][case] = (sizes['T'] - sizes['S']) * scale
            values[kind + 'post'][case] = sizes['Tp'] * scale
    for case in values['r'].keys() & values['w'].keys():
        values['joint'][case] = sum(values[key][case] for key in ('r', 'rpost', 'w', 'wpost'))
    for key, cases in values.items():
        residuals = [[observed[case] - log1p(prices[case]['delta_pct'][method] / 100) for case in cases]
                     for method in ('F0', 'F2+GA3')]
        print(panel, key, len(cases), 'byte ranks F0, F2+GA3',
              [spearmanr(list(cases.values()), residual).statistic for residual in residuals])


def ranks(revision, panel, plan, rows):
    import numpy as np
    from scipy.stats import rankdata

    raw = blob(revision, plan['path'])
    require(sha(raw) == plan['sha256'], 'prediction hash')
    predicted = {row['case']: row for row in map(json.loads, raw.splitlines())}
    reveal = plan['evidence']['reveal']
    prefix = 'graph/eval11/' + plan['panel'].lower() + '-'
    labels = {row['case']: row for row in map(json.loads, blob(reveal, prefix + 'labels.jsonl').splitlines())
              if row['ga'] == 2}
    prices = json.loads(blob(reveal, prefix + 'release.json'))['rows']
    require(labels.keys() == predicted.keys() == {row['case'] for row in rows}, 'GA2 release')
    values = []
    for row in sorted(rows, key=lambda item: item['case']):
        case = row['case']
        require(all(prices[case][key] == value for key, value in predicted[case]['delta_pct'].items()), 'refit')
        if row['invalid']:
            require('change' not in row, 'invalid counter used')
            continue
        observed = log1p(labels[case]['observed'] / 100)
        values.append([*(row['change'][index] * 1e6 / predicted[case]['padded'] for index in (0, 3)),
                       *(observed - log1p(prices[case][method] / 100) for method in ('F0', 'F2+GA3'))])

    def estimates(sample):
        ranks = rankdata(sample, axis=-2)
        ranks -= ranks.mean(axis=-2, keepdims=True)
        ranks /= np.linalg.norm(ranks, axis=-2, keepdims=True)
        total, main, alt = (np.sum(ranks[..., left] * ranks[..., right], axis=-1)
                            for left, right in ((0, 2), (1, 2), (0, 3)))
        return np.stack([total, main, alt, total - main, total - alt], axis=-1)

    primary = json.loads(blob(revision, 'graph/attr11/t19/' + panel.lower() + '-ranks.json'))['primary']
    require(primary['n'] == len(values) and primary['draws'] == 10000 and primary['seed'] == 11114, 'design')
    data = np.asarray(values)
    generator = np.random.default_rng(11114)
    sample = np.concatenate([estimates(data[generator.integers(len(data), size=(100, len(data)))])
                             for _ in range(100)])
    names = ('total_F0', 'main_read_F0', 'total_F2+GA3', 'total_minus_main', 'F0_minus_F2+GA3')
    for name, point, draws in zip(names, estimates(data), sample.T, strict=True):
        report = primary['measures'][name]
        finite = draws[np.isfinite(draws)]
        interval = np.quantile(finite, [.025, .975])
        require(len(finite) == report['draws'] and abs(report['estimate'] - point) < 1e-10 and
                np.allclose(interval, report['interval95'], rtol=0, atol=1e-10), name)
        print(panel, len(values), name, point, interval)


def audit(revision, evaluator, *panels):
    data = Path.home() / 'pt-data/codex-attr11'
    followup = '--t19' in panels
    prefix = 'graph/attr11/'
    if followup:
        data /= 't19'
        prefix += 't19/'
    forecast = 'graph/edits/codex-attr11-' + ('t19-' if followup else '') + 'forecast.json'
    frozen = blob(revision, forecast)
    plans = json.loads(frozen)['predicted_delta']
    holds = [span(json.loads(blob(evaluator, 'graph/eval11/' + panel.lower() + '-trace.json')))
             for panel in panels if panel != '--t19']
    runs = list(map(json.loads, blob(revision, prefix + 'runs.jsonl').splitlines()))
    if followup:
        holds.append(span(json.loads(blob('92b67d9a08a', 'graph/sk11/gate.json'))))
        holds.append(span(json.loads(blob('88b39b93d53', 'graph/sk11/timed.json'))))
        attempts = list(map(json.loads, blob(revision, prefix + 'attempts.jsonl').splitlines()))
        require([row['run'] for row in attempts] == ['L8A-R-0000-0448-1'], 'unknown failed attempt')
        runs = attempts + runs
    claimed = defaultdict(set)
    assignments = {}
    invalid = Counter()
    for row in runs:
        name = row['run']
        panel, kind, low, high, _ = name.split('-')
        folder = data / 'runs' / name
        raw = folder / 'result'
        meta = row.get('metadata', row)
        start, end = meta['start'], meta['end']
        left, right = span(meta)
        require(left < right and (right-left).total_seconds() < 300 and not start['hold'] and
                all(right < begin or finish < left for begin, finish in holds), 'hold or time violation: ' + name)
        require(start['commit'] and start['freeze'] == sha(frozen) and blob(start['commit'], forecast) == frozen and
                start['jobs_sha256'] == plans[panel]['jobs_sha256'] == sha((data / (panel + '-jobs.json')).read_bytes())
                and start['jobs'] == int(high) - int(low), name)
        require(sha((folder / 'worker.log').read_bytes()) == row['worker_sha256'] and
                sha((raw / 'ledger.jsonl').read_bytes()) == meta['ledger_sha256'], name)
        for part in ('start', 'end'):
            require(json.loads((raw / (part + '.json')).read_bytes()) == meta[part], name)
        for point in (start['before'], end['after']):
            require(point['power_cap_w'] == [750] * 8 and point['clocks'] and point['skus'] == [point['sku']] * 8, name)
        status = (folder / 'status').read_text().strip()
        if followup:
            require(start['commit'].startswith('fa274607159'), 'T19 pin')
            holds.append((left, right))
            if 'metadata' not in row:
                exits = [event['returncode'] for event in map(json.loads, (raw / 'ledger.jsonl').read_bytes().splitlines())
                         if event['kind'] == 'timed-exit']
                require(status == '1' and row['accepted'] == 0 and exits == end['codes'] == [1] * 8 and
                        (raw / 'failed').exists(), 'cutoff')
                continue
            order = json.loads((data / (panel + '-jobs.json')).read_bytes())['order']
            assignments[name] = set(order[int(low):int(high)])
            if kind in ('R', 'W'):
                widths(row['controls'], kind)
        require(status == '0' and sha((raw / 'use.jsonl').read_bytes()) == row['use_sha256'], name)
        require(start['initial'] == end['codes'] == end['final'] == [0] * len(start['gpus']) and
                set(map(str, start['gpus'])) == row['controls'].keys(), name)
        subset = set(range(int(low), int(high)))
        key = panel, kind
        require(not claimed[key].intersection(subset), 'duplicate dispatch: ' + name)
        claimed[key].update(subset)
        invalid[key] += row['invalid']
    for key, indices in sorted(claimed.items()):
        panel, kind = key
        require(indices == set(range(len(indices))) and len(indices) <= plans[panel]['bodies'], 'gap')
        if len(indices) == plans[panel]['bodies']:
            path = prefix + panel.lower() + '-' + kind.lower() + '.jsonl'
            rows = list(map(json.loads, blob(revision, path).splitlines()))
            actual = {record['case'] for record in rows}
            expected = json.loads((data / (panel + '-jobs.json')).read_bytes())['jobs']
            require(len(rows) == len(actual) and actual == expected.keys() and
                    sum(bool(record['invalid']) for record in rows) == invalid[key], path)
            if followup:
                for record in rows:
                    name, case = record['run'], record['case']
                    receipt = data / 'runs' / name / 'result' / f"{record['gpu']}-{case}" / 'receipt.json'
                    require(name.startswith(f'{panel}-{kind}-') and case in assignments[name] and
                            sha(receipt.read_bytes()) == record['receipt'], case)
                if kind == 'R' and plans[panel]['ga'] == 2:
                    ranks(revision, panel, plans[panel], rows)
                if key == ('L8A', 'W') and len(claimed[panel, 'R']) == len(indices):
                    byte_ranks(revision, panel, plans[panel])
            if kind == 'C':
                print(panel, 'paired at least four, all six, fewer than six valid, paired with flags',
                      sum(record['paired'] >= 4 for record in rows), sum(record['paired'] == 6 for record in rows),
                      sum(record['valid'] < 6 for record in rows),
                      sum(record['paired'] >= 4 and bool(record['invalid']) for record in rows))
        print(panel, kind, len(indices), 'invalid', invalid[key])


if __name__ == '__main__':
    audit(*sys.argv[1:])
