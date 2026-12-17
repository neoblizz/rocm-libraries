#!/usr/bin/env python3
"""Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m split8.screen [--write]. CPU only."""

import argparse
from collections import Counter, defaultdict
import math
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import yaml

from codex_review_library import read
from detaxis.packet import FIELDS, uid_number
from detaxis.registry import HOST, LEDGER, LIBRARIES, expand, library
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique, verified
from graph_origami.panel import LOGIC, local_kernel, uid_string
from splitx.protocol import allocation
from usotail.registry import object_table


BASE = '4f37c8e01cc1694d9dc5b7d7bd80d70e695ae16d'
DATA = Path.home() / 'pt-data/codex-split8'
OUT = ROOT / 'graph/split8'
FAMILY = LOGIC / 'aquavanjaram/gfx942'
WAVE = 'orchestration/ledger/libsample_mi300x_wave1.jsonl'
PRIOR = ('graph/underfill/plan.json', 'graph/detaxis/axis.json', 'graph/detaxis/column.json')
LEDGER7 = 'graph/steer7/exposure-ledger.json'
ROOTS = {'Equality': library('Equality'), 'GridBased': library('GridBased'),
         'GridBF': DATA / 'GridBF/Tensile/library/gfx942'}
MIB = 1 << 20


def problem(rows, cols, depth):
    return f'gfx942|{rows}|{cols}|{depth}|1'


def exact_keys(raw, records, table):
    head, tail = raw.split(b'\nExactLogic:\n', 1)
    document = yaml.load(head, Loader=yaml.CSafeLoader)
    states = unique((entry['SolutionIndex'], document['DefaultSolution'] | entry)
                    for entry in document['Solutions'])
    picks = unique((tuple(entry['key']), entry['index']) for entry in table)
    seen = set()
    for dims, index in re.findall(rb'^- - \[([0-9, ]+)\]\n  - \[(\d+),', tail, re.M):
        key = tuple(map(int, dims.split(b',')))
        require(len(key) == 4 and key not in seen and records[picks[key]]['libraryLogicIndex'] == int(index),
                'unbound or duplicate exact key')
        seen.add(key)
    require(seen == picks.keys() and len(states) == len(records), 'incomplete source crosswalk')
    return states, picks


def inventory(kind):
    folder = ROOTS[kind]
    release = 'Equality' if kind == 'Equality' else 'GridBased'
    files = {path.name: sha(path.read_bytes()) for path in sorted(folder.iterdir())}
    mapping, inverse = (read(folder / f'TensileLiteLibrary_lazy_gfx942_{key}Mapping.dat.zlib')
                        for key in ('', 'Uid'))
    require(len(mapping) == {'Equality': 7, 'GridBased': 4, 'GridBF': 2}[kind]
            and len(files) == 4 + 2 * len(mapping), 'incomplete release')
    if kind != 'GridBF':
        reference = parse(verified(PRIOR[1], BASE))['release'][kind]
        require(files == reference['images'], 'different wave-1 release')
    kernels, choices, sources = {}, [], {}
    for prefix in mapping.values():
        table = read(folder / (prefix + '.dat.zlib'))
        matcher, = table['library']['rows']
        require(matcher['predicate']['type'] == release + 'Matching', 'selector changed')
        records = unique((item['index'], item) for item in table['solutions'])
        first = next(iter(records.values()))['problemType']
        dtype, token = {'Half': ('f16', 'HHS'), 'BFloat16': ('bf16', 'BBS')}[first['aType']]
        left, right = ('Alik' if first['transA'] else 'Ailk'), ('Bjlk' if first['transB'] else 'Bljk')
        epilogue = '' if kind == 'Equality' else 'Bias_HAS_SAV_'
        filename = f'aquavanjaram_Cijk_{left}_{right}_{token}_BH_{epilogue}UserArgs.yaml'
        raw = verified(FAMILY / release / filename, BASE)
        states, picks = exact_keys(raw, records, matcher['library']['table'])
        sources[filename] = dict(sha256=sha(raw), keys=len(picks), prefix=prefix, solutions=len(states))
        choices.extend(picks.items())
        images = object_table(folder / (prefix + '.co'), 'gfx942')
        require({entry['kernelName'] for entry in records.values()} == images.keys(), 'missing main body')
        for index, entry in records.items():
            name, logic_index = entry['kernelName'], entry['libraryLogicIndex']
            state = states[logic_index]
            size = entry['sizeMapping']
            uid = uid_string(entry['solutionUid'])
            require(uid == state['SolutionUID'] and inverse[entry['solutionUid']] == index and index not in kernels
                    and mapping[max(start for start in mapping if start <= index)] == prefix
                    and size['macroTile'] == [state['MacroTile0'], state['MacroTile1'], 1]
                    and size['depthU'] == state['DepthU'] and size['globalSplitU'] == state['GlobalSplitU']
                    and size['workGroupMapping'] == state['WorkGroupMapping'], 'wrong incumbent mapping')
            static = size['workAssignment'] == 'StaticGrid' and size['tileProcessingStrategy'] == 'None'
            recipe = dict(local_kernel(entry), arch='gfx942') if static else dict(
                uid=uid, index=index, symbol_sha256=sha(name.encode()))
            macro = '|'.join(map(str, ['gfx942', dtype, *size['macroTile'][:2], size['depthU']]))
            kernels[index] = dict(recipe=recipe, abi=images[name], release=kind, filename=filename, dtype=dtype,
                                  logic_index=logic_index, macro=macro, threads=math.prod(size['workGroup']),
                                  internal=entry['internalArgsSupport'], adaptive_nt=size['adaptiveGemmNTAB'],
                                  static=static, mapping_sha256=sha(encode(size)))
    require(len(kernels) == len(inverse), 'UID mapping incomplete')
    return kernels, choices, dict(images=files, sources=sources, solutions=len(kernels), keys=len(choices))


def block_panel(blocked, panel):
    for row in panel['rows']:
        if row['arch'] != 'gfx942':
            continue
        blocked['problem'].update((row['problem'], row.get('source', row['problem'])))
        blocked['body'].add(row['body'])
        kernels = panel['kernels'] if 'kernels' in panel else panel['panels']['gfx942']['kernels']
        for item in [row, *kernels[row['uid']]['aliases']]:
            blocked['uid'].add(str(uid_number(item['uid'])))
            blocked['symbol'].add(item['symbol'])
            blocked['macro'].add(item['macro'])


def source_uids(raw):
    sections = re.split(rb'^- SolutionIndex: (\d+)\n', raw.split(b'\nExactLogic:\n', 1)[0], flags=re.M)
    entries = []
    for index, record in zip(sections[1::2], sections[2::2], strict=True):
        uid, = re.findall(rb'^  SolutionUID: (0u[0-9a-zA-Z]+)$', record, re.M)
        entries.append((int(index), uid.decode()))
    return unique(entries)


def exclusions(kernels):
    sources = {name: verified(name, BASE) for name in (LEDGER7, *PRIOR, WAVE)}
    require(sha(sources[LEDGER7]) == LEDGER, 'wrong ledger 7')
    tiers = parse(sources[LEDGER7])['keys']
    blocked = {key: set(tiers['hard'][key]) | set(tiers['soft'][key]) for key in tiers['hard']}
    blocked['macro'] = {key.replace('|HHS|', '|f16|').replace('|BBS|', '|bf16|') for key in blocked['macro']}
    for name in PRIOR:
        block_panel(blocked, parse(sources[name]))
    wave = unique((row['id'], row) for row in map(parse, sources[WAVE].splitlines()))
    require(len(wave) == 1568, 'incomplete wave 1')
    nominal, actual, statuses = {}, set(), Counter()
    for row in wave.values():
        statuses[row['status']] += 1
        blocked['problem'].add(problem(row['M'], row['N'], row['K']))
        filename = row['file']
        if filename not in nominal:
            raw = verified(FAMILY / 'GridBased' / filename, BASE)
            nominal[filename] = source_uids(raw)
        blocked['uid'].add(str(uid_number(nominal[filename][row['logic_index']])))
        blocked['macro'].add('gfx942|' + row['dtype'] + '|' + row['logic_name_mt'].replace('x', '|'))
        if not row.get('uid'):
            require(row['status'] == 'no_incumbent', 'missing wave-1 identity')
            continue
        identity = (row['library'], row['solution_index'])
        kernel = kernels[identity]
        require(kernel['recipe']['uid'] == row['uid'] and kernel['macro'] ==
                'gfx942|' + row['dtype'] + '|' + row['kernel_mt'].replace('x', '|'), 'wave-1 inverse mismatch')
        actual.add(identity)
        blocked['uid'].add(str(uid_number(row['uid'])))
    expand(list(kernels.values()), blocked)
    witness = dict(sha256={name: sha(raw) for name, raw in sources.items()}, wave_status=statuses,
                   wave_distinct_picks=len(actual), excluded={key: len(values) for key, values in blocked.items()},
                   expanded_sha256=sha(encode({key: sorted(values) for key, values in blocked.items()})))
    return blocked, witness


def compatible(kernel, blocked):
    if kernel['abi']['body'] in blocked['body'] or kernel['macro'] in blocked['macro']:
        return 'prior_body_or_macro'
    if not kernel['static']:
        return 'not_static'
    recipe = kernel['recipe']
    size, support = recipe['size'], kernel['internal']
    if size['globalAccumulation'] != 2 or size['globalSplitU'] not in (-1, 1) or size['LocalSplitU'] != 1:
        return 'not_GA2_or_GSU1_auto'
    if (not size['BufferLoad'] or not size['BufferStore'] or size['CUOccupancy'] <= 0 or size['adaptiveGemm']
            or kernel['adaptive_nt'] or kernel['threads'] not in (64, 128, 256) or size['staggerUMapping'] not in (0, 1)
            or size['workspaceSizePerElemC'] != 4 or recipe['swizzleA'] or recipe['swizzleB']
            or len(set(recipe['types'].values())) != 1 or size['workGroupMappingXCCGroup'] != -1
            or not 0 < size['workGroupMapping'] <= 65535 or size['workGroupMappingXCC'] not in (1, 2, 4, 8)
            or kernel['abi']['packed'] != (136 if kernel['release'] == 'Equality' else 172)
            or support['version'] != 3 or support['useSFC']
            or not all(support[key] for key in ('gsu', 'wgm', 'staggerU', 'useUniversalArgs'))):
        return 'schedule_or_ABI'
    return None


def size_class(rows, cols, depth):
    extent = max(rows, cols)
    shape = 'small' if extent <= 512 else 'medium' if extent <= 4096 else 'large'
    reduction = 'shortK' if depth <= 512 else 'midK' if depth <= 4096 else 'longK'
    return shape + '/' + reduction


def candidate(shape, kernel, blocked):
    rows, cols, batch, depth = shape
    recipe = kernel['recipe']
    size = recipe['size']
    if batch != 1 or min(rows, cols, depth) <= 0 or max(rows, cols, depth) > 16384 or any(dim % 16 for dim in (rows, cols, depth)):
        return 'shape'
    key = problem(rows, cols, depth)
    if key in blocked['problem']:
        return 'prior_problem'
    height, width, _ = size['macroTile']
    step = size['depthU']
    tiles = math.ceil(rows / height) * math.ceil(cols / width)
    slots = 304 * size['CUOccupancy']
    natural = 1 if size['globalSplitU'] == 1 else max(1, min(304 // tiles, depth // (3 * step)))
    if natural not in (1, 2, 4):
        return 'other_auto_gsu'
    parts = 4 if natural == 4 else 2
    if depth < step * parts or 2 * (rows + cols) * depth + 6 * rows * cols > 512 * MIB:
        return 'K_or_memory'
    if 4 * parts * rows * cols > 128 * MIB or 4 * parts * tiles * width * height > 256 * MIB:
        return 'workspace'
    dtype = kernel['dtype']
    layout = recipe['transA'] + recipe['transB']
    cell = dict(arch='gfx942', M=rows, N=cols, K=depth, batch=1, dtype=dtype, dtypeB=dtype,
                transA=layout[0], transB=layout[1], MT0=height, MT1=width, DU=step, GSU=1, layoutA='natural')
    label = 's8-' + sha(encode([recipe['uid'], key, kernel['release']]))[:16]
    fill = 'under' if 2 * tiles < slots else 'near' if tiles < slots else 'full'
    row = dict(id=label, arch='gfx942', release=kernel['release'], uid=recipe['uid'], index=recipe['index'],
               symbol=recipe['symbol_sha256'], macro=kernel['macro'], body=kernel['abi']['body'],
               problem=key, layout=layout, cell=cell, size_class=size_class(rows, cols, depth), fill=fill,
               tiles=tiles, slots=slots, natural=natural, parts=parts, workspace=4 * parts * rows * cols,
               base='add_node(USO,mode=1)',
               edit=f"add_node(SummationSplit,g={parts},GSUC={int(size['globalSplitUCoalesced'])},GA=2)")
    return row | dict(padded=allocation(row))


def select(rows):
    counts = Counter()
    seen = set()
    selected = []
    def strata(row):
        group = row['cell']['dtype'], row['layout']
        return [group, (group, row['fill']), (group, row['natural']), (group, row['size_class']), row['macro']]
    def identities(row):
        return {(key, row[key]) for key in ('body', 'uid', 'symbol', 'problem', 'index')}
    while rows:
        pick = min(rows, key=lambda row: (*[counts[group] for group in strata(row)], row['id']))
        counts.update(strata(pick))
        selected.append(pick)
        seen.update(identities(pick))
        rows = [row for row in rows if seen.isdisjoint(identities(row)) and counts[row['macro']] < 3
                and counts[(row['cell']['dtype'], row['layout'])] < 64]
    return selected


def admit(rows, kernels, blocked):
    entries = []
    for row in rows:
        kernel = kernels[row['release'], row['index']]
        require(not compatible(kernel, blocked) and row['problem'] not in blocked['problem'], 'prior body or shape')
        for item in kernel['aliases']:
            require(str(uid_number(item['uid'])) not in blocked['uid'] and item['symbol'] not in blocked['symbol']
                    and item['macro'] not in blocked['macro'], 'prior alias')
        entries.append({key: row[key] for key in FIELDS} | dict(build=LIBRARIES['library/libhipblaslt.so']))
    with TemporaryDirectory() as temp:
        target = Path(temp) / 'candidates.json'
        target.write_bytes(encode(entries))
        check = [sys.executable, '-B', 'tools/steer7/exposure_ledger.py']
        report = subprocess.check_output([*check, 'admit', target, '--ledger-sha256', LEDGER,
                                          '--release', LIBRARIES['library/libhipblaslt.so']], text=True)
        require('0 VIOLATION, 0 SOFT, 0 warning,' in report, 'exposure hit')
    return entries, next(line for line in report.splitlines() if ' candidates: ' in line)


def build(releases):
    kernels = {(kind, index): item for kind, (items, _, _) in releases.items() for index, item in items.items()}
    blocked, history = exclusions(kernels)
    guards = {key: compatible(item, blocked) for key, item in kernels.items()}
    reasons, eligible = defaultdict(Counter), []
    for kind, (items, keys, _) in releases.items():
        for shape, index in keys:
            result = guards[kind, index] or candidate(shape, items[index], blocked)
            reasons[kind][result if isinstance(result, str) else 'eligible'] += 1
            if isinstance(result, dict):
                eligible.append(result)
    selected = select(eligible)
    entries, report = admit(selected, kernels, blocked)
    return dict(schema='split8/plan/1', base=BASE, history=history, host=HOST, libraries=LIBRARIES,
                releases={name: value[2] for name, value in releases.items()}, registered=report,
                inventory=reasons, eligible_bodies=len({item['body'] for item in eligible}),
                kernels=unique((row['uid'], kernels[row['release'], row['index']]) for row in selected),
                rows=selected), entries


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    plan, candidates = build({name: inventory(name) for name in ROOTS})
    print(plan['registered'], Counter((row['cell']['dtype'], row['layout']) for row in plan['rows']))
    OUT.mkdir(exist_ok=True)
    publish(OUT / 'plan.json', encode(plan), args.write)
    publish(OUT / 'CANDIDATES-gfx942.json', encode(candidates), args.write)
