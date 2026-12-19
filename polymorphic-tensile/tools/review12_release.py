#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_release.py FREEZE_REV SG|SG2|ST|LK|FB|P01|S01 (public projections, no labels)."""

from collections import Counter
import json
from math import ceil, isfinite
import sys

from review9_clock import blob, require, sha


def select(pin, parent):
    prefix = 'graph/eval12/lk-'
    screen, draw = [json.loads(blob(pin, prefix + name + '.json')) for name in ('s-only', 'draw')]
    require(screen['s_only'] and screen['gate_sha256'] == sha(blob(pin, prefix + 'gate.json'))
            and draw['s_only_sha256'] == sha(blob(pin, prefix + 's-only.json'))
            and draw['threshold_cycles'] == 262144 and len(screen['rows']) == len(parent['rows']) == 2000, 'LK inputs')
    cells = {'long': [], 'short': []}
    for row in parent['rows']:
        case = row['id']
        bill = screen['rows'][case]
        require(set(bill) == {'body', 'problem', 'uid', 'packets_sha256', 's_f0_cycles', 's_f0_us', 'long_ga3'}
                and all(bill[key] == row[key] for key in ('body', 'problem', 'uid'))
                and bill['s_f0_us'] == bill['s_f0_cycles'] / 2100 and bill['s_f0_us'] > 0
                and bill['long_ga3'] is (bill['s_f0_cycles'] >= 2**18), 'LK cut')
        cells['long' if bill['long_ga3'] else 'short'].append(row)
    quota = min(map(len, cells.values()))
    strata = {row['id']: key for key, rows in cells.items() for row in rows[:quota]}
    chosen = [dict(row, stratum=strata[row['id']]) for row in parent['rows'] if row['id'] in strata]
    ranks = [sorted((sha(f"pw11-LK-replicate:{row['uid']}".encode()), row['id']) for row in rows[:quota])
             for rows in cells.values()]
    repeats = sorted(case for cell in ranks for _, case in cell[:max(2, ceil(quota / 10))])
    require(quota and draw['strata'] == strata and draw['cases'] == [row['id'] for row in chosen]
            and draw['replicate'] == repeats and draw['excluded_parents'] == 2000 - 2 * quota, 'LK selection')
    print('LK parent counts', {key: len(rows) for key, rows in cells.items()}, 'quota', quota)
    return dict(parent, rows=chosen, replicate=repeats), screen['rows']


def fabric(row, price, before, after):
    require((row['wire'], row['ga'], row['natural'], row['parts']) == ('x3f', 2, 1, 2), 'FB eligibility')
    count = row['cell']['M'] * row['cell']['N']
    requests = 2 * ((count + 15) // 16 + (count * 32773 + 1048575) // 1048576)
    charge = price['fabric']
    floor = 3520 + requests * 0.04942466275868452
    paid = charge['split_epilogue'] + charge['incremental_store'] + charge['active_post'] - charge['direct_epilogue']
    gap = max(0., floor - paid)
    require(count == charge['elements'] and requests == charge['requests'] and floor == charge['floor']
            and paid == charge['paid'] and gap == charge['gap'] and before['F2+GA3+fabric'] == before['F2+GA3']
            and after['F2+GA3+fabric'] == after['F2+GA3'] + gap, 'fabric charge')
    if price['native_fallback']:
        require(charge['active_post'] == charge['native_post'] and charge['incremental_store'] == 0, 'fallback')
    return gap > 0


def audit(pin, panel):
    sweep = panel.startswith('P') and panel[1:].isdigit()
    slurm = panel.startswith('S') and panel[1:].isdigit()
    require(sweep or slurm or panel in ('SG', 'SG2', 'ST', 'LK', 'FB'), 'unsupported contract')
    directory = 'graph/codex-sweep12p' if sweep or panel == 'SG2' else 'graph/codex-sweep12s' if slurm else 'graph/eval12'
    prefix = directory + '/' + panel.lower() + '-'
    name = prefix + ('prices.json' if slurm else 'release.json')
    raw = blob(pin, name)
    release = json.loads(raw)
    if sweep:
        require(release['witnesses']['builder']['revision'].startswith('671aebfb541')
                and release['primary']['seed'] == 12100 + int(panel[1:]), 'unregistered sweep model')
    registry = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    require(registry['polymorphic-tensile/' + name]['sha256'] == sha(raw), 'ptq registry')
    parts = {key: blob(pin, prefix + key + '.json') for key in ('gate', 'jobs', 'plan', 'prices')}
    frame, jobs, prices, gate = (json.loads(parts[key]) for key in ('plan', 'jobs', 'prices', 'gate'))
    if slurm:
        builder = prices['builder']
        require(prices['revision'].startswith('671aebfb541') and prices['panel'] == frame['cohort'] == panel and
                builder['edit'] == 'polymorphic-tensile/graph/edits/codex-model12-p1.json' and
                sha(blob(prices['revision'], 'graph/edits/codex-model12-p1.json')) == builder['sha256'], 'builder')
        require(frame['primary']['seed'] == 12200 + int(panel[1:]) and frame['replicate'] == jobs['replicate'] and
                prices['plan_sha256'] == jobs['plan_sha256'] == sha(parts['plan']), 'Slurm plan')
    else:
        for path, digest in release['inputs'].items():
            require(path.startswith(prefix) and sha(blob(pin, path)) == digest, 'input: ' + path)
        for key, data in parts.items():
            require(release['inputs'][prefix + key + '.json'] == sha(data), 'missing pin')
    parents = {row['id'] for row in frame['rows']}
    if panel == 'LK':
        frame, bills = select(pin, frame)
    if not slurm:
        for key in ('contract', 'primary', 'replicate'):
            require(frame[key] == release[key], key)
    require(prices['gate_sha256'] == sha(parts['gate']) and not prices.get('s_only', not slurm), 'gate')
    require(frame['kernels_sha256'] == sha(blob(pin, prefix + 'kernels.json')) and
            frame['screen_sha256'] == sha(blob(pin, prefix + 'screen.json')), 'kernel or screen')
    packets = sha(blob(pin, prefix + 'packets.tsv'))
    manifests = (frame, jobs) if slurm else (frame, prices, release, jobs)
    require(all(item['packets_sha256'] == packets for item in manifests), 'packets')
    expected = {row['id'] for row in frame['rows']}
    require(len(expected) == len(frame['rows']) and expected == prices['rows'].keys() == release['rows'].keys()
            and parents == jobs['jobs'].keys() == gate['rows'].keys(), 'roster')
    totals = Counter()
    if panel in ('S07', 'S08', 'S09'):
        call = prices['calls']['D28b']
        witness, builder = call['witness'], call['builder']
        revision = witness['revision']
        require(revision == frame['history']['optional_fabric'] and revision.startswith('7b48310691b') and
                frame['history']['D28b'].startswith('44482ee7eec') and frame['extensions'] == ['x3f'] and
                builder['edit'] == 'polymorphic-tensile/graph/edits/codex-fabric12-fabric.json', 'D28b policy')
        edit = blob(revision, builder['edit'].removeprefix('polymorphic-tensile/'))
        require(sha(edit) == builder['sha256'] and json.loads(edit)['evidence'] == builder['evidence'] and
                all(sha(blob(revision, name)) == digest for name, digest in builder['code'].items()), 'D28b archive')
    d19_cycles = {}
    if panel == 'SG2':
        builder = release['witnesses']['builder']['revision']
        require(builder.startswith('9a5a755d7c1') and prices['control'].startswith('671aebfb541') and
                sha(blob(builder, 'graph/edits/codex-sign12-sign.json')) == prices['policy_sha256'] and
                prices['reference'].keys() == expected and len(expected) == 1000 and
                len(frame['replicate']) == 100 and frame['primary']['seed'] == 12006, 'G2 contract')
    for row in frame['rows']:
        case = row['id']
        price = prices['rows'][case]
        require(all(row[key] == price[key] for key in ('uid', 'body', 'problem', 'natural', 'parts', 'ga'))
                and price['packets_sha256'] == jobs['jobs'][case]['packets_sha256'], 'launch')
        before, after = (price['cycles'][arm] for arm in 'ST')
        require(before.keys() == after.keys() and all(value > 0 and isfinite(value) for item in (before, after)
                                                      for value in item.values()), 'invalid endpoint')
        deltas = {key: 100 * (after[key] / source - 1) for key, source in before.items()}
        deltas['zero'] = 0
        require(price['delta_pct'] == deltas, 'endpoint arithmetic')
        if panel == 'SG2':
            reference = prices['reference'][case]
            source, target = (reference['cycles'][arm] for arm in 'ST')
            require(set(deltas) == {'P1', 'P1+S', 'zero'} and after['P1'] == after['P1+S'] and
                    (not price['abstain'] or before['P1'] == before['P1+S']) and
                    (row['wire'], row['ga'], row['parts']) == ('x1', 3, 1) and row['natural'] in (2, 4, 8) and
                    all(isfinite(value) and value > 0 for value in (source, target)) and
                    reference['delta'] == 100 * (target / source - 1) and
                    release['rows'][case] == dict(deltas, F0=reference['delta']), 'G2 projection')
            totals[price['abstain'], deltas['P1'] < 0, deltas['P1+S'] < 0] += 1
            continue
        if row['ga'] == 3:
            method = 'Fp8' if {row['cell']['dtype'], row['cell']['dtypeB']} <= {'fp8', 'bf8'} else 'Fp'
        elif panel == 'FB' or ((sweep or slurm) and (row['wire'], row['natural'], row['parts'], row['release']) ==
                               ('x3f', 1, 2, 'Single')):
            method = 'F2+GA3'
        else:
            method = 'F0'
        require(price['default'] == method and price['predicted_delta'] == deltas[method], 'adoption')
        if slurm:
            if panel in ('S07', 'S08', 'S09'):
                require(method == 'F2+GA3' and row['cell']['dtype'] == row['cell']['dtypeB'] == row['out'] == 'f32',
                        'D28b eligibility')
                totals['binding', fabric(row, price, before, after)] += 1
                continue
            if panel == 'S05':
                require(row['wire'] in ('x3f', 'x3s') and row['release'].startswith('X3Eq') and
                        (row['ga'], row['natural'], row['parts'], method) == (2, 1, 2, 'F0') and
                        frame['history']['C20'].startswith('a84d2f33630'), 'Slurm C20 route')
                continue
            require(row['wire'] == 'x1' and row['ga'] in (2, 3) and row['scale_ab'] == 'Scalar' and
                    {row['cell']['dtype'], row['cell']['dtypeB']} <= {'fp8', 'bf8'}, 'unreviewed Slurm class')
            if (row['ga'], row['natural'], row['parts']) == (3, 1, 2):
                require(price['long_ga3'] is (before['F0'] >= 262144) and {'F2+GA3', 'Fp8'} <= deltas.keys(),
                        'D19 arms')
                d19_cycles[case] = before['F0']
            continue
        projection = {key: deltas[key] for key in ('F0', 'F2+GA3', 'zero')}
        if sweep:
            allowed = {'x1'}
            if panel == 'P05':
                allowed.update(('x4e', 'x4p'))
            if int(panel[1:]) >= 7:
                allowed.update(('x4e', 'x2i', 'x2v', 'x3f'))
            if panel == 'P15':
                allowed = {'x3s'}
                require((row['ga'], row['natural'], row['parts'], method) == (2, 1, 2, 'F0') and
                        row['logic_file'].startswith('gfx942/Equality/') and
                        frame['history']['C20'].startswith('a84d2f33630'), 'wrong C20 route')
            if panel == 'P16':
                allowed = {'b1'}
                require((row['ga'], row['natural'], row['parts'], method) == (2, 1, 2, 'F0') and
                        frame['history']['B1'].startswith('9d039a876eb') and frame['contract']['singleton'] is True
                        and frame['replicate'] == [case] and frame['primary']['draws'] == 0, 'wrong B3 route')
            require(row['wire'] in allowed and row['ga'] in (2, 3), 'unknown P1 binding')
            projection = dict(P1=deltas[method], F0=deltas['F0'], zero=0)
            if int(panel[1:]) >= 3 and (row['wire'], row['ga'], row['natural'], row['parts']) == ('x1', 3, 1, 2):
                require(price['long_ga3'] is (before['F0'] >= 262144), 'changed D19 eligibility')
                d19_cycles[case] = before['F0']
                projection.update({key: deltas[key] for key in ('F2+GA3', 'Fp8')})
        if panel == 'FB':
            totals['binding', fabric(row, price, before, after)] += 1
            projection['F2+GA3+fabric'] = deltas['F2+GA3+fabric']
        if panel == 'LK':
            require(before['F0'] == bills[case]['s_f0_cycles'] and row['ga'] == 3, 'S changed')
            projection['Fp8'] = deltas['Fp8']
        if panel == 'SG':
            projection['P1'] = deltas[method]
            if row['natural'] == 1:
                projection['clip'] = max(0, projection['P1'])
        require(projection == release['rows'][case], 'released price')
        totals[row['stratum'], method, deltas[method] < 0] += 1
    if sweep or slurm:
        if sweep:
            require(d19_cycles == release.get('D19_s_f0_cycles', {}), 'D19 release membership or cycles')
        report = 'not computed' if sweep and int(panel[1:]) < 3 else (
            f'{sum(cycles >= 262144 for cycles in d19_cycles.values())} of {len(d19_cycles)}')
        print(panel, sha(raw), len(expected), 'repeats', len(frame['replicate']), 'D19', report)
        if slurm and totals:
            print('D28b', dict(totals))
    else:
        print(panel, sha(raw), len(expected), 'repeats', len(frame['replicate']), 'gain calls by bucket', dict(totals))


if __name__ == '__main__':
    audit(*sys.argv[1:])
