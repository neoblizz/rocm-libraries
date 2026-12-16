#!/usr/bin/env python3
"""Usage: codex_review_graphrows.py REV [--allow-diagnostics]

Recompute the historical graph/codex ledger from its literal citations. CPU only.
By default a known path mismatch in a test row is a failure, not an enable.
"""

import argparse
from collections import Counter, defaultdict
import csv
from functools import cache
import hashlib
from io import StringIO
import json
import math
import re
from statistics import mean, median, stdev
import subprocess

from codex_review_evidence import ROOT, RESULTS, geo, groups
from codex_review_queue import require


PREFIX = 'graph/codex/'
FRAMES = {
    'e2': 111, 'e3': 26, 'selection-check': 262, 'fairpair_llm': 70, 'fairpair_llm_envctl': 70,
    'graph_edit_v1': 12, 'graph_edit_v1b': 16, 'task3_validate': 20, 'graph_edit_v2_raw': 40,
    'r2': 336, 'r2-col': 46, 'q4': 42, 'policy-r1': 38, 'review-abba': 3, 'optionb-attempt': 6,
    'graph_delta_ab': 45, 'graph_delta_pin': 30, 'uso_col_ab_heur': 32, 'uso_col_ab_pin': 36,
    'uso_col_ab_heur_kv_retest': 4, 'uso_col_optb_ab': 10, 'uso_col_optb4c_ab': 6,
    'panel-96': 8, 'panel-384': 2, 'pitch-bench': 12, 'pitch-cost': 16,
    'strip-bench': 12, 'strip-cost': 12, 'p2-gfx942': 34, 'p2-gfx950': 25, 'ws': 12,
}
PINS = {
    'q128': ('10613', '739', '366143595342083825'),
    'down128': ('10613', '739', '366143595342083825'),
    'gate128': ('10475', '601', '366143595458132998'),
    'gate512': ('10658', '784', '366143595311864168'),
}


def positive(value):
    result = float(value)
    require(math.isfinite(result) and result > 0, value)
    return result


def delta(target, ref):
    return 100 * (positive(target) / positive(ref) - 1)


def unique(values):
    values = set(values)
    require(len(values) == 1, values)
    return values.pop()


def exact(row, **fields):
    for name, expected in fields.items():
        require(row[name] == str(expected), (name, row[name], expected))


def match(row, **fields):
    for name, expected in fields.items():
        got = row[name]
        ok = got == '' if expected is None else abs(float(got) - expected) <= 5.1e-9
        require(ok, (name, got, expected))


def identity(row, source, keys):
    for field, name in zip(('rows', 'cols', 'depth'), keys, strict=True):
        exact(row, **{field: unique(item[name] for item in source)})


def median_null(rows, field):
    values = [abs(float(item[field])) for item in rows if item[field]]
    return median(values) if values else None


class Snapshot:
    def __init__(self, rev):
        self.rev = subprocess.check_output(
            ['git', 'rev-parse', '--verify', '--end-of-options', rev + '^{commit}'], cwd=ROOT, text=True
        ).strip()

    @cache
    def text(self, path):
        require(re.fullmatch(r'[\w./-]+', path) and '..' not in path, path)
        return subprocess.check_output(
            ['git', 'show', f'{self.rev}:polymorphic-tensile/{path}'], cwd=ROOT, text=True
        )

    @cache
    def csv(self, path):
        reader = csv.DictReader(StringIO(self.text(path)), strict=True)
        fields = reader.fieldnames
        require(fields and all(fields) and len(set(fields)) == len(fields), path)
        data = {}
        for row in reader:
            require(None not in row and None not in row.values(), (path, reader.line_num))
            data[reader.line_num] = row
        require(data, path)
        return data

    def lines(self, citation):
        seen = set()
        for part in citation.split(';') if citation else []:
            if '#' in part:
                path, key = part.split('#')
                require((path, key) not in seen, part)
                seen.add((path, key))
                yield json.loads(self.text(path))[key]
                continue
            path, ranges = part.split(':')
            data = self.csv(path)
            for chunk in ranges.split(','):
                first, _, last = chunk.partition('-')
                require(2 <= int(first) <= int(last or first) <= max(data), part)
                for line in range(int(first), int(last or first) + 1):
                    require((path, line) not in seen, (path, line))
                    seen.add((path, line))
                    yield data[line]


def check_gate(snapshot, row, source, variant):
    name = row['cell']
    path = row['source'].split(':')[0].removesuffix('.csv') + '_gates.json'
    record = json.loads(snapshot.text(path))[name]
    digest = hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()[:20]
    require({item['gate'] for item in source} == {digest}, (name, digest))
    full, scoped, uid = PINS[name]
    exact(row, pin=full)
    arms = record['arms']
    require(set(arms) == {'on', 'null', 'off', 'panel', variant}, name)
    for label, arm in arms.items():
        exact(arm['config'], arm=label, solution=scoped, heuristic=scoped, uid=uid, gpu='gfx1201')
        packet = arm['args']
        require([packet[f'size_{pos}'] for pos in range(4)] ==
                [int(row['rows']), int(row['cols']), 1, int(row['depth'])], name)
        require(arm['symbol_sha256'] == arms['on']['symbol_sha256'], name)
        if label not in ('on', 'null'):
            require(arm['outputs'] == arms['off']['outputs'] and packet['internalArgs'] == 1, label)
            for axis in ('row', 'col'):
                require(arm['mismatches'][axis] == [0, 0], (label, axis))


def remap(snapshot, row, source, geometry):
    variant, mode = row['study'].split('-')
    name = row['cell']
    exact(row, pin=PINS[name][0])
    exact(geometry[1], solution_index=row['pin'], M=row['cols'], shape=geometry[0]['shape'])
    probe(row, geometry[0])
    exact(row, cell=unique(item['case'] for item in source))
    arm = 'off' if row['edit'] == 'clamp' else row['edit'].split('+')[-1]
    nulls, blocks = [], []
    if variant == 'panel':
        require(len(source) == 6 and {int(item['repeat']) for item in source} == set(range(1, 7)), name)
        for item in source:
            exact(item, launches=mode)
            times = defaultdict(list)
            for pos, key in enumerate(item['order'].split('/'), 1):
                times[key].append(positive(item[f'slot{pos}_us']))
            require(all(len(pair) == 2 for pair in times.values()), name)
            nulls.append(delta(*times['on']))
            blocks.append({key: mean(pair) for key, pair in times.items()})
        floor, reduce = stdev(nulls), mean
    else:
        check_gate(snapshot, row, source, variant)
        count = (10 if variant == 'pitch' else 12) if mode == 'cost' else (
            80 if name == 'q128' or (variant == 'strip' and name == 'gate128') else 30)
        repeats = groups(source, 'repeat')
        require(set(repeats) == {(str(num),) for num in range(1, count + 1)}, name)
        for items in repeats.values():
            times = defaultdict(list)
            order = []
            for item in items:
                exact(item, stage=mode)
                if item['task'] == 'host':
                    continue
                key = item['task'] if item['task'] != 'gemm' else item['arm']
                order.append(key)
                times[key].append(median(positive(item[f'us{pos}']) for pos in range(1, 8)))
            require(order == order[::-1] and all(len(pair) == 2 for pair in times.values()), name)
            block = {key: mean(pair) for key, pair in times.items()}
            if 'null' in block:
                nulls.append(delta(block['null'], block['on']))
            blocks.append(block)
        require(len(nulls) == (0 if variant == 'pitch' and mode == 'cost' else count), (variant, mode, name))
        failed = False
        if nulls:
            rank = max(index for index in range(1, count // 2 + 1)
                       if 40 * sum(math.comb(count, tail) for tail in range(index)) <= 2**count)
            ordered = sorted(nulls)
            failed = ordered[rank - 1] < -1 or ordered[-rank] > 1
        exact(row, detail='null CI fails 1pp' if failed else 'paired median',
              scope='control' if mode == 'cost' and not arm.startswith('with') else 'test')
        floor, reduce = median(map(abs, nulls)) if nulls else None, median
    packs = [median(block['pack' + side] for block in blocks) for side in 'AB'
             if arm.startswith('with') and side in arm]
    def contrast(ref):
        return reduce(delta(block[arm], block[ref]) for block in blocks) if ref in blocks[0] else None
    return contrast('on'), floor, len(blocks), contrast('off'), sum(packs) if packs else None


def probe(row, launch):
    identity(row, [launch], ['N_out', 'tokens', 'K'])
    exact(launch, arm='base', kernel_mt='MT' + row['mt'], StaggerU=row['stagger'],
          strideShift=row['shift'], StaggerUMapping=row['mapping'])
    decoded = int(launch['internalArg0'], 0)
    require((decoded & 0xffff, decoded >> 16 & 255, decoded >> 24 & 31, decoded >> 29) ==
            tuple(int(row[key]) for key in ('gsu', 'stagger', 'shift', 'mapping')), row['cell'])


def stream(row, item, geometry):
    frozen = geometry[0]
    identity(row, [frozen], 'MNK')
    exact(frozen, cell=row['cell'], solution=row['pin'], B=row['batch'], cu=row['cu'],
          gsu_eff=row['gsu'], ws_bpe=row['ws_bytes'])
    exact(row, mt='x'.join(frozen[key] for key in ('mt0', 'mt1', 'depthu')))
    exact(item, cell=row['cell'])
    if row['study'] == 'ws':
        arms = geometry[1]['arms']
        exact(row, grid=arms['Q']['grid'], edit={'QA': 'queue', 'SA': 'steal', 'SQ': 'steal_increment'}[item['pair']],
              reference='queue' if item['pair'] == 'SQ' else 'incumbent')
        require(arms['S']['grid'] == arms['Q']['grid'], row['cell'])
        value = float(item['mean_pct'])
        require(abs(value - delta(item['edit_us'], item['base_us'])) < .001, row['cell'])
        return value, float(item['floor_pct']), 6
    exact(row, grid=frozen['sk_grid'], realized_grid=item['edit_final'])
    exact(item, edit_effective='StaticGrid', blocks=6, n_inc=12, n_edit=12,
          arm={'hybrid_static': 'sk5_ws', 'sk3': 'sk3'}[row['edit']], **{key: frozen[key] for key in
          ['M', 'N', 'B', 'K', 'file', 'solution', 'sk_grid', 'gsu_eff', 'tiles', 'iters']})
    require(item['inc_kernel'] and item['edit_kernel'], row['cell'])
    require(abs(delta(item['edit_mincall_us'], item['inc_mincall_us']) -
                100 * float(item['meas_delta_mincall'])) < .05, row['cell'])
    valid = item['inc_valid'] == item['edit_valid'] == 'pass' and item['edit_launched_ok'] == '1'
    if not valid:
        require(row['scope'] == 'invalid', row['cell'])
    value = 100 * float(item['meas_delta_mean'])
    require(abs(value - delta(item['edit_mean_us'], item['inc_mean_us'])) < .05, row['cell'])
    return value, 100 * float(item['floor_used']), int(item['blocks'])


def cv_pair(row, source, entire):
    study, cell, edit = (row[key] for key in ('study', 'cell', 'edit'))
    if study == 'optionb-attempt':
        name, pin = 'shape', 'solution_index'
        base, change = 'base', 'su0' if edit == 'clamp' else 'gsuB'
        identity(row, source, ('N_out', 'tokens', 'K'))
    else:
        name, pin = 'group', 'solution_index_used'
        identity(row, source, 'MNK')
        if study.startswith('fairpair'):
            base, change = 'base', 'su0env' if study.endswith('envctl') else 'su0lib'
        elif study.startswith('graph_edit_v1'):
            base, change = 'stagger', 'su0'
        else:
            base, change = 'shipped', 'su0_incumbent' if edit == 'clamp' else edit
        exact(row, reference=base)
    frames = [[item for item in entire if item[name] == cell and item['arm'] == arm] for arm in (base, change)]
    retained = [[item for item in frame if 0 <= float(item['cv']) <= .2] for frame in frames]
    if not all(retained):
        exact(row, scope='filtered')
        retained = frames
    require(Counter(map(id, source)) == Counter(id(item) for frame in retained for item in frame), cell)
    before, after = [unique(item[pin] for item in frame) for frame in frames]
    if study == 'optionb-attempt' or edit != 'clamp':
        exact(row, pin=before + '>' + after)
        if before == after and study != 'optionb-attempt':
            require(row['mt'] == row['alternative_mt'], cell)
            require(unique(item['env'] for item in frames[1]) == 'TENSILE_DISABLE_STAGGERU=1', cell)
            require(len({item['solution_name'] for frame in frames for item in frame}) == 1, cell)
    else:
        require(before == after == row['pin'], cell)
    times = [median(positive(item['mean_us']) for item in frame) for frame in retained]
    return delta(times[1], times[0]), min(map(len, retained))


def reduce_row(snapshot, row, legacy, paired=None):
    study, cell, edit = (row[key] for key in ('study', 'cell', 'edit'))
    source = list(snapshot.lines(row['source']))
    citation = row['geometry']
    if re.fullmatch(r'(\d+)>\1', row['pin']) and ';' in citation:
        citation = unique(citation.split(';'))
    geometry = list(snapshot.lines(citation))
    path, _ = row['source'].split(':')
    entire = snapshot.csv(path).values()
    count, floor, recovery, packing = len(source), None, None, None
    item = source[0]
    if study.startswith(('panel-', 'pitch-', 'strip-')):
        value, floor, count, recovery, packing = remap(snapshot, row, source, geometry)
    elif study.startswith('p2-') or study == 'ws':
        require(len(source) == 1, cell)
        value, floor, count = stream(row, item, geometry)
    elif study in ('r2', 'r2-col'):
        require(count == 1 and len(geometry) == 1, cell)
        for entry in [item, *geometry]:
            identity(row, [entry], ['N_out', 'tokens', 'K'])
            exact(entry, stratum=row['dtype'], pin=row['pin'], map_OFF=row['mapping'], heur_same=1)
            exact(row, cell=':'.join(entry[name] for name in ('stratum', 'shape', 'tokens')))
        exact(geometry[0], mt=row['mt'], gsu=row['gsu'], su_OFF=row['stagger'], shift_OFF=row['shift'],
              args_only_stagger_differs=1, su_ON=0)
        value = float(item['delta_on' if edit == 'clamp' else 'delta_pol'])
        floor = float(item['floor'])
        if edit != 'clamp' and item['pol'] == '1':
            recovery = float(item['pol_vs_match'])
    elif study in ('e2', 'selection-check'):
        require(count == 1, cell)
        identity(row, source, 'MNK')
        exact(item, group=cell, transpose=row['layout'])
        if study == 'e2':
            value, count = float(item['delta_pct']), min(int(item[key]) for key in ('n_base', 'n_su0'))
            for entry in geometry:
                identity(row, [entry], 'MNK')
                exact(entry, MT=row['mt'], batch=row['batch'], dtype=row['dtype'])
        else:
            exact(item, same_solution=1, sol_base=row['pin'], sol_su0lib=row['pin'])
            value = delta(item['su0lib_us'], item['base_us'])
    elif study == 'e3':
        identity(row, source, 'MNK')
        label, arm = cell.rsplit(':', 1)
        for entry in source:
            exact(entry, group=label, solution_index_used=row['pin'])
        pair = {entry['arm']: entry for entry in source}
        require(len(pair) == len(source) == 2, cell)
        value = delta(pair['su0' if edit == 'clamp' else arm]['median_mean_us'],
                      pair[row['reference']]['median_mean_us'])
        floor, count = legacy, min(int(entry['n']) for entry in source)
    elif study.startswith(('fairpair_', 'graph_edit_')) or study in ('optionb-attempt', 'task3_validate'):
        value, count = cv_pair(row, source, entire)
        floor = None if study == 'optionb-attempt' else legacy
    elif study == 'review-abba':
        identity(row, source, 'MNK')
        probe(row, geometry[0])
        exact(row, pin=unique(entry['index'] for entry in source))
        require(unique(entry['uid'] for entry in source), cell)
        ratios, nulls = [], []
        for block in groups(source, 'rep').values():
            require([entry['slot'] for entry in block] == 'base map0 map0 base nA nB'.split(), cell)
            times = {key: median(positive(entry['mean_us']) for entry in slot)
                     for (key,), slot in groups(block, 'slot').items()}
            ratios.append(delta(times['map0'], times['base']))
            nulls.append(abs(delta(times['nB'], times['nA'])))
        value, floor, count = geo(ratios), median(nulls), len(ratios)
    else:
        keys = ['shape', 'tokens'] + (['types'] if study == 'policy-r1' else [])
        eligible = [entry for entry in entire if ':'.join(entry[key] for key in keys) == cell
                    and (not study.startswith('uso_col_optb') or entry['strict'] == '1')]
        require(eligible == source and len(groups(source, 'rep')) == count, cell)
        if study in ('policy-r1', 'q4'):
            field = 'delta_pct' if study == 'q4' else 'delta_on' if edit == 'clamp' else 'delta_pol'
            noise = 'noise' if study == 'policy-r1' else 'noise_pct'
        else:
            launch, = geometry
            probe(row, launch)
            exact(launch, shape=item['shape'], tokens=item['tokens'])
            for entry in source:
                exact(row, pin=entry.get('solution_index', launch['solution_index']))
            clamp = 'su0' if study.startswith('graph') else 'uso1'
            field = {'clamp': clamp, 'column': 'col'}.get(edit, edit) + '_mean_pct'
            noise = 'noise_pct' if study.startswith('graph') else 'null_pct'
            recovery = geo([delta(100 + float(entry[field]), 100 + float(entry[clamp + '_mean_pct']))
                            for entry in source])
        value, floor = geo([float(entry[field]) for entry in source]), median_null(source, noise)
    require(count > 0 and value > -100 and math.isfinite(value), cell)
    exact(row, count=count)
    match(row, delta_pct=value, noise_pct=floor, vs_clamp_pct=recovery, pack_us=packing)
    if paired is not None:
        paired['/'.join((study, cell, edit))] = recovery
    return value


def audit(snapshot, paired=None):
    legacy = max(abs(float(entry['delta_pct_vs_noise_a'])) for entry in
                 snapshot.csv(RESULTS + 'noise_floor_gfx1201.csv').values())
    rows = snapshot.csv(PREFIX + 'measurements.csv')
    require(Counter(row['study'] for row in rows.values()) == FRAMES, 'study coverage changed')
    values = {}
    for line, row in rows.items():
        key = '/'.join(row[name] for name in ('study', 'cell', 'edit'))
        require(key not in values, key)
        try:
            values[key] = reduce_row(snapshot, row, legacy, paired)
        except Exception as error:
            raise ValueError(f'measurements.csv:{line} {key}: {error}') from error
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    parser.add_argument('--allow-diagnostics', action='store_true', help='report known mismatched tests without enabling')
    args = parser.parse_args()
    snapshot = Snapshot(args.rev)
    values = audit(snapshot)
    rows = snapshot.csv(PREFIX + 'measurements.csv')
    print(f'{snapshot.rev[:11]}: {len(values)} citations and reductions, {len(FRAMES)} studies;',
          dict(Counter(row['scope'] for row in rows.values())))
    mismatches = []
    for line, row in rows.items():
        if re.fullmatch(r'(\d+)>\1', row['pin']) and row['case'] == 'selection':
            print(f"line {line}: {row['study']}:{row['cell']} same pin {row['pin']} {row['scope']}")
            if row['detail'] == 'other solution':
                mismatches.append(line)
        if row['realized_grid'] and row['realized_grid'] != row['grid']:
            print(f"line {line}: {row['study']}:{row['cell']} grid {row['grid']} -> {row['realized_grid']} {row['scope']}")
            if row['scope'] == 'test':
                mismatches.append(line)
    if mismatches and not args.allow_diagnostics:
        raise SystemExit(f'nonmatching test paths: {mismatches}')


if __name__ == '__main__':
    main()
