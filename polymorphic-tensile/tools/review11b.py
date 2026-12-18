#!/usr/bin/env python3
"""Usage: python3 tools/review11b.py (read-only, after fetching the phase-11 owner refs)."""

from collections import Counter
from datetime import datetime
import hashlib
import json
import subprocess


def blob(pin, path):
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{path}'])


def read(pin, path):
    return json.loads(blob(pin, path))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(value):
    return sha((json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode())


def indexed(data):
    rows = list(map(json.loads, data.splitlines()))
    by_case = {row['case']: row for row in rows}
    assert len(by_case) == len(rows)
    return by_case


def proof(pin, directory, extension):
    from detaxis.packet import uid_number

    root = 'graph/' + directory + '/'
    report = read(pin, root + extension + '-exclusions.json')
    keys = report['keys']
    seen, helpers = set(), Counter()
    for tag, hashes in report['proof_sha256'].items():
        data = {}
        for kind in ('packets', 'gate', 'plan', 'jobs'):
            suffix = '.tsv' if kind == 'packets' else '.json'
            raw = blob(pin, root + tag + '-' + kind + suffix)
            assert sha(raw) == hashes[kind]
            if kind == 'packets':
                helpers.update(fields[8] for fields in map(bytes.split, raw.splitlines()) if fields[4] == b'1')
            else:
                data[kind] = json.loads(raw)
        gate, plan, jobs = data['gate'], data['plan'], data['jobs']
        assert gate['run']['jobs_sha256'] == hashes['jobs']
        assert jobs['build']['packets_sha256'] == hashes['packets'] and jobs['plan_sha256'] == hashes['plan']
        assert gate['rows'].keys() == jobs['jobs'].keys() == {row['id'] for row in plan['rows']}
        for row in plan['rows']:
            case = row['id']
            assert case not in seen
            seen.add(case)
            receipt = gate['rows'][case]
            assert not receipt['failed'] and not receipt['pairs'] and set(receipt['gates']) == {'S', 'T'}
            for patterns in receipt['gates'].values():
                assert len(patterns) == 4 and all(code == 8 for code, _ in patterns)
            for key in ('body', 'symbol', 'problem'):
                assert row[key] == report['proofs'][case][key] and row[key] in keys[key]
            assert str(uid_number(row['uid'])) in keys['uid']
            if 'trimmed' in report:
                assert row['code'] == report['trimmed']['direct'][case] and row['code'] in report['trimmed']['keys']
    assert seen == report['proofs'].keys()
    for body, aliases in report['aliases'].items():
        assert body in keys['body']
        for row in aliases:
            assert str(uid_number(row['uid'])) in keys['uid'] and row['symbol'] in keys['symbol']
    print(extension, len(seen) * 8, 'checks;', sum(helpers.values()), 'helper launches;', len(helpers), 'symbols')


def attr():
    pin = 'c5c4bde745e'
    path = 'graph/edits/codex-attr11-forecast.json'
    ledger = read(pin, 'orchestration/ledger/frozen.json')['polymorphic-tensile/' + path]
    assert ledger['sha256'] == sha(blob(pin, path))
    forecasts = read(pin, path)['predicted_delta']
    assert set(forecasts) == {'A', 'L3', 'L4', 'L5', 'L6'}
    bodies, cases, resolved = set(), set(), 0
    for name, item in forecasts.items():
        reveal = '5ec85535795' if name in ('A', 'L3') else 'b05982c6137'
        assert item['evidence']['reveal'].startswith(reveal)
        base = 'graph/eval11/' + name.lower() + '-'
        raw = {suffix: blob(reveal, base + suffix) for suffix in item['evidence']['hashes']}
        assert {key: sha(data) for key, data in raw.items()} == item['evidence']['hashes']
        release = json.loads(raw['release.json'])
        labels = indexed(raw['labels.jsonl'])
        plan = json.loads(raw['plan.json'])['rows']
        vector = blob(pin, item['path'])
        assert sha(vector) == item['sha256']
        forecasts_by_id = indexed(vector)
        assert len(plan) == len(labels) == item['bodies']
        assert forecasts_by_id.keys() == labels.keys() == release['rows'].keys() == {row['id'] for row in plan}
        assert digest({key: row['packets_sha256'] for key, row in forecasts_by_id.items()}) == release['registration']['bound_arms_sha256']
        for row in plan:
            case = row['id']
            label, predicted = labels[case], forecasts_by_id[case]
            assert label['pair'] == 'ST' and label['observed'] == label['first']['observed']
            assert all(label[key] == row[key] for key in ('body', 'uid', 'symbol', 'problem', 'ga', 'natural', 'parts'))
            assert all(predicted[key] == row[key] for key in ('ga', 'natural', 'parts'))
            assert case not in cases and row['body'] not in bodies
            cases.add(case)
            bodies.add(row['body'])
            resolved += label['resolved']
            assert predicted['delta_pct'] == {key: value for key, value in release['rows'][case].items()
                                              if key in ('F0', 'Fp', 'Fp-reuse', 'Fp8', 'F2+GA3')}
            cell = row['cell']
            padded = 2 * cell['batch']
            for size, step in [('M', 'MT0'), ('N', 'MT1'), ('K', 'DU')]:
                padded *= -(-cell[size] // cell[step]) * cell[step]
            assert padded == predicted['padded']
        print(name, len(labels), 'resolved', sum(label['resolved'] for label in labels.values()))
    assert len(cases) == len(bodies) == 8203 and resolved == 8064


def receipts(pin):
    def rows(name):
        return list(map(json.loads, blob(pin, 'graph/attr11/' + name + '.jsonl').splitlines()))

    runs, failed = rows('runs'), rows('attempts')
    assert all(row['released'] is False for row in failed)
    assert len({row['run'] for row in runs + failed}) == len(runs) + len(failed)
    frozen = 'graph/edits/codex-attr11-forecast.json'
    original = blob('c5c4bde745e', frozen)
    assert original == blob(pin, frozen)
    counts = Counter()
    intervals = []
    for row in runs:
        meta = row['metadata']
        start, end = meta['start'], meta['end']
        assert start['hold'] is False and start['freeze'] == sha(original)
        assert start['experiment'] == 'attr11' and start['rocm'] == '7.2.0'
        assert len(set(start['gpus'])) == len(start['gpus']) == len(end['codes']) and not any(end['codes'])
        for device in (start['before'], end['after']):
            assert device['power_cap_w'] == [750] * 8 and device['skus'] == ['M3000100'] * 8
            assert all(f'GPU[{gpu}] : {clock} clock' in device['clocks'] for gpu in start['gpus'] for clock in ('sclk', 'mclk'))
        begin, release, finish = map(datetime.fromisoformat, (start['started'], meta['release'], end['ended']))
        assert begin <= release <= finish and (finish - begin).total_seconds() < 300
        intervals.append((begin, finish, set(start['gpus'])))
        panel, kind, low, high, _ = row['run'].split('-')
        assert panel != 'L3' or kind == 'C'
        assert counts[panel, kind] == int(low) and int(high) - int(low) == start['jobs'] > 0
        counts[panel, kind] += start['jobs']
        assert start['jobs_sha256'] == json.loads(original)['predicted_delta'][panel]['jobs_sha256']
    for index, (begin, finish, lanes) in enumerate(intervals):
        assert all(finish <= other or begin >= stop or lanes.isdisjoint(gpus) for other, stop, gpus in intervals[:index])
    print('attr runs', len(runs), 'failed', len(failed), 'longest', max((stop - start).total_seconds() for start, stop, _ in intervals), counts)


def census():
    source = read('9c3ef857160', 'graph/eval10/l-census.json')['files']
    residual = read('e9074f9e8df', 'graph/codex-tcov11/residual-census.json')['files']
    classes = read('6e88b999fd6', 'graph/xcov11/source.json')['classes']
    groups = {'T0': residual, **{name: classes[name]['files'] for name in ('x3f', 'x3s')}}
    seen = set()
    for name, files in groups.items():
        assert not seen.intersection(files)
        seen.update(files)
        for path, row in files.items():
            assert all(row[key] == source[path][key] for key in ('keys', 'solutions'))
            dtype = source[path]['dtype'].replace('f8b8n/f8b8n/', 'f8n/b8n/').replace('b8f8n/b8f8n/', 'b8n/f8n/')
            assert row['dtype'] == dtype
            assert row['source'] == source[path]['sha256']
        print(name, len(files), sum(row['keys'] for row in files.values()), 'keys')
    assert set(groups['x3f']) == {path for path, row in source.items() if row['reason'] == 'not_xfloat32_math'}
    assert set(groups['x3s']) == {path for path, row in source.items() if row['reason'] == 'sparse_or_swizzled'}
    assert len(residual) == 210 and not any(row['fresh_keys'] for row in residual.values())
    for panel in ('l', 'l2'):
        screen = read('9c3ef857160', f'graph/eval10/{panel}-screen.json')['files']
        for path, row in residual.items():
            if row['serialized']:
                counts = sum(map(Counter, screen[path]['by_stratum'].values()), Counter())
                assert counts == row['screen'] and not counts['eligible'] and sum(counts.values()) == row['keys']
    print('T0 serialized', sum(row['serialized'] for row in residual.values()), 'fresh 0')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    census()
    proof('b8f23a3e415', 'xcov11', 'x3f')
    attr()
    receipts('258feeb744b')
