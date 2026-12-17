#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_c.py RELEASE_COMMIT [RESULT_COMMIT DATA_DIR] (no GPU)."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
from math import expm1, isclose, log1p
from pathlib import Path
from statistics import median, quantiles
import sys

import numpy as np

from review9_clock import git
from review9_dp import DATA, blob, blocks_from, check_case, logical, packets, require, seal, sha
from review9_forecast import load_c


FREEZE = '50ee0fae9f2'
AMENDMENT = '58f70794b42'


def stamp(commit):
    return datetime.fromisoformat(git('show', '-s', '--format=%cI', commit).decode().strip())


def unique(items):
    require(len(items) == len(dict(items)), 'duplicate JSON key')
    return dict(items)


def verify_peer(peer, rows, prices, lane='c'):
    path = f'graph/busyrate9/held-{lane}.json'
    raw = blob(peer, path)
    registry = json.loads(blob(peer, 'orchestration/ledger/frozen.json'))
    require(sha(raw) == registry['polymorphic-tensile/' + path]['sha256'], 'peer pin')
    forecast = json.loads(raw, object_pairs_hook=unique)
    require(forecast['packets_sha256'] == prices['packets_sha256'] and
            len(rows) == {'c': 512, 'd': 186}[lane] and forecast['rows'].keys() == rows.keys(), 'launches')
    if lane == 'd':
        original = json.loads(blob('1d39f7aea2a', 'graph/busyrate9/held-c.json'))
        for name, checksum in original['sources'].items():
            require(checksum == sha(blob(peer, name)) == sha(blob('1d39f7aea2a', name)), name)
        for field in ('sources', 'profiles', 'constants_sha256', 'native', 'rate', 'stock', 'ext', 'graph_sha256',
                      'reference_ghz', 'methods', 'arms', 'ops', 'graph_paths'):
            require(original[field] == forecast[field], field)
        require(forecast['primary']['inference'] == {'draws': 10000, 'seed': 9327}, 'D inference')
        require(rows.keys().isdisjoint(original['rows']), 'pooled C and D')
    for name, expected in forecast['profiles'].items():
        require(sha(blob(peer, 'graph/busyrate9/' + name)) == expected, name)
    for key, row in rows.items():
        item = forecast['rows'][key]
        require(all(item[field] == row[field] for field in ('uid', 'body', 'natural', 'parts', 'ga', 'tiles')), key)
        for arm, cycles in item['cycles'].items():
            require(cycles[:2] == prices['rows'][key]['cycles'][arm], (key, arm))
            if item['dtype'] == 'f32':
                require(cycles[-1] == cycles[-2], key)
        for edit, roles in item['delta_pct'].items():
            arms = forecast['arms'][edit]
            for role, values in roles.items():
                start, end = {'edit': (0, 1), 'repaired': (0, 2), 'incremental': (1, 2)}[role]
                left, right = (item['cycles'][arms[index]] for index in (start, end))
                require(values[-1] == 0 and all(isclose(100 * (new / old - 1), value, abs_tol=1e-10)
                        for old, new, value in zip(left, right, values[:-1], strict=True)), (key, edit, role))
    print('peer registered', len(rows), sha(raw), stamp(peer))
    return forecast


def release(commit, rows, prices, lane='c', freeze=FREEZE):
    raw = blob(commit, f'graph/perfwave9/release-{lane}.json')
    decision = json.loads(raw, object_pairs_hook=unique)
    peer = decision['revision']
    git('merge-base', '--is-ancestor', peer, decision['observed_tip'])
    git('merge-base', '--is-ancestor', decision['observed_tip'], 'origin/pt/codex-busyrate9')
    git('merge-base', '--is-ancestor', freeze, commit)
    require(decision['decision'] == 'released' and decision['path'].startswith('polymorphic-tensile/graph/busyrate9/'),
            'embargo')
    source = git('show', peer + ':' + decision['path'])
    forecast = verify_peer(peer, rows, prices, lane)
    require(sha(source) == decision['forecast_sha256'] and decision['plan_sha256'] ==
            sha(blob(freeze, f'graph/perfwave9/{lane}-plan.json')), 'peer freeze')
    require(source == blob(peer, f'graph/busyrate9/held-{lane}.json'), 'decision blob')
    observed = datetime.fromisoformat(decision['first_observed'])
    require(stamp(peer) <= observed <= stamp(commit) and observed <= datetime.fromisoformat('2026-12-17T17:00:00-08:00'),
            'publication order')
    print('peer', peer[:11], sha(source), 'committed', stamp(peer), 'observed', observed, 'release', stamp(commit))
    return sha(raw), forecast


def launch():
    original = seal(FREEZE, 'c-')
    path = 'graph/perfwave9/c-launch.json'
    raw = blob(AMENDMENT, path)
    require(json.loads(blob(AMENDMENT, 'orchestration/ledger/frozen.json'))[
            'polymorphic-tensile/' + path]['sha256'] == sha(raw), 'revised seal')
    worker = 'tools/perfwave9/worker.py'
    original['staged'][worker] = sha(blob(AMENDMENT, worker))
    require(original == json.loads(raw), 'non-worker drift')
    for name, digest in original['staged'].items():
        require(sha(blob(AMENDMENT, name)) == digest, name)
    print('worker-only amendment', stamp(AMENDMENT), sha(raw))
    return original


def replay(commit, path, release_commit, release_hash, rows, evidence, jobs, manifest, lane='c'):
    prefix = f'graph/perfwave9/{lane}-{lane.upper()}'
    report = json.loads(blob(commit, prefix + '.json'))
    seal_commit, seal_file = (AMENDMENT, 'c-launch') if lane == 'c' else ('f3c9ea955e3', 'd-freeze')
    start = json.loads((path / 'start.json').read_bytes())
    end = json.loads((path / 'end.json').read_bytes())
    require(start == report['start'] and end == report['end'] and not any(end['codes']) and
            start['freeze'] == sha(blob(seal_commit, f'graph/perfwave9/{seal_file}.json')) and
            start['prices'] == manifest['price_sha256'] and start['release_sha256'] == release_hash, 'envelope')
    git('merge-base', '--is-ancestor', release_commit, start['commit'])
    git('merge-base', '--is-ancestor', seal_commit, start['commit'])
    for meta in (start['before'], end['after']):
        require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], 'metadata')
    data, repeated, devices = {}, {}, {}
    starts, ends, again = [], [], []
    counts = Counter()
    for filename in sorted(path.glob('gpu*.json')):
        batch = json.loads(filename.read_bytes())
        raw = filename.with_suffix('.out').read_bytes()
        require(batch['returncode'] == 0 and sha(raw) == batch['stdout_sha256'] ==
                report['batches'][filename.stem]['stdout'] and not filename.with_suffix('.err').read_bytes(), filename.name)
        replica = batch['replicate']
        target = repeated if replica else data
        started = datetime.fromisoformat(batch['started'])
        if replica:
            again.append(started)
        else:
            starts.append(started)
            ends.append(datetime.fromisoformat(batch['finished']))
        lines = iter(raw.decode().splitlines())
        require(next(lines).startswith('DEVICE gfx942 304 '), 'device')
        for key in batch['cases']:
            require(key not in target and next(lines) == 'CASE ' + key and batch['release'] == jobs[key]['release'], key)
            require(devices.setdefault(key, batch['gpu']) == batch['gpu'] ==
                    report['replicates' if replica else 'rows'][key]['gpu'], key)
            segment = list(iter(lambda: next(lines), 'END ' + key))
            pairs = blocks_from(segment)
            require(pairs and list(pairs) == jobs[key]['command'].split()[-len(pairs):], key)
            counts.update(check_case(rows[key], segment, evidence[key], pairs))
            target[key] = pairs
        require(next(lines, None) is None, filename.name)
    first = min(starts) + timedelta(seconds=51.5)
    require(first > max(stamp(seal_commit), stamp(release_commit)) and max(ends) <= min(again), 'timing order')
    if lane == 'd':
        require(first < datetime.fromisoformat('2026-12-17T16:30:00-08:00'), 'D cutoff')
    require(set(data) == set(manifest['admit'][lane.upper()]) and set(repeated) == set(manifest['replicate']), 'coverage')
    print('corrected start', first, counts)
    outstanding = {(key, pair): values for key, observed in data.items() for pair, values in observed.items()}
    for line in blob(commit, prefix + '-pairs.jsonl').splitlines():
        row = json.loads(line)
        original = outstanding.pop((row['case'], row['pair']))
        require(row['uid'] == rows[row['case']]['uid'] and all(isclose(number, row[field], abs_tol=1e-10)
                for number, field in zip(original, ('observed', 'floor', 'sd_pp'))), 'contrast')
    require(not outstanding, 'unpublished pairs')
    groups = defaultdict(dict)
    outside = 0
    for key, samples in repeated.items():
        require(samples.keys() == data[key].keys(), key)
        local = defaultdict(list)
        for pair, values in samples.items():
            family = 'gsu' if pair in ('AG', 'ST') else 'su' if pair in ('AS', 'AC') else 'wgm'
            outside += abs(values[0] - data[key][pair][0]) > values[1] + data[key][pair][1]
            local[family].append(abs(log1p(values[0]/100) - log1p(data[key][pair][0]/100)))
        for family, gaps in local.items():
            groups[family][key] = median(gaps)
    print('outside summed floors', outside, 'of', sum(map(len, repeated.values())))
    for family, case_drifts in groups.items():
        gaps = list(case_drifts.values())
        print(family, 'replicated bodies, median/p90', len(gaps), median(gaps), quantiles(gaps, n=10, method='inclusive')[8])
    diagnostics = json.loads(blob(commit, f'graph/perfwave9/{lane}-noise.json'))['checks']
    for edit in ('gsu', 'gsu_strict', 'su0', 'uso1', 'uso2'):
        group = groups['gsu' if edit.startswith('gsu') else 'su']
        count = Counter()
        for key, job in jobs.items():
            pair = job['pairs'][edit]['edit']
            if not pair:
                continue
            relative = expm1(median(gap for case, gap in group.items() if case != key))
            first, floor, _ = data[key][pair]
            second, mirror, _ = repeated.get(key, {}).get(pair, (0, 0, 0))
            strong = abs(first) > max(floor, (100 + first) * relative)
            valid = first * second > 0 and abs(second) > max(mirror, (100 + second) * relative)
            count.update(pairs=1, mirror=abs(first) > floor, drift=strong,
                         sensitivity=strong and (abs(first) >= 3 or valid))
        require(all(diagnostics[edit + '.edit']['all'][field] == value for field, value in count.items()), edit)
        print(edit, count)
    return data


def infer(rows, panels, lane='c'):
    strict = {row['id']: row for row in panels['gsu_strict']}
    errors = np.array([[abs(log1p(strict[key]['observed']/100) - log1p(strict[key]['prices'][method]/100))
                        for method in ('F0', 'F1', 'F2')] for key in rows])
    generator = np.random.default_rng({'c': 9315, 'd': 9327}[lane])
    for ga in ((2, 3) if lane == 'c' else (2,)):
        for adding in (True, False):
            selected = [index for index, row in enumerate(rows.values()) if
                        row['ga'] == ga and (row['natural'] == 1) == adding]
            require(len(selected) == (128 if lane == 'c' else 105 if adding else 81), 'stratum')
            print(ga, 'add' if adding else 'remove', np.median(errors[selected], axis=0))
    draws = []
    for _ in range(100):
        picks = generator.integers(len(rows), size=(100, len(rows)))
        draws.extend(np.median(errors[picks], axis=1))
    draws = np.array(draws)
    for first, second in [(2, 0), (1, 0), (2, 1)]:
        print('F%d-F%d' % (first, second), np.median(errors[:, first])-np.median(errors[:, second]),
              np.quantile(draws[:, first]-draws[:, second], [.025, .975]))
    labels, groups = np.unique([row['macro'] for row in rows.values()], return_inverse=True)
    weights = np.random.default_rng(9420918).multinomial(len(labels), np.full(len(labels), 1/len(labels)), 10000)
    gaps = []
    for draw in weights:
        baseline, final = np.median(np.repeat(errors[:, [0, 2]], draw[groups], axis=0), axis=0)
        gaps.append(final - baseline)
    print('diagnostic F2-F0', len(labels), 'macros', np.quantile(gaps, [.025, .975]))


def peer_pairs(measured, forecast, jobs, commit, lane='c'):
    remaining = {(key, pair) for key, values in measured.items() for pair in values}
    for line in blob(commit, f'graph/busyrate9/{lane}-pairs.jsonl').splitlines():
        row = json.loads(line, object_pairs_hook=unique)
        key, pair = row['case'], row['pair']
        remaining.remove((key, pair))
        item = forecast['rows'][key]
        require(item['body'] == row['body'] and all(isclose(row[field], measured[key][pair][index], abs_tol=1e-10)
                for index, field in enumerate(('observed', 'floor'))), key)
        for label in row['labels']:
            name, role = label.split('.')
            require(jobs[key]['pairs'][name][role] == pair and all(isclose(value, row['prices'][method], abs_tol=1e-10)
                    for method, value in zip(forecast['methods'], item['delta_pct'][name][role], strict=True)), label)
    require(not remaining, 'missing peer pairs')


def main(release_commit=None, result=None, directory=None):
    frame, prices, work = load_c(FREEZE)
    rows = {row['id']: row for row in frame['rows']}
    evidence = defaultdict(dict)
    for (key, arm, post), packet in packets(DATA / 'c-packed.tsv', prices, work).items():
        evidence[key][arm, post] = packet
    if not release_commit:
        verify_peer('1d39f7aea2a', rows, prices)
        return
    digest, forecast = release(release_commit, rows, prices)
    manifest = launch()
    if result:
        measured = replay(result, Path(directory), release_commit, digest, rows, evidence, work['jobs'], manifest)
        peer_pairs(measured, forecast, work['jobs'], '9ce308ba6eb')
        panels = logical(measured, forecast['rows'], work['jobs'], forecast['methods'])
        infer(rows, panels)


if __name__ == '__main__':
    main(*sys.argv[1:])
