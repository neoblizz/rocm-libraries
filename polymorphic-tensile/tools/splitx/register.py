#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.register [--write] (CPU only)."""

import argparse
from collections import Counter, defaultdict
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import yaml

from codex_mech_local import LIB, LIBRARIES, SOLUTION
from codex_review_library import LLVM, read, unbundle
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from graph_origami.fresh import equality, numeric
from graph_origami.panel import LOGIC, local_kernel, uid_string


BASE = 'f117d96005a9131b0f8307238ec3fdab2a8a88d5'
REVIEW = '27d8c2fae126d30f82075285c533afc14644b3f9'
FIRST = 'f99657849b0170bc236da1715ba2c07b3865336c'
STEER = '8ff80d55009af224cd9d35e06bfc319bece9dc4d'
LEDGER = 'graph/steer5/exposure-ledger.json'
DEMAND = '62d7d29d4ae91512e38e73c0e062f639d796d29a'
WORK = Path.home() / 'pt-data/codex-splitx'
OUT = ROOT / 'graph/splitx'
EDITS = ROOT / 'graph/edits'
PRIMARY, LOCAL = 'gfx942', 'gfx1201'
WORKERS = {PRIMARY: 304, LOCAL: 32}
STRATA = ('under', 'full', 'near')
LIMIT = 256 * 2**20
METHODS = ('stock', 'fixup', 'all', 'zero', 'p3_structure', 'rounds')
PATHS = ['perf:SummationSplit->' + name for name in
         ('GRID_FILL', 'REDUCTION_TRAFFIC', 'EXTRA_LAUNCH', 'SPLIT_OVERHEAD')]
FIELDS = ('id', 'arch', 'uid', 'index', 'symbol', 'macro', 'problem')


def blob(pin, path):
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{path}'], cwd=ROOT)


def exposure():
    """Conservatively reject either independent ledger (including unmeasured mentions)."""
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    first, ledger = blob(FIRST, LEDGER), blob(STEER, LEDGER)
    require(sha(first) == 'd13f6fca2629761fc5c4fe33e45ca58dc3d954f5a1fbc4ccb2edc1f5b9df15bc'
            and sha(ledger) == '0c703395e0f4d53a6fd67d1dd181ce9b40045add83303129aaaa553fde9b0c83',
            'untrusted steering ledger')
    script = blob(REVIEW, 'tools/codex_review_history6.py')
    require(sha(script) == 'e0aa4a3c78cd25f987cb71b4af0d9d303b8a183063b4cb2be01df99415178967',
            'untrusted exposure procedure')
    checked = subprocess.check_output([sys.executable, '-B', '-', '--keys', '--release', LIB], input=script)
    require(sha(checked) == 'c100df996e72238cf1bc9743b3827696e2ad3bdbff744bd36c9f2f4cc69e59c2',
            'incomplete review exclusion set')
    keys = defaultdict(set)
    for source in (first, ledger):
        for tier in parse(source)['keys'].values():
            keys['uid'].update(map(int, tier['uid']))
            for field in ('symbol', 'index', 'macro', 'problem'):
                keys[field].update(tier[field])
    for arch, history in parse(checked).items():
        keys['uid'].update(map(numeric, history['uids']))
        keys['index'].update(f'{arch}|{index}' for index in history['indices'])
        for field in ('symbol', 'macro', 'problem'):
            keys[field].update(history[field + 's'])
    fresh = parse(verified('graph/origami/fresh.json', BASE))['attempts']
    require(len(fresh) == 12, 'F attempts')
    for attempt in fresh:
        entry = attempt['candidate']
        keys['symbol'].add(attempt['symbol_sha256'])
        keys['uid'].add(numeric(entry['uid']))
        keys['index'].add(f"{LOCAL}|{attempt['index']}")
        for field in ('macro', 'problem'):
            keys[field].add(entry[field])
    mech = list(map(parse, verified('graph/codex-mech/sk-gate.jsonl', BASE).splitlines()))
    require(len(mech) == 6 and mech[-1]['complete'] is True, 'incomplete SK history')
    for entry in mech[1:-1]:
        require(entry['command'][:8:2] == ['-m', '-n', '-k', '--batch_count'], 'SK shape')
        keys['problem'].add('|'.join([PRIMARY, *entry['command'][1:8:2]]))
        keys['symbol'].add(sha(entry['trace']['symbol'].encode()))
    require('gfx942|2560|4864|1088|1' in keys['problem'] and numeric('0uR2w6NE65Fh') in keys['uid'],
            'missing earlier campaign')
    provenance = dict(steer5=STEER, steer5_first=FIRST, review6=REVIEW, demand_probe_only=DEMAND,
                      peer_note_sha256=sha(blob(DEMAND, 'notes/codex-demand.md')),
                      ledger_sha256=sha(ledger), review_keys_sha256=sha(checked),
                      union_counts={field: len(values) for field, values in keys.items()},
                      union_sha256=sha(encode({field: sorted(values) for field, values in keys.items()})))
    return keys, provenance


def split(tiles, slots, iterations, elements):
    choices = [parts for parts in (2, 4, 8, 16) if parts <= iterations and 4 * elements * parts <= LIMIT]
    if not choices:
        return None
    return next((parts for parts in choices if parts * tiles >= slots), choices[-1])


def candidate(arch, shape, record, excluded):
    rows, cols, batch, depth = shape
    size, support = record['sizeMapping'], record['internalArgsSupport']
    height, width, _ = size['macroTile']
    step, occupancy = size['depthU'], size['CUOccupancy']
    if not (batch == 1 and rows % 16 == cols % 16 == depth % 16 == 0 and 512 <= depth <= 65536
            and 2 * rows * cols * depth >= 2**27 and 2 * (rows + cols) * depth + 6 * rows * cols <= 512 * 2**20):
        return 'shape'
    xcc, group = size['workGroupMappingXCC'], size['workGroupMappingXCCGroup']
    group = WORKERS[arch] if group == -1 else group
    if not (size['globalSplitU'] == 1 and size['globalAccumulation'] == 2 and size['workspaceSizePerElemC'] == 4
            and not size['globalSplitUCoalesced'] and not size['globalSplitUWorkGroupMappingRoundRobin']
            and size['tileProcessingStrategy'] == 'None' and size['workAssignment'] == 'StaticGrid'
            and support['gsu'] and support['wgm'] and support['staggerU'] and support['version'] == 3
            and support['useUniversalArgs'] and not support['useSFC'] and not size['adaptiveGemm']
            and size['workGroupMapping'] > 0 and xcc > 0 and group > 0 and group % xcc == 0
            and size['staggerUMapping'] in (0, 1) and occupancy > 0 and size['LocalSplitU'] == 1):
        return 'schedule'
    tiles = math.ceil(rows / height) * math.ceil(cols / width)
    slots = WORKERS[arch] * occupancy
    parts = split(tiles, slots, depth // step, rows * cols)
    if not parts:
        return 'capacity'
    uid, index = record['solutionUid'], record['index']
    identity = dict(uid=uid, index=f'{arch}|{index}', symbol=sha(record['kernelName'].encode()),
                    macro=f'{arch}|bf16|{height}|{width}|{step}', problem=f'{arch}|{rows}|{cols}|{depth}|{batch}')
    if any(value in excluded[field] for field, value in identity.items()):
        return 'exposure'
    kernel = local_kernel(record) | dict(arch=arch)
    require(kernel['transA'] == 'T' and kernel['transB'] == 'N' and not kernel['swizzleA'] and not kernel['swizzleB']
            and set(kernel['types'].values()) == {'BFloat16'}, 'not plain BF16 TN')
    cell = dict(arch=arch, M=rows, N=cols, K=depth, batch=batch, dtype='bf16', dtypeB='bf16',
                transA='T', transB='N', MT0=height, MT1=width, DU=step, GSU=1, layoutA='natural')
    stratum = 'under' if 2 * tiles < slots else 'full' if tiles >= slots else 'near'
    digest = sha(f"splitx-5|{kernel['uid']}|{identity['problem']}".encode())
    return identity | dict(id=arch + '-' + digest[:12], arch=arch, uid=kernel['uid'], index=index,
                           logic_index=record['libraryLogicIndex'], cell=cell, stratum=stratum, tiles=tiles,
                           slots=slots, parts=parts, workspace=4 * parts * rows * cols,
                           base='add_node(USO,mode=1)', edit=f'add_node(SummationSplit,g={parts},GSUC=0,GA=2)')


def sample(pool):
    """Hash order, scarce strata first, at most one same-MN, same-g K companion per UID."""
    chosen, seen = [], set()
    for stratum in STRATA:
        options = sorted((row for row in pool if row['stratum'] == stratum), key=lambda row: row['id'])
        count = 0
        for row in options:
            if count == 12:
                break
            if seen.intersection((row['symbol'], row['uid'])):
                continue
            chosen.append(row)
            seen.update((row['symbol'], row['uid']))
            count += 1
            for other in options:
                if any(row[key] != other[key] for key in ('uid', 'index', 'parts')):
                    continue
                if any(row['cell'][key] != other['cell'][key] for key in ('M', 'N')):
                    continue
                short, long = sorted([row['cell']['K'], other['cell']['K']])
                if long >= 2 * short:
                    chosen.append(other)
                    break
        require(count > 0, 'empty stratum ' + stratum)
    return chosen


def assembly(arch, path, records):
    """Check exported instructions, actual packed argument extent and PostGSU object on CPU."""
    with TemporaryDirectory() as directory:
        bodies = unbundle(path, int(arch[3:]), Path(directory))
        text = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', Path(directory) / 'bundle.hsaco'], text=True)
    names = {rec['kernelName'] for rec in records}
    require(names <= bodies.keys(), 'missing main symbol')
    abis = {}
    for note in text.split('AMDGPU Metadata:\n')[1:]:
        kernel, = yaml.load(note.lstrip().split('\n...')[0], Loader=yaml.CSafeLoader)['amdhsa.kernels']
        name = kernel['.name']
        if name not in names:
            continue
        fields = kernel['.args']
        packed = max(field['.size'] + field['.offset'] for field in fields)
        require(name not in abis and fields[-1]['.name'] == 'batchOffsetB'
                and 0 <= kernel['.kernarg_segment_size'] - packed < 8, 'invalid packed ABI')
        abis[name] = dict(packed=packed, segment=kernel['.kernarg_segment_size'],
                          args_sha256=sha(encode(fields)), text_sha256=sha(bodies[name]))
    require(abis.keys() == names, 'missing kernel ABI')
    helper = path.parent / f'Kernels.so-000-{arch}.hsaco'
    metadata = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', helper], text=True)
    post = 'Cijk_SB' + ('_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec' if arch == LOCAL else '') + '_PostGSU2_VW4'
    require(sum(line.split() == ['.name:', post] for line in metadata.splitlines()) == 1, 'missing post')
    return abis, post


def frame(arch, excluded):
    local = arch == LOCAL
    folder = LIB if local else WORK / PRIMARY
    prefix = SOLUTION.replace('HH', 'BB') if local else 'TensileLibrary_BB_BB_UA_Type_BB_HPA_Contraction_l_Alik_Bljk_Cijk_Dijk_gfx942'
    source = LOGIC / ('gfx1201/GridBased/gfx1201_Cijk_Alik_Bljk_BBS_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml'
                      if local else 'aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Alik_Bljk_BBS_BH_UserArgs.yaml')
    raw = verified(source, BASE)
    problem, states, exact = equality(raw)
    require(problem['DataType'] == problem['DestDataType'] == 7, 'unexpected dtype')
    logic = unique((tuple(shape[:4]), pick[0]) for shape, pick in exact)
    table = folder / (prefix + '.dat.zlib')
    main = folder / (prefix + '.co')
    mapping = folder / f'TensileLiteLibrary_lazy_{arch}_Mapping.dat.zlib'
    inverse = folder / f'TensileLiteLibrary_lazy_{arch}_UidMapping.dat.zlib'
    files = [table, main, mapping, inverse, folder / f'TensileLibrary_lazy_{arch}.dat.zlib',
             folder / f'Kernels.so-000-{arch}.hsaco']
    images = {path.name: sha(path.read_bytes()) for path in files}
    host = LIBRARIES if local else {
        'library/libhipblaslt.so': '20170ea133898dd78da6228e8724ca14aea0cdabd880e334ee82aa7bd0304f8d',
        'tensilelite/libtensilelite-host.so': 'f20ee5c7b5fde8f524a42d7fafd50de2ed575932fa9d69025d574b125fe0f78a'}
    serialized = read(table)
    records = unique((item['index'], item) for item in serialized['solutions'])
    entries, = serialized['library']['rows']
    matcher = 'GridBasedMatching' if local else 'EqualityMatching'
    require(entries['predicate']['type'] == matcher, 'wrong matcher')
    mapping, inverse = read(mapping), read(inverse)
    shapes = unique((tuple(item['key']), item['index']) for item in entries['library']['table'])
    require(shapes.keys() == logic.keys() and len(shapes) == (9699 if local else 230), 'incomplete exact table')
    eligible, rejected = [], Counter()
    for shape, index in shapes.items():
        rec = records[index]
        require(rec['libraryLogicIndex'] == logic[shape] and states[logic[shape]]['SolutionUID'] == uid_string(rec['solutionUid'])
                and mapping[max(start for start in mapping if start <= index)] == prefix, 'entry mismatch')
        row = candidate(arch, shape, rec, excluded)
        if isinstance(row, str):
            rejected[row] += 1
        else:
            require(inverse[rec['solutionUid']] == index, 'inverse UID mapping mismatch')
            eligible.append(row)
    selected = sample(eligible)
    names = unique((row['id'], row) for row in selected)
    require(len(set(row['problem'] for row in selected)) == len(names), 'duplicate problem')
    used = [records[index] for index in sorted({row['index'] for row in selected})]
    abis, post = assembly(arch, main, used)
    kernels = {}
    for rec in used:
        kernel = local_kernel(rec) | dict(arch=arch)
        require(kernel['uid'] not in kernels, 'UID alias')
        kernels[kernel['uid']] = dict(recipe=kernel, abi=abis[rec['kernelName']],
                                       threads=math.prod(rec['sizeMapping']['workGroup']),
                                       internal_args=rec['internalArgsSupport'],
                                       mapping_sha256=sha(encode(rec['sizeMapping'])))
    require(len(kernels) == len(abis) >= 16, 'need distinct symbols and kernels')
    power = {unit: 0.296 * math.sqrt(9 / count) * (1 + 0.841621 / 1.959964)
             for unit, count in [('uid', len(kernels)), ('problem', len(selected))]}
    spec = dict(logic=source.relative_to(ROOT.parent).as_posix(), logic_sha256=sha(raw), matcher=matcher,
                images=images, libraries=host, post=post, available=len(shapes), rejected=dict(rejected),
                eligible=dict(Counter(row['stratum'] for row in eligible)), mde_approx=power,
                selected=dict(Counter(row['stratum'] for row in selected)), kernels=kernels)
    return spec, selected


def graph_record(step, evidence, rows):
    return dict(schema='polymorphic-tensile/splitx/1', id='codex-splitx-' + step, evidence=evidence,
                pattern='graph-core-uso1-split', nodes=['USO', 'SummationSplit', 'TIME'] +
                [edge.split('->')[1] for edge in PATHS], edges=PATHS +
                ['perf:' + edge.split('->')[1] + '->TIME' for edge in PATHS],
                base='add_node(USO,mode=1)', ops='add_node(SummationSplit,g={parts},GSUC=0,GA=2)',
                weight='Origami(after) - Origami(before); same compiled incumbent; no selector',
                regime='bf16 TN batch=1; split over clamp; primary gfx942, parallel gfx1201; never pooled', rows=rows)


def register(write):
    excluded, origin = exposure()
    panels, rows = {}, []
    for arch in WORKERS:
        spec, selected = frame(arch, excluded)
        panels[arch] = spec
        rows += selected
        print(arch, len(spec['kernels']), len(selected), spec['selected'], spec['mde_approx'])
    plan = dict(schema='polymorphic-tensile/splitx-plan/1', revision=BASE, exposure=origin,
                methods=METHODS, primary='all', blocks=8, warm=4, hot=48, limit=LIMIT,
                panels=panels, rows=rows)
    with TemporaryDirectory() as folder:
        ledger = Path(folder) / 'ledger.json'
        ledger.write_bytes(blob(STEER, LEDGER))
        OUT.mkdir(exist_ok=True)
        for arch, panel in panels.items():
            release = panel['libraries']['library/libhipblaslt.so']
            candidates = [{key: item[key] for key in FIELDS} | dict(build=release, declared_soft=[])
                          for item in rows if item['arch'] == arch]
            path = OUT / f'CANDIDATES-{arch}.json'
            publish(path, encode(candidates), write)
            subprocess.run([sys.executable, '-B', '-', 'admit', path, '--ledger', ledger,
                            '--ledger-sha256', origin['ledger_sha256'], '--release', release],
                           input=blob(STEER, 'tools/steer5/exposure_ledger.py'), check=True)
    edit = graph_record('panel', {'graph/splitx/plan.json': sha(encode(plan))}, [
        {key: row[key] for key in ('id', 'uid', 'arch', 'tiles', 'slots', 'stratum', 'parts', 'workspace')}
        | dict(K=row['cell']['K'], predicted_delta_pct=None, measured_delta_pct=None) for row in rows])
    publish(OUT / 'plan.json', encode(plan), write)
    publish(EDITS / 'codex-splitx-panel.json', encode(edit), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    register(parser.parse_args().write)
