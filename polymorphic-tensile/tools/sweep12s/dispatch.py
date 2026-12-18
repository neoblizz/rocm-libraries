#!/usr/bin/env python3
"""Usage: staged by sweep12s.transport on a pinned compute node; dispatch.py S01 gate|timed."""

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
    data['build'] = data['builds']['x1']
    env, binary = d21.runtime(base, 'L4', data)
    packet = subprocess.check_output([binary.parent / 'pack', env['PT_PERFWAVE_INPUTS']], env=env,
                                     input=(source / 'input').read_bytes())
    require(packet == (source / 'packets.tsv').read_bytes(), 'different serialized launch')
    timed = action == 'timed'
    if timed:
        require(os.environ['PT_PERFWAVE_FROZEN'] == event['sha256'], 'missing release')
        env['PT_PERFWAVE_FROZEN'] = event['sha256']
    stop = threading.Event()
    monitor = threading.Thread(target=sample, args=(buses, stop))
    monitor.start()
    try:
        d21.run_set(Path('st'), data, env, binary, buses, timed)
    finally:
        stop.set()
        monitor.join()


if __name__ == '__main__':
    main(*sys.argv[1:])
