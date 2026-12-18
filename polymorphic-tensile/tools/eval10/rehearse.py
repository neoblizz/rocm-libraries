#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.rehearse  # CPU, exposed C archive only"""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from eval10.gate import GPUS, read
from graph_origami.evidence import require, verified
from perfwave9 import trace, worker
from perfwave9.panel import compact


def replay(folder):
    archive = worker.WORK / 'C2'
    reference = trace.collect(archive)
    require(compact(reference) == verified(worker.RECORDS / 'c-C.json', '747badb1544'), 'wrong C archive')
    jobs = read(worker.RECORDS / 'c-jobs.json')
    jobs['replicate'] = sorted(reference['replicates'])
    counts = Counter()
    args = SimpleNamespace(folder=folder, mode='C', lane='c', timed=True, gpus=GPUS)

    def archived(argv, **kwargs):
        require(argv == [None, 'measure'], 'not the CPU-only replay')
        gpu = int(kwargs['env']['PT_GPU'])
        name = f'gpu{gpu}-{counts[gpu]:04}'
        counts[gpu] += 1
        batch = read(archive / (name + '.json'))
        require(kwargs['input'] == ''.join(jobs['jobs'][case]['command'] + '\n'
                                           for case in batch['cases']).encode(), 'batch drift')
        if batch['replicate']:
            require(all((folder / f'primary{device}.json').exists() for device in GPUS), 'early replica')
        return SimpleNamespace(stdout=(archive / (name + '.out')).read_bytes(), stderr=b'', returncode=0)

    with patch.object(worker.subprocess, 'run', archived), ThreadPoolExecutor(max_workers=8) as pool:
        tasks = [pool.submit(worker.dispatch, args, jobs, dict(PT_GPU=str(gpu)), None, gpu, True) for gpu in GPUS]
        worker.write(folder / 'release.json', dict(started=worker.utc()))
        for task in tasks:
            task.result()
    require(sum(counts.values()) == len(reference['batches']), 'lost batch')
    for name in reference['batches']:
        current = read(folder / (name + '.json'))
        original = read(archive / (name + '.json'))
        require(all(current[key] == value for key, value in original.items() if key not in ('started', 'finished')),
                'replay differs')
    print('CPU only; exposed C', dict(batches=sum(counts.values()), primary=len(reference['rows']),
                                      repeats=len(reference['replicates']), devices=len(counts)))


if __name__ == '__main__':
    with TemporaryDirectory() as scratch:
        replay(Path(scratch))
