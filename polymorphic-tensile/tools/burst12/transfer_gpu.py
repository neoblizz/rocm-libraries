"""Usage: ptslurm submit mi355x TAG --freeze PLAN -- python3 -B ../../stage/transfer_gpu.py gate|first|repeat."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from types import SimpleNamespace

import perf_worker as worker
from w import clock_sample, require, sha


def runtime(base, plan, bus):
    build = base / 'equality-build/build'
    binary = base / 'jobs/m12-packets/probe'
    sdk = Path(os.environ['ROCM_PATH'])
    env = dict(os.environ, LD_LIBRARY_PATH=f'{build}/library:{build}/tensilelite:{sdk}/lib:{sdk}/llvm/lib',
               PT_GPU='0', PT_PERFWAVE_BUS=bus, PT_PERFWAVE_INPUTS=str(base / 'jobs'),
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    require('HARNESS_DB' not in env and not any(name.startswith(('TENSILE_', 'HIPBLASLT_')) for name in env),
            'unexpected runtime override')
    links = subprocess.check_output(['ldd', '-r', binary], env=env, stderr=subprocess.STDOUT, text=True)
    Path('links').write_text(links)
    require(not re.search(r'not found|undefined symbol', links), 'link failure')
    paths = [Path(item).resolve() for item in re.findall(r' => (\S+) \(0x', links)]
    for library in (build / 'library/libhipblaslt.so', build / 'tensilelite/libtensilelite-host.so', sdk / 'lib/libamdhip64.so'):
        require(paths.count(library.resolve()) == 1 and sha(library) == plan['libraries'][library.name], 'library changed')
    for name in {case['release'] for case in plan['jobs'].values()}:
        folder = base / 'jobs' / ('m12-build-' + name) / 'tables'
        require({str(path.relative_to(base)) for path in folder.iterdir()} ==
                {path for path in plan['files'] if path.startswith(str(folder.relative_to(base)) + '/')}, 'release changed')
    return env, binary


def sequence(plan, env, binary):
    phase = plan['phase']
    folder = Path('batches')
    folder.mkdir()
    args = SimpleNamespace(lane='p5', timed=phase != 'gate', folder=folder)
    for index, key in enumerate(plan['order']):
        release = 'm12-build-' + plan['jobs'][key]['release'] + '/tables'
        rest = worker.batch(args, env, binary, plan['jobs'], 0, release, [key], index,
                            replicate=phase == 'repeat', blind=not args.timed)
        path = folder / f'gpu0-{index:04}'
        record = json.loads(path.with_suffix('.json').read_bytes())
        require(not rest and record['returncode'] == 0 and record['completed'] == [key], 'probe failure')
        gates = [line for line in path.with_suffix('.out').read_text().splitlines() if line.startswith('GATE ')]
        require(len(gates) == 8 and all(line.endswith(' 1') for line in gates), 'failed gate')
        if args.timed:
            require(gates == plan['gates'][key], 'gate fingerprints changed')


def main(phase):
    require(os.environ['PT_CPU_ONLY'] == '0' and Path(os.environ['PT_JOB_DIR']) == Path.cwd(), 'allocation')
    plan = json.loads(Path('freeze.json').read_bytes())
    event, = Path('orchestration/ledger/ledger.jsonl').read_bytes().splitlines()
    start = json.loads(event)
    bus = json.loads(Path('hip0').read_bytes())['bus']
    card = plan['binding']['devices']['0']
    pci = json.loads(Path('pci0.json').read_bytes())
    require(phase == plan['phase'] and phase in ('gate', 'first', 'repeat') and start['gpu'] == '0'
            and start['kind'] == ('gate-start' if phase == 'gate' else 'timed-start')
            and start['sha256'] == sha(Path('freeze.json')) and start['binding'] == plan['binding']
            and start['job'] == os.environ['SLURM_JOB_ID'] and start['tag'] == Path.cwd().name
            and (phase == 'gate' or os.environ['PT_PERFWAVE_FROZEN'] == start['sha256']), 'job mismatch')
    require(dict(pci, global_pool_kib=301973504) == card['pci'] and pci['device'] == '0x75a3' and pci['revision'] == '0x00'
            and card['bus_sha256'] == hashlib.sha256(bus.encode()).hexdigest() and card['runtime'] == 70253211,
            'different physical GPU')
    env, binary = runtime(Path.cwd().parents[1], plan, bus)
    with ThreadPoolExecutor(max_workers=1) as executor, Path('clocks.jsonl').open('x') as samples:
        task = executor.submit(sequence, plan, env, binary)
        while not task.done():
            print(json.dumps(clock_sample(bus)), file=samples, flush=True)
            time.sleep(.2)
        task.result()


if __name__ == '__main__':
    main(*sys.argv[1:])
