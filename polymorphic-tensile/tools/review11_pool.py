#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_pool.py EVAL_REV [END_ISO] (private archives, CPU only)."""

from itertools import groupby, pairwise
import json
from pathlib import Path
import sys

from review10_pool import bracket, stamp, telemetry, utilization
from review9_clock import blob, require, sha


DATA = Path.home() / 'pt-data'


def report(rows, begin):
    subset = [row for row in rows if row['t'] >= stamp(begin)]
    require(len(subset) >= 2, 'short window')
    gaps = [right['t'] - left['t'] for left, right in pairwise(subset)]
    cap = 3 * sorted(gaps)[len(gaps) // 2]
    weights = [0.] * 4
    for row, gap in zip(subset, gaps):
        for gpu, use in enumerate(row['use']):
            weights[2 * (gpu in row['kfd']) + (use > 0)] += min(gap, cap)
    print(begin, len(subset), 'seconds', round(sum(weights) / 8, 1), 'neither/use only/KFD only/both %',
          [round(100 * weight / sum(weights), 3) for weight in weights])


def suite(revision, panel, rows):
    trace = json.loads(blob(revision, f'graph/eval11/{panel}-trace.json'))
    windows = trace['windows']
    folder = DATA / 'codex-eval11' / (panel + '-timed1')
    _, offset = bracket(folder, windows)
    samples = telemetry(folder, windows, trace['start']['gpus'])
    low = stamp(json.loads((folder / 'release.json').read_bytes())['started'])
    high = stamp(trace['end']['ended'])
    require(high - low == windows['suite_s'] and abs(low + offset - stamp(windows['dispatch'])) < .0011, panel)
    utilization(samples, low, high, windows)
    margin = windows['uncertainty_s']
    require(rows[0]['t'] <= low + offset - margin and rows[-1]['t'] >= high + offset + margin,
            'sampler does not span ' + panel)
    inside = [row for row in rows if low - margin <= row['t'] - offset <= high + margin]
    print(panel, 'seconds', round(high - low, 3), 'coarse samples in expanded window', len(inside),
          'fine zero/mean use %', round(windows['idle_pct'], 2), round(windows['mean_busy_pct'], 2))


def audit(revision, end='2026-12-18T03:05:08-08:00'):
    source = DATA / 'claude-steer-11/pool-use.jsonl'
    lines = [line for line in source.read_bytes().splitlines(keepends=True) if json.loads(line)['t'] <= stamp(end)]
    print('prefix', len(lines), sha(b''.join(lines)))
    rows = [row for row in map(json.loads, lines) if row['ok']]
    require(all(len(row['use']) == 8 and set(row['kfd']) <= set(range(8)) for row in rows)
            and all(left['t'] < right['t'] for left, right in pairwise(rows)), 'pool samples')
    for begin in ('17T19:57', '17T22:36', '18T00:00', '18T02:00'):
        report(rows, '2026-12-' + begin + '-08:00')
    for quiet, group in groupby(rows, key=lambda row: not any(row['use']) and not row['kfd']):
        points = list(group)
        if quiet and len(points) >= 10:
            print('quiet run', len(points), points[0]['t'], points[-1]['t'], 'no KFD', sum(row['nokfd'] for row in points))
    for panel in 'a l3 l4 l5 l6 l7 l8 l9 l11 l13 l14 l15'.split():
        suite(revision, panel, rows)


if __name__ == '__main__':
    audit(*sys.argv[1:])
