#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_follow.py [revision] (offline gfx1201 follow-ups)."""

from datetime import datetime
import json
from statistics import median
import sys

from review10_local_score import classify, compare, reconstruct, recovery
from review10_timed import BASE, PIN, blob, git, panel, require, sha, snapshot, transcript


def lines(revision, name):
    return list(map(json.loads, blob(revision, BASE + name + '.jsonl').splitlines()))


def chunks(revision, path, pin, seal, published, protocol, runs):
    raw = blob(revision, BASE + path + '/receipts.jsonl').splitlines(keepends=True)
    rows = list(map(json.loads, raw))
    ledger = [record for record in map(json.loads, blob(revision, 'orchestration/ledger/ledger.jsonl').splitlines())
              if record['kind'] in {'gfx1201_10_' + name for name in runs}]
    previous = datetime.fromisoformat('2026-12-17T' + published + '-08:00').timestamp()
    start = 0
    batches = lines(revision, path + '/chunks')
    for chunk, entry in zip(batches, ledger, strict=True):
        name = chunk['chunk']
        count = chunk['statuses']['ok']
        stop = start + count
        git('merge-base', '--is-ancestor', seal, chunk['commit'])
        git('merge-base', '--is-ancestor', chunk['commit'], revision)
        require(entry['forecast_commit'].startswith(pin) and chunk['release_commit'].startswith(seal) and
                all(entry[key] == value for key, value in chunk.items()) and chunk['passed_postcheck'] and
                chunk['protocol'] == protocol and chunk['statuses'] == {'ok': count} and 0 < chunk['lock_s'] < 300 and
                chunk['first'] == rows[start]['id'] and chunk['last'] == rows[stop-1]['id'] and
                chunk['receipts_sha256'] == sha(b''.join(raw[start:stop])), name)
        snapshot(chunk['initial'])
        snapshot(chunk['final'])
        for row in rows[start:stop]:
            require(row['chunk'] == name and row['run'] == chunk['run'] and row['t0'] > previous and row['dt'] > 0, name)
            previous = row['t0'] + row['dt'] - 1e-5
        start = stop
    require(start == len(rows), path)
    print(path, len(batches), 'chunks', len(rows), 'jobs', sum(len(row['event_us']) for row in rows), 'slots',
          datetime.fromtimestamp(rows[0]['t0']).astimezone().isoformat())
    return rows


def confirmation(revision):
    seal = '05c5da2f929'
    spec = json.loads(blob(seal, BASE + 'confirm-plan.json'))
    rows = chunks(revision, 'confirm', PIN, seal, '17:13:52', spec['protocol'], ['confirm'])
    original = spec['original']
    items = panel()
    prices = {key: item[1] for key, item in items.items()}
    first = lines(original, 'receipts')[:264]
    report = json.loads(blob(revision, BASE + 'confirm/scores.json'))
    controls = [key for key, item in items.items() if item[0]['cohort'] == 'control']
    active = [key for key in items if key not in controls]
    earlier = json.loads(blob(original, BASE + 'scores.json'))
    require(report['original_primary'] == earlier['primary'] and report['fixed_between'] == earlier['between'] and
            spec['scores'] == sha(blob(original, BASE + 'scores.json')), 'original score')
    labels, nulls, gaps = {}, {}, {}
    for key, before, after, result in zip(items, first, rows, lines(revision, 'confirm/comparisons'), strict=True):
        require(before['id'] == after['id'] == result['id'] == key, key)
        transcript(after, items[key], before)
        primary, nulls[key] = reconstruct(prices[key], before['event_us'])
        repeat, _ = reconstruct(prices[key], after['event_us'])
        labels[key] = {}
        for pair, value in primary.items():
            gap = earlier['between'][pair]['floor']
            second = repeat[pair]
            checked = classify(value, second, gap)
            labels[key][pair] = checked
            witness = result['deltas'][pair]
            require((witness['first'], witness['second'], witness['first_floor'], witness['second_floor'],
                     witness['full_s93']) == (value[0], second[0], checked['floor'], max(second[1], gap),
                                               checked['resolved']), (key, pair))
            if key in active:
                gaps.setdefault(pair, []).append(abs(value[0]-second[0]))
    for group, keys in [('active', active), ('controls', controls)]:
        for pair, stats in report[group].items():
            require(median(gaps[pair]) == report['diagnostic_between'][pair]['floor'], pair)
            compare([key for key in keys if pair in labels[key]], labels, prices, pair,
                    earlier['between'][pair]['floor'], stats)
    recovery(active, labels, prices, nulls, 'all', report['recovery'])
    print('strict/on', report['active']['strict/on']['resolution'])


if __name__ == '__main__':
    confirmation(*sys.argv[1:] or ['29175e025ed'])
