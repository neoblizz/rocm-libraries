#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_gate.py [archive_root [F_gate_revision]] (blind transcripts)."""

from collections import Counter
import json
from pathlib import Path
import sys

from review10_panel import blob, load, require, sha


def opening(lines, case, job):
    command = job['command'].split()
    require(next(lines) == 'CASE ' + case, case)
    packs = {}
    start = command.index('S')
    for expected in 'ST':
        arm, _, _, _, _, index, uid, space, groups, width, symbol, packet, post = command[start:start + 13]
        require(arm == expected, case)
        start += 13
        target = f'{arm} {index} {uid} {symbol}'
        require([next(lines) for _ in range(4)] == [f'ARM {arm}', 'PICK ' + target, 'BIND ' + target,
                                                   f'SPACE {arm} {space}'], case)
        packs[arm] = [f'PACK {arm} 0 {symbol} {packet} {groups} {width}']
        if post != '0':
            width, symbol, packet = command[start:start + 3]
            packs[arm].append(f'PACK {arm} 1 {symbol} {packet} {post} {width}')
            start += 3
    require(command[start:] == ['ST'], case)
    gates = {'S': [], 'T': []}
    for pattern in range(4):
        for arm in gates:
            if pattern == 0:
                require([next(lines) for _ in packs[arm]] == packs[arm], case)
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


def same_arm(blind, timed):
    for group in ('rows', 'replicates'):
        for case, record in timed[group].items():
            require(record['gates'] == blind['rows'][case]['gates'], (group, case, 'cross-run fingerprint drift'))
    require(not timed['gate_fingerprint_changes'], 'unaccounted fingerprint change')


def regression():
    witness = {'S': [[8, 1]] * 4, 'T': [[8, 2]] * 4}
    original = {'example': {'gates': witness}}
    blind = dict(rows=original)
    same_arm(blind, dict(rows=original, replicates=original, gate_fingerprint_changes=[]))
    for group in ('rows', 'replicates'):
        altered = dict(rows=original, replicates=original, gate_fingerprint_changes=[])
        altered[group] = {'example': {'gates': dict(witness, T=[[8, 3]] * 4)}}
        try:
            same_arm(blind, altered)
        except ValueError as error:
            require(error.args[0] == (group, 'example', 'cross-run fingerprint drift'), 'unexpected refusal')
        else:
            raise ValueError('accepted changed same-arm checksum')


def audit(root, lane, pin, gpus, attempts):
    prefix = 'graph/eval10/' + lane.lower()
    release = json.loads(blob(pin, prefix + '-gate.json'))
    rows, work = load(pin, lane)
    for attempt, count, failures in attempts:
        folder = Path(root) / attempt
        run = json.loads((folder / 'run.json').read_bytes())
        require([gpu for gpu, status in zip(gpus, run['codes'], strict=True) if status] == failures
                and run['jobs_sha256'] == sha(blob(run['commit'], prefix + '-jobs.json'))
                == sha(blob(pin, prefix + '-jobs.json')), attempt)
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
                calls = [f'CALLS {arm} 8 {8 if rows[case]["ga"] == 2 and rows[case][field] > 1 else 0}'
                         for arm, field in [('S', 'natural'), ('T', 'parts')]]
                require([next(lines) for _ in range(3)] == calls + ['END ' + case], case)
                results[case] = dict(gates=gates, gpu=info['gpu'], failed=[], pairs={})
            require(next(lines, None) is None, path.stem)
        counts = Counter(item['gpu'] for item in results.values())
        require(len(results) == count and counts.keys() == set(gpus) - set(failures), attempt)
        if not failures:
            for gpu in gpus:
                exit_record = json.loads((folder / f'exit{gpu}.json').read_bytes())
                require(exit_record == dict(gpu=gpu, batches=sum(path.stem.startswith(f'gpu{gpu}-') for path in paths),
                                            kfd_idle=True), gpu)
            require(results == release['rows'] and run == release['run'] and batches == release['batches']
                    and not release['replicates'] and all((folder / f'ready{gpu}').exists() for gpu in counts)
                    and not (folder / 'abort').exists(), 'release mismatch')
        print(attempt, run['commit'][:11], len(batches), 'batches', count * 8, 'gates', counts)


def main(root=Path.home() / 'pt-data/codex-eval10', f_gate=None):
    regression()
    audit(root, 'E', '749d0a976ef', range(8), [('blind', 381, [0, 7]), ('blind2', 506, [])])
    if f_gate:
        audit(root, 'F', f_gate, [6, 7], [('f-blind1', 132, [])])


if __name__ == '__main__':
    main(*sys.argv[1:])
