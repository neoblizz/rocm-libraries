#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.followup REVISION x3f|x4t|x3s|x4e|x4m|x4p [--preview | --write]."""

import argparse
from functools import lru_cache
from importlib import import_module
from pathlib import Path
import re
import subprocess
import sys
from types import SimpleNamespace

from detaxis.registry import expand
from eval10 import library
from eval10.timed import blob
from eval11 import extensions as original, extent, registry
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import inventory
from perfwave9.panel import compact


XCOV, TCOV = 'codex-xcov11', 'codex-tcov11'
PANELS = {'x3f': 'L8', 'x3s': 'L9', 'x4t': 'L11', 'x4e': 'L12', 'x4m': 'L13', 'x4p': 'L14'}
DENSE = {'x4e', 'x4v', 'x4m', 'x4p'}
PUBLISHERS = {'x3f': XCOV, 'x3s': XCOV, 'x4t': TCOV, **dict.fromkeys(DENSE, TCOV)}
ABI = {'L8': 'abi3f', 'L9': 'abi3s', 'L11': 'abi1', 'L12': 'abi4m', 'L13': 'abi4m', 'L14': 'abi4p'}
FLOAT = 'b8f23a3e4153cc1f2498685944c410fe5d373c2e'
EXPLICIT = 'cb2a40d867c52d103ecc35e9afff287667842dfc'
SWIZZLE = '43385b99a053c0e9f1c13c03601c793737ab3251'
FNUZ = 'b66e8d87ce24a2bd7adad31d806cebc576930670'
JOINT = 'fc8b425a77e5e7af1281e03a4e924dbd5870121e'
PLAIN = ('f46f5153dcbfe6b9277d5f16aa7baa1334a26952', TCOV)
PLAIN_RELEASE = '32fc8d9e9ff81598f1eef4822aa20f5e773bc2c8'
PINS = {'x3f': FLOAT, 'x4t': EXPLICIT, 'x3s': SWIZZLE, 'x4e': JOINT, 'x4m': JOINT, 'x4p': PLAIN_RELEASE}
PACKED_A = ('d829640ce1fb1637dd7fff72440be490a04223fb', 'xcov11')
MIXED = ('74a16e03344ad7cd4e9bc134114acea61ae01337', TCOV)
EQUALITY = ('96884882354e33bce17dcd40ef191727790b7a32', TCOV)
PENDING = {'x4ma': MIXED, 'x4ea': EQUALITY, 'x4va': EQUALITY}
EXPOSED = {'x3f': {'x3sa': PACKED_A}, 'x4t': PENDING, 'x3s': PENDING, 'x4e': {'x4pa': PLAIN}, 'x4m': {'x4pa': PLAIN},
           'x4p': {}}


def sources(target):
    if target == 'x3f':
        return {'x3f': FLOAT, 'x4t': EXPLICIT}
    if target in DENSE:
        names = ['x4t', 'x4e', 'x4v', 'x4m'] + (['x4p'] if target == 'x4p' else [])
        return {'x3f': SWIZZLE, 'x3s': SWIZZLE, **dict.fromkeys(names, PINS[target])}
    return {'x3f': SWIZZLE, 'x3s': SWIZZLE, 'x4t': EXPLICIT}


@lru_cache(maxsize=None)
def api(owner, revision):
    require(owner in PUBLISHERS.values() and re.fullmatch('[0-9a-f]{40}', revision), 'pin a known extension')
    git('merge-base', '--is-ancestor', revision, 'origin/pt/' + owner)
    parent = original.api(original.GRADIENT)
    directory = Path(parent.source.name)
    package = owner.removeprefix('codex-')
    graph = owner if owner == TCOV else package
    source = directory / 'tools' / package
    require(not source.exists(), 'only one revision per builder in a draw')
    paths = ['tools/' + package, 'graph/' + graph]
    archive = subprocess.check_output(['git', 'archive', revision, '--', *paths], cwd=ROOT)
    subprocess.run(['tar', '-xf', '-'], cwd=directory, input=archive, check=True)
    sys.path.insert(0, str(directory / 'tools'))
    try:
        modules = [import_module(package + '.' + name) for name in ('census', 'inventory', 'releases', 'wire')]
        if (source / 'swizzle.py').is_file():
            import_module(package + '.swizzle')
    finally:
        sys.path.pop(0)
    require(all(Path(module.__file__).parent == source for module in modules), 'mixed release implementation')
    census, index, releases, wire = modules
    census.OUT = directory / 'graph' / graph
    census.OUTPUT = parent.census.OUTPUT
    if owner == TCOV:
        census.RESIDUAL = census.OUT / 'residual-census.json'
        wire.identity = parent.wire.identity
    wire.ROOT = directory
    return SimpleNamespace(revision=revision, source=parent.source, index=index, releases=releases, census=census,
                           wire=wire, package=package)


def interface_for(name, revision):
    interface = api(PUBLISHERS[name], revision)
    if name not in DENSE:
        return interface
    directory = Path(interface.source.name)
    dense, mixed = (import_module('tcov11.' + suffix) for suffix in ('dense', 'mixed'))
    require(all(Path(module.__file__).parent == directory / 'tools/tcov11' for module in (dense, mixed))
            and mixed.typed is original.api(original.GRADIENT).wire, 'unbound dense serializer')
    mixed.ROOT = directory
    return SimpleNamespace(**{**vars(interface), 'index': dense, 'releases': dense, 'wire': mixed})


def boundary(target):
    """Use all earlier pool registrations, not a guessed numeric range or unexposed draft."""
    names = git('ls-tree', '-r', '--name-only', 'HEAD', '--', 'polymorphic-tensile/graph/eval11').splitlines()
    panels = {Path(name).name.removesuffix('-plan.json').upper() for name in names if name.endswith('-plan.json')}
    panels.difference_update({'GF', 'W'})
    if target in panels:
        return list(registry.plan(target)[0]['history']['predecessors'])
    require(set(extent.PRIOR) <= panels and panels <= set(extent.PRIOR) | set(PANELS.values()), 'unknown predecessor')
    return sorted(panels - {'A'}, key=lambda name: int(name[1:]))


def provenance(interface, extension):
    package = interface.census.OUT.name
    return dict(revision=interface.revision, path=f'polymorphic-tensile/graph/{package}/{extension}-exclusions.json')


def check_trimmed(record, mapping):
    blocked = {mapping[body] for body in record['keys']['body']}
    require({body for body, code in mapping.items() if code in blocked} == set(record['keys']['body']),
            'proof closure misses a padding variant')
    expected = dict(keys=sorted(blocked), unpadded=len(set(mapping.values())), mapping_sha256=sha(compact(mapping)),
                    direct={case: mapping[row['body']] for case, row in record['proofs'].items()})
    require(record['trimmed'] == expected, 'unpadded proof boundary drift')


def verified_tables(interface, name, proofs, extents):
    local, kernels = {}, []
    for job in interface.index.tables(sorted(proofs.manifests)):
        group, folder, prefix = job
        header, items, _ = interface.index.load(job)
        require(header == proofs.manifests[group]['tables'][prefix], 'changed extension universe')
        if name in PUBLISHERS:
            entries = extent.inspect((folder / (prefix + '.co'), header['image'], header['bodies']))
            mapping = dict(entries)
            for item in items.values():
                abi = item['abi']
                require(mapping[abi['body']] == abi['code'], 'cached unpadded code mismatch')
            local.update(mapping)
        kernels.extend(original.aliases(items))
    if name in PUBLISHERS:
        ledger = parse((interface.census.OUT / (name + '-exclusions.json')).read_bytes())
        check_trimmed(ledger, local)
        for body, code in local.items():
            require(extents.setdefault(body, code) == code, 'conflicting extents')
    require(all(row['abi']['body'] in extents for row in kernels), 'unmapped release text')
    return kernels


def joint(blocked, kernels, extents):
    while True:
        expand(kernels, blocked)
        if not extent.close(blocked, extents):
            break
    return {extents[body] for body in blocked['body'] if body in extents}


def extra_proofs(blocked, extents, exposed):
    plans = {}
    for tag, (revision, package) in exposed.items():
        git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-' + package.removeprefix('codex-'))
        path = f'polymorphic-tensile/graph/{package}/{tag}-plan.json'
        raw = blob(revision, path)
        frame = parse(raw)
        require(frame['cohort'] == tag and frame['rows'], 'empty or unknown exposure')
        for row in frame['rows']:
            abi = frame['kernels'][row['uid']]['abi']
            require(abi['body'] == row['body'] and abi['code'] == row['code'] ==
                    extents.setdefault(row['body'], row['code']), 'unbound proof text')
        registry.include(blocked, frame['rows'])
        plans[tag] = dict(revision=revision, path=path, sha256=sha(raw), rows=len(frame['rows']))
    return plans


def closure(interfaces, sets, predecessors, exposed):
    blocked, digest = registry.history()
    first, a_digest = registry.plan('A', original.PRIOR)
    registry.include(blocked, first['rows'])
    signatures = {name: record.signature for name, record in sets.items()}
    previous = {}
    for group in predecessors:
        frame, plan_digest = registry.plan(group)
        if group in registry.REFUSED:
            record = registry.withdrawal(group, plan_digest)
            previous[group] = dict(plan=plan_digest, refusal=record['refusal'])
        else:
            gate = verified(registry.path(group, 'gate.json'), 'HEAD')
            require(set(parse(gate)['rows']) == {row['id'] for row in frame['rows']}, 'ungated predecessor')
            previous[group] = dict(plan=plan_digest, gate=sha(gate))
        earlier = frame['history']
        require(signatures[frame.get('extension', 'x1')] == earlier['proof_ledger_sha256']
                and all(signatures[name] == value for name, value in earlier.get('proof_ledgers', {}).items()),
                'changed prior exposure ledger')
        registry.crosscheck(blocked, frame['rows'])
        registry.include(blocked, frame['rows'])
    for proofs in sets.values():
        registry.include(blocked, proofs.rows)
    extents = extent.mapping()
    extra = extra_proofs(blocked, extents, exposed)
    before = {key: len(values) for key, values in blocked.items()}
    pool = []
    for job in inventory.tables(library.RELEASES):
        header, items, _ = library.source(job)
        require(header == first['releases'][job[0]]['tables'][job[2]], 'changed A universe')
        pool.extend(original.aliases(items))
    for name, proofs in sets.items():
        incremental = verified_tables(interfaces[name], name, proofs, extents)
        proof_only = {key: set() for key in registry.FIELDS}
        registry.include(proof_only, proofs.rows)
        expand(incremental, proof_only)
        require({key: sorted(proof_only[key]) for key in proofs.keys} == proofs.keys, 'proof closure drift')
        pool.extend(incremental)
    codes = joint(blocked, pool, extents)
    history = dict(registry_sha256=digest, a_plan_sha256=a_digest, predecessors=previous,
                   proof_rows=sum(len(proofs.rows) for proofs in sets.values()) + sum(row['rows'] for row in extra.values()),
                   extra_proofs=extra, before_closure=before,
                   after_closure={key: len(values) for key, values in blocked.items()},
                   closure_sha256=sha(compact(registry.ordered(blocked))), alias_entries=len(pool),
                   proof_sources={name: provenance(interface, name) for name, interface in interfaces.items()},
                   trimmed=dict(count=len(codes), sha256=sha(compact(sorted(codes))), mapping_sha256=sha(compact(extents))),
                   proof_ledgers=signatures)
    return blocked, history, codes


def material(revision, target):
    parent = original.api(original.GRADIENT)
    predecessors = boundary(PANELS[target])
    interfaces = dict.fromkeys(original.EXTENSIONS, parent)
    sets = original.proof_sets(parent, original.EXTENSIONS, False)
    for name, pin in sources(target).items():
        interface = interface_for(name, pin)
        interfaces[name] = interface
        sets.update(original.proof_sets(interface, [name], False))
    new = interfaces[target]
    require(new.revision == revision, 'different interface pin')
    blocked, history, codes = closure(interfaces, sets, predecessors, EXPOSED[target])
    return new, sets, blocked, history, codes


def trimmed_scan(rows, codes):
    selected = {row['code'] for row in rows}
    require(len(selected) == len(rows) and not selected & codes, 'reused unpadded body')
    return dict(hits=0, bodies=len(selected), selected_sha256=sha(compact(sorted(selected))))


def draw(revision, extension):
    require(PINS.get(extension) == revision, 'need a published proof and price pin')
    interface, sets, blocked, history, codes = material(revision, extension)
    target = sets[extension]
    group = PANELS[extension]
    number = int(group[1:])
    history['proof_ledger_sha256'] = target.signature
    frame, kernels, screen = original.select(interface, sets, target, blocked, history, group, 9421100 + number)
    rows = frame['rows']
    history['trimmed'].update(trimmed_scan(rows, codes))
    require(interface.wire.abi(frame) == ABI[group] and rows and
            (extension in DENSE or any(row['ga'] == 3 for row in rows)), 'missing ABI or primary')
    module = {'x4m': 'tariff', 'x4e': 'tariff', 'x4p': 'plain'}.get(extension, 'price')
    definition = f'polymorphic-tensile/tools/{interface.package}/{module}.py'
    frame.update(extension=extension, abi=ABI[group], forecasts={PUBLISHERS[extension]: 'all'},
                 prerequisite=dict(price_definition=revision, price_sha256=sha(blob(revision, definition))),
                 primary=dict(seed=11000 + number, draws=10000, GA3=['Fp', 'zero']),
                 secondary=['all methods vs zero', 'GA2: F2+GA3 minus F0 and zero overall and by direction',
                            'GA x direction', 'dtype triple', 'ScaleCD', 'layout', 'size_class', 'macro_class'])
    if group == 'L8':
        require(target.ready == {'Single'} and len(target.rows) == 4 and len(screen['files']) == 4 and all(
            row['cell']['dtype'] == row['cell']['dtypeB'] == row['out'] == 'f32' and not row['swizzle'] and
            kernels[row['uid']]['recipe']['size']['matrixInstruction'] == [16, 16, 4, 1] for row in rows),
            'X3f requires native Float, not XFloat32')
    if group == 'L9':
        require('L11' in history['predecessors'] and len(target.ready) == len(target.rows) == len(screen['files']) == 8
                and all(row['layout'] == 'TN' and row['swizzle'] == 'A' and row['cell']['dtype'] == row['cell']['dtypeB']
                        and row['cell']['dtype'] in ('bf16', 'f16', 'fp8') for row in rows), 'not X12 packed A')
    if group in ('L11', 'L12'):
        frame['calibration'] = parse(verified(registry.path('L4', 'plan.json'), '21be7868633'))['calibration']
    if group == 'L11':
        require('L8' in history['predecessors'] and target.ready == {'TypeTNExplicit'} and len(target.rows) == 1
                and len(screen['files']) == 1 and all((row['cell']['dtype'], row['cell']['dtypeB'], row['out'],
                    row['layout']) == ('fp8', 'bf8', 'bf16', 'TN') for row in rows), 'not T2a.2 explicit TN')
        frame['primary']['GA3'] = ['Fp8', 'zero']
        frame['secondary'].extend(['GA2 split->1: Fp8 minus F0', 'GA2 1->2: F2+GA3 minus Fp8'])
    if group == 'L12':
        require(blob(revision, definition) == blob(FNUZ, definition) and all(sets[name].signature == sha(blob(
                FNUZ, history['proof_sources'][name]['path'])) for name in ('x4e', 'x4v')), 'changed E1.5 contract')
        require({'L9', 'L11'} <= history['predecessors'].keys() and len(target.rows) == 10
                and len(sets['x4v'].rows) == 1 and all(row['logic_file'].startswith('gfx942/Equality/')
                and row['extension'] == 'x4e' and row['epilogue'] in ('full', 'ab', 'bias', 'plain')
                and (row['ga'], row['natural'], row['parts']) == (2, 1, 2) for row in rows), 'not S17 Equality')
        frame['primary'] = dict(seed=11012, draws=10000, GA2=['F2+GA3', 'F0'])
        frame['secondary'] = ['GA2 1->2: F2+GA3 minus Fp8', 'GA2 1->2: F0 minus zero', 'all methods vs zero',
                              'dtype triple', 'ScaleCD', 'layout', 'size_class', 'macro_class']
    if group in ('L13', 'L14'):
        from eval11 import multiples

        require(not multiples.scan(frame, interface)['refused'], 'D27: dimension multiple violation')
    if group == 'L13':
        require('L12' in history['predecessors'] and all(row['extension'] == 'x4m'
                and (row['ga'], row['natural'], row['parts']) == (2, 1, 2)
                and kernels[row['uid']]['compute_inputs'] == ['Half', 'Half']
                and kernels[row['uid']]['recipe']['size']['matrixInstruction'] == [16, 16, 16, 1]
                for row in rows), 'D26: not mixed Half MAC GA2 additions')
        frame['primary'] = dict(seed=11013, draws=10000, GA2=['F2+GA3', 'F0'])
        frame['secondary'] = ['GA2 1->2: F2+GA3 minus zero', 'GA2 1->2: F2+GA3 minus Fp', 'GA2 1->2: F0 minus zero',
                              'all methods vs zero', 'dtype triple', 'ScaleCD', 'layout', 'size_class', 'macro_class']
    if group == 'L14':
        expected = parse((interface.census.OUT / 'x4p-fresh.json').read_bytes())
        joint = expected['joint']
        supply = expected['classes']['x4p']
        require({'L12', 'L13'} <= history['predecessors'].keys() and len(target.rows) == 13 and not joint['pending']
                and joint['sha256'] == history['closure_sha256'] and joint['trimmed_sha256'] == history['trimmed']['sha256']
                and joint['mapping_sha256'] == history['trimmed']['mapping_sha256']
                and screen['reasons']['eligible'] == supply['totals']['eligible'] and all(
                    item['by_stratum'] == supply['files'][name]['by_stratum'] for name, item in screen['files'].items()),
                'D27a: changed plain population')
        mac = {'f32': 'XFloat32', 'f16': 'Half', 'bf16': 'BFloat16'}
        require(all(row['extension'] == 'x4p' and row['epilogue'] == 'plain' and row['logic_file'].startswith(
                    'gfx942/Equality/') and row['cell']['dtype'] == row['cell']['dtypeB'] == row['out']
                    and kernels[row['uid']]['recipe']['types']['mi'] == mac[row['out']] for row in rows),
                'D27a: mixed storage, missing XF32 or non-plain epilogue')
        primary = {row['code'] for row in rows if row['ga'] == 3}
        require(primary, 'D27a: no GA3 supply')
        frame['descriptive_only'] = len(primary) < 20
        frame['secondary'] = ['GA2: F2+GA3 minus F0', 'GA2: F2+GA3 minus zero', 'all methods vs zero',
                              'GA x direction', 'dtype triple', 'ScaleCD', 'layout', 'size_class', 'macro_class']
    return frame, kernels, screen


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('target', choices=PANELS)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--write', action='store_true')
    action.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    frame, kernels, screen = draw(git('rev-parse', args.revision + '^{commit}'), args.target)
    print(frame['history']['closure_sha256'], frame['history']['after_closure'], frame['history']['trimmed'])
    print({key: value for key, value in screen.items() if key not in ('files', 'reasons')})
    print(len(kernels), 'kernels', len(compact(kernels)), 'bytes,', len(screen['files']), 'files,',
          sum(screen['reasons'].values()), 'keys')
    if not args.preview:
        registry.publish(frame, kernels, screen, args.write)
