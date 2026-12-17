#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/origami_ext/counter_score.py [--capture ARCHIVES] [--write]"""

import argparse
from contextlib import redirect_stdout
import hashlib
import io
import json
import math
from pathlib import Path
from statistics import mean, stdev
import subprocess

import acquire
from acquire import PASSES, read, require, sha, stamp
import identity

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'graph/origami'
EDIT = ROOT / 'graph/edits/codex-origami-ext-counters.json'
LAYOUT = OUT / 'counter-layout.json'
LAYOUT_EDIT = ROOT / 'graph/edits/codex-origami-ext-layout.json'
REGISTERED = {EDIT: (acquire.FREEZE, 14), LAYOUT_EDIT: ('f99265e0f245cfa77976de8013ec884e469b1dad', 3)}
COLLECTOR = 'e55fea68500'
PUBLISHED = {'gfx942': 'f9bd4a716a65236262d14398f8682c2f0180f1b73b516346066c202780666a85',
             'gfx950': 'a63b59e1acb6395262255d90b2a85fca9dd0aedc9ac1fffde298e943c014d279'}
RAW = {'gfx942': ('raw942-2', 'fc544ba7d54ae7595353f9ac53bdd0e68d3b6f10a15a799adb8d52c3bb2225c0'),
       'gfx950': ('raw950-5', '34f95be139b130a3bc4874963e103ef495fc6bea38b0f6c5b506e4007909de82')}
CUS = {'gfx942': 304, 'gfx950': 256}
CARDS = {'gfx942': '0x74a9', 'gfx950': '0x75a3'}


def encode(record):
    return (json.dumps(record, indent=2, sort_keys=True, allow_nan=False) + '\n').encode('ascii')


def registered(path):
    revision, count = REGISTERED[path]
    raw = subprocess.check_output(['git', 'show', f'{revision}:{path.relative_to(ROOT.parent)}'], cwd=ROOT.parent)
    record = json.loads(raw)
    require(encode(record) == raw and record['measured_delta'] is None and
            len(record['predicted_delta']['comparisons']) == count, 'invalid registration')
    return record


def equipment(raw, arch, first):
    clocks = {}
    for boundary in (['before'] if first else ['before', 'after']):
        data = read(raw / f'measured.{boundary}-card')
        card = data['card0'] if arch == 'gfx942' else next(iter(data.values()))
        require(card['Card Model'] == CARDS[arch] and card['GPU use (%)'] == '0' and
                card['GPU Memory Allocated (VRAM%)'] == '0', 'card or idle status')
        clocks[boundary] = {name: card[name + ' clock speed:'] for name in ('sclk', 'mclk')}
    return dict(model=CARDS[arch], runtime=(raw / 'measured.runtime').read_text().strip(),
                driver=read(raw / 'measured.driver')['system']['Driver version'], idle=clocks)


def csv_witness(raw, arch, dispatches):
    agent_file, = raw.rglob('*agent_info.csv')
    csv_file, = raw.rglob('*counter_collection.csv')
    agents, bad = acquire.xcc.read_csv_strict(agent_file, ('Logical_Node_Id', 'Name', 'Cu_Count', 'Device_Id'))
    require(not bad, bad)
    agent, = [row for row in agents if row['Logical_Node_Id'] == str(dispatches[0]['agent'])]
    require(agent['Name'] == arch and agent['Cu_Count'] == str(CUS[arch]) and
            agent['Device_Id'] == str(int(CARDS[arch], 16)), 'wrong processor')
    names = ('Correlation_Id', 'Kernel_Id', 'Process_Id', 'Thread_Id', 'Start_Timestamp', 'End_Timestamp')
    data, bad = acquire.xcc.read_csv_strict(csv_file, names)
    require(not bad, bad)
    last = 0
    for event in dispatches:
        rows = [row for row in data if row['Dispatch_Id'] == str(event['dispatch'])]
        for name in names:
            value, = {row[name] for row in rows}
            require(value.isascii() and value.isdecimal() and int(value) > 0, 'bad ID or timestamp')
        start, end = int(rows[0]['Start_Timestamp']), int(rows[0]['End_Timestamp'])
        require(last <= start < end, 'invalid dispatch interval')
        last = end
        event.update(correlation=int(rows[0]['Correlation_Id']), kernel_id=int(rows[0]['Kernel_Id']),
                     duration_ns=end - start)
    return sha(agent_file)


def capture(base, arch):
    old = base / identity.FIRST[arch][1]
    new = base / RAW[arch][0]
    for raw, revision in ((old, identity.FIRST[arch][0]), (new, COLLECTOR)):
        require(all(sha(raw / name) == value for name, value in identity.sources(revision).items()), 'raw sources')
    with redirect_stdout(io.StringIO()):
        receipt = acquire.acquire(arch, new / 'measured', None, old / 'measured', archive=True)
    if arch == 'gfx950':
        require(receipt == read(new / 'measured/receipt.json'), 'initial reduction changed')
    else:
        try:
            with redirect_stdout(io.StringIO()):
                acquire.acquire(arch, new / 'measured', None, old / 'measured')
        except ValueError as error:
            require(str(error) == 'internalArgs1: expected [8..11] internalArgs1: 08 00 01 4c (1275133960)',
                    'unexpected primary refusal')
        else:
            raise ValueError('XCC mismatch not detected')
    receipt['prefix']['equipment'] = equipment(old, arch, True)
    receipt['equipment'] = equipment(new, arch, False)
    receipt['layout_sha256'] = acquire.LAYOUT_SHA
    for index, slot in enumerate(receipt['slots']):
        prior = index <= len(receipt['slots']) // 5
        slot['segment'] = 'prefix' if prior else 'continuation'
        if slot['mode'] != 'verify':
            tag = f"{slot['arm'].replace(':', '-')}-{slot['mode']}-{slot['repeat']}"
            folder = (old if prior else new) / 'measured' / tag
            slot['agent_sha256'] = csv_witness(folder, arch, slot['dispatches'])
    return receipt


def positive(value):
    return type(value) is int and value > 0


def digest(value):
    return isinstance(value, str) and len(value) == 64 and set(value) <= set('0123456789abcdef')


def verify(receipt, plan, pins):
    arch = receipt['arch']
    device = acquire.manifests()[2][arch]
    require(receipt['raw_sha256'] == RAW[arch][1] and receipt['layout_sha256'] == acquire.LAYOUT_SHA and
            sha(LAYOUT) == acquire.LAYOUT_SHA and receipt['identity_sha256'] == acquire.IDENTITY_SHA,
            'unbound acquisition or diagnostic')
    changes = read(LAYOUT)['changes']
    for segment, sources in ((receipt['prefix'], device['prefix_sources']), (receipt, identity.sources(COLLECTOR))):
        require(segment['arch'] == arch and segment['plan_commit'] == acquire.FREEZE and
                segment['plan_sha256'] == acquire.PLAN_SHA and segment['images'] == pins['images'][arch], 'pins')
        require(segment['collector_sha256'] == sources['acquire.py'] and segment['fe2'] == sources['fe2_run.py']
                and segment['fe3'] == sources['fe3_xcc.py'], 'wrong collector')
        require(segment['definitions_sha256'] == hashlib.sha256(acquire.definitions(arch).encode()).hexdigest(),
                'counter configuration changed')
        require(segment['equipment']['model'] == CARDS[arch] and not segment['names'] and
                digest(segment['available_sha256']), 'processor or counter availability')
        if arch == 'gfx950':
            require(type(segment['explicit_uso']) is int and segment['explicit_uso'] == 0, 'USO override')
        else:
            require(segment.get('explicit_uso') is None, 'unexpected USO override')
    require(receipt['objects'] == device['objects'] and receipt['wrapper_sha256'] == sources['collect.sh']
            and receipt['lock_sha256'] == sources['gpu-lock.sh'], 'images or wrapper')
    frame = {key: [] for key in plan['dispatches'] if key.startswith(arch + ':')}
    calls = list(acquire.trials(arch))
    previous = stamp(receipt['prefix']['start'])
    require(len(receipt['slots']) == len(calls), 'incomplete slot set')
    for position, (trial, slot) in enumerate(zip(calls, receipt['slots'], strict=True)):
        if position == len(frame) + 1:
            require(previous < stamp(receipt['start']), 'segment chronology')
            previous = stamp(receipt['start'])
        require(slot['segment'] == ('prefix' if position <= len(frame) else 'continuation'), 'segment')
        repeat, mode, key = trial
        require(type(slot['repeat']) is int and (slot['repeat'], slot['mode'], slot['arm']) == trial,
                'out-of-order slot')
        forecast = plan['dispatches'][key]
        record = pins['records'][key.rsplit(':', 1)[0]]
        pin = record['pins'][forecast['pin']]
        require(type(slot['index']) is int and (slot['uid'], slot['index']) == (pin['uid'], int(pin['index'])),
                'wrong pin')
        require(previous <= stamp(slot['start']) < stamp(slot['end']), 'chronology')
        previous = stamp(slot['end'])
        require(type(slot['rc']) is int and slot['rc'] == 0 and slot['plan_sha256'] == acquire.PLAN_SHA
                and digest(slot['stdout']) and digest(slot['stderr']), 'failed or stale call')
        if mode == 'verify':
            problem, bad = acquire.bench.problem_from_args(record['args'].split())
            require(not bad and type(slot['norm']) is float and math.isfinite(slot['norm'])
                    and 0 <= slot['norm'] < acquire.bench.norm_limit(problem), 'invalid norm')
            continue
        expected = device['cases'][key]
        header = changes.get(key, expected)['header']
        require(slot['header'] == header and slot['words'] == header[1:3] and
                all(type(word) is int for word in slot['header'] + slot['words']), 'bad packet')
        require(digest(slot['csv_sha256']) and digest(slot['agent_sha256']), 'missing CSV evidence')
        fields = ('skTiles', 'skSplit', 'tiles', 'final', 'effective', 'isDynamic', 'reduction',
                  'totalItems', 'dpOnly', 'numQueues')
        launch = {field: pin[field] for field in fields if pin[field]} if pin['final'] else None
        require(slot['launch'] == launch, 'SK summary')
        require(len(slot['dispatches']) == 1 + int(bool(forecast['helper'])), 'incomplete role set')
        last = 0
        for index, dispatch in enumerate(slot['dispatches']):
            role = 'post' if index else 'main'
            shape = forecast['helper'] if index else forecast
            require(dispatch['role'] == role and dispatch['dispatch'] > last and
                    all(positive(dispatch[name]) for name in ('agent', 'queue', 'dispatch', 'correlation',
                        'kernel_id', 'duration_ns', 'grid', 'wg')), 'dispatch identity')
            last = dispatch['dispatch']
            require(dispatch['grid'] == shape['grid'] and dispatch['wg'] == shape['wg'], 'grid/WG')
            require(dispatch['symbol_sha256'] == expected[role]['symbol_sha256'] and
                    all(dispatch[field] == slot['dispatches'][0][field] for field in ('agent', 'queue')),
                    'symbol, agent or queue changed')
            counts = dispatch['counts']
            require(set(counts) == set(PASSES[mode]) and all(type(value) is int and value >= 0
                                                          for value in counts.values()), 'bad counter set')
            require(sum(counts[f'PT_W_X{domain}'] for domain in range(8)) == shape['grid'] * shape['wg'] // 64
                    and counts['PT_BUSY'] > 0, 'wave exposure')
        frame[key].append(slot)
    require(previous < stamp(receipt['end']), 'end chronology')
    return frame


def fabric_bytes(counts):
    total, large, small = (counts[name] for name in
                           ('TCC_EA0_RDREQ_sum', 'TCC_BUBBLE_sum', 'TCC_EA0_RDREQ_32B_sum'))
    require(total >= large + small, 'impossible request mix')
    return 128 * large + 64 * (total - large - small) + 32 * small


def reduce_arm(slots, cus, forecast):
    def events(name, dispatch=0):
        return [slot['dispatches'][dispatch]['counts'] for slot in slots if slot['mode'] == name]

    main = [slot['dispatches'][0]['counts'] for slot in slots]
    primary = events('core')
    hits = sum(counts['TCC_HIT_sum'] for counts in primary)
    misses = sum(counts['TCC_MISS_sum'] for counts in primary)
    require(hits + misses > 0, 'empty TCC exposure')
    busy = [sum(event['counts']['PT_BUSY'] for event in slot['dispatches']) for slot in slots]
    exposure = cus * sum(counts['PT_BUSY'] for counts in primary)
    waves = 4 * sum(counts['PT_QCYC'] for counts in primary) / exposure
    busy_cu_fraction = 4 * sum(counts['PT_CUCYC'] for counts in primary) / exposure
    mfma_xcd = [[counts[f'PT_C_X{index}'] for index in range(8)] for counts in main]
    instructions = [sum(group) for group in mfma_xcd]
    atomics = [counts['TCC_ATOMIC_sum'] for counts in primary]
    fabric = [fabric_bytes(counts) for counts in events('fabric')]
    helper = [fabric_bytes(counts) for counts in events('fabric', 1)] if forecast['helper'] else None
    helper_inst = [sum(event['counts'][f'PT_C_X{index}'] for index in range(8)) for slot in slots
                   for event in slot['dispatches'][1:]]
    prediction = forecast['predicted']
    delta = dict(l2_pp=100 * (hits / (hits + misses) - prediction['l2_hit']),
                 fabric_pct=100 * (mean(fabric) / prediction['fabric_read_bytes'] - 1),
                 busy_pct=100 * (mean(busy) / prediction['busy_cycles_sum'] - 1))
    agrees = dict(mfma=all(value == prediction['mfma'] for value in instructions) and not any(helper_inst),
                  atomics=all(value == prediction['atomics'] for value in atomics),
                  within_assumed_ceiling=waves <= prediction['mean_wave_ceiling'],
                  l2=abs(delta['l2_pp']) <= 10, fabric=abs(delta['fabric_pct']) <= 20,
                  busy=abs(delta['busy_pct']) <= 20, mall=None, hbm=None, partial_bytes=None,
                  stolen_items=None, geometry_and_waves=True)
    observed = dict(mfma=instructions, atomics=atomics, mean_waves_per_cu=waves,
                    busy_cu_fraction=busy_cu_fraction, l2_hit=hits / (hits + misses), hits=hits, misses=misses,
                    helper_mfma=helper_inst or None, fabric_samples=fabric,
                    mc_destined_requests=[counts['TCC_EA0_RDREQ_DRAM_sum'] for counts in events('fabric')],
                    fabric_bytes=mean(fabric), fabric_sd=stdev(fabric), helper_fabric_bytes=helper,
                    busy_cycles_sum=mean(busy), busy_sd=stdev(busy), busy_samples=busy,
                    mall_hit=None, hbm_bytes=None, partial_bytes=None)
    return dict(observed=observed, error=delta, agreement=agrees,
                pre_partial_su=forecast['effective_su'],
                traversal_su=0 if forecast['pin'] != 'inc' and prediction['partial_writes'] else forecast['effective_su'])


def reduce_device(arch, base=None):
    plan, pins, _ = acquire.manifests()
    path = OUT / f'counter-{arch}.json'
    require(sha(path) == PUBLISHED[arch], 'changed publication')
    receipt = read(path)
    require(receipt['arch'] == arch, 'wrong architecture')
    if base:
        require(capture(base, arch) == receipt, 'archive replay differs')
    frame = verify(receipt, plan, pins)
    originals = plan['dispatches']
    corrected = read(LAYOUT)['changes']
    forecasts = {key: corrected[key]['projection'] if key in corrected else originals[key] for key in frame}
    rows = {key: dict(reduce_arm(slots, CUS[arch], forecasts[key]),
                      original_packet_match=key not in corrected) for key, slots in frame.items()}
    contrasts = {}
    for target, comparison in registered(EDIT)['predicted_delta']['comparisons'].items():
        if target not in rows:
            continue
        source = comparison['before']
        left, right = (rows[key]['observed'] for key in (source, target))
        ratios = [100 * (after / before - 1) for before, after in
                  zip(left['busy_samples'], right['busy_samples'], strict=True)]
        observed = dict(busy_pct=100 * (right['busy_cycles_sum'] / left['busy_cycles_sum'] - 1),
                        l2_pp=100 * (right['l2_hit'] - left['l2_hit']),
                        fabric_pct=100 * (right['fabric_bytes'] / left['fabric_bytes'] - 1))
        first, last = (forecasts[key]['predicted'] for key in (source, target))
        predicted = dict(busy_pct=100 * (last['busy_cycles_sum'] / first['busy_cycles_sum'] - 1),
                         l2_pp=100 * (last['l2_hit'] - first['l2_hit']),
                         fabric_pct=100 * (last['fabric_read_bytes'] / first['fabric_read_bytes'] - 1))
        contrasts[target] = dict(before=source, observed=observed, predicted=predicted, paired_busy_sd_pp=stdev(ratios),
                                 same_sign={name: observed[name] * predicted[name] > 0 for name in observed},
                                 original_packet_match=target not in corrected and source not in corrected)
    refused = sorted(set(corrected) & frame.keys())
    return dict(arch=arch, receipt_sha256=sha(path), rows=rows, contrasts=contrasts, mismatched=refused,
                primary=not refused, interpretation='post-acquisition diagnostic; entire primary frame refused'
                if refused else 'preregistered counter diagnostic, not an unprofiled speedup')


def publish(path, measured, evidence, write):
    record = registered(path)
    if write:
        require(path.read_bytes() == encode(record), 'registration changed or already published')
    record['measured_delta'] = measured
    record['evidence'].extend(evidence)
    if write:
        path.write_bytes(encode(record))
    else:
        require(path.read_bytes() == encode(record), 'registered graph or published reduction changed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    require(not args.write or args.capture, 'first publication needs raw evidence')
    results = {arch: reduce_device(arch, args.capture) for arch in CUS}
    require(results['gfx950']['primary'] and len(results['gfx942']['mismatched']) == 5, 'frame status')
    refused = results['gfx942']
    contrasts = {key for result in results.values() for key in result['contrasts']}
    require(contrasts == registered(EDIT)['predicted_delta']['comparisons'].keys() and
            {key for key, row in refused['contrasts'].items() if not row['original_packet_match']} ==
            registered(LAYOUT_EDIT)['predicted_delta']['comparisons'].keys(), 'incomplete comparison set')
    primary = {'gfx950': results['gfx950'], 'gfx942': {name: refused[name] for name in
               ('arch', 'receipt_sha256', 'mismatched', 'primary', 'interpretation')}}
    sources = ['tools/origami_ext/counter_score.py:verify,reduce_arm,reduce_device',
               'graph/origami/counter-gfx942.json:slots']
    publish(EDIT, primary, sources + ['graph/origami/counter-gfx950.json:slots'], args.write)
    publish(LAYOUT_EDIT, refused, sources, args.write)
    for arch, result in results.items():
        print(arch, 'primary' if result['primary'] else 'diagnostic ONLY', len(result['rows']), 'endpoints')
        for key, row in result['rows'].items():
            print(key, *(f'{value:+.1f}' for value in row['error'].values()),
                  ','.join(name for name, agree in row['agreement'].items() if agree is False))
