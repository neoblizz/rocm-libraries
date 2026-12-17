#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m underfill.inventory [--write]. CPU only."""

import argparse
from collections import Counter, defaultdict
from math import prod
from pathlib import Path
import subprocess
import sys

from codex_mech_local import BUILD, LIB, SOLUTION
from codex_review_library import LLVM, read
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from graph_origami.fresh import equality
from graph_origami.panel import LOGIC, local_kernel, uid_string
from splitcost.inventory import HOST, LOCAL, PRIMARY, compatible, problem_key
from usotail.registry import object_table


BASE = '6cec8bbf141795f115aba95fe9242cb18c6d28be'
STEER = '22a3ab2d44c72876efebaf25647b0558e3a4434b'
LEDGER = 'd8415bec0cb5d692ff89814706ae48cc2b6ab530e6205702e3abdcf9db624907'
REVIEW = 'fc76670b8bee36f862407cda23c8be146f1bc97a'
UNION = '19318384db226ecd8f5f02444ac3752aedc9c4ea69e2338db5419f583628bea3'
OUT = ROOT / 'graph/underfill'
DATA = Path.home() / 'pt-data/codex-underfill'
LIBRARY = {LOCAL: LIB, PRIMARY: DATA / 'device/Tensile/library/gfx942'}
RUNTIME = {LOCAL: BUILD, PRIMARY: DATA.parent / 'codex-splitcost/runtime/build-gfx942'}
FAMILY = {LOCAL: 'gfx1201/GridBased/gfx1201_Cijk_Alik_Bjlk_BBS_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml',
          PRIMARY: 'aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_HHS_BH_UserArgs.yaml'}
PREFIX = {LOCAL: SOLUTION.replace('HH', 'BB').replace('Bljk', 'Bjlk'),
          PRIMARY: 'TensileLibrary_HH_HH_Type_HH_HPA_Contraction_l_Ailk_Bljk_Cijk_Dijk_gfx942'}
POST = {LOCAL: 'Cijk_SB_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU2_VW4',
        PRIMARY: 'Cijk_SH_PostGSU2_VW4'}
DTYPE = {LOCAL: 'bf16', PRIMARY: 'f16'}
LAYOUT = {LOCAL: 'TT', PRIMARY: 'NN'}
ARCHES = (LOCAL, PRIMARY)


def blob(pin, path):
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{path}'], cwd=ROOT)


def exclusions():
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    git('merge-base', '--is-ancestor', STEER, 'origin/pt/graph-steer-7')
    git('merge-base', '--is-ancestor', REVIEW, 'origin/pt/codex-review-8')
    raw = blob(STEER, 'graph/steer7/exposure-ledger.json')
    require(sha(raw) == LEDGER, 'wrong ledger 7')
    audit = subprocess.check_output([sys.executable, '-B', '-', '--keys'], cwd=ROOT,
                                    input=blob(REVIEW, 'tools/codex_review_exposure8.py'))
    require(sha(audit) == UNION, 'wrong review keys')
    keys = {field: set(items) for field, items in parse(audit).items()}
    ledger = parse(raw)['keys']
    for field in tuple(keys):
        union = set().union(*(tier[field] for tier in ledger.values()))
        if field == 'uid':
            union = {uid_string(int(value)) for value in union}
        if field == 'index':
            require(union >= {'|'.join(value.split('|')[::2]) for value in keys[field]
                              if value.startswith(LOCAL + '|')}, 'local mapping drift')
            keys['local_index'] = union
        else:
            require(union >= keys[field], 'missing review keys: ' + field)
            keys[field] = union
    keys['macro'] = {value.replace('|BBS|', '|bf16|').replace('|HHS|', '|f16|') for value in keys['macro']}
    return keys


def exposed(arch, mapping, alias, keys):
    return (any(alias[field] in keys[field] for field in ('uid', 'symbol', 'body', 'macro'))
            or f"{arch}|{alias['index']}" in keys['local_index']
            or f"{arch}|{mapping}|{alias['index']}" in keys['index'])


def release(arch, keys):
    folder, prefix = LIBRARY[arch], PREFIX[arch]
    raw = verified(LOGIC / FAMILY[arch], BASE)
    problem, states, exact = equality(raw)
    logic = unique((tuple(shape[:4]), entry[0]) for shape, entry in exact)
    files = [prefix + '.co', prefix + '.dat.zlib', f'TensileLiteLibrary_lazy_{arch}_Mapping.dat.zlib',
             f'TensileLiteLibrary_lazy_{arch}_UidMapping.dat.zlib', f'TensileLibrary_lazy_{arch}.dat.zlib',
             f'Kernels.so-000-{arch}.hsaco']
    images = {name: sha((folder / name).read_bytes()) for name in files}
    libraries = {name: sha((RUNTIME[arch] / name).read_bytes()) for name in HOST}
    require(libraries == parse(verified('graph/splitcost/runtime.json', BASE))['libraries'][arch], 'host drift')
    table, lookup, inverse = (read(folder / name) for name in files[1:4])
    matcher, = table['library']['rows']
    choices = unique((tuple(item['key']), item['index']) for item in matcher['library']['table'])
    local = arch == LOCAL
    require(matcher['predicate']['type'] == ('GridBasedMatching' if local else 'EqualityMatching')
            and logic.keys() == choices.keys() and len(choices) == (7000 if local else 110)
            and problem['DataType'] == problem['DestDataType'] == (7 if local else 4), 'unexpected family')
    records = unique((record['index'], record) for record in table['solutions'])
    symbols = object_table(folder / files[0], arch)
    require(len(records) == len(states) and {row['kernelName'] for row in records.values()} == symbols.keys()
            and {row['libraryLogicIndex'] for row in records.values()} == states.keys(), 'unbound release')
    anchors = defaultdict(list)
    for shape, index in choices.items():
        require(len(shape) == 4 and type(index) is int and records[index]['libraryLogicIndex'] == logic[shape],
                'wrong ExactLogic pick')
        if shape[2] == 1 and problem_key(arch, shape) not in keys['problem']:
            anchors[index].append(list(shape))
    groups, available = defaultdict(list), {}
    for index, record in sorted(records.items()):
        size, state = record['sizeMapping'], states[record['libraryLogicIndex']]
        recipe = local_kernel(record) | dict(arch=arch)
        abi = symbols[record['kernelName']]
        require(type(index) is int and index >= 0 and inverse[record['solutionUid']] == index
                and lookup[max(key for key in lookup if key <= index)] == prefix
                and recipe['uid'] == uid_string(record['solutionUid']) == state['SolutionUID']
                and size['macroTile'] == [state['MacroTile0'], state['MacroTile1'], 1]
                and size['depthU'] == state['DepthU'] and size['globalSplitU'] == state['GlobalSplitU']
                and size['workGroupMapping'] == state['WorkGroupMapping']
                and size['staggerU'] == state['StaggerU']
                and size['staggerUMapping'] == (state['StaggerUMapping'] if state['StaggerU'] else 0)
                and prod(size['workGroup']) == size['waveNum'] * size['WavefrontSize']
                and recipe['transA'] + recipe['transB'] == LAYOUT[arch]
                and set(recipe['types'].values()) == {'BFloat16' if local else 'Half'}
                and not recipe['swizzleA'] and not recipe['swizzleB']
                and 0 <= abi['segment'] - abi['packed'] < 8, 'incorrect serialized identity or ABI')
        macro = '|'.join(map(str, (arch, DTYPE[arch], *size['macroTile'][:2], size['depthU'])))
        groups[abi['body']].append(dict(uid=recipe['uid'], index=index, symbol=recipe['symbol_sha256'],
                                        macro=macro, body=abi['body']))
        if compatible(arch, record) and anchors[index]:
            available[recipe['uid']] = dict(recipe=recipe, abi=abi | dict(text_sha256=abi['body']),
                                            layout=LAYOUT[arch], macro=macro, logic_index=record['libraryLogicIndex'],
                                            threads=prod(size['workGroup']), mapping_sha256=sha(encode(size)),
                                            internal_args=record['internalArgsSupport'], anchors=sorted(anchors[index]))
    metadata = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', folder / files[-1]], text=True)
    for parts in (2, 4):
        post = POST[arch].replace('PostGSU2_', f'PostGSU{parts}_')
        require(sum(line.split() == ['.name:', post] for line in metadata.splitlines()) == 1, 'missing post')
    mapping = images[files[3]]
    usable = {}
    for uid, kernel in available.items():
        aliases = groups[kernel['abi']['body']]
        require(aliases and all(alias['macro'] == kernel['macro'] for alias in aliases), 'bad text crosswalk')
        if not any(exposed(arch, mapping, alias, keys) for alias in aliases):
            usable[uid] = kernel | dict(aliases=aliases)
    counts = dict(records=len(records), texts=len(groups), keys=len(choices), anchored=len(available),
                  fresh=len(usable), bodies=len({item['abi']['body'] for item in usable.values()}),
                  shapes=len({item['macro'] for item in usable.values()}))
    report = dict(family=FAMILY[arch], logic_sha256=sha(raw), images=images, libraries=libraries,
                  crosswalk_sha256=sha(encode(groups)), post=POST[arch], counts=counts)
    return report, usable, {problem_key(arch, shape) for shape in choices}


def inventory():
    keys = exclusions()
    releases, available, forbidden = {}, {}, set(keys['problem'])
    for arch in ARCHES:
        releases[arch], available[arch], shipped = release(arch, keys)
        forbidden.update(shipped)
        print(arch, releases[arch]['counts'], Counter(item['macro'] for item in available[arch].values()))
    summary = dict(schema='underfill/inventory/1', base=BASE, steer=STEER, ledger_sha256=LEDGER,
                   review=REVIEW, keys_sha256=UNION, releases=releases, pool_sha256=sha(encode(available)))
    return summary, available, forbidden


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    publish(OUT / 'inventory.json', encode(inventory()[0]), options.write)
