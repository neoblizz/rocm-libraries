#!/usr/bin/env python3
"""Usage: python3 -B tools/review13_e4.py --previews DIR [--flight DIR PIN COMMIT [--evidence PIN --lane N]].

Independent checks for the four exposed E4 keys. No CLI or runner imports.
"""

import argparse
from collections import defaultdict
from datetime import datetime
import io
import json
from math import isfinite
from pathlib import Path
from statistics import median
import tarfile

from review13_apply import checksum, overlays, read
from review13_e3 import (ROOTS, blob, check_evidence, check_protocol, device_check, digest, git, grid,
                        interval, observation, parse, pinned, require, sha)
from review13_e3r import BASE


PRODUCT = '32a5273a57dfda4d5f5e42f76e9a8b9afa03a5ab'
TOOLS = '094ce0ee5a736859e0a5bf13235591874e2e4f9c'
KEYS = (21, 184, 234, 292)
PRIOR = Path.home() / 'pt-data/codex-p13-cli/e3/attempt2/evidence/bundle'
CONTROLS = dict(original='S', patched='S', off='S', cell='S', foreign='S', apply='T')
TIMES = [f'time{sample}' for sample in range(5)]
MASK = ('HIP_VISIBLE_DEVICES', 'ROCR_VISIBLE_DEVICES', 'CUDA_VISIBLE_DEVICES')


def uid_number(case):
    number = 0
    for digit in case['solution_uid'][2:]:
        number = number * 62 + '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'.index(digit)
    return number


def selected():
    panel, bench, _ = check_protocol(PRIOR, BASE)
    rows = {}
    for index, loaded, split in zip(KEYS, (334, 15943, 76, 6144), (3, 2, 2, 2), strict=True):
        identifier = bench['order'][index]
        case = bench['cases'][identifier]
        edit = case['edit']
        require(edit['id'] == panel[index]['edit_id'] == identifier and
                case['solution_index'] == loaded and case['solution_uid'] == edit['solution_id'] and
                edit['param'] == 'GlobalSplitU' and edit['from'] == split and edit['to'] == 1 and
                'AutoGSU' in edit['derived_changes'] and case['source']['tensilelite_git'] == PRODUCT and
                case['stage_digests']['S'] == case['stage_digests']['T'] == [sha(case['kernel_name'].encode())],
                'different exposed edit')
        rows[index] = case, panel[index]['plan_sha256']
    return rows


def rank(report, case, plan):
    require(report['inputs']['plan'] == plan and report['source'] == case['source'] and
            report['ranking'][0] == case['edit']['id'] and not report['include_additions'], 'rank or input drift')
    candidate, = [item for item in report['candidates'] if item['edit']['id'] == report['ranking'][0]]
    require(candidate['edit'] == case['edit'], 'different rank-1 payload')


def dispatch(case, arm):
    require(arm in ('S', 'T'), 'unknown arm')
    count = grid(case) * (case['edit']['from'] if arm == 'S' else 1)
    return [count, 1, 1, case['threads'], 1, 1, 0, 0]


def verified(case, record, logs):
    require(record['verifier'] == 'bench' and record['repeats'] == 5 and record['bitwise_ok'] is None and
            record['noise_floor_pct'] == 1 and record['edit_id'] == case['edit']['id'] and
            record['argv'] == case['argv'] and record['provenance']['git_sha'] == PRODUCT and
            all(record[name] == case[name] for name in ('key', 'solution_index', 'solution_uid',
                                                       'solution_name', 'kernel_name')), 'verification binding')
    bias_off = None if case['key']['bias_vector'] else 'bf16_r'
    times = [parse(raw, command, case['solution_uid'], case['stage_digests'][arm], bias_off_type=bias_off)
             for raw, command, arm in zip(logs, case['argv'], 'ST' * 5, strict=True)]
    result = observation(times)
    require(times == [pair[arm] for pair in record['pairs_us'] for arm in 'ST'] and
            all(record[name] == value for name, value in result.items()), 'wrong timing or decision')
    return result


def expected_row(record):
    fields = ('solution_index', 'kernel_name', 'solution_name', 'verifier', 's_median_us',
              't_median_us', 'noise_floor_pct', 'dispersion_log', 'bitwise_ok')
    row = dict(schema_version=1, git_version=PRODUCT, **record['key'], required_workspace=256 << 20,
               us=record['t_median_us'], overlay_schema=1, solution_uid=uid_number(record), gsu=1, wgm=None,
               verify_sha256=digest(record), **record['provenance'], **{name: record[name] for name in fields})
    cells = {name: '' if value is None else str(value) for name, value in row.items()}
    cells['bitwise_ok'] = 'null'
    row['overlay_checksum'] = cells['overlay_checksum'] = checksum(cells)
    return row, cells


def delivery(record, emitted, cache):
    """Check both directions even when there are no emitted rows to exercise."""
    if record['decision'] != 'win':
        require(not emitted and cache is None, 'unexpected delivery')
        return
    expected, cells = expected_row(record)
    require(digest(emitted) == digest([expected]) and cache is not None, 'lost win or wrong emitted record')
    header, body = cache.decode().splitlines()
    names = header.strip().split(',')
    require(len(names) == len(cells) and dict(zip(names, body.split(','), strict=True)) == cells,
            'wrong on-disk overlay')


def sources(flight, cases, commit, *, e5=False):
    paths = ('projects/hipblaslt/utilities/optgraph', 'projects/hipblaslt/tensilelite/tensilelite')
    with tarfile.open(fileobj=io.BytesIO(git('archive', PRODUCT, *paths))) as archive:
        expected = {entry.name: sha(archive.extractfile(entry).read()) for entry in archive
                    if entry.isfile() and entry.name.endswith('.py')}
    for case, _ in cases.values():
        expected[case['source']['logic_file']] = case['source']['logic_sha256']
    require(flight['sources']['python'] == expected, 'different stock planner or verifier')
    changed = git('diff', '--name-only', '04ea93860a3', PRODUCT, '--', 'projects/hipblaslt/library')
    patched = flight['sources']['patched']
    require(not changed and len(patched) == 6 and all(
        checksum == sha(git('show', PRODUCT + ':' + name)) for name, checksum in patched.items()),
        'different host sources')
    runtime = flight['evidence']['runtime']
    for name, expected_hash in runtime.items():
        require(expected_hash == sha(blob(commit, 'sessions/codex-p13-cli/' + name)), 'changed runtime: ' + name)
    required = {'e4_freeze.py', 'e4_protocol.py', 'e4_observer/sitecustomize.py', 'e4_check.py', 'e4_run.py'}
    required.update({'e5_apply.cpp', 'e5_init.cpp', 'e5_protocol.py', 'e5_freeze.py', 'e5_run.py'}
                    if e5 else {'e4_apply.cpp'})
    require(required <= runtime.keys(), 'missing consumer or observer')


def loaders(root, flight, *, keys=KEYS, e5=False):
    base = {'bash', 'device', 'env', 'flock', 'git', 'mkdir', 'origami', 'python3', 'rocisa', 'sleep'}
    if e5:
        base.add('encoding')
        require(flight['loader']['encoding']['target'] == flight['evidence']['bin']['e5-encoding'], 'encoding')
    contexts = ('S', 'bench', 'original', 'patched', 'time0')
    require(flight['loader'].keys() == base | {f'{index}-{mode}' for index in keys for mode in contexts},
            'loader coverage')
    binaries = flight['evidence']['bin']
    host = flight['installation']['host']
    for label, evidence in flight['loader'].items():
        result = pinned((root / 'proof/loader' / (label + '.json')).read_bytes(), evidence['proof'])
        env, mapped = result['environment'], evidence['mapped']
        require(result['code'] == 0 and not result['stderr'] and all(env[key] == '-1' for key in MASK)
                and not any(error in result['stdout'] for error in ('not found', 'undefined symbol', 'error:')),
                'loader error: ' + label)
        if 'LD_PRELOAD' in env:
            require(env['LD_TRACE_LOADED_OBJECTS'] == '1' and env['LD_BIND_NOW'] == env['LD_WARN'] == 'yes',
                    'incomplete relocation trace')
        else:
            require(result['command'][1] == '-r', 'missing relocation check')
        if label in ('rocisa', 'origami'):
            module = Path(env['LD_PRELOAD']).name
            require(mapped[module] == flight['evidence']['deps'][('rocisa/' if label == 'rocisa' else '') + module]
                    and not any(name.startswith(('libamdhip', 'libhsa-')) for name in mapped), 'adapter linkage')
        if label not in base:
            mode = label.split('-')[1]
            libraries = host['original' if mode == 'original' else 'patched']
            capture = binaries['capture.so'] if mode in ('original', 'patched') or (mode == 'S' and not e5) else None
            witness = binaries['e5-witness.so'] if e5 and mode == 'S' else None
            target = host['bench'] if mode in ('S', 'bench') else binaries['e5-apply' if e5 else 'e4-apply']
            require(evidence['target'] == target and mapped.get('capture.so') == capture and
                    mapped.get('e5-witness.so') == witness and
                    all(mapped[name + '.1'] == checksum for name, checksum in libraries.items()),
                    'loader binding: ' + label)


def schedule(home, case, plan, lane, *, e5=False):
    """Reconstruct all possible calls, including controls not reached on a non-win."""
    data = home / 'pt-data'
    root = data / 'codex-p13-cli' / ('e5' if e5 else 'e4')
    folder = root / 'run' / str(case['index'])
    library = data / ROOTS[case['identity']['wire']] / 'inputs' / case['identity']['release']
    bench = root / 'build/clients/hipblaslt-bench'
    scorer = root / 'deps/origami-score'
    package = root / 'product/projects/hipblaslt'
    calls = {}
    for mode in ('S', 'T', 'run', *CONTROLS, *TIMES):
        build = data / 'codex-detaxis/host/build-gfx942' if mode == 'original' else root / 'build'
        env = dict(HOME=home, PATH='/usr/bin:/bin:/opt/rocm/bin', LC_ALL='C.UTF-8', OMP_NUM_THREADS=1,
                   OPENBLAS_NUM_THREADS=1, HIPBLASLT_TENSILE_LIBPATH=library, PT_GPU=lane, HIP_VISIBLE_DEVICES=lane,
                   LD_LIBRARY_PATH=f'{build}/library:{build}/tensilelite:/opt/rocm/lib')
        if mode in ('S', 'T', *CONTROLS):
            capture = 'e5-witness.so' if e5 and mode in ('S', 'T') else 'capture.so'
            limit = 2 if e5 and CONTROLS.get(mode, mode) == 'S' else 1
            env.update(LD_PRELOAD=root / 'bin' / capture, E1_LIMIT=limit, E1_CAPTURE=folder / (mode + '.trace'))
        if mode == 'run':
            env.update(E4_FIRST=case['edit']['id'], E4_PLAN=plan, E4_LOGDIR=folder / 'logs', E4_BENCH=bench,
                       E4_SCORER=scorer, KMP_INIT_AT_FORK='FALSE', PYTHONHASHSEED=13, PYTHONDONTWRITEBYTECODE=1,
                       PYTHONPATH=f'{root}/runtime/e4_observer:{root}/deps:{package}/utilities:{package}/tensilelite')
            argv = ['/usr/bin/python3', '-B', '-m', 'optgraph', 'run', '--logic',
                    root / 'product' / case['source']['logic_file'], '--edit-id-scheme', 'logic-row-v1',
                    '--scorer', scorer, '--limit', '1', '--lane', '0/1', '--noise-floor-pct', '1', '--json',
                    '--verifier', 'bench', '--bench', bench, '--bench-input', folder / 'bench.json',
                    '--checkpoint-dir', folder / 'receipts', '--hold-file', home / 'pt-locks/pool/HOLD',
                    '--overlay', folder / 'cache.csv', '--output', folder / 'report.json']
        elif mode in ('S', 'T'):
            argv = [bench, *case['argv']['ST'.index(mode)][1:-5], '-i', '1', '-j', '2']
        else:
            argv = [root / ('bin/e5-apply' if e5 else 'bin/e4-apply'), 'time' if mode in TIMES else 'check', case['index'],
                    case['solution_index'], uid_number(case)]
            if mode not in ('original', 'patched'):
                cache = mode if mode in ('cell', 'foreign') else 'cache'
                env.update(HIPBLASLT_TUNING_MODE='cache', HIPBLASLT_TUNING_CACHE_PATH=folder / (cache + '.csv'))
                if mode != 'off':
                    env['HIPBLASLT_TUNING_OVERLAY'] = 1
        calls[mode] = dict(argv=list(map(str, argv)), environment={name: str(value) for name, value in env.items()})
    return calls


def preflight(root, pin, commit, cases, directory):
    protocol = pinned((root / 'protocol.json').read_bytes(), pin)
    flight = pinned((root / 'preflight.json').read_bytes(), protocol['preflight_sha256'])
    parent = pinned((root / 'data/e3-protocol.json').read_bytes(), BASE)
    require(protocol['product'] == PRODUCT and protocol['tools'] == TOOLS and protocol['indices'] == list(KEYS)
            and protocol['controls'] == CONTROLS and protocol['descriptive'] == TIMES
            and protocol['cutoff_ns'] == 1800 * 10**9 and protocol['preregistration_sha256'] ==
            sha(blob('468f33e1c78', 'orchestration/specs/e4-prereg.md')) == sha((root / 'data/e4-prereg.md').read_bytes()),
            'different E4-A1')
    require(set(flight['evidence']) == {'bin', 'runtime', 'deps', 'data', 'proof'}, 'missing evidence group')
    for group, inventory in flight['evidence'].items():
        folder = root / group
        require(inventory == {str(path.relative_to(folder)): sha(path.read_bytes()) for path in folder.rglob('*')
                              if path.is_file() and not path.is_symlink()}, 'changed evidence: ' + group)
    sources(flight, cases, commit)
    loaders(root, flight)
    installed = flight['installation']
    require(protocol['inventory_sha256'] == digest(dict(installation=installed, loader=flight['loader'])) and
            all(parent['library_manifest']['binaries'][name] == checksum
                for name, checksum in installed['host']['original'].items()), 'changed original host')
    require(protocol['devices'] == [dict(old, provenance=dict(old['provenance'], git_sha=PRODUCT))
                                    for old in parent['devices']], 'device drift')
    for name, field in [('e3-device', 'query'), ('capture.so', 'capture'), ('ptpool.sh', 'ptpool'),
                        ('e1_trace.cpp', 'trace_source')]:
        require(flight['evidence']['bin'][name] == parent[field + '_sha256'], 'different helper: ' + name)
    for index, (case, plan) in cases.items():
        key = str(index)
        identity = case['identity']
        release = 'e3/' + identity['release']
        require(installed['objects'][release] == parent['library_manifest']['objects'][release] and
                installed['bindings'][key] == dict(index=case['solution_index'], uid=uid_number(case),
                                                    module=identity['image'], table=identity['table'],
                                                    symbol=sha(case['kernel_name'].encode())), 'module identity')
        proof = root / 'proof' / key
        logs = proof / 'logs'
        dry = (proof / 'dry.json').read_bytes()
        require(dry == (directory / f'{index:03}.13.json').read_bytes(), 'different preview')
        ranks = flight['ranks'][key]
        rank(pinned((logs / 'rank.json').read_bytes(), ranks['rank']), case, plan)
        require(ranks['first'] == case['edit']['id'] and ranks['dry'] == sha(dry) and
                ranks['plan'] == plan == sha((logs / 'plan.json').read_bytes()) and
                ranks['scores'] == json.loads(dry)['inputs']['scores'] == sha((logs / 'scores.json').read_bytes()),
                'observer drift')
        for lane, (device, command) in enumerate(zip(protocol['devices'], protocol['commands'][key], strict=True)):
            binding = {name: case[name] for name in ('key', 'solution_uid', 'solution_index',
                                                     'kernel_name', 'solution_name')}
            manifest = dict(schema='optgraph.bench/1', plan_sha256=plan, provenance=device['provenance'],
                            library_manifest_sha256=protocol['inventory_sha256'], cases={ranks['first']: binding})
            require(digest(manifest) == command['manifest_sha256'], 'manifest drift')
            require(digest(schedule(Path(flight['home']), case, plan, lane)) == command['schedule_sha256'],
                    'schedule drift')
    print('Preflight', protocol['preflight_sha256'], 'files', sum(map(len, flight['evidence'].values())),
          'contexts', len(flight['loader']), 'manifests', len(cases) * len(protocol['devices']))
    return protocol, flight


def previews(directory, cases):
    for index, (case, plan) in cases.items():
        raw = (directory / f'{index:03}.13.json').read_bytes()
        require(raw == (directory / f'{index:03}.37.json').read_bytes(), 'seed drift')
        report = json.loads(raw)
        rank(report, case, plan)
        require(not report['verification'] and not report['emitted'] and len(report['previews']) == 1 and
                report['previews'][0]['edit_id'] == case['edit']['id'], 'not a single preview')
        print(index, 'rank-1 removal, preview only', sha(raw), 'expected X',
              [dispatch(case, arm)[0] for arm in 'ST'])


def pipes(folder, result, mode, calls):
    require(result['call'] == calls[mode], 'actual call differs from freeze: ' + mode)
    for stream, suffix in [('stdout', 'out'), ('stderr', 'err')]:
        require(sha((folder / f'{mode}.{suffix}').read_bytes()) == result[stream], 'changed pipe')
    path = folder / (mode + '.trace')
    captured = mode in ('S', 'T', *CONTROLS)
    require(captured == path.exists() and
            result['trace'] == (sha(path.read_bytes()) if captured else None), 'trace mismatch')
    return (folder / (mode + '.out')).read_bytes()


def trace(folder, case, mode, result, home):
    identity = case['identity']
    expected = home / 'pt-data' / ROOTS[identity['wire']] / 'inputs' / identity['release'] / identity['main']
    line, = (folder / (mode + '.trace')).read_text().splitlines()
    module, symbol, geometry, arguments, scratch = line.split('\t')
    arm = CONTROLS.get(mode, mode)
    require(result['code'] == 76 and Path(module) == expected and symbol == case['kernel_name'] and
            list(map(int, geometry.split())) == dispatch(case, arm) and 0 < len(bytes.fromhex(arguments)) <= 4096 and
            0 <= int(scratch) < 2**64, 'dispatch mismatch: ' + mode)
    return module


def consumer(output, case, mode, device, result, flight):
    fields = defaultdict(list)
    for line in output.decode().splitlines():
        name, *values = line.split('\t')
        fields[name].append(values)
    index, uid, workspace = fields['selected'][0]
    key = case['key']
    symbols = case['kernel_name']
    validation = [str(key['k'] + 32 * key['bias_vector'])]
    if 'helper' in case:
        if CONTROLS.get(mode) == 'S':
            symbols += '; ' + case['helper']
        validation = ['2', {'f8_fnuz_r': '48', 'bf8_fnuz_r': '44'}[key['d_type']]]
    expected_fields = {'device', 'selected', 'identity', 'validated', 'loaded'}
    if mode in TIMES:
        expected_fields.add('us')
    require(fields.keys() == expected_fields, 'unexpected consumer output: ' + mode)
    require(fields['device'] == [[device['arch'], '304', device['pci']['bus']]] and
            len(fields['selected']) == 1 and int(index) == case['solution_index'] and int(uid) == uid_number(case)
            and 0 <= int(workspace) <= 256 << 20 and fields['identity'] == [[case['solution_name'], symbols]]
            and fields['validated'] == [[str(key['m'] * key['n']), *validation]],
            'consumer identity or validation failure: ' + mode)
    label = 'original' if mode == 'original' else 'patched'
    libraries = flight['installation']['host'][label]
    paths = result['call']['environment']['LD_LIBRARY_PATH'].split(':')[:2]
    require(sorted(name for name, in fields['loaded']) ==
            sorted(str(Path(path) / (name + '.1')) for path, name in zip(paths, sorted(libraries), strict=True)),
            'loaded libraries')
    if mode in TIMES:
        (value,), = fields['us']
        require(result['code'] == 0 and isfinite(float(value)) and float(value) > 0, 'descriptive run')
        return float(value)


def stock(folder, case, plan, device, command, result, flight):
    proof = flight['ranks'][folder.name]
    logs = folder / 'logs'
    for name in ('plan', 'scores', 'rank'):
        require(sha((logs / (name + '.json')).read_bytes()) == proof[name], 'live input drift: ' + name)
    manifest = pinned((folder / 'bench.json').read_bytes(), command['manifest_sha256'])
    report = read(folder / 'report.json')
    rank(report, case, plan)
    require(digest(report) == result['stdout'] and report['exit_code'] == result['code'] and
            report['inputs']['bench'] == digest(manifest), 'report drift')
    record, = report['verification']
    require(record['provenance'] == device['provenance'] and record['manifest_sha256'] == digest(manifest)
            and record['binary_sha256'] == flight['installation']['host']['bench'] and
            record['library_manifest_sha256'] == manifest['library_manifest_sha256'], 'wrong bench context')
    raw = []
    env = result['call']['environment']
    for ordinal, argv in enumerate(case['argv']):
        receipt = read(logs / f'{ordinal}.json')
        raw.append((logs / f'{ordinal}.log').read_bytes())
        require(receipt == dict(code=0, environment=env, argv=[env['E4_BENCH'], *argv[1:]], sha256=sha(raw[-1])),
                'unexpected child environment, argv, exit or log')
    require(len(list(logs.iterdir())) == 23, 'extra slot')
    stats = verified(case, record, raw)
    require(result['code'] == (0 if stats['decision'] == 'win' else 3), 'wrong verifier exit')
    state = read(folder / 'receipts' / (case['edit']['id'] + '.json'))
    stamp = state.pop('checkpoint_sha256')
    require(digest(state) == stamp and state['pending'] is state['failure'] is None and state['attempted'] == 10
            and state['samples'] == [pair[arm] for pair in record['pairs_us'] for arm in 'ST'], 'incomplete receipt')
    cache = folder / 'cache.csv'
    delivery(record, report['emitted'], cache.read_bytes() if cache.exists() else None)
    if stats['decision'] == 'win':
        overlays(folder, record, dict(product=PRODUCT, base=TOOLS))
    return stats


def replay(root, evidence, lane, pin, protocol, flight, cases, *, e5_trace=None):
    """Audit a complete launch; a partial or anomalous journal requires separate inspection."""
    count = check_evidence(root, evidence)
    run = root / 'run'
    journal = read(run / 'journal.json')
    require(journal['lane'] == lane and journal['protocol'] == pin and journal['pending'] is None, 'wrong journal')
    relay = '2026-12-18T16:40:15-08:00' if e5_trace else '2026-12-18T16:11:57-08:00'
    require(lane == 0 and datetime.fromisoformat(journal['started']).timestamp() + 52 >
            datetime.fromisoformat(relay).timestamp(), 'check steering relay')
    inspect = e5_trace or trace
    device = protocol['devices'][lane]
    events = {}
    previous = 0
    for entry in journal['events']:
        label = entry['label']
        start, end = interval(entry)
        require(label not in events and previous <= start and 'result' in entry, 'stopped or repeated: ' + label)
        previous = end
        value = events[label] = entry['result']
        if label == 'inventory':
            require(value == protocol['inventory_sha256'], 'changed postflight inventory')
            continue
        probe = value.get('meta', value)
        if 'start_ns' in probe:
            first, last = interval(probe)
            require(start <= first <= last <= end, 'probe outside journal')
        if label.endswith('/kfd'):
            require(value['code'] == 0 and 'No KFD PIDs currently running' in value['stdout'] and
                    'DRM device' not in value['stdout'], 'ownership refusal')
    sample = events['sample']
    require(sample['code'] == 0 and sorted(sample['stdout'].splitlines()) == list('01234567'), 'not idle')
    begin = sample['start_ns']
    order = ['sample', 'admission/kfd', 'before/meta', 'before/device']
    for side in ('before', 'after'):
        device_check(lane, device, dict(lane=lane, before=events['before/meta'], device=events[side + '/device']),
                     dict(state='finished', after=events['after/meta']))
    wins = 0
    outcomes = {}
    home = Path(flight['home'])
    for index, (case, plan) in cases.items():
        key = str(index)
        folder = run / key
        group = {name[len(key)+1:]: result for name, result in events.items() if name.startswith(key + '/')}
        require(group['start/kfd']['end_ns'] - begin < protocol['cutoff_ns'] and
                group['binding'] == flight['installation']['bindings'][key], 'late or unbound key')
        modes = ['start/kfd', 'binding', 'S', 'T', 'verify/kfd', 'run']
        calls = schedule(home, case, plan, lane, e5=bool(e5_trace))
        for arm in 'ST':
            pipes(folder, group[arm], arm, calls)
            inspect(folder, case, arm, group[arm], home)
        result = group['run']
        pipes(folder, result, 'run', calls)
        command = protocol['commands'][key][lane]
        stats = stock(folder, case, plan, device, command, result, flight)
        times = []
        if stats['decision'] == 'win':
            wins += 1
            modes.extend(['controls/kfd', *CONTROLS, *TIMES])
            for mode in (*CONTROLS, *TIMES):
                output = pipes(folder, group[mode], mode, calls)
                value = consumer(output, case, mode, device, group[mode], flight)
                if mode in CONTROLS:
                    inspect(folder, case, mode, group[mode], home)
                else:
                    times.append(value)
            stats['descriptive_us'] = median(times)
        outcomes[index] = stats, times
        order.extend(key + '/' + mode for mode in modes)
        print(index, 'split', case['edit']['from'], stats)
    order.extend(['postflight/kfd', 'after/meta', 'after/device', 'inventory'])
    require(list(events) == order and previous <= journal['end_ns'] and
            events['inventory'] == protocol['inventory_sha256'], 'unexpected event order or postflight')
    print('files', count, 'lane', lane, 'exclusive_ns', journal['end_ns'] - begin, 'emitted', wins,
          'all controls pass' if wins else 'no delivery; no apply verdict')
    return outcomes, begin, journal['end_ns']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previews', type=Path, required=True)
    parser.add_argument('--flight', nargs=3, metavar=('DIR', 'PIN', 'COMMIT'))
    parser.add_argument('--evidence')
    parser.add_argument('--lane', type=int, choices=range(8))
    args = parser.parse_args()
    if args.evidence and (args.lane is None or not args.flight):
        parser.error('evidence replay requires --lane and --flight')
    cases = selected()
    previews(args.previews, cases)
    if args.flight:
        root, pin, commit = args.flight
        protocol, flight = preflight(Path(root), pin, commit, cases, args.previews)
        if args.evidence:
            replay(Path(root), args.evidence, args.lane, pin, protocol, flight, cases)
