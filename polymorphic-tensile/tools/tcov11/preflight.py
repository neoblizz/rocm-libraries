#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.preflight [--write --ledger]."""

import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from eval10.panel import attach_kernels
from ga3_10.roster import blob
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from tcov11 import census, dense, fresh, mixed, release, releases, retirement


CUT = {'eval11': '03e8b5e4e17', 'xcov11': 'bd725852136', 'tcov11': 'f46f5153dcb'}
OUT = census.OUT / 'd27-selector.json'
TOOLS = ROOT / 'tools/tcov11'
LOCAL_HOST = '50cd00f7a49509bca09b746a3f5503fae7cf00988fa7c2c82682376781ca33c7'


def candidates(name, blocked):
    rows, kernels, tables = [], {}, {}
    for job in dense.tables(sorted(dense.groups(name))):
        header, items, choices = dense.load(job)
        tables[header['path']] = header['table']
        for shape, index in choices:
            source = items[index]
            if dense.schedule(source, blocked):
                continue
            reason, row = dense.candidate(shape, source, blocked)
            if row is not None:
                require(reason == 'eligible' and row['code'] not in blocked['code']
                        and kernels.setdefault(row['uid'], source) == source, 'incorrect supply')
                rows.append(row)
    require(rows and len(rows) == len({row['id'] for row in rows}), 'empty or duplicate candidate set')
    return dict(rows=rows, kernels=kernels, tables=tables)


def binary(abi):
    require(Path('/dev/dxg').samefile('/dev/null'), 'device must be masked')
    folder = census.DATA / ('selector-' + abi)
    executable = folder / 'pack'
    source, binary_hash, library = (folder / 'receipt').read_text().splitlines()
    with TemporaryDirectory() as temp:
        scratch = Path(temp) / 'src'
        subprocess.run([TOOLS / 'prepare.sh', scratch, abi], check=True, stdout=subprocess.DEVNULL)
        subprocess.run(['patch', '--batch', '--fuzz=0', '-p1'], cwd=scratch, check=True, stdout=subprocess.DEVNULL,
                       input=(TOOLS / 'selector.patch').read_bytes())
        require(source == sha((scratch / 'pack.cpp').read_bytes()), 'changed selector probe')
    require(binary_hash == sha(executable.read_bytes()) and library == LOCAL_HOST
            == sha((releases.GENERATOR / 'tensilelite/libtensilelite-host.so').read_bytes()), 'changed selector binary')
    return executable, dict(source=source, binary=binary_hash, library=library)


def check(frame, output, negatives=()):
    expected = {(row['id'], arm): row for row in frame['rows'] for arm in ('S', 'T')}
    require(expected and len(expected) == 2 * len(frame['rows']), 'empty or duplicate candidate set')
    seen, failed = set(), set()
    for line in output.decode('ascii').splitlines():
        case, arm, *values = line.split()
        index, picked, hardware, initial, endpoint, supported, split = map(int, values)
        require((case, arm) in expected, 'unknown endpoint')
        row = expected[case, arm]
        require((case, arm) not in seen and hardware == 1 and index == row['index'] and
                split == row['natural' if arm == 'S' else 'parts'], 'wrong candidate or split')
        seen.add((case, arm))
        if case in negatives:
            require((picked, initial, endpoint, supported) == (-1, 0, 0, 0), 'missed E75 negative')
            failed.add(case)
        else:
            require((picked, initial, endpoint, supported) == (index, 1, 1, 1), 'selector or predicate veto: ' + case)
    require(seen == expected.keys() and failed == set(negatives), 'incomplete preflight')
    return dict(endpoints=len(seen), refused=sorted(failed), sha256=sha(output))


def run(frame, negatives=()):
    abi = mixed.abi(frame)
    executable, receipt = binary(abi)
    store = census.DATA / 'local-inputs'
    for row in frame['rows']:
        mixed.identity(row, frame['kernels'][row['uid']])
        name = row['release']
        require((store / name).resolve() == releases.folder(name), 'wrong release link')
    inputs = mixed.pack_input(frame)
    env = dict(os.environ, LD_LIBRARY_PATH=f'{releases.GENERATOR}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib')
    env.pop('TCOV11_DEBUG', None)
    output = subprocess.check_output([executable, store], env=env, input=inputs)
    return dict(**check(frame, output, negatives), build=receipt, abi=abi, input_sha256=sha(inputs),
                files=Counter(row['logic_file'] for row in frame['rows']), rows=len(frame['rows']),
                problems=len({row['problem'] for row in frame['rows']}), bodies=len({row['code'] for row in frame['rows']}))


def prospective(peer, predecessors, blocked, supply):
    from tcov11 import predicates

    retirement.withdrawal(peer, predecessors['L12'])
    require('L14' not in predecessors and sha(predecessors['L13']) == parse(verified(
        census.OUT / 'held-l13.json', '1c3a8ab478b'))['plan_sha256'], 'wrong pre-L14 history')
    for panel in ('L12', 'L13'):
        for row in parse(predecessors[panel])['rows']:
            require(row['code'] in blocked['code'] and row['problem'] in blocked['problem'], 'lost exposure')
    old = parse(verified(OUT, '8836fa884a0'))
    clean = predicates.check_clean('x4p')
    before = parse(verified(predicates.EDIT, '1bc3d120c74'))
    require(clean == sha(compact(before['extensions']['x4p'])), 'changed serialized X4p predicates')
    frame = candidates('x4p', blocked)
    accepted = run(frame)
    controls = run(parse((census.OUT / 'x4pa-plan.json').read_bytes()))
    require(accepted['build'] == controls['build'] == old['groups']['x4p']['build'] and
            accepted['rows'] == supply['totals']['eligible'] and accepted['bodies'] == supply['distinct']['code']
            and accepted['files'] == {key: item['eligible'] for key, item in supply['files'].items() if item['eligible']},
            'selector or supply changed')
    remaining = release.summaries('x4e', blocked)
    require(remaining['totals']['eligible'] <= 1, 'inconsistent singleton disposition')
    return dict(x4p=accepted, x4pa=controls, predicates_sha256=clean, terminal_sha256=retirement.TERMINAL,
                x4e=remaining, mac_modes=Counter(f"{row['out']}/GA{row['ga']}" for row in frame['rows']),
                scope='D27a. No X4e redraw. All X4p endpoints checked on host, not a live admission or draw.')


def report():
    from tcov11 import predicates

    cut = {peer: git('rev-parse', pin) for peer, pin in CUT.items()}
    blocked, summary = release.joint(*fresh.declared(cut))
    require(summary['joint']['sha256'] == '0975fa9bc4eeb365f90b96593eaf041effd758f38150b08e704504eb1b2be6e5',
            'not the D27 pre-registration cut')
    name = 'graph/eval11/l12-'
    original = parse(blob(name + 'plan.json', cut['eval11']))
    attach_kernels(original, blob(name + 'kernels.json', cut['eval11']))
    earlier = parse(verified(predicates.EDIT, '1bc3d120c74'))
    control = run(original, earlier['correctness']['illegal'])
    groups = {}
    for extension in ('x4m', 'x4e', 'x4p'):
        frame = candidates(extension, blocked)
        rows = frame['rows']
        keys = {(row['logic_file'], row['index'], row['uid'], row['problem']) for row in rows}
        faults = earlier['extensions'][extension]['faults']
        for fault in faults:
            height, width, batch, depth = fault['shape']
            problem = f'gfx942|{height}|{width}|{depth}|{batch}'
            require((fault['file'], fault['index'], fault['uid'], problem) not in keys, 'illegal multiple in D27')
        require(all(frame['tables'][path] == item['table'] for path, item in earlier['extensions'][extension]['files'].items()),
                'post-diagnosis table drift')
        groups[extension] = dict(**run(frame), tables=frame['tables'], roster=sha(compact(sorted(keys))),
                                 modes=Counter(f"GA{row['ga']}/{row['natural']}->{row['parts']}" for row in rows))
    return dict(schema='tcov11/selector/1', cut=cut, joint=summary['joint'], negative_control=control, groups=groups,
                selector=sha((TOOLS / 'selector.patch').read_bytes()),
                scope='Masked CPU table top1, problem, hardware and software predicates on both endpoints. '
                      'Inject gfx942 304 CU via the XCC test constructor. Not the live library or authorization to time.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = report()
    save(OUT, compact(result), args.write)
    totals = {name: item['endpoints'] for name, item in result['groups'].items()}
    print(sha(compact(result)), totals, 'negatives', len(result['negative_control']['refused']))
    if args.ledger:
        census.ledger('d27-selector', OUT, result['scope'], endpoints=totals, closure=result['joint']['sha256'])
