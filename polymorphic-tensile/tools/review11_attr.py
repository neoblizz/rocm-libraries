#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_attr.py ATTR_REV EVAL_REV [REVEALED_PANEL ...]."""

from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
import sys

from review9_clock import blob, require, sha


def span(meta):
    return datetime.fromisoformat(meta['start']['started']), datetime.fromisoformat(meta['end']['ended'])


def audit(revision, evaluator, *panels):
    data = Path.home() / 'pt-data/codex-attr11'
    forecast = 'graph/edits/codex-attr11-forecast.json'
    frozen = blob(revision, forecast)
    plans = json.loads(frozen)['predicted_delta']
    holds = [span(json.loads(blob(evaluator, 'graph/eval11/' + panel.lower() + '-trace.json'))) for panel in panels]
    claimed = defaultdict(set)
    invalid = Counter()
    for row in map(json.loads, blob(revision, 'graph/attr11/runs.jsonl').splitlines()):
        name = row['run']
        panel, kind, low, high, _ = name.split('-')
        folder = data / 'runs' / name
        raw = folder / 'result'
        meta = row['metadata']
        start, end = meta['start'], meta['end']
        left, right = span(meta)
        require(left < right and (right-left).total_seconds() < 300 and not start['hold'] and
                all(right < begin or finish < left for begin, finish in holds), 'hold or time violation: ' + name)
        require(start['commit'] and start['freeze'] == sha(frozen) and blob(start['commit'], forecast) == frozen and
                start['jobs_sha256'] == plans[panel]['jobs_sha256'] == sha((data / (panel + '-jobs.json')).read_bytes())
                and start['jobs'] == int(high) - int(low), name)
        require(sha((folder / 'worker.log').read_bytes()) == row['worker_sha256'] and
                (folder / 'status').read_text().strip() == '0' and sha((raw / 'use.jsonl').read_bytes()) ==
                row['use_sha256'] and sha((raw / 'ledger.jsonl').read_bytes()) == meta['ledger_sha256'], name)
        for part in ('start', 'end'):
            require(json.loads((raw / (part + '.json')).read_bytes()) == meta[part], name)
        for point in (start['before'], end['after']):
            require(point['power_cap_w'] == [750] * 8 and point['clocks'] and point['skus'] == [point['sku']] * 8, name)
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
            path = 'graph/attr11/' + panel.lower() + '-' + kind.lower() + '.jsonl'
            rows = list(map(json.loads, blob(revision, path).splitlines()))
            actual = {record['case'] for record in rows}
            expected = json.loads((data / (panel + '-jobs.json')).read_bytes())['jobs']
            require(len(rows) == len(actual) and actual == expected.keys() and
                    sum(bool(record['invalid']) for record in rows) == invalid[key], path)
            if kind == 'C':
                print(panel, 'paired at least four, all six, fewer than six valid, paired with flags',
                      sum(record['paired'] >= 4 for record in rows), sum(record['paired'] == 6 for record in rows),
                      sum(record['valid'] < 6 for record in rows),
                      sum(record['paired'] >= 4 and bool(record['invalid']) for record in rows))
        print(panel, kind, len(indices), 'invalid', invalid[key])


if __name__ == '__main__':
    audit(*sys.argv[1:])
