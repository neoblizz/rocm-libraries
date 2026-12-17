#!/usr/bin/env python3
"""Usage: tools/codex_review_kpanel6.py [--gate GATE_COMMIT | --freeze | --measure]. CPU replay of held-out K-start."""

import argparse
from collections import Counter
from math import isfinite, sqrt
from statistics import NormalDist

import numpy as np

from codex_review_kprobe6 import IDENTITY, commit_time, contrasts, permits, receipt, stamp
from codex_review_kstart6 import CONSTANTS, DIRECTORY, PANEL, blob, encode, git, parse, require, sha


BARE = '36782c86d42d9538317fb65972c056e75b4d1221'
GATE = 'cd0366ab542d33573b263f988def83dcf38516eb'
FREEZE = 'b812956bfa6c4f1524f549c2f8323bcd8ca6ff6d'
MEASURE = 'a9b501e6d451101c73ee16ff854cca6022d7ee68'
STOP = '3d4113527cdf605cc776a52b91e4da3b3cfc3aae'
PROOF = '3398f7ca6c253f4943516f13cd3bf1cbfebf3e1f77ce6b386ba7e3e7249f5832'
REASON = 'transport_lost_before_first_exchange'
APPROVALS = [('constants', CONSTANTS, '2026-12-17T08:26:40Z'), ('panel', PANEL, '2026-12-17T08:34:01Z')]


def bare():
    git('merge-base', '--is-ancestor', PANEL, BARE)
    git('merge-base', '--is-ancestor', BARE, 'origin/pt/codex-kstart')
    raw = blob(BARE, DIRECTORY + 'gate-bare-raw.json')
    data = parse(raw)
    require(sha(raw) == '27c3920e05f1cdf8e0d5eb5dc8ef5fce844ef06e6c2907625ca20a1180ba64de'
            and data['lane'] == 'bare' and data['registration'] == PANEL and len(data['attempts']) == 10,
            'bare tranche changed')
    return data['attempts']


def stopped(data, plan):
    evidence = data['transport']
    sources = {name: sha(blob(GATE, name)) for name in ('tools/kstart/transport.py', 'tools/kstart/gates.py')}
    proof = evidence['proof']
    require(evidence['steering'] == STOP and evidence['sources'] == sources and sha(encode(proof)) == PROOF,
            'changed stop authority or source')
    missing = [dict(key={name: row[name] for name in IDENTITY}, reason=REASON, status='not_acquired', proof_sha256=PROOF)
               for row in plan['rows'] if row['lane'] == 'scheduled']
    require(len(missing) == 9 and encode(data['not_acquired']) == encode(missing), 'wrong scheduled status')
    before, cancel, after = (proof[key] for key in ('before', 'cancel', 'after'))
    previous = commit_time(STOP)
    for event in (before['workstation'], before['scheduled'], cancel, after['workstation'], after['scheduled']):
        require(previous < stamp(event['left']) < stamp(event['right']) < commit_time(GATE) + 1, 'clock order')
        previous = stamp(event['right'])
    require(cancel['action'] == 'scancel' and encode([cancel['status'], cancel['stdout_bytes']]) == encode([0, 0]),
            'cancellation failed')
    ids = sorted(row['id'] for row in plan['rows'] if row['lane'] == 'bare')
    for snapshot in (before, after):
        local, remote = snapshot['workstation'], snapshot['scheduled']
        require(snapshot['job'] == cancel['job'] and local['matches'] == dict(dispatch=[], transport=[])
                and local['entries'] == ids and remote['directory'] is False and remote['entries'] == [],
                'changed allocation, evidence of dispatch, or unaccounted attempt')
        job, submission, start, end, state, code, limit, elapsed, nodes = remote['sacct'].split('|')
        require(job == cancel['job'] and submission == '2026-12-17T08:34:31' and code == '0:0'
                and limit == '5' and elapsed == nodes == '0', 'wrong or used allocation')
        if snapshot is before:
            queued, = remote['squeue']
            require(start == end == 'Unknown' and state == 'PENDING' and queued.split('|')[:2] == [job, submission]
                    and queued.split('|')[4] == state, 'not pending')
        else:
            require(start == 'None' and end == '2026-12-17T09:10:15' and state == 'CANCELLED'
                    and remote['squeue'] == [], 'cancellation not terminal')


def gates(pin=None):
    plan = parse(blob(PANEL, DIRECTORY + 'panel.json'))
    require(sha(encode(plan)) == 'f90742a14758d356319768a6a35d03e628cba6472eb7ffbaa2785f8ff394b747', 'wrong K5')
    signatures, issued = permits(APPROVALS)
    previous = dict.fromkeys(('bare', 'scheduled'), issued)
    rows = [row for row in plan['rows'] if row['lane'] == 'bare']
    attempts = bare()
    if pin:
        require(git('rev-parse', pin) == GATE, 'wrong combined gate')
        git('merge-base', '--is-ancestor', BARE, pin)
        git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-kstart')
        data = parse(blob(pin, DIRECTORY + 'gate-raw.json'))
        require(len(data) == 4 and data['registration'] == PANEL and encode(data['attempts']) == encode(attempts),
                'unbound gate or changed bare receipts')
        stopped(data, plan)
    results = {}
    deadline = commit_time(BARE) + 1
    for row, item in zip(rows, attempts, strict=True):
        lane = row['lane']
        require(stamp(item['begin']['opening']['device']) > issued, 'early dispatch')
        previous[lane], frame = receipt(item, row, 'gate', PANEL, plan, signatures, previous[lane], deadline)
        require(not frame['blocks'] and not frame['host'] and row['id'] not in results, 'timed or duplicate gate')
        outputs = frame['outputs']
        require(all(choices[:2] == choices[2:] for choices in outputs.values()), 'not the original S or matched C')
        off, on, control = [{pattern: outputs[pattern][arm][0] for pattern in ('rows', 'cols')} for arm in (0, 1, 3)]
        validation = dict(off=off, on=on, control=control, control_matches_on=True, spread_matches_off=True,
                          general_changed=outputs['general'][0][2] != outputs['general'][1][2])
        results[row['id']] = dict(validation=validation, identity=frame['identity'], axis=row['axis'], lane=lane)
    return results


def bitwise(results):
    values = [item['validation'] for item in results.values()]
    return dict(complete=len(values), lanes=dict(Counter(item['lane'] for item in results.values())),
                off_rows=sum(bool(item['off']['rows']) for item in values),
                off_cols=sum(bool(item['off']['cols']) for item in values),
                uso_clean=sum(not any(item['on'].values()) for item in values),
                general_changed=sum(item['general_changed'] for item in values))


def forecast():
    git('merge-base', '--is-ancestor', GATE, FREEZE)
    git('merge-base', '--is-ancestor', FREEZE, 'origin/pt/codex-kstart')
    raw = blob(FREEZE, DIRECTORY + 'forecast.json')
    frozen, plan = parse(raw), parse(blob(PANEL, DIRECTORY + 'panel.json'))
    require(sha(raw) == '1e8011262b90945fc464e5c8981f3c37c5d76a0a664b5b0e543427e7b8d2345c'
            and frozen['gate'] == GATE and frozen['gate_sha256'] == sha(blob(GATE, DIRECTORY + 'gate-raw.json'))
            and frozen['panel'] == PANEL and frozen['plan_sha256'] == sha(encode(plan))
            and frozen['constants'] == CONSTANTS and frozen['rates'] == dict(M=None, N=None)
            and frozen['constants_sha256'] == sha(blob(CONSTANTS, DIRECTORY + 'constants.json'))
            and frozen['method'] == plan['method'] and frozen['bare_gate'] == BARE, 'changed forecast frame')
    for source, digest in (plan['sources'] | frozen['sources']).items():
        require(sha(blob(FREEZE, source)) == digest, 'forecast source mismatch')
    checked = gates(GATE)
    counts, changed = Counter(), Counter()
    for row, item in zip(plan['rows'], frozen['rows'], strict=True):
        key = {name: row[name] for name in IDENTITY}
        status = item['refusal'] or 'priced'
        counts[status] += 1
        require(encode(item['key']) == encode(key) and row['axis'] == item['axis']
                and row['starts'] == item['starts'], 'forecast identity')
        if row['id'] not in checked:
            require(status == 'not_acquired:' + REASON and len(item) == 4, 'invented price for absent case')
            continue
        gate = checked[row['id']]
        require(status == 'priced' and encode(gate['validation']) == encode(item['validation'])
                and gate['identity'] == item['identity'], 'gate not reproduced')
        endpoints = item['endpoints']
        for name, arm in (('spread', 0), ('on', 1), ('control', 3)):
            endpoint = endpoints[name]
            cycles = endpoint['cycles']
            require(endpoint['packet_sha256'] == sha(bytes.fromhex(row['packets'][arm]))
                    and endpoint['rate'] is None and endpoint['refusal'] is None
                    and len(endpoint['starts']) == (row['starts'] if arm == 0 else 1)
                    and (endpoint['spread'] > 0 if arm == 0 else endpoint['spread'] == 0)
                    and set(cycles) == {'stock', 'ext', 'kstart'} and cycles['ext'] == cycles['kstart']
                    and all(isfinite(value) and value > 0 for value in cycles.values()), 'endpoint mismatch')
        spread, clamp = endpoints['spread'], endpoints['on']
        before, after = spread['cycles'], clamp['cycles']
        delta = {name: after[name] - price for name, price in before.items()}
        pct = {name: 100 * value / before[name] for name, value in delta.items()} | {'zero': 0.}
        require(item['delta_cycles'] == delta and item['delta_pct'] == pct
                and item['zero_normalized'] == dict(before=1, after=1) and endpoints['control']['cycles'] == after
                and item['sham_pct'] == dict.fromkeys(pct, 0.) and len(set(after.values())) == 1 and not any(pct.values()),
                'not a verified four-way tie')
        changed['arguments'] += spread['arguments_sha256'] != clamp['arguments_sha256']
        for field in ('concentration', 'l2_miss_bytes', 'mall_read_bytes'):
            changed[field] += spread['observables'][field] != clamp['observables'][field]
    require(dict(counts) == frozen['counts'] and counts['priced'] == 10 and counts['not_acquired:' + REASON] == 9,
            'forecast support mismatch')
    return dict(counts=dict(counts), changed=dict(changed), gates=bitwise(checked), all_zero=True)


def proportion(hits, total):
    require(0 <= hits <= total, 'invalid proportion')
    if not total:
        return dict(hits=0, total=0, ci=None)
    fraction, quantile = hits / total, NormalDist().inv_cdf(.975)
    scale = 1 + quantile**2 / total
    midpoint = (fraction + .5 * (scale - 1)) / scale
    radius = quantile * sqrt((fraction * (1 - fraction) + .25 * (scale - 1)) / total) / scale
    return dict(hits=int(hits), total=int(total), ci=[midpoint - radius if hits else 0.,
                                                     midpoint + radius if hits < total else 1.])


def summarize(rows, planned):
    """K5 holdout: log floors without the calibration-only 10/12 filter. All verified prices tie at zero."""
    count = len(rows)
    require(count == len({row['uid'] for row in rows}) == len({row['problem'] for row in rows}), 'duplicate sample')
    result = dict(complete=count, planned=planned, coverage=proportion(count, planned))
    if not count:
        return result
    draws = np.random.default_rng(94218).integers(count, size=(20000, count))
    logs = np.array([row['log'] for row in rows]).T
    floors = np.array([row['floor'] for row in rows]).T
    for name, values, noise in zip(('active', 'sham', 'adjusted'), logs[:3], floors[:3], strict=True):
        result[name] = dict(median=float(np.median(values)), median_abs=float(np.median(abs(values))),
                            median_ci=np.quantile(np.median(values[draws], axis=1), [.025, .975]).tolist(),
                            floor_quantiles=np.quantile(noise, [.25, .5, .75]).tolist())
        for level in (1, 2):
            limit = level * noise
            resolved = int(np.sum(abs(values) > limit))
            result[name][str(level)] = dict(planned=proportion(resolved, planned), complete=proportion(resolved, count),
                                            faster=int(np.sum(values < -limit)), slower=int(np.sum(values > limit)))
    losses = np.median(abs(logs[:2, draws]), axis=2)
    result['active_minus_sham'] = dict(gap=result['active']['median_abs'] - result['sham']['median_abs'],
                                       ci=np.quantile(losses[0] - losses[1], [.025, .975]).tolist())
    tails = int((abs(np.expm1(logs[0])) > .10).sum())
    result['tail'] = dict(complete=proportion(tails, count), planned=proportion(tails, planned))
    result['specificity'] = proportion((abs(logs[1]) <= floors[1]).sum(), count)
    result['all_models'] = dict(rank=None, gap=0., gap_ci=[0., 0.], median_error=result['active']['median_abs'],
                                ci=np.quantile(losses[0], [.025, .975]).tolist(),
                                signs=proportion(0, result['active']['1']['complete']['hits']),
                                magnitudes=proportion(0, result['active']['2']['complete']['hits']))
    return result


def measurement():
    require(forecast()['all_zero'], 'only a verified zero forecast can use this replay')
    git('merge-base', '--is-ancestor', FREEZE, MEASURE)
    git('merge-base', '--is-ancestor', MEASURE, 'origin/pt/codex-kstart')
    plan, frozen = parse(blob(PANEL, DIRECTORY + 'panel.json')), parse(blob(FREEZE, DIRECTORY + 'forecast.json'))
    raw = blob(MEASURE, DIRECTORY + 'measure-raw.json')
    measured = parse(raw)
    require(sha(raw) == '559b388837746cf8c67941fe64f771fb615b4e9afca5a4d4e4ad77266b8867b6'
            and len(measured) == 2 and measured['registration'] == FREEZE, 'different published measure')
    signatures, issued = permits([*APPROVALS, ('freeze', FREEZE, '2026-12-17T09:20:34Z')])
    previous, deadline = issued, commit_time(MEASURE) + 1
    rows = []
    priced = [(row, item) for row, item in zip(plan['rows'], frozen['rows'], strict=True) if item['refusal'] is None]
    require(len(priced) == 10 and priced[0][0]['index'] == 54, 'wrong timed support')
    for (row, item), record in zip(priced, measured['attempts'], strict=True):
        require(row['lane'] == 'bare' and stamp(record['begin']['opening']['device']) > issued, 'timing approval')
        previous, frame = receipt(record, row, 'measure', FREEZE, plan, signatures, previous, deadline,
                                  prior=item['identity'], freeze=frozen)
        require(len(frame['host']) == 96 and list(frame['blocks']) == [row['axis']], 'wrong slot count or axis')
        values = contrasts(frame['blocks'][row['axis']], item['delta_pct']['ext'])
        rows.append(dict(**item['key'], axis=row['axis'], host_slow=sum(value >= 1 for value in frame['host']),
                         **{key: values[key] for key in ('log', 'floor', 'agreed')}))
    strata = {'all': summarize(rows, len(plan['rows'])), 'distinct': summarize([], 0)}
    for field, labels in [('axis', 'MN'), ('lane', ('bare', 'scheduled'))]:
        for label in labels:
            subset = [row for row in rows if row[field] == label]
            strata[label] = summarize(subset, sum(row[field] == label for row in plan['rows']))
    return dict(reports=strata, rows=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    stage = parser.add_mutually_exclusive_group()
    stage.add_argument('--gate')
    stage.add_argument('--freeze', action='store_true')
    stage.add_argument('--measure', action='store_true')
    args = parser.parse_args()
    report = measurement() if args.measure else forecast() if args.freeze else bitwise(gates(args.gate))
    print(encode(report).decode(), end='')
