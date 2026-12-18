#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.mixed plan|jobs x4ma [--write]."""

import argparse
from collections import Counter, defaultdict
from math import gcd, prod
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cover11 import proof, wire as typed
from detaxis.registry import HOST, LIBRARIES
from eval10.panel import strict
from graph_origami.evidence import ROOT, parse, require, sha
from perfwave9 import protocol, schedule
from perfwave9.panel import compact, save
from tcov11 import census, dense, equality, releases, serial


TYPED_VALIDATE = typed.validate


def extension(frame):
    names = {row['extension'] for row in frame['rows']}
    require(len(names) == 1 and names <= dense.TARGETS.keys(), 'mixed or unknown extension')
    name, = names
    require(all(row['release'] in dense.groups(name) for row in frame['rows']), 'release outside extension')
    return name


def abi(frame):
    return {'x4v': 'abi2v', 'x4p': 'abi4p', 'x4e': 'abi4m', 'x4m': 'abi4m'}[extension(frame)]


def transport(row):
    cell = row['cell']
    if row['extension'] == 'x4p':
        require(row['epilogue'] == 'plain' and cell['dtype'] == cell['dtypeB'] == row['out']
                and row['out'] in ('f16', 'bf16', 'f32'), 'incorrect plain ABI')
        return row
    pair = cell['dtype'] + '+' + cell['dtypeB']
    if row['extension'] != 'x4v':
        pair += ':' + row['epilogue']
    return dict(row, cell=dict(cell, dtype=pair))


def pack_input(frame):
    extension(frame)
    converted = dict(frame, rows=[transport(row) for row in frame['rows']])
    return ('\n'.join(protocol.inputs(converted, resolve=strict, strided=True)) + '\n').encode()


def command(row, ends, pairs):
    return schedule.command(transport(row), ends, pairs, strided=True)


def identity(row, kernel):
    cell, recipe, image = row['cell'], kernel['recipe'], kernel['abi']
    source = kernel['family'] + '/' + kernel['filename']
    require(dense.schedule(kernel, None) is None and row['logic_file'] == 'gfx942/' + source
            and all(row[field] == kernel[field] for field in ('release', 'out', 'extension', 'epilogue', 'scale_ab',
                                                              'scale_cd', 'bias', 'macro'))
            and all(row[field] == recipe[field] for field in ('uid', 'index')) and row['symbol'] == recipe['symbol_sha256']
            and row['body'] == image['body'] and row['code'] == image['code'], 'different serialized incumbent')
    types = recipe['types']
    require(cell['dtype'] == kernel['dtype'] == serial.TOKEN[types['a']]
            and cell['dtypeB'] == kernel['dtypeB'] == serial.TOKEN[types['b']]
            and row['out'] == serial.TOKEN[types['d']] and types['d'] == types['c'], 'unbound storage')
    if row['extension'] == 'x4p':
        transport(row)
        require(types['mi'] == ('XFloat32' if row['out'] == 'f32' else types['a'])
                and kernel['compute_inputs'] == [types['a'], types['b']] and kernel['family'] == 'Equality',
                'plain MAC contract')
    elif row['extension'] == 'x4m':
        require({cell['dtype'], cell['dtypeB']} == {'f16', 'fp8'} and row['out'] == 'f16'
                and types['mi'] == 'Half' and kernel['compute_inputs'] == ['Half', 'Half']
                and row['epilogue'] in ('plain', 'full'), 'mixed MAC contract')
    else:
        require(kernel['family'] == 'Equality' and cell['dtype'] == 'fp8' and cell['dtypeB'] in ('fp8', 'bf8')
                and types['mi'] == 'Float8_fnuz' and kernel['compute_inputs'] == [types['a'], types['b']]
                and (row['extension'] == 'x4v') == (row['epilogue'] == 'vector'), 'Equality MAC contract')
    fields, = [key for key, mode in dense.EPILOGUES.items() if mode == row['epilogue']]
    require((row['scale_ab'], row['bias']) == fields[:2] and row['scale_cd'] == (row['out'] == 'fp8'),
            'inconsistent epilogue')
    size = recipe['size']
    require(cell['batch'] == 1 and row['layout'] == recipe['transA'] + recipe['transB'] == cell['transA'] + cell['transB']
            and (cell['MT0'], cell['MT1'], cell['DU']) == (*size['macroTile'][:2], size['depthU'])
            and row['tiles'] == prod(-(-cell[axis] // cell[tile]) for axis, tile in [('M', 'MT0'), ('N', 'MT1')])
            and row['ga'] == size['globalAccumulation'] and row['natural'] == cell['GSU']
            and row['natural'] in ((1, 2) if row['ga'] == 2 else (1, 2, 4, 8))
            and row['parts'] == (2 if row['natural'] == 1 else 1), 'wrong geometry or split')
    shape = [cell[key] for key in ('M', 'N', 'batch', 'K')]
    require(row['problem'] == 'gfx942|' + '|'.join(map(str, [shape[0], shape[1], shape[3], shape[2]]))
            and all(shape != refused for refused, _ in kernel['refused']), 'refused exact key')


def validate(row, kernel, arm, item, main, post):
    if row['epilogue'] in ('full', 'vector'):
        return TYPED_VALIDATE(row, kernel, arm, item, main, post)
    cell = row['cell']
    rows, cols, depth = (cell[field] for field in 'MNK')
    parts = item['gsu']
    tiles = row['tiles']
    space = 4 * tiles * cell['MT0'] * cell['MT1'] * parts if parts > 1 else 0
    require(main['natural'] == row['natural'] and main['gsu'] == parts and main['space'] == space
            and main['width'] == kernel['threads'] and main['groups'] == tiles * parts and main['symbol'] == row['symbol']
            and bool(post) == (parts > 1 and row['ga'] == 2), 'main geometry or allocation')
    strides, alpha = [rows, rows * cols], 0x3f800000
    scales = [7, 0, 8, 0] if row['scale_ab'] else []
    bias = [5, 0] if row['bias'] else []
    words = [1, item['control'], item['traversal'], main['groups'], rows, cols, 1, depth, 1, 0, 2, 0,
             depth if row['layout'][0] == 'T' else rows, rows * depth,
             cols if row['layout'][1] == 'T' else depth, cols * depth, alpha, 0,
             4 if parts > 1 else 3, 0, 4 if post else 3, 0]
    words += strides * 2 + scales + (bias + [0, 0] if bias else [])
    words += ([3, 0, 6, 0, 0] if row['ga'] == 3 else []) + [0] * 8
    require(main['raw'] == words and len(words) * 4 == kernel['abi']['packed'], f"{row['id']} {arm} main packet")
    if post:
        span = 256 * (gcd(rows, 4) if rows * cols > 2048 else 1)
        expected = [3, 0, 4, 0, 3, 0] + bias + scales + [alpha, 0] + strides * 3
        expected += ([0] if bias else []) + [rows, cols, 1, parts] + [0] * (7 if bias else 6)
        require(post['natural'] == row['natural'] and post['gsu'] == parts and post['space'] == space
                and post['raw'] == expected and post['width'] == 256 and post['groups'] == -(-rows * cols // span),
                f"{row['id']} {arm} PostGSU packet")


def bind(frame, text):
    extension(frame)
    module = sys.modules[__name__]
    with patch.multiple(typed, extension=extension, identity=identity, validate=module.validate):
        return typed.bind(frame, text)


def receipt(frame, text, log):
    checks = Path(log).read_text().splitlines()
    require(len(checks) == 6 and all(len(bytes.fromhex(value)) == 32 for value in checks), 'build receipt')
    with TemporaryDirectory() as scratch:
        source = Path(scratch) / 'sources'
        subprocess.run([ROOT / 'tools/tcov11/prepare.sh', source, abi(frame)], check=True, stdout=subprocess.DEVNULL)
        require(checks[0] == sha((source / 'pack.cpp').read_bytes()) and checks[3] == sha((source / 'probe.cpp').read_bytes())
                and checks[2] == LIBRARIES['tensilelite/libtensilelite-host.so'], 'different build')
    selected = {row['release']: frame['releases'][row['release']]['images'] for row in frame['rows']}
    folders = {name: releases.folder(name) for name in selected}
    helpers = schedule.helpers(frame, text, releases=folders)
    return dict(host=HOST, libraries=LIBRARIES, hip=checks[5], pack=checks[1], pack_source=checks[0], probe=checks[4],
                probe_source=checks[3], packets_sha256=sha(text.encode()), releases=selected, helpers=helpers,
                input_sha256=sha(pack_input(frame)), probe_inputs=True)


def draw(tag):
    name = tag[:-1]
    selected, kernels, manifests = [], {}, {}
    files = dense.screen(dense.TARGETS[name])
    if name == 'x4p':
        protected = parse((census.OUT / 'x4p-screen.json').read_bytes())
        require(protected['schema'] == 'tcov11/proof-screen/1' and protected['files'].keys() == files.keys()
                and all(item['source'] == files[path]['source'] for path, item in protected['files'].items()),
                'different plain proof population')
        files = protected['files']
    fresh_problems = {item['problem'] for file in files.values() for item in file['witnesses']}
    fresh_bodies = {item['body'] for file in files.values() for item in file['witnesses']}
    for release, group in sorted(dense.groups(name).items()):
        images = {file.name: sha(file.read_bytes()) for file in sorted(dense.folder(release).iterdir())}
        tables = {}
        for job in dense.tables([release]):
            header, items, choices = dense.load(job)
            tables[job[2]] = header
            file = files[header['path']]
            if not file['fresh']:
                continue
            eligible = defaultdict(list)
            witnesses = {(item['index'], item['uid'], item['body'], item['problem']) for item in file['witnesses']}
            for shape, index in choices:
                kernel = items[index]
                if dense.schedule(kernel, None):
                    continue
                reason, row = dense.candidate(shape, kernel, defaultdict(set))
                if reason == 'eligible':
                    if name == 'x4p' and (index, row['uid'], row['body'], row['problem']) not in witnesses:
                        continue
                    score = (row['problem'] in fresh_problems, row['body'] in fresh_bodies, prod(shape), row['id'])
                    eligible[row['ga']].append((score, row))
            require(eligible, 'missing proof for fresh table')
            if name == 'x4p':
                require(sum(map(len, eligible.values())) == file['fresh'] == len(witnesses), 'plain witness drift')
            for mode in sorted(eligible):
                _, row = min(eligible[mode], key=lambda pair: pair[0])
                require(row['uid'] not in kernels, 'proof UID collision')
                row['id'] = 'proof11-' + sha(compact([row['logic_file'], row['uid'], row['problem']]))[:16]
                kernels[row['uid']] = items[row['index']]
                selected.append(row)
        require(len(tables) == len(group), 'incomplete release')
        manifests[release] = dict(images=images, tables=tables)
    require(selected and set(manifests) == {row['release'] for row in selected}, 'missing exposure')
    return dict(schema='cover11/proof/1', cohort=tag, releases=manifests, rows=selected, kernels=kernels,
                role='Public ABI specimens only; exclude every UID, symbol, body (both extents) and problem.')


def reciprocal(frame, raw):
    controls = {}
    executable = census.DATA / (extension(frame) + '-src/pack')
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        source = dense.folder(row['release']) / (kernel['table'] + '.dat.zlib')
        fresh, mirror = equality.pack(source, dict(frame, rows=[row]), executable, pack_input)
        require(fresh == b''.join(line for line in raw.splitlines(keepends=True) if line.split()[0] == row['id'].encode()),
                'selector or order changed packet')
        controls[row['id']] = dict(source=sha(source.read_bytes()), family=kernel['family'], control=mirror, both=sha(fresh))
    return controls


def cpu_pack(frame):
    with patch.multiple(proof, census=census, releases=releases, wire=sys.modules[__name__]):
        return proof.cpu_pack(frame)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['plan', 'jobs'])
    parser.add_argument('tag', choices=[name + 'a' for name in dense.TARGETS])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    require(Path('/dev/dxg').samefile('/dev/null'), 'masked CPU only')
    tag = args.tag
    frame = draw(tag)
    raw = cpu_pack(frame)
    packets = bind(frame, raw.decode())
    controls = reciprocal(frame, raw)
    for suffix, data in [('plan.json', compact(frame)), ('packets.tsv', raw), ('selector.json', compact(controls))]:
        save(census.OUT / (tag + '-' + suffix), data, args.write and args.step == 'plan')
    if args.step == 'plan':
        request = census.DATA / (tag + '.in')
        save(request, pack_input(frame), not request.exists())
    else:
        require(raw == (census.DATA / (tag + '.tsv')).read_bytes(), 'pool packer disagrees')
        with patch.object(proof, 'wire', sys.modules[__name__]):
            jobs = proof.jobs(frame, raw.decode(), census.DATA / ('pool-' + abi(frame) + '.log'))
        save(census.OUT / (tag + '-jobs.json'), compact(jobs), args.write)
        print('jobs', sha(compact(jobs)))
    print(sha(raw), len(packets), len(raw.splitlines()), Counter(row['epilogue'] for row in frame['rows']))


if __name__ == '__main__':
    main()
