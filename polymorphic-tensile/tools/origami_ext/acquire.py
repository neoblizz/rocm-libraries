#!/usr/bin/env python3
"""Usage: python3 -B acquire.py gfx942|gfx950 OUT --bench BIN, or --offline for raw replay."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
if not (HERE / 'fe3_xcc.py').exists():
    sys.path.insert(0, str(HERE.parents[1] / 'bench/remote'))
import fe2_run as bench
import fe3_xcc as xcc

FREEZE = '438cafb30d9b70ec1990c5ccaf07daf39afb25f5'
REGISTERED = 1797483949
PLAN_SHA = 'efda929ecbd026212344b22d870e0e5844e2a28b2c1b09880a7ba514e549b9f1'
BASE = [f'PT_{kind}_X{index}' for kind in ('C', 'W') for index in range(8)] + ['PT_BUSY']
PASSES = {
    'core': BASE + ['PT_QCYC', 'PT_CUCYC', 'TCC_HIT_sum', 'TCC_MISS_sum', 'TCC_ATOMIC_sum'],
    'fabric': BASE + ['TCC_BUBBLE_sum', 'TCC_EA0_RDREQ_sum', 'TCC_EA0_RDREQ_32B_sum',
                      'TCC_EA0_RDREQ_DRAM_sum'],
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def stamp(value):
    result = datetime.fromisoformat(value)
    require(result.tzinfo == timezone.utc and result.timestamp() > REGISTERED, 'timestamp before plan')
    return result


def dump(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n')


def definitions(arch):
    yaml = xcc.counters_yaml('SQ_INSTS_MFMA', arch)
    for name, expr in [('BUSY', 'reduce(GRBM_GUI_ACTIVE,max)'),
                       ('QCYC', 'reduce(SQ_WAVE_CYCLES,sum)'),
                       ('CUCYC', 'reduce(SQ_BUSY_CU_CYCLES,sum)')]:
        yaml += (f'  - name: PT_{name}\n    description: {name}\n    properties: []\n'
                 f'    definitions:\n    - architectures: [{arch}]\n      expression: {expr}\n')
    return yaml


def process(path, argv, env, offline):
    if not offline:
        started = utc()
        result = subprocess.run(argv, capture_output=True, env=env, timeout=360)
        ended = utc()
        path.with_suffix('.out').write_bytes(result.stdout)
        path.with_suffix('.err').write_bytes(result.stderr)
        dump(path.with_suffix('.json'), dict(start=started, end=ended, rc=result.returncode,
                                             plan_sha256=PLAN_SHA, stdout=sha(path.with_suffix('.out')),
                                             stderr=sha(path.with_suffix('.err'))))
    record = json.loads(path.with_suffix('.json').read_bytes())
    require(stamp(record['start']) <= stamp(record['end']) and record['plan_sha256'] == PLAN_SHA,
            'unbound or out-of-order call')
    require(record['stdout'] == sha(path.with_suffix('.out')) and record['stderr'] == sha(path.with_suffix('.err')),
            'log changed')
    require(record['rc'] == 0, f'{path.name} rc={record["rc"]}')
    return record, path.with_suffix('.out').read_text(), path.with_suffix('.err').read_text()


def packet(text, prediction):
    words = []
    for name in ('internalArgs', 'internalArgs1'):
        lines = re.findall(r'^\[\d+\.\.\d+\] ' + name + r': ((?:[a-fA-F0-9]{2} ){4})\((-?\d+)\)$', text, re.M)
        require(len(lines) == 1, f'{name}: {len(lines)} words')
        data, printed = lines[0]
        word = int.from_bytes(bytes.fromhex(data), 'little')
        require(word == int(printed) % 2**32, 'word disagrees with bytes')
        words.append(word)
    first, second = words
    actual = dict(wgm=second & 65535, xcc=(second >> 16) & 63, su=(first >> 16) & 255,
                  shift=(first >> 24) & 31, mapping=first >> 29, gsu=first & 2047)
    for key, expected in prediction['packed'].items():
        require(actual[key] == expected if expected is not None else actual[key] in (0, 1),
                f'packed {key}={actual[key]} expected {expected}')
    return words


def check_bench(stdout, stderr, pin, tokens, verify):
    problem, bad = bench.problem_from_args(tokens)
    require(not bad, bad)
    problem.update(bench.call_settings(tokens))
    wanted = dict(index=int(pin['index']), uid=pin['uid'], name=pin['name'], kernel=pin['symbol'])
    _, reason = bench.check_call(0, stdout, wanted, err=stderr, problem=problem, validate=verify)
    require(not reason, reason)
    if verify:
        return bench.parse_norm(stdout)
    want, bad = xcc.requested(tokens)
    require(not bad, bad)
    text = stdout + '\n' + stderr + '\n## fe3 rc=0\n'
    bad, _ = xcc.check_log(text, pin, want, False)
    require(not bad, bad)
    fields, bad = bench.parse_sk_summary_strict(stderr)
    require(not bad and fields['n_summaries'] == int(bool(pin['final'])), 'summary count or syntax')
    if not pin['final']:
        return None
    bad = bench.summary_problems(fields) + bench.dynamic_bytes_problems(fields, problem)
    require(not bad and fields['kernel'] == pin['symbol'], bad or 'summary symbol')
    checks = ('skTiles', 'skSplit', 'tiles', 'final', 'effective', 'isDynamic', 'reduction',
              'totalItems', 'dpOnly', 'numQueues')
    for key in checks:
        require(fields.get(key, '') == pin[key], f'changed {key}: {fields.get(key)} vs {pin[key]}')
    return {key: fields[key] for key in checks if key in fields}


def integer(value):
    require(re.fullmatch(r'[0-9]+(?:\.0+)?', value, re.ASCII), 'invalid count')
    return int(value.split('.')[0])


def counters(path, pin, prediction, names):
    bad, result = xcc.check_counters(path, pin, names, prediction['grid'], None)
    require(not bad, bad)
    dispatch, _, values = result
    rows, bad = xcc.read_csv_strict(path, xcc.CSV_COLS)
    require(not bad, bad)
    helper = prediction['helper']
    helpers = {row['Dispatch_Id'] for row in rows if xcc.HELPER.fullmatch(row['Kernel_Name'])}
    require(len(helpers) == int(bool(helper)), 'wrong helper count')
    observed = []
    for role, identity in [('main', dispatch)] + [('post', number) for number in helpers]:
        selected = [row for row in rows if row['Dispatch_Id'] == identity]
        require(sorted(row['Counter_Name'] for row in selected) == sorted(names), 'incomplete dispatch')
        shape = prediction if role == 'main' else helper
        for key in ('Agent_Id', 'Queue_Id', 'Workgroup_Size', 'Grid_Size', 'Kernel_Name'):
            require(len({row[key] for row in selected}) == 1 and selected[0][key], 'mixed ' + key)
        require(integer(selected[0]['Grid_Size']) == shape['grid'] * shape['wg'] and
                integer(selected[0]['Workgroup_Size']) == shape['wg'], 'dispatch shape')
        symbol = selected[0]['Kernel_Name']
        require(symbol == pin['symbol'] if role == 'main' else symbol.endswith(f"_VW{helper['vw']}"),
                'unexpected kernel role')
        counts = {row['Counter_Name']: integer(row['Counter_Value']) for row in selected}
        require(counts['PT_BUSY'] > 0 and sum(counts[f'PT_W_X{index}'] for index in range(8)) ==
                shape['grid'] * shape['wg'] // 64, 'busy or wave-count mismatch')
        require(role != 'main' or values == counts, 'integer precision loss')
        observed.append(dict(role=role, dispatch=int(identity), grid=shape['grid'], wg=shape['wg'],
                             symbol_sha256=hashlib.sha256(symbol.encode()).hexdigest(), counts=counts))
    return observed


def acquire(arch, out, binary, offline):
    plan_file, pins_file = HERE / 'counter-plan.json', HERE / 'counter-pins.json'
    require(sha(plan_file) == PLAN_SHA, 'plan hash')
    plan, pins = json.loads(plan_file.read_bytes()), json.loads(pins_file.read_bytes())
    require(sha(pins_file) == plan['pins_sha256'], 'pins hash')
    selected = [key for key in plan['dispatches'] if key.startswith(arch + ':')]
    if not offline:
        out.mkdir()
        images = {name: sha(binary if name == binary.name else binary.parents[1] / 'library' / name)
                  for name in pins['images'][arch]}
        require(images == pins['images'][arch], 'binary or library changed')
        dump(out / 'start.json', dict(start=utc(), images=images, arch=arch, plan_sha256=PLAN_SHA,
                                      plan_commit=FREEZE, explicit_uso=0 if arch == 'gfx950' else None,
                                      collector_sha256=sha(Path(__file__)),
                                      fe2=sha(Path(bench.__file__)), fe3=sha(Path(xcc.__file__))))
        (out / 'pmc.yaml').write_text(definitions(arch))
        available = subprocess.run(['/opt/rocm/bin/rocprofv3-avail', 'list', '--pmc'],
                                   capture_output=True, timeout=30)
        (out / 'available.txt').write_bytes(available.stdout + available.stderr)
        require(available.returncode == 0, 'rocprofv3-avail failed')
    start = json.loads((out / 'start.json').read_bytes())
    require(start['arch'] == arch and start['plan_sha256'] == PLAN_SHA and
            start['images'] == pins['images'][arch] and start['plan_commit'] == FREEZE, 'bad start receipt')
    require((out / 'pmc.yaml').read_text() == definitions(arch), 'counter definitions changed')
    available = (out / 'available.txt').read_text()
    require('SQ_WAVES' in available and 'TCC_HIT' in available, 'empty counter list')
    matches = sorted(set(re.findall(r'\b\w*(?:MALL|LLC|HBM|UMC|L3_)\w*\b', available)))
    history = []
    prior = stamp(start['start'])
    trials = [(-1, 'verify', key) for key in selected]
    for repeat in (0, 1):
        for key in (selected if repeat == 0 else reversed(selected)):
            trials.extend((repeat, mode, key) for mode in PASSES)
    for repeat, mode, key in trials:
        prediction = plan['dispatches'][key]
        record = pins['records'][key.rsplit(':', 1)[0]]
        pin = record['pins'][prediction['pin']]
        tokens = (record['args'] + ' ' + record['common']).split()
        if arch == 'gfx950':
            tokens.extend(['--uniform_summation_order', '0'])
        args = [str(binary), *tokens, '--algo_method', 'index', '--solution_index', pin['index'],
                '-i', '1', '-j', '0', '--print_kernel_info']
        tag = f'{key.replace(":", "-")}-{mode}-{repeat}'
        env = xcc.clean_env(prediction['environment'])
        if mode == 'verify':
            args += ['--verify_strict']
        else:
            env['TENSILE_DB'] = '0x200040'
            args = ['/opt/rocm/bin/rocprofv3', '-E', str(out / 'pmc.yaml'), '--pmc', *PASSES[mode],
                    '--output-format', 'csv', '-d', str(out / tag), '-o', 'run', '--', *args]
        print(tag, flush=True)
        if not offline:
            time.sleep(0.25)
            if arch == 'gfx942':
                require(not any(Path('/sys/class/kfd/kfd/proc').iterdir()), 'GPU in use')
        call, stdout, stderr = process(out / tag, args, env, offline)
        require(stamp(call['start']) >= prior, 'non-monotone slot')
        prior = stamp(call['end'])
        entry = dict(call, arm=key, repeat=repeat, mode=mode, uid=pin['uid'], index=int(pin['index']))
        checked = check_bench(stdout, stderr, pin, tokens, mode == 'verify')
        if mode == 'verify':
            entry['norm'] = float(checked)
        else:
            files = list((out / tag).rglob('*counter_collection.csv'))
            require(len(files) == 1, 'counter file count')
            entry.update(words=packet(stdout + '\n' + stderr, prediction), launch=checked,
                         csv_sha256=sha(files[0]), dispatches=counters(files[0], pin, prediction, PASSES[mode]))
        history.append(entry)
    if not offline:
        dump(out / 'end.json', dict(end=utc(), plan_sha256=PLAN_SHA))
    end = json.loads((out / 'end.json').read_bytes())
    require(prior <= stamp(end['end']) and end['plan_sha256'] == PLAN_SHA, 'bad end receipt')
    result = dict(start, end=end['end'], names=matches, available_sha256=sha(out / 'available.txt'),
                  definitions_sha256=sha(out / 'pmc.yaml'), slots=history)
    if offline:
        require(result == json.loads((out / 'receipt.json').read_bytes()), 'counter replay differs')
    else:
        dump(out / 'receipt.json', result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('arch', choices=('gfx942', 'gfx950'))
    parser.add_argument('out', type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--bench', type=Path)
    group.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    acquire(args.arch, args.out.resolve(), args.bench, args.offline)
