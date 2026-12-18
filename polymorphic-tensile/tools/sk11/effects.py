#!/usr/bin/env python3
"""Usage: tools/sk11/cpu.sh effects [--write --ledger]. K3a rule only; no fitting or ranking."""

import argparse
import math
from statistics import mean, median, stdev

from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from sk11 import audit, census, controller, jobs, packets, price


OUTPUT = census.OUT / 'effects.json'


def contrast(slots):
    events, host = slots
    require(len(events) == len(host) == 32 and min(events + host) > 0, 'incomplete contrast')
    blocks, before, after = [], [], []
    for block in range(8):
        values = events[4 * block:4 * block + 4]
        base = [values[0], values[3]]
        change = values[1:3]
        if block % 2:
            base, change = change, base
        before.extend(base)
        after.extend(change)
        blocks.append(mean(map(math.log, change)) - mean(map(math.log, base)))
    observed = median(blocks)
    return dict(log_ratio=observed, pct=100 * math.expm1(observed), blocks=blocks, sd_log=stdev(blocks),
                median_base_us=median(before), median_change_us=median(after), sd_base_us=stdev(before),
                sd_change_us=stdev(after), median_host_to_event=median(cpu / gpu for cpu, gpu in zip(host, events)))


def floor(rows):
    require(len(rows) == 8, 'need one A/A from each layout and kind per device')
    values = [abs(row['SA']['log_ratio']) for row in rows]
    return dict(n=len(rows), median_abs_log=median(values), max_abs_log=max(values),
                median_sd_log=median(row['SA']['sd_log'] for row in rows))


def summary(rows):
    finite = [row for row in rows if row['F0_log'] is not None]
    f0 = median(row['F0_error'] for row in finite)
    zero = median(row['zero_error'] for row in finite)
    logs = [row['ST']['log_ratio'] for row in rows]
    passed = sum(row['resolved'] for row in rows)
    return dict(n=len(rows), resolved=passed, majority=passed * 2 > len(rows), median_log=median(logs),
                median_pct=100 * math.expm1(median(logs)), median_abs_log=median(map(abs, logs)),
                faster=sum(item < 0 for item in logs), min_pct=min(row['ST']['pct'] for row in rows),
                max_pct=max(row['ST']['pct'] for row in rows), median_sd_log=median(row['ST']['sd_log'] for row in rows),
                aa_median_abs_log=median(abs(row['SA']['log_ratio']) for row in rows),
                aa_max_abs_log=max(abs(row['SA']['log_ratio']) for row in rows),
                paired=dict(caveat=price.CAVEAT, n=len(finite), abstentions=len(rows) - len(finite),
                            F0=f0, zero=zero, difference=f0 - zero,
                            correct_sign=sum(row['F0_log'] * row['ST']['log_ratio'] > 0 for row in finite),
                            smaller_error=sum(row['F0_error'] < row['zero_error'] for row in finite)))


def effects(receipt):
    pin = receipt['start']['commit']
    freeze = parse(verified(controller.FREEZE, pin))
    assignments = parse(verified(jobs.JOBS, pin))['jobs']
    require(receipt['passed'] and receipt['start']['freeze'] == sha(compact(freeze))
            and receipt['cases'].keys() == assignments.keys() == freeze['predictions'].keys(), 'scope changed')
    rows = {}
    for case, job in assignments.items():
        record, estimate = receipt['cases'][case], freeze['predictions'][case]
        require(record['gpu'] == job['forced_gpu'] and job['uid'] == estimate['uid'] and job['body'] == estimate['body']
                and estimate['zero']['log_ratio'] == 0 and estimate['caveat'] == price.CAVEAT, 'not the same incumbent')
        before, after = [estimate['endpoints'][arm] for arm in packets.ARMS]
        actual, control = [contrast(record['pairs'][pair]) for pair in ('ST', 'SA')]
        measured = actual['log_ratio']
        predicted = estimate['F0']['log_ratio'] if estimate['F0'] else None
        rows[case] = dict(gpu=record['gpu'], kind=job['kind'], layout=job['release'], caveat=price.CAVEAT,
                          no_ab_hints=not any(estimate['hints']),
                          parts=[before['parts'], after['parts']], workspace=[before['workspace'], after['workspace']],
                          SA=control, ST=actual, F0_log=predicted, abstain=estimate.get('abstain'),
                          F0_error=abs(measured - predicted) if predicted is not None else None, zero_error=abs(measured),
                          **{key: job[key] for key in packets.KEYS})
    floors = {str(gpu): floor([row for row in rows.values() if row['gpu'] == gpu]) for gpu in jobs.DEVICES}
    for row in rows.values():
        row['resolved'] = abs(row['ST']['log_ratio']) > floors[str(row['gpu'])]['max_abs_log']
    by_kind = {kind: summary([row for row in rows.values() if kind in (row['kind'], 'all')])
               for kind in (*packets.KINDS, 'all')}
    zero_hint = {kind: summary([row for row in rows.values() if row['no_ab_hints'] and kind in (row['kind'], 'all')])
                 for kind in (*packets.KINDS, 'all')}
    require([zero_hint[kind]['n'] for kind in packets.KINDS] == [12, 7] and not zero_hint['all']['paired']['abstentions'],
            'different R82 domain')
    return dict(schema='sk11/effects/1', pin=pin, freeze=receipt['start']['freeze'], gate=freeze['gate_sha256'],
                timed=sha(compact(receipt)), caveat=price.CAVEAT, exposure=sha(packets.EXPOSED.read_bytes()),
                units='Median of eight ABBA/BAAB natural-log block ratios; pct=100*expm1(log ratio); latency T vs S.',
                gpu_aa=floors, by_kind=by_kind, cases=rows,
                zero_hint=zero_hint, decision='R82: strict majority clears own GPU max A/A in each zero-hint stratum',
                propose=all(zero_hint[kind]['majority'] for kind in packets.KINDS))


def observed(result):
    return dict(path='graph/sk11/effects.json', sha256=sha(compact(result)), units=result['units'],
                exposure=result['exposure'], gpu_aa=result['gpu_aa'], by_kind=result['by_kind'], zero_hint=result['zero_hint'],
                cases={case: dict(log_ratio=row['ST']['log_ratio'], pct=row['ST']['pct'], gpu=row['gpu'],
                                  sd_log=row['ST']['sd_log'], aa_log_ratio=row['SA']['log_ratio'])
                       for case, row in result['cases'].items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = effects(parse(audit.TIMED.read_bytes()))
    save(OUTPUT, compact(result), args.write)
    measured = observed(result)
    current = parse(price.EDIT.read_bytes())
    original = parse(git('show', f"{result['pin']}:{price.EDIT.relative_to(ROOT.parent)}").encode())
    require(original['measured_delta'] is None and dict(current, measured_delta=None) == original, 'forecast changed')
    if args.write:
        require(current == original, 'already measured')
        price.EDIT.write_bytes(compact(dict(original, measured_delta=measured)))
    require(parse(price.EDIT.read_bytes())['measured_delta'] == measured, 'different observation')
    print(price.CAVEAT)
    for group in ('zero_hint', 'by_kind'):
        for kind, record in result[group].items():
            print(group, kind, record['resolved'], '/', record['n'], 'faster', record['faster'], 'median %', record['median_pct'],
                  'A/A median', record['aa_median_abs_log'], 'paired', record['paired']['n'],
                  *[record['paired'][key] for key in ('F0', 'zero', 'difference', 'correct_sign')])
    print('propose:', result['propose'], 'A/A floors:', [round(row['max_abs_log'], 5) for row in result['gpu_aa'].values()])
    if args.ledger:
        census.ledger('effects', OUTPUT, 'K3b exposed paired errors and eight A/A floors. ' + price.CAVEAT,
                      commit=result['pin'], freeze=result['freeze'], propose=result['propose'])


if __name__ == '__main__':
    main()
