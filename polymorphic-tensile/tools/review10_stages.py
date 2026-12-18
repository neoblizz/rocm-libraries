#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_stages.py [revision [events_dir]] (exposed P20 only)."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import ceil, expm1, isclose, log1p
from pathlib import Path
from statistics import median, stdev
import sys

import numpy as np

from review9_clock import blob, require, sha
from review10_pressure import resolve


FIELDS = {'wall': 'main setup write sync read_add output drain',
          'wave': 'main setup write nonwinner winner handoff read_add output',
          'tail': 'entry_delay prefix last_entry'}


def capture(raw, width, parts):
    slots = np.frombuffer(raw, '<u4').reshape(-1, 4, 8)
    count = width // 64
    require(width in (128, 256) and not slots[:, count:].any(), 'inactive wave')
    active = slots[:, :count].reshape(-1, 8).astype(np.int64)
    require(active[:, [0, 1, 6]].all(), 'missing endpoints')
    times = (active[:, :7] - active[0, 0] + 2**31) % 2**32 - 2**31
    start, main, ready, fence, election, reduction, end = times.T
    require(end.max() - start.min() < 2**31 and (start <= main).all() and (main <= end).all(), 'prefix order')
    last = start[main.argmax()]
    tail = [last - start.min(), main.max() - last, np.ptp(start)]
    if parts == 1:
        require(not active[:, [2, 3, 4, 7]].any() and active[:, 5].all() and
                ((main <= reduction) & (reduction <= end)).all(), 'direct path')
        boundaries = [start.min(), main.max()] + [reduction.max()] * 4 + [end.max()] * 2
        wave = [main - start, reduction - main, 0, 0, 0, 0, 0, end - reduction]
    else:
        key = active[:, 7]
        order = key.argsort().reshape(-1, parts)
        winners = active[:, 4] != 0
        writes = active[:, 3] != 0
        require((key[order] == 4 * np.arange(len(order))[:, None]).all() and
                (winners[order].sum(axis=1) == 1).all() and np.array_equal(winners, active[:, 5] != 0)
                and (writes == (~winners if parts == 2 else True)).all(), 'split roles')
        supplied = np.where(writes, fence, ready)
        latest = supplied[order].max(axis=1)[key[winners] // 4]
        picked, done, output = election[winners], reduction[winners], end[winners]
        require(active[:, 2].all() and ((main <= ready) & (ready <= supplied) & (supplied <= end)).all()
                and ((latest <= picked) & (picked <= done) & (done <= output)).all(), 'stage order')
        boundaries = [start.min(), main.max(), ready.max(), supplied.max(), picked.max(), done.max(),
                      output.max(), end.max()]
        wave = [main - start, ready - main, (fence - ready)[writes], (end - supplied)[~winners],
                picked - supplied[winners], picked - latest, done - picked, output - done]
    return [*np.diff(boundaries), *map(np.median, wave), *tail, end.max() - start.min()]


def opening(lines, case, job, observer):
    require(next(lines) == 'CASE ' + case, case)
    tokens = job['command'].split()[8:]
    packs = {}
    for offset in range(0, len(tokens), 13):
        arm, _, _, _, mask, index, uid, space, groups, width, symbol, packet, post = tokens[offset:offset + 13]
        tag = f'{arm} {index} {uid} {symbol}'
        require(mask == '3' and post == '0' and [next(lines) for _ in range(4)] ==
                ['ARM ' + arm, 'PICK ' + tag, 'BIND ' + tag, f'SPACE {arm} {space}'], case)
        packs[arm] = f'PACK {arm} 0 {symbol} {packet} {groups} {width}'
    require(next(lines) == f"OBSERVER {observer['copy']} {2 + int('fast' in observer['sites'])}", case)
    checks = []
    for pattern in range(4):
        for arm in sorted(packs):
            if not pattern:
                require(next(lines) == packs[arm], case)
            gate = next(lines).split()
            bits = int(gate[4])
            tag = f'{arm} {pattern} 8 {bits} 8 {bits}'
            require(0 <= bits < 2**32 and gate == f'GATE {tag} 1'.split() and next(lines) == 'COPY ' + tag, case)
            checks.append(bits)
    return list(packs), sha((json.dumps(checks, separators=(',', ':')) + '\n').encode())


def replay(case, job, observer, row, lines, stream, digest):
    arms, gates = opening(lines, case, job, observer)
    require(gates == row['gates'] and len(arms) == 4 and row['body'] == observer['body'] and
            row['uid'] == job['uid'] and row['natural'] == job['natural'], case)
    visits, times = defaultdict(list), defaultdict(list)
    for block in range(8):
        order = list(range(4))
        order = order[block % 4:] + order[:block % 4]
        for slot, position in enumerate(order + order[::-1]):
            parts = 1 << position
            tag, number, index, arm, original, copy, size, checksum = next(lines).split()
            require((tag, int(number), int(index), arm, int(size)) ==
                    ('EVENT', block, slot, arms[position], 128 * job['tiles'] * parts), case)
            raw = stream.read(int(size))
            digest.update(raw)
            require(sha(raw) == checksum and min(float(original), float(copy)) > 0, case)
            visits[parts].append(capture(raw, job['width'], parts))
            times[parts].append((float(original), float(copy)))
    require([next(lines) for _ in range(5)] == [f'CALLS {arm} 8 0' for arm in sorted(arms)] + ['END ' + case], case)
    blocks, mirrors = {}, {}
    for parts, values in visits.items():
        arm = row['arms'][str(parts)]
        expected = [arm[field][name] for field, names in FIELDS.items() for name in names.split()] + [arm['span_us']]
        require(len(values) == arm['captures'] == 16 and not arm['rejected'] and
                arm['waves'] == 16 * job['tiles'] * parts * (job['width'] // 64) and
                np.array_equal(np.median(values, axis=0) / 100, expected), (case, parts, 'clock'))
        original, copy = np.array(times[parts]).T
        first, last = original[::2], original[1::2]
        blocks[parts] = (first + last) / 2
        mirrors[parts] = 100 * median(abs(first - last) / blocks[parts])
        require(np.allclose([median(original), median(copy), median(copy / original), stdev(blocks[parts])],
                            [arm[key] for key in ('original_us', 'observer_us', 'inflation', 'sd_us')],
                            atol=1e-11, rtol=0), (case, parts, 'event'))
    for parts in (2, 4, 8):
        pair = row['pairs'][str(parts)]
        ratios = blocks[parts] / blocks[1]
        require(np.allclose([100 * (median(ratios) - 1), max(mirrors[1], mirrors[parts]), 100 * stdev(ratios)],
                            [pair[key] for key in ('observed', 'floor', 'sd_pp')], atol=1e-11, rtol=0), case)


def scores(rows, repeats, prices, parts, result):
    primary, replica = [{key: row['pairs'][parts] for key, row in group.items()} for group in (rows, repeats)]
    change = {key: abs(log1p(pair['observed']/100) - log1p(primary[key]['observed']/100))
              for key, pair in replica.items()}
    drift = {key: expm1(median(value for other, value in change.items() if key != other)) for key in primary}
    resolved = {key for key, pair in primary.items() if resolve(pair, replica.get(key), drift[key])}
    require(result['resolved'] == len(resolved) and not result['enable'] and
            isclose(100 * median(drift.values()), result['median_between_pp']), parts)
    for key, field in [('observed', 'median_pct'), ('floor', 'median_mirror_pp'), ('sd_pp', 'median_sd_pp')]:
        require(isclose(median(pair[key] for pair in primary.values()), result[field]), field)
    for method in ('F0', 'F1', 'F2'):
        report = result['predictions'][method]
        prices_pct = {key: prices[key]['arms'][parts]['delta_pct'][method] for key in primary}
        errors = [abs(log1p(prices_pct[key]/100) - log1p(pair['observed']/100)) for key, pair in primary.items()]
        correct = {key for key in resolved if prices_pct[key] * primary[key]['observed'] > 0}
        require(isclose(median(errors), report['median_abs_log']) and len(correct) == report['sign_hits'], method)
        for factor, fields in [(0, ('gain_calls', 'gain_hits', 'precision')), (200, ('over_two', 'over_hits', 'over_precision'))]:
            calls = {key for key in primary if prices_pct[key] < -factor * drift[key]}
            hits = len(calls & correct)
            require(tuple(report[name] for name in fields) == (len(calls), hits, hits/len(calls) if calls else None), method)
    print(parts, 'resolved', len(resolved), 'between pp', 100 * median(drift.values()))


def profiles(primary, samples, report):
    require(samples.keys() == primary.keys() and all(row[field] == primary[case][field] for case, row in samples.items()
            for field in ('gpu', 'uid', 'body', 'gates')), 'profile identity')
    for index, parts in enumerate('1248'):
        totals = report['profile'][parts]
        counts = [row['counts'][parts] for row in samples.values()]
        covered = [row['covered_launches'][index] for row in samples.values()]
        regions = Counter()
        for group, launches in zip(counts, covered, strict=True):
            require(0 <= launches <= 32 and bool(group) == bool(launches), 'profile coverage')
            regions.update(group)
        require(totals['counts'] == regions and totals['samples'] == sum(regions.values())
                and totals['bodies'] == sum(map(bool, covered)) and totals['sampled_launches'] == sum(covered)
                and totals['refused'] == sum(str(item['parts']) == parts for row in samples.values() for item in row['refused'])
                and all(value == sum(key in group for group in counts) for key, value in totals['covered'].items()), parts)
    for name, predicate in [('any', any), ('all_four', all)]:
        require(report['profile_bodies_' + name] == sum(predicate(row['covered_launches']) for row in samples.values()), name)


def refill(jobs, prices, primary, repeats):
    """Replay bc029cffa86, section 5, using stage start spans only, never event totals."""
    occupancy = {uid: kernel['recipe']['size']['CUOccupancy'] for panel in ('plan', 'c-plan')
                 for uid, kernel in json.loads(blob('117f0c31d76', f'graph/perfwave9/{panel}.json'))['kernels'].items()}
    for name, rows in [('primary', primary), ('repeat', repeats)]:
        intercepts = []
        for case, row in rows.items():
            tiles = jobs[case]['tiles']
            if occupancy[row['uid']] != 1 or tiles * 4 <= 304:
                continue
            residual = {}
            for parts in (4, 8):
                rounds = ceil(tiles * parts / 304)
                interval = row['arms'][str(parts)]['tail']['last_entry'] / (rounds - 1)
                paid = prices[case]['arms'][str(parts)]['pre_service_us'] - (4.5 * 2200) / 2100
                residual[parts] = interval - paid / rounds
            intercepts.append(2 * residual[8] - residual[4])
        positives = sum(value > 0 for value in intercepts)
        if name == 'primary':
            require((len(intercepts), positives, round(median(intercepts), 3)) == (223, 213, 3.716), 'refill rule')
        print(name, 'eligible', len(intercepts), 'positive', positives, 'refill us', median(intercepts))


def main(commit='2bb7b2968c4', root=Path.home() / 'pt-data/codex-ga3-10/events1'):
    report = json.loads(blob(commit, 'graph/edits/codex-ga3-10-calibration.json'))
    pin = report['evidence']['pin']
    require(pin.startswith('3dbf6bfcbbd'), 'contract')
    for path, digest in report['evidence']['hashes'].items():
        require(sha(blob(commit, path)) == digest, path)
    def table(name):
        items = list(map(json.loads, blob(commit, 'graph/ga3-10/' + name + '.jsonl').splitlines()))
        records = {row['case']: row for row in items}
        require(len(records) == len(items), name)
        return records
    jobs = json.loads(blob(pin, 'graph/ga3-10/attribution-jobs.json'))['jobs']
    observers = json.loads(blob(pin, 'graph/ga3-10/observers.json'))
    plan = json.loads(blob(pin, 'graph/edits/codex-ga3-10-attribution.json'))
    primary, repeats, prices = map(table, ('stages', 'repeats', 'attribution-prices'))
    profiles(primary, table('pc'), report)
    require(primary.keys() == prices.keys() == jobs.keys() and repeats.keys() == set(plan['replicas']) and
            blob(commit, 'graph/ga3-10/attribution-prices.jsonl') == blob(pin, 'graph/ga3-10/attribution-prices.jsonl'), 'coverage')
    run = json.loads(blob(commit, 'graph/ga3-10/receipts.json'))['runs']['events']
    base = Path(root) / 'result'
    require(run['start']['commit'] == pin and run['end']['status'] == [0] * 6 and
            run['ledger_sha256'] == sha((Path(root) / 'ledger.jsonl').read_bytes()), 'envelope')
    for side in ('start', 'end'):
        meta = run[side]['meta']
        require(json.loads((base / (side + '.json')).read_bytes()) == run[side] and meta['clocks'] and
                meta['power_cap_w'] == [750] * 8 and meta['skus'] == ['M3000100'] * 8, side)
    seen, starts, ends = set(), [], []
    for name, checksum in run['receipts'].items():
        folder = base / name
        raw = (folder / 'receipt.json').read_bytes()
        batch = json.loads(raw)
        repeat = batch['repeated']
        (starts if repeat else ends).append(batch['started' if repeat else 'ended'])
        stdout = (folder / 'stdout').read_bytes()
        require(sha(raw) == checksum and not batch['status'] and sha(stdout) == batch['hashes']['stdout'] and
                sha(''.join(jobs[case]['command'] + '\n' for case in batch['cases']).encode()) == batch['input_sha256'], name)
        lines = iter(stdout.decode().splitlines())
        require(next(lines) == 'DEVICE gfx942 304 70226015 70226015 2100000' and next(lines) == 'WALL 100000', name)
        digest = sha256()
        with (folder / 'ticks.bin').open('rb') as stream:
            for case in batch['cases']:
                row = (repeats if repeat else primary)[case]
                require((repeat, case) not in seen and row['gpu'] == batch['gpu'] == primary[case]['gpu']
                        and primary[case]['gates'] == row['gates'] and batch['release'] == jobs[case]['release'], case)
                seen.add((repeat, case))
                replay(case, jobs[case], observers[case], row, lines, stream, digest)
            require(not stream.read(1) and digest.hexdigest() == batch['hashes']['ticks.bin'] and next(lines, None) is None, name)
    require(len(seen) == 582 and max(ends) <= min(starts), 'replica barrier')
    refill(jobs, prices, primary, repeats)
    for parts in ('2', '4', '8'):
        scores(primary, repeats, prices, parts, report['measured_delta'][parts])
    for group, cases in [('all', primary.values()), ('repeat_only', repeats.values()),
                         ('natural_one', [row for row in primary.values() if row['natural'] == 1]),
                         ('natural_split', [row for row in primary.values() if row['natural'] > 1])]:
        summary = report['stages'][group]
        require(summary['bodies'] == len(cases), group)
        for parts in '1248':
            published = summary['median_us'][parts]
            arms = [row['arms'][parts] for row in cases]
            require(all(published[key] == median(arm[key] for arm in arms) for key in
                        ('original_us', 'observer_us', 'span_us', 'inflation')) and published['rejects'] == 0 and
                    all(published[key] == sum(arm[key] for arm in arms) for key in ('captures', 'waves')), parts)
        for field, names in FIELDS.items():
            for name in names.split():
                values = {parts: np.array([row['arms'][parts][field][name] for row in cases]) for parts in '1248'}
                delta = values['8'] - values['4']
                require(all(median(vector) == summary['median_us'][parts][field][name] for parts, vector in values.items())
                        and summary['paired_8_minus_4'][field][name] ==
                        dict(median_us=median(delta), increases=int(sum(delta > 0))), (group, name))
        print(group, len(cases), '8-4 wall main us', summary['paired_8_minus_4']['wall']['main']['median_us'])


if __name__ == '__main__':
    main(*sys.argv[1:])
