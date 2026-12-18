#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_gate.py [archive_root] (both blind attempts)."""

from collections import Counter
import json
from pathlib import Path
import sys

from review10_panel import blob, load, require, sha


def opening(lines, case, job):
    command = job['command'].split()
    require(next(lines) == 'CASE ' + case, case)
    packs = {}
    for start in (8, 21):
        arm, _, _, _, _, index, uid, space, groups, width, symbol, packet, _ = command[start:start + 13]
        target = f'{arm} {index} {uid} {symbol}'
        require([next(lines) for _ in range(4)] == [f'ARM {arm}', 'PICK ' + target, 'BIND ' + target,
                                                   f'SPACE {arm} {space}'], case)
        packs[arm] = f'PACK {arm} 0 {symbol} {packet} {groups} {width}'
    gates = {'S': [], 'T': []}
    for pattern in range(4):
        for arm in gates:
            if pattern == 0:
                require(next(lines) == packs[arm], case)
            line = next(lines).split()
            bits = int(line[4])
            require(0 <= bits < 2**32 and line == f'GATE {arm} {pattern} 8 {bits} 8 {bits} 1'.split(), case)
            gates[arm].append([8, bits])
    return gates


def batch(path):
    info = json.loads(path.read_bytes())
    raw = path.with_suffix('.out').read_bytes()
    require(info['cases'] == info['attempted'] == info['completed'] and info['returncode'] == 0
            and info['stdout_sha256'] == sha(raw) and info['stderr_sha256'] == sha(b'')
            and not path.with_suffix('.err').read_bytes() and path.stem.startswith(f"gpu{info['gpu']}-"), path.stem)
    return info, iter(raw.decode().splitlines())


def main(root=Path.home() / 'pt-data/codex-eval10'):
    pin = '749d0a976ef'
    release = json.loads(blob(pin, 'graph/eval10/e-gate.json'))
    rows, work = load(pin)
    for attempt, count, failures in [('blind', 381, [0, 7]), ('blind2', 506, [])]:
        folder = Path(root) / attempt
        run = json.loads((folder / 'run.json').read_bytes())
        require(len(run['codes']) == 8 and [gpu for gpu, status in enumerate(run['codes']) if status] == failures
                and run['jobs_sha256'] == sha(blob(run['commit'], 'graph/eval10/e-jobs.json'))
                == sha(blob(pin, 'graph/eval10/e-jobs.json')), attempt)
        for meta in (run['before'], run['after']):
            require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == [meta['sku']] * 8 and meta['clocks'], attempt)
        results, batches = {}, {}
        paths = sorted(folder.glob('gpu*-*.json'))
        for suffix in ('out', 'err'):
            require({path.with_suffix('.' + suffix) for path in paths} == set(folder.glob('gpu*-*.' + suffix)), suffix)
        for path in paths:
            info, lines = batch(path)
            require(not info['replicate'] and not {'started', 'finished'}.intersection(info)
                    and next(lines) == release['device'] and release['device'].startswith('DEVICE gfx942 304 '), path.stem)
            batches[path.stem] = dict(sha256=sha(path.read_bytes()), stdout=info['stdout_sha256'])
            for case in info['cases']:
                require(case not in results and info['release'] == rows[case]['release'], case)
                gates = opening(lines, case, work['jobs'][case])
                require([next(lines) for _ in range(3)] == ['CALLS S 8 0', 'CALLS T 8 0', 'END ' + case], case)
                results[case] = dict(gates=gates, gpu=info['gpu'], failed=[], pairs={})
            require(next(lines, None) is None, path.stem)
        counts = Counter(item['gpu'] for item in results.values())
        require(len(results) == count and counts.keys() == set(range(8)) - set(failures), attempt)
        if not failures:
            require(results == release['rows'] and run == release['run'] and batches == release['batches']
                    and not release['replicates'] and all((folder / f'ready{gpu}').exists() for gpu in counts)
                    and not (folder / 'abort').exists(), 'release mismatch')
        print(attempt, run['commit'][:11], len(batches), 'batches', count * 8, 'gates', counts)


if __name__ == '__main__':
    main(*sys.argv[1:])
