#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m kstart.registry [audit] (CPU only)."""

from collections import Counter, defaultdict
from math import prod
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_mech_local import LIB as LOCAL
from codex_review_library import read
from demand.release import LIB as PRIOR, abi, candidate, gate
from graph_origami.evidence import OUT, ROOT, encode, git, parse, require, sha, unique, verified
from graph_origami.fresh import equality, numeric
from graph_origami.panel import local_kernel, uid_string


BASE = '3e83152e5f51632c3de11768a8575bc6726aa9df'
SPLIT = '5ecb01fd1f70909cb81dbd74ced6631c74df19a6'
REVIEW = '417a564d9756ebde2d264102b2889af497b961d9'
KEYS = '392cad662225f57b7dc60e3b0d27559314ebd4fe9b3420964f8f7e7969112e7d'
STEER = '8639bc7ab58554139df504ec4826fa50492d5a41'
LEDGER = 'c54c647960987de8ee4b6756f6de14ab10080c617820358c22711e86e1739438'
IMAGES = 'c83e7c9a29a6c88bfb78b1ed12810b0ff8aac8e7138c0fc97a308684e649dccd'
ARGS = '9f5530003b419396ff9b999d29cf0cdc097a34ceecaea034e6f804edca836f8b'
DATA = Path.home() / 'pt-data/codex-kstart'
STORE = OUT / 'kstart'
FIELDS = ('uid', 'index', 'symbol', 'body', 'problem', 'macro')


def blob(pin, name):
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{name}'], cwd=ROOT)


def audit():
    with TemporaryDirectory() as directory:
        for module in ('history', 'panels', 'kstart'):
            path = Path(directory) / f'codex_review_{module}6.py'
            path.write_bytes(blob(REVIEW, 'tools/' + path.name))
        raw = subprocess.check_output([sys.executable, '-B', path, DATA / 'inputs', LOCAL, PRIOR, '--keys'])
    require(sha(raw) == KEYS, 'expanded release audit mismatch')
    (DATA / 'keys.json').write_bytes(raw)


def exclusions():
    raw = (DATA / 'keys.json').read_bytes()
    ledger = blob(STEER, 'graph/steer5/exposure-ledger.json')
    require(sha(raw) == KEYS and sha(ledger) == LEDGER, 'wrong exposure revision')
    history = parse(raw)
    require(not history['gfx942']['unknown_macros'] and not history['gfx942']['indices']
            and len(history['gfx942']['bodies']) == 136, 'unresolved prior CDNA identity')
    blocked = defaultdict(set)
    for values in parse(ledger)['keys'].values():
        for field, keys in values.items():
            blocked[field].update(keys)
    for prior in history.values():
        blocked['uid'].update(str(numeric(uid)) for uid in prior['uids'])
        for field in ('symbol', 'body', 'macro', 'problem'):
            blocked[field].update(prior['bodies' if field == 'body' else field + 's'])
    metadata = dict(steering=STEER, ledger=LEDGER, review=REVIEW, expanded=KEYS,
                    union={key: len(values) for key, values in blocked.items()},
                    sha256=sha(encode({key: sorted(values) for key, values in blocked.items()})))
    return blocked, metadata


def release():
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    prior = parse(blob(SPLIT, 'graph/splitx/plan.json'))['panels']['gfx942']
    directory = DATA / 'inputs'
    images = {path.name: sha(path.read_bytes()) for path in directory.iterdir()}
    require(sha(encode(images)) == IMAGES and prior['images'].items() <= images.items(), 'release drift')
    source = verified(ROOT.parent / prior['logic'], BASE)
    require(sha(source) == prior['logic_sha256'], 'wrong shipped logic')
    _, states, exact = equality(source)
    logic = unique((tuple(shape), pair[0]) for shape, pair in exact)
    prefixes = read(directory / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib')
    inverse = read(directory / 'TensileLiteLibrary_lazy_gfx942_UidMapping.dat.zlib')
    table = read(directory / (prefixes[0] + '.dat.zlib'))
    matcher, = table['library']['rows']
    shapes = unique((tuple(item['key']), item['index']) for item in matcher['library']['table'])
    solutions = unique((row['index'], row) for row in table['solutions'])
    require(matcher['predicate']['type'] == 'EqualityMatching' and shapes == logic and len(shapes) == 230
            and solutions.keys() == states.keys() == set(range(175)), 'unmatched Equality table')
    bodies = abi(directory / (prefixes[0] + '.co'))
    require(set(bodies) == {item['kernelName'] for item in solutions.values()}, 'unbound ELF symbol')
    aliases, kernels = defaultdict(list), {}
    for index, record in solutions.items():
        size, original = record['sizeMapping'], states[index]
        recipe = dict(local_kernel(record), arch='gfx942')
        require(index == record['libraryLogicIndex'] == inverse[record['solutionUid']]
                and prefixes[max(start for start in prefixes if start <= index)] == prefixes[0]
                and original['SolutionUID'] == recipe['uid'] == uid_string(record['solutionUid'])
                and size['macroTile'] == [original['MacroTile0'], original['MacroTile1'], 1], 'UID or tile drift')
        for name in ('DepthU', 'GlobalSplitU', 'WorkGroupMapping', 'WorkGroupMappingXCC',
                     'WorkGroupMappingXCCGroup', 'StaggerU', 'StaggerUMapping'):
            value = 0 if name == 'StaggerUMapping' and not original['StaggerU'] else original[name]
            require(value == size[name[0].lower() + name[1:]], 'logic mismatch: ' + name)
        workers = prod(size['workGroup'])
        require(size['WavefrontSize'] == 64 and workers == 64 * size['waveNum'] and not size['adaptiveGemm']
                and recipe['transA'] == 'T' and recipe['transB'] == 'N' and not recipe['swizzleA']
                and not recipe['swizzleB'] and set(recipe['types'].values()) == {'BFloat16'}, 'not BF16 TN')
        body = bodies[record['kernelName']]
        supported = body['args_sha256'] == ARGS and body['packed'] == body['segment'] == 136
        kernels[index] = dict(recipe=recipe, threads=workers, mapping_sha256=sha(encode(size)),
                              abi=dict(body, supported=supported), internal=record['internalArgsSupport'],
                              adaptive_nt=size['adaptiveGemmNTAB'], local_split=size['LocalSplitU'])
        aliases[body['text_sha256']].append(dict(uid=recipe['uid'], index=index, symbol=recipe['symbol_sha256']))
    for kernel in kernels.values():
        kernel['aliases'] = aliases[kernel['abi']['text_sha256']]
    device = dict(logic=prior['logic'], logic_sha256=sha(source), revision=BASE, images=images,
                  libraries=prior['libraries'], kernels_sha256=sha(encode(kernels)), bodies=len(aliases),
                  symbols=len(bodies), solutions=len(kernels), problems=len(shapes))
    return shapes, kernels, device


def collision(row, kernel, blocked):
    return (any(row[key] in blocked[key] for key in ('body', 'problem', 'macro')) or
            any(str(numeric(alias['uid'])) in blocked['uid'] or alias['symbol'] in blocked['symbol']
                for alias in kernel['aliases']))


def eligible(shape, kernel, blocked):
    reason = gate(shape, kernel)
    if reason:
        return reason
    rows, cols, _, depth = shape
    if kernel['local_split'] != 1 or struct.pack('<f', depth / 1024)[:2] != bytes(2) or min(rows, cols) < 2:
        return 'not_exact_or_single_split'
    row = candidate(shape, kernel)
    row['cell'].update(dtype='bf16', dtypeB='bf16')
    row['macro'] = row['macro'].replace('|f16|', '|bf16|')
    row['id'] = 'ks-' + sha(('kstart|' + row['uid'] + '|' + row['problem']).encode())[:16]
    row['body'] = row.pop('text')
    if collision(row, kernel, blocked):
        return 'exposed'
    if row['starts'] < 2:
        return 'no_spread'
    return row


def pool():
    shapes, kernels, device = release()
    blocked, metadata = exclusions()
    rejected, accepted = Counter(), []
    for shape, index in shapes.items():
        row = eligible(shape, kernels[index], blocked)
        if isinstance(row, str):
            rejected[row] += 1
        else:
            accepted.append(row)
    require(len(accepted) + sum(rejected.values()) == len(shapes), 'unaccounted entries')
    metadata.update(rejected=dict(rejected), eligible=len(accepted))
    return sorted(accepted, key=lambda row: row['id']), kernels, device, metadata


def select(kind):
    require(kind in ('probe', 'panel'), 'unknown stage')
    rows, kernels, device, metadata = pool()
    counts = Counter(macro for macro, body in {(row['macro'], row['body']) for row in rows})
    chosen = []
    for row in rows:
        cell = row['cell']
        if counts[row['macro']] == 1 and cell['M'] > cell['MT0'] and cell['N'] > cell['MT1'] and not any(
                prev['body'] == row['body'] or prev['macro'] == row['macro'] for prev in chosen):
            chosen.append(row)
        if len(chosen) == 8:
            break
    require(len(chosen) == 8, 'need eight matched probe bodies')
    if kind == 'panel':
        reserved = chosen
        chosen = []
        for row in rows:
            if any(row['body'] == prev['body'] for prev in chosen):
                continue
            if any(row[key] == prev[key] for prev in reserved for key in FIELDS):
                continue
            aliases = kernels[row['index']]['aliases']
            require(all(alias[name] != earlier[name] for prev in reserved
                        for earlier in kernels[prev['index']]['aliases'] for alias in aliases
                        for name in ('uid', 'symbol', 'index')), 'probe alias in panel')
            chosen.append(row)
    for key in ('id', 'uid', 'symbol', 'index', 'body', 'problem'):
        require(len(chosen) == len({row[key] for row in chosen}), 'nonunique ' + key)
    selected = {row['uid']: kernels[row['index']] for row in chosen}
    build = device['libraries']['library/libhipblaslt.so']
    candidates = [dict({name: row[name] for name in ('id', 'arch', *FIELDS)}, build=build, declared_soft=[])
                  for row in chosen]
    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        checker = directory / 'exposure_ledger.py'
        checker.write_bytes(blob(STEER, 'tools/steer5/exposure_ledger.py'))
        (directory / 'keys').write_bytes(blob(STEER, 'graph/steer5/exposure-ledger.json'))
        (directory / 'candidates').write_bytes(encode(candidates))
        result = subprocess.check_output([sys.executable, '-B', checker, 'admit', directory / 'candidates',
                                          '--ledger', directory / 'keys', '--ledger-sha256', LEDGER,
                                          '--release', build], cwd=ROOT)
        metadata.update(checker=sha(checker.read_bytes()), admission=result.decode().splitlines()[0],
                        report_sha256=sha(result), candidates_sha256=sha(encode(candidates)))
    return chosen, selected, device, metadata, candidates


if __name__ == '__main__':
    require(sys.argv[1:] in ([], ['audit']), __doc__)
    if sys.argv[1:]:
        audit()
    entries, registry, manifest, provenance = pool()
    print(provenance['rejected'], len(entries), 'eligible;', len({row['body'] for row in entries}), 'bodies')
    print(Counter(row['macro'] for row in entries))
