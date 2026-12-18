#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_clock.py (S17 exposed-G registration replay)."""

from collections import defaultdict
import json
from statistics import median

from review10_live import RESULT, blob, require, sha


def draw():
    rows = json.loads(blob(RESULT, 'graph/eval10/g-plan.json'))['rows']
    events = json.loads(blob(RESULT, 'graph/eval10/g-trace.json'))['rows']
    records = list(map(json.loads, blob('0aa4ac59026', 'graph/ga3-10/g-observed.jsonl').splitlines()))
    vectors = {item['case']: item['arms'] for item in map(json.loads,
               blob('31ce5fd7317', 'graph/ga3-10/g-components.jsonl').splitlines())}
    bins = defaultdict(list)
    for row, record in zip(rows, records, strict=True):
        key = row['id']
        durations = events[key]['pairs']['ST'][0]
        blocks = [durations[index:index+4] for index in range(0, 32, 4)]
        medians = [median((block[side ^ (index % 2)] + block[3 - (side ^ (index % 2))])/2
                          for index, block in enumerate(blocks)) for side in range(2)]
        require(record['case'] == key and record['median_us'] == medians and row['uid'] == record['uid'], key)
        if min(medians) >= 150:
            group = (row['natural'], row['parts'], row['cell']['dtype'])
            bins[group].append((sha(('ga3-clock:' + row['uid']).encode()), key))
    chosen = {key for group in bins.values() for _, key in sorted(group)[:12]}
    selected = {row['id']: vectors[row['id']] for row in rows if row['id'] in chosen}
    print('eligible', sum(map(len, bins.values())), 'groups', len(bins), 'selected', len(selected),
          'G order SHA256 (newline joined)', sha('\n'.join(selected).encode()))
    return selected


if __name__ == '__main__':
    draw()
