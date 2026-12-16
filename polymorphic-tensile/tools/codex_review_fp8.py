#!/usr/bin/env python3
"""Usage: codex_review_fp8.py [--raw ~/pt-data/uso-fp8-r2/raw] [--probes DIR]

Recount the round-2 boundary experiment and frozen forecasts. Optionally
check each original log and the raw OFF/ON launches in the timing directory.
"""

import argparse
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import random
import re

from codex_review_evidence import geo, groups, table


REV = '607cc92172929fe05a43038d2ce6e8f6b5c64d1f'
FORECAST = 'd8c269810d75ab63da7dd2650836e413a8046391'
SHAPES = {'llama3-8b-q': (4096, 4096), 'llama3-8b-kv': (1024, 4096),
          'llama3-8b-gateup': (14336, 4096), 'llama3-8b-down': (4096, 14336),
          'llama3-70b-q': (8192, 8192), 'qwen2.5-7b-gateup': (18944, 3584),
          'qwen2.5-7b-down': (3584, 18944)}
BANDS = {16: 14.8, 64: 14.2, 128: 14.2, 512: 8.5, 2048: 0., 8192: 0.6}
DTYPES = ('f16/f16->f16', 'f8/f8->f32', 'f8/bf8->f32', 'bf8/bf8->f32')


def require(condition, context):
    if not condition:
        raise ValueError(context)


def read_run(root, key, mode):
    left, right, output, axis, extent = key
    path = root / f'rule_{axis}_{left}_{right}_{output}_E{extent}_uso{mode}.txt'
    lines = path.read_text().splitlines()
    require(lines and lines[-1].startswith('SUMMARY '), path.name)
    summary = dict(field.split('=', 1) for field in lines[-1].split()[1:])
    rows, cols = (extent, 4096) if axis == 'row' else (4096, extent)
    requested = dict(mode=axis, dtype=f'{left}/{right}/{output}', layout='TN', uso=mode,
                     fill='wide', M=rows, N=cols, K=4096)
    require(all(summary[field] == str(value) for field, value in requested.items()), path.name)
    kernels, refused, broken, possible, widths = {}, {}, set(), set(), []
    for number, line in enumerate(lines[:-1], 1):
        where = f'{path.name}:{number}'
        kind, index, *data = line.split()
        index = int(index)
        require(index not in kernels and index not in refused, where)
        if kind == 'ALGO_REFUSED':
            refused[index], = data
            continue
        require(kind == 'ALGO' and data[1:3] == ['of', str(extent)], where)
        result = dict(token.split('=', 1) for token in data[3:])
        distinct, first = int(data[0]), int(result['first_diff'])
        require(1 <= distinct <= extent and (first == -1 if distinct == 1 else 0 < first < extent), where)
        require(re.fullmatch('[0-9a-f]{16}', result['hash']), where)
        kernels[index] = result['name']
        tile = re.search(r'_MT(\d+)x(\d+)x\d+_', kernels[index])
        require(tile, where)
        width = int(tile[1 if axis == 'row' else 2])
        widths.append(width)
        if extent > width:
            possible.add(index)
        if distinct > 1:
            broken.add(index)
            require(first % width == 0, where)
    observed = (len(kernels), len(kernels) - len(broken), len(broken), len(refused))
    require(observed == tuple(int(summary[field]) for field in
                              ('ran', 'uniform', 'nonuniform', 'refused')), path.name)
    require(widths, path.name)
    return kernels, refused, broken, possible, min(widths)


def boundaries(raw):
    rows = table(REV, 'data/uso_r2_rule_gfx1201.csv')
    expected = {(left, right, output, axis, extent)
                for left, right, output, axis in product(('f8', 'bf8'), ('f8', 'bf8'),
                                                        ('f32', 'bf16'), ('col', 'row'))
                for extent in ((16, 17, 32, 33) if output == 'f32' else (17, 33))}
    totals, ids, statuses = defaultdict(Counter), defaultdict(set), Counter()
    for row in rows:
        output, axis, extent = row['d'], row['axis'], int(row['extent'])
        key = row['a'], row['b'], output, axis, extent
        expected.remove(key)
        admitted, refused, width, possible, breaks, misses, false_pos, violations = (
            int(row[field]) for field in ('admitted', 'refused', 'mt_min_axis', 'pred_possible',
                                          'broke_off', 'misses', 'false_pos', 'policy_violations'))
        broken_ids = {int(index) for index in row['broke_ids'].split()}
        off = extent <= width
        require(len(broken_ids) == breaks and possible - false_pos == breaks - misses, key)
        require((row['policy'] == 'OFF') == off and violations == (breaks if off else 0), key)
        paired = output == 'f32'
        if paired:
            require(row['admit_refuse_sets_identical'] == '1' and int(row['on_admitted']) == admitted, key)
        else:
            require(not any(row[field] for field in ('on_admitted', 'on_nonuniform', 'admit_refuse_sets_identical')), key)
        if raw:
            algo, reject, bad, potential, minimum = read_run(raw, key, 0)
            require((len(algo), len(reject), bad, len(potential), minimum, len(bad - potential)) ==
                    (admitted, refused, broken_ids, possible, width, misses), key)
            ids[output].update(algo)
            statuses.update(reject.values())
            if paired:
                on, denied, failed, _, _ = read_run(raw, key, 1)
                require((on, denied, len(failed)) == (algo, reject, int(row['on_nonuniform'])), key)
        totals[output, axis].update(cells=1, pairs=paired, admitted=admitted, refused=refused,
                                    possible=possible, breaks=breaks, misses=misses, false_pos=false_pos,
                                    negative=admitted - possible, off_cells=off, off_admitted=off * admitted,
                                    violations=violations, no_break_on=not off and not breaks,
                                    failed_on=int(row['on_nonuniform'] or 0))
    require(not expected, expected)
    for label, counts in sorted(totals.items()):
        print(*label, dict(counts))
    if raw:
        print('distinct indices', {key: len(value) for key, value in ids.items()}, 'off refusals', dict(statuses))


def filename(row, prefix):
    dtype = row['stratum'].replace('/', '_').replace('->', '_')
    return f"{prefix}_{dtype}_{row['shape']}_t{row['tokens']}.txt"


def read_probe(root, row, column=False):
    path = root / filename(row, 'probe')
    text = path.read_text()
    pin, = re.findall(r'^PIN idx=(\d+) ws=\d+ name=(\S+)', text, re.M)
    require(pin[0] == row['pin'] and f"_MT{row['mt']}_" in pin[1], path.name)
    require(f'HEUR off={pin[0]} on={pin[0]} same=1' in text, path.name)
    require('SUPPORTED off=0 on=0 pol=0 nul=0' in text, path.name)
    arms = ['OFF', 'ON']
    if column:
        arms.append('COL')
        require(f'HEUR2 uso=2 idx={pin[0]} same_as_off=1' in text, path.name)
    passed = re.findall(r'^VALID uso=(\d).*?pass=(\d)', text, re.M)
    require(passed == [(str(mode), '1') for mode in range(len(arms))], path.name)
    require(text.count('DONE\n') == 1 and text.endswith('DONE\n'), path.name)
    probes = re.split(r'^PROBE_(\w+)\n', text[:-5], flags=re.M)[1:]
    require(probes[::2] == arms, path.name)
    config = []
    for arm, block in zip(arms, probes[1::2]):
        kernel, = re.findall(r'^Kernel (\S+)', block, re.M)
        require(kernel == pin[1], path.name)
        word, = re.findall(r'internalArgs: (.*?) \((\d+)\)', block)
        packed = int.from_bytes(bytes.fromhex(word[0]), 'little')
        require(packed == int(word[1]) and packed & 65535 == 1, path.name)
        triple = packed >> 29, (packed >> 16) & 255, (packed >> 24) & 31
        require(triple == (int(row['map_OFF']) if arm == 'OFF' else 0,
                           int(row['su_OFF']) if arm != 'ON' else 0,
                           int(row['shift_OFF']) if arm != 'ON' else 0), path.name)
        config.append([line for line in block.splitlines() if 'internalArgs:' not in line
                       and not line.startswith(('StaggerUMapping:', 'Warning: Resource leak detected'))])
    require(all(block == config[0] for block in config), path.name)
    return pin[1]


def policy_gap(rows):
    return (geo(float(row['pred_uso_pct']) for row in rows)
            - geo(float(row['pred_pol_pct']) for row in rows))


def forecasts(probes):
    rows = table(FORECAST, 'data/uso_r2_predictions_gfx1201.csv')
    expected = set(product(DTYPES, SHAPES, BANDS))
    changes = Counter()
    for row in rows:
        tokens = int(row['tokens'])
        key = row['stratum'], row['shape'], tokens
        expected.remove(key)
        height, depth = SHAPES[row['shape']]
        require((height, depth) == (int(row['N_out']), int(row['K'])), key)
        require(row['pin'] == row['heur_off'] == row['heur_on'], key)
        require(row['gsu'] == row['args_only_stagger_differs'] == '1', key)
        require(row['map_ON'] == row['su_ON'] == '0', key)
        tile_m, tile_n, unroll = map(int, row['mt'].split('x'))
        tiles = (len(range(0, height, tile_m)), len(range(0, tokens, tile_n)))
        driver, stagger, shift = (int(row[field]) for field in ('map_OFF', 'su_OFF', 'shift_OFF'))
        levels = [level for level in (1, 2, 4, 8, 16, 32, 64)
                  if level <= stagger and (level << shift) * unroll <= depth]
        effective = max(levels, default=0)
        mask = max(0, effective - 1)
        starts = [len({(index & mask) << shift for index in range(count)}) for count in tiles]
        before, after = starts[driver], starts[0]
        require([int(row[field]) for field in ('tiles_m', 'tiles_n', 'su_eff', 's_now', 's_map0')]
                == [*tiles, effective, before, after], key)
        cost = BANDS[tokens] if before > 1 else 0.0
        change = round(cost * max(0, before - after) / max(1, before - 1), 2)
        require([float(row[field]) for field in ('pol', 'pred_uso_pct', 'pred_pol_pct', 'pred_colmode_pct')]
                == [int(tokens > 16), cost, cost if tokens > 16 else 0., change], key)
        changes[driver, before == 1, (after > before) - (after < before)] += 1
        if probes:
            read_probe(probes, row)
    require(not expected, expected)
    print('mapping, inert, sign(map0-starts minus default)', dict(changes),
          'indices', len({row['pin'] for row in rows}))
    for (label,), sample in {**groups(rows, 'stratum'), ('ALL',): rows}.items():
        rng = random.Random(20261216)
        gaps = sorted(policy_gap(rng.choices(sample, k=len(sample))) for _ in range(4000))
        print(label, 'ON, gap, zero-noise cell resampling 95%:',
              *(f'{value:.3f}' for value in (geo(float(row['pred_uso_pct']) for row in sample),
                                             policy_gap(sample), gaps[100], gaps[3899])))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path)
    parser.add_argument('--probes', type=Path)
    options = parser.parse_args()
    boundaries(options.raw)
    forecasts(options.probes)
