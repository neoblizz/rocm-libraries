#!/usr/bin/env python3
"""Usage: codex_review_collector5.py EXT_REV [--witness] — synthetic profiler parser faults only."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

from codex_review_freeze5 import parse
from codex_review_pub4 import published
from codex_review_queue import require


FREEZE = '438cafb30d9'
SOURCE = 'tools/origami_ext/acquire.py'


def admitted(callback, faults):
    accepted = []
    for label, data in faults.items():
        try:
            callback(data)
        except ValueError:
            continue
        accepted.append(label)
    return accepted


def word(name, offset, value):
    return f'[{offset}..{offset + 3}] {name}: {value.to_bytes(4, "little").hex(" ")} ({value})'


def packet(module, prediction):
    packed = prediction['packed']
    first = packed['gsu'] | packed['su'] << 16 | packed['shift'] << 24 | packed['mapping'] << 29
    second = packed['wgm'] | packed['xcc'] << 16 | 256 << 22
    text = word('internalArgs', 4, first) + '\n' + word('internalArgs1', 8, second)

    def check(data):
        return module['packet'](data, prediction)

    require(check(text) == [first, second], 'positive control: DP packet')
    return admitted(check, {
        'offset': text.replace('[4..7]', '[5..8]'),
        'overflow': text.replace(f'({first})', f'({first + 2**32})'),
        'malformed duplicate': text + '\n[4..7] internalArgs: broken',
        'GSUC/RR': text.replace(word('internalArgs', 4, first), word('internalArgs', 4, first ^ 0xc000)),
        'XCC group': text.replace(word('internalArgs1', 8, second), word('internalArgs1', 8, second ^ (1 << 22))),
    })


def dispatch(module, root, pin, prediction):
    path = root / 'frame.csv'
    names = module['PASSES']['core']
    header = module['xcc'].CSV_COLS
    helper = 'Cijk_DD_PostGSU4_VW2'
    rows = []
    for label, symbol, spec in [('7', pin['symbol'], prediction), ('8', helper, prediction['helper'])]:
        for name in names:
            value = (spec['grid'] * spec['wg'] // 64 if name == 'PT_W_X0' else
                     int(name == 'PT_BUSY') if name != 'PT_C_X0' else prediction['predicted']['mfma'] * (label == '7'))
            rows.append(dict(Dispatch_Id=label, Agent_Id='Agent 2', Queue_Id='1', Grid_Size=str(spec['grid'] * spec['wg']),
                             Workgroup_Size=str(spec['wg']), Kernel_Name=symbol, Counter_Name=name, Counter_Value=str(value)))

    def check(records):
        with path.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, header)
            writer.writeheader()
            writer.writerows(records)
        return module['counters'](path, pin, prediction, names)

    require(len(check(rows)) == 2, 'positive control: main and PostGSU')
    return admitted(check, {
        'agent': [dict(row, Agent_Id='bad') for row in rows],
        'queue': [dict(row, Queue_Id='bad') for row in rows],
        'wrong helper': [dict(row, Kernel_Name='Cijk_Bogus_PostGSU999_VW2') if row['Dispatch_Id'] == '8' else row
                         for row in rows],
    })


def replay(module, root):
    path = root / 'call'
    path.with_suffix('.out').write_bytes(b'')
    path.with_suffix('.err').write_bytes(b'')
    digest = sha256(b'').hexdigest()
    record = dict(start='2026-12-17T05:06:00.000000+00:00', end='2026-12-17T05:06:01.000000+00:00',
                  rc=0, plan_sha256=module['PLAN_SHA'], stdout=digest, stderr=digest)

    def check(raw):
        path.with_suffix('.json').write_text(raw)
        return module['process'](path, [], {}, True)[0]

    require(check(json.dumps(record)) == record, 'positive control: offline receipt')
    return admitted(check, {
        'bool rc': json.dumps(dict(record, rc=False)),
        'duplicate rc': '{"rc": 1,' + json.dumps(record)[1:],
        'zero elapsed': json.dumps(dict(record, end=record['start'])),
    })


def challenge(target, root, witness):
    freeze = published('codex-origami-ext', FREEZE)
    predictions = parse(freeze.text('graph/origami/counter-plan.json'))['dispatches']
    pins = parse(freeze.text('graph/origami/counter-pins.json'))['records']
    for relative in (SOURCE, 'bench/remote/fe2_run.py', 'bench/remote/fe3_xcc.py'):
        (root / relative).parent.mkdir(exist_ok=True, parents=True)
        (root / relative).write_text(target.text(relative))
    if not witness:
        (root / 'graph/origami').mkdir(parents=True)
        for name in ('plan', 'pins', 'identity'):
            path = f'graph/origami/counter-{name}.json'
            (root / path).write_text(target.text(path))
    module = runpy.run_path(str(root / SOURCE))
    require(module['FREEZE'] == freeze.rev, 'wrong plan')
    bad = packet(module, predictions['gfx950:30:inc'])
    bad += dispatch(module, root, pins['gfx950:11']['pins']['sk3'], predictions['gfx950:11:sk3'])
    bad += replay(module, root)
    print('admitted synthetic faults', len(bad), bad)
    if witness:
        require(target.text(SOURCE) == published('codex-origami-ext', 'afa480b82b3').text(SOURCE)
                and len(bad) == 11, 'R99 witness')
    else:
        require(not bad, 'malformed evidence accepted')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--witness', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        challenge(published('codex-origami-ext', args.revision), Path(tmp), args.witness)
