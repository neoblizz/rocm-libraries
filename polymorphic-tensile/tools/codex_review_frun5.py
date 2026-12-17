#!/usr/bin/env python3
"""Usage: codex_review_frun5.py [--measure PUBLICATION] [--release RELEASE] — read F receipts only."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from statistics import mean, median, stdev
import struct
import subprocess
from tempfile import TemporaryDirectory

import yaml

from codex_review_backtest5 import statistics
from codex_review_freeze5 import BASE, parse, sha
from codex_review_fresh5 import FRESH, REGISTER
from codex_review_library import ALPHABET, LLVM, encoded, unbundle
from codex_review_pub4 import ancestor, git, published
from codex_review_queue import require
from codex_review_r2pins import metadata
from codex_review_score4 import Contrast, bootstrap


MODEL = 'dcc13e3a69b'
PRICES = '009712c7438'
GATED = '5f7f80c5e92'
ROOT = 'graph/origami/fresh-'
BUILD = ROOT + 'build-v2.json'
PREDICT = ROOT + 'predictions.json'
GATE = ROOT + 'gate.json'
MEASURE = ROOT + 'measure.json'
INTERRUPTED = 'F-6636724d3ff1'


def digest(value):
    return sha256((json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()).hexdigest()


def stamp(text):
    parsed = datetime.fromisoformat(text)
    require(parsed.tzinfo == timezone.utc and parsed.isoformat() == text, 'noncanonical clock')
    return parsed


def commit_time(revision):
    return datetime.fromisoformat(git('show', '-s', '--format=%cI', revision).decode().strip())


def abi(release, kernels, manifest):
    library = release / 'Tensile/library/gfx1201'
    for folder, digests in [(release, manifest['libraries']), (library, manifest['objects'])]:
        for name, expected in digests.items():
            require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'invalid release path')
            require(sha256((folder / name).read_bytes()).hexdigest() == expected, 'release bytes ' + name)
    entries = metadata(library, {kernel['index'] for kernel in kernels.values()})
    symbols = {entry['kernelName']: encoded(entry['solutionUid']) for entry in entries.values()}
    verified = set()
    for name in sorted({record['object'] for record in manifest['abi'].values()}):
        require(name in manifest['objects'], 'unbound code object')
        with TemporaryDirectory() as tmp:
            unbundle(library / name, 1201, Path(tmp))
            raw = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', Path(tmp) / 'bundle.hsaco'], text=True)
        for document in raw.split('AMDGPU Metadata:\n')[1:]:
            data = yaml.load(document.lstrip().split('\n...')[0], Loader=yaml.CSafeLoader)
            for entry in data['amdhsa.kernels']:
                if entry['.name'] not in symbols:
                    continue
                uid = symbols[entry['.name']]
                parts = entry['.args']
                expected = dict(object=name, symbol_sha256=sha256(entry['.name'].encode()).hexdigest(),
                                packed=152, args_sha256=digest(parts))
                require(uid not in verified and expected == manifest['abi'][uid] and
                        expected['symbol_sha256'] == kernels[uid]['symbol_sha256'], 'symbol or ABI mismatch')
                offsets = {arg['.name']: arg['.offset'] for arg in parts}
                require(len(offsets) == len(parts) and [offsets[key] for key in
                        ('Gemm info', 'kernel info0', 'kernel info1', 'numWG')] == [0, 4, 8, 12] and
                        parts[-1]['.name'] == 'batchOffsetB' and entry['.kernarg_segment_size'] ==
                        parts[-1]['.offset'] + parts[-1]['.size'] == 152, 'packet ABI')
                verified.add(uid)
    require(verified == set(kernels) == set(manifest['abi']) and len(verified) == 8, 'ABI coverage')
    print('release and compiled ABI match:', len(verified), 'UIDs')


def command(case, kernel):
    cell, size = case['cell'], kernel['size']
    rows, cols, depth = (cell[name] for name in ('M', 'N', 'K'))
    groups = math.ceil(rows / cell['MT0']) * math.ceil(cols / cell['MT1'])
    calls = max(4, min(128, math.ceil(2**35 / (rows * cols * depth))))
    word = 1 | size['staggerU'] << 16 | size['staggerStrideShift'] << 24 | size['staggerUMapping'] << 29
    uid = 0
    for char in case['uid'][2:]:
        uid = 62 * uid + ALPHABET.index(char)
    require(encoded(uid) == case['uid'] == kernel['uid'] and kernel['index'] == case['source_index']
            and cell['GSU'] == size['globalSplitU'] == size['workGroupMappingXCC'] == 1 and size['workGroupMapping'] == 8
            and not size['globalSplitUCoalesced'] and not size['globalSplitUWorkGroupMappingRoundRobin'], 'packet plan')
    return [rows, cols, depth, cell['transA'], kernel['index'], uid, kernel['symbol_sha256'], groups, word, calls]


def bind(lines, spec, active):
    rows, cols, depth, _, index, uid, symbol, groups, word, _ = spec
    elements = rows * cols
    require(lines[0] == 'DEVICE gfx1201 32 70226015 70226015 2520000'
            and lines[1] == f'PICK {index} {uid} {symbol}' and lines[-1] == 'END', 'device or identity')
    value = struct.pack('<e', depth / 1024)
    digest_state = sha256()
    blocks, tail = divmod(elements, 1 << 18)
    block = value * (1 << 18)
    for _ in range(blocks):
        digest_state.update(block)
    digest_state.update(value * tail)
    exact = digest_state.hexdigest()
    differences, checksums = {}, {}
    launch = iter(lines[2:12])
    for pattern in ('exact', 'rows', 'cols', 'general'):
        for arm in (0, 1):
            if pattern == 'exact':
                expected = f'BIND {arm} 152 {1 if arm else word} {32 << 22 | 1 << 16 | 8} {groups} {128 * groups} 1 1 128 1 1'
                require(next(launch) == expected, 'unregistered packet')
            match = re.fullmatch(f'GATE {pattern} {arm} (0|[1-9][0-9]*) ([1-9][0-9]*) ([a-f0-9]{{64}})', next(launch))
            require(match, 'incomplete gate')
            diff, count = map(int, match.groups()[:2])
            extent = {'rows': rows, 'cols': cols}.get(pattern, 1)
            require(count <= elements and diff <= elements - elements // extent and (diff or count % extent == 0),
                    'impossible gate counts')
            if pattern == 'exact':
                require(match[3] == exact and count == elements, 'wrong exact product')
            require(not diff or (arm == 0 and pattern in ('rows', 'cols')), 'failed bitwise gate')
            differences[pattern, arm] = diff
            checksums[pattern, arm] = match[3]
    require(differences['rows', 0] == 0 and bool(differences['cols', 0]) == active, 'reported OFF comparison')
    if not active:
        require(all(checksums[pattern, 0] == checksums[pattern, 1] for pattern in ('exact', 'rows', 'cols', 'general')),
                'inactive arms differ')
    return differences['cols', 0]


def timings(lines, calls):
    require(len(lines) == 40, 'incomplete mirrors')
    ratios, host, nulls, centers = [], [], [[], []], [[], []]
    for block in range(10):
        times = [[], []]
        for slot, arm in enumerate(((0, 1, 1, 0), (1, 0, 0, 1))[block % 2]):
            match = re.fullmatch(f'SLOT {block} {slot} {arm} {calls}' + r'( (?:0|[1-9][0-9]*)\.[0-9]{9})' * 2,
                                 lines[4 * block + slot])
            require(match, 'wrong block, slot, arm, calls or timing')
            event, submit = map(float, match.groups())
            require(0 < event < 1e6 and 0 < submit < 1e6, 'invalid time')
            host.append(submit / event)
            times[arm].append(event)
        ratios.append(mean(times[1]) / mean(times[0]))
        for side, (early, late) in enumerate(times):
            nulls[side].append(200 * abs(early - late) / (early + late))
            centers[side].append((early + late) / 2)
    return dict(observed=100 * (median(ratios) - 1), sd=100 * stdev(ratios), floor=max(map(median, nulls)),
                host=median(host), max_host=max(host), ratios=ratios, nulls=list(map(median, nulls)),
                median_us=list(map(median, centers)), host_at_least_event=sum(value >= 1 for value in host))


def verify(target, release=None):
    price, gate = (published('codex-origami', pin) for pin in (PRICES, GATED))
    measure = target.rev != gate.rev
    chain = [BASE, REGISTER, '532d80fa1ed', MODEL, price.rev, gate.rev] + ([target.rev] if measure else [])
    require(all(ancestor(left, right) and commit_time(left) < commit_time(right) for left, right in zip(chain, chain[1:])),
            'freeze/publication order')
    panel, build, predictions = (parse(price.text(path)) for path in (FRESH, BUILD, PREDICT))
    require(sha(REGISTER, FRESH) == sha(price.rev, FRESH) == build['panel_sha256'] and
            sha('532d80fa1ed', BUILD) == sha(price.rev, BUILD) and
            sha(price.rev, build['source']) == build['source_sha256'] and
            sha(price.rev, PREDICT) == '34a024c107905dae60e1441a3736db9b54aa8c2507e2b77287b0eb7a4112fd03', 'freeze bytes')
    if release:
        abi(release, panel['kernels'], build)
    plan = {case['id']: command(case, panel['kernels'][case['uid']]) for case in panel['rows']}
    require(len(plan) == 9 and build['plan'] == plan and predictions['receipt']['plan_sha256'] == digest(plan), 'plan')
    controls, result = {}, []
    for stage, publication, source in [('gate', gate, GATE)] + ([('measure', target, MEASURE)] if measure else []):
        timing = stage == 'measure'
        evidence = parse(publication.text(source))
        actual = evidence.pop('cases')
        expected = dict(schema='graph-origami/acquisition/1', stage=stage, freeze=price.rev, plan_sha256=digest(plan),
                        predictions_sha256=sha(price.rev, PREDICT), probe_sha256=sha(price.rev, BUILD),
                        gate=gate.rev if timing else None, gate_sha256=sha(gate.rev, GATE) if timing else None)
        require(evidence == expected and list(actual) == list(plan) and sha(target.rev, source) == sha(publication.rev, source),
                'unbound acquisition')
        prior = commit_time(gate.rev if timing else price.rev)
        for case, forecast in zip(panel['rows'], predictions['rows'], strict=True):
            key, spec = case['id'], plan[case['id']]
            entry = actual[key]
            lines = entry['lines']
            require(entry['passed'] is True and entry == dict(id=key, stage=stage, freeze=price.rev, passed=True,
                    lines=lines, receipt_sha256=digest(expected), transcript_sha256=digest(lines),
                    start=entry['start'], end=entry['end']), 'unbound transcript')
            require(prior < stamp(entry['start']) < stamp(entry['end']) < commit_time(publication.rev), 'chronology')
            prior = stamp(entry['end'])
            require(len(lines) == (53 if timing else 13) and all(case[name] == forecast[name] for name in
                    ('id', 'uid', 'source_index', 'family', 'cohort', 'base', 'edit')), 'wrong case or line count')
            diff = bind(lines, spec, case['family'] == 'active')
            if not timing:
                controls[key] = (lines, diff)
                continue
            require(controls[key] == (lines[:12] + lines[-1:], diff), 'gate changed at measurement')
            values = timings(lines[12:-1], spec[-1])
            problem = '|'.join(map(str, ('gfx1201', *spec[:3], 1)))
            result.append(dict(id=key, uid=case['uid'], index=case['source_index'], family=case['family'], problem=problem,
                               differences={'rows': [0, 0], 'cols': [diff, 0]},
                               noise='repeat', prices=forecast['delta_pct'], **values))
            print(key, 'delta,sd,floor,host,max_host', *(round(values[field], 6) for field in
                  ('observed', 'sd', 'floor', 'host', 'max_host')))
        print(stage, 'UTC', next(iter(actual.values()))['start'], 'through', prior.isoformat())
    print('column differences OFF', [item[1] for item in controls.values()])
    return result


def report(rows):
    resolved = [row for row in rows if abs(row['observed']) > row['floor']]
    print('resolved UIDs', len({row['uid'] for row in resolved}), 'indices', sorted({row['index'] for row in resolved}))
    for name, group in [('all', rows), ('active', [row for row in rows if row['family'] == 'active']),
                        ('controls', [row for row in rows if row['family'] == 'inactive']),
                        ('without 10773', [row for row in rows if row['index'] != 10773]),
                        ('without interrupted', [row for row in rows if row['id'] != INTERRUPTED])]:
        for method in ('traffic', 'p3_structure', 'zero'):
            numbers, counts = statistics(group, name, method)
            sample = [Contrast(row['id'], row['problem'], row['prices'][method], row['observed']) for row in group]
            estimate = bootstrap(sample, seed=5105)
            print(name, method, 'error gap CI', *(round(value, 8) for value in [numbers['problem_error'],
                  numbers['gap_vs_zero'], *estimate['intervals'][1]]), 'rho', numbers['spearman'],
                  'direction', numbers['correct_sign'], '/', counts['sign']['count'],
                  'magnitude', numbers['within_floor'], '/', counts['magnitude']['count'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--measure')
    parser.add_argument('--release', type=Path)
    args = parser.parse_args()
    rows = verify(published('codex-origami', args.measure or GATED), args.release)
    if args.measure:
        require(len(rows) == 9, 'missing timings')
        report(rows)
