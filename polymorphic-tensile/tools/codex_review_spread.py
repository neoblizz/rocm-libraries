#!/usr/bin/env python3
"""Usage: codex_review_spread.py ~/pt-data/graph-delta (offline pitch and logical-vs-physical audit)."""

import argparse
import csv
from math import gcd, isclose
from pathlib import Path
import re
from statistics import median

from codex_review_column import SHAPES_COL
from codex_review_evidence import RESULTS, geo, groups, table
from codex_review_queue import BASE, require


def observed(root):
    with (root / 'graph_delta_ab.csv').open(newline='') as stream:
        rows = list(csv.DictReader(stream, strict=True))
    blocks = groups(rows, 'shape', 'tokens', 'rep')
    expected = {(name, tokens, str(rep)) for name in SHAPES_COL for tokens in ('128', '512')
                for rep in range(1, 5)}
    require(set(blocks) == expected, 'grid')
    text = (root / 'graph_delta_ab.raw.log').read_text()
    require('Solution UID:' not in text and 'Solution index:' not in text, 'unexpected identity evidence')
    prefix, *sections = re.split(r'(?m)(?=^cell )', text)
    require(not prefix and len(sections) == 64, 'log blocks')
    retained = {}
    order = 'base su0 map0 map1 map1 map0 su0 base nA nB'.split()
    for (name, tokens, rep), block in blocks.items():
        raw = sections.pop(0)
        require(raw.startswith(f'cell {name} tokens={tokens} rep={rep}\n'), 'block identity')
        pairs = re.findall(r'^\[0\]:(.*)\n    (.*)$', raw, re.M)
        require(len(pairs) == raw.count('hipblaslt-Gflops') == len(order), 'result count')
        require([row['slot'] for row in block] == order, 'slot order')
        height, depth = SHAPES_COL[name]
        for row, (header, data) in zip(block, pairs, strict=True):
            fields = header.split(',')
            require(len(set(fields)) == len(fields), 'duplicate header')
            record = dict(zip(fields, data.split(','), strict=True))
            problem = dict(transA='T', transB='N', m=str(height), n=tokens, k=str(depth),
                           a_type='f16_r', b_type='f16_r', lda=str(depth), ldb=str(depth),
                           batch_count='1', use_gpu_timer='0')
            require(problem.items() <= record.items(), 'raw layout')
            require(row['K'] == str(depth) and row['dtype'] == 'f16_r' and row['N_out'] == str(height), 'layout')
            require(all(record[key] == row[key] for key in ('mean_us', 'min_us', 'cv', 'status')), 'log vs CSV')
            require(row['arm'] == ('base' if row['slot'] in ('nA', 'nB') else row['slot']), 'arm order')
            require(0 < float(row['min_us']) <= float(row['mean_us']) < float('inf')
                    and 0 <= float(row['cv']) < float('inf'), 'time')
        if all(row['status'] == 'converged' and float(row['cv']) <= .20 for row in block):
            retained[name, tokens, rep] = block
    summary = table(BASE, RESULTS + 'graph_delta_ab_summary_gfx1201.csv')
    require(len(retained) == len(summary) == 36 and set(retained) == set(groups(summary, 'shape', 'tokens', 'rep')),
            'retained keys')
    for row in summary:
        slots = groups(retained[row['shape'], row['tokens'], row['rep']], 'slot')
        for metric in ('mean', 'min'):
            times = {slot[0]: median(float(item[f'{metric}_us']) for item in values) for slot, values in slots.items()}
            for arm in ('su0', 'map0', 'map1'):
                delta = 100 * (times[arm] / times['base'] - 1)
                require(isclose(delta, float(row[f'{arm}_{metric}_pct']), abs_tol=.0051), 'published delta')
    return retained


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    retained = observed(parser.parse_args().root)
    for name, (_, depth) in sorted(SHAPES_COL.items()):
        pitch = 2 * depth
        count = sum(key[0] == name for key in retained)
        print(name, f'pitch={pitch} power2={pitch.bit_count() == 1} mod4096={pitch % 4096}',
              f'row-classes={4096 // gcd(4096, pitch)} retained={count}')
    for metric in ('mean_us', 'min_us'):
        ratios = []
        for block in retained.values():
            def timing(arm):
                return median(float(row[metric]) for row in block if row['slot'] == arm)
            ratios.append(100 * (timing('map1') / timing('su0') - 1))
        print('map1/su0', metric, f'GM={geo(ratios):+.3f}% range={min(ratios):+.3f}..{max(ratios):+.3f}%')
    args = table(BASE, RESULTS + 'graph_delta_args_gfx1201.csv')
    base, = [row for row in args if (row['shape'], row['tokens'], row['arm']) == ('llama3-8b-q', '128', 'base')]
    require(base['internalArg0'] == '0x01200001' and '_MT64x64x64_' in base['kernel'] and
            [base[field] for field in ('StaggerU', 'strideShift', 'StaggerUMapping')] == ['32', '1', '0'], 'pin')
    offsets = {((driver & 31) << 1) * 64 * 2 for driver in range(64)}
    print('q128 logical offsets', len(offsets), 'hypothetical 256-byte channel counts',
          [len({(offset % period) // 256 for offset in offsets}) for period in (2048, 4096)])


if __name__ == '__main__':
    main()
