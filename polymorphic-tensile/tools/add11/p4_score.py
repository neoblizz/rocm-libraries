#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.p4_score READ_RUN WRITE_RUN RAMP_RUN [--write]."""

import argparse
from collections import Counter
from itertools import groupby
from math import isfinite, log
from statistics import mean, median

import numpy as np
from scipy.stats import spearmanr

from add11 import p4_run, reader
from add11.attribution import summary
from busyrate9 import gemm, meter
from ga3_10 import clock_read, clock_run
from graph_origami.evidence import ROOT, parse, publish, require, sha, verified
from perfwave9 import trace
from perfwave9.panel import compact


PIN = p4_run.PLAN


def sources(label):
    frozen, jobs = p4_run.paths(label)
    record = parse(verified(frozen, PIN))
    raw = verified(jobs, PIN)
    require(record['jobs_sha256'] == sha(raw) and record['staged'] == p4_run.sources(), 'P4 source drift')
    return record, parse(raw)['jobs']


def receipt(run, mode, jobs):
    folder = p4_run.DATA / run / 'result'
    frozen, _ = p4_run.paths(p4_run.MODES[mode])
    info, devices = reader.audit(folder, frozen, jobs, mode, list(jobs), 'add11-' + mode, PIN)
    pin = info['start']['commit']
    if mode == 'ramp':
        record = parse(verified(frozen, PIN))
        extra = verified(p4_run.AMENDMENT, pin)
        require(parse(extra) == p4_run.amendment(record), 'ramp staging not approved')
        info['staging_sha256'] = sha(extra)
    else:
        require(pin == '9130e06b68b9ca3ba20ae6a87aef1d5620b3dd05', 'different fabric pass runner')
    require(devices.keys() == jobs.keys(), 'incomplete P4 workers')
    return folder, dict(run=run, **info), devices


def size(mode, counts):
    if mode == 'read':
        total, large, small, dram = counts
        require(total >= large + small, 'impossible EA read sizes')
        amount = 128 * large + 64 * (total - large - small) + 32 * small
        maximum = 128
    else:
        total, wide, dram = counts
        require(mode == 'write' and total >= wide, 'impossible EA write sizes')
        amount = 32 * (total + wide)
        maximum = 64
    require(0 <= dram <= total, 'impossible destination count')
    lower = max(32 * dram, amount - maximum * (total - dram))
    upper = min(maximum * dram, amount - 32 * (total - dram))
    require(0 <= lower <= upper <= amount, 'impossible MC byte interval')
    return [amount, lower, upper, total - dram]


def copy_control(folder, gpu, mode):
    digest, lines, rows = reader.read_case(folder, gpu, 'control', None, p4_run.METRICS[mode])
    series = [list(group) for _, group in groupby(rows, lambda item: (item['kernel'], reader.geometry(item)))]
    copies = iter([run for run in series if len(run) == 8])
    checks = []
    for count in (1 << 20, 16 << 20):
        for width in (4, 16):
            groups = count // (width * 256)
            trace.expect(lines, f'COPY {count} {width} {groups} 8')
            events = next(copies)
            meter.validate_order(events)
            require(all(reader.geometry(event) == (groups, 256) for event in events), 'copy geometry')
            amounts = [size(mode, event['counts'][1:]) for event in events if reader.valid_waves(event)]
            require(len(amounts) >= 6, 'insufficient valid copy controls')
            checks.append(dict(bytes=count, width=width, valid=len(amounts),
                               ratio=summary([value[0] / count for value in amounts]),
                               non_mc=summary([value[-1] for value in amounts])))
    trace.expect(lines, 'END')
    require(next(lines, None) is None and next(copies, None) is None, 'unexpected control')
    return dict(receipt=digest, checks=checks)


def movement(mode, samples):
    result = {}
    for arm in ('S', 'Sp', 'T'):
        values = [size(mode, pair[arm][:-1]) for pair in samples]
        result[arm] = dict(median=list(map(median, zip(*values, strict=True))),
                           duration_ns=median(pair[arm][-1] for pair in samples),
                           mc_only=all(value[-1] == 0 for value in values))
    return result


def dram_pass(run, mode, jobs):
    directory, audit, devices = receipt(run, mode, jobs)
    audit['control'] = {gpu: copy_control(directory, gpu, mode) for gpu in audit['start']['gpus']}
    rows = {}
    for case, gpu in devices.items():
        digest, lines, raw = reader.read_case(directory, gpu, case, jobs[case], p4_run.METRICS[mode])
        grids = reader.witness(lines, jobs[case])
        require(len(grids['S']) == 2 and len(grids['T']) == 1, 'not a GA2 removal')
        samples, failures = reader.visits(lines, raw, case, grids)
        body = dict(gpu=gpu, receipt=digest, samples=samples, refusals=failures)
        if not failures:
            try:
                body['dispatch'] = movement(mode, samples)
            except ValueError as error:
                body['refusals'].append(str(error))
        rows[case] = body
    return audit, rows


def dram_body(prediction, passes, peak):
    result = dict(primary=prediction['primary'], passes=passes)
    if any(item['refusals'] for item in passes.values()):
        result['reason'] = 'counter refusal'
        return result
    require(passes['read']['gpu'] == passes['write']['gpu'], 'different devices between passes')
    totals, bounds, exact = {}, {}, True
    for endpoint, stages in [('S', ['S', 'Sp']), ('T', ['T'])]:
        totals[endpoint] = {}
        bounds[endpoint] = [0., 0.]
        for mode, receipt_data in passes.items():
            slots = [receipt_data['dispatch'][stage] for stage in stages]
            totals[endpoint][mode] = sum(item['median'][0] for item in slots)
            exact = exact and all(item['mc_only'] for item in slots)
            for index in (0, 1):
                bounds[endpoint][index] += sum(item['median'][1 + index] for item in slots)
    result.update(fabric=totals, mc_bounds=bounds, mc_only=exact)
    if not exact:
        result['reason'] = 'non-MC requests'
        return result
    times = prediction['exposed_us']
    sizes = [sum(totals[arm].values()) for arm in 'ST']
    result.update(peak_fraction=[amount / elapsed / (peak * 1000) for amount, elapsed in zip(sizes, times, strict=True)],
                  relative_to_stream=[amount / sum(prediction['stream'][arm].values())
                                      for amount, arm in zip(sizes, 'ST', strict=True)],
                  delta_bytes=sizes[1] - sizes[0], byte_ratio=sizes[1] / sizes[0], time_ratio=times[1] / times[0])
    return result


def dram_stats(rows):
    valid = [row for row in rows if 'peak_fraction' in row]
    result = dict(n=len(rows), exact=len(valid), refused=dict(Counter(row['reason'] for row in rows if 'reason' in row)))
    if valid:
        for field in ('peak_fraction', 'relative_to_stream'):
            result[field] = [summary([row[field][index] for row in valid]) for index in (0, 1)]
        for field in ('byte_ratio', 'time_ratio', 'delta_bytes'):
            result[field] = summary([row[field] for row in valid])
        result['criteria'] = dict(count=len(valid) >= 15, both_rates=min(slot[1] for slot in result['peak_fraction']) >= .7,
                                  traffic=abs(result['byte_ratio'][1] - 1) <= .1)
        result['supported'] = all(result['criteria'].values())
    return result


def dram(read, write):
    record, jobs = sources('dram')
    audits, passes = {}, {}
    for mode, run in [('read', read), ('write', write)]:
        audits[mode], passes[mode] = dram_pass(run, mode, jobs)
    rows = {case: dram_body(record['predicted_delta'][case], {mode: results[case] for mode, results in passes.items()},
                           record['dram_gbs']) for case in jobs}
    stats = {name: dram_stats([row for row in rows.values() if row['primary'] == primary])
             for primary, name in [(True, 'skinny'), (False, 'other')]}
    return record, audits, rows, stats


def reading(item, event, control):
    require(0 < event < 1e10, 'invalid event')
    reasons = [] if control['supported'] else ['instrument']
    values = {}
    if clock_read.raw_ok(item):
        values = meter.rates(dict(item, event_ns=event), control['offsets'])
        reasons.extend(gemm.classify(values, clock_read.FLOOR))
    else:
        reasons.append('waves' if sum(item['waves']) != item['groups'] * (item['width'] // 64) else 'counters')
    return dict(ghz=values.get('ghz'), duty=values.get('duty'), cycles=values.get('corrected_cycles'),
                refused=reasons, duration_ns=item['duration_ns'], event_ns=event, id=item['id'])


def ramp_case(directory, gpu, case, job, control):
    proof, rows, lines = clock_read.capture(directory, gpu, case, (job['command'] + '\n').encode('ascii'))
    trace.expect(lines, meter.DEVICE)
    grids = reader.witness(lines, job)
    tail = rows[-396:]
    require(len(tail) == 396 and len({item['kernel'] for item in tail}) == 1, 'missing ramp tail')
    meter.validate_order(tail)
    actual = [reader.geometry(item) for item in rows[:-396] if item['kernel'] == tail[0]['kernel']]
    require(actual == [grids[arm][0] for arm in 'SSTT' * 4], 'ramp gate geometry')
    blocks = []
    for block in range(6):
        pair = {}
        for slot in (0, 1):
            edit = slot ^ (block % 2)
            arm = 'ST'[edit]
            *header, delay, early, late = next(lines).split()
            require(header == ['RAMP', str(block), str(slot), str(edit), str(8 + 33 * (block + 1)), '0']
                    and int(delay) >= 50000, 'bad ramp transcript or short idle reset')
            start = (block * 2 + slot) * 33
            burst = tail[start:start + 33]
            require(all(reader.geometry(item) == grids[arm][0] for item in burst), 'ramp launch geometry')
            pair[arm] = dict(early=reading(burst[0], float(early), control), late=reading(burst[-1], float(late), control),
                             idle_us=int(delay), burst_us=(burst[-1]['end'] - burst[0]['start']) / 1000)
        blocks.append(pair)
    for arm in 'ST':
        trace.expect(lines, 'CALLS ' + arm + ' 206 0')
    trace.expect(lines, 'END ' + case)
    require(next(lines, None) is None and proof['status'] == 0, 'unexpected ramp text')
    return dict(gpu=gpu, receipt=sha((directory / f'{gpu}-{case}/receipt.json').read_bytes()), visits=blocks)


def ramp_body(row, prior):
    blocks = [block for block in row['visits'] if not any(block[arm][pos]['refused']
              for arm in 'ST' for pos in ('early', 'late'))]
    row['complete'] = len(blocks)
    if len(blocks) < 4:
        return row
    within = [median(log(block[arm]['late']['ghz'] / block[arm]['early']['ghz']) for block in blocks) for arm in 'ST']
    contrast = {pos: median(log(block['T'][pos]['ghz'] / block['S'][pos]['ghz']) for block in blocks)
                for pos in ('early', 'late')}
    before, after = prior['exposed_us']
    row.update(history_log=mean(within), arm_log=within, contrast=contrast, duration_log=log(after / before),
               fp_log=log(prior['arms']['T']['Fp'] / prior['arms']['S']['Fp']))
    return row


def effect(rows, seed, draws):
    if not rows:
        return None
    values = np.array([row['history_log'] for row in rows])
    distribution = np.median(np.random.default_rng(seed).choice(values, size=(draws, len(rows))), axis=1)
    interval = np.percentile(distribution, [2.5, 97.5]).tolist()
    correlations = {}
    for pos in ('early', 'late'):
        observed = [row['contrast'][pos] for row in rows]
        correlations[pos] = {}
        for key in ('duration_log', 'fp_log'):
            predictor = [row[key] for row in rows]
            value = spearmanr(observed, predictor)[0] if min(len(set(observed)), len(set(predictor))) > 1 else None
            correlations[pos][key] = float(value) if value is not None and isfinite(value) else None
    return dict(n=len(rows), median_log=float(np.median(values)), interval=interval, supported=interval[0] > 0,
                arms=[summary([row['arm_log'][index] for row in rows]) for index in (0, 1)], spearman=correlations)


def ramp(run):
    record, jobs = sources('ramp')
    directory, audit, devices = receipt(run, 'ramp', jobs)
    require((directory / 'pmc.yaml').read_text() == clock_run.SCHEMA, 'counter schema drift')
    controls = {gpu: clock_read.calibrate(directory, gpu) for gpu in audit['start']['gpus']}
    audit['control'] = {gpu: {key: item for key, item in control.items() if key != 'records'}
                        for gpu, control in controls.items()}
    rows = {case: ramp_body(ramp_case(directory, gpu, case, jobs[case], controls[gpu]), record['predicted_delta'][case])
            for case, gpu in devices.items()}
    all_visits = [visit[arm][pos] for row in rows.values() for visit in row['visits'] for arm in 'ST'
                  for pos in ('early', 'late')]
    stats = dict(n=len(rows), blocks=dict(Counter(row['complete'] for row in rows.values())), dispatches=len(all_visits),
                 failed=sum(bool(slot['refused']) for slot in all_visits),
                 reasons=dict(Counter(reason for slot in all_visits for reason in slot['refused'])))
    for name, minimum in [('primary', 4), ('sensitivity', 6)]:
        stats[name] = effect([row for row in rows.values() if row['complete'] >= minimum], record['seed'], record['draws'])
    return record, {'ramp': audit}, rows, stats


def replay_export():
    evidence = parse((ROOT / 'graph/edits/codex-add11-ramp.json').read_bytes())
    source = evidence['evidence']
    spec = source['bootstrap']
    raw = (ROOT / source['rows']).read_bytes()
    samples = [parse(line) for line in raw.splitlines()]
    rows = {row['case']: row for row in samples}
    order = spec['case_order']
    require(sha(raw) == source['sha256'] and sha(compact(order)) == spec['sha256'] and
            len(samples) == len(order) == len(rows) and set(order) == rows.keys(), 'bootstrap order or rows')
    forecast = parse(verified(p4_run.paths('ramp')[0], PIN))
    result = {}
    for name, minimum in [('primary', 4), ('sensitivity', 6)]:
        selection = [rows[case] for case in order if rows[case]['complete'] >= minimum]
        estimate = effect(selection, forecast['seed'], forecast['draws'])
        require(estimate == evidence['measured_delta'][name], 'bootstrap drift: ' + name)
        result[name] = estimate['interval']
    return result


def save(label, result, write):
    record, audits, rows, stats = result
    source, _ = p4_run.paths(label)
    path = p4_run.OUT / f'{label}-observed.jsonl'
    data = b''.join(compact(dict(case=case, **row)) for case, row in sorted(rows.items()))
    output = {key: record[key] for key in ('regime', 'ops', 'nodes', 'edges', 'path', 'structural_changes', 'caveat')}
    output.update(schema='add11/p4-result/1', deployment=False, predicted_delta=dict(pin=PIN, file=source.name,
                  sha256=sha(verified(source, PIN))), measured_delta=stats,
                  evidence=dict(runs=audits, rows=path.relative_to(ROOT).as_posix(), sha256=sha(data),
                                method='tools/add11/p4_score.py:' + label, contract=record['evidence']))
    if label == 'ramp':
        order = list(rows)
        output['evidence']['bootstrap'] = dict(case_order=order, sha256=sha(compact(order)),
                                               recipe='tools/add11/p4_score.py:replay_export; filter after ordering')
    require(len(data) < 5_000_000, 'store per-case record privately')
    publish(path, data, write)
    publish(ROOT / f'graph/edits/codex-add11-{label}.json', compact(output), write)
    print(label, len(rows), 'bytes', len(data), stats.get('skinny', stats.get('primary')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('read_run')
    parser.add_argument('write_run')
    parser.add_argument('ramp_run')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    save('dram', dram(args.read_run, args.write_run), args.write)
    save('ramp', ramp(args.ramp_run), args.write)
