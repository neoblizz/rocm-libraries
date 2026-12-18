#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_account.py ATTR_REV t1 t19 t27 [t34]. Local receipts; no GPU."""

from collections import Counter, defaultdict
from datetime import datetime
import json
from math import isclose
from pathlib import Path
import sys

from review9_clock import blob, require, sha


def canonical(events):
    return sorted((json.dumps(event, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
                  for event in events)


def samples(result, record):
    meta = record['metadata']
    start, end = meta['start'], meta['end']
    first, last = datetime.fromisoformat(start['started']), datetime.fromisoformat(end['ended'])
    width = len(start['gpus'])
    use = (result / 'use.jsonl').read_bytes()
    require(sha(use) == record['use_sha256'], 'usage digest')
    previous, values = first, []
    for stamp, *lanes in map(json.loads, use.splitlines()):
        instant = datetime.fromisoformat(stamp)
        require(previous <= instant <= last and len(lanes) == width and all(0 <= value <= 100 for value in lanes),
                'sample time, width or range: ' + record['run'])
        values.extend(lanes)
        previous = instant
    seconds = (last - first).total_seconds()
    require(0 < seconds < 300 and abs(meta['elapsed_s'] - seconds) < 1e-6 and
            len(values) == width * meta['usage_samples'] and
            isclose(sum(values) / len(values), meta['mean_use_pct'], abs_tol=1e-12) and
            isclose(values.count(0) / len(values), meta['zero_use_fraction'], abs_tol=1e-12), record['run'])
    return Counter(chunks=1, jobs=start['jobs'], control_sets=width, lane_samples=len(values),
                   preflight_zero=start['initial'].count(0), final_zero=end['final'].count(0),
                   seconds=seconds, lane_seconds=width * seconds, busy=sum(values), zero=values.count(0))


def audit(revision, series, windows):
    folder = '' if series == 't1' else series
    data = Path.home() / 'pt-data/codex-attr11' / folder / 'runs'
    root = 'graph/attr11/' + (folder + '/' if folder else '')
    tag = 'attr11' + folder + '-'
    runs, attempts = [list(map(json.loads, blob(revision, root + name + '.jsonl').splitlines()))
                      for name in ('runs', 'attempts')]
    groups, events = defaultdict(Counter), []
    for record in runs + attempts:
        result = data / record['run'] / 'result'
        meta = record.get('metadata', record)
        ledger = result / 'ledger.jsonl'
        if meta.get('ledger_sha256'):
            raw = ledger.read_bytes()
            require(sha(raw) == meta['ledger_sha256'], 'ledger digest')
            events.extend(map(json.loads, raw.splitlines()))
        else:
            require(not ledger.exists() and not record['released'], 'unreported ledger')
        if 'metadata' not in record and not record['released']:
            continue
        start, end = meta['start'], meta['end']
        windows.append((datetime.fromisoformat(start['started']), datetime.fromisoformat(end['ended']), record['run']))
        if 'metadata' in record:
            values = samples(result, record)
            for key in ('total', record['run'].rsplit('-', 3)[0]):
                groups[key].update(values)
    raw_events = canonical(events)
    published = map(json.loads, blob(revision, 'orchestration/ledger/ledger.jsonl').splitlines())
    require(len(set(raw_events)) == len(events) and raw_events == canonical(
        event for event in published if event.get('tranche', '').startswith(tag)), 'private vs published events')
    report = json.loads(blob(revision, root + 'accounting.json'))
    require(report['ptq'] == dict(rows=len(events), kinds=Counter(event['kind'] for event in events),
                                  completed_lane_exits=groups['total']['control_sets'],
                                  sorted_compact_sha256=sha(b''.join(raw_events))), 'ledger summary')
    require(groups.keys() == {'total', *report['by_pass']}, 'pass coverage')
    for key, group in groups.items():
        group['mean_use_pct'] = group.pop('busy') / group['lane_samples']
        group['zero_use_fraction'] = group.pop('zero') / group['lane_samples']
        expected = report['total'] if key == 'total' else report['by_pass'][key]
        for field, value in group.items():
            require(isclose(expected[field], value, rel_tol=0, abs_tol=1e-4 if field.endswith('seconds') else 1e-11),
                    (key, field, value, expected[field]))
    print(series, len(events), 'events,', len(attempts), 'attempts outside successful ranges,', dict(groups['total']))


if __name__ == '__main__':
    require(len(sys.argv) > 2, __doc__)
    intervals = []
    for name in sys.argv[2:]:
        require(name in ('t1', 't19', 't27', 't34'), __doc__)
        audit(sys.argv[1], name, intervals)
    intervals.sort()
    for previous, current in zip(intervals, intervals[1:]):
        require(previous[1] < current[0], ('overlap', previous[2], current[2]))
    print(len(intervals), 'nonoverlapping releases including cutoffs')
