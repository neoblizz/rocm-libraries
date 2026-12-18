#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/review13_apply.py (masked CPU, E2 only)."""

from collections import defaultdict
import json
import math
from pathlib import Path
from statistics import median, stdev

from review13_e2 import E2, build, digest, gate, margin, parse, pinned, require, selection, sha
from review9_clock import blob


def read(path):
    return json.loads(path.read_bytes())


def tree(path):
    return digest({str(file.relative_to(path)): sha(file.read_bytes())
                   for file in path.rglob('*') if file.is_file()})


def checksum(fields):
    value = 14695981039346656037
    for key in sorted(fields.keys() - {'overlay_checksum'}):
        for byte in (key + '\0' + fields[key] + '\0').encode():
            value = ((value ^ byte) * 1099511628211) % (1 << 64)
    return f'{value:016x}'


def overlays(directory, record, frozen):
    contents = {}
    for name in ('cache', 'cell', 'foreign'):
        header, data = (directory / (name + '.csv')).read_text().splitlines()
        fields = dict(zip(header.strip().split(','), data.split(','), strict=True))
        require((checksum(fields) == fields['overlay_checksum']) == (name != 'cell'), 'checksum isolation')
        contents[name] = fields
    original = contents['cache']
    require(original['git_sha'] == original['git_version'] == frozen['product']
            and original['verify_sha256'] == digest(record) and original['gsu'] == '1'
            and original['wgm'] == '' and original['verifier'] == 'bench'
            and all(original[key] == str(value) for key, value in record['key'].items()), 'overlay binding')
    require(contents['cell'] == dict(original, power_cap_w='750.00'), 'changed cell')
    foreign = dict(original, git_sha=frozen['base'], git_version=frozen['base'])
    require(contents['foreign'] == dict(foreign, overlay_checksum=checksum(foreign)), 'foreign build')


def call(directory, mode, expected):
    start = read(directory / (mode + '.start'))
    end = read(directory / (mode + '.end'))
    require(start.pop('time') <= end['time'] and end['code'] == expected, 'bad exit ' + mode)
    environment = start['environment']
    require(environment['HIP_VISIBLE_DEVICES'] == environment['PT_GPU'] == directory.name,
            'lane isolation')
    home = environment['HOME']
    pinned(directory / (mode + '.err'), end['stderr'])
    raw = pinned(directory / (mode + '.out'), end['stdout'])
    return raw, json.loads(json.dumps(start).replace(home, '$HOME'))


def launch(directory, mode, command, pins, key, frozen, device):
    trace = defaultdict(list)
    for line in command.decode().splitlines():
        field, *values = line.split('\t')
        trace[field].append(values)
    (arch, units, bus), = trace['device']
    require(arch == key['gcnArchName'] and int(units) == 304
            and bus.lower().lstrip('0') == device['bus'].lower().lstrip('0'), 'device identity')
    (index, uid, workspace, solution, symbol), = trace['identity']
    number = 0
    for digit in pins['solution_uid'][2:]:
        number = 62 * number + '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'.index(digit)
    require(int(index) == pins['installed_index'] and number == int(uid) and 0 <= int(workspace) <= 256 << 20,
            'wrong installed solution')
    require(digest(dict(solution_index=int(index), solution_uid=pins['solution_uid'], solution_name=solution,
                        kernel_name=symbol)) == pins['identity_sha256'], 'identity digest')
    timed = mode.startswith('time')
    expected, = pins['stages']['T' if timed or mode == 'apply' else 'S']
    require(len(trace['launch']) == (52 if timed else 1), 'dispatch count')
    mapped = read(directory / (mode + '.trace'))['mapped_sha256']
    for path, name, geometry in trace['launch']:
        require(name == symbol and sha(name.encode()) == expected['symbol']
                and geometry == expected['launch'] and mapped[path] == expected['image'], 'dispatch')
    libraries = frozen['original'] if mode == 'original' else frozen['libraries']['artifacts']['patched']
    require(len(trace['loaded']) == 2, 'loaded library count')
    for name in ('libhipblaslt.so', 'libtensilelite-host.so'):
        path, = [path for path, in trace['loaded'] if Path(path).name.startswith(name)]
        require(mapped[path] == libraries[name], 'mapped binary')
    require(trace['validated'] == [[str(key['m'] * key['n'])]], 'output check')
    if timed:
        (sample,), = trace['us']
        require(0 < float(sample) < math.inf, 'invalid sample')
        return float(sample)
    return {field: values for field, values in trace.items() if field != 'loaded'}


def replay():
    build()
    selected = selection()
    frozen = gate(selected)
    root = E2 / 'device'
    published = json.loads(blob('a738b42acd2', 'sessions/codex-p13-cli/e2-observations.json'))
    summaries = json.loads(pinned(E2 / 'delivered-only.json', published['delivered_only_sha256']))
    reported = {item['lane']: item for item in summaries}
    require(len(summaries) == len(reported) == 7 and published['frozen_aggregate_replay'] == 'incomplete workers'
            and published['device_evidence_sha256'] == tree(root), 'published aggregate')
    before = read(root / 'before.json')
    require(before == read(root / 'after.json') and tree(root) == '30690fdac0d8ff934cf7b64a6151f25f456e519bf3a9768426ba2369f93b7926'
            and before['freeze_sha256'] == sha((E2 / 'e2-freeze.json').read_bytes())
            and digest(before['library_manifest']) == frozen['libraries']['e1c_manifest_sha256'], 'device evidence')
    require(read(root / 'stop.json')['codes'] == {str(lane): int(lane == 1) for lane in range(8)}, 'worker exits')
    for phase in ('before', 'after'):
        pinned(root / (phase + '.meta'), published['metadata_' + phase + '_sha256'])
        pinned(root / (phase + '.json'), published['preflight_and_postflight_sha256'])
        meta = read(root / (phase + '.meta'))
        require(meta['power_cap_w'] == [750] * 8 and meta['skus'] == ['M3000100'] * 8 and meta['clocks'],
                'device metadata')
    delivered = passed = 0
    for row, pins in zip(selected, frozen['rows'], strict=True):
        lane = row['lane']
        observation = published['lanes'][lane]
        require(observation['index'] == row['index'] and observation['lane'] == lane, 'published row')
        directory = root / str(lane)
        require(before['devices'][lane] == row['provenance'], 'lane evidence')
        if lane == 1:
            pinned(root / 'lane-1.log', observation['log_sha256'])
            require(lane not in reported and observation['outcome'].startswith('refused before verify'), 'refusal')
            require(row['index'] == 137 and not directory.exists() and
                    'unknown KFD ownership' in (root / 'lane-1.log').read_text(), 'safety refusal')
            print(lane, row['index'], 'refused before bench; no delivery')
            continue
        manifest = json.loads(pinned(directory / 'bench.json', pins['bench_manifest_sha256']))
        verify = read(directory / 'verify.json')
        emit = read(directory / 'emit.json')
        record, = verify['verification']
        report = reported[lane]
        require(report['verify_sha256'] == digest(record) and report['index'] == row['index']
                and observation['tree_sha256'] == tree(directory) == report['evidence_sha256']
                and observation['outcome'] == 'delivered: all checks passed' and report['delivered'], 'lane verdict')
        require(record['edit_id'] == pins['edit_id']
                and record['argv'] == row['argv'] and digest(record['key']) == pins['key_sha256']
                and record['provenance'] == manifest['provenance'] == dict(row['provenance'], git_sha=frozen['product'])
                and emit == dict(verify, emitted=emit['emitted']), 'verification binding')
        receipt = read(directory / 'receipts' / (pins['edit_id'] + '.json'))
        require(receipt.pop('checkpoint_sha256') == digest(receipt) and not receipt['failure']
                and receipt['attempted'] == 10 and not receipt['pending'], 'receipt')
        calls = {}
        for mode in ('verify', 'emit'):
            output, calls[mode] = call(directory, mode, verify['exit_code'])
            require(output == (directory / (mode + '.json')).read_bytes(), 'report bytes')
        samples = []
        for slot, arm in enumerate('ST' * 5):
            entry = read(directory / 'logs' / f'{slot}.json')
            raw = pinned(directory / 'logs' / f'{slot}.log', entry['sha256'])
            require(entry['code'] == 0 and entry['argv'][1:] == row['argv'][slot][1:]
                    and entry['environment'] == read(directory / 'verify.start')['environment'], 'bench invocation')
            samples.append(parse(raw, row['argv'][slot], row['solution_uid'], row['stage_digests'][arm]))
        pairs = [dict(S=base, T=edit) for base, edit in zip(samples[::2], samples[1::2])]
        win = margin(pairs) is not None
        require(samples == receipt['samples'] and pairs == record['pairs_us'] and record['bitwise_ok'] is None
                and win == (record['decision'] == 'win') == bool(emit['emitted']), 'delivery')
        if not win:
            require(not (directory / 'cache.csv').exists() and len(list(directory.glob('*.start'))) == 2,
                    'refusal bypass')
            print(lane, row['index'], record['decision'], 'not delivered')
            continue
        delivered += 1
        overlays(directory, record, frozen)
        modes = ['original', 'patched', 'off', 'cell', 'foreign', 'apply']
        checks, times = {}, []
        for mode in modes + [f'time{index}' for index in range(5)]:
            if not (directory / (mode + '.start')).exists():
                require(mode.startswith('time') and not all(checks.values()), 'missing control')
                continue
            code = read(directory / (mode + '.end'))['code']
            raw, calls[mode] = call(directory, mode, code)
            try:
                require(code == 0, 'consumer failure')
                trace = launch(directory, mode, raw, pins, record['key'], frozen, before['pci'][lane])
                if mode == 'original':
                    baseline = trace
                if mode == 'patched':
                    require(trace == baseline, 'bare host mismatch')
                if mode.startswith('time'):
                    times.append(trace)
            except (ValueError, KeyError, OSError) as error:
                checks[mode] = False
                print(lane, mode, 'failed:', str(error)[:48])
            else:
                checks[mode] = True
        if len(times) == 5:
            value = median(times)
            expected = dict(median_us=value, sd_us=stdev(times), ratio_to_e1c_s=value / row['s_median_us'],
                            ratio_to_e1c_t=value / row['t_median_us'])
            require(report['timing'] == expected, 'descriptive timing mismatch')
            require(digest(calls) == pins['calls_sha256'], 'schedule')
        success = all(checks[mode] for mode in modes)
        require(len(checks) == 11 and checks == {key: value == 'pass' for key, value in report['checks'].items()},
                'published control disagreement')
        passed += success
        print(lane, row['index'], 'delivered', success, 'times', len(times))
    verdict = 'PASS' if passed == delivered >= 6 else 'FAIL'
    require(passed == published['passed_all_controls'] == published['delivered'] == delivered
            and published['dispatches_checked'] == 7 * (6 + 5 * 52), 'published counts')
    print('delivery rule', verdict, delivered, passed, 'worker gate ABORT', tree(root))


if __name__ == '__main__':
    replay()
