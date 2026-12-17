#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m busyrate9.gemm [--write]. Offline GEMM counter and packet checks."""

import argparse
from collections import Counter, defaultdict
from statistics import median
import struct

from busyrate9 import meter
from busyrate9.calibration import ARMS, ORDER, off_packet, panel
from busyrate9.predict import compact
from busyrate9.score import EDGE, EDITS, NODES, PATH
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique
from split8.protocol import packet, uid_number
from split8.trace import dispatch, product
from splitcost.trace import Transcript


PIN = '692dff0bcbbe04d1d2386cc9259d4893efd83f63'
OUT = meter.OUT / 'dispatches.json'
EDIT = EDITS / 'codex-busyrate9-dispatch.json'
FIELDS = ('corrected_cycles', 'raw_ghz', 'gui', 'busy_event', 'ghz', 'duty', 'scope', 'duration_ns', 'event_ns')
PAIRS = dict(stagger=('off', 'uso1'), split=('uso1', 'uso1_edit'))


def gates(stream, frame, row):
    stream.take(meter.DEVICE)
    for role in range(3):
        pick = ('PICK', 'OFF') if role == 2 else ('OFF', 'PICK')
        for tag in (*pick, 'BIND'):
            stream.take(f"{tag} {role} {row['index']} {uid_number(row['uid'])} {row['symbol']}")
        stream.take(f"SPACE {role} {row['padded'] if role == 1 else 0}")
    cell = row['cell']
    rows, cols = cell['M'], cell['N']
    reference = product(rows, cols, cell['K'], cell['dtype'])
    at_risk = None
    for pattern, extent in (('exact', 1), ('rows', rows), ('cols', cols)):
        for role in range(3):
            if pattern == 'exact':
                if role == 2:
                    symbol, groups, width, _ = packet(frame, row, 0, 0)
                    raw = off_packet(frame, row)
                    words = struct.unpack(f'<{len(raw) // 4}I', raw)
                    stream.take(f'KERNEL 2 0 {symbol} {len(raw)} {groups} {width}')
                    stream.take(f'PACK 2 0 {sha(raw)} ' + ' '.join(map(str, words)))
                else:
                    for post in range(role + 1):
                        dispatch(stream, frame, row, role, post)
            values = []
            for trial in range(2):
                live, errors, digest = stream.match(
                    rf'GATE {pattern} {role} {trial} ([1-9]\d*) (\d+) ([a-f0-9]{{64}})')
                count, errors = int(live), int(errors)
                require(count <= rows * cols, 'invalid nonzero count')
                if pattern == 'exact':
                    require(count == rows * cols and digest == reference, 'exact reference mismatch')
                if pattern == 'cols' and role == 2:
                    require(errors <= rows * (cols - 1), 'invalid column count')
                    at_risk = errors
                else:
                    require(errors == 0 and count % extent == 0, 'protected output mismatch')
                values.append((count, errors, digest))
            require(values[0] == values[1], 'poisoned bitwise replay failed')
    for line in meter.METRICS:
        stream.take(line)
    return at_risk


def classify(values, minimum):
    failures = []
    if not values['positive']:
        failures.append('window')
    if minimum is None or values['corrected_cycles'] < minimum:
        failures.append('duration')
    if not 1.05 <= values['ghz'] <= 2.31:
        failures.append('range')
    if values['duty'] is None or not 0 <= values['duty'] <= 1.05:
        failures.append('duty')
    return failures


def counter(line, sequence, profile, gpu):
    fields = line.split()
    require(len(fields) == 46 and fields[0] == 'COUNT', 'malformed SDK record')
    block, role, part, position, key, agent, queue, kernel, start, end, groups, width = map(int, fields[1:13])
    observed, expected = sum(map(int, fields[38:])), groups * (width // 64)
    if observed != expected:
        require(position == sequence and end > start > 0, 'unbound wave failure')
        item = dict(block=block, arm=role, part=part, id=key, agent=agent, queue=queue, kernel=kernel,
                    start=start, end=end, groups=groups, width=width)
        return item, dict(block=block, dispatch=key, refusals=['waves'], expected_waves=expected,
                          observed_waves=observed, event_scope=False)
    item = meter.dispatch(line, sequence)
    entry = meter.rates(item, profile['offsets'][gpu])
    entry.update(block=block, dispatch=item['id'], duration_ns=item['duration_ns'], event_ns=item['event_ns'],
                 refusals=classify(entry, profile['min_cycles']), event_scope=abs(entry['scope'] - 1) <= .1)
    return item, entry


def verify(frame, row, capture, profile):
    stream = Transcript(capture['stdout'])
    at_risk = gates(stream, frame, row)
    entries, series = [], defaultdict(list)
    for block, order in enumerate(ORDER):
        for role in order:
            for post in range(1 + (role == 1)):
                item, entry = counter(next(stream.lines), len(entries), profile, capture['gpu'])
                name = 'post' if post else ARMS[role]
                _, groups, width, _ = packet(frame, row, int(role == 1), post)
                require((block, role, post, groups, width) == tuple(item[field] for field in
                        ('block', 'arm', 'part', 'groups', 'width')), 'wrong counter identity')
                series[name].append(entry)
                entries.append(item)
    stream.take('END 204 0 204 204 204 0')
    stream.finish()
    meter.validate_order(entries)
    mains, posts = ({entry['kernel'] for entry in entries if entry['part'] == part} for part in range(2))
    require(len(mains) == len(posts) == 1 and mains != posts, 'unstable counter kernel binding')
    return dict(uid=row['uid'], body=row['body'], index=row['index'], gpu=capture['gpu'], tiles=row['tiles'],
                parts=row['parts'], off_column_differences=at_risk, series=series)


def record():
    frozen, captures, receipt = meter.archive('replicate', PIN)
    ledger = ROOT / 'orchestration/ledger/busyrate9-replicate.jsonl'
    raw = list(map(parse, ledger.read_bytes().splitlines()))
    shard = unique((entry['gpu'], entry) for entry in raw if entry['kind'] == 'busyrate9-shard')
    receipt['checks'] = dict(start=raw[0]['checks'], end=raw[-1]['checks'],
                             locked={key: [item['pre_checks'], item['post_checks']] for key, item in shard.items()})
    require(set(shard) == set('4567') and set(shard) <= set(raw[-1]['free']) and all(
        value['before_use'] == value['after_use'] == raw[-1]['after'][int(key)] == 0
        for key, value in shard.items()), 'bad device post-check')
    original = (meter.OUT / 'gemm.json').read_bytes()
    require(frozen['prior'] == sha(original) and all(frozen[key] == parse(original)[key]
            for key in ('design', 'files', 'shards')), 'different replay')
    frame = panel()
    profile = meter.ladder()
    require(sha(encode(profile)) == frozen['design']['clocks_sha256'] and list(ARMS) == frozen['design']['roles']
            and encode(ORDER) == encode(frozen['design']['order']), 'clock or order drift')
    index = unique((row['id'], row) for row in frame['rows'])
    data = unique((entry['id'], verify(frame, index[entry['id']], entry, profile)) for entry in captures)
    require(data.keys() == index.keys(), 'unbalanced panel')
    return dict(schema='busyrate9/dispatches/1', instrument=receipt, clocks_sha256=frozen['design']['clocks_sha256'],
                min_cycles=profile['min_cycles'], interpretation='Only empty refusals support rate or duty. Not A/B time.',
                rows=data)


def cohort(data):
    accepted = [entry for entry in data if not entry['refusals']]
    scoped = [entry['scope'] for entry in data if 'scope' in entry]
    return dict(n=len(data), valid=len(accepted), scope=sum(entry['event_scope'] for entry in data),
                refusals=Counter(flag for entry in data for flag in entry['refusals']),
                valid_stats={key: meter.summary([entry[key] for entry in accepted]) for key in FIELDS}
                if len(accepted) > 1 else {}, median_scope=median(scoped) if scoped else None)


def pair(values, estimates, left, right):
    before, after = values[left], values[right]
    forecast = estimates['main']
    predicted = dict(clock_pct=100 * (forecast[right]['clock_ghz'] / forecast[left]['clock_ghz'] - 1),
                     duty_pp=100 * (forecast[right]['nominal_fill'] - forecast[left]['nominal_fill']))
    blocks = list(zip(before, after, strict=True))
    require(len(blocks) == 6 and all(first['block'] == second['block'] == block
            for block, (first, second) in enumerate(blocks)), 'unpaired blocks')
    supported = all(not entry['refusals'] for entry in before + after)
    observed = None
    if supported:
        observed = dict(clock_pct=meter.summary([100 * (second['ghz'] / first['ghz'] - 1) for first, second in blocks]),
                        duty_pp=meter.summary([100 * (second['duty'] - first['duty']) for first, second in blocks]))
    return dict(predicted_delta=predicted, measured_delta=observed,
                both_scopes=supported and all(entry['event_scope'] for entry in before + after))


def edit(data):
    plan = parse((meter.OUT / 'gemm.json').read_bytes())['design']['prediction']
    rows = {}
    for case, item in data['rows'].items():
        series = item['series']
        require(item['uid'] == plan[case]['uid'] and item['body'] == plan[case]['body'], 'different body')
        rows[case] = dict(uid=item['uid'], body=item['body'], off_column_differences=item['off_column_differences'],
                          estimates=plan[case]['main'], arms={name: cohort(items) for name, items in series.items()},
                          contrasts={name: pair(series, plan[case], *ends) for name, ends in PAIRS.items()})
    overall = {arm: cohort([entry for item in data['rows'].values() for entry in item['series'][arm]])
               for arm in (*ARMS, 'post')}
    effects = {}
    for name in PAIRS:
        pairs = [row['contrasts'][name] for row in rows.values() if row['contrasts'][name]['measured_delta']]
        effects[name] = dict(n=len(pairs), both_scopes=sum(item['both_scopes'] for item in pairs))
        if pairs:
            for key in ('clock_pct', 'duty_pp'):
                prior = [item['predicted_delta'][key] for item in pairs]
                measured = [item['measured_delta'][key]['median'] for item in pairs]
                errors = [abs(predicted - observed) for predicted, observed in zip(prior, measured, strict=True)]
                effects[name][key] = dict(predicted=median(prior), measured=median(measured), mae_median=median(errors),
                                           negative=sum(value < 0 for value in measured))
    return dict(schema='busyrate9/dispatch-edit/1', regime='gfx942 calibration, static NT/TT, 750 W; main only',
                ops=[EDGE, 'add_node(USO,mode=1)', 'set(GlobalSplitU=2 or 4)'], nodes=NODES, edges=PATH,
                path='GlobalSplitU -> grid/304 -> nominal duty and interpolated GHz; stagger invariant grid',
                units='clock percent after/before minus one, duty percentage points; not unprofiled latency',
                evidence={'graph/busyrate9/dispatches.json': sha(compact(data)), 'receipt': data['instrument']},
                arms=overall, contrasts=effects, rows=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    data = record()
    result = edit(data)
    publish(OUT, compact(data), args.write)
    publish(EDIT, encode(result), args.write)
    print({name: (values['n'], values['valid'], values['scope']) for name, values in result['arms'].items()})
    print(result['contrasts'])
