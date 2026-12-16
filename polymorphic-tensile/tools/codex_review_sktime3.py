#!/usr/bin/env python3
"""Usage: codex_review_sktime3.py MAG_REV [--published] [--raw DIR] — check the 720 copied ABBA receipts, CPU only."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import math
from pathlib import Path
from statistics import mean, median

from codex_review_archive2 import keyed
from codex_review_graphrows import Snapshot, exact, positive
from codex_review_pub3 import before, introduced
from codex_review_queue import require
from codex_review_skprobe3 import ARMS, FREEZE, RAW, audit, probe, receipt, table


CELLS = 'data/graph_mag_sk_cells_gfx942.csv'
CHECKSUMS = {
    'meta.csv': 'ded26b6e8c3436f4eed144d7dc5e529f2a32951283233b5699c42a51dcfe7441',
    'timing.csv': 'e0a7dbfe055096a009beec118f8928c5b293be84036fd46deddc1fcf8003dd69',
    'logs': '1b32de0a23c8ae042a0b97d8e9c42a95ca1150c7a1e455948fcf5c872a653a68',
}
CHANGED = {'arms', 'status', 'n_timings_expected', 'inc_norm_error', 'repeats', 'n_timings', 'iters',
           'sk3_norm_error', 'sk3_valid', 'inc_valid'}
ORDER = (('inc', 'sk3', 'sk3', 'inc'), ('sk3', 'inc', 'inc', 'sk3'))


def slots(key, row, before_run, meta, calls, logs):
    require({name for name in before_run.keys() | meta.keys() if before_run.get(name) != meta.get(name)} <= CHANGED,
            'probe vs timing metadata')
    exact(meta, cell=key, status='measured', arms='inc sk3', repeats=6, n_timings=24, n_timings_expected=24,
          inc_valid='skipped(size)', sk3_valid='skipped(size)')
    iterations = int(meta['iters'])
    require(10 <= iterations <= 2000 and len(logs) == len(calls) == 24, 'missing or extra receipt')
    values = defaultdict(list)
    for index, (call, line) in enumerate(zip(calls, logs, strict=True)):
        block, position = divmod(index, 4)
        arm = ORDER[block % 2][position]
        pin, uid = row[arm + '_index'], row[arm + '_uid']
        duration = positive(call['us'])
        exact(call, cell=key, arm=arm, block=block, pos=position, index=pin, uid=uid, iters=iterations, us=repr(duration))
        expected = f'## time {arm} b{block} p{position} ok index={pin} uid={uid} us={duration!r}'
        require(line == expected, ('slot echo', key, index))
        values[arm].append(duration)
    return values


def reduce_cell(row, values):
    control, edit = (values[arm] for arm in ARMS)
    require(len(control) == len(edit) == 12 and all(0 < value < math.inf for value in control + edit), 'invalid calls')

    def spread(series):
        return max(abs(series[pos + 1] / series[pos] - 1) for pos in range(0, 12, 2)) * 100

    null = spread(control)
    ratio = math.fsum(edit) / math.fsum(control)
    retained = null <= 5
    summary = {field: row[field] for field in ('cell', 'kernel', 'M', 'N', 'K', 'stratum', 'declared', 'inc_uid', 'sk3_uid')}
    summary.update(retained=int(retained), why='' if retained else f'A/A spread {null:.2f}% > 5.0%',
                   base_us=round(median(control), 4), meas_pct=round(100 * (ratio - 1), 4),
                   min_pct=round(100 * (min(edit) / min(control) - 1), 4), aa_null_pct=round(null, 4),
                   sk_null_pct=round(spread(edit), 4), noise_pct=round(max(1., null), 4), n_timings=24,
                   n_expected=24, prov=row['probe_prov'], run='time1')
    return summary


def archive(snapshot, raw):
    runner, plan, catalog, bindings = audit(snapshot, raw)
    directory = raw / 'time1'
    for name in ('meta.csv', 'timing.csv'):
        require(sha256((directory / name).read_bytes()).hexdigest() == CHECKSUMS[name], name)
    metadata = keyed(table(directory / 'meta.csv'), 'cell')
    original = keyed(table(raw / 'probe1/meta.csv'), 'cell')
    calls = table(directory / 'timing.csv')
    require(list(metadata) == list(original) == [(key,) for key in plan] and len(calls) == 720, 'run coverage')
    require(list(calls[0]) == 'cell arm block pos us iters index uid'.split(), 'slot schema')
    logs = {path.name: path.read_bytes() for path in (directory / 'logs').glob('cell*.log')}
    require(set(logs) == {f'cell{key}.log' for key in plan}, 'cell log coverage')
    receipt(logs, CHECKSUMS['logs'])
    counts, results, times = Counter(), {}, {}
    for index, (key, row) in enumerate(plan.items()):
        text = logs[f'cell{key}.log'].decode()
        boundary = text.index('## time ')
        meta = metadata[key,]
        probe(runner, text[:boundary], row, meta, catalog[key][1], bindings[row['kernel']], counts, timing=True)
        series = slots(key, row, original[key,], meta, calls[24*index:24*(index+1)], text[boundary:].splitlines())
        results[key] = reduce_cell(row, series)
        times[key] = series
    print('time1 probe rows', dict(counts), 'slot echoes', len(calls), 'ABBA blocks', len(calls)//4)
    return results, times


def compare(snapshot, results):
    source = introduced(snapshot, CELLS)
    before(introduced(snapshot, FREEZE), source)
    saved = keyed(source.csv(CELLS).values(), 'cell')
    require(list(saved) == [(key,) for key in results], 'publication roster')
    for key, row in results.items():
        require(saved[key,].keys() == row.keys(), 'publication schema')
        exact(saved[key,], **row)
    print('published fields verified', source.rev[:11], len(results) * len(next(iter(results.values()))))
    return source


def report(results, times):
    for label in 'WPCS':
        rows = [row for row in results.values() if row['stratum'] == label and row['retained']]
        if rows:
            print(label, 'retained', len(rows), 'median %, median floor, median null, worst SK null',
                  *(round(median(row[field] for row in rows), 5) for field in ('meas_pct', 'noise_pct', 'aa_null_pct')),
                  max(row['sk_null_pct'] for row in rows))
    print('AA failures', {key: row['aa_null_pct'] for key, row in results.items() if not row['retained']})
    print('retained edit null above 5%', {key: row['sk_null_pct'] for key, row in results.items()
                                        if row['retained'] and row['sk_null_pct'] > 5})
    print('floor=1%', sum(row['noise_pct'] == 1 for row in results.values() if row['retained']),
          'median vs mean anchor differences >1%', sum(abs(median(series['inc']) / mean(series['inc']) - 1) > .01
                                                        for series in times.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--raw', type=Path, default=RAW)
    parser.add_argument('--published', action='store_true')
    args = parser.parse_args()
    snapshot = Snapshot(args.mag)
    reduced, measurements = archive(snapshot, args.raw)
    report(reduced, measurements)
    if args.published:
        compare(snapshot, reduced)
