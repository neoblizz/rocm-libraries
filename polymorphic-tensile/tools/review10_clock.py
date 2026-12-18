#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_clock.py (S17 exposed-G registration replay)."""

from collections import defaultdict
import json
from statistics import median

from review10_live import RESULT, blob, require, sha

FREEZE = '756321674ec'
PATH = 'graph/edits/codex-ga3-10-clock-forecast.json'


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


def verify():
    selected = draw()
    raw = blob(FREEZE, PATH)
    seal = json.loads(blob(FREEZE, 'orchestration/ledger/frozen.json'))['polymorphic-tensile/' + PATH]
    record = json.loads(raw)
    commands = json.loads(blob(FREEZE, 'graph/ga3-10/clock-jobs.json'))
    jobs = json.loads(blob(RESULT, 'graph/eval10/g-jobs.json'))
    gates = json.loads(blob(RESULT, 'graph/eval10/g-gate.json'))['rows']
    predictions = record['predicted_delta']
    require(record['contract'].startswith('001c4966256') and sha(raw) == seal['sha256'] and
            commands['order'] == list(selected) and commands['build'] == jobs['build'] and
            predictions.keys() == commands['jobs'].keys() == selected.keys() and record['warm'] == 32 and
            record['arm_order'] == ['ST', 'TS'] * 3 and record['inference']['seed'] == 10035 and
            record['inference']['draws'] == 10000 and record['measured_delta'] is None, 'frozen contract')
    for case, bills in selected.items():
        job = jobs['jobs'][case]
        require(commands['jobs'][case] == dict(job, gates=gates[case]['gates']), case)
        arms = predictions[case]['arms']
        command = job['command'].split()
        for arm in 'ST':
            bill = bills[arm]
            price = arms[arm]
            start = command.index(arm)
            require(price['Fp'] == bill['f2']['clock'] and price['F0'] == bill['f1']['clock'] and
                    price['nominal'] == 2.1 and [price['packet']] == bill['packet_sha256'] and
                    command[start+11] == price['packet'] and int(command[start+8]) == price['groups'] and
                    int(command[start+9]) == price['width'] and price['pressure'] == bill['pressure'], case)
        require(predictions[case]['delta_pct'] == {name: 100*(arms['T'][name]/arms['S'][name] - 1)
                                                  for name in ('nominal', 'F0', 'Fp')}, case)
    print('clock freeze', sha(raw), 'verified', 2*len(selected), 'endpoints')
    return commands, predictions


if __name__ == '__main__':
    verify()
