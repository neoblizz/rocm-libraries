#!/usr/bin/env python3
"""Usage: run.py BUILD_ROOT GPU NEW_RUN_DIR [--validate-only] (remote MI300X; see notes/codex-ws.md)."""

import argparse
import fcntl
import json
import os
import subprocess
import time
from pathlib import Path

from evidence import Contract, decode, exact, protocol, require, run_id, sha


def smi(*args):
    return subprocess.run(['/opt/rocm/bin/rocm-smi', *args], text=True, check=True,
                          capture_output=True, timeout=15).stdout


def idle(gpu):
    time.sleep(2)
    usage = decode(smi('-d', gpu, '--showuse', '--json'))['card' + gpu]['GPU use (%)']
    require('No KFD PIDs currently running' in smi('--showpids'), 'KFD busy')
    require(usage == '0', f'GPU not idle: {usage}%')
    return decode(smi('-d', gpu, '--showclocks', '--json'))['card' + gpu]


def setup(root, gpu, contract):
    build = root / 'build-gfx942'
    bench = build / 'clients/hipblaslt-bench'
    library = build / 'Tensile/library/gfx942'
    pins = contract.build['pins'].values()
    for suffix, key in [('co', 'bundle'), ('dat.zlib', 'metadata')]:
        actual = {sha(path) for path in library.glob('TensileLibrary_*_Contraction_*.' + suffix)}
        require(actual == {pin[key] for pin in pins}, 'scoped build does not match pins')
    for cell, digest in contract.build['probes'].items():
        exact(sha(root / f'{cell}.co'), digest, 'witness image')
    env = dict(PATH='/opt/rocm/bin:/usr/bin:/bin', HOME=os.environ['HOME'],
               LD_LIBRARY_PATH=f'{build}/library:/opt/rocm/lib', HIPBLASLT_TENSILE_LIBPATH=str(library),
               HIP_VISIBLE_DEVICES=gpu, OMP_NUM_THREADS='4', OPENBLAS_NUM_THREADS='4')
    linkage = subprocess.check_output(['ldd', bench], text=True, env=env)
    require(f'=> {build}/library/libhipblaslt.so' in linkage and 'not found' not in linkage, 'wrong host')
    env['LD_PRELOAD'] = str(root / 'launch.so')
    return bench, env


def execute(root, out, contract, slot, bench, env):
    cell, arm, phase, _, _ = slot
    path = out / 'current.json'
    require(not path.exists(), 'unexpected trace file')
    image = None
    child = dict(env, WS_TRACE=str(path), WS_KERNEL=contract.plan[cell]['arms'][arm]['kernel'])
    if phase != 'time':
        child['TENSILE_DB'] = '0x200000'
        reference = root / 'reference/usr/lib/x86_64-linux-gnu/openblas-pthread'
        require((reference / 'libblas.so.3').is_file(), 'missing private CPU reference')
        child['LD_LIBRARY_PATH'] = f"{reference}:{child['LD_LIBRARY_PATH']}"
        child['OPENBLAS_NUM_THREADS'] = '8'
    if phase == 'witness':
        child['WS_WITNESS'] = str(root / f'{cell}.co')
        image = sha(Path(child['WS_WITNESS']))
    command = contract.command(slot)
    process = subprocess.run([bench, *command], capture_output=True, text=True, env=child, timeout=180)
    trace = None
    if path.is_file():
        trace = decode(path.read_text())
        path.unlink()
    return dict(slot=list(slot), command=command, rc=process.returncode, stdout=process.stdout,
                stderr=process.stderr, trace=trace, probe=image)


def run(root, gpu, out, validate_only):
    contract = Contract(root)
    bench, env = setup(root, gpu, contract)
    out.mkdir()
    schedule = list(protocol())
    samples = out / 'samples.jsonl'
    clocks = []
    completed = 0
    processes = Path('/sys/class/kfd/kfd/proc')
    require(processes.is_dir(), 'cannot check GPU processes')
    with (root.parent / f'gpu{gpu}.lock').open('a') as lock, samples.open('x') as stream:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for slot in schedule:
            cell, arm, phase, block, position = slot
            if phase == 'time' and validate_only:
                break
            if (phase == 'verify' and arm == 'A') or (phase == 'time' and position == 0 and block == 0):
                clocks.append(idle(gpu))
            require(not any(processes.iterdir()), 'KFD busy')
            result = execute(root, out, contract, slot, bench, env)
            stream.write(json.dumps(result, separators=(',', ':'), allow_nan=False) + '\n')
            stream.flush()
            checked = contract.check(slot, result)
            completed += 1
            if phase != 'time':
                print(slot, checked, flush=True)
            elif position == 5:
                print(cell, 'block', block + 1, 'complete', flush=True)
            time.sleep(0.08)
        clocks.append(idle(gpu))
    environment = dict(device=int(gpu), clocks=clocks, driver=decode(smi('--showdriverversion', '--json')),
                       bench=sha(bench), host=sha(root / 'build-gfx942/library/libhipblaslt.so'),
                       observer=sha(root / 'launch.so'))
    (out / 'environment.json').write_text(json.dumps(environment, indent=2) + '\n')
    if not validate_only:
        manifest = dict(**contract.identity, repeats=6, declared=len(schedule), completed=completed,
                        digest=sha(samples))
        (out / 'complete.json').write_text(json.dumps(manifest, indent=2) + '\n')
        identifier = run_id(out)
        contract.replay(out, identifier)
        print('Retain this run ID separately for replay:', identifier)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('gpu', type=int, choices=range(8))
    parser.add_argument('out', type=Path)
    parser.add_argument('--validate-only', action='store_true')
    options = parser.parse_args()
    run(options.root.resolve(), str(options.gpu), options.out.resolve(), options.validate_only)
