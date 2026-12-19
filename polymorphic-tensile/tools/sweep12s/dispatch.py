#!/usr/bin/env python3
"""Usage: staged by sweep12s.transport on a pinned compute node; dispatch.py S01 gate|timed."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

import d21
from w import require, sha, utc


def sample(buses, stop):
    with Path('load.jsonl').open('x') as stream:
        while not stop.is_set():
            values = {gpu: int((Path('/sys/bus/pci/devices') / bus / 'gpu_busy_percent').read_text())
                      for gpu, bus in buses.items()}
            print(json.dumps(dict(time=utc(), busy=values)), file=stream, flush=True)
            stop.wait(.5)


def main(group, action):
    base = Path.cwd().parents[1]
    plan = json.loads(Path('freeze.json').read_bytes())
    event, = Path('orchestration/ledger/ledger.jsonl').read_bytes().splitlines()
    event = json.loads(event)
    require(plan['panel'] == group and action == plan['kind'] and action in ('gate', 'timed') and
            event['kind'] == action + '-start' and event['job'] == os.environ['SLURM_JOB_ID'] and
            event['sha256'] == sha(Path('freeze.json')) and event['binding'] == plan['binding'] and
            event['tag'] == Path.cwd().name and os.environ['PT_CPU_ONLY'] == '0', 'missing Slurm admission')
    buses = d21.bus_map(plan, Path.cwd())
    source = base / 'stage' / group
    data = json.loads((source / 'jobs.json').read_bytes())
    equality = group == 'S05'
    abis = {'x3f': 'abi3f', 'x3s': 'abi3s'} if equality else {'x1': 'abi1'}
    if int(group[1:]) >= 7:
        abis = {'x3f': 'abi3f'}
    if plan['schema'] == 'sweep13/job/1':
        wire, abi = {'P17': ('b4e', 'abi4aux'), 'P19': ('b9g', 'abi9grad'),
                     'P20': ('b1', 'abi4m'), 'K01': ('x1', 'abi1')}[group]
        abis = {wire: abi}
    require(data['builds'].keys() == abis.keys(), 'wrong probe set')
    if equality:
        require(set(buses) == set(range(8)) and {job['forced_gpu'] for job in data['jobs'].values()} == set(buses)
                and all(job['wire'] == ('x3f' if job['forced_gpu'] < 4 else 'x3s') for job in data['jobs'].values()),
                'mixed Equality lanes')
    packet = b''
    for wire, abi in abis.items():
        d21.ABIS[wire] = abi
        env, binary = d21.runtime(base, wire, dict(data, build=data['builds'][wire]))
        request = source / (wire + '.input' if equality else 'input')
        stream = subprocess.check_output([binary.parent / 'pack', env['PT_PERFWAVE_INPUTS']], env=env,
                                         input=request.read_bytes())
        require(hashlib.sha256(stream).hexdigest() == data['builds'][wire]['packets_sha256'],
                'wrong packet segment')
        packet += stream
        if equality:
            Path('links').rename('links-' + wire)
    if equality:
        binary = source / 'eqprobe.sh'
    require(packet == (source / 'packets.tsv').read_bytes(), 'different serialized launch')
    timed = action == 'timed'
    if timed:
        require(os.environ['PT_PERFWAVE_FROZEN'] == event['sha256'], 'missing release')
        env['PT_PERFWAVE_FROZEN'] = event['sha256']
    stop = threading.Event()
    monitor = threading.Thread(target=sample, args=(buses, stop))
    monitor.start()
    try:
        assigned = {gpu: buses[gpu] for gpu in plan.get('lanes', buses)}
        d21.run_set(Path('st'), data, env, binary, assigned, timed)
    finally:
        stop.set()
        monitor.join()


if __name__ == '__main__':
    main(*sys.argv[1:])
