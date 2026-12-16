#!/usr/bin/env python3
"""Usage: codex_review_blocks.py ~/pt-data/uso-column-mode [--detail] [--reported REV] [--retest BUILD]

Audit four mirrored repeats in each of the three column-mode
experiments. Match adaptive results to the original bench output before
any filtering; keep slot deletion and complete-block exclusion separate.
Optional report_{ab_heur,ab_pin,optb_ab}.csv files are uso_col_report.py
outputs at CV <= .20 for cross-checking the original reduction.
--retest uses the column build root to verify all eight KV repeats per band.
--gsuc BUILD checks only P6: object, arguments, both axes and timing.
"""

import argparse
from collections import Counter
import math
from pathlib import Path
import re
from statistics import mean, median, stdev
import zlib

from codex_review_column import GSUC, KEY, OPT_B, POST, SHAPES_COL, SPLITS, design, option_b, read, verify_build
from codex_review_evidence import RESULTS, geo, groups, table
from codex_review_fp8 import require


ARMS = {'ab_heur': ['base', 'col', 'uso1'], 'ab_pin': ['base', 'col', 'uso1', 'map0'],
        'optb_ab': list(SPLITS)}
CHECKS = {('llama3-8b-gateup', '128', '10660'), ('llama3-70b-gateup', '512', '10555'),
          ('llama3-8b-q', '512', '10555')}
METRICS = ('mean_us', 'min_us', 'us')


def validate_block(key, rows, log, arms):
    shape, tokens, pin, rep = key
    height, depth = map(str, SHAPES_COL[shape])
    title = f'cell {shape}' + ('' if pin == '729' else f' t={tokens} si={pin}') + f' rep={rep}'
    require(log.startswith(title + '\n'), title)
    order = arms + arms[::-1] + ['nA', 'nB']
    require([row['slot'] for row in rows] == order, (key, 'slots'))
    require([row['arm'] for row in rows] == order[:-2] + ['base', 'base'], (key, 'arm'))
    entries = re.findall(r'^\[0\]:(.*)\n    (.*)$', log, re.M)
    require(len(entries) == log.count('Is supported 1 / Total solutions: 1') == len(order), key)
    require(log.count('Measure 150ms (max 800ms)') == len(order), key)
    for row, (header, values) in zip(rows, entries):
        record = dict(zip(header.split(','), values.split(','), strict=True))
        require((row['N_out'], row['K'], row['dtype']) == (height, depth, 'f16_r'), key)
        expected = dict(transA='T', transB='N', m=height, n=tokens, k=depth, batch_count='1', grouped_gemm='0',
                        alpha='1', beta='0', lda=depth, ldb=depth, ldc=height, ldd=height,
                        a_type='f16_r', b_type='f16_r', c_type='f16_r', d_type='f16_r', compute_type='f32_r',
                        stride_a=str(int(height) * int(depth)), stride_b=str(int(tokens) * int(depth)),
                        stride_c=str(int(height) * int(tokens)), stride_d=str(int(height) * int(tokens)),
                        activation_type='none', bias_vector='0', use_gpu_timer='0', rotating_buffer='0', flush='0')
        require(expected.items() <= record.items(), (key, 'bench problem'))
        require(record.get('splitK') == ('8' if row['arm'] == 'b8rt' else None), (key, 'splitK'))
        require(all(record[name] == row[name] for name in ('mean_us', 'min_us', 'cv', 'status')), (key, row['slot']))
        row['us'] = record['us']
        require(0 < float(row['min_us']) <= float(row['mean_us']) < math.inf and
                float(row['min_us']) <= float(row['us']) < math.inf and
                0 <= float(row['cv']) < math.inf and row['status'] in ('converged', 'noisy', 'stable'), key)
        require(int(record['hot_iters']) == int(record['batch']) * int(record['samples']) > 0, key)


def load(root, name, arms, expected, repeats=4):
    rows = read(root / f'uso_col_{name}.csv')
    blocks = groups(rows, *KEY, 'rep')
    require(set(blocks) == {cell + (str(rep),) for cell in expected for rep in range(1, repeats + 1)}, name)
    raw = (root / f'uso_col_{name}.raw.log').read_text()
    sections = re.split(r'(?m)(?=^cell )', raw)
    require(len(sections) == len(blocks) + 1 and not sections[0], name)
    for (key, frame), log in zip(blocks.items(), sections[1:]):
        validate_block(key, frame, log, arms)
    print(name, len(rows), 'slots', Counter(row['status'] for row in rows),
          'CV > .20', Counter(row['slot'] for row in rows if float(row['cv']) > .20))
    return blocks


def check_retest(root, build):
    import msgpack

    name = 'ab_heur_kv'
    expected = {('llama3-8b-kv', tokens, '-1') for tokens in ('128', '512')}
    arms = ARMS['ab_heur']
    blocks = load(root, name, arms, expected, 8)
    prefix = root / f'uso_col_{name}'
    require(prefix.with_suffix('.attempts').read_text().splitlines() == [','.join(key) for key in blocks], 'attempts')
    timings = [row for block in blocks.values() for row in block]
    sidecar = read(prefix.with_suffix('.kernels.csv'))
    log = prefix.with_suffix('.raw.log').read_text()
    details = re.findall(r'^    --Solution index: +(\d+)\n    --Solution UID: +(0u[0-9A-Za-z]+)\n'
                         r'    --Solution name: +(\S+)\n    --kernel name: +(\S+)$', log, re.M)
    require(len(details) == log.count('--Solution index:') == log.count('--kernel name:') ==
            log.count('--Solution UID:') == len(sidecar) == len(timings), 'printed identities')
    directory = build / 'release/Tensile/library/gfx1201'
    path, = directory.glob('*HH_HH_HA_Bias_SAB_SCD_SAV_UA_Type_HH_HPA*Alik_Bljk*dat.zlib')
    entries = msgpack.unpackb(zlib.decompress(path.read_bytes()), strict_map_key=False)['solutions']
    pins = {str(entry['index']): entry for entry in entries}
    gated = groups(read(root / 'uso_col_gate_heur.csv'), *KEY, 'arm')
    probes = groups(read(root / 'uso_col_args_heur.csv'), *KEY, 'arm')
    alphabet = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
    found = Counter()
    for timing, meta, (index, uid, solution, kernel) in zip(timings, sidecar, details, strict=True):
        key = tuple(timing[field] for field in (*KEY, 'arm'))
        require(all(timing[field] == meta[field] for field in (*KEY, 'rep', 'slot', 'arm')), key)
        require((uid, kernel) == (meta['uid'], meta['kernel']), (key, 'sidecar'))
        gate_pin, = {(row['algo'], row['kernel']) for row in gated[key]}
        probe, = probes[key]
        require(gate_pin == (index, kernel) and kernel == probe['kernel'], (key, 'prior gate'))
        value = 0
        for symbol in uid[2:]:
            value = value * 62 + alphabet.index(symbol)
        entry = pins[index]
        require((value, solution, kernel) == (entry['solutionUid'], entry['name'], entry['kernelName']),
                (key, 'device library'))
        found[timing['tokens'], index, uid] += 1
    print('retest identities', found)
    for rule in ('all', 'strict', 'slot20'):
        records = [record for key, frame in blocks.items()
                   if (record := reduce_block(key, frame, arms, rule)) is not None]
        for (tokens,), rows in groups(records, 'tokens').items():
            nulls = [row['null_pct'] for row in rows if row['null_pct'] is not None]
            print('KV', rule, tokens, 'blocks', len(rows), 'singletons', sum(row['singles'] for row in rows),
                  'null n/medabs/SD', len(nulls), round(median(map(abs, nulls)), 3), round(stdev(nulls), 3),
                  pricing(rows, 'col'), pricing(rows, 'uso1'))
    return records


def check_runtime(root, revision):
    expected = [dict(shape=shape, arm=arm, check=axis, rep=rep, result='pass', kernel=POST.format(8))
                for shape, _, _ in sorted(OPT_B) for arm in ('b8', 'b8rt')
                for axis in ('row', 'column') for rep in ('1', '2', '3')]
    published = table(revision, RESULTS + 'uso_col_optb_rtgate_gfx1201.csv')
    require(read(root / 'uso_col_optb_rtgate.csv') == published == expected, 'runtime gate')
    print('runtime gate', len(published))


def reduce_block(key, frame, arms, rule):
    cutoff = {'all': math.inf, 'strict': .20, 'slot20': .20, 'slot05': .05}[rule]
    usable = [row for row in frame if float(row['cv']) <= cutoff]
    strict = len(usable) == len(frame) and all(row['status'] == 'converged' for row in frame)
    if rule == 'strict' and not strict:
        return None
    slots = {slot: rows for (slot,), rows in groups(usable, 'slot').items()}
    if not set(arms) <= slots.keys():
        return None
    out = dict(zip((*KEY, 'rep'), key))
    out.update(strict=int(strict), whole=int(len(usable) == len(frame)),
               singles=sum(len(slots[arm]) == 1 for arm in arms), null_pct=None)
    for metric, field in zip(METRICS, ('mean', 'min', 'median'), strict=True):
        times = {slot: median(float(row[metric]) for row in rows) for slot, rows in slots.items()}
        base = times['base']
        out['base_' + metric] = base
        if metric == 'mean_us' and 'nB' in times and 'nA' in times:
            out['null_pct'] = 100 * (times['nB'] - times['nA']) / base
        for arm in arms[1:]:
            out[f'{arm}_{field}_pct'] = 100 * (times[arm] / base - 1)
        if 'map0' in arms:
            out[f'control_{field}_pct'] = 100 * (times['col'] / times['map0'] - 1)
            out[f'col_uso1_{field}_pct'] = 100 * (times['col'] / times['uso1'] - 1)
        if 'b8rt' in arms:
            out[f'control_{field}_pct'] = 100 * (times['b8rt'] / times['b8'] - 1)
            for arm in ('b4', 'b8', 'b16'):
                out[f'{arm}_uso1_{field}_pct'] = 100 * (times[arm] / times['uso1'] - 1)
    return out


def compare(records, rows, label):
    expected = groups(records, *KEY, 'rep')
    actual = groups(rows, *KEY, 'rep')
    require(set(actual) == set(expected), label)
    for key, entries in actual.items():
        record, = entries
        source, = expected[key]
        for field, value in record.items():
            if field not in (*KEY, 'rep'):
                require((value == '' and source[field] is None) or
                        (value != '' and float(value) == round(source[field], 3)), (key, field))
    print('matched', label, len(actual))


def pricing(rows, arm):
    means = [row[f'{arm}_mean_pct'] for row in rows]
    minima = [row[f'{arm}_min_pct'] for row in rows]
    medians = [row[f'{arm}_median_pct'] for row in rows]
    by_cell = groups(rows, *KEY)
    equal = geo(median(row[f'{arm}_mean_pct'] for row in group) for group in by_cell.values())
    agree = sum(avg * low > 0 for avg, low in zip(means, minima))
    return (f'{arm} {geo(means):+.3f}/{geo(minima):+.3f}/{geo(medians):+.3f} '
            f'cell {equal:+.3f} sign {agree}/{len(rows)}')


def pairwise_splits(blocks, cutoff):
    """Compare two arms even if an unrelated arm loses both slots."""
    by_shape = groups([row for frame in blocks.values() for row in frame], 'shape')
    for (shape,), sample in by_shape.items():
        times = groups([row for row in sample if float(row['cv']) <= cutoff], 'slot')
        print(shape, 'CV limit', cutoff, 'median slot means',
              *(f"{arm}={median(float(row['mean_us']) for row in times[arm,]):.2f}" for arm in SPLITS))
        for arm in ('b4', 'b8', 'b16', 'b8rt'):
            reference = 'b8' if arm == 'b8rt' else 'uso1'
            deltas = []
            for frame in groups(sample, 'rep').values():
                usable = groups([row for row in frame if float(row['cv']) <= cutoff], 'slot')
                if usable[arm,] and usable[reference,]:
                    left, right = (median(float(row['mean_us']) for row in usable[slot,])
                                   for slot in (arm, reference))
                    deltas.append(100 * (left / right - 1))
            print('pairwise', arm, '/', reference, 'n, arithmetic mean', len(deltas), round(mean(deltas), 3))


def reuse_flags(records):
    """Evaluate the original 64 MiB footprint warning on the probed arguments."""
    rows = table('3945be3aaaf', RESULTS + 'uso_col_args_pin_gfx1201.csv')
    args = groups([row for row in rows if row['arm'] == 'base'], *KEY)
    require(args.keys() == design(True), 'pin arguments')
    cells = groups(records, *KEY)
    for key, frame in sorted(args.items()):
        row, = frame
        height, depth = SHAPES_COL[row['shape']]
        tokens = int(row['tokens'])
        tile_m, tile_n, unroll = map(int, row['kernel_mt'].removeprefix('MT').split('x'))
        stagger = int(row['StaggerU'])
        require(row['internalArg0'] == '0x22200001' and depth // unroll >= stagger << int(row['strideShift']), key)
        before = min(stagger, math.ceil(tokens / tile_n))
        after = min(stagger, math.ceil(height / tile_m))
        inflated = 2 * depth * tokens * after / 2**20
        print('reuse', '/'.join(key), 'S', before, after, 'MiB', inflated,
              'flag', after > before and inflated > 64, pricing(cells[key], 'col') if cells[key] else 'excluded')


def describe(name, rule, records, arms, detail):
    cells = groups(records, *KEY)
    nulls = [row['null_pct'] for row in records if row['null_pct'] is not None]
    floor = median(abs(value) for value in nulls)
    print(name, rule, 'blocks/cells/singleton arms', len(records), len(cells),
          sum(row['singles'] for row in records), 'null n/medabs/SD', len(nulls),
          round(floor, 3), round(stdev(nulls), 3))
    tests = arms[1:] + (['control'] if name != 'ab_heur' else [])
    if name == 'ab_pin':
        tests.append('col_uso1')
    for label, selected in [('both', records), *groups(records, 'tokens').items()]:
        if label != 'both' and name == 'optb_ab':
            continue
        print(label, *(pricing(selected, test) for test in tests), sep='; ')
    if 'col' in arms:
        excluded = sorted(design(name == 'ab_pin') - cells.keys())
        print('excluded cells', excluded)
        small = diagnostic = 0
        for entries in cells.values():
            means = [row['col_mean_pct'] for row in entries]
            twice_se = 2 * stdev(means) / math.sqrt(len(means)) if len(means) > 1 else 0
            small += abs(geo(means)) <= floor
            diagnostic += abs(geo(means)) <= max(floor, twice_se)
        print('COL absolute GM within floor, diagnostic, total cells:', small, diagnostic, len(cells))
    for key, entries in sorted(cells.items()):
        if name != 'optb_ab' and key not in CHECKS and not detail:
            continue
        print('/'.join(key), 'reps', ''.join(row['rep'] for row in entries),
              *(pricing(entries, test) for test in tests), sep='; ')
        if name == 'optb_ab':
            print('vs uso1 paired arithmetic mean', *(round(mean(row[f'{arm}_uso1_mean_pct'] for row in entries), 3)
                                                      for arm in ('b4', 'b8', 'b16')))
            print('control per rep', *(round(row['control_mean_pct'], 3) for row in entries))


def check_gsuc(root, build, revision):
    kernel = verify_build(build, coalesced=True)
    option_b(root, revision, kernel, coalesced=True)
    arms = list(GSUC)
    blocks = load(root, 'optb4c_ab', arms, OPT_B)
    for rule in ('strict', 'slot20'):
        data = [record for key, frame in blocks.items()
                if (record := reduce_block(key, frame, arms, rule)) is not None]
        if rule == 'slot20' and revision:
            compare(data, table(revision, RESULTS + 'uso_col_optb4c_ab_summary_gfx1201.csv'), 'P6')
        nulls = [abs(row['null_pct']) for row in data if row['null_pct'] is not None]
        print(rule, len(data), 'null pairs', len(nulls), 'median absolute', round(median(nulls), 3))
        for key, rows in groups(data, *KEY).items():
            print(key, 'reps', [row['rep'] for row in rows], 'singletons', sum(row['singles'] for row in rows))
            for arm, ref in [('b4c', 'b4'), ('b4', 'uso1'), ('b4', 'base'), ('b4c', 'base')]:
                def relative(metric):
                    return [100 * ((100 + row[f'{arm}_{metric}_pct']) /
                                   (100 + row.get(f'{ref}_{metric}_pct', 0)) - 1) for row in rows]

                averages, minima = relative('mean'), relative('min')
                spread = 2 * stdev(averages) / math.sqrt(len(averages)) if len(averages) > 1 else math.nan
                print(arm, '/', ref, 'GM mean, min, 2SE, sign matches',
                      *(round(value, 3) for value in (geo(averages), geo(minima), spread)),
                      sum(avg * low > 0 for avg, low in zip(averages, minima)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--detail', action='store_true')
    parser.add_argument('--reported', help='compare committed round 19 tables at this revision')
    parser.add_argument('--retest', type=Path, help='column build root for the two-cell identity audit')
    parser.add_argument('--gsuc', type=Path, help='column build root; check only coalesced split-4 experiment')
    args = parser.parse_args()
    if args.gsuc:
        return check_gsuc(args.root, args.gsuc, args.reported)
    print('GM % of slot means/minima/medians; cell = equal-cell GM of median repeat deltas of means;',
          'sign = repeats agreeing in mean/min sign')
    def published(name, records):
        if args.reported:
            path = RESULTS + f'uso_col_{name}_summary_gfx1201.csv'
            compare(records, table(args.reported, path), path)

    if args.retest:
        published('ab_heur_kv_retest', check_retest(args.root, args.retest))
    if args.reported:
        check_runtime(args.root, args.reported)
    for name, arms in ARMS.items():
        expected = OPT_B if name == 'optb_ab' else design(name == 'ab_pin')
        blocks = load(args.root, name, arms, expected)
        if name == 'optb_ab':
            for cutoff in (.05, .20):
                pairwise_splits(blocks, cutoff)
        for rule in ('all', 'strict', 'slot20', 'slot05'):
            records = [record for key, frame in blocks.items()
                       if (record := reduce_block(key, frame, arms, rule)) is not None]
            report = args.root / f'report_{name}.csv'
            if rule == 'slot20' and report.exists():
                compare(records, read(report), report.name)
            if rule == 'slot20':
                published(name, records)
            if rule == 'slot20' and name == 'ab_pin':
                reuse_flags(records)
            describe(name, rule, records, arms, args.detail)


if __name__ == '__main__':
    main()
