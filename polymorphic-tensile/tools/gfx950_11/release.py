#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx950_11.release build-NN|aliases [--write --ledger]"""

import argparse
from collections import Counter
from math import prod
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from codex_review_library import LLVM, unbundle
from cover11 import inventory, wire
from gfx950_11 import census, pack
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, unique
from graph_origami.panel import local_kernel, uid_string
from perfwave9 import panel, protocol
from perfwave9.panel import compact
from split8.screen import exact_keys
from steer8.regime import structural
from usotail.registry import object_table


STACK = '18690473d08b6db1a447c3fd026b179f5013c3af'
EXPOSURE = census.OUT / 'exposed.json'
ALIASES = census.OUT / 'aliases.json'
PLAN = census.OUT / 'packets.json'
BUILD = census.OUT / 'build.json'


def digests(path):
    rows = unique((name, digest) for digest, name in (line.split('  ', 1) for line in path.read_text().splitlines()))
    require(all(re.fullmatch('[a-f0-9]{64}', value) and re.fullmatch('[A-Za-z0-9_+./-]+', key)
                and '..' not in key and not key.startswith('/') for key, value in rows.items()), 'invalid manifest')
    return rows


def verify_build(output, reservation):
    require((output / 'result').read_text().strip() == '0', 'incomplete job')
    files = digests(output / 'files.sha256')
    for name, digest in files.items():
        require(sha((output / name).read_bytes()) == digest, 'transferred file changed: ' + name)
    commit = (output / 'tools.commit').read_text().strip()
    stack = (output / 'stack.commit').read_text().strip()
    require(stack == STACK and git('rev-parse', commit) == commit and
            (output / 'filter').read_text().strip() + '.yaml' == 'gfx950/' + reservation['source'], 'different build')
    sources = digests(output / 'SHA256SUMS')
    require(sources['logic.yaml'] == reservation['source_sha256'] and
            parse((output / 'reserved.json').read_bytes()) == reservation, 'not reserved file')
    for name in ('build.sh', 'pack.py'):
        raw = subprocess.check_output(['git', 'show', commit + ':polymorphic-tensile/tools/gfx950_11/' + name])
        require(sha(raw) == sources[name], 'unbound build tool')
    for name in ('pack.sh', 'pack.cpp', 'probe.cpp', 'tools.commit', 'stack.commit', 'filter', 'DEPS', 'reserved.json'):
        require(sha((output / name).read_bytes()) == sources[name], 'unbound source: ' + name)
    objects = digests(output / 'objects.sha256')
    for name in ('pack', 'probe') if 'probe' in objects else ('pack',):
        require(sha((output / name).read_bytes()) == objects[name], 'unbound executable')
    require({key.removeprefix('tables/') for key in files if key.startswith('tables/')} ==
            {path.name for path in (output / 'tables').iterdir()}, 'different release manifest')
    versions = (output / 'versions').read_text()
    versions = {tool: re.search(label + r' ([0-9.]+(?:git)?)', versions)[1]
                for tool, label in [('python', 'Python'), ('cmake', 'cmake version'), ('compiler', 'AMD clang version')]}
    node = (output / 'node.sha256').read_text().strip()
    require(re.fullmatch('[a-f0-9]{64}', node), 'missing masked node binding')
    return dict(schema='gfx950-11/build/1', stack=stack, tools=commit, versions=versions, node_sha256=node,
                arch='gfx950', cpu_only=True, files=files, sources=sources, objects=objects,
                dependencies=digests(output / 'DEPS'))


def table(output, reservation):
    directory = output / 'tables'
    prefix, = pack.read(directory / 'TensileLiteLibrary_lazy_gfx950_Mapping.dat.zlib').values()
    inverse = pack.read(directory / 'TensileLiteLibrary_lazy_gfx950_UidMapping.dat.zlib')
    release = pack.read(directory / (prefix + '.dat.zlib'))
    matcher, = release['library']['rows']
    require(matcher['predicate']['type'] == 'GridBasedMatching', 'not GridBased')
    records = unique((item['index'], item) for item in release['solutions'])
    raw = (census.BASE / reservation['source']).read_bytes()
    require(sha(raw) == reservation['source_sha256'], 'logic change')
    states, picks = exact_keys(raw, records, matcher['library']['table'])
    require(len(picks) == len(reservation['identities']), 'key count drift')
    image = directory / (prefix + '.co')
    bodies = object_table(image, 'gfx950')
    require({item['kernelName'] for item in records.values()} == bodies.keys(), 'main ELF mismatch')
    kernels, identities = {}, []
    for index, item in sorted(records.items()):
        state, size = states[item['libraryLogicIndex']], item['sizeMapping']
        uid = uid_string(item['solutionUid'])
        require(inverse[pack.numeric(uid)] == index and uid == state['SolutionUID'] and
                size['macroTile'] == [state['MacroTile0'], state['MacroTile1'], 1] and
                size['depthU'] == state['DepthU'] and size['globalSplitU'] == state['GlobalSplitU'] and
                size['workGroupMapping'] == state['WorkGroupMapping'], 'incumbent changed')
        left, right, dest = inventory.types(item['problemType'], 'x2g')
        recipe = dict(local_kernel(item), arch='gfx950')
        abi = bodies[item['kernelName']]
        problems = sorted(row['problem'] for row in reservation['identities'] if row['uid'] == uid)
        require(problems == sorted(f'gfx950|{rows}|{cols}|{depth}|{batch}' for (rows, cols, batch, depth), pick
                                   in picks.items() if pick == index), 'wrong source key')
        identities.append(dict(uid=uid, numeric_uid=str(item['solutionUid']), index=index,
                               logic_index=item['libraryLogicIndex'], body=abi['body'], symbol=recipe['symbol_sha256'],
                               problems=problems, code_object=sha(image.read_bytes())))
        limits = [pred['value'] for pred in item['problemPredicate']['value'] if pred['type'] == 'GlobalSplitUCheckMinK']
        kernels[uid] = dict(recipe=recipe, abi=abi, release='GradB', table=prefix, static=True, dtype=left,
                            dtypeB=right, out=dest, internal=item['internalArgsSupport'], threads=prod(size['workGroup']),
                            mapping_sha256=sha(encode(size)), adaptive_nt=size['adaptiveGemmNTAB'],
                            sync_per_wg=size['synchronizerSizePerWG'], scale_ab=item['problemType']['useScaleAB'],
                            scale_cd=item['problemType']['useScaleCD'], gradient='B',
                            bias_workspace=size['workspaceSizePerElemBias'], limits=limits)
    require(len(kernels) == len(records) == len(states), 'duplicate or absent solution')
    return kernels, identities


def row_for(source, kernel):
    _, rows, cols, depth, batch = source['problem'].split('|')
    rows, cols, depth, batch = map(int, (rows, cols, depth, batch))
    info, recipe = panel.regime(kernel), kernel['recipe']
    geometry = structural(info, rows, cols, depth, batch, cus=256)
    require(info['gsu'] == geometry['gsu'] == batch == 1 and info['ga'] == 2 and min(rows, cols, depth) > 1,
            'not a GA2 addition')
    cell = dict(arch='gfx950', M=rows, N=cols, K=depth, batch=batch, dtype='bf16', dtypeB='bf16',
                transA='N', transB='T', MT0=info['mt0'], MT1=info['mt1'], DU=info['du'], GSU=1, layoutA='natural')
    return dict(id='p5-' + str(source['logic_index']), arch='gfx950', release=kernel['release'], index=recipe['index'],
                uid=source['uid'], symbol=recipe['symbol_sha256'], body=kernel['abi']['body'], cell=cell,
                out='bf16', layout='NT', problem=source['problem'], tiles=geometry['tiles0'] * geometry['tiles1'],
                parts=2, natural=1, ga=2, starts=geometry['starts'], gradient='B', bias_bytes=2 * cols,
                bias_workspace=8 * cols, scale_ab='', scale_cd=False)


def bind(rows, kernels, text):
    launches = protocol.packets(text)
    result = {}
    for row in rows:
        kernel = kernels[row['uid']]
        wire.identity(row, kernel)
        require(kernel['recipe']['size']['workGroupMappingXCCGroup'] == -1 and row['id'] not in result,
                'nondefault XCC group or duplicate')
        arms = wire.strict(row, kernel)
        for arm, item in arms.items():
            require(item['traversal'] >> 22 == 304, 'XCC packing reference changed')
            item['traversal'] = (item['traversal'] & ((1 << 22) - 1)) | (256 << 22)
            main = launches.pop((row['id'], arm, 0))
            post = launches.pop((row['id'], arm, 1), None)
            wire.validate(row, kernel, arm, item, main, post)
            item['launches'] = [main, post] if post else [main]
        result[row['id']] = arms
    require(not launches and len(result) == 3, 'unplanned or absent control')
    return result


def helpers(directory, text):
    packed = {fields[8] for fields in map(str.split, text.splitlines()) if fields[4] == '1'}
    image, = directory.glob('Kernels.so-*-gfx950.hsaco')
    notes = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', image], text=True)
    symbols = Counter(line.split()[-1] for line in notes.splitlines() if line.strip().startswith('.name:'))
    require(all(symbols[name] == 1 for name in packed), 'unbound helper')
    return dict(image=sha(image.read_bytes()), symbols=sorted(sha(name.encode()) for name in packed))


def artifacts(output):
    reservation = parse(census.RESERVED.read_bytes())
    build = verify_build(output, reservation)
    kernels, identities = table(output, reservation)
    rows = [row_for(entry, kernels[entry['uid']]) for entry in reservation['identities'] if entry['control']]
    frame = dict(schema='gfx950-11/packets/1', rows=rows, kernels={row['uid']: kernels[row['uid']] for row in rows})
    require(wire.pack_input(frame) == (output / 'inputs.txt').read_bytes(), 'changed serialized inputs')
    text = (output / 'packets.txt').read_text()
    frame['packets'] = bind(rows, kernels, text)
    frame['helpers'] = helpers(output / 'tables', text)
    exposure = dict(schema='gfx950-11/exposed/1', source=reservation['source'], identities=identities,
                    exclude='whole file; union UID, symbol, body aliases to fixed point and all problem keys',
                    packets=sha(compact(frame)), build=sha(compact(build)))
    return build, exposure, frame


def aliases():
    """Join both exposed ELF images to their P2 identities, without changing the frozen records."""
    from gfx950_11 import sk_packets

    records, sources = {}, {}
    for job, path in (('build-03', EXPOSURE), ('ga4-01', sk_packets.EXPOSURE)):
        image, = (census.DATA / 'jobs' / job / 'out/tables').glob('*.co')
        digest = sha(image.read_bytes())
        sources[path.name] = sha(path.read_bytes())
        exposed = unique((item['symbol'], item) for item in parse(path.read_bytes())['identities'])
        with TemporaryDirectory() as folder:
            bodies = unbundle(image, 950, Path(folder))
        for name, content in bodies.items():
            symbol = sha(name.encode())
            item = exposed.pop(symbol)
            body = sha(content)
            require(content and item['body'] == body and item['code_object'] == digest and body not in records,
                    'image or body drift')
            code = content.rstrip(b'\0')
            records[body] = dict(code=sha(code), symbol=symbol, numeric_uid=item['numeric_uid'],
                                 trailing_zeros=len(content) - len(code))
        require(not exposed, 'missing exposed body')
    return dict(schema='gfx950-11/aliases/1', sources=sources, by_body=records,
                scope='Main exclusions: union on any UID, symbol, full body or zero-trimmed code to fixed point.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    if args.job == 'aliases':
        result = aliases()
        panel.save(ALIASES, encode(result), args.write)
        print(sha(ALIASES.read_bytes()), len(result['by_body']), 'main exposure aliases')
        if args.ledger:
            census.ledger('aliases', ALIASES, 'Both releases, full and zero-trimmed main code hashes')
        return
    require(re.fullmatch('build-[0-9]{2}', args.job), 'not a filtered build')
    products = artifacts(census.DATA / 'jobs' / args.job / 'out')
    for path, value in zip((BUILD, EXPOSURE, PLAN), products):
        panel.save(path, compact(value), args.write)
        print(path.relative_to(ROOT), sha(path.read_bytes()))
    if args.ledger:
        census.ledger('packets', PLAN, 'GA2 exposed CPU serialization; no GPU dispatch')


if __name__ == '__main__':
    main()
