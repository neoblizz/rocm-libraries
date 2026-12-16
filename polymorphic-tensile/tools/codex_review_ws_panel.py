#!/usr/bin/env python3
"""Usage: codex_review_ws_panel.py PANEL1 [--challenge TRUSTED_REV] (CPU replay of the fixed panel)."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import re
from statistics import mean, stdev
import subprocess
from tempfile import TemporaryDirectory

from codex_review_queue import ROOT, check_transfers, require
from codex_review_ws_guard import load


SAMPLES = '31637c1ffa68c05f7632ceae512a629f7913d10f46a34db30d9e7bf45c935c48'
ENVIRONMENT = 'fdbdd42e53d4a5fda7465eafa0f5ee795aeca7b8554611eea5fcefad0bea36e9'
FROZEN = '16c1399e2f6'
ITERS = {'3': 512, '8': 384, '12': 2000, '24': 192}
ORDERS = ('AQSSQA', 'ASQQSA', 'QASSAQ', 'QSAASQ', 'SAQQAS', 'SQAAQS')
TOLERANCE = {'3': .25, '8': .1, '12': .125, '24': .25}
BIAS = {'3': 'f16_r', '8': 'bf16_r', '12': 'f8_fnuz_r', '24': 'f16_r'}


def get(name):
    source = f'{FROZEN}:polymorphic-tensile/data/codex_ws_{name}.json'
    return subprocess.check_output(['git', 'show', source], cwd=ROOT)


def published(revision, name):
    source = f'{revision}:polymorphic-tensile/data/codex_ws_{name}.csv'
    return csv.DictReader(subprocess.check_output(['git', 'show', source], cwd=ROOT, text=True).splitlines())


def schedule():
    for cell in ITERS:
        for arm in 'AQS':
            yield [cell, arm, 'verify', -1, -1]
        yield [cell, 'S', 'witness', -1, -1]
    for cell in ITERS:
        for block, order in enumerate(ORDERS):
            for position, arm in enumerate(order):
                yield [cell, arm, 'time', block, position]


def check_snapshots(snapshots, workers, items):
    require(len(snapshots) == 2, 'snapshot count')
    last = [0] * 256
    for snapshot in snapshots:
        require(len(snapshot) == 256 and all(isinstance(word, int) and not isinstance(word, bool)
                                             and 0 <= word < 2**32 for word in snapshot), 'prefix')
        stolen = []
        for start in range(0, 256, 32):
            require(not snapshot[start] and not any(snapshot[start + 3:start + 32]), 'reset')
            neighbor, home = [snapshot[pos] - last[pos] - (workers // 8 << 16) for pos in (start + 1, start + 2)]
            require(min(home, neighbor) >= 0 and home + neighbor == items // 8, 'queue mass')
            stolen.append(neighbor)
        check_transfers(items, workers, stolen)
        yield stolen
        last = snapshot


def check_item(record, plan, bindings, slot):
    cell, arm, phase, _, _ = slot
    require(record['slot'] == slot and record['rc'] == 0, slot)
    expected = plan[cell]['arms'][arm]
    pin = bindings['pins'][cell + arm]
    args = plan[cell]['args']
    shape = [int(args[args.index(key) + 1]) for key in ('-m', '-n', '--batch_count', '-k')]
    timed = phase == 'time'
    command = [*args, '--rotating', '512', '--workspace', '134217728', '--use_gpu_timer', '--algo_method', 'index',
               '--solution_index', str(pin['index']), '--print_kernel_info', '-i', str(ITERS[cell]) if timed else '1',
               '-j', '10' if timed else '1'] + ([] if timed else ['--verify_strict'])
    require(command == record['command'], 'command')
    text = record['stdout']
    index, uid, solution, kernel = re.findall(r'^\s*--(?:Solution (?:index|UID|name)|kernel name):\s*(\S+)', text, re.M)
    require(int(index) == pin['index'] and uid == expected['uid'] and kernel == expected['kernel']
            and sha256(solution.encode()).hexdigest() == pin['solution'], 'identity')
    trace = record['trace']
    require(trace['kernel'] == kernel and trace['calls'] == (ITERS[cell] + 10 if timed else 2), 'actual calls')
    groups, threads = expected['grid'], expected['threads']
    require(trace['shape'] == shape and trace['launch'] == [groups * threads, 1, 1, threads, 1, 1], 'launch')
    split = 4 if cell == '12' else 2
    dynamic = arm != 'A'
    packet = [expected['iters'], expected['items'], 16 if cell == '12' else 0, split, expected['iters'] // split, groups]
    require(trace['packet'] == (packet if dynamic else None) and trace['flags'] is dynamic and
            trace['workspace'] is dynamic and trace['cu'] == 304 and trace['runtime'] == 70226015, 'wire')
    summaries = 2 if dynamic and not timed else 0
    require(record['stderr'].count('EffectiveWorkAssignment=DynamicWorkQueue') == summaries, 'policy')
    require(record['stderr'].count('dpOnly      = no') == summaries, 'DP flag')
    steals = []
    if phase == 'witness':
        require(record['probe'] == bindings['probes'][cell], 'wrong witness')
        steals = list(check_snapshots(trace['snapshots'], groups, expected['items']))
        print(cell, 'observed steals by victim', steals, 'totals', [sum(counts) for counts in steals])
    else:
        require(record['probe'] is None and trace['snapshots'] == [], 'unexpected instrumentation')
    (header, line), = re.findall(r'^\[0\]:(.*)\n    (.*)$', text, re.M)
    fields = dict(zip(header.split(','), line.split(','), strict=True))
    require(fields['bias_type'] == BIAS[cell] and fields['aux_type'] == fields['d_type'], 'inactive type')
    require([int(fields[key]) for key in ('m', 'n', 'batch_count', 'k')] == shape and fields['use_gpu_timer'] == '1', 'row')
    work = 2 * shape[0] * shape[1] * shape[2] * shape[3] / 1000
    for key, rate in [('us', 'hipblaslt-Gflops')] + ([] if timed else [('CPU-us', 'CPU-Gflops')]):
        require(float(fields[key]) > 0 and isclose(float(fields[key]) * float(fields[rate]), work, rel_tol=2e-5), key)
    if not timed:
        require(0 <= float(fields['norm_error']) < TOLERANCE[cell], 'norm')
        require(all(float(fields[key]) in {1e-6, 1e-5, 1e-4, .001, .01, .1} for key in ('atol', 'rtol')), 'allclose')
    return dict(cell=cell, arm=arm, phase=phase, block=slot[3], position=slot[4], index=int(index), uid=uid,
                grid=groups, items=expected['items'], workspace=expected['workspace'], hot_iters=ITERS[cell] if timed else '',
                us=float(fields['us']) if timed else '', norm='' if timed else float(fields['norm_error']),
                stolen_by_victim=';'.join(' '.join(map(str, vector)) for vector in steals))


def reduce_cell(cell, times, predictions):
    for pair in ('QA', 'SA', 'SQ'):
        numerator, baseline = pair
        top, bottom = times[numerator], times[baseline]
        require(len(top) == len(bottom) == 12, 'incomplete blocks')
        ratios = [sum(top[start:start + 2]) / sum(bottom[start:start + 2]) - 1 for start in range(0, 12, 2)]
        noise = max(abs(bottom[start + 1] / bottom[start] - 1) for start in range(0, 12, 2))
        floor = max(.01, noise, stdev(top) / mean(top), stdev(bottom) / mean(bottom), stdev(ratios))
        delta, minimum = mean(top) / mean(bottom) - 1, min(top) / min(bottom) - 1
        partitions = [[value for order, value in zip(ORDERS, ratios, strict=True)
                       if (order.index(numerator) < order.index(baseline)) == leading] for leading in (True, False)]
        require(all(len(group) == 3 for group in partitions), 'position imbalance')
        figures = (delta, minimum, floor, noise, stdev(ratios), *(mean(group) for group in partitions))
        print(cell, pair, 'predicted', predictions[pair], 'mean min floor self blockSD front back %',
              *(f'{100 * value:+.3f}' for value in figures), 'faster', sum(value < 0 for value in ratios))
        verdict = 'faster' if max(delta, minimum) < -floor else 'slower' if min(delta, minimum) > floor else 'unresolved'
        yield dict(cell=cell, pair=pair, predicted_pct=predictions[pair], base_us=mean(bottom), base_sd_us=stdev(bottom),
                   edit_us=mean(top), edit_sd_us=stdev(top), mean_pct=delta * 100, min_pct=minimum * 100,
                   paired_sd_pp=stdev(ratios) * 100, null_pct=noise * 100, floor_pct=floor * 100, result=verdict)


def compare(derived, archived):
    require(derived.keys() == archived.keys(), 'column set')
    for key, value in derived.items():
        if isinstance(value, float):
            require(isclose(value, float(archived[key]), rel_tol=0, abs_tol=5.01e-8), (key, value, archived[key]))
        else:
            require(str(value) == archived[key], (key, value, archived[key]))


def challenge(root, revision):
    with TemporaryDirectory() as folder:
        temp = Path(folder)
        _, contract = load(temp, revision)
        contract.replay(root)
        manifest = json.loads((root / 'complete.json').read_text())
        lines = (root / 'samples.jsonl').read_bytes().splitlines(keepends=True)
        environment = (root / 'environment.json').read_bytes()
        accepts = []
        for label, records in [('positive', lines), ('dropped', lines[:-1]), ('extra', lines + lines[-1:]),
                               ('duplicate', lines[:-1] + lines[-2:-1]), ('swap', lines[:-2] + lines[-2:][::-1]),
                               ('no-env', lines), ('bad-env', lines)]:
            fixture = temp / label
            fixture.mkdir()
            if label != 'no-env':
                (fixture / 'environment.json').write_bytes(b'{}' if label == 'bad-env' else environment)
            data = b''.join(records)
            (fixture / 'samples.jsonl').write_bytes(data)
            (fixture / 'complete.json').write_text(json.dumps(dict(manifest, digest=sha256(data).hexdigest())))
            try:
                contract.replay(fixture)
            except (ValueError, FileNotFoundError, KeyError):
                if label == 'positive':
                    raise
            else:
                if label != 'positive':
                    accepts.append(label)
        require(not accepts, f'unexpected complete-manifest accepts: {accepts}')


def panel(root, revision):
    plan, bindings = get('plan'), get('pins')
    raw = (root / 'samples.jsonl').read_bytes()
    require(sha256(raw).hexdigest() == SAMPLES, 'not the original run')
    require(sha256((root / 'environment.json').read_bytes()).hexdigest() == ENVIRONMENT, 'changed environment')
    expected = dict(plan=sha256(plan).hexdigest(), pins=sha256(bindings).hexdigest(),
                    repeats=6, declared=160, completed=160, digest=SAMPLES)
    require(json.loads((root / 'complete.json').read_bytes()) == expected, 'completion')
    plan, bindings = json.loads(plan), json.loads(bindings)
    times = defaultdict(lambda: defaultdict(list))
    for line, slot, saved in zip(raw.splitlines(), schedule(), published(revision, 'slots'), strict=True):
        derived = check_item(json.loads(line), plan, bindings, slot)
        compare(derived, saved)
        if slot[2] == 'time':
            times[slot[0]][slot[1]].append(derived['us'])
    summaries = [entry for cell in ITERS for entry in reduce_cell(cell, times[cell], plan[cell]['prediction'])]
    for derived, saved in zip(summaries, published(revision, 'measured'), strict=True):
        compare(derived, saved)
    print('160 slots and 12 summaries agree with', revision)
    return plan, bindings['pins'], summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--published', default='47269a48e33')
    parser.add_argument('--challenge')
    args = parser.parse_args()
    panel(args.root, args.published)
    if args.challenge:
        challenge(args.root, args.challenge)


if __name__ == '__main__':
    main()
