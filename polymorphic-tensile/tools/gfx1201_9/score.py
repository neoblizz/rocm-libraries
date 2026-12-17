#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_9.score [--prefix N] [--write] [--ledger]."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import math
from statistics import median, stdev
import subprocess

import numpy as np

from gfx1201_axis.worker import WARNING
from gfx1201_9.panel import LEDGERS, OUT, SESSION, json_lines, read_lines
from gfx1201_9.predict import METHODS, PRICES
from gfx1201_9.receipt import decode, schedule, uid_number
from gfx1201_9.worker import CHUNKS, FROZEN, PROTOCOL, RECEIPTS, RULE, forecast, ledger
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified


ORDER = ('zero', *METHODS)
PRIMARY = 'strict/on'
SEALED = 'd07377dd89f'


def transcript(receipt, case, price):
    """Rebuild the original stdout and stderr from the compact tracked transcript."""
    require(receipt['rc'] == 0 and receipt['status'] == 'ok', 'not a timed receipt')
    lines = [f"DEVICE gfx1201 32 {receipt['runtime']} {receipt['driver']} {receipt['clock_khz']} {receipt['gpu']}",
             f"PICK {case['solution_index']} {uid_number(case['uid'])} {case['symbol']}"]
    for pattern in ('exact', 'rows', 'cols', 'mixed'):
        for arm, tag in enumerate(price['arms']):
            if pattern == 'exact':
                data = bytearray.fromhex(receipt['normalized'])
                data[4:8] = price['ends'][tag]['word'].to_bytes(4, 'little')
                threads = case['threads']
                image = receipt['images'].get(tag, '-')
                lines.append(f"BIND {arm} {threads * case['grid']} {threads} {image} {data.hex()}")
            values = ' '.join(map(str, receipt['gates'][pattern][tag]))
            lines.append(f'GATE {pattern} {arm} {values}')
    lines.append('IDENTITY ' + receipt['identity'])
    order = schedule(len(price['arms']) + 1)
    for (block, slot, arm), event, host in zip(order, receipt['event_us'], receipt['enqueue_us'], strict=True):
        lines.append(f"SLOT {block} {slot} {arm} {price['calls']} {event:.9f} {host:.9f}")
    stdout = ('\n'.join(lines) + '\nEND\n').encode()
    stderr = WARNING if receipt['stderr'] == 'two_signals' else b''
    return stdout, stderr


def replay(receipt, case, price, proof):
    stdout, stderr = transcript(receipt, case, price)
    require(sha(stdout + b'\nSTDERR\n' + stderr) == receipt['transcript'], 'transcript hash')
    decoded = decode(case, price, proof, stdout, stderr, True)
    require(all(receipt[key] == value for key, value in decoded.items()), 'receipt replay')


def audit(items, attempts):
    protocol = parse(verified(PROTOCOL, SEALED))
    require(protocol['candidate_commit'] == FROZEN and protocol['prices'] == sha(PRICES.read_bytes())
            and protocol['rule'] == sha(RULE.read_bytes()), 'seal mismatch')
    git('merge-base', '--is-ancestor', FROZEN, SEALED)
    for name, expected in protocol['signatures']['sources'].items():
        source = subprocess.check_output(['git', 'show', f'{SEALED}:polymorphic-tensile/{name}'], cwd=ROOT)
        require(sha(source) == expected, 'seal does not match archived source: ' + name)
    with (LEDGERS / 'ledger.jsonl').open('rb') as stream:
        records = [parse(raw) for raw in stream if b'gfx1201_9_events' in raw]
    logged = {entry['chunk']: entry for entry in records if entry['kind'] == 'gfx1201_9_events'
              and entry['session'] == SESSION and entry['forecast_commit'] == FROZEN}
    sealed = max(int(git('show', '-s', '--format=%ct', SEALED)), datetime.fromisoformat(protocol['sealed']).timestamp())
    require([entry['id'] for entry in attempts] == list(items)[:len(attempts)], 'not a registered prefix')
    chunks, offset = [], 0
    for chunk in read_lines(CHUNKS):
        if offset == len(attempts):
            break
        git('merge-base', '--is-ancestor', SEALED, chunk['commit'])
        require(chunk['chunk'] in logged and all(logged[chunk['chunk']][key] == value
                                                for key, value in chunk.items()), 'ledger mismatch')
        require(chunk['protocol'] == sha(PROTOCOL.read_bytes()) and 0 < chunk['lock_s'] < 600, 'protocol/lock')
        for side in ('initial', 'final'):
            require(chunk[side]['workload_matches'] == 0 and chunk[side]['smi_use'] in (0, None)
                    and chunk[side]['dxg_holders'] >= 0 and len(chunk[side]['snapshot']) == 64, 'device metadata')
        size = sum(chunk['statuses'].values())
        group = attempts[offset:offset + size]
        require(size == len(group) and 0 < size <= 24 and chunk['first'] == group[0]['id']
                and chunk['last'] == group[-1]['id'] and Counter(row['status'] for row in group) == chunk['statuses']
                and sha(json_lines(group)) == chunk['receipts_sha256']
                and all(row['chunk'] == chunk['chunk'] for row in group), 'incomplete chunk')
        chunks.append(chunk)
        offset += size
    require(offset == len(attempts) and offset > 0, 'uncovered attempt')
    if len(attempts) == len(items):
        require(len(chunks) == len(logged) == len(read_lines(CHUNKS)), 'orphan chunk')
    previous = sealed
    for entry in attempts:
        case, price, proof = items[entry['id']]
        require(entry['t0'] > previous and entry['dt'] > 0, 'timing chronology')
        previous = entry['t0'] + entry['dt'] - 1e-5
        require(entry['uid'] == case['uid'] and entry['index'] == case['solution_index'], 'receipt identity')
        if entry['status'] == 'ok':
            replay(entry, case, price, proof)
        else:
            require('event_us' not in entry and entry['status'] in ('invalid', 'different_incumbent'), 'bad refusal')
    return chunks


def mirrored(receipt, arms):
    labels = [*arms, 'clone']
    width = len(labels)
    values = {label: [[] for _ in range(2 * width)] for label in labels}
    for (block, _, arm), duration in zip(schedule(width), receipt['event_us'], strict=True):
        require(duration > 0 and math.isfinite(duration), 'invalid slot')
        values[labels[arm]][block].append(math.log(duration))
    centers = {label: [(first + second) / 2 for first, second in pairs] for label, pairs in values.items()}
    jitter = {label: median(abs(first - second) for first, second in pairs) for label, pairs in values.items()}
    return centers, jitter


def difference(centers, pair):
    after, before = pair.split('/')
    return [left - right for left, right in zip(centers[after], centers[before], strict=True)]


def measure(case, price, receipt):
    centers, jitter = mirrored(receipt, price['arms'])
    null = difference(centers, 'clone/on')
    noise_sd, null_abs, drift = stdev(null), median(map(abs, null)), median(null)
    deltas = {}
    for pair in price['contrasts']:
        observed = median(difference(centers, pair))
        floor = max(noise_sd, null_abs, *(jitter[label] for label in pair.split('/')))
        deltas[pair] = dict(log_ratio=observed, floor=floor, resolved=abs(observed) > floor,
                            magnitude=abs(observed) > 2 * floor)
    meta = {key: case[key] for key in ('id', 'uid', 'cohort', 'layout', 'dtype', 'dest', 'size_class', 'sum')}
    return dict(**meta, proposal=price['proposal'], repeat_count=len(null), noise_sd=noise_sd,
                null_median=drift, null_median_abs=null_abs, mirror=jitter,
                median_us={tag: math.exp(median(times)) for tag, times in centers.items()},
                enqueue_over_event=median(host / elapsed for host, elapsed in
                                          zip(receipt['enqueue_us'], receipt['event_us'], strict=True)),
                deltas=deltas)


def midranks(values):
    counts = Counter(values)
    ranks, offset = {}, 0
    for value, count in sorted(counts.items()):
        ranks[value] = offset + (count + 1) / 2
        offset += count
    return [ranks[value] for value in values]


def spearman(actual, predicted):
    if min(len(set(actual)), len(set(predicted))) <= 1:
        return None
    return float(np.corrcoef(midranks(actual), midranks(predicted))[0, 1])


def fraction(numerator, denominator):
    return numerator / denominator if denominator else None


def metrics(rows, prices, pair, bootstrap=False):
    entries = [row for row in rows if pair in row['deltas']]
    if not entries:
        return dict(n=0)
    actual = [row['deltas'][pair]['log_ratio'] for row in entries]
    floors = [row['deltas'][pair]['floor'] for row in entries]
    resolved = [index for index, row in enumerate(entries) if row['deltas'][pair]['resolved']]
    methods = {}
    if bootstrap:
        resamples = np.random.default_rng(1217).integers(len(entries), size=(10000, len(entries)))
        baseline = np.median(np.abs(actual)[resamples], axis=1)
    for method in ORDER:
        predicted = [prices[row['id']]['contrasts'][pair]['log_ratio'][method] for row in entries]
        errors = [abs(truth - guess) for truth, guess in zip(actual, predicted, strict=True)]
        correct = sum(actual[index] * predicted[index] > 0 for index in resolved)
        moved = sum(predicted[index] != 0 for index in resolved)
        result = dict(nonzero=sum(value != 0 for value in predicted), nonzero_resolved=moved,
                      sign_hits=correct, sign=fraction(correct, len(resolved)), sign_if_moved=fraction(correct, moved),
                      spearman=spearman(actual, predicted), median_abs_log_error=median(errors),
                      gap_vs_zero=median(errors) - median(map(abs, actual)))
        if bootstrap:
            gap = np.median(np.asarray(errors)[resamples], axis=1) - baseline
            result['paired_gap_ci95'] = np.quantile(gap, [0.025, 0.975]).tolist()
        methods[method] = result
    return dict(n=len(entries), resolved=len(resolved), fraction_resolved=len(resolved) / len(entries),
                slower=sum(actual[index] > 0 for index in resolved), faster=sum(actual[index] < 0 for index in resolved),
                magnitude=sum(row['deltas'][pair]['magnitude'] for row in entries),
                median_log=median(actual), median_floor=median(floors), methods=methods)


def recover(row, target, trigger='strict'):
    loss, recovered, direct = (row['deltas'][pair] for pair in (trigger + '/on', target + '/on', target + '/' + trigger))
    if loss['log_ratio'] <= loss['floor']:
        return None
    parity = abs(recovered['log_ratio']) <= recovered['floor']
    faster = recovered['log_ratio'] < -recovered['floor']
    improved = direct['log_ratio'] < -direct['floor']
    clean = max(entry['floor'] for entry in (loss, recovered, direct)) <= 0.03 and abs(row['null_median']) <= 0.01
    return dict(id=row['id'], target=target, parity=parity, faster=faster, improved=improved,
                strict_check=improved and (parity or faster) and clean)


def recovery(rows, target=None, trigger='strict'):
    results = [recover(row, target or row['proposal'], trigger) for row in rows]
    eligible = [result for result in results if result]
    totals = {key: sum(entry[key] for entry in eligible) for key in ('parity', 'faster', 'improved', 'strict_check')}
    return dict(n=len(rows), opportunities=len(eligible), **totals, hit_rate=fraction(totals['parity'], len(eligible)),
                cases=eligible)


def analyze(rows, prices):
    active = [row for row in rows if row['cohort'] != 'control']
    controls = [row for row in rows if row['cohort'] == 'control']
    require(active, 'no active cases')
    comparisons = {pair: metrics(active, prices, pair, pair == PRIMARY)
                   for pair in sorted({key for row in active for key in row['deltas']})}
    proposals, subgroups = defaultdict(list), defaultdict(list)
    for row in active:
        proposals[row['proposal']].append(row)
        for key in ('layout', 'dest', 'dtype', 'size_class', 'sum', 'cohort'):
            subgroups[f'{key}={row[key]}'].append(row)
    recoveries = {'all': recovery(active)}
    for name, group in proposals.items():
        recoveries[name] = recovery(group)
        if name.startswith('cap'):
            recoveries[name + '_vs_col'] = recovery(group, name, 'col')
        if name == 'strip':
            recoveries['panel_ablation'] = recovery(group, 'panel')
    return dict(active=comparisons, controls={pair: metrics(controls, prices, pair)
                                           for pair in sorted({key for row in controls for key in row['deltas']})},
                recovery=recoveries, primary_strata={key: metrics(group, prices, PRIMARY)
                                                     for key, group in subgroups.items()})


def results(prefix):
    items = forecast()
    attempts = read_lines(RECEIPTS)
    if prefix:
        require(0 < prefix <= len(attempts), 'incomplete prefix')
        attempts = attempts[:prefix]
    else:
        require(len(items) == len(attempts), 'supply completed prefix length for interim analysis')
    chunks = audit(items, attempts)
    valid = [entry for entry in attempts if entry['status'] == 'ok']
    rows = [measure(*items[entry['id']][:2], entry) for entry in valid]
    prices = {key: item[1] for key, item in items.items()}
    summary = analyze(rows, prices)
    metadata = {(entry['gpu'], entry['arch'], entry['runtime'], entry['driver'], entry['clock_khz']) for entry in valid}
    require(len(metadata) == 1, 'device metadata changed')
    summary.update(attempts=len(attempts), statuses=Counter(item['status'] for item in attempts),
                   device=list(metadata.pop()), chunks=len(chunks), lock_s=sum(chunk['lock_s'] for chunk in chunks),
                   max_lock_s=max(chunk['lock_s'] for chunk in chunks), chunk_sha256=sha(json_lines(chunks)),
                   prices_sha256=sha(PRICES.read_bytes()), receipt_sha256=sha(json_lines(attempts)),
                   measurements_sha256=sha(json_lines(rows)), protocol=sha(PROTOCOL.read_bytes()),
                   median_noise_sd=median(row['noise_sd'] for row in rows),
                   median_abs_drift=median(abs(row['null_median']) for row in rows),
                   median_enqueue_fraction=median(row['enqueue_over_event'] for row in rows))
    return rows, summary


def report(summary):
    primary, recovered = summary['active'][PRIMARY], summary['recovery']['all']
    costs = primary['methods']
    return (f"{summary['attempts']} attempts; strict/on {primary['resolved']}/{primary['n']} resolved, "
            f"traffic sign hits {costs['traffic']['sign_hits']}, rho {costs['traffic']['spearman']}, "
            f"median |log| {costs['traffic']['median_abs_log_error']:.6g} vs {costs['zero']['median_abs_log_error']:.6g} zero; "
            f"parity {recovered['parity']}/{recovered['opportunities']}, faster {recovered['faster']}, "
            f"strict check {recovered['strict_check']}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=int)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    rows, summary = results(args.prefix)
    if not args.prefix:
        publish(OUT / 'measurements.jsonl', json_lines(rows), args.write)
    label = f'prefix-{args.prefix}' if args.prefix else 'scores'
    target = OUT / (label + '.json')
    publish(target, encode(summary), args.write)
    print(report(summary))
    if args.ledger:
        ledger(label, report(summary), path=str(target.relative_to(ROOT)), sha256=sha(target.read_bytes()))
