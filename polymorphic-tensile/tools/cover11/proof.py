#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -m cover11.proof plan|jobs x1a [--only TypeH] [--write]."""

import argparse
from collections import Counter, defaultdict
from math import prod
import os
import re
import subprocess

from cover11 import census, inventory, releases, wire
from graph_origami.evidence import parse, require, sha
from perfwave9.panel import compact, save


def specimen(choices, kernels, blocked, *, edge=None):
    """First bounded exact key per GA mode, optionally requiring a partial or full tile."""
    supported = {index: item['recipe']['size']['globalAccumulation'] for index, item in kernels.items()
                 if not inventory.schedule(item, blocked)}
    wanted = set(supported.values())
    for shape, index in choices:
        if supported.get(index) not in wanted:
            continue
        rows, cols, batch, depth = shape
        if (batch != 1 or min(rows, cols) < 32 or depth < 128 or max(shape) > 8192
                or any(value % 16 for value in (rows, cols, depth)) or prod(shape) > 2**31):
            continue
        item = kernels[index]
        reason, row = inventory.candidate(shape, item, blocked)
        if reason != 'eligible':
            continue
        if edge is not None and edge != bool(rows % row['cell']['MT0'] or cols % row['cell']['MT1']):
            continue
        row['logic_file'] = 'gfx942/GridBased/' + item['filename']
        macro = census.prior.macro_class(row['cell']['MT0'], row['cell']['MT1'])
        row.update(macro_class=macro, stratum=macro + '/' + row['size_class'])
        row['id'] = 'proof11-' + sha(compact([row['logic_file'], row['uid'], row['problem']]))[:16]
        yield row, item
        wanted.remove(row['ga'])
        if not wanted:
            return


def draw(tag, names):
    selected, kernels, manifests = [], {}, {}
    blocked = defaultdict(set)
    for name in names:
        folder = releases.folder(name)
        images = {file.name: sha(file.read_bytes()) for file in sorted(folder.iterdir())}
        tables = {}
        for job in inventory.tables([name]):
            header, items, choices = inventory.load(job)
            tables[job[2]] = header
            for edge in ((False, True) if name == 'GradB' else (None,)):
                for row, kernel in specimen(choices, items, blocked, edge=edge):
                    require(row['uid'] not in kernels, 'duplicate proof UID')
                    selected.append(row)
                    kernels[row['uid']] = kernel
            if name == 'GradB':
                require(len({row['body'] for row in selected if row['release'] == name}) == 2,
                        'missing full or edge tile proof')
        require(len(tables) == len(releases.groups(releases.extension(name))[name]), 'missing tables')
        manifests[name] = dict(images=images, tables=tables)
    require(selected and {row['release'] for row in selected} == set(names), 'empty exposed release')
    return dict(schema='cover11/proof/1', cohort=tag, rows=selected, kernels=kernels, releases=manifests,
                role='Exposed ABI proof, never a forecast or holdout. Exclude every UID, symbol, body and problem.')


def cpu_pack(frame):
    target = census.DATA / 'local-inputs'
    target.mkdir(exist_ok=True)
    for name in frame['releases']:
        link = target / name
        if not link.exists():
            link.symlink_to(releases.folder(name), target_is_directory=True)
        require(link.resolve() == releases.folder(name), 'changed packer source')
    env = dict(os.environ, LD_LIBRARY_PATH=f'{releases.GENERATOR}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib')
    source = census.DATA / (wire.extension(frame) + '-src')
    return subprocess.check_output([source / 'pack', target], input=wire.pack_input(frame), env=env)


def jobs(frame, text, log):
    packets = wire.bind(frame, text)
    result = {}
    for row in frame['rows']:
        case, cell = row['id'], row['cell']
        result[case] = dict(command=wire.command(row, packets[case], ['ST']), release=row['release'],
                            weight=prod(cell[field] for field in 'MNK'))
    return dict(schema='cover11/blind-jobs/1', plan_sha256=sha(compact(frame)), build=wire.receipt(frame, text, log),
                jobs=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['plan', 'jobs'])
    parser.add_argument('tag')
    parser.add_argument('--only', nargs='+')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--build')
    args = parser.parse_args()
    tag = args.tag
    require(re.fullmatch('[a-z][a-z0-9]+', tag), 'invalid proof name')
    path = census.OUT / (tag + '-plan.json')
    if args.step == 'plan':
        frame = draw(tag, args.only)
        raw = cpu_pack(frame)
        wire.bind(frame, raw.decode())
        save(path, compact(frame), args.write)
        save(census.OUT / (tag + '-packets.tsv'), raw, args.write)
        (census.DATA / (tag + '.in')).write_bytes(wire.pack_input(frame))
        print('exposed', len(frame['rows']), 'packets', len(raw.splitlines()), sha(raw),
              Counter(row['ga'] for row in frame['rows']))
    else:
        frame = parse(path.read_bytes())
        raw = (census.OUT / (tag + '-packets.tsv')).read_bytes()
        require(raw == (census.DATA / (tag + '.tsv')).read_bytes(), 'pool/CPU packer disagreement')
        abi = wire.abi(frame)
        require(args.build in (None, abi), 'wrong proof build')
        result = jobs(frame, raw.decode(), census.DATA / ('pool-' + abi + '.log'))
        save(census.OUT / (tag + '-jobs.json'), compact(result), args.write)
        print('blind jobs', len(result['jobs']), sha(compact(result)))


if __name__ == '__main__':
    main()
