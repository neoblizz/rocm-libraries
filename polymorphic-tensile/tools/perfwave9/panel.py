#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m perfwave9.panel [--preview | --write]"""

import argparse
from collections import Counter, defaultdict
import json
import random

from detaxis.packet import uid_number
from detaxis.registry import expand
from graph_origami.evidence import ROOT, encode, parse, require, sha, unique
from perfwave9.inventory import DATA, HISTORY, LIBS, OUT, RELEASES, load, tables
from split8.screen import block_panel, exclusions, problem
from steer8.regime import ceil_div, structural
from steer8.wave2_sample import size_class


SEED = 9421209
PLAN = OUT / 'plan.json'
IDENTITY = ('uid', 'symbol', 'body', 'problem')
SMOKE = {
    'smoke_out.jsonl': ('85500f1b08c0c5a2f2f48c9b7693d5dcb30d3eb4a625334003cc4601501adc83', [
        ('GridBased-HHS', 1450, '0uR2w0Aqh7do', 128, 122880, 8192),
        ('GridBased-HHS', 1492, '0uR2w0AkVuoF', 144, 107520, 8192),
        ('GridBased-HHS', 2003, '0uR2w09ZznbL', 4, 35328, 65536),
        ('GridBased-HHS', 1017, '0uR2vuwMxr4n', 30464, 1, 1024)]),
    'smoke2_out.jsonl': ('a2bd3e04ae7355fccc1f7c8d4d782736fbe0c7fb2b409ad08cbfec0d7ea054d0', [
        ('GridBased2', 459, '0uR2vsxwz6mj', 928, 3200, 1024),
        ('GridBased2', 3137, '0uR2w77FusJn', 128, 384, 4096),
        ('GridBased2', 5461, '0uR2vyBgOW4l', 1152, 416, 4096),
        ('GridBased2', 10417, '0uR2w58FsF0S', 224, 768, 1024)])}


def compact(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def save(path, data, write):
    if write:
        with path.open('xb') as output:
            output.write(data)
    require(path.read_bytes() == data, f'replay drift: {path.name}')


def history(kernels):
    namespace = {('GridBased' if key[0] == 'GridBased-HHS' else key[0], key[1]): kernel
                 for key, kernel in kernels.items()}
    blocked, proof = exclusions(namespace)
    prior = ROOT / 'graph/split8/plan.json'
    block_panel(blocked, parse(prior.read_bytes()))
    proof['sha256']['graph/split8/plan.json'] = sha(prior.read_bytes())
    for name, (digest, records) in SMOKE.items():
        if (DATA / name).exists():
            raw = (DATA / name).read_bytes()
            fields = ('lib', 'found_index', 'found_uid', 'M', 'N', 'K')
            require(sha(raw) == digest and [tuple(row[key] for key in fields) for row in map(parse, raw.splitlines())]
                    == records, 'smoke transcript changed')
        proof['sha256'][name] = digest
        for lib, index, uid, rows, cols, depth in records:
            require(kernels[lib, index]['recipe']['uid'] == uid, 'smoke identity')
            blocked['uid'].add(str(uid_number(uid)))
            blocked['problem'].add(problem(rows, cols, depth))
    for wave in (2, 3):
        sample = f'orchestration/libsample/wave{wave}/sample.json'
        ledger = f'orchestration/ledger/libsample_mi300x_wave{wave}.jsonl'
        for path in (sample, ledger):
            proof['sha256'][path] = sha((ROOT / path).read_bytes())
        plan = unique((row['id'], row) for row in parse((ROOT / sample).read_bytes())['sample'])
        raw = unique((row['id'], row) for row in map(parse, (ROOT / ledger).read_bytes().splitlines()))
        require(plan.keys() == raw.keys(), 'missing wave row')
        for key, row in plan.items():
            live = raw[key]
            require(all(row[field] == live[field] for field in ('lib', 'index', 'uid', 'M', 'N', 'K')),
                    'wave exposure drift')
            blocked['problem'].add(problem(row['M'], row['N'], row['K']))
            for index, number in ((row['index'], row['uid']), (live['found_index'], uid_number(live['found_uid']))):
                item = kernels[row['lib'], index]
                require(number == uid_number(item['recipe']['uid']), 'wave ABI lookup')
                blocked['uid'].add(str(number))
                blocked['symbol'].add(item['recipe']['symbol_sha256'])
                blocked['body'].add(item['abi']['body'])
                blocked['macro'].add(item['macro'])
    expand(list(kernels.values()), blocked)
    proof['closed'] = {key: len(values) for key, values in blocked.items()}
    proof['closed_sha256'] = sha(encode({key: sorted(values) for key, values in blocked.items()}))
    return blocked, proof


def supported(item, blocked):
    recipe, abi, internal = item['recipe'], item['abi'], item['internal']
    if (str(uid_number(recipe['uid'])) in blocked['uid'] or recipe['symbol_sha256'] in blocked['symbol']
            or abi['body'] in blocked['body']):
        return 'exposed'
    if not item['static']:
        return 'not_static'
    size = recipe['size']
    if (size['globalAccumulation'] not in (2, 3) or size['globalSplitU'] not in (-1, 1)
            or size['workspaceSizePerElemC'] != 4 or size['CUOccupancy'] <= 0
            or not size['BufferLoad'] or not size['BufferStore'] or size['adaptiveGemm'] or item['adaptive_nt']
            or size['staggerUMapping'] not in (0, 1) or size['workGroupMappingXCCGroup'] != -1
            or size['workGroupMappingXCC'] not in (1, 2, 4, 8) or not 0 < size['workGroupMapping'] <= 32767
            or item['threads'] not in (64, 128, 256, 512) or recipe['swizzleA'] or recipe['swizzleB']
            or abi['packed'] != {2: 172, 3: 192}[size['globalAccumulation']] or internal['version'] != 3
            or internal['useSFC'] or not all(internal[key] for key in ('gsu', 'wgm', 'staggerU', 'useUniversalArgs'))):
        return 'unsupported_schedule'
    return None


def regime(item, gsu=None):
    size = item['recipe']['size']
    return dict(su=size['staggerU'], shift=size['staggerStrideShift'], mapping=size['staggerUMapping'],
                gsu=size['globalSplitU'] if gsu is None else gsu, du=size['depthU'], pgr=size['PrefetchGlobalRead'],
                ga=size['globalAccumulation'], mt0=size['macroTile'][0], mt1=size['macroTile'][1],
                wg_threads=item['threads'], sync_per_wg=item['sync_per_wg'])


def candidates(kernels, choices, blocked, rng, *, max_dim=16384, allocation=160 << 20):
    groups = defaultdict(list)
    for (rows, cols, batch, depth), index in choices:
        if (batch != 1 or min(rows, cols) < 16 or max(rows, cols, depth) > max_dim
                or rows % 16 or cols % 16 or depth % 16 or rows * cols < 4096
                or index not in kernels or problem(rows, cols, depth) in blocked['problem']):
            continue
        groups[index].append((rows, cols, depth))
    result = []
    for index, shapes in sorted(groups.items()):
        item = kernels[index]
        recipe = item['recipe']
        info = regime(item)
        layout = recipe['transA'] + recipe['transB']
        seen = set()
        rng.shuffle(shapes)
        for rows, cols, depth in shapes:
            if depth < 4 * info['du']:
                continue
            tiles = ceil_div(rows, info['mt0']) * ceil_div(cols, info['mt1'])
            resolved = structural(info, rows, cols, depth)
            natural = resolved['gsu']
            parts = 2 if natural == 1 else 1
            space = 4 * tiles * info['mt0'] * info['mt1'] * max(natural, parts)
            if (natural > 8 or space > 128 << 20 or 4 * (rows + cols) * depth + 4 * rows * cols > allocation
                    or info['ga'] == 3 and tiles * item['sync_per_wg'] > 409600 * 16):
                continue
            bucket = size_class(rows, cols, depth)
            band = (bucket, natural > 1, resolved['starts'] > 1)
            if band in seen:
                continue
            seen.add(band)
            cell = dict(arch='gfx942', M=rows, N=cols, K=depth, batch=1, dtype=item['dtype'], dtypeB=item['dtype'],
                        transA=layout[0], transB=layout[1], MT0=info['mt0'], MT1=info['mt1'], DU=info['du'],
                        GSU=natural, layoutA='natural')
            identity = problem(rows, cols, depth)
            label = 'pw9-' + sha(compact([SEED, recipe['uid'], identity]))[:16]
            result.append(dict(id=label, arch='gfx942', release=item['release'], index=index, uid=recipe['uid'],
                               symbol=recipe['symbol_sha256'], body=item['abi']['body'], macro=item['macro'],
                               cell=cell, out=item['out'], layout=layout, problem=identity, tiles=tiles, natural=natural,
                               parts=parts, ga=info['ga'], starts=resolved['starts'], size_class=bucket,
                               band='/'.join((item['dtype'], item['out'], layout)), novel_macro=item['macro'] not in blocked['macro']))
    return result


def select(cells):
    seen, picked = set(), []
    counter = Counter()

    def keys(row):
        return [(row['band'], field) for field in (row['size_class'], row['macro'], row['ga'], row['natural'] > 1)]

    def priority(row):
        return (*(counter[key] for key in keys(row)), row['starts'] == 1, not row['novel_macro'], row['id'])

    for band in sorted(cells):
        options = [row for row in cells[band] if not any((field, row[field]) in seen for field in IDENTITY)]
        quota = 48 if band.endswith(('NT', 'TT')) or band == 'bf16/bf16/TN' else 28
        for _ in range(quota):
            if not options:
                break
            choice = min(options, key=priority)
            picked.append(choice)
            counter.update(keys(choice))
            seen.update((field, choice[field]) for field in IDENTITY)
            options = [row for row in options if not any((field, row[field]) in seen for field in IDENTITY)]
    for field in (*IDENTITY, 'id'):
        require(len(picked) == len({row[field] for row in picked}), 'duplicate ' + field)
    return picked


def draw(releases):
    rng = random.Random(SEED)
    kernels, manifests = {}, {}
    for job in tables({**releases, **HISTORY}):
        release, folder, prefix = job
        header, items, choices = load(job)
        del choices
        if release not in manifests:
            images = {path.name: sha(path.read_bytes()) for path in sorted(folder.iterdir())}
            manifests[release] = dict(images=images, tables={})
        manifests[release]['tables'][prefix] = header
        for index, item in items.items():
            require((release, index) not in kernels, 'duplicate release index')
            kernels[release, index] = item
    blocked, proof = history(kernels)
    cells, counts = defaultdict(list), Counter()
    for job in tables(releases):
        header, items, choices = load(job)
        eligible = {}
        for index, item in items.items():
            reason = supported(item, blocked)
            counts[reason or 'eligible'] += 1
            if not reason:
                eligible[index] = item
        for row in candidates(eligible, choices, blocked, rng):
            cells[row['band']].append(row)
    available = {band: len({row['body'] for row in options}) for band, options in cells.items()}
    rows = select(cells)
    for row in rows:
        require(all((str(uid_number(row[key])) if key == 'uid' else row[key]) not in blocked[key] for key in IDENTITY),
                'panel overlap')
    picked = {row['uid']: kernels[row['release'], row['index']] for row in rows}
    for kernel in picked.values():
        kernel.pop('aliases')
    return dict(schema='perfwave9/panel/1', seed=SEED, history=proof, releases=manifests, eligible_bodies=available,
                schedules=counts, rows=rows, kernels=picked)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--write', action='store_true')
    actions.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    frame = draw(LIBS if args.preview else RELEASES)
    rows = frame['rows']
    print(frame['schedules'], len(rows), 'distinct', len({row['macro'] for row in rows}), 'macros')
    for key in ['band', 'size_class', 'natural', 'ga', 'starts', 'novel_macro']:
        print(key, Counter(row[key] for row in rows))
    image = compact(frame)
    print(sha(image), len(image))
    if args.preview:
        (DATA / 'preview.json').write_bytes(image)
    else:
        require(len(rows) >= 400 and any(row['band'] == 'bf16/bf16/TN' for row in rows)
                and any(row['cell']['dtype'] == 'f32' for row in rows), 'insufficient coverage')
        save(PLAN, image, args.write)
