#!/usr/bin/env python3
"""Usage: tools/codex_review_demand6.py [--measure COMMIT]. Replay A6 registration through timing on CPU."""

import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
from math import ceil
import re
from statistics import median
from struct import pack, unpack

import numpy as np

from codex_review_panels6 import DEMAND, blob, encode, git, parse, require, sha
from codex_review_score6 import paired, score, slots
from codex_review_split6 import commit_time, stamp
from graph_origami.fresh import numeric


GATE = '0d1662e244a33389404d518216569feb521d7947'
FREEZE = '0c1bce8daa95ed6c7b1dc104a16479699c6951c6'
APPROVED = '9ceb4d149623dfa6dbadf05515bdb44d078d9269'
DIRECTORY = 'graph/origami/demand/'


def clock(value):
    require(re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d,\d{9}\+00:00', value), 'bad bracket timestamp')
    return datetime.fromisoformat(value.replace(',', '.')).timestamp()


def check_receipt(entry, case, panel, ordinal, previous, revision, freeze=None, signature='-'):
    receipt = entry['receipt']
    pins = receipt['pins']
    approval = pins['approval']
    step, stage = ('freeze', 'measure') if freeze else ('panel', 'gate')
    line, issued = approval['line'], approval['issued']
    require(line == f'APPROVED {step} {revision}' and approval['line_sha256'] == sha(line.encode())
            and approval['issued_sha256'] == sha(issued.encode())
            and approval['pair_sha256'] == sha((line + '\n' + issued + '\n').encode()), 'wrong permit')
    require(re.fullmatch(r'issued \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:Z|\+00:00)', issued), 'bad UTC')
    issuance = datetime.fromisoformat(issued[7:].replace('Z', '+00:00')).timestamp()
    before, after = entry['clock_before'], entry['clock_after']
    checked = stamp(approval['checked'])
    require(issuance <= checked and previous < checked <= clock(before['workstation_before'])
            < clock(before['workstation_after']) < clock(after['workstation_before'])
            < clock(after['workstation_after']), 'workstation ordering')
    require(all(abs(clock(half['workstation_before']) - clock(half['remote'])) < 300
                for half in (before, after)), 'remote clock bounds')
    require(issuance < clock(before['remote']) <= stamp(receipt['started']) < stamp(receipt['ended'])
            <= clock(after['remote']), 'remote ordering')
    require(all(pins[name] == case[name] for name in ('uid', 'index', 'id', 'text', 'symbol'))
            and pins['registration'] == revision and encode(pins['attempt']) == encode(0)
            and encode(pins['ordinal']) == encode(ordinal) and pins['panel_sha256'] == sha(encode(panel))
            and pins['identity'] == signature and pins['stage'] == stage and pins['forecast_sha256'] == freeze
            and pins['path'] == 'OFF-heuristic-then-same-algo-packet'
            and pins['release_sha256'] == sha(encode(panel['device'])) and pins['sources'] == panel['sources']
            and pins['binary_sha256'] == panel['device']['binary_sha256']
            and pins['command_sha256'] == sha(encode(case['launch'])), 'not the registered arm')
    require(receipt['outcome'] == 'complete' and encode(receipt['rc']) == encode(0)
            and receipt['stderr_sha256'] == sha(b'') and receipt['stdout_sha256'] == sha(entry['stdout'].encode()),
            'unusable attempt')
    for stage in ('before', 'after'):
        clocks = receipt[stage]
        require(set(clocks) == {'sclk', 'mclk'} and all(re.fullmatch(r'\([0-9]+Mhz\)', value)
                                                       for value in clocks.values()), 'missing device clock sample')
    return clock(after['workstation_after'])


def exact_hash(rows, cols, depth):
    element = pack('<e', depth / 1024)
    require(unpack('<e', element)[0] == depth / 1024, 'not exact')
    result = sha256()
    full, tail = divmod(rows * cols, 1 << 18)
    chunk = element * (1 << 18)
    for unused in range(full):
        result.update(chunk)
    result.update(element * tail)
    return result.hexdigest()


def validation(case, kernel, raw):
    cell = case['cell']
    rows, cols, depth = cell['M'], cell['N'], cell['K']
    size = kernel['recipe']['size']
    height, width, _ = size['macroTile']
    groups = ((rows + height - 1) // height) * ((cols + width - 1) // width)
    group = size['workGroupMappingXCCGroup']
    mapping = ((304 if group == -1 else group) << 22) | size['workGroupMappingXCC'] << 16 | size['workGroupMapping']
    low = 1 + 32768 * size['globalSplitUCoalesced'] + 16384 * size['globalSplitUWorkGroupMappingRoundRobin']
    high = size['staggerU'] << 16 | size['staggerStrideShift'] << 24 | size['staggerUMapping'] << 29
    threads = kernel['threads']
    lines = iter(raw.splitlines())
    require(raw.endswith('\n') and re.fullmatch(r'DEVICE gfx942 304 7\d{7} 7\d{7} [1-9]\d*', next(lines)), 'device')
    require(next(lines) == f"PICK {case['index']} {numeric(case['uid'])} {case['symbol']}", 'wrong incumbent')
    outputs, identity = {}, ''
    reference = exact_hash(rows, cols, depth)
    for pattern in ('exact', 'rows', 'cols', 'general'):
        for arm in (0, 1):
            if pattern == 'exact':
                length = kernel['abi']['packed']
                words = [1, low if arm else low | high, mapping, groups, rows, cols, 1, depth, 0, 0, 0, 0,
                         depth, rows * depth, depth, cols * depth, 0x3a800000, 0, 0, 0, 0, 0,
                         rows, rows * cols, rows, rows * cols, 0, 0, 0, 0, 4]
                normalized = pack('<31I', *words).ljust(length, b'\0').hex()
                require(next(lines) == f'BIND {arm} {length} {groups * threads} 1 1 {threads} 1 1 0 0 {normalized}',
                        'packet disagreement')
                identity += normalized
            label, role, mode, differences, nonzero, digest = next(lines).split()
            extent = dict(rows=rows, cols=cols).get(pattern, 1)
            require((label, role, mode) == ('GATE', pattern, str(arm)) and re.fullmatch('[a-f0-9]{64}', digest)
                    and 0 <= int(differences) <= rows * cols - rows * cols // extent and 0 < int(nonzero) <= rows * cols
                    and (not arm or differences == '0') and (int(differences) or int(nonzero) % extent == 0),
                    'validation failure')
            if pattern == 'exact':
                require(digest == reference and int(nonzero) == rows * cols, 'wrong exact product')
            identity += digest
            outputs[pattern, arm] = int(differences), digest
    signature = sha(identity.encode())
    require(next(lines) == 'IDENTITY ' + signature and list(lines) == ['END'], 'wrong validation or extra data')
    return outputs, signature


def gates():
    git('merge-base', '--is-ancestor', DEMAND, GATE)
    git('merge-base', '--is-ancestor', GATE, 'origin/pt/codex-demand')
    panel = parse(blob(DEMAND, DIRECTORY + 'panel.json'))
    document = parse(blob(GATE, DIRECTORY + 'gate.json'))
    require(document['registration'] == DEMAND and len(document['attempts']) == len(panel['rows']) == 111,
            'partial support')
    previous, publication = commit_time(DEMAND), commit_time(GATE) + 1
    counts, captures = Counter(), {}
    digest = sha(encode(panel))
    for ordinal, (entry, row) in enumerate(zip(document['attempts'], panel['rows'], strict=True)):
        pins = entry['receipt']['pins']
        require(pins['panel_sha256'] == digest and pins['approval']['issued'] == 'issued 2026-12-17T07:07:26Z',
                'changed registration or issuance')
        previous = check_receipt(entry, row, panel, ordinal, previous, DEMAND)
        kernel = panel['kernels'][row['uid']]
        outputs, signature = validation(row, kernel, entry['stdout'])
        captures[row['id']] = dict(identity=signature, raw=entry['stdout'])
        active = row['starts'] > 1
        driver = kernel['recipe']['size']['staggerUMapping']
        counts['active' if active else 'inactive'] += 1
        if active:
            counts['axis_' + str(driver)] += 1
        for axis, name in enumerate(('rows', 'cols')):
            if outputs[name, 0][0]:
                require(active and driver == axis, 'unexpected OFF axis')
                counts['off_failed_' + name] += 1
        if outputs['general', 0][1] != outputs['general', 1][1]:
            counts['changed_active' if active else 'changed_inactive'] += 1
    require(previous < publication and len(captures) == 111, 'late or repeated gate')
    return dict(counts), captures


def freeze(captures):
    git('merge-base', '--is-ancestor', GATE, 'f7c416488e3')
    git('merge-base', '--is-ancestor', 'f7c416488e3', FREEZE)
    git('merge-base', '--is-ancestor', FREEZE, 'origin/pt/codex-demand')
    raw = blob(FREEZE, DIRECTORY + 'forecast.json')
    git('merge-base', '--is-ancestor', FREEZE, APPROVED)
    require(raw == blob(APPROVED, DIRECTORY + 'forecast.json'), 'amended price')
    prior = blob('f7c416488e3', DIRECTORY + 'attribution.json')
    prices, table = parse(raw), parse(prior)
    panel = parse(blob(DEMAND, DIRECTORY + 'panel.json'))
    require(table['forecast_sha256'] == sha(raw) and blob(FREEZE, DIRECTORY + 'attribution.json') == prior
            and prices['gate'] == GATE and prices['gate_sha256'] == sha(blob(GATE, DIRECTORY + 'gate.json'))
            and prices['panel'] == DEMAND and prices['panel_sha256'] == sha(encode(panel))
            and prices['constants_sha256'] == '0ffc8e2c33f8bf4d7d59daa6e4abfa1d9b192625bd4b295b609ec29315557afa'
            and prices['model'] == panel['native'], 'unbound forecasts')
    counts, work = Counter(), {'active': [], 'inactive': []}
    for case, price, row in zip(panel['rows'], prices['rows'], table['rows'], strict=True):
        capture = captures[case['id']]
        require(all(case[key] == price[key] == row[key] for key in ('id', 'uid', 'problem', 'stratum'))
                and all(case[key] == price[key] for key in ('symbol', 'index', 'text', 'l2_label'))
                and price['identity'] == capture['identity'] and price['refusal'] == row['refusal'], 'price join')
        cell = case['cell']
        work['active' if case['starts'] > 1 else 'inactive'].append(2 * cell['M'] * cell['N'] * cell['K'])
        packets = [bytes.fromhex(line.split()[-1]) for line in capture['raw'].splitlines() if line.startswith('BIND ')]
        for arm, packet in zip(('off', 'on'), packets, strict=True):
            endpoint = price[arm]
            _, control, mapping, grid = unpack('<4I', packet[:16])
            expected = dict(GSU=control & 4095, GSUC=(control >> 15) & 1, GSUWGMRR=(control >> 14) & 1,
                            SU=(control >> 16) & 255, shift=(control >> 24) & 31, mapping=control >> 29,
                            WGM=mapping & 65535, xcc=(mapping >> 16) & 63, group=mapping >> 22, grid=grid)
            require(endpoint['packet'] == expected and endpoint['packet_sha256'] == sha(packet)
                    and endpoint['refusal'] == row['refusal'], 'forecast packet differs from release gate')
        if price['refusal']:
            require(price['index'] in (297, 265) and row['refusal'] == 'stock_rejected'
                    and 'delta_pct' not in price, 'unpriced case')
            counts['refused'] += 1
            continue
        counts[case['stratum']] += 1
        off, on = price['off'], price['on']
        require(set(off['cycles']) == {'stock', 'ext', 'demand', 'reuse', 'traffic'}
                and off['cycles'] == on['cycles'] and off['cycles']['demand'] == off['cycles']['ext']
                and price['delta_pct'] == price['delta_cycles'] == dict.fromkeys([*off['cycles'], 'zero'], 0)
                and not any(row['contribution_pp'].values()) and not row['ext_specific'], 'not a zero contrast')
        counts['different_absolute_cost'] += off['cycles']['stock'] != off['cycles']['ext']
        for key in ('concentration', 'l2_miss_bytes', 'dram_read_bytes'):
            counts[key] += off['observables'][key] != on['observables'][key]
    return dict(digest=sha(raw), counts=dict(counts),
                median_flops={name: median(values) for name, values in work.items()})


def timed(row, capture, stdout):
    lines = stdout.splitlines()
    gate = capture['raw'].splitlines()
    require(stdout.endswith('\n') and '\r' not in stdout and lines[:-41] == gate[:-1] and gate[-1] == 'END',
            'validation, device or identity mismatch')
    cell = row['cell']
    hot = max(4, min(128, ceil(2**36 / (2 * cell['M'] * cell['N'] * cell['K']))))
    require(row['launch'][9] == hot, 'repeat rule')
    blocks, host = slots(lines[-41:], hot=hot)
    return dict(**paired(blocks, 10), host_max=max(host))


def measure(pin, captures):
    git('merge-base', '--is-ancestor', APPROVED, pin)
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-demand')
    panel = parse(blob(DEMAND, DIRECTORY + 'panel.json'))
    raw = blob(APPROVED, DIRECTORY + 'forecast.json')
    prices = parse(raw)['rows']
    received = parse(blob(pin, DIRECTORY + 'measure.json'))
    require(received['registration'] == APPROVED and len(received['attempts']) == 109, 'timing denominator')
    cases = [(case, price) for case, price in zip(panel['rows'], prices, strict=True) if price['refusal'] is None]
    previous, results = commit_time(APPROVED), []
    for ordinal, ((case, price), entry) in enumerate(zip(cases, received['attempts'], strict=True)):
        capture = captures[case['id']]
        require(entry['receipt']['pins']['approval']['issued'] == 'issued 2026-12-17T07:26:57Z', 'unapproved time')
        previous = check_receipt(entry, case, panel, ordinal, previous, APPROVED, sha(raw), capture['identity'])
        mapping = panel['kernels'][case['uid']]['recipe']['size']['staggerUMapping']
        axis = 'inactive' if case['stratum'] == 'inactive' else 'MN'[mapping]
        results.append(dict(arch='gfx942', prices=price['delta_pct'], axis=axis,
                            **{key: case[key] for key in ('id', 'index', 'uid', 'problem', 'stratum', 'l2_label')},
                            **timed(case, capture, entry['stdout'])))
    require(previous < commit_time(pin) + 1, 'publication earlier than timing')
    return results


def strata(rows):
    for name in ('pooled', 'active', 'inactive', 'low', 'high', 'active_M', 'active_N', 'l2_size', 'larger'):
        def selected(row):
            if name == 'pooled':
                return True
            if name in ('l2_size', 'larger'):
                return row['l2_label'] == (name == 'l2_size')
            if name.startswith('active'):
                return row['stratum'] != 'inactive' and (name == 'active' or row['axis'] == name[-1])
            return row['stratum'] == name
        yield name, list(filter(selected, rows))


def summarize(rows):
    result, draws = {}, {}
    rng = np.random.default_rng(94205)
    for name, subset in strata(rows):
        observed = np.array([row['observed'] for row in subset])
        floors = np.array([row['floor'] for row in subset])
        logs = np.log1p(observed / 100)
        metrics = score(subset, 'stock', 'uid', seed=94205, repeats=20000, panel_order=True)
        require(metrics['ci'] == [0., 0.] and metrics['rank'] is None and metrics['gap'] == 0,
                'unexpected model preference')
        result[name] = dict(count=len(subset), median_pct=float(np.median(observed)), median_abs_log=metrics['loss'],
                            loss_ci=metrics['loss_ci'], floor_quartiles=np.quantile(floors, [.25, .5, .75]).tolist(),
                            log_quartiles=np.quantile(logs, [.25, .5, .75]).tolist(),
                            slower=[int(sum(observed > level * floors)) for level in (1, 2)],
                            faster=[int(sum(observed < -level * floors)) for level in (1, 2)])
        if name in ('active', 'inactive'):
            draws[name] = np.median(rng.choice(abs(logs), size=(20000, len(logs))), axis=1)
    gap = result['active']['median_abs_log'] - result['inactive']['median_abs_log']
    bounds = np.quantile(draws['active'] - draws['inactive'], [.025, .975]).tolist()
    hits = sum(row['stratum'] == 'inactive' and abs(row['observed']) <= row['floor'] for row in rows)
    return dict(groups=result, missed_signal=dict(gap=gap, ci=bounds), specificity=hits, specific=hits >= 15)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--measure')
    args = parser.parse_args()
    checks, evidence = gates()
    audit = dict(gates=checks, freeze=freeze(evidence))
    if args.measure:
        audit['measured'] = summarize(measure(args.measure, evidence))
    print(encode(audit).decode(), end='')
