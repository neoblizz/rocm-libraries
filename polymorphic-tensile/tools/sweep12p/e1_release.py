"""Usage: tools/cover11/cpu.sh python3 -B -m sweep12p.e1_release [--write|--publish]."""

import argparse
from collections import Counter
import json
from pathlib import Path

from eval10.release import origin_push
from eval12 import pool
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from sweep12p import e1_pool, e1_stage


DATA = Path.home() / 'pt-data/codex-sweep12p'
OUT = pool.path('P01', '').parent
FILE = OUT / 'e1-freeze.json'


def meta(file):
    data = json.loads(file.read_bytes(), strict=False)
    require(set(data) == {'sku', 'power_cap_w', 'time', 'clocks'} and data['power_cap_w'] == [750] * 8 and
            data['sku'] == 'M3000100' and 'GPU[0]' in data['clocks'], 'bad pool metadata')
    return data


def freeze():
    folder = DATA / 'e1-gate'
    payload = (DATA / 'e1.json').read_bytes()
    jobs = parse(payload)
    require(jobs == e1_stage.payload() and len(jobs) == 272, 'job drift')
    audit = (folder / 'audit.jsonl').read_bytes()
    records = list(map(parse, audit.splitlines()))
    require(len(records) == 544, 'incomplete gate')
    frames = []
    for index, job in enumerate(jobs):
        case = job['case']
        proofs = {}
        for offset, arm in enumerate('ST'):
            entry = records[2 * index + offset]
            require((entry['index'], entry['case'], entry['arm'], entry['gpu']) == (index, case, arm, 0), 'gate order')
            if 'refusal' not in entry:
                stages = entry['stages']
                require(entry['capture'] == sha((folder / f'{case}-{arm}').read_bytes()), 'different capture')
                packets = [record for record in job['records'] if record[1] == arm]
                for ordinal, (stage, record) in enumerate(zip(stages, packets, strict=True)):
                    image = stage['image'] in job['helpers'].values() if ordinal else stage['image'] == job['image']
                    symbol = sha(record[8].encode()) if ordinal else record[8]
                    width = int(record[7])
                    require(image and stage['symbol'] == symbol and stage['workspace'] == int(record[5]) and
                            stage['args'] == sha(bytes.fromhex(record[9])) and
                            stage['launch'] == f'{width * int(record[6])} 1 1 {width} 1 1 0 0', 'wrong stage')
            proofs[arm] = entry
        frames.append(dict(case=case, flags=job['flags'], witness=proofs,
                           admitted=all('stages' in entry for entry in proofs.values())))
    devices = parse(verified(pool.path('SG2', 'gate.json'), 'HEAD'))['pci']
    pool.validate_pci(devices)
    files = ['e1_pool.py', 'e1_stage.py', 'e1_trace.cpp', 'e1_time.py', 'e1_run.sh']
    return dict(schema='sweep12p/e1-freeze/1', panel='E1', purpose='Exposed verification only, no selection or pricing',
                sample=sha(verified(OUT / 'e1-sample.json', 'HEAD')), payload=sha(payload), gate_sha256=sha(audit),
                sources={name: sha((ROOT / 'tools/sweep12p' / name).read_bytes()) for name in files},
                binaries={file.name: digest for file, digest in e1_pool.EXPECTED.items()},
                tracer='f58fe9896c033c9ac518f07fcb17a7f25c97a54656f4c3d5307c727b1bdb43f7',
                client=git('rev-parse', 'f117d96005a'), host=git('rev-parse', '5ecc792883c8'), rocm='7.2.0',
                pci=devices, gpu=0, machine='primary MI300X pool', flags=['-j', '4', '-i', '48', '--use_gpu_timer', '1'],
                order=['ST'] * 5, rows=frames, before=meta(folder / 'before-0.json'),
                precision='ln(median(T)/median(S)) of five printed per-call means in us per arm, no rounding',
                noise='Per-arm sample SD of five ln(us) measurements, divisor 4; descriptive only',
                refusals='Any missing slot, identity mismatch or invalid result fails that row; no gap or replacement',
                scales='Mode, pointer slots and aliasing; not device values. Witness at untimed gate only.',
                after=meta(folder / 'after-256.json'), rule='S43/S45 ten fresh invocations; no retries. Zero or refusal disagrees; '
                'pass at >=255/272; report finite complete magnitude gap only, SD descriptive')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    result = freeze()
    raw = compact(result)
    save(FILE, raw, args.write)
    print(sha(raw), Counter(row['admitted'] for row in result['rows']))
    if args.publish:
        pin = git('log', '--diff-filter=A', '--format=%H', '--', str(FILE.relative_to(ROOT.parent)))
        require(verified(FILE, pin) == raw, 'not published')
        witness = origin_push(pool.branch('P01'), pin)
        save(DATA / 'e1-witness.json', compact(dict(publication=witness, sha256=sha(raw))), True)
