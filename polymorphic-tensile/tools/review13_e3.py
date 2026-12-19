#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/review13_e3.py {--self-test,--frozen,--d37 DIR,--installed DIR,--protocol DIR PIN,--run DIR PIN,--posthoc DIR PIN,--evidence DIR PIN}.

Independent statistics for 1d48cba7d55:E3.md and b505aa932f0:F1–F8.
No product, scorer or worker imports. Input times are in microseconds.
"""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction
import json
from math import hypot, isfinite, log, prod, sqrt
from pathlib import Path
from random import Random
from statistics import median

from review9_clock import blob, git, require, sha
from review13_receipts import ROOTS as D37_ROOTS, digest, parse


FORECAST = 'e9fafa6d05f1a4d1c283aa5f12fb5988616397c0'
MANIFEST = '08dd957c02e4c838f0d9d2a73d00ceda284ca606069f89274c7bbb89462684bc'
SESSION = 'sessions/codex-p13-origami/'
INSTALLED = 'ce0f124ab843c38506d52deb2e1ce5d0d2763dfa5f35b5024152a169f852ef96'
FIRST_PROTOCOL = '644ed96d75eb07f491a715938720081aa4ee02fe638501b9580a78876e832022'
FIRST_QUERY = 'b8d729439ec5a83d725f3dabb15679efc77586b9d80babdf54026f541bc91cbe'
FIRST_CAPTURE = 'a81290e7da9f0d7e19234f57668628c99e5e5c9ba99076a18049b9df9c2a2b0e'
ROOTS = dict(D37_ROOTS, e3='codex-p13-cli/e3/bundle/installed')


def pinned(raw, checksum):
    require(sha(raw) == checksum, 'changed evidence file')
    return json.loads(raw)


def check_evidence(directory, pin):
    """Check exact membership, not just the files a scorer happened to consume."""
    manifest = directory / 'evidence.sha256'
    raw = manifest.read_bytes()
    require(sha(raw) == pin, 'wrong evidence manifest')
    entries = {}
    for line in raw.decode().splitlines():
        checksum, name = line.split('  ', 1)
        require(name not in entries, 'duplicate evidence entry')
        entries[name] = checksum
    for path in directory.rglob('*'):
        require(not path.is_symlink(), 'linked evidence')
        if path != manifest and not path.is_dir():
            name = path.relative_to(directory).as_posix()
            require(path.is_file() and entries.pop(name, None) == sha(path.read_bytes()),
                    'changed or extra evidence: ' + name)
    require(not entries and raw, 'missing or empty evidence')
    return len(raw.splitlines())


def integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def frozen_panel():
    """Join the two independently frozen sets by index, identity and input digest."""
    def read(name, checksum):
        return pinned(blob(FORECAST, SESSION + name), checksum)

    def collect(index, prefix):
        rows = []
        for lane, item in enumerate(index['shards']):
            shard = read(prefix + item['path'], item['sha256'])
            require(shard['lane'] == lane and [row['index'] for row in shard['rows']] ==
                    list(range(lane, 400, 8)), 'bad shard order')
            rows.extend(shard['rows'])
        return sorted(rows, key=lambda row: row['index'])

    manifest = read('forecasts/manifest.json', MANIFEST)
    sample = read('e3-sample.json', manifest['sample_index_sha256'])
    forecasts = collect(manifest, 'forecasts/')
    require(digest(forecasts) == manifest['rows_sha256'], 'changed forecasts')
    panel = []
    for source, forecast in zip(collect(sample, ''), forecasts, strict=True):
        require(all(source[field] == forecast[field] for field in
                    ('index', 'lane', 'split', 'solution_uid')) and forecast['to'] == 1 and
                source['restricted_sha256'] == forecast['logic_sha256'], 'changed incumbent')
        panel.append(dict(source, edit_id=forecast['edit_id'], plan_sha256=forecast['plan_sha256'],
                          **forecast['scores']))
    require(digest([row['edit_id'] for row in panel]) == manifest['edit_ids_sha256'] and
            queues(panel) == manifest['orders'], 'changed IDs or queues')
    return panel


def commands(key, installed_index):
    """Rebuild the two invocations without using the product's argv builder."""
    base = ['hipblaslt-bench']
    for name in ('m', 'n', 'k', 'batch_count', 'transA', 'transB', 'a_type', 'b_type',
                 'c_type', 'd_type', 'compute_type'):
        base.extend([('-' if len(name) == 1 else '--') + name, str(key[name])])
    base.extend(['--alpha', '1', '--beta', '0', '--c_equal_d', '--api_method', 'cpp',
                 '--algo_method', 'index', '--solution_index', str(installed_index),
                 '--print_kernel_info', '--uniform_summation_order',
                 str(key['uniform_summation_order']), '--workspace', '268435456'])
    if key['bias_vector']:
        base.extend(['--bias_vector', '--bias_type', 'f32_r'])
    for scale in ('scaleA', 'scaleB', 'scaleC', 'scaleD'):
        if key[scale]:
            base.extend(['--' + scale, '1'])
    timing = ['-j', '4', '-i', '48', '--use_gpu_timer']
    return [base + timing, base + ['--splitk', '1'] + timing] * 5


def grid(case):
    """Flat static launches only: ContractionSolution::calculateGrid, generateSingleCall."""
    key = case['key']
    require(key['batch_count'] == 1, 'unexpected batch')
    tiles = [1 + (key[axis] - 1) // tile for axis, tile in zip('mn', case['macro_tile'], strict=True)]
    return prod(tiles) * case['threads']


def check_install(directory):
    """Read the actual staged lazy tables, independently of C's catalog rebuild."""
    from codex_review_library import encoded, read

    installed = pinned((directory / 'installed.json').read_bytes(), INSTALLED)
    groups = defaultdict(list)
    shifted = 0
    grids = []
    for row, case in zip(frozen_panel(), installed['rows'], strict=True):
        identity = case['identity']
        require(row['solution_uid'] == identity['uid'] == case['solution_uid'] and
                case['case'] == identity['case'] == f"e3-{row['index']:03}" and
                identity['wire'] == 'e3', 'wrong installation row')
        groups[identity['release'], identity['main'][:-3]].append((row, case))
        shifted += row['slot'] != case['solution_index']
        grids.append(grid(dict(case, key=row['key'])))
    root = directory / 'installed/inputs'
    require({path.name for path in root.iterdir()} == installed['releases'].keys(), 'release set')
    for release, files in installed['releases'].items():
        folder = root / release
        require({path.name: sha(path.read_bytes()) for path in folder.iterdir()
                 if not path.is_symlink()} == files and len(files) == len(list(folder.iterdir())),
                'staged files differ')
        prefix = 'TensileLiteLibrary_lazy_gfx942_'
        indices = read(folder / (prefix + 'UidMapping.dat.zlib'))
        ranges = read(folder / (prefix + 'Mapping.dat.zlib'))
        for group, table in groups:
            if group != release:
                continue
            solutions = read(folder / (table + '.dat.zlib'))['solutions']
            by_index = {entry['index']: entry for entry in solutions}
            require(len(by_index) == len(solutions), 'ambiguous loaded index')
            for row, case in groups[group, table]:
                index = case['solution_index']
                entry = by_index[index]
                mapping = entry['sizeMapping']
                support = entry['internalArgsSupport']
                uid = entry['solutionUid']
                require(encoded(uid) == row['solution_uid'] and indices[uid] == index and
                        ranges[max(start for start in ranges if start <= index)] == table and
                        entry['libraryLogicIndex'] == row['slot'] and entry['name'] == case['solution_name'] and
                        entry['kernelName'] == case['kernel_name'] and
                        sha(entry['kernelName'].encode()) == row['symbol_sha256'], 'installed identity')
                require(mapping['globalSplitU'] == -1 and support['gsu'] and support['version'] >= 1 and
                        mapping['workAssignment'] == 'StaticGrid' and mapping['clusterDim'] == [1, 1] and
                        mapping['tileProcessingStrategy'] == 'None' and
                        prod(mapping['workGroup']) == case['threads'] and
                        mapping['macroTile'][:2] == case['macro_tile'] and
                        mapping['globalAccumulation'] == case['global_accumulation'], 'unexpected grid')
    print('Staged releases, files, tables, shifted indices, T global X bounds:',
          len(installed['releases']), sum(map(len, installed['releases'].values())), len(groups), shifted,
          min(grids), max(grids))


def bound_row(run, case, identifier, span, manifest, manifest_hash, context):
    """Recreate the journal's initial identity and checkpoint binding from launch pins."""
    index = case['index']
    lane = str(index % 8)
    identity = case['identity']
    root = '$DATA/codex-detaxis/host/build-gfx942'
    release = f"$DATA/{ROOTS[identity['wire']]}/inputs/{identity['release']}"
    environment = dict(PT_GPU=lane, HIP_VISIBLE_DEVICES=lane, OMP_NUM_THREADS='1',
                       LD_PRELOAD=None, LD_AUDIT=None, HIPBLASLT_TENSILE_LIBPATH=release,
                       LD_LIBRARY_PATH=f'{root}/library:{root}/tensilelite:$ROCM/lib')
    initial = dict(schema='optgraph.verify/1', verifier='bench', edit_id=identifier,
                   index=index, lane=int(lane), case=case['case'], solution_uid=case['solution_uid'],
                   stage_digests=case['stage_digests'], verifier_git=manifest['verifier_git'],
                   label_source_sha256=manifest['label_source_sha256'], environment=environment,
                   provenance=manifest['provenance'], manifest_sha256=manifest_hash,
                   binary_sha256=manifest['binaries']['hipblaslt-bench'], context_sha256=context,
                   library_manifest_sha256=manifest['library_manifest_sha256'], bitwise_ok=None,
                   noise_floor_pct=0, repeats=5)
    journal = pinned((run / 'records' / f'{index:03}.json').read_bytes(), span['record_sha256'])
    require(span['index'] == index and digest({key: journal[key] for key in initial}) == digest(initial),
            'wrong row provenance')
    receipt = pinned((run / 'slots' / (identifier + '.json')).read_bytes(), journal['receipt_sha256'])
    checksum = receipt.pop('checkpoint_sha256')
    initial.update(argv=[], decision='error', s_median_us=None, t_median_us=None, ln_ratio=None)
    binding = dict(record=initial, commands=case['argv'][:2], kernel_name='', solution_name='',
                   stages=case['stage_digests'], retain_stdout=True)
    require(checksum == digest(receipt) and receipt['schema'] == 'optgraph.checkpoint/1' and
            receipt['binding_sha256'] == digest(binding), 'unbound checkpoint')
    key = case['key']
    bias_off = None if key['bias_vector'] else {2: 'f16_r', 14: 'bf16_r'}[key['bias_type']]
    return raw_slots(run, case, journal, receipt, bias_off)


def geometry(run, case, span):
    """F4. Verify raw witnesses before interpreting any timed receipt."""
    index = case['index']
    folder = run / 'geometry' / f'{index:03}'
    receipt = pinned((folder / 'witness.json').read_bytes(), span['geometry_sha256'])
    require(receipt['index'] == index and receipt['pending'] is None, 'unfinished witness')
    previous, end = interval(span)
    cutoff = span['timing_start_ns']
    if cutoff is not None:
        require(integer(cutoff) and previous <= cutoff <= end, 'invalid timed boundary')
        end = cutoff
    traces = {}
    codes = []
    for arm, call in zip('ST', receipt['calls'], strict=True):
        start, finish = interval(call)
        require(previous <= start <= finish <= end, 'out-of-order witness')
        previous = finish
        timed = case['argv']['ST'.index(arm)]
        require(call['arm'] == arm and call['argv'] == timed[:-5] + ['-i', '1', '-j', '2'] and
                call['limit'] == len(case['stage_digests'][arm]) and integer(call['code']),
                'witness command mismatch')
        codes.append(call['code'])
        for suffix, field in [('out', 'stdout'), ('err', 'stderr'), ('trace', 'trace')]:
            path = folder / f'{arm}.{suffix}'
            if field == 'trace' and not path.exists():
                require(call[field] is None, 'missing trace')
                continue
            raw = path.read_bytes()
            require(sha(raw) == call[field], 'changed witness')
            if field == 'trace':
                traces[arm] = raw.decode().splitlines()
    if any(code not in (76, 77) for code in codes):
        require(span['refusal'] == 'untimed witness failed' and span['observed_split'] is None,
                'unexpected witness failure')
        return False
    identity = case['identity']
    release = Path('pt-data') / ROOTS[identity['wire']] / 'inputs' / identity['release']
    main = {}
    for arm in 'ST':
        names = []
        for ordinal, line in enumerate(traces[arm]):
            path, symbol, shape, payload, workspace = line.split('\t')
            module = Path(path)
            require(module.is_absolute() and module.parent.parts[-len(release.parts):] == release.parts and
                    (module.name in identity['helpers'] if ordinal else module.name == identity['main']),
                    'wrong witness module')
            size, *rest = map(int, shape.split())
            threads = 256 if ordinal else case['threads']
            require(size > 0 and size % threads == 0 and rest == [1, 1, threads, 1, 1, 0, 0] and
                    0 < len(bytes.fromhex(payload)) <= 4096 and 0 <= int(workspace) < 2**64 - 1,
                    'invalid dispatch')
            if not ordinal:
                require(symbol == case['kernel_name'], 'wrong witness kernel')
                main[arm] = size
            names.append(sha(symbol.encode()))
        if span['refusal'] in (None, 'benchmark on hold'):
            require(names == case['stage_digests'][arm], 'wrong witness stages')
    split, remainder = divmod(main['S'], main['T'])
    require(main['T'] == grid(case) and not remainder and split == span['observed_split'],
            'wrong absolute grid or split')
    if split != case['edit']['from']:
        require(span['refusal'] == 'resolver discrepancy', 'unreported split mismatch')
        return False
    require(codes == [76, 76] and span['refusal'] in (None, 'benchmark on hold'),
            'inspect unexpected geometry refusal')
    return span['refusal'] is None


def raw_slots(run, case, journal, receipt, bias_off_type=None):
    """Verify every successful prefix, including those before a failed call."""
    attempts = receipt['attempted']
    failure = receipt['failure']
    slots = receipt['slots']
    require(integer(attempts) and 1 <= attempts <= 10 and len(slots) == attempts and
            journal['pending'] is False and receipt['pending'] is None and
            journal['slots'] == slots and journal['argv'] == case['argv'][:attempts],
            'slot order or completion mismatch')
    directory = run / 'slots' / f"{case['index']:03}"
    expected = [f"{ordinal}-{'ST'[ordinal % 2]}.log" for ordinal in range(attempts)]
    require(sorted(path.name for path in directory.iterdir()) == expected, 'unexpected slot logs')
    times = []
    for ordinal, (slot, filename) in enumerate(zip(slots, expected, strict=True)):
        arm = 'ST'[ordinal % 2]
        raw = (directory / filename).read_bytes()
        require(slot['arm'] == arm and integer(slot['slot']) and slot['slot'] == ordinal and
                sha(raw) == slot['sha256'],
                'changed slot')
        if failure is not None and ordinal == attempts - 1:
            require(isinstance(failure, str) and failure and slot['us'] is None and
                    journal['decision'] == 'error' and journal['detail'] == failure and
                    journal['completed_us'] == receipt['samples'] == times, 'bad partial record')
            return None
        elapsed = parse(raw, case['argv'][ordinal], case['solution_uid'],
                        case['stage_digests'][arm], bias_off_type=bias_off_type)
        require(integer(slot['code']) and slot['code'] == 0 and positive(slot['us']) and
                slot['us'] == elapsed,
                'unconfirmed time')
        times.append(elapsed)
    measured = observation(times)
    require(times == receipt['samples'] and journal['pairs_us'] ==
            [dict(S=base, T=edit) for base, edit in zip(times[::2], times[1::2], strict=True)],
            'sample mismatch')
    require(journal['bitwise_ok'] is None and journal['noise_floor_pct'] == 0 and
            all(journal[key] == measured[key] for key in ('s_median_us', 't_median_us', 'ln_ratio')),
            'inconsistent sign journal')
    baseline, edited = measured['s_median_us'], measured['t_median_us']
    sign = 'win' if edited < baseline else 'loss' if edited > baseline else 'unresolved'
    require(journal['decision'] == sign, 'wrong journal sign')
    return measured


def rehearse(directory):
    """Exercise the raw reader on exposed D37 data only. Never join D37 times to E3."""
    prereg = json.loads(blob('56fa9f74a38', 'graph/claude-steer-12/e1c-freeze.json'))
    roster = pinned((directory / 'bench.json').read_bytes(), prereg['roster_sha256'])
    run = directory / 'run'
    counts = Counter()
    for index, identifier in enumerate(roster['order']):
        journal = json.loads((run / 'records' / f'{index:03}.json').read_bytes())
        receipt = pinned((run / 'slots' / (identifier + '.json')).read_bytes(),
                         journal['receipt_sha256'])
        counts[raw_slots(run, roster['cases'][identifier], journal, receipt)['decision']] += 1
    require(counts == dict(win=113, loss=130, unresolved=29), 'D37 regression')
    print('D37 rehearsal only:', dict(counts))


def positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def interval(event):
    start, end = event['start_ns'], event['end_ns']
    require(integer(start) and integer(end) and 0 <= start <= end, 'invalid interval')
    return start, end


def lane_cost(status, guard):
    """F7: include idle probes and gaps, not the pre-lane stagger."""
    previous, terminal = interval(status)
    events = list(guard['attempts'])
    require(events or 'halt' in guard, 'missing first attempt')
    if 'before' in guard:
        events.append(guard['before']['meta'])
    if 'device' in guard:
        events.append(guard['device'])
    if 'halt' in guard:
        require(status['state'] == 'prebench_refusal' and not status['spans'] and
                'after' not in status and 'device' not in guard and
                guard['halt']['reason'] == status['reason'] and
                status['reason'] in ('pool on hold', 'low disk'), 'invalid safety stop')
        events.append(guard['halt'])
    first = interval(events[0])[0]
    events.extend(status['spans'])
    if 'after' in status:
        events.append(status['after']['meta'])
    for event in events:
        start, end = interval(event)
        require(previous <= start and end <= terminal, 'event outside worker or out of order')
        previous = end
    return terminal - first


def check_probes(lane, guard):
    attempts = guard['attempts']
    require(guard['lane'] == lane and len(attempts) <= 3, 'misplaced guard')
    ambiguity = ('unknown KFD ownership', 'incomplete KFD ownership')
    result = None
    for ordinal, attempt in enumerate(attempts):
        if ordinal:
            require(result in ambiguity and attempt['start_ns'] - attempts[ordinal - 1]['end_ns'] >= ordinal * 10**9,
                    'invalid retry')
        lines = attempt['stderr'].splitlines()
        available = attempt['stdout'].splitlines()
        require(integer(attempt['code']), 'invalid probe exit')
        if attempt['code'] == 1 and lines and lines[-1] in ambiguity and not available:
            result = lines[-1]
        elif attempt['code'] != 0:
            result = 'idle probe failed'
        elif len(available) != len(set(available)) or set(available) - set('01234567'):
            result = 'invalid idle readings'
        else:
            result = None if str(lane) in available else 'GPU not idle'
    if 'halt' in guard:
        halt = guard['halt']
        if halt['step'] == 'idle':
            require('before' not in guard and len(attempts) < 3 and
                    (not attempts or result in ambiguity and
                     halt['start_ns'] - attempts[-1]['end_ns'] >= len(attempts) * 10**9), 'wrong idle halt')
        else:
            require(attempts and result is None and halt['step'] in ('metadata', 'device') and
                    ('before' in guard) == (halt['step'] == 'device'), 'wrong safety stop')
        return halt['reason']
    require(attempts and (result not in ambiguity or len(attempts) == 3), 'missing idle attempt')
    if result:
        require('before' not in guard and 'device' not in guard, 'activity after refusal')
    return result


def device_check(lane, device, guard, status):
    pci, expected = device['pci'], device['provenance']
    require(guard['lane'] == pci['gpu'] == lane and 'halt' not in guard, 'wrong physical lane')
    probe = guard['device']
    if status['state'] == 'prebench_refusal':
        require(status['reason'] == 'HIP query failed' and probe['code'] == 1 and not probe['stdout'] and
                'libstdc++.so.6' in probe['stderr'] and 'GLIBCXX_3.4.32' in probe['stderr'] and
                'not found' in probe['stderr'] and 'e3-device' in probe['stderr'], 'inspect device refusal')
        observations = [guard['before']]
    else:
        arch, units, bus = probe['stdout'].strip().split('\t')
        require(probe['code'] == 0 and arch == device['arch'] == 'gfx942:sramecc+:xnack-' and
                units == '304' and bus.lower() == pci['bus'], 'wrong live target')
        observations = [guard['before'], status['after']]
    for observation in observations:
        meta = observation['meta']
        values = json.loads(meta['stdout'])
        require(meta['code'] == 0 and observation['bus'] == pci['bus'] and
                observation['ids'] == pci['ids'] == ['0x1002', expected['pci_device'], expected['pci_revision']] and
                observation['vbios'] == expected['vbios'] and observation['rocm'] == expected['rocm_version'] and
                values['power_cap_w'][lane] == expected['power_cap_w'] == 750 and
                values['skus'][lane] == expected['gpu_sku'] and values['clocks'], 'wrong pool metadata')


def lane_rows(run, pin, bench, frozen, worker, bounds):
    lane = worker['lane']
    folder = run / f'lane-{lane}'
    status = pinned((folder / 'status.json').read_bytes(), worker['status_sha256'])
    require(sha((run / f'lane-{lane}.log').read_bytes()) == worker['log_sha256'] and
            status['lane'] == lane and status['protocol_sha256'] == pin and
            status['code'] == worker['code'] and status['state'] in ('finished', 'stopped', 'prebench_refusal'),
            'invalid lane terminal')
    start, end = interval(status)
    require(bounds[0] <= worker['start_ns'] <= start <= end <= bounds[1], 'worker outside launch')
    guard = pinned((folder / 'guard.json').read_bytes(), status['guard_sha256'])
    cost = lane_cost(status, guard)
    spans = status['spans']
    assigned = bench['order'][lane::8]
    device = frozen['devices'][lane]
    refusal = check_probes(lane, guard)
    if status['state'] == 'prebench_refusal':
        if refusal is None:
            device_check(lane, device, guard, status)
            refusal = 'HIP query failed'
        require(not spans and 'after' not in status and refusal and status['reason'] == refusal,
                'inspect non-idle-check refusal or reason mismatch')
    else:
        require(refusal is None, 'work after failed probe')
        device_check(lane, device, guard, status)
    late_stop = bool(spans and spans[-1]['refusal'] == 'benchmark on hold')
    require(len(spans) <= len(assigned) and (len(spans) == len(assigned) and not late_stop) == (status['state'] == 'finished'),
            'lane length')
    limit = end - cost + 2700 * 10**9
    if status['state'] == 'stopped':
        last = spans[-1] if spans else guard['device']
        require(integer(status['held_ns']) and last['end_ns'] <= status['held_ns'] <= status['after']['meta']['start_ns']
                and (status['reason'] != '45-minute lane cutoff' or status['held_ns'] >= limit), 'invalid hold')
    manifest = dict(bench, provenance=device['provenance'], library_manifest_sha256=frozen['library_manifest_sha256'])
    manifest_hash = digest(manifest)
    context = digest([pin, status['guard_sha256']])
    observed, missing = {}, {}
    for ordinal, identifier in enumerate(assigned):
        case = bench['cases'][identifier]
        index = case['index']
        if ordinal < len(spans):
            span = spans[ordinal]
            require(index == span['index'] and span['start_ns'] < limit, 'late or reordered row')
            if geometry(run, case, span):
                row_context = digest([context, span['geometry_sha256']])
                result = bound_row(run, case, identifier, span, manifest, manifest_hash, row_context)
                if result is not None:
                    observed[index] = result
                else:
                    missing[index] = 'incomplete: ' + json.loads((run / 'records' / f'{index:03}.json').read_bytes())['detail']
                continue
            require(span['timing_start_ns'] is None and span['record_sha256'] is None, 'timed refusal')
            if span['refusal'] == 'benchmark on hold':
                require(ordinal == len(spans) - 1 and status['state'] == 'stopped' and
                        status['reason'] == span['refusal'], 'nonterminal hold')
            missing[index] = span['refusal']
        else:
            require(not (run / 'geometry' / f'{index:03}').exists(), 'orphan trace')
            missing[index] = status['reason']
        for name in (f'records/{index:03}.json', f'slots/{index:03}', f'slots/{identifier}.json', f'slots/{identifier}.lock'):
            require(not (run / name).exists(), 'timed evidence after refusal')
    require(worker['code'] == (4 if missing else 0), 'inconsistent worker exit')
    return cost, observed, missing


def check_protocol(directory, pin):
    panel = frozen_panel()
    frozen = pinned((directory / 'protocol.json').read_bytes(), pin)
    restored = dict(frozen, query_sha256=FIRST_QUERY, capture_sha256=FIRST_CAPTURE)
    require(digest(restored) == FIRST_PROTOCOL, 'F9 changed more than helper builds')
    bench = pinned((directory / 'bench.json').read_bytes(), frozen['bench_input_sha256'])
    installed = pinned((directory / 'installed.json').read_bytes(), INSTALLED)
    plans = pinned((directory / 'plans.json').read_bytes(), frozen['plans_sha256'])
    revision = '094ce0ee5a736859e0a5bf13235591874e2e4f9c'
    session = 'sessions/codex-p13-cli/'
    sources = {name: sha(blob(revision, session + name)) for name in
               ('e1c.py', 'e3_guard.py', 'e3_run.py', 'e3_replay.py', 'e3_protocol.py',
                'e3_plans.py', 'e3_bind.py', 'e3_geometry.py', 'e3_device.cpp')}
    for name in ('__init__.py', 'bench.py', 'checkpoint.py', 'contracts.py', 'verify.py'):
        sources[name] = sha(git('show', '32a5273a57d:projects/hipblaslt/utilities/optgraph/' + name))
    previous = json.loads(blob('56fa9f74a38', 'graph/claude-steer-12/e1c-freeze.json'))
    flight = pinned((directory / 'e1c-preflight.json').read_bytes(), previous['preflight_sha256'])
    original = pinned((directory / 'e1b-freeze.json').read_bytes(),
                      sha(blob('ba0e25cf448', 'graph/codex-sweep12p/e1b-freeze.json')))
    devices = [dict(arch='gfx942:sramecc+:xnack-', pci=pci, provenance=device)
               for pci, device in zip(original['pci'], flight['devices'], strict=True)]
    require(bench['sources'] == sources and bench['verifier_git'] == revision and
            bench['client_git'] == original['client'] and
            bench['binaries'] == original['binaries'] == frozen['library_manifest']['binaries'] and
            frozen['library_manifest']['mapped'] == flight['library_manifest']['mapped'] and
            frozen['devices'] == devices and len(devices) == 8, 'different runtime or devices')
    for name, field in [('e3-device', 'query'), ('capture.so', 'capture'), ('ptpool.sh', 'ptpool'),
                        ('e1_trace.cpp', 'trace_source'), ('inputs.json', 'inputs'),
                        ('e3-prereg-final.md', 'preregistration')]:
        require(sha((directory / name).read_bytes()) == frozen[field + '_sha256'], 'changed ' + name)
    require(frozen['trace_source_sha256'] == sha(blob('ba0e25cf448', 'tools/sweep12p/e1_trace.cpp')) and
            frozen['ptpool_sha256'] == sha(blob('32a5273a57d', 'orchestration/ptpool.sh')) and
            frozen['pool_clock_lag_s'] == 52 and frozen['prediction_epoch'] == 1797631342 and
            frozen['stagger_s'] == 2 and frozen['prebench_backoff_s'] == [0, 1, 2] and
            frozen['lane_limit_ns'] == 2700 * 10**9, 'guard mismatch')
    manifest = pinned((directory / 'forecasts/manifest.json').read_bytes(), MANIFEST)
    for shard in manifest['shards']:
        pinned((directory / 'forecasts' / shard['path']).read_bytes(), shard['sha256'])
    require(bench['label_source_sha256'] == sha((directory / 'sample.json').read_bytes()) == manifest['sample_sha256']
            and bench['predictions_sha256'] == MANIFEST and frozen['plans_sha256'] == manifest['plans_sha256']
            and frozen['claim'] == manifest['claim'], 'different freeze')
    require(frozen['installed_sha256'] == INSTALLED and frozen['prediction_manifest_sha256'] == MANIFEST and
            frozen['preregistration_sha256'] == sha(blob('b505aa932f0', 'orchestration/specs/e3-prereg-final.md')) and
            frozen['library_manifest_sha256'] == digest(frozen['library_manifest']) and
            frozen['library_manifest']['objects'] == {'e3/' + key: value for key, value in installed['releases'].items()} and
            bench['order'] == [row['edit_id'] for row in panel], 'different launch inputs')
    for row, binding, plan in zip(panel, installed['rows'], plans, strict=True):
        identifier = row['edit_id']
        edit, = [edit for edit in plan['edits'] if edit['id'] == identifier]
        expected = dict(binding, index=row['index'], lane=row['lane'], edit=edit, source=plan['source'],
                        key=row['key'], argv=commands(row['key'], binding['solution_index']))
        require(digest(plan) == row['plan_sha256'] and digest(bench['cases'][identifier]) == digest(expected),
                'command or plan mismatch')
    return panel, bench, frozen


def launch_records(run, pin, frozen, lanes):
    start, stop = [json.loads((run / name).read_bytes()) for name in ('start.json', 'stop.json')]
    launch = datetime.fromisoformat(start['time'])
    require(launch.tzinfo and frozen['pool_clock_lag_s'] == 52 and
            launch.timestamp() + 52 > frozen['prediction_epoch'] == 1797631342, 'freeze order')
    workers = stop['workers']
    require(start['protocol_sha256'] == stop['protocol_sha256'] == pin and start['relayed'] is True and
            stop['postflight_ok'] is True and [worker['lane'] for worker in workers] == list(lanes), 'launch')
    admission = start['admission']
    first, last = interval(admission['gpus'])
    begin, finish = interval(admission['kfd'])
    require(start['start_ns'] <= first <= last <= begin <= finish <= workers[0]['start_ns'] and
            admission['kfd']['code'] == admission['gpus']['code'] == 0 and
            sorted(admission['gpus']['stdout'].splitlines()) == list('01234567') and
            'No KFD PIDs currently running' in admission['kfd']['stdout'], 'admission')
    require(all(right['start_ns'] - left['start_ns'] >= 2 * 10**9 for left, right in zip(workers, workers[1:])),
            'missing stagger')
    bounds = start['start_ns'], stop['workers_end_ns']
    first, last = interval(stop['idle_after'])
    require(bounds[1] <= first <= last <= stop['end_ns'], 'postflight order')
    return start, stop, bounds


def read_run(directory, pin):
    panel, bench, frozen = check_protocol(directory, pin)
    run = directory / 'run'
    _, stop, bounds = launch_records(run, pin, frozen, range(8))
    costs, observations, missing = [], {}, {}
    for worker in stop['workers']:
        cost, verified, failures = lane_rows(run, pin, bench, frozen, worker, bounds)
        costs.append(cost)
        observations.update(verified)
        missing.update(failures)
    require(observations.keys() | missing.keys() == set(range(400)) and not observations.keys() & missing.keys(),
            'incomplete accounting')
    return panel, frozen, costs, observations, missing


def replay(directory, pin, *, descriptive=False):
    panel, frozen, costs, observations, missing = read_run(directory, pin)
    if descriptive:
        return posthoc(panel, observations)
    summary = summarize(panel, observations, costs)
    return dict(claim=frozen['claim'], protocol=pin, lane_ns=costs, missing=missing,
                decisions=dict(Counter(row['decision'] for row in observations.values())),
                observation_sha256=digest(sorted(observations.items())), **summary)


def spearman(pairs):
    """Pearson on doubled, centered midranks; rerank ties in each resample."""
    def ranks(values):
        counts = Counter(values)
        centered = {}
        prior = 0
        for value in sorted(counts):
            centered[value] = 2 * prior + counts[value] - len(values)
            prior += counts[value]
        return [centered[value] for value in values]

    predicted, actual = map(ranks, zip(*pairs))
    covariance = sum(left * right for left, right in zip(predicted, actual, strict=True))
    norm = sqrt(sum(rank**2 for rank in predicted) * sum(rank**2 for rank in actual))
    return covariance / norm if norm else None


def posthoc(panel, observations):
    """Steering 15:03:51: descriptive only, never a gate or second primary."""
    result = rank_summary(panel, observations)
    require(result['n'] == 195, 'different E3 eligible set')
    return dict(scope='post-hoc descriptive only', **result)


def eligible(panel, observations):
    for index in sorted(observations):
        score = panel[index]['formocast']
        if score['status'] == 'ok':
            require(positive(score['edit_us']) and positive(score['base_us']), 'invalid ok endpoints')
            yield index, log(score['edit_us'] / score['base_us']), observations[index]['ln_ratio']


def paired_errors(panel, observations):
    return {index: abs(actual - forecast) - abs(actual)
            for index, forecast, actual in eligible(panel, observations)}


def rank_summary(panel, observations):
    pairs = [(forecast, actual) for _, forecast, actual in eligible(panel, observations)]
    if not pairs:
        return dict(n=0, rho=None, interval=None, sign_matches=0, actual_zero=0, predicted_zero=0,
                    actual_median=None, predicted_median=None, undefined=None)
    draw = Random(130304).randrange
    samples = (spearman([pairs[draw(len(pairs))] for _ in pairs]) for _ in range(20_000))
    distribution = sorted(value for value in samples if value is not None)
    defined = len(distribution)
    limits = None
    if defined >= 19_800:
        limits = [distribution[(numerator * defined - 1) // 40] for numerator in (1, 39)]
    predicted, actual = zip(*pairs)
    return dict(n=len(pairs), undefined=20_000 - defined,
                actual_zero=actual.count(0), predicted_zero=predicted.count(0),
                sign_matches=sum(left * right > 0 for left, right in pairs),
                actual_positive=sum(value > 0 for value in actual),
                predicted_positive=sum(value > 0 for value in predicted),
                actual_median=median(actual), predicted_median=median(predicted),
                rho=spearman(pairs), interval=limits)


def observation(times):
    """Reconstruct the 1% decision from STST... log values, not a journal label."""
    require(len(times) == 10 and all(map(positive, times)), 'invalid five-pair observation')
    arms = times[::2], times[1::2]
    baseline, edited = map(median, arms)
    ratio = log(edited / baseline)

    def log_sd(arm):
        values = [Fraction.from_float(log(sample)) for sample in arm]
        variance = (sum(value * value for value in values) - sum(values)**2 / 5) / 4
        return sqrt(float(variance))

    dispersion = hypot(*map(log_sd, arms))
    change = 100 * (edited - baseline)
    decision = 'unresolved'
    if abs(ratio) > dispersion and abs(change) > baseline:
        decision = 'win' if change < 0 else 'loss'
    return dict(ln_ratio=ratio, decision=decision, dispersion_log=dispersion,
                s_median_us=baseline, t_median_us=edited)


def primary(differences):
    """Input in frozen index order. The order statistics in E3.md are one-based."""
    count = len(differences)
    if not count:
        return dict(n=0, median=None, interval=None, verdict=None)
    require(all(map(isfinite, differences)), 'nonfinite error')
    draw = Random(130304).randrange
    distribution = sorted(median([differences[draw(count)] for _ in range(count)])
                          for _ in range(20_000))
    low, high = distribution[499], distribution[19_499]
    return dict(n=count, median=median(differences), interval=[low, high],
                verdict=None if count < 100 else ('pass' if high < 0 else 'fail'))


def wilson(wins, count):
    if not count:
        return None
    critical = 1.959963984540054
    center = wins + critical**2 / 2
    width = critical * sqrt(wins * (count - wins) / count + critical**2 / 4)
    return [max(0., (center - width) / (count + critical**2)),
            min(1., (center + width) / (count + critical**2))]


def queues(rows):
    def structural(index):
        row = rows[index]
        return row['split'], row['key']['m'] * row['key']['n'], row['edit_id']

    def predicted(index):
        score = rows[index]['formocast']
        missing = score['status'] != 'ok'
        delta = 0 if missing else score['predicted_delta_pct']
        require(type(delta) in (int, float) and isfinite(delta), 'bad forecast')
        return missing, delta, structural(index)

    return {name: sorted(range(len(rows)), key=order)
            for name, order in [('structural', structural), ('formocast', predicted)]}


def summarize(rows, observations, lane_ns, *, campaign='E3'):
    """Observations maps verified indices to observation() outputs; never fill a missing row."""
    require([row['index'] for row in rows] == list(range(400)) and
            len({row['edit_id'] for row in rows}) == 400, 'invalid frozen order')
    lanes = {'E3': 8, 'E3R': 4, 'pooled': 12}[campaign]
    allowed = {index for index in range(400) if campaign != 'E3R' or index % 8 in (3, 4, 6, 7)}
    require(set(observations) <= allowed, 'unexpected observation')
    require(len(lane_ns) == lanes and all(integer(cost) and cost >= 0 for cost in lane_ns),
            'invalid lane costs')
    differences = list(paired_errors(rows, observations).values())
    wins = set()
    statuses = Counter()
    for index in sorted(observations):
        observed = observations[index]
        if observed['decision'] == 'win':
            wins.add(index)
        score = rows[index]['formocast']
        statuses[score['status']] += 1

    def capture(prefix):
        found = len(wins.intersection(prefix))
        return dict(wins=found, missing=len(set(prefix) - observations.keys()),
                    fraction=found / len(wins) if wins else None)

    verified = len(observations)
    seconds = sum(lane_ns) / 1e9
    result = dict(q1=primary(differences), verified_formocast=dict(statuses),
                  q2=dict(verified=verified, wins=len(wins), rate=len(wins) / verified if verified else None,
                          interval=wilson(len(wins), verified), seconds=seconds,
                          seconds_per_win=seconds / len(wins) if wins else None))
    if campaign == 'pooled':
        del result['q1']['verdict']
        return result
    limits = (20, 40) if campaign == 'E3R' else (40, 80)
    result['q3'] = {}
    for name, order in queues(rows).items():
        restricted = [index for index in order if index in allowed]
        result['q3'][name] = {limit: capture(restricted[:limit]) for limit in limits}
    return result


def self_test():
    require(spearman([(0, 1), (0, 1), (1, 0)]) == -1, 'tied ranks')
    require(observation([100., 99.] * 5)['decision'] == 'unresolved', 'strict floor')
    require(observation([100., 98.] * 4 + [100., 40.])['decision'] == 'unresolved', 'spread')
    require(observation([100., 102.] * 5)['decision'] == 'loss', 'slowdown')
    require(primary([])['interval'] is None and primary([-1.] * 99)['verdict'] is None, 'F2')
    require(primary([0.] * 100)['verdict'] == 'fail', 'strict endpoint')
    score = dict(status='ok', base_us=100., edit_us=90., predicted_delta_pct=-10.)
    rows = [dict(index=index, edit_id=f'{index:03}', split=2, key=dict(m=1, n=2),
                 formocast=score) for index in range(400)]
    rows[0]['formocast'] = dict(status='unsupported')
    observed = {index: observation([100., 90.] * 5) for index in range(102) if index != 1}
    result = summarize(rows, observed, [10**9] * 8)
    require(result['q1']['n'] == 100 and result['q1']['verdict'] == 'pass', 'eligible denominator')
    require(result['q2']['wins'] == 101 and result['q2']['seconds_per_win'] == 8 / 101, 'Q2')
    require(result['q3']['formocast'][40]['wins'] == 39 and queues(rows)['formocast'][-1] == 0,
            'missing position or abstention')
    require(summarize(rows, {}, [0] * 8)['q2']['rate'] is None, 'no verified rows')
    subset = {4: observed[4], 79: observed[79]}
    repl = summarize(rows, subset, [10**9] * 4, campaign='E3R')
    require(repl['q3']['structural'][20] == dict(wins=1, missing=19, fraction=0.5) and
            repl['q3']['structural'][40]['wins'] == 2, 'replication prefixes')
    pooled = summarize(rows, subset, [10**9] * 12, campaign='pooled')
    require('verdict' not in pooled['q1'] and 'q3' not in pooled and pooled['q2']['seconds'] == 12,
            'pooled scope')
    tied = rank_summary(rows, {4: observation([100., 100.] * 5)})
    require(tied['actual_zero'] == 1 and tied['sign_matches'] == 0 and tied['rho'] is None and
            tied['undefined'] == 20_000 and tied['interval'] is None, 'rank degeneracy')
    status = dict(start_ns=2, end_ns=10, spans=[])
    require(lane_cost(status, dict(attempts=[dict(start_ns=3, end_ns=7)])) == 7, 'refusal cost')
    stopped = dict(status, state='prebench_refusal', reason='pool on hold')
    halt = dict(start_ns=8, end_ns=9, reason=stopped['reason'])
    require(lane_cost(stopped, dict(attempts=[], halt=halt)) == 2, 'initial hold cost')
    require(lane_cost(stopped, dict(attempts=[dict(start_ns=3, end_ns=7)], halt=halt)) == 7,
            'hold between probes')
    ambiguous = dict(start_ns=3, end_ns=7, stdout='', stderr='unknown KFD ownership', code=1)
    busy = dict(start_ns=10**9 + 7, end_ns=10**9 + 9, stdout='1\n', stderr='', code=0)
    require(check_probes(0, dict(lane=0, attempts=[ambiguous, busy])) == 'GPU not idle', 'busy refusal')
    for attempts in ([ambiguous], [busy, busy], [ambiguous, dict(busy, start_ns=8)]):
        try:
            check_probes(0, dict(lane=0, attempts=attempts))
        except ValueError:
            continue
        raise ValueError('invalid probe prefix admitted')
    for start, end in [(0, 3), (3, 11), (5, 4), (True, 5), (3., 4)]:
        try:
            lane_cost(status, dict(attempts=[dict(start_ns=start, end_ns=end)]))
        except ValueError:
            continue
        raise ValueError('invalid event admitted')
    print('Synthetic Q1–Q3 and event boundaries passed; no campaign results.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--self-test', action='store_true')
    mode.add_argument('--frozen', action='store_true')
    mode.add_argument('--d37', type=Path)
    mode.add_argument('--installed', type=Path)
    mode.add_argument('--evidence', nargs=2, metavar=('DIR', 'PIN'))
    mode.add_argument('--protocol', nargs=2, metavar=('DIR', 'PIN'))
    mode.add_argument('--run', nargs=2, metavar=('DIR', 'PIN'))
    mode.add_argument('--posthoc', nargs=2, metavar=('DIR', 'PIN'))
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.frozen:
        panel = frozen_panel()
        print(len(panel), 'frozen removals:', dict(Counter(row['formocast']['status'] for row in panel)))
    elif args.installed:
        check_install(args.installed)
    elif args.evidence:
        print(check_evidence(Path(args.evidence[0]), args.evidence[1]), 'evidence files verified')
    elif args.protocol:
        panel, bench, frozen = check_protocol(Path(args.protocol[0]), args.protocol[1])
        print(frozen['claim'])
        print('Verified', len(panel), 'cases and', sum(len(case['argv']) for case in bench['cases'].values()),
              'commands; no live check')
    elif args.run:
        print(json.dumps(replay(Path(args.run[0]), args.run[1]), indent=2, allow_nan=False))
    elif args.posthoc:
        print(json.dumps(replay(Path(args.posthoc[0]), args.posthoc[1], descriptive=True), indent=2))
    else:
        rehearse(args.d37)
