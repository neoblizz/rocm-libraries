#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_shadow.py [PUBLIC_W1B_REV]. No device access."""

import json
import math
from statistics import median, stdev
import sys

from review9_clock import blob, require, sha
from review10_timed import snapshot


def contrasts(case, row):
    names = 'NBGHJU'
    values = row['event_us']
    require(len(values) == len(row['enqueue_us']) == 144 and all(value > 0 for value in values), 'slots')
    namespace = f"cpu11|11008|{case['code']}|{row['phase']}|"
    order = sorted(names, key=lambda arm: sha((namespace + str(names.index(arm))).encode()))
    jitter = {name: [] for name in names}
    centers = {name: [] for name in names}
    for block in range(12):
        events = list(map(math.log, values[block * 12:block * 12 + 12]))
        for offset in range(6):
            arm = order[(block + (offset if block < 6 else -offset)) % 6]
            left, right = events[offset], events[-offset-1]
            jitter[arm].append(abs(left - right))
            centers[arm].append((left + right) / 2)
    ratios = {key: [after - before for after, before in zip(centers[key[0]], centers[key[2]], strict=True)]
              for key in ('B/N', 'J/G', 'H/G', 'J/H', 'G/N', 'J/B', 'U/N')}
    floor = max(stdev(ratios['U/N']), median(map(abs, ratios['U/N'])))
    return {key: dict(log_ratio=median(effects), floor=max(floor, median(jitter[key[0]]), median(jitter[key[2]])))
            for key, effects in ratios.items()}


def veto(passes):
    first, repeat = passes
    failures = []
    for key in ('G/N', 'J/B'):
        central = [median(row[key]['log_ratio'] for row in sample.values()) for sample in passes]
        if min(map(abs, central)) > .035 and math.prod(central) > 0:
            failures.append([key, 'panel'])
        gaps = {case: abs(first[case][key]['log_ratio'] - repeat[case][key]['log_ratio']) for case in first}
        for case in first:
            between = max(.035, median(gap for name, gap in gaps.items() if name != case))
            pair = [sample[case][key] for sample in passes]
            if math.prod(item['log_ratio'] for item in pair) > 0 and all(
                    abs(item['log_ratio']) > max(item['floor'], between) for item in pair):
                failures.append([key, case])
    return failures


def controls(pin='6d660d813b5'):
    root = 'graph/cpu11/w1b-'
    pilot = json.loads(blob(pin, 'graph/cpu11/w-pilot.json'))
    cases = {case['id']: case for case in pilot['cases']}
    release = blob(pin, root + 'release.json')
    score = blob(pin, root + 'score.json')
    require(sha(score) in blob('49b78b7a331', 'notes/codex-cpu11.md').decode(), 'score disclosure drift')
    report = json.loads(score)
    passes, headers = [], {}
    end = 0
    for phase, prefix in [('gate', '0471208dcd50'), ('first', 'fc8cccbfa4ad'), ('repeat', 'f3741d6bd38d')]:
        raw = blob(pin, root + phase + '.json')
        body = json.loads(raw)
        meta = body['meta']
        require(sha(raw).startswith(prefix) and meta['release_sha256'] == sha(release) and
                0 < meta['lock_s'] < 300 and meta['start_free_bytes'] >= 4 << 30, 'lock or commitment')
        for stage in ('before_gap', 'initial', 'final'):
            snapshot(meta[stage])
        rows = body['records']
        require(len(rows) == len(cases) == 4 and {row['id'] for row in rows} == cases.keys(), 'coverage')
        for row in rows:
            name = row['id']
            require(end < row['start_ns'] < row['end_ns'] and row['phase'] == phase and row['rc'] == 0 and
                    row['start_free_bytes'] >= 4 << 30, 'process')
            end = row['end_ns']
            gates = [row[field] for field in ('gates', 'identity', 'image', 'index', 'packets', 'uid')]
            require(headers.setdefault(name, gates) == gates, 'wire drift')
        if phase != 'gate':
            passes.append({row['id']: contrasts(cases[row['id']], row) for row in rows})
            require(passes[-1] == {key: item['deltas'] for key, item in report['passes'][len(passes)-1].items()},
                    'contrast drift')
    failures = veto(passes)
    require(report['failures'] == failures and report['controls_clear'] == (not failures), 'veto')
    print('W1b', sha(score), 'slots', len(cases) * 288, 'control vetoes', len(failures))


if __name__ == '__main__':
    controls(*sys.argv[1:])
