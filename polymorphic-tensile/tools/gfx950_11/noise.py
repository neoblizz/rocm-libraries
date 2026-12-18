#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx950_11.noise plan|audit [--write] [--ledger]"""

import argparse
import inspect
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from cover11 import wire
from codex_review_library import LLVM
from gfx950_11 import census, gate, noise_compute as compute, price, receipt, release, sk_packets
from graph_origami.evidence import ROOT, encode, git, parse, require, sha
from perfwave9 import schedule, trace
from perfwave9.panel import save


PLAN = census.OUT / 'noise-plan.json'
REPORT = census.OUT / 'noise.json'
STREAMS = census.OUT / 'noise-traces.json'
EDIT = ROOT / 'graph/edits/codex-gfx950-11-noise.json'
JOB = 'jobs/' + compute.TAG
FOLDER = census.DATA / JOB
ORDER = ('ga4-37', 'ga4-49', 'p5-0', 'p5-1', 'p5-3')
HERE = Path(__file__).resolve().parent
PIN = '71b1e752ed3'


def adapter():
    with TemporaryDirectory() as scratch:
        folder = Path(scratch) / 'abi2i'
        subprocess.run([ROOT / 'tools/cover11/prepare.sh', folder, 'abi2i'], check=True, stdout=subprocess.DEVNULL)
        source = folder / 'probe.cpp'
        require(sha(source.read_bytes()) == 'ea589d8d3dd28661961e9f0aee03df172afe6b8a4ad321f8d8f12ca9ee6eded1',
                'integer template drift')
        subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-d', folder], check=True, stdout=subprocess.DEVNULL,
                       input=(HERE / 'static-i8.patch').read_bytes())
        result = source.read_bytes()
        require(sha(result) == 'f40d8cad067ba157aed6d27ef09640b4787e889cea3ad85bbe96246502aa9395', 'adapter drift')
        return result


def reader():
    header = ('from collections import Counter\nfrom itertools import islice\n'
              f'BLOCKS, HOT, WARM = {trace.BLOCKS}, {trace.HOT}, {trace.WARM}\n')
    methods = [require, trace.decode, trace.expect, trace.validate_gate, trace.slots, trace.validate]
    return (header + '\n'.join(inspect.getsource(method) for method in methods)).encode()


def materials():
    def worker(revision):
        return subprocess.check_output(['git', 'show', revision + ':polymorphic-tensile/orchestration/slurm_worker.py'],
                                       cwd=ROOT)

    files = {name: (HERE / name).read_bytes() for name in ('gate.py', 'inventory.py', 'noise_compute.py', 'noise.sh')}
    for path in (receipt.OUTPUT, release.BUILD, sk_packets.BUILD):
        files[path.name] = path.read_bytes()
    files.update({'probe.cpp': adapter(), 'reader.py': reader(), 'slurm_worker.py': worker('c4352337187'),
                  'witness.py': worker('864ddfd758a'), 'gpu-lock.sh': (ROOT / 'orchestration/gpu-lock.sh').read_bytes(),
                  'orchestration/bin/ptq': (ROOT / 'orchestration/bin/ptq').read_bytes()})
    return files


def commands(row, arms, builder, alias):
    same = {'Q': arms['S'], alias: arms['S']}
    changed = {'Q': arms['S'], 'W': arms['T']}
    result = dict(gate=builder(row, changed, []), aa=builder(row, same, ['Q' + alias]),
                  st=builder(row, changed, ['QW']))
    for key, text in result.items():
        case, decoded, pairs = trace.decode(text)
        require(case == row['id'] and all(item[3] == 3 for item in decoded.values()) and
                list(decoded) == ['Q', alias if key == 'aa' else 'W'] and
                pairs == {'gate': [], 'aa': ['Q' + alias], 'st': ['QW']}[key], 'bad noise transport')
    return result


def sk_commands(case, kernel, packets):
    rows, cols, batch, depth = kernel['key'][:4]
    recipe = kernel['recipe']
    cell = dict(M=rows, N=cols, K=depth, batch=batch, dtype='i8')
    row = dict(id=case, index=recipe['index'], uid=recipe['uid'], cell=cell, layout='NT', out='i32')
    arms = {}
    for name, arm in [('S', 'ample'), ('T', 'zero')]:
        packet = packets[arm]
        require(packet['assignment'] == 'static' and packet['reduction'] == 'tree' and packet['calls'] == 1,
                'not the single static main')
        check = sk_packets.check_words(packet['raw'], arm, kernel, packet['grid'], packet['workspace'])
        require(check.items() <= packet.items() and packet['symbol'] == recipe['symbol_sha256'], 'changed GA4 wire')
        main = dict(groups=packet['grid'], width=packet['width'], space=packet['workspace'],
                    symbol=packet['symbol'], sha=packet['packet_sha256'])
        arms[name] = dict(mode=1, force=0, wgm=0, mask=3, launches=[main])
    return commands(row, arms, lambda *args: schedule.command(*args, strided=True), 'L')


def cases():
    frozen = parse(price.OUTPUT.read_bytes())
    require(sha(price.OUTPUT.read_bytes()) == gate.PRICES and set(frozen['rows']) == set(ORDER), 'different forecast')
    results = {}
    for module, job in ((release, 'build-03'), (sk_packets, 'ga4-01')):
        for path in (module.BUILD, module.PLAN, module.EXPOSURE):
            require(frozen['sources'][path.name] == sha(path.read_bytes()), 'P2 evidence drift')
        frame = parse(module.PLAN.read_bytes())
        exposed = parse(module.EXPOSURE.read_bytes())['identities']
        for uid, kernel in frame['kernels'].items():
            identity, = [entry for entry in exposed if entry['uid'] == uid]
            if module is release:
                row, = [item for item in frame['rows'] if item['uid'] == uid]
                case = row['id']
                wire.identity(row, kernel)
                cmds = commands(row, frame['packets'][case], wire.command, 'W')
            else:
                case = 'ga4-' + str(identity['logic_index'])
                cmds = sk_commands(case, kernel, frame['packets'][uid])
            prior = frozen['rows'][case]
            require(prior['problem'] in identity['problems'] and all(prior[key] == identity[key]
                    for key in ('body', 'symbol', 'uid')), 'unexposed case')
            results[case] = dict(release=job, commands=cmds, uid=uid, problem=prior['problem'],
                                 body=identity['body'], symbol=identity['symbol'], code_object=identity['code_object'])
    require(set(results) == set(ORDER) and sha((results['p5-3']['commands']['gate'] + '\n').encode()) == gate.CONTROL,
            'different cases')
    return results


def helper_bodies():
    frame = parse(release.PLAN.read_bytes())
    expected = frame['helpers']
    image, = (census.DATA / 'jobs/build-03/out/tables').glob('*.hsaco')
    raw = image.read_bytes()
    require(sha(raw) == expected['image'], 'different helper image')
    listing = subprocess.check_output([LLVM / 'llvm-readelf', '-SW', '--dyn-syms', image], text=True)
    section, = re.findall(r'\.text +PROGBITS +([0-9a-f]+) +([0-9a-f]+) +([0-9a-f]+)', listing)
    base, offset, size = (int(field, 16) for field in section)
    result = {}
    for address, count, name in re.findall(r'\d+: +([0-9a-f]+) +(\d+) FUNC +GLOBAL +PROTECTED +\d+ (\S+)', listing):
        symbol = sha(name.encode())
        if symbol not in expected['symbols']:
            continue
        start, width = int(address, 16) - base, int(count)
        require(symbol not in result and 0 <= start < start + width <= size, 'helper size or alias')
        callers = sorted(case for case, arms in frame['packets'].items() if arms['T']['launches'][1]['symbol'] == symbol)
        result[symbol] = dict(code_object=expected['image'], body=sha(raw[offset + start:offset + start + width]),
                              text_bytes=width, cases=callers)
    require(sorted(result) == expected['symbols'] and sorted(case for item in result.values() for case in item['cases'])
            == sorted(frame['packets']), 'unbound reduction kernel')
    return result


def plan(files):
    public = parse(receipt.OUTPUT.read_bytes())
    require(sha(receipt.OUTPUT.read_bytes()) == parse(price.OUTPUT.read_bytes())['inventory_sha256'] and
            sha(files['slurm_worker.py']) == public['worker_sha256'] and sha(files['inventory.py']) == public['inventory_sha256'],
            'unbound Q1 worker')
    hashes = {JOB + '/' + name: sha(data) for name, data in files.items()}
    for module, name in ((release, 'build-03'), (sk_packets, 'ga4-01')):
        build = parse(module.BUILD.read_bytes())
        require(build['stack'] == release.STACK, 'different baseline and candidate')
        for path, digest in build['files'].items():
            if path.startswith('tables/'):
                hashes['jobs/' + name + '/' + path] = digest
        if module is release:
            hashes['jobs/build-03/probe'] = build['objects']['probe']
    return dict(schema='gfx950-11/noise/1', kind='timed', order=list(ORDER), cases=cases(), helpers=helper_bodies(),
                prediction_sha256=gate.PRICES, prediction_commit=git('rev-parse', PIN), files=hashes,
                baseline_commit=release.STACK, candidate_commit=release.STACK, worker_sha256=public['worker_sha256'],
                binding=compute.binding(public), ordinals=['0'], commands={compute.TAG: compute.COMMAND},
                repeat_count=2, blocks=trace.BLOCKS, warm=trace.WARM, hot=trace.HOT,
                inventory_info_sha256='e9b730ad8829bbe80fba4ee55892eba07010c56b2b8fe69b7c949a6d29d95c27',
                pattern='EXACT, ROWS, COLS, GENERAL x2; untimed, then repeated in-suite',
                floor='max(absolute S/S shift, S/S mirrors, S/T mirrors) per pass',
                scope='five exposed P2 controls only; descriptive calibration; no retries or replacements')


def stage(files):
    require(not FOLDER.exists() and parse(PLAN.read_bytes()) == plan(files), 'different or repeated job')
    info = census.DATA / 'inventory/out/info'
    require(sha(info.read_bytes()) == parse(PLAN.read_bytes())['inventory_info_sha256'] and
            compute.heap(info.read_text()) == compute.HEAP_KIB, 'heap mismatch')
    pin = git('rev-parse', 'HEAD')
    require(pin == git('rev-parse', 'origin/pt/codex-gfx950-11'), 'not pushed')
    prior = dict(commit=pin, sha256=sha(PLAN.read_bytes()), prediction=str(PLAN.relative_to(ROOT.parent)))
    files.update({'prior.json': encode(prior), 'freeze.json': PLAN.read_bytes()})
    FOLDER.mkdir()
    for name, data in files.items():
        target = FOLDER / name
        target.parent.mkdir(parents=True, exist_ok=True)
        save(target, data, True)
    save(FOLDER / 'manifest', ''.join(f'{sha(data)}  {name}\n' for name, data in sorted(files.items())).encode(), True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'stage', 'audit'))
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    if args.action == 'audit':
        from gfx950_11.noise_audit import audit
        audit(args.write, args.ledger)
    elif args.action == 'stage':
        stage(materials())
    else:
        save(PLAN, encode(plan(materials())), args.write)
        print(sha(PLAN.read_bytes()), 'five excluded controls')


if __name__ == '__main__':
    main()
