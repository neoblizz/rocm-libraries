#!/usr/bin/env python3
"""Usage: python3 -B run.py bind --candidate SHA | verify | bench. Each acquisition takes gpu-lock."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from checks import (CASES, LOCKS, MANIFEST, PANEL, PLAN, RAW, ROOT, STORAGE, TOOLS, check_gate,
                    check_probes, digest, ensure, load, plan, replay, signature, validate)

CLIENT = ROOT / 'client'
FRONTEND = ROOT / 'release/library/libhipblaslt.so.1'
HOSTS = {key: ROOT / directory / 'tensilelite/libtensilelite-host.so.1'
         for key, directory in [('host', 'release'), ('patched_host', 'handoff')]}


def fingerprint(candidate):
    manifest = load((STORAGE / 'square/manifest.json').read_text())
    ensure(signature(manifest) == signature(MANIFEST), 'changed manifest')
    files = set()
    for index, variant in enumerate(('base', 'square')):
        folder = ROOT / variant
        files.update(entry for entry in (folder / 'library').rglob('*') if entry.is_file())
        for item in manifest.values():
            image = folder / (item['bundle'][:-3] + '.hsaco')
            ensure(folder / 'library/gfx1201' / item['bundle'] in files, 'missing device bundle')
            ensure(digest(image.read_bytes()) == item['images'][index], 'unexpected replay image')
            files.add(image)
    sources = [TOOLS / 'client.cpp', TOOLS.parent / 'col_ring/client.cpp', ROOT / 'probe_support.hpp']
    return dict(baseline='2722efdab34', candidate=candidate, client=digest(CLIENT.read_bytes()),
                frontend=digest(FRONTEND.read_bytes()), sources=signature([digest(path.read_bytes()) for path in sources]),
                images=signature({str(path.relative_to(ROOT)): digest(path.read_bytes()) for path in files}),
                **{key: digest(path.read_bytes()) for key, path in HOSTS.items()})


def invoke(name, stage, info, *extra, probe=None):
    case = CASES[name]
    linked = 'patched_host' if probe in ('P', 'control') else 'host'
    host = HOSTS[linked]
    paths = [FRONTEND.parent, host.parent, ROOT / 'release/origami', Path('/opt/rocm/lib')]
    env = dict(PATH=os.environ['PATH'], HOME=str(Path.home()), PANEL_UNDER_LOCK='1',
               LD_LIBRARY_PATH=':'.join(map(str, paths)))
    if probe:
        variant = 'square' if probe == 'T' else 'base'
        env.update(TENSILE_DB='0x8040', HIPBLASLT_TENSILE_LIBPATH=str(ROOT / variant / 'library/gfx1201'))
        if probe == 'T':
            env['TENSILE_FIXED_STAGGERU'] = '8'
        if probe == 'V':
            env['TENSILE_FIXED_STAGGERU_STRIDE_SHIFT'] = '1'
    links = subprocess.check_output(['ldd', CLIENT], env=env, text=True)
    for path in (host, FRONTEND):
        ensure(links.count(f'{path.name} => {path} ') == 1, 'wrong loaded library')
    args = [CLIENT, stage, name, case.pin.dtype, case.item['symbol'], case.rows, case.columns, case.depth,
            case.pin.height, case.pin.width, case.pin.depth, case.threads, case.item['scoped'], case.pin.uid, *extra]
    result = subprocess.run(list(map(str, args)), env=env, capture_output=True, timeout=90)
    text = result.stdout.decode()
    ensure(text.endswith('\n') and '\r' not in text, 'unterminated client output')
    return dict(exit=result.returncode, err=result.stderr.decode(), host=info[linked],
                lines=text[:-1].replace(str(ROOT) + '/', '$BUILD/').split('\n'))


def destination(name, chunk):
    return RAW / name / ('gate.json' if chunk == -1 else f'chunk{chunk}.json')


def read(name, chunk, info):
    path = destination(name, chunk)
    ensure(not path.with_suffix('.pending').exists(), 'interrupted acquisition')
    value = load(path.read_text())
    ensure(set(value) == {'commitment', 'data'} and value['commitment'] == signature(
        [name, chunk, info, value['data']]), 'unbound invocation')
    return value['data']


def acquire(name, chunk, info):
    ensure(os.environ.get('PANEL_UNDER_LOCK') == '1', 'missing lock')
    ensure(fingerprint(info['candidate']) == info, 'build drift')
    case = CASES[name]
    verify = chunk == -1
    path = destination(name, chunk)
    path.parent.mkdir(exist_ok=True, parents=True)
    ensure(not path.exists(), 'repeated acquisition')
    pending = path.with_suffix('.pending')
    pending.touch(exist_ok=False)
    if verify:
        logs = {key: invoke(name, 'probe', info, 'A' if key == 'control' else key, probe=key)
                for key in case.probes}
        pending.write_text(json.dumps(logs))
        probes = check_probes(name, logs, info)
    else:
        probes, _ = check_gate(name, read(name, -1, info), info)
    images = [ROOT / variant / (case.item['bundle'][:-3] + '.hsaco') for variant in ('base', 'square')]
    packets = [probes['A' if arm == 'N' else arm]['packet'] for arm in (case.checked if verify else case.timed)]
    trial = invoke(name, 'verify' if verify else 'bench', info, *images, chunk, case.launches, *packets)
    data = dict(probes=logs, verify=trial) if verify else trial
    pending.write_text(json.dumps(dict(data=data, commitment=signature([name, chunk, info, data]))) + '\n')
    gates, samples = replay(name, trial, probes, info, None if verify else chunk)
    if verify:
        print(name, 'checked', case.item['scoped'], case.pin.uid, 'column mismatches',
              {key: int(result[0]) for key, result in gates['columns'].items()}, flush=True)
    else:
        print(name, 'acquisition', chunk + 1, 'slots', len(samples), flush=True)
    pending.rename(path)


def collect():
    info = plan()
    ensure(fingerprint(info['candidate']) == info, 'artifact drift')
    ensure({path.name for path in RAW.iterdir()} == set(PANEL), 'unexpected data folder')
    panel = dict(build=info, cells={})
    for name in PANEL:
        ensure(set((RAW / name).iterdir()) == {destination(name, chunk) for chunk in range(-1, LOCKS)},
               'incomplete/extra evidence')
        panel['cells'][name] = dict(gate=read(name, -1, info),
                                    chunks=[read(name, chunk, info) for chunk in range(LOCKS)])
    validate(panel)
    return panel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['bind', 'verify', 'bench'])
    parser.add_argument('--candidate')
    parser.add_argument('--locked', nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.stage == 'bind':
        ensure(args.candidate and not args.locked, 'need candidate commit')
        revision = subprocess.check_output(['git', 'rev-parse', '--short=11', args.candidate], text=True).strip()
        info = fingerprint(revision)
        with PLAN.open('x') as stream:
            json.dump(info, stream, indent=2, sort_keys=True)
            stream.write('\n')
        ensure(info == plan(), 'invalid provenance')
        print('Build commitment:', signature(info))
        return
    info = plan()
    if args.locked:
        name, chunk = args.locked
        chunk = int(chunk)
        ensure(chunk == -1 if args.stage == 'verify' else 0 <= chunk < LOCKS, 'invalid acquisition')
        acquire(name, chunk, info)
        return
    if args.stage == 'bench':
        for name in PANEL:
            check_gate(name, read(name, -1, info), info)
    lock = TOOLS.parent / 'codex_remap/locked.sh'
    for chunk in ([-1] if args.stage == 'verify' else range(LOCKS)):
        for name in PANEL:
            if destination(name, chunk).exists():
                read(name, chunk, info)
                continue
            time.sleep(0.3)
            result = subprocess.run([lock, TOOLS / 'run.py', args.stage, '--locked', name, str(chunk)],
                                    env={**os.environ, 'PATH': '/opt/rocm/bin:' + os.environ['PATH']})
            if result.returncode:
                sys.exit(result.returncode)


if __name__ == '__main__':
    main()
