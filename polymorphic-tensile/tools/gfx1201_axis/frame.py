"""Usage: from polymorphic-tensile, PYTHONPATH=tools python3 -B -m gfx1201_axis.frame [--write]. CPU only."""

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
import zlib

import msgpack

from detaxis.axis import AXES
from detaxis.packet import controls
from graph_core import ceil_div, correctness, effective_su, stride_shift, tiles_along
from graph_origami.evidence import ROOT, encode, require, sha
from graph_origami.fresh import equality
from graph_origami.panel import DEFAULT_RELEASE, LOGIC, TOKENS, local_kernel


SESSION = 'codex-gfx1201-axis'
DATA = Path.home() / 'pt-data' / SESSION
BUILD = DEFAULT_RELEASE.parents[2]
OUT = ROOT / 'orchestration/libsample/gfx1201'
SAMPLE = OUT / 'predictions.jsonl'
INVENTORY = OUT / 'inventory.json'
EXPOSURE = ROOT / 'graph/steer7/exposure-ledger.json'
SOURCE = LOGIC / 'gfx1201/GridBased'
TYPES = {'HHS': 'HH_HH', 'HSS': 'HH_SH', 'BBS': 'BB_BB', 'BSS': 'BB_SB'}
MAX_BYTES = 80 << 20
PER_STRATUM = 2
SEED = 1217


def line(record):
    return json.dumps(record, sort_keys=True, allow_nan=False, separators=(',', ':')) + '\n'


def size_class(rows, cols, depth):
    extent = max(rows, cols)
    outer = 'small' if extent <= 512 else ('medium' if extent <= 4096 else 'large')
    inner = 'shortK' if depth <= 512 else ('midK' if depth <= 4096 else 'longK')
    return outer + '/' + inner


def forecast(case):
    rows, cols, depth = case['M'], case['N'], case['K']
    tile_m, tile_n, step = case['mt']
    stagger, shift, mapping, prefetch = (case[key] for key in ('su', 'shift', 'sum', 'pgr'))
    require(mapping in (0, 1) and stagger == 32 and 0 <= shift <= 7 and prefetch in (1, 2),
            'unrecognized static stagger')
    tiles = (ceil_div(rows, tile_m), ceil_div(cols, tile_n))
    effective = effective_su(stagger, shift, depth, step, 1, prefetch)
    starts = min(max(effective, 1), tiles_along(mapping, *tiles, 1))
    cell = dict(arch='gfx1201', M=rows, N=cols, K=depth, batch=1, GSU=1, MT0=tile_m, MT1=tile_n,
                DU=step, dtype=case['dtype'], dtypeB=case['dtype'], bpe_d=4 if case['dest'] == 'f32' else 2,
                transA=case['layout'][0], transB=case['layout'][1], PGR=prefetch)
    result = {}
    for tag, values in [('axis_su_on', (stagger, shift, mapping)), ('uso1', (0, 0, 0))]:
        clauses = correctness(dict(cell, SU=values[0], shift=values[1], mapping=values[2]))
        require(clauses['ACCUMULATION'] == 'single', 'unresolved reduction')
        result[tag] = [axis for axis, key in zip(AXES, ('ROW_UNIFORM', 'COL_UNIFORM')) if clauses[key]]
    require(result['axis_su_on'] == (list(AXES) if starts == 1 else [AXES[1 - mapping]])
            and result['uso1'] == list(AXES), 'graph and driver disagree')
    return dict(grid=math.prod(tiles), effective=effective, starts=starts, prediction=result)


def read_table(path):
    family = re.fullmatch(r'gfx1201_Cijk_(A[il]{2}k_B[jl]{2}k)_(HHS|HSS|BBS|BSS)_.+\.yaml', path.name)
    layout, dtype = family.groups()
    raw = path.read_bytes()
    problem, states, exact = equality(raw)
    release, = DEFAULT_RELEASE.glob(f'TensileLibrary_{TYPES[dtype]}_HA_Bias_S*UA*_{layout}_*gfx1201.dat.zlib')
    packed = release.read_bytes()
    device = msgpack.unpackb(zlib.decompress(packed), strict_map_key=False)
    row, = device['library']['rows']
    require(row['predicate']['type'] == 'GridBasedMatching', 'not a grid table')
    records = {item['index']: item for item in device['solutions']}
    require(len(states) == len(records) == len(device['solutions']), 'solution count')
    keys = Counter((tuple(shape), result[0]) for shape, result in exact)
    released = Counter((tuple(item['key']), records[item['index']]['libraryLogicIndex'])
                       for item in row['library']['table'])
    require(keys == released and len({shape for shape, _ in keys}) == len(exact), 'ExactLogic drift')
    metadata = dict(yaml_sha256=sha(raw), release=release.name, release_sha256=sha(packed),
                    solutions=len(records), keys=len(exact))
    return problem, states, records, row['library']['table'], metadata


def describe(path, problem, state, item, exposed):
    kernel = local_kernel(item)
    size = item['sizeMapping']
    control = item['internalArgsSupport']
    dtype, dest = TOKENS[problem['DataType']], TOKENS[problem['DestDataType']]
    layout = ''.join('T' if problem['Transpose' + side] else 'N' for side in ('A', 'B'))
    require(kernel['uid'] == state['SolutionUID'] and layout == kernel['transA'] + kernel['transB']
            and kernel['swizzleA'] == kernel['swizzleB'] == 0
            and all(kernel['types'][side] == {'f16': 'Half', 'bf16': 'BFloat16', 'f32': 'Float'}[kind]
                    for side, kind in zip('abcd', (dtype, dtype, dest, dest))), 'typed kernel mismatch')
    require(size['macroTile'] == [state['MacroTile0'], state['MacroTile1'], 1]
            and size['depthU'] == state['DepthU'] and size['staggerU'] == state['StaggerU']
            and size['staggerUMapping'] == state['StaggerUMapping']
            and size['staggerStrideShift'] == stride_shift(state['StaggerUStride'], state['DepthU'], 2)
            and size['PrefetchGlobalRead'] == state['PrefetchGlobalRead']
            and size['globalSplitU'] == state['GlobalSplitU'] == size['LocalSplitU'] == 1
            and control['version'] == 3 and control['staggerU'] and control['useUniversalArgs'],
            'static single-split release mismatch')
    off, strict, _ = controls(size)
    seen = [tier for tier, keys in exposed.items() if str(item['solutionUid']) in keys['uid']
            or kernel['symbol_sha256'] in keys['symbol']]
    return dict(file=path.name, logic_index=state['SolutionIndex'], solution_index=kernel['index'],
                uid=kernel['uid'], symbol=kernel['symbol_sha256'], layout=layout, dtype=dtype, dest=dest,
                mt=[*size['macroTile'][:2], size['depthU']], threads=math.prod(size['workGroup']),
                su=size['staggerU'], shift=size['staggerStrideShift'], sum=size['staggerUMapping'],
                pgr=size['PrefetchGlobalRead'], words=[off, strict], prior_uid_or_symbol=sorted(seen))


def stratum(case):
    return (case['dtype'], case['dest'], case['layout'], case['size_class'], tuple(case['mt']))


def frame():
    exposed = json.loads(EXPOSURE.read_bytes())['keys']
    counts, tables = Counter(), {}
    groups = defaultdict(dict)
    for path in sorted(SOURCE.glob('*.yaml')):
        if not re.search(r'_(HHS|HSS|BBS|BSS)_', path.name):
            continue
        problem, states, records, keys, tables[path.name] = read_table(path)
        descriptions = {}
        for key in keys:
            rows, cols, batch, depth = key['key']
            item = records[key['index']]
            if batch != 1 or min(rows, cols) < 2:
                counts['batch_or_degenerate'] += 1
                continue
            if item['sizeMapping']['globalSplitU'] != 1:
                counts['auto_or_split'] += 1
                continue
            output_bytes = 4 if problem['DestDataType'] == 0 else 2
            cost = (rows + cols) * depth * 2 + rows * cols * output_bytes
            if cost > MAX_BYTES:
                counts['over_budget'] += 1
                continue
            precision = {0: 24, 4: 11, 7: 8}[problem['DestDataType']]
            if depth % (1 << max(0, depth.bit_length() - precision)):
                counts['inexact_unit_reference'] += 1
                continue
            index = item['index']
            if index not in descriptions:
                state = states[item['libraryLogicIndex']]
                descriptions[index] = describe(path, problem, state, item, exposed)
            case = dict(descriptions[index], M=rows, N=cols, K=depth, size_class=size_class(rows, cols, depth))
            group = groups[stratum(case)]
            rank = sha(f'{SEED}:{index}:{rows}:{cols}:{depth}'.encode())
            if index not in group or rank < group[index][0]:
                group[index] = rank, case
            counts['eligible'] += 1
    require(len(tables) == 12 and sum(counts.values()) == sum(info['keys'] for info in tables.values()),
            'missing table or unmapped rows')
    sampled, uids, symbols = [], set(), set()
    ordered = sorted(groups, key=lambda group: (len(groups[group]), group))
    for _ in range(PER_STRATUM):
        wave = []
        for group in ordered:
            for rank, case in sorted(groups[group].values()):
                if case['uid'] in uids or case['symbol'] in symbols:
                    continue
                wave.append((rank, dict(case, **forecast(case))))
                uids.add(case['uid'])
                symbols.add(case['symbol'])
                break
        sampled.extend(case for rank, case in sorted(wave))
    for position, case in enumerate(sampled):
        case['id'] = f'g{position:04d}'
    require({(case['dtype'], case['layout']) for case in sampled}
            == {(dtype, layout) for dtype in ('f16', 'bf16') for layout in ('NN', 'NT', 'TN', 'TT')},
            'incomplete dtype/layout coverage')
    inventory = dict(files=tables, seed=SEED, per_stratum=PER_STRATUM, max_abc_bytes=MAX_BYTES,
                     counts=counts, eligible_ids=len(set().union(*groups.values())), strata=len(groups),
                     sampled_strata=len(set(map(stratum, sampled))), sampled=len(sampled),
                     prior_uid_or_symbol=sum(bool(case['prior_uid_or_symbol']) for case in sampled),
                     exposure_sha256=sha(EXPOSURE.read_bytes()))
    return inventory, sampled


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    metadata, sample = frame()
    for target, raw in [(INVENTORY, encode(metadata)), (SAMPLE, ''.join(map(line, sample)).encode())]:
        if args.write:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as output:
                output.write(raw)
        require(target.read_bytes() == raw, 'frame differs: ' + target.name)
    print({key: value for key, value in metadata.items() if key != 'files'})
    print(Counter((case['dtype'], case['layout'], case['dest']) for case in sample))
    print(Counter(tuple(case['prediction']['axis_su_on']) for case in sample))
