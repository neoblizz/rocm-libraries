#!/usr/bin/env python3
"""Usage: masked python3 -B -m sweep13.slurm gate|timed stage|freeze|submit|fetch [P17 ...]."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from cov12b import aux_wire, fnuz, odd
from eval12 import preflight
from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact, save
from sweep12s import stratum, transport as runner
from sweep13.register import DATA, OWN, path, prepare
from tcov11 import releases


REMOTE = 'pt-data/codex-sweep13'
WIRES = dict(P17=aux_wire, P19=odd, P20=fnuz, K01=preflight.WIRES['x1'])
STASH = DATA / 'stash'


def worker():
    return stratum.variant(runner.source('orchestration/slurm_worker.py'), stratum.ALT)


def inventory():
    directory = DATA / 's13-inv02'
    records = []
    for task in ('0', '1'):
        folder = directory / 'out' / task
        raw = (folder / 'receipt.json').read_bytes()
        record = parse(raw)
        node = (folder / 'node').read_text().strip()
        require(re.fullmatch('[a-zA-Z0-9_.-]+', node) and record['node_sha256'] == sha(node.encode()) and
                record['idle'] and record['pci_only'] and record['worker'] == sha(worker()) and
                f'625698_{task}|pt-s13-inv02|COMPLETED|0:0|' in (directory / 'accounting').read_text(), 'inventory')
        bound = record['binding']
        require(len(bound['devices']) == 8 and bound['cu'] == 304 and bound['rocm'] == '7.1.0' and
                bound['node_sha256'] == record['node_sha256'] and not bound['excluded'], 'wrong binding')
        for index, card in bound['devices'].items():
            pci = parse((folder / f'pci{index}.json').read_bytes())
            require((pci['vendor'], pci['device'], pci['revision']) == ('0x1002', '0x74a1', '0x00') and
                    card['pci'] == dict(pci, global_pool_kib=201310208) and card['sku'] == stratum.ALT and
                    card['runtime'] == 70125424 and card['power_cap_w'] == 750 and
                    all(record['cards'][index][key] > 0 for key in ('sclk_mhz', 'mclk_mhz')), 'wrong device')
        records.append(dict(receipt=sha(raw), binding=bound))
    require(records[0]['binding'] == records[1]['binding'], 'unstable node')
    return node, bound, [row['receipt'] for row in records]


def inputs(group, frame, config, stage):
    wire, abi = frame['extension'], frame['abi']
    build = config['builds'][wire]
    source = runner.STASH if group == 'K01' else STASH
    if stage:
        if group == 'K01':
            shutil.copytree(source / 'd21' / abi, STASH / 'd21' / abi, dirs_exist_ok=True)
        for name in build['releases']:
            folder = source / 'd21/inputs' / name if group == 'K01' else releases.folder(name)
            shutil.copytree(folder, STASH / 'd21/inputs' / name, dirs_exist_ok=True)
    files = {}
    runner.check_probe(files, STASH, abi, build)
    for name in ('pack', 'probe'):
        if group != 'K01':
            require(files[f'd21/{abi}/{name}'] == build[name], 'different B10 binary')
    for name, images in build['releases'].items():
        folder = STASH / 'd21/inputs' / name
        require({file.name: sha(file.read_bytes()) for file in folder.iterdir()} == images, 'changed image')
        files.update({f'd21/inputs/{name}/{key}': value for key, value in images.items()})
    for name in ('build-gfx942/library/libhipblaslt.so', 'build-gfx942/tensilelite/libtensilelite-host.so'):
        files[name] = sha((runner.STASH / name).read_bytes())
    payload = {name: verified(path(group, name), OWN) for name in ('jobs.json', 'packets.tsv', 'kernels.json')}
    require(sha(payload['kernels.json']) == frame['kernels_sha256'] and sha(payload['packets.tsv']) ==
            config['packets_sha256'] == frame['packets_sha256'] == build['packets_sha256'] and
            config['plan_sha256'] == sha(compact(frame)), 'plan drift')
    payload['input'] = WIRES[group].pack_input(dict(frame, kernels=parse(payload.pop('kernels.json'))))
    require(sha(payload['input']) == build['input_sha256'], 'packer input')
    libs = [runner.STASH / name for name in ('build-gfx942/library', 'build-gfx942/tensilelite', 'sdk/lib', 'sdk/llvm/lib')]
    stream = subprocess.check_output([STASH / 'd21' / abi / 'pack', STASH / 'd21/inputs'], input=payload['input'],
                                     env=dict(os.environ, LD_LIBRARY_PATH=':'.join(map(str, libs))))
    require(stream == payload['packets.tsv'], 'staged packet drift')
    payload.update({'dispatch.py': verified('tools/sweep12s/dispatch.py', 'HEAD'),
                    'd21.py': stratum.variant(runner.source('tools/burst11/d21.py'), stratum.ALT),
                    'w.py': runner.source('tools/burst11/w.py'),
                    'perfwave9/worker.py': verified('tools/perfwave9/worker.py', 'HEAD')})
    for name, raw in payload.items():
        destination = DATA / 'stage' / group / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
        files[f'stage/{group}/{name}'] = sha(raw)
    return files


def run(kind, action, groups):
    require(Path('/dev/null').samefile('/dev/dxg'), 'mask dxg')
    host = os.environ.get('PT_SLURM_HOST')
    if action == 'submit':
        subprocess.run(['git', 'fetch', '-q', 'origin'], check=True)
        prepare(False, True)
    if action == 'stage':
        shutil.copytree(runner.STASH / 'build-gfx942', STASH / 'build-gfx942', symlinks=True, dirs_exist_ok=True)
    for group in groups:
        tag = f's13-{group.lower()}-{kind}'
        if action == 'fetch':
            runner.fetch(tag, host, data=DATA, remote=REMOTE)
            continue
        node, binding, receipts = inventory()
        frame, config = [parse(verified(path(group, suffix + '.json'), OWN)) for suffix in ('plan', 'jobs')]
        files = inputs(group, frame, config, action == 'stage')
        command = ['python3', '-B', f'../../stage/{group}/dispatch.py', group, kind]
        job = dict(schema='sweep13/job/1', panel=group, kind=kind, commands={tag: command}, files=files,
                   binding=binding, inventory=receipts, ordinals=sorted(binding['devices'], key=int),
                   lanes=list(range(len(frame['rows']))), worker_sha256=sha(worker()),
                   deadline='2026-12-18T18:00:00-08:00', plan_sha256=config['plan_sha256'])
        if kind == 'timed':
            gate, prices = [verified(path(group, suffix + '.json'), OWN) for suffix in ('gate', 'prices')]
            require(parse(gate)['binding'] == binding and parse(prices)['gate_sha256'] == sha(gate) and
                    parse(prices)['plan_sha256'] == job['plan_sha256'], 'wrong gate or price')
            job.update(gate_sha256=sha(gate), prices_sha256=sha(prices))
        file = path(group, kind + '-freeze.json')
        if action == 'freeze':
            save(file, compact(job), True)
            subprocess.run([runner.PTQ, 'freeze', file], check=True)
        if action == 'submit':
            runner.submit(group, tag, host, node, job, file, campaign=sys.modules[__name__])
        print(tag, sha(compact(job)), flush=True)
    if action == 'stage':
        subprocess.run([*runner.SSH, host, f'umask 077; mkdir -p {REMOTE}/jobs {REMOTE}/stage'], check=True)
        subprocess.run(['rsync', '-a', '-e', 'ssh -o BatchMode=yes', str(STASH) + '/', f'{host}:{REMOTE}/'], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=['gate', 'timed'])
    parser.add_argument('action', choices=['stage', 'freeze', 'submit', 'fetch'])
    parser.add_argument('groups', nargs='*')
    args = parser.parse_args()
    run(args.kind, args.action, args.groups or list(WIRES))
