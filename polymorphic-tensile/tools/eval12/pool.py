#!/usr/bin/env python3
"""Usage: python3 -B -m eval12.pool stage|run|audit SG DIR [--write]. Full untimed identity gate."""

import argparse
import os
import re
from pathlib import Path

from eval10 import gate
from perfwave9 import worker
from perfwave9.worker import ROOT, committed, digest, output, require


OWN = 'origin/pt/codex-eval12'
GPUS = [4, 5, 6, 7]
HOLD = Path.home() / 'pt-locks/pool/HOLD'
OUT = ROOT / 'graph/eval12'
BINARIES = dict(x1='codex-cover11/abi1', x3s='codex-xcov11/abi3s', x4m='codex-tcov11/abi4m', b1='codex-cov12b/abi4m',
                b4e='codex-cov12b/b7/abi4aux', b9g='codex-cov12b/abi9grad',
                x2v='codex-cover11/abi2v', x2i='codex-cover11/abi2i',
                x4e='codex-tcov11/abi4m', x4p='codex-tcov11/abi4p',
                x3f='codex-xcov11/abi3f', sk11='codex-sk11/probe')


def sweep(group):
    return group == 'SG2' or bool(re.fullmatch(r'P[0-9]{2,3}', group))


def owner(group):
    return 'codex-sweep12p' if sweep(group) else 'codex-eval12'


def branch(group):
    return 'origin/pt/' + owner(group)


def lanes(group):
    return timed_lanes(group) if sweep(group) else GPUS


def timed_lanes(group):
    if group == 'P17':
        return [4, 5, 6]
    if group == 'P18':
        return [1, 2, 3, 4, 5]
    if group in ('P16', 'P19', 'P20'):
        frame = gate.read(path(group, 'plan.json'))
        require(frame['cohort'] == group and len(frame['rows']) == 1 and frame['contract']['singleton']
                and frame['replicate'] == [frame['rows'][0]['id']], 'not a registered singleton')
        return [0]
    return gate.GPUS


def pci():
    devices = []
    for gpu, bus in sorted(worker.buses().items()):
        directory = Path('/sys/bus/pci/devices') / bus
        ids = [(directory / key).read_text().strip() for key in ('vendor', 'device', 'revision')]
        devices.append(dict(gpu=gpu, bus=bus, ids=ids))
    validate_pci(devices)
    return devices


def validate_pci(devices):
    require([device['gpu'] for device in devices] == list(range(8)) and
            len({device['bus'] for device in devices}) == 8 and
            all(device['ids'] == ['0x1002', '0x74a9', '0x00'] for device in devices), 'pool PCI identity')


def path(group, suffix):
    directory = ROOT / 'graph' / owner(group) if sweep(group) and suffix != 'reserve.json' else OUT
    return directory / (group.lower() + '-' + suffix)


def files(group):
    packets = 'packets.json' if group == 'K2' else 'packets.tsv'
    return [worker.POOL, Path(worker.__file__).resolve(), Path(gate.__file__).resolve(), Path(__file__).resolve(),
            ROOT / 'tools/eval12/transfer.sh', *(path(group, name) for name in
            ('screen.json', 'plan.json', 'jobs.json', packets, 'kernels.json'))]


def checked(group):
    for file in files(group):
        committed(file)
    plan = gate.read(path(group, 'plan.json'))
    config = gate.read(path(group, 'jobs.json'))
    packets = path(group, 'packets.json' if group == 'K2' else 'packets.tsv')
    require(plan['cohort'] == group and config['plan_sha256'] == digest(path(group, 'plan.json'))
            and plan['kernels_sha256'] == digest(path(group, 'kernels.json'))
            and config['packets_sha256'] == plan['packets_sha256'] == digest(packets)
            and plan['screen_sha256'] == digest(path(group, 'screen.json'))
            and plan['replicate'] == config['replicate'], 'incomplete registration')
    require(len(plan['rows']) == len(config['jobs']) and {row['id'] for row in plan['rows']} == config['jobs'].keys()
            and set(plan['extensions']) == config['builds'].keys() == {item['wire'] for item in config['jobs'].values()}
            and (config['blocks'], config['warm'], config['hot']) == (8, 4, 48), 'changed panel or protocol')
    return config


def binary(wire, build):
    if wire == 'x3s' and build['releases'] and all(name.startswith('X3Eq') for name in build['releases']):
        return 'codex-cov12/abi3s'
    return BINARIES[wire]


def runtime(config, gpu, lanes):
    shard = worker.partition(config['jobs'], lanes)[gpu]
    wires = {config['jobs'][case]['wire'] for cases in shard.values() for case in cases}
    require(len(wires) == 1, 'mixed or empty ABI on a lane')
    wire, = wires
    build = config['builds'][wire]
    return worker.runtime(build, gate.WORK.parent / binary(wire, build))


def stage(group, folder):
    from perfwave9.stage import snapshot

    pin = output('git', 'rev-parse', 'HEAD')
    output('git', 'merge-base', '--is-ancestor', pin, branch(group))
    checked(group)
    snapshot(folder, pin, files(group))
    print('blind snapshot', pin, digest(path(group, 'jobs.json')))


def run(group, folder, locked):
    require(not HOLD.exists(), 'pool under HOLD')
    config = checked(group)
    if locked:
        gpu = int(os.environ['PT_GPU'])
        gate.run_shard(folder, group, lanes(group), config['jobs'], *runtime(config, gpu, lanes(group)))
    else:
        for wire, build in config['builds'].items():
            worker.runtime(build, gate.WORK.parent / binary(wire, build))
        devices = pci() if sweep(group) else None
        gate.run_blind(folder, digest(path(group, 'jobs.json')), lanes(group),
                       ['-m', 'eval12.pool', 'locked', group, folder])
        if devices:
            require(devices == pci(), 'changed PCI witness')
            worker.write(folder / 'pci.json', dict(devices=devices))


def audit(group, folder, write):
    from eval10.timed import blob
    from graph_origami.evidence import sha
    from perfwave9.panel import compact, save

    jobs = path(group, 'jobs.json')
    proof = gate.audit_blind(folder, digest(jobs), lanes(group), jobs)
    if sweep(group):
        proof['pci'] = gate.read(folder / 'pci.json')['devices']
        validate_pci(proof['pci'])
    pin = proof['run']['commit']
    proof['schema'] = 'eval12/blind/1'
    proof['snapshot'] = {str(item.relative_to(ROOT)): sha(blob(pin, item.relative_to(ROOT.parent)))
                         for item in files(group)}
    for row in proof['rows'].values():
        require(not row['failed'] and not row['pairs'] and row['gates'].keys() == {'S', 'T'}
                and all(len(patterns) == 4 and all(len(check) == 2 and check[0] == 8 for check in patterns)
                        for patterns in row['gates'].values()), 'missing or failed four-pattern gate')
        if group == 'K2':
            require(row['gates']['S'][0] == row['gates']['T'][0], 'SK3 first-pattern mismatch')
    raw = compact(proof)
    require(len(raw) < 5_000_000 and not proof['replicates'], 'oversized or repeated gate')
    save(path(group, 'gate.json'), raw, write)
    print(group, sha(raw), len(proof['rows']), len(proof['batches']), proof['device'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['stage', 'run', 'locked', 'audit'])
    parser.add_argument('group')
    parser.add_argument('folder', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    require(sweep(args.group) or args.group in ('SG', 'ST', 'LK', 'K2', 'FB'), 'unknown gate')
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    if args.step == 'stage':
        stage(args.group, args.folder.resolve())
    elif args.step == 'audit':
        audit(args.group, args.folder, args.write)
    else:
        run(args.group, args.folder.resolve(), args.step == 'locked')
