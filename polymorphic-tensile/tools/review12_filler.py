#!/usr/bin/env python3
"""Usage: tools/review12_snapshot.sh 73c5df7cbda env PYTHONPATH=tools:tools/demand python3 -B - P01 0 R W < tools/review12_filler.py

For the original failing control, substitute 94ebe5ae5db and add --legacy before P01.
"""

from collections import Counter
from itertools import permutations
import sys
from unittest.mock import patch

from graph_origami.evidence import parse, require, sha
from perfwave9.panel import compact
from sweep12p import counters


def match(case):
    expected = case['expected']
    geometry = {(groups, width) for _, _, (groups, width) in expected}
    dispatches = case['dispatches']
    hits = [item for item in dispatches if (item['groups'], item['width']) in geometry]
    candidates = {item['kernel'] for item in hits}
    possible = []
    for roles in permutations(candidates, 1 + max(stage for _, stage, _ in expected)):
        selected = [item for item in dispatches if item['kernel'] in roles]
        observed = [(item['kernel'], item['groups'], item['width']) for item in selected]
        if observed == [(roles[stage], groups, width) for _, stage, (groups, width) in expected]:
            possible.append(selected)
    require(len(possible) == 1, 'no unique complete stage assignment')
    require(all(item['counts'][0] * 64 == item['groups'] * item['width'] for item in possible[0]), 'wave count')
    return len(expected), len(hits)


def replay(panel, offset, group, legacy):
    record = counters.audit(panel, group, offset)
    raw = (counters.DATA / f'f1-{panel}-{group}-{offset}.json').read_bytes()
    stored = parse(raw)
    for capture in (record, stored):
        for case in capture['cases'].values():
            case.pop('medians', None)
    require(compact(record) == compact(stored) and record['metrics'][0] == 'SQ_WAVES_sum', 'capture drift or wrong group')
    totals = Counter(match(case) for case in record['cases'].values())
    print(group, sha(compact(record))[:12], 'expected, geometry hits', totals)
    source = counters.reader.csv_rows

    def truncate(*args):
        yield next(source(*args))

    try:
        with patch.object(counters.reader, 'csv_rows', truncate):
            partial = counters.audit(panel, group, offset)
    except ValueError as error:
        if legacy or str(error) != 'incomplete or ambiguous ordered launch assignment':
            raise
        print('truncated parse correctly refused')
        return
    require(legacy, 'truncated parse accepted')
    require(all(len(case['dispatches']) == 1 < len(case['expected']) for case in partial['cases'].values()),
            'truncation probe did not run')
    print('capture audit accepted a truncated parse for', len(partial['cases']), 'cases')


if __name__ == '__main__':
    legacy = sys.argv[1:2] == ['--legacy']
    panel, offset, *groups = sys.argv[2 if legacy else 1:]
    require(groups, 'specify counter groups')
    for group in groups:
        replay(panel, int(offset), group, legacy)
