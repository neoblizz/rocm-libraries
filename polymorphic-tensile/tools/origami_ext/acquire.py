#!/usr/bin/env python3
"""Usage: python3 -B acquire.py gfx942|gfx950 OUT --prefix FIRST (--bench BIN|--offline|--extract)."""

import argparse
from datetime import datetime, timezone
from functools import lru_cache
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
IDENTITY_SHA = '8de7e11cb5dca9c013ce476d9dcd356b4f029d97c6909168efc7cf098e8723fd'
LAYOUT_SHA = '9ecaf6558ff10cfa59da320cb17baf0dbe143ec16c7b87742f25b9e309d601fe'
DATA = HERE if (HERE / 'counter-plan.json').exists() else HERE.parents[1] / 'graph/origami'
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


def prefix_hash(directory, exclude=()):
    listing = ''.join(f'{sha(path)}  measured/{path.relative_to(directory)}\n'
                      for path in sorted(directory.rglob('*'), key=str)
                      if path.is_file() and str(path.relative_to(directory)) not in exclude)
    return hashlib.sha256(listing.encode('ascii')).hexdigest()


def read(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), 'duplicate JSON key')
        return result

    return json.loads(path.read_bytes(), object_pairs_hook=unique,
                      parse_constant=lambda value: require(False, 'non-finite ' + value))


@lru_cache(None)
def manifests():
    plan_file, pins_file, identity = (DATA / f'counter-{name}.json' for name in ('plan', 'pins', 'identity'))
    require(sha(plan_file) == PLAN_SHA and sha(identity) == IDENTITY_SHA, 'changed plan or identity')
    plan = read(plan_file)
    require(sha(pins_file) == plan['pins_sha256'], 'changed pin')
    return plan, read(pins_file), read(identity)['devices']


def identity_of(prediction):
    plan, _, devices = manifests()
    key, = [key for key, row in plan['dispatches'].items() if row == prediction]
    return devices[key.split(':')[0]]['cases'][key]


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def stamp(value):
    require(isinstance(value, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}\.[0-9]{6}\+00:00', value),
            'expected microsecond UTC timestamp')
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
    record = read(path.with_suffix('.json'))
    require(set(record) == {'start', 'end', 'rc', 'plan_sha256', 'stdout', 'stderr'}, 'unexpected receipt fields')
    require(stamp(record['start']) < stamp(record['end']) and record['plan_sha256'] == PLAN_SHA,
            'unbound or out-of-order call')
    require(record['stdout'] == sha(path.with_suffix('.out')) and record['stderr'] == sha(path.with_suffix('.err')),
            'log changed')
    require(type(record['rc']) is int and record['rc'] == 0, f'{path.name} rc={record["rc"]}')
    return record, path.with_suffix('.out').read_text(), path.with_suffix('.err').read_text()


def packet(text, prediction, full=False):
    expected = identity_of(prediction)['header']
    return match_packet(text, expected, full)


def match_packet(text, expected, full):
    fields = ('gemm_count', 'internalArgs', 'internalArgs1', 'numWorkGroups', 'size_0', 'size_1', 'size_2', 'size_3')
    lines = text.splitlines()
    positions = [index for index, line in enumerate(lines) if 'internalArgs' in line]
    require(len(positions) == 2 and positions[1] == positions[0] + 1, 'missing or duplicate packet')
    start = positions[0] - 1
    if full:
        require(start >= 0 and len(lines) >= start + len(fields) and text.count('gemm_count:') == 1
                and text.count('numWorkGroups:') == 1, 'missing or duplicate main header')
    for index in range(8) if full else (1, 2):
        word = expected[index]
        data = word.to_bytes(4, 'little').hex(' ')
        line = f'[{4 * index}..{4 * index + 3}] {fields[index]}: {data} ({word})'
        require(lines[start + index] == line, f'{fields[index]}: expected {line}')
    return expected[1:3]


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
    if value == '0.00000000e+00':
        return 0
    require(re.fullmatch(r'[0-9]+(?:\.0+)?', value, re.ASCII), 'invalid count')
    return int(value.split('.')[0])


def counters(path, pin, prediction, names):
    bad, result = xcc.check_counters(path, pin, names, prediction['grid'], None)
    require(not bad, bad)
    dispatch, _, values = result
    rows, bad = xcc.read_csv_strict(path, xcc.CSV_COLS)
    require(not bad, bad)
    expected = identity_of(prediction)
    for row in rows:
        require(re.fullmatch(r'Agent [1-9][0-9]*', row['Agent_Id']), 'invalid agent ID')
        require(re.fullmatch(r'[1-9][0-9]*', row['Queue_Id']), 'invalid queue ID')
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
        symbol_hash = hashlib.sha256(symbol.encode('ascii')).hexdigest()
        require(symbol_hash == expected[role]['symbol_sha256'], 'unexpected kernel role')
        counts = {row['Counter_Name']: integer(row['Counter_Value']) for row in selected}
        require(counts['PT_BUSY'] > 0 and sum(counts[f'PT_W_X{index}'] for index in range(8)) ==
                shape['grid'] * shape['wg'] // 64, 'busy or wave-count mismatch')
        require(role != 'main' or values == counts, 'integer precision loss')
        observed.append(dict(role=role, dispatch=int(identity), grid=shape['grid'], wg=shape['wg'],
                             agent=int(selected[0]['Agent_Id'][6:]), queue=int(selected[0]['Queue_Id']),
                             symbol_sha256=symbol_hash, counts=counts))
    return observed


def trials(arch):
    selected = [key for key in manifests()[0]['dispatches'] if key.startswith(arch + ':')]
    for key in selected:
        yield -1, 'verify', key
    for repeat in (0, 1):
        for key in (selected if repeat == 0 else reversed(selected)):
            for mode in PASSES:
                yield repeat, mode, key


def check_start(path, arch, prefix):
    _, pins, devices = manifests()
    start = read(path / 'start.json')
    stamp(start['start'])
    require(start['arch'] == arch and start['plan_sha256'] == PLAN_SHA and
            start['images'] == pins['images'][arch] and start['plan_commit'] == FREEZE, 'bad start receipt')
    if arch == 'gfx950':
        require(type(start['explicit_uso']) is int and start['explicit_uso'] == 0, 'missing USO override')
    else:
        require(start.get('explicit_uso') is None, 'unexpected USO override')
    sources = devices[arch]['prefix_sources']
    require(start['fe2'] == sources['fe2_run.py'] and start['fe3'] == sources['fe3_xcc.py'], 'bench provenance')
    if prefix:
        require(prefix_hash(path) == devices[arch]['prefix_sha256'], 'wrong raw prefix')
        require(start['collector_sha256'] == sources['acquire.py'], 'prefix collector')
    else:
        require(start['identity_sha256'] == IDENTITY_SHA and start['objects'] == devices[arch]['objects'],
                'wrong images')
    require((path / 'pmc.yaml').read_bytes() == definitions(arch).encode(), 'counter definitions changed')
    available = (path / 'available.txt').read_text()
    require('SQ_WAVES' in available and 'TCC_HIT' in available, 'empty counter list')
    matches = sorted(set(re.findall(r'\b\w*(?:MALL|LLC|HBM|UMC|L3_)\w*\b', available)))
    return dict(start, names=matches, available_sha256=sha(path / 'available.txt'),
                definitions_sha256=sha(path / 'pmc.yaml'))


def image_set(binary, arch):
    base = binary.parents[1]
    pins = manifests()[1]
    images = {name: sha(binary if name == binary.name else base / 'library' / name)
              for name in pins['images'][arch]}
    objects = {path.name: sha(path) for path in (base / 'Tensile/library' / arch).iterdir()
               if path.suffix in ('.co', '.hsaco', '.zlib')}
    require(images == pins['images'][arch] and objects == manifests()[2][arch]['objects'], 'images changed')
    return images, objects


def acquire(arch, out, binary, prefix, extract=False, prefix_only=False, archive=False):
    plan, pins, devices = manifests()
    initial = check_start(prefix, arch, True)
    offline = not binary
    changes = {}
    if archive:
        require(offline and not extract and not prefix_only, 'archive replay is offline only')
        path = DATA / 'counter-layout.json'
        require(sha(path) == LAYOUT_SHA, 'unbound layout')
        changes = read(path)['changes']
    if not offline:
        out.mkdir()
        images, objects = image_set(binary, arch)
        dump(out / 'start.json', dict(start=utc(), images=images, arch=arch, plan_sha256=PLAN_SHA,
                                      plan_commit=FREEZE, explicit_uso=0 if arch == 'gfx950' else None,
                                      objects=objects, identity_sha256=IDENTITY_SHA,
                                      collector_sha256=sha(Path(__file__)),
                                      wrapper_sha256=sha(HERE / 'collect.sh'), lock_sha256=sha(HERE / 'gpu-lock.sh'),
                                      fe2=sha(Path(bench.__file__)), fe3=sha(Path(xcc.__file__))))
        (out / 'pmc.yaml').write_text(definitions(arch))
        available = subprocess.run(['/opt/rocm/bin/rocprofv3-avail', 'list', '--pmc'],
                                   capture_output=True, timeout=30)
        (out / 'available.txt').write_bytes(available.stdout + available.stderr)
        require(available.returncode == 0, 'rocprofv3-avail failed')
    if not prefix_only:
        start = check_start(out, arch, False)
        require(start['names'] == initial['names'], 'counter availability changed')
    history = []
    prior = stamp(initial['start'])
    n_prefix = len(devices[arch]['cases']) + 1
    for position, (repeat, mode, key) in enumerate(trials(arch)):
        old = position < n_prefix
        if position == n_prefix:
            if prefix_only:
                return history
            require(prior < stamp(start['start']), 'resume not after prefix')
            prior = stamp(start['start'])
        raw = prefix if old else out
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
            args = ['/opt/rocm/bin/rocprofv3', '-E', str(raw / 'pmc.yaml'), '--pmc', *PASSES[mode],
                    '--output-format', 'csv', '-d', str(raw / tag), '-o', 'run', '--', *args]
        print(tag, flush=True)
        if not offline and not old:
            time.sleep(0.25)
            if arch == 'gfx942':
                require(not any(Path('/sys/class/kfd/kfd/proc').iterdir()), 'GPU in use')
        call, stdout, stderr = process(raw / tag, args, env, offline or old)
        require(stamp(call['start']) >= prior, 'non-monotone slot')
        prior = stamp(call['end'])
        if not offline and not old:
            continue
        entry = dict(call, arm=key, repeat=repeat, mode=mode, uid=pin['uid'], index=int(pin['index']))
        checked = check_bench(stdout, stderr, pin, tokens, mode == 'verify')
        if mode == 'verify':
            entry['norm'] = float(checked)
        else:
            files = list((raw / tag).rglob('*counter_collection.csv'))
            require(len(files) == 1, 'counter file count')
            header = changes.get(key, devices[arch]['cases'][key])['header']
            words = match_packet(stdout + '\n' + stderr, header, True)
            entry.update(words=words, header=header, launch=checked,
                         csv_sha256=sha(files[0]), dispatches=counters(files[0], pin, prediction, PASSES[mode]))
        history.append(entry)
    if not offline:
        image_set(binary, arch)
        dump(out / 'end.json', dict(end=utc(), plan_sha256=PLAN_SHA, raw_sha256=prefix_hash(out)))
        return
    end = read(out / 'end.json')
    require(prior < stamp(end['end']) and end['plan_sha256'] == PLAN_SHA, 'bad end receipt')
    require(end['raw_sha256'] == prefix_hash(out, ('end.json', 'receipt.json')), 'unbound acquisition')
    result = dict(start, end=end['end'], prefix=initial, slots=history, raw_sha256=end['raw_sha256'])
    if archive:
        return result
    if extract:
        dump(out / 'receipt.json', result)
    else:
        require(result == read(out / 'receipt.json'), 'counter replay differs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('arch', choices=('gfx942', 'gfx950'))
    parser.add_argument('out', type=Path)
    parser.add_argument('--prefix', type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--bench', type=Path)
    group.add_argument('--offline', action='store_true')
    group.add_argument('--extract', action='store_true')
    group.add_argument('--prefix-only', action='store_true')
    args = parser.parse_args()
    acquire(args.arch, args.out.resolve(), args.bench, args.prefix.resolve(), args.extract, args.prefix_only)
