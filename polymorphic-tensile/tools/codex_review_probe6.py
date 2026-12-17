#!/usr/bin/env python3
"""Usage: tools/codex_review_probe6.py ACQUISITION CONSTANTS. CPU replay of the registered MI300X probe."""

import argparse
import csv
import io
from itertools import product
from math import hypot, isclose
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from codex_review_history6 import ROOT, blob, encode, git, parse, require, sha


ORIGINAL = '59a2510d33042dc1050509354b05b1d2b773279f'
REGISTER = 'a493078a3d0904b51a1d0ef449d35902101f4957'
DATA = '2030b852aea2bab60dd0e09eff6248a2b718f4d9'
PLAN = 'ab0ee44143b5f1fc4db0b46a4bd50286298fa49da1db515da691cd8576ed4368'
FOLDER = 'graph/origami/demand/'
PITCHES = (4096, 8192, 16384)
SIZES = (19, 152, 1216)


def direction(series, threshold):
    require(series.shape == (9,) and np.isfinite(series).all() and 0 <= threshold < np.inf, 'invalid contrast')
    if abs(np.median(series)) <= threshold:
        return 0
    return int(np.count_nonzero(series > 0) >= 8) - int(np.count_nonzero(series < 0) >= 8)


def point(blocks, size, burst, intensity):
    """Reduce the two mirrors only after grouping by block, intensity and arm."""
    arms = [[block['slots'][burst, intensity, arm] for arm in range(5)] for block in blocks]
    samples = np.array([[[item['us'] for item in pair] for pair in block] for block in arms])
    require(samples.shape == (9, 5, 2) and np.isfinite(samples).all() and samples.min() > 0, 'probe support')
    spread, aligned, padded, control, hot = samples.mean(axis=2).T
    mirror = np.ptp(samples, axis=2) / 2
    pad = control - padded
    gap = aligned - spread - pad
    pad_floor = max(pad.std(ddof=1), np.median(padded) / 100, np.median(mirror[:, 2:4].max(axis=1)))
    floor = max(gap.std(ddof=1), np.median(spread) / 100, abs(np.median(pad)), np.median(mirror[:, :4].max(axis=1)))
    veto = direction(pad, pad_floor)
    clocks = np.array([sum(item['mhz'] for item in block[4]) / 2 for block in arms])
    hardware = [item for block in arms for pair in block for item in pair]
    return dict(relative=gap / spread, gap=gap, floor=floor, pad=veto,
                sign=0 if veto else direction(gap, floor), spread=spread, aligned=aligned, hot=hot,
                lower=min(item['lo'] for item in hardware), upper=max(item['hi'] for item in hardware),
                physical=2 * (size << 20) * intensity / (77824 * clocks), clocks=clocks)


def evaluate(blocks, size):
    low, high = (point(blocks, size, burst, 0) for burst in (1, 4))
    loaded = point(blocks, size, 4, 384)
    differences = high['relative'] - low['relative']
    threshold = max(differences.std(ddof=1),
                    hypot(*(item['floor'] / np.median(item['spread']) for item in (low, high))))
    separated = low['upper'] <= 2 * high['lower']
    physical = loaded['physical']
    extra = loaded['hot'] - high['hot']
    issue = np.array([block['issue_mhz'] for block in blocks])
    dominated = ((np.abs(extra / physical - 1) <= .25) & (np.abs(issue / loaded['clocks'] - 1) <= .25)
                 & (np.maximum(high['aligned'], high['spread']) < np.minimum(extra, physical))
                 & (extra <= np.minimum(loaded['spread'], loaded['aligned'])))
    ratio = None
    if loaded['sign'] == high['sign'] == 1 and dominated.sum() >= 8:
        value = np.median(loaded['gap']) / np.median(high['gap'])
        if 0 < value <= 1:
            ratio = float(value)
    return dict(low=low['sign'], high=high['sign'], pressure=direction(differences, threshold) if separated else 0,
                separation=separated, clean=not (low['pad'] or high['pad']), xcd_max=high['upper'],
                first=np.median(low['relative']), last=np.median(high['relative']), ratio=ratio,
                dominant=int(dominated.sum()))


def qualify(cells, name):
    signs = [cell[name] for cell in cells]
    return signs.count(1) >= 2 and -1 not in signs


def endpoints(cells):
    if not (all(cell['clean'] and cell['separation'] for cell in cells)
            and qualify(cells, 'high') and qualify(cells, 'pressure')):
        return None
    spread = (32 * np.sum(np.bincount(np.arange(304) % 32) ** 2) / 304**2 - 1) / 31
    low = qualify(cells, 'low')
    first = float(np.median([cell['first'] for cell in cells]) / (1 - spread)) if low else 0.0
    last = float(np.median([cell['last'] for cell in cells]) / (1 - spread))
    return dict(b1=first, b4=last, low_admitted=low) if last >= first >= 0 else None


def replay(blocks):
    require(set(blocks) == {(size, pitch) for size in SIZES for pitch in PITCHES}, 'window support')
    levels = {size: [evaluate(blocks[size, pitch], size) for pitch in PITCHES] for size in SIZES}
    small = levels[19]
    probe = [point(blocks[19, pitch], 19, 4, 0) for pitch in PITCHES]
    diagnostic = qualify(small, 'high') and all(not item['pad'] and item['upper'] < 64 for item in probe)
    mall, hbm = endpoints(levels[152]), endpoints(levels[1216])
    ratios = [cell['ratio'] for size in SIZES[1:] for cell in levels[size]]
    exposure = float(np.median(ratios)) if mall and hbm and None not in ratios else None
    return levels, dict(mall=mall, hbm=hbm, exposure=exposure), diagnostic


def compare(expected, actual):
    if isinstance(expected, dict):
        require(isinstance(actual, dict) and expected.keys() == actual.keys(), 'constant names')
        for name, value in expected.items():
            compare(value, actual[name])
    elif isinstance(expected, float):
        require(isinstance(actual, float) and isclose(expected, actual, rel_tol=1e-12, abs_tol=1e-15), 'constant drift')
    else:
        require(expected is actual, 'admission drift')


def compatibility():
    git('merge-base', '--is-ancestor', ORIGINAL, REGISTER)
    old = parse(blob(ORIGINAL, FOLDER + 'probe-plan.json'))
    new = parse(blob(REGISTER, FOLDER + 'probe-plan.json'))
    refusal = parse(blob(REGISTER, FOLDER + 'refused.json'))
    receipt = refusal['receipt']
    require(receipt['pins']['registration'] == ORIGINAL and receipt['pins']['index'] == 0
            and receipt['pins']['plan_sha256'] == sha(encode(old)) and receipt['rc'] == 1
            and receipt['outcome'] == 'failed' and receipt['stdout_sha256'] == sha(b'')
            and refusal['classification'] == 'loader_refusal_before_main', 'original attempt')
    first, second = refusal['original'], refusal['replacement']
    require(first['requires_c23'] and not second['requires_c23'] and first['sections'] == second['sections']
            and first['isa'] == second['isa'] == old['isa'] and first['image'] == old['image']
            and first['reader'] == old['reader'] and sha(encode(new)) == PLAN
            and encode(new) == encode(old | dict(image=second['image'], reader=second['reader'])),
            'unregistered change beyond loader fix')


def descriptors(raw, counters, symbols, decoder):
    """Check the full acquired descriptor stream before strict name translation."""
    fill, copy = '__amd_rocclr_fillBufferAligned', '__amd_rocclr_copyBuffer'
    expected = [item for role in [symbols[0]] * 2 + [symbols[1]] * 30 for item in (fill, role, copy)]
    expected.extend([symbols[1]] * 90)
    geometry = {fill: (19456, 256), copy: (512, 512)}
    rows = csv.DictReader(io.StringIO(raw.decode('ascii')), strict=True)
    fields = 'Correlation_Id Dispatch_Id Agent_Id Queue_Id Process_Id Thread_Id Grid_Size Kernel_Id Kernel_Name '
    fields += 'Workgroup_Size LDS_Block_Size Scratch_Size VGPR_Count Accum_VGPR_Count SGPR_Count '
    fields += 'Counter_Name Counter_Value Start_Timestamp End_Timestamp'
    require(rows.fieldnames == fields.split(), 'descriptor columns')
    text = {'Agent_Id', 'Kernel_Name', 'Counter_Name', 'Counter_Value'}
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=rows.fieldnames)
    writer.writeheader()
    bindings, times, identities = {}, {}, set()
    for row in rows:
        require(None not in row and all(row.values()) and all(value.isdecimal() for name, value in row.items()
                                                              if name not in text), 'non-numeric metadata')
        number = int(row['Dispatch_Id'])
        require(1 <= number <= len(expected), 'extra dispatch')
        name = expected[number - 1]
        require(row['Kernel_Name'] == name + '.kd' and bindings.setdefault(name, row['Kernel_Id']) == row['Kernel_Id']
                and (int(row['Grid_Size']), int(row['Workgroup_Size'])) == geometry.get(name, (77824, 256)),
                'descriptor mismatch')
        interval = (int(row['Start_Timestamp']), int(row['End_Timestamp']))
        require(0 < interval[0] < interval[1] and times.setdefault(number, interval) == interval, 'dispatch times')
        identities.add(tuple(row[key] for key in ('Agent_Id', 'Process_Id', 'Thread_Id', 'Queue_Id')))
        writer.writerow(row | dict(Kernel_Name=name))
    require(len(times) == len(expected) and len(identities) == 1 and len(set(bindings.values())) == 4
            and all(times[index][1] <= times[index+1][0] for index in range(1, len(times))), 'dispatch order')
    return decoder(output.getvalue().encode('ascii'), counters)


def service_check(profiles, reported):
    results = reported['service_diagnostics']
    require(len(profiles) == len(results) == 9, 'profile support')
    quarantined, increases, stalls = [], 0, []
    for (size, pitch), (first, second) in profiles.items():
        rows = results[f'{size}:{pitch}']
        require(len(rows) == 30, 'counter cells')
        coordinates = product((1, 4), (0, 32, 384), range(5))
        for (burst, math, arm), work, service in zip(coordinates, first, second, strict=True):
            key = f'{burst}:{math}:{arm}'
            row = rows[key]
            require(encode(row['counts']) == encode(work) and encode(row['service_counts']) == encode(service),
                    'wrong counter observation')
            if (work['SQ_WAVES_sum'], service['SQ_WAVES_sum']) != (1216, 1216):
                require(row['quarantined'] == ['waves'] and set(row) == {'counts', 'service_counts', 'waves_match',
                                                                         'quarantined'}, 'bad waves not quarantined')
                quarantined.append(f'{size}:{pitch}:{key}')
                continue
            cycles = service['TCC_CYCLE_sum']
            require(not row['quarantined'] and cycles > 0 and 0 <= row['stalled'] <= 1, 'invalid service')
            compare(service['TCC_EA0_RDREQ_LEVEL_sum'] / cycles, row['inflight'])
            compare(service['TCC_EA0_RDREQ_DRAM_CREDIT_STALL_sum'] / cycles, row['stalled'])
        if size != 19:
            for arm in (0, 1):
                increases += rows[f'4:0:{arm}']['inflight'] > rows[f'1:0:{arm}']['inflight']
                stalls.append(rows[f'4:0:{arm}']['stalled'])
    return dict(quarantined=sorted(quarantined), inflight_increases=increases, nonzero_stalls=sum(map(bool, stalls)))


def verify(data, constants):
    compatibility()
    data, constants = (git('rev-parse', '--verify', revision + '^{commit}') for revision in (data, constants))
    for earlier, later in ((REGISTER, data), (data, constants), (constants, 'origin/pt/codex-demand')):
        git('merge-base', '--is-ancestor', earlier, later)
    require(data == DATA and data != constants, 'expected separate receipt and constant commits')
    plan = blob(REGISTER, FOLDER + 'probe-plan.json')
    raw = blob(data, FOLDER + 'reader.json')
    document = parse(raw)
    require(sha(plan) == PLAN and raw == blob(constants, FOLDER + 'reader.json'), 'plan or acquisition drift')
    ledger = parse(blob(data, FOLDER + 'windows.json'))
    require(ledger['reader_sha256'] == sha(raw) and ledger['registration'] == REGISTER
            and ledger['refused_sha256'] == sha(blob(REGISTER, FOLDER + 'refused.json')), 'window binding')
    for number, (window, item) in enumerate(zip(ledger['windows'], document, strict=True)):
        receipt = item['receipt']
        require(window['ordinal'] == number and window['source'] == parse(plan)['source']
                and window['receipt_sha256'] == sha(encode(receipt)) and window['attempts_before'] == []
                and window['environment'] == 'MI300X bare node' and window['plan_sha256'] == PLAN
                and all(receipt[key] == window[key] for key in ('started', 'ended')), 'window metadata')
    with TemporaryDirectory() as directory:
        for filename in ('guard.py', 'probe.py'):
            code = blob(REGISTER, 'tools/demand/' + filename)
            require(sha(code) == parse(plan)['source'][filename], 'unregistered parser')
            (Path(directory) / filename).write_bytes(code)
        sys.path.insert(0, directory)
        try:
            import probe
            probe.ROOT = ROOT
            decoder = probe.profile
            try:
                probe.profile = lambda raw, counters: descriptors(raw, counters, probe.SYMBOLS, decoder)
                _, blocks, profiles = probe.verified(document, REGISTER, parse(plan))
            finally:
                probe.profile = decoder
            require(probe.guard.stamp(document[-1]['receipt']['ended']) < probe.revision_time(data) + 1,
                    'acquisition after publication')
        finally:
            sys.path.pop(0)
    reported = parse(blob(constants, FOLDER + 'constants.json'))
    require(reported['registration'] == REGISTER and reported['acquisition'] == data
            and reported['receipt_sha256'] == sha(raw), 'wrong evidence')
    levels, admitted, diagnostic = replay(blocks)
    compare(admitted, reported['admitted'])
    require(diagnostic is reported['l2_candidate'], 'L2 decision')
    for size, cells in levels.items():
        for pitch, cell in zip(PITCHES, cells, strict=True):
            record = reported['cells'][f'{size}:{pitch}']
            require((cell['low'], cell['high'], cell['pressure'], cell['dominant']) ==
                    tuple(record[name]['direction'] for name in ('1:0', '4:0', 'pressure'))
                    + (record['4:384']['dominant_blocks'],), 'support or sign drift')
    return dict(windows=len(document), dual_pmc_windows=len(profiles), admitted=admitted, l2_candidate=diagnostic,
                service=service_check(profiles, reported),
                started=document[0]['receipt']['started'], ended=document[-1]['receipt']['ended'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('acquisition')
    parser.add_argument('constants')
    args = parser.parse_args()
    print(encode(verify(args.acquisition, args.constants)).decode(), end='')
