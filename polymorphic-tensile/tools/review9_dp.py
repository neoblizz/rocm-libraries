#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_dp.py A1 [B1] (local raw MI300X transcripts)."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
from pathlib import Path
import sys

from review9_forecast import blob, load, packets, require, sha
from review9_gate import check_case, seal
from review9_score import paired, score, verify_clock
from math import isclose, log1p


DATA = Path.home() / 'pt-data/codex-perfwave9'
FREEZE = '079c535fa8f'


def blocks_from(lines):
    times = {}
    for line in lines:
        if line.startswith('PAIR '):
            pair = line.split()[1]
            require(pair not in times, pair)
            times[pair] = []
        if line.startswith('SLOT '):
            _, block, slot, side, count, _, _, event, host = line.split()
            order = (0, 1, 1, 0) if int(block) % 2 == 0 else (1, 0, 0, 1)
            require((int(block), int(slot)) == divmod(len(times[pair]), 4) and int(side) == order[int(slot)]
                    and count == '48' and float(host) > 0, line)
            times[pair].append((int(side), float(event)))
    result = {}
    for pair, values in times.items():
        require(len(values) == 32, pair)
        blocks = [[[event for side, event in values[index:index+4] if side == arm] for arm in (0, 1)]
                  for index in range(0, 32, 4)]
        result[pair] = paired(blocks)
    return result


def transcript(folder, manifest, rows, job_map, evidence, repeat=None):
    first = json.loads((folder / 'start.json').read_bytes())
    last = json.loads((folder / 'end.json').read_bytes())
    group = first['mode']
    lane, freeze, prefix = {'R': ('repeat', '39a5f0cd534', 'repeat-'),
                            'R2': ('repeat2', 'f13a1753f0a', 'repeat2-')}.get(group, ('dp', FREEZE, ''))
    source = repeat or '00776d4e9d5'
    report = json.loads(blob(source, f'graph/perfwave9/{lane}-{group}.json'))
    require(report['start'] == first and report['end'] == last, 'run metadata')
    require(first['freeze'] == sha(blob(freeze, f'graph/perfwave9/{prefix}freeze.json'))
            and first['prices'] == manifest['price_sha256'] and not any(last['codes']), group)
    for meta in (first['before'], last['after']):
        require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], group)
    result, stats, starts = {}, Counter(), []
    for path in sorted(folder.glob('gpu*.json')):
        info = json.loads(path.read_bytes())
        raw = path.with_suffix('.out').read_bytes()
        require(sha(raw) == report['batches'][path.stem]['stdout'], 'published transcript hash')
        require(sha(raw) == info['stdout_sha256'] and info['returncode'] == 0
                and info['stderr_sha256'] == sha(b'') and not path.with_suffix('.err').read_bytes(), path.name)
        starts.append(datetime.fromisoformat(info['started']) + timedelta(seconds=51.5))
        lines = iter(raw.decode().splitlines())
        require(next(lines).startswith('DEVICE gfx942 304 '), path.name)
        for key in info['cases']:
            require(next(lines) == 'CASE ' + key and key not in result, key)
            segment = list(iter(lambda: next(lines), 'END ' + key))
            pairs = blocks_from(segment)
            job = job_map[key]
            require(info['gpu'] == report['rows'][key]['gpu'] == job.get('forced_gpu', info['gpu']), key)
            require(job['tranche'] == group and job['release'] == info['release']
                    and list(pairs) == job['command'].split()[-len(pairs):], key)
            stats.update(check_case(rows[key], segment, evidence[key], pairs))
            result[key] = pairs
        require(next(lines, None) is None, path.name)
    require(sorted(result) == sorted(manifest['admit'][group]), group)
    print(group, 'corrected first batch UTC', min(starts).isoformat(), 'commit', first['commit'][:11], stats)
    if repeat:
        return result
    remaining = {(key, pair): observed for key, pairs in result.items() for pair, observed in pairs.items()}
    for line in blob('00776d4e9d5', f'graph/perfwave9/dp-{group}-pairs.jsonl').splitlines():
        record = json.loads(line)
        key = record['case']
        original = remaining.pop((key, record['pair']))
        require(record['uid'] == rows[key]['uid'] and all(isclose(value, record[field], abs_tol=1e-10)
                for value, field in zip(original, ('observed', 'floor', 'sd_pp'))), key)
        residual = log1p(original[0] / 100) - log1p(record['prices'][1] / 100)
        require(isclose(residual, record['r'], abs_tol=1e-10), key)
    require(not remaining, 'unpublished pairs')
    return result


def logical(results, prices, jobs, methods):
    panels, repairs = defaultdict(list), defaultdict(Counter)
    for key, measured in results.items():
        job = jobs[key]
        for name, roles in job['pairs'].items():
            if roles['edit'] is None:
                continue
            obs, floor, sd = measured[roles['edit']]
            forecast = dict(zip(methods, prices[key]['delta_pct'][name]['edit'], strict=True))
            panels[name].append(dict(id=key, observed=obs, floor=floor, sd_pp=sd, prices=forecast))
            if job['action'][name] == 'propose':
                recovered, margin, _ = measured[roles['repaired']]
                repairs[name].update(total=1, hits=recovered <= margin, losses=obs > floor,
                                     rescues=obs > floor and recovered <= margin)
    for name, panel in panels.items():
        print(name, len(panel), dict(repairs[name]))
        for method in methods:
            stats = score(panel, method)
            print(method, *(stats[field] for field in ('resolved', 'hits', 'calls', 'rho', 'log_error')),
                  'faster/hits/calls/harm', *(stats[field] for field in ('faster', 'gain_hits', 'gain_calls', 'harmful_calls')))
    return panels


def main(*runs):
    manifest = seal(FREEZE)
    plan, prices, work = load(FREEZE)
    rows = {row['id']: row for row in plan['rows']}
    evidence = defaultdict(dict)
    for (key, arm, post), packet in packets(DATA / 'packed.tsv', prices, work).items():
        evidence[key][arm, post] = packet
    combined = {}
    for run in runs:
        data = transcript(DATA / run, manifest, rows, work['jobs'], evidence)
        require(combined.keys().isdisjoint(data), 'repeated case')
        combined.update(data)
        if set(data) == set(manifest['admit']['B']):
            held = json.loads(blob('c50bc78913c', 'graph/busyrate9/held.json'))
            require(held['rows'].keys() == data.keys(), 'B leakage')
            clocks = json.loads(blob('301c0b838cf', 'graph/busyrate9/clocks.json'))['compute_clocks_ghz']
            require(clocks == held['compute_clocks_ghz'], 'table drift')
            for key, item in held['rows'].items():
                row = rows[key]
                require((row['uid'], row['body']) == (item['uid'], item['body']), key)
                verify_clock({arm: dict(clock_ghz=rate, grid=row['tiles'] *
                              (row['parts'] if arm in 'GHTU' else row['natural']))
                              for arm, rate in item['clock_ghz'].items()}, clocks)
                for name, arms in held['arms'].items():
                    base, change = [item['cycles'][arm] for arm in arms[:2]]
                    forecast = item['delta_pct'][name]['edit']
                    require(forecast[-1] == 0 and all(isclose(100 * (new / old - 1), predicted, abs_tol=1e-10)
                            for new, old, predicted in zip(change, base, forecast[:-1], strict=True)), key)
            logical(data, held['rows'], work['jobs'], held['methods'])
    return logical(combined, prices['rows'], work['jobs'], prices['ordered_methods'])


if __name__ == '__main__':
    main(*sys.argv[1:])
