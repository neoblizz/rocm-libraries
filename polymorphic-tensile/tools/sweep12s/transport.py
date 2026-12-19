#!/usr/bin/env python3
"""Usage: masked python3 -B -m sweep12s.transport S01 gate s12-inv02/0 [--write|--submit|--fetch]."""

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import time

from eval12 import preflight
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from sweep12s.register import DATA, OUT, OWN, path, register
from sweep12s import stratum


BURST = 'ca78567dc7e32cc18adfebddea97aa3963fbe940'
REMOTE = 'pt-data/codex-sweep12s'
STASH = DATA.parent / 'codex-burst12/d21/stash'
PTQ = ROOT / 'orchestration/bin/ptq'
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15']
DEADLINE = '2026-12-18T15:30:00-08:00'


def source(name):
    return subprocess.check_output(['git', 'show', f'{BURST}:polymorphic-tensile/{name}'], cwd=ROOT)


def stage(group, sku='M3000100'):
    require(Path('/dev/null').samefile('/dev/dxg'), 'mask dxg')
    folder = DATA / 'stage' / group
    folder.mkdir(parents=True, exist_ok=True)
    frame = parse(verified(path(group, 'plan.json'), OWN))
    kernels = verified(path(group, 'kernels.json'), OWN)
    packets = verified(path(group, 'packets.tsv'), OWN)
    jobs = verified(path(group, 'jobs.json'), OWN)
    config = parse(jobs)
    require(frame['kernels_sha256'] == sha(kernels) and frame['packets_sha256'] == sha(packets) == config['packets_sha256']
            and config['plan_sha256'] == sha(compact(frame)), 'input drift')
    inputs = {'jobs.json': jobs, 'packets.tsv': packets,
              'dispatch.py': verified(ROOT / 'tools/sweep12s/dispatch.py', 'HEAD'),
              'd21.py': stratum.variant(source('tools/burst11/d21.py'), sku), 'w.py': source('tools/burst11/w.py'),
              'perfwave9/worker.py': verified(ROOT / 'tools/perfwave9/worker.py', 'HEAD')}
    builds = config['builds']
    files = {}
    for name in ('build-gfx942/library/libhipblaslt.so', 'build-gfx942/tensilelite/libtensilelite-host.so'):
        files[name] = sha((STASH / name).read_bytes())
    if group == 'S05':
        from sweep12s import x3eq
        inputs['eqprobe.sh'] = verified(ROOT / 'tools/sweep12s/eqprobe.sh', 'HEAD')
        for _, part, stream, request in x3eq.parts(frame, parse(kernels), packets, builds):
            wire, abi = part['extension'], part['abi']
            inputs[wire + '.input'] = request
            check_x3(files, abi, builds[wire], request, stream)
    elif frame['extensions'] == ['x3f']:
        build = builds['x3f']
        request = preflight.WIRES['x3f'].pack_input(dict(frame, kernels=parse(kernels)))
        require(frame['abi'] == 'abi3f' and list(build['releases']) == ['Single'] and
                build['input_sha256'] == sha(request) and build['packets_sha256'] == sha(packets), 'wrong X3f inputs')
        inputs['input'] = request
        check_x3(files, 'abi3f', build, request, packets)
    else:
        request = preflight.WIRES['x1'].pack_input(dict(frame, kernels=parse(kernels)))
        build = builds['x1']
        require(frame['extensions'] == ['x1'] and sha(packets) == build['packets_sha256'] and
                build['input_sha256'] == sha(request), 'wrong X1 inputs')
        inputs['input'] = request
        check_probe(files, STASH, 'abi1', build)
    for name, raw in inputs.items():
        file = folder / name
        file.parent.mkdir(exist_ok=True)
        file.write_bytes(raw)
        if name == 'eqprobe.sh':
            file.chmod(0o700)
        files[f'stage/{group}/{name}'] = sha(raw)
    return files


def check_probe(files, home, abi, build):
    for name in ('pack', 'probe'):
        prefix = f'd21/{abi}/{name}'
        for item in (prefix, prefix + '.cpp'):
            files[item] = sha((home / item).read_bytes())
        require(files[prefix + '.cpp'] == build[name + '_source'], 'source change')


def check_x3(files, abi, build, request, packets):
    home = DATA / 'c20'
    check_probe(files, home, abi, build)
    releases = home / 'd21/inputs'
    for name, expected in build['releases'].items():
        actual = {file.name: sha(file.read_bytes()) for file in (releases / name).iterdir()}
        require(actual == expected, 'X3 image drift')
    libs = [home / name for name in ('build-gfx942/library', 'build-gfx942/tensilelite', 'sdk/lib', 'sdk/llvm/lib')]
    env = dict(os.environ, LD_LIBRARY_PATH=':'.join(map(str, libs)))
    stream = subprocess.check_output([home / 'd21' / abi / 'pack', releases], input=request, env=env)
    require(stream == packets, 'staged X3 serialization drift')


def inventory(spec):
    require(re.fullmatch(r's12-inv\d\d/[01]', spec), 'invalid inventory')
    tag, task = spec.split('/')
    folder = DATA / tag / 'out' / task
    record = parse((folder / 'receipt.json').read_bytes())
    node = (folder / 'node').read_text().strip()
    fallback = tag == 's12-inv02'
    alternate = tag in {'s12-inv05', 's12-inv06', 's12-inv07'}
    sku = stratum.ALT if fallback or alternate else stratum.PRIMARY
    original = source('orchestration/slurm_worker.py')
    expected = stratum.variant(original, sku, True, stratum.SECOND) if alternate else original
    require(re.fullmatch('[a-zA-Z0-9_.-]+', node) and sha(node.encode()) == record['node_sha256'] and
            record['worker'] == sha(expected) and record['pci_only'] and
            record['idle'] and record['matches'] and record['id'] == (folder / 'started').read_text().strip() and
            (folder / 'result').read_text().strip() in (('1',) if fallback else ('0', '3')), 'failed inventory')
    if fallback:
        disposition = parse(verified(OUT / 's12-inv03-disposition.json', OWN))
        require(disposition['array'] == '68907936' and disposition['terminal'] and
                not disposition['qualified'], 'S5 conditional approval not active')
        worker = source('orchestration/slurm_worker.py')
        tests = verified(OUT / 's5-guard.json', OWN)
        require(compact(stratum.verify(worker)) == tests, 'S5 guard tests changed')
        subprocess.run([PTQ, 'check-frozen', OUT / 's5-guard.json'], check=True)
        binding = stratum.reconstruct(worker, task)
        require(binding == stratum.reconstruct(worker, str(1 - int(task))), 'different discovery tasks')
        binding['hip_sha256'] = '3c3bfc27c40f43ba2692bebcc2cea65fe3809e7eeef1e94682fa85d16dc0c2c1'
    else:
        binding = record['binding']
    if alternate:
        require(stratum.live_tests(original, folder) == sha(expected), 'negative controls')
        require(binding['node_sha256'] == stratum.SECOND and
                sorted(card['bus_sha256'] for card in binding['devices'].values()) == stratum.alternate(original),
                'changed node or visible PCI devices')
        other = parse((folder.parent / str(1 - int(task)) / 'receipt.json').read_bytes())
        require(other['binding'] == binding and other['idle'] and other['worker'] == sha(expected), 'second pass drift')
    require(binding['node_sha256'] == record['node_sha256'] and binding['cu'] == 304 and
            binding['hip_sha256'] == '3c3bfc27c40f43ba2692bebcc2cea65fe3809e7eeef1e94682fa85d16dc0c2c1'
            and binding['devices'], 'invalid inventory binding')
    for index, card in binding['devices'].items():
        witness = parse((folder / f'pci{index}.json').read_bytes())
        require(card['pci'] == dict(witness, global_pool_kib=201310208) and
                [witness[key] for key in ('vendor', 'device', 'revision')] == ['0x1002', '0x74a1', '0x00'] and
                card['sku'] == sku and card['power_cap_w'] == 750 and card['runtime'] == 70125424 and
                card['compute_mode'] == 'SPX' and card['memory_mode'] == 'NPS1', 'D21b refusal')
    return node, binding, sha((folder / 'receipt.json').read_bytes())


def prepare(group, kind, spec, tag):
    require(not path(group, 'revocation.json').exists(), 'revoked registration')
    node, binding, receipt = inventory(spec)
    sku = binding['d21b']['sku']
    files = stage(group, sku)
    command = ['python3', '-B', f'../../stage/{group}/dispatch.py', group, kind]
    plan = dict(schema='sweep12s/job/1', panel=group, kind=kind, commands={tag: command}, files=files,
                binding=binding, inventory=receipt, ordinals=sorted(binding['devices'], key=int),
                worker_sha256=sha(stratum.variant(source('orchestration/slurm_worker.py'), sku, True, binding['node_sha256'])), deadline=DEADLINE,
                plan_sha256=sha(verified(path(group, 'plan.json'), OWN)))
    if kind == 'timed':
        gate = parse(verified(path(group, 'gate.json'), OWN))
        prices = verified(path(group, 'prices.json'), OWN)
        require(gate['binding'] == binding and parse(prices)['gate_sha256'] == sha(compact(gate)) and
                parse(prices)['plan_sha256'] == plan['plan_sha256'], 'wrong gate or price')
        plan.update(prices_sha256=sha(prices), gate_sha256=sha(compact(gate)))
    return node, plan


def submit(group, tag, host, node, plan, file, *, campaign=None):
    own, data, remote_root = (campaign.OWN, campaign.DATA, campaign.REMOTE) if campaign else (OWN, DATA, REMOTE)
    require(shutil.disk_usage('/').free >= 50 * 2**30, 'disk headroom')
    require(plan['binding']['node_sha256'] != '2124a8df25ec948bb2873391f6bf41334f0eb71683df3636f890a67671cad1ca', 'D21 priority')
    subprocess.run([PTQ, 'check-frozen', file], check=True)
    if plan['kind'] == 'gate' and not campaign:
        register(group, False, True)
    tip = git('rev-parse', own)
    require(git('rev-parse', 'HEAD') == tip and verified(file, tip) == compact(plan), 'push first')
    directory = data / 'jobs' / tag
    directory.mkdir(parents=True)
    prior = dict(prediction=str(file.relative_to(ROOT.parent)), sha256=sha(compact(plan)), commit=tip)
    (directory / 'prior.json').write_bytes(compact(prior))
    (directory / 'freeze.json').write_bytes(compact(plan))
    alternate = campaign is not None or plan['binding']['node_sha256'] == stratum.SECOND
    profile = 'pt-data/codex-sweep12s/sdk' if alternate else 'pt-data/codex-burst11/sdk/opt/rocm-7.1.0'
    worker = campaign.worker() if campaign else stratum.variant(source('orchestration/slurm_worker.py'), plan['binding']['d21b']['sku'], True, plan['binding']['node_sha256'])
    require(sha(worker) == plan['worker_sha256'], 'unregistered worker')
    (directory / 'worker.py').write_bytes(worker)
    (directory / 'orchestration/bin').mkdir(parents=True)
    (directory / 'orchestration/bin/ptq').write_bytes(verified(PTQ, tip))
    command = shlex.join(plan['commands'][tag])
    (directory / 'batch.sh').write_text(f'''#!/bin/bash
set -euo pipefail
umask 077
test "$SLURM_ARRAY_TASK_ID" = 0
test "$SLURM_JOB_NAME" = pt-{tag}
printf '%s\\n' "$SLURM_JOB_ID" >started
trap 'printf "%s\\n" "$?" >result.tmp; mv result.tmp result' EXIT
export PT_CPU_ONLY=0 PT_SLURM_CAMPAIGN=codex-burst12 LC_ALL=C
export ROCM_PATH="$HOME/{profile}"
export PATH="$ROCM_PATH/bin:$ROCM_PATH/llvm/bin:$PATH"
export LD_LIBRARY_PATH="$ROCM_PATH/lib:$ROCM_PATH/llvm/lib${{LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}}"
timeout -k 10s 575s python3 -B worker.py mi300x {tag} {command}
''')
    if plan['kind'] == 'timed':
        pushed = int(git('reflog', 'show', '-1', '--date=unix', '--format=%gd', own).split('@{')[1].split('}')[0])
        require(time.time() >= pushed + 60, 'D13: wait 60 seconds after push')
    remote = f'{remote_root}/jobs/{tag}'
    subprocess.run([*SSH, host, f'umask 077; mkdir {remote}'], check=True)
    for folder, target in [(directory, remote), (data / 'stage' / group, f'{remote_root}/stage/{group}')]:
        subprocess.run(['rsync', '-a', '-e', shlex.join(SSH), str(folder) + '/', f'{host}:{target}/'], check=True)
    call = f'cd {remote} && sbatch --parsable --exclusive --array=0 --nodes=1 --nodelist={node} --ntasks=1 --no-requeue --time=00:10:00 --mem=0 --output=job.log --job-name=pt-{tag} --cpus-per-task=12 --gres=gpu:gfx942-mi300x:8 batch.sh'
    if alternate:
        call = call.replace('--gres=gpu:gfx942-mi300x:8', '--partition=mi300x --gres=gpu:mi300:8')
    job = subprocess.check_output([*SSH, host, call], text=True).strip().split(';')[0]
    require(job.isdigit(), 'unexpected sbatch reply')
    (directory / 'id').write_text(job + '\n')
    print(tag, job)


def fetch(tag, host, *, data=DATA, remote=REMOTE):
    folder = data / 'jobs' / tag
    job = (folder / 'id').read_text().strip()
    require(job.isdigit(), 'missing submission')
    status = subprocess.check_output([*SSH, host, f"squeue --me -h -r -j {job} -o '%i %j %t %M'; sacct -D -X -nP -j {job} -o JobID,JobName,State,ExitCode,Elapsed,Start,End"], text=True)
    print(status)
    (folder / 'accounting').write_text(status)
    subprocess.run(['rsync', '-a', '-e', shlex.join(SSH), f'{host}:{remote}/jobs/{tag}/', str(folder / 'out') + '/'], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    parser.add_argument('kind', choices=['gate', 'timed'])
    parser.add_argument('inventory')
    mode = parser.add_mutually_exclusive_group()
    for action in ('write', 'submit', 'fetch'):
        mode.add_argument('--' + action, action='store_true')
    args = parser.parse_args()
    file = path(args.group, args.kind + '-freeze.json')
    tag = f's12-{args.group.lower()}-{args.kind}'
    if args.fetch:
        fetch(tag, os.environ['PT_SLURM_HOST'])
    else:
        node, plan = prepare(args.group, args.kind, args.inventory, tag)
        if args.submit:
            submit(args.group, tag, os.environ['PT_SLURM_HOST'], node, plan, file)
        elif args.write:
            save(file, compact(plan), True)
            subprocess.run([PTQ, 'freeze', file], check=True)
        print(tag, sha(compact(plan)))
