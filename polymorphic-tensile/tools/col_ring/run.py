#!/usr/bin/env python3
"""Usage: run.py verify [CELL ...] | bench [CELL ...]. One gpu-lock per cell or eight-block chunk."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from evidence import Trace, check_manifest, load
from layout import CELLS, DATA, EDIT, SQUARE
from panel import BUILD, TOOLS, digest, ensure


CLIENT = BUILD / 'client'
RAW = DATA / 'raw'
TEARDOWN = 'Warning: Resource leak detected by SharedSignalPool, 2 Signals leaked.\n'


def fingerprint():
    manifest = load((DATA / 'manifest.json').read_text())
    check_manifest(manifest)
    files = [CLIENT, BUILD / 'release/library/libhipblaslt.so', TOOLS / 'client.cpp',
             TOOLS / 'generate.py', TOOLS / 'panel.py']
    if SQUARE:
        files.extend([TOOLS / 'layout.py', TOOLS / 'square.py'])
    for variant, folder in enumerate(('base', EDIT)):
        root = BUILD / folder
        files.extend(sorted(path for path in (root / 'library').rglob('*') if path.is_file()))
        for item in manifest.values():
            bundle = root / 'library/gfx1201' / item['bundle']
            image = root / (item['bundle'][:-3] + '.hsaco')
            ensure(bundle in files and digest(image.read_bytes()) == item['images'][variant], 'wrong built object')
    hash_state = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode())
    for path in files:
        hash_state.update(str(path.relative_to(BUILD if BUILD in path.parents else TOOLS)).encode() + b'\0')
        hash_state.update(hashlib.sha256(path.read_bytes()).digest())
    return manifest, hash_state.hexdigest()


def invoke(name, item, stage, suffix, *extra):
    case = CELLS[name]
    args = [CLIENT, stage, name, case.pin.dtype, item['symbol'], case.rows, case.columns, case.depth,
            case.pin.height, case.pin.width, case.pin.depth, case.threads, item['scoped'], case.pin.uid, *extra]
    paths = [BUILD / 'release' / directory for directory in ('library', 'tensilelite', 'origami')]
    env = dict(PATH=os.environ['PATH'], HOME=str(Path.home()), PANEL_UNDER_LOCK='1',
               LD_LIBRARY_PATH=':'.join(map(str, paths)) + ':/opt/rocm/lib')
    if stage == 'probe':
        env['TENSILE_DB'] = '0x8040'
        env['HIPBLASLT_TENSILE_LIBPATH'] = str(BUILD / (EDIT if suffix == 'R' else 'base') / 'library/gfx1201')
        if SQUARE and suffix in ('C', 'R'):
            env['TENSILE_FIXED_STAGGERU'] = str(case.band)
    result = subprocess.run(list(map(str, args)), env=env, capture_output=True, text=True, timeout=90)
    path = RAW / name / f'{suffix}.log'
    path.write_text(result.stdout)
    if result.returncode or result.stderr not in ('', TEARDOWN):
        (RAW / name / f'{suffix}.error').write_text(f'exit={result.returncode}\n{result.stderr}')
        raise RuntimeError(f'client failure {name}/{suffix}: {result.returncode}, see raw error')
    ensure(not path.with_suffix('.error').exists(), 'unresolved failed invocation')
    if result.stderr:
        warning = DATA / 'warnings' / name / suffix
        warning.parent.mkdir(parents=True, exist_ok=True)
        warning.write_text(result.stderr)
    return result.stdout


def verify(name, item, build):
    folder = RAW / name
    folder.mkdir(parents=True, exist_ok=True)
    ensure(not (folder / 'gate.json').exists(), 'gate already exists')
    probes, device = {}, None
    for arm in 'ACR':
        text = invoke(name, item, 'probe', arm, arm)
        trace = Trace(text, name, item, 'probe', device)
        probes[arm] = trace.probe(arm)
        device = trace.device
    record = dict(build=build, probes=probes, device=device)
    text = replay(name, item, record, None)
    record['verify'] = text
    (folder / 'gate.json').write_text(json.dumps(record, sort_keys=True) + '\n')


def replay(name, item, gate, chunk):
    stage = 'verify' if chunk is None else 'bench'
    suffix = 'verify' if chunk is None else f'chunk{chunk}'
    images = [BUILD / variant / (item['bundle'][:-3] + '.hsaco') for variant in ('base', EDIT)]
    probes = gate['probes']
    text = invoke(name, item, stage, suffix, *images, probes['A']['packet'], probes['C']['packet'],
                  -1 if chunk is None else chunk, CELLS[name].launches)
    trace = Trace(text, name, item, stage, gate['device'])
    validations, _ = trace.replay(chunk, probes)
    if chunk is None:
        print(name, 'observed index', item['scoped'], 'bad columns (elements):',
              {arm: counts[0] for arm, counts in validations['columns'].items()}, flush=True)
    return text


def read_gate(name, item, build):
    folder = RAW / name
    ensure(not list(folder.glob('*.error')), 'unresolved failure')
    gate = load((folder / 'gate.json').read_text())
    ensure(set(gate) == {'build', 'probes', 'device', 'verify'} and gate['build'] == build, 'stale gate')
    probes = {}
    for arm in 'ACR':
        raw = (folder / f'{arm}.log').read_text()
        probes[arm] = Trace(raw, name, item, 'probe', gate['device']).probe(arm)
    ensure(probes == gate['probes'] and gate['verify'] == (folder / 'verify.log').read_text(), 'stale probe')
    Trace(gate['verify'], name, item, 'verify', gate['device']).replay(None, probes)
    return gate


def bench(name, item, build, chunk):
    ensure(0 <= chunk < CELLS[name].locks, 'chunk index')
    gate = read_gate(name, item, build)
    folder = RAW / name
    path = folder / f'chunk{chunk}.log'
    ensure(not path.exists(), 'already acquired this chunk')
    text = replay(name, item, gate, chunk)
    (folder / f'chunk{chunk}.sha256').write_text(digest((build + text).encode()) + '\n')
    print(name, 'complete chunk', chunk, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('verify', 'bench'))
    parser.add_argument('cells', nargs='*')
    parser.add_argument('--locked', type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    names = args.cells or list(CELLS)
    ensure(len(set(names)) == len(names) and set(names) <= CELLS.keys(), 'bad cell list')
    if args.locked is not None:
        ensure(os.environ.get('PANEL_UNDER_LOCK') == '1' and len(names) == 1, 'missing lock')
        name, = names
        manifest, build = fingerprint()
        item = manifest[str(CELLS[name].index)]
        if args.stage == 'verify':
            ensure(args.locked == -1, 'verify chunk')
            verify(name, item, build)
        else:
            bench(name, item, build, args.locked)
        return
    if args.stage == 'bench':
        manifest, build = fingerprint()
        for name, case in CELLS.items():
            read_gate(name, manifest[str(case.index)], build)
    lock = TOOLS.parent / 'codex_remap/locked.sh'
    for chunk in ([-1] if args.stage == 'verify' else range(max(CELLS[name].locks for name in names))):
        for name in names:
            if chunk >= CELLS[name].locks:
                continue
            folder = RAW / name
            commitment = folder / ('gate.json' if chunk < 0 else f'chunk{chunk}.sha256')
            if not commitment.exists():
                print('acquiring', name, chunk, flush=True)
                result = subprocess.run([lock, Path(__file__).resolve(), args.stage, name, '--locked', str(chunk)],
                                        env={**os.environ, 'PATH': '/opt/rocm/bin:' + os.environ['PATH']})
                if result.returncode:
                    sys.exit(result.returncode)


if __name__ == '__main__':
    main()
