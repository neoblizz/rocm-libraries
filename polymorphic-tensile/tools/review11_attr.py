#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_attr.py ATTR_REV EVAL_REV [--t27|--t34 [--runs] | [--t19] [--clocks] [PANEL ...]]."""

from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta
import gzip
import json
from math import isclose, log, log1p
from pathlib import Path
from statistics import mean, median
import sys

from review9_clock import blob, git, require, sha


def span(meta):
    return datetime.fromisoformat(meta['start']['started']), datetime.fromisoformat(meta['end']['ended'])


def widths(controls, kind):
    require(len(controls) == 8, 'lane calibration coverage')
    for control in controls.values():
        ratios = []
        for sample in control['copy_controls']:
            counts = sample['counts']
            if kind == 'R':
                total, wide, narrow = counts[4:7]
                require(wide + narrow <= total, 'read widths')
                volume = 64 * (total + wide) - 32 * narrow
            else:
                total, wide = counts[6:8]
                require(kind == 'W' and wide <= total, 'write widths')
                volume = 32 * (total + wide)
            ratios.append(volume / sample['size'])
        require(len(ratios) == 4 and ratios == control['bytes_over_copy'] and
                control['bytes_ok'] == all(.95 <= ratio <= 1.05 for ratio in ratios), 'copy calibration')


def byte_ranks(revision, panel, plan):
    from scipy.stats import spearmanr

    prefix = 'graph/attr11/t19/' + panel.lower()
    observed = {row['case']: log1p(row['observed'] / 100) for row in map(json.loads, blob(
        plan['evidence']['reveal'], 'graph/eval11/l8-labels.jsonl').splitlines()) if row['ga'] == 2}
    prices = {row['case']: row for row in map(json.loads, blob(revision, plan['path']).splitlines())}
    values = defaultdict(dict)
    for kind in ('r', 'w'):
        for row in map(json.loads, blob(revision, prefix + '-' + kind + '.jsonl').splitlines()):
            if row['invalid'] or row['sizes'] is None:
                continue
            case, sizes = row['case'], row['sizes']
            require(set(sizes) == {'S', 'T', 'Tp'}, 'L8A post')
            scale = 512 / prices[case]['padded']
            values[kind][case] = (sizes['T'] - sizes['S']) * scale
            values[kind + 'post'][case] = sizes['Tp'] * scale
    for case in values['r'].keys() & values['w'].keys():
        values['joint'][case] = sum(values[key][case] for key in ('r', 'rpost', 'w', 'wpost'))
    for key, cases in values.items():
        residuals = [[observed[case] - log1p(prices[case]['delta_pct'][method] / 100) for case in cases]
                     for method in ('F0', 'F2+GA3')]
        print(panel, key, len(cases), 'byte ranks F0, F2+GA3',
              [spearmanr(list(cases.values()), residual).statistic for residual in residuals])


def ranks(revision, panel, plan, rows, components):
    import numpy as np
    from scipy.stats import rankdata

    raw = blob(revision, plan['path'])
    require(sha(raw) == plan['sha256'], 'prediction hash')
    predicted = {row['case']: row for row in map(json.loads, raw.splitlines())}
    reveal = plan['evidence']['reveal']
    prefix = 'graph/eval11/' + plan['panel'].lower() + '-'
    labels = {row['case']: row for row in map(json.loads, blob(reveal, prefix + 'labels.jsonl').splitlines())
              if row['ga'] == 2}
    prices = json.loads(blob(reveal, prefix + 'release.json'))['rows']
    require(labels.keys() == predicted.keys() == {row['case'] for row in rows}, 'GA2 release')
    values = []
    for row in sorted(rows, key=lambda item: item['case']):
        case = row['case']
        require(all(prices[case][key] == value for key, value in predicted[case]['delta_pct'].items()), 'refit')
        if row['invalid']:
            require('change' not in row, 'invalid counter used')
            continue
        observed = log1p(labels[case]['observed'] / 100)
        values.append([*(row['change'][index] * 1e6 / predicted[case]['padded'] for index in (0, 3)),
                       *(observed - log1p(prices[case][method] / 100) for method in ('F0', 'F2+GA3')),
                       *(value * 1e6 / predicted[case]['padded'] for value in components[case])])

    def estimates(sample):
        ranks = rankdata(sample, axis=-2)
        ranks -= ranks.mean(axis=-2, keepdims=True)
        ranks /= np.linalg.norm(ranks, axis=-2, keepdims=True)
        total, main, alt = (np.sum(ranks[..., left] * ranks[..., right], axis=-1)
                            for left, right in ((0, 2), (1, 2), (0, 3)))
        return np.stack([total, main, alt, total - main, total - alt], axis=-1)

    primary = json.loads(blob(revision, 'graph/attr11/t19/' + panel.lower() + '-ranks.json'))['primary']
    require(primary['n'] == len(values) and primary['draws'] == 10000 and primary['seed'] == 11114, 'design')
    data = np.asarray(values)
    require(len(components) == len(data), 'GA2 component support')
    print(panel, 'post hoc F0 ranks full, main read, main R+W, main write, helper R+W',
          correlate(data[:, [2, 0, 1, 4, 5, 6]]))
    generator = np.random.default_rng(11114)
    sample = np.concatenate([estimates(data[generator.integers(len(data), size=(100, len(data))), :4])
                             for _ in range(100)])
    names = ('total_F0', 'main_read_F0', 'total_F2+GA3', 'total_minus_main', 'F0_minus_F2+GA3')
    for name, point, draws in zip(names, estimates(data[:, :4]), sample.T, strict=True):
        report = primary['measures'][name]
        finite = draws[np.isfinite(draws)]
        interval = np.quantile(finite, [.025, .975])
        require(len(finite) == report['draws'] and abs(report['estimate'] - point) < 1e-10 and
                np.allclose(interval, report['interval95'], rtol=0, atol=1e-10), name)
        print(panel, len(values), name, point, interval)


def raw_visits(data, record, job, wave_errors=None):
    from review10_gate import opening

    case = record['case']
    folder = data / 'runs' / record['run'] / 'result' / f"{record['gpu']}-{case}"
    raw = (folder / 'receipt.json').read_bytes()
    receipt = json.loads(raw)
    require(sha(raw) == record['receipt'] and receipt['case'] == case and receipt['status'] == 0 and
            receipt['input_sha256'] == sha((job['command'] + '\n').encode()), 'counter input')
    for name in ('pmc.gz', 'stdout'):
        require(sha((folder / name).read_bytes()) == receipt['hashes'][name], 'counter digest')
    lines = iter((folder / 'stdout').read_text().splitlines())
    require(next(lines).startswith('DEVICE gfx942 304 ') and opening(lines, case, job) == job['gates'] and
            next(lines) == 'PAIR ST', 'profile launch')
    packets = [line.split() for line in (folder / 'stdout').read_text().splitlines() if line.startswith('PACK ')]
    grids = {packet[1] + 'p' * int(packet[2]): tuple(map(int, packet[-2:])) for packet in packets}
    dispatch = defaultdict(dict)
    with gzip.open(folder / 'pmc.gz', 'rt') as source:
        for row in csv.DictReader(source):
            item = dispatch[int(row['Dispatch_Id'])]
            duration = int(row['End_Timestamp']) - int(row['Start_Timestamp'])
            geometry = int(row['Grid_Size']), int(row['Workgroup_Size'])
            require(item.setdefault('duration', duration) == duration > 0 and
                    item.setdefault('geometry', geometry) == geometry and row['Counter_Name'] not in item, 'dispatch')
            item[row['Counter_Name']] = float(row['Counter_Value'])
    if record['run'].startswith('L15'):
        require(set(grids) == ({'S', 'T', 'Sp'} if job['kind'] == 'parallel' else {'S', 'T'}), 'SK helper')
    else:
        require(set(grids) in ({'S', 'T'}, {'S', 'T', 'Tp'}), 'unexpected helper')
    tail = iter(dispatch[index] for index in sorted(dispatch)[-30 * len(grids):])
    for block in range(6):
        visit = {}
        for slot, arm in enumerate('TS' if block % 2 else 'ST'):
            calls = 13 + 5 * block
            stages = [stage for stage in (arm, arm + 'p') if stage in grids]
            require(next(lines) == f'COUNT {block} {slot} {int(arm == "T")} {calls} {calls * (len(stages) - 1)}', case)
            for trial in range(5):
                for stage in stages:
                    item = next(tail)
                    groups, width = grids[stage]
                    require(item['geometry'] == (groups * width, width), 'counter grid')
                    if trial == 4:
                        waves = item['SQ_WAVES_sum'] if 'SQ_WAVES_sum' in item else sum(item[f'PT_W_{index}'] for index in range(8))
                        if waves * 64 != groups * width:
                            require(wave_errors is not None, 'wave count')
                            wave_errors.append([block, arm, int(stage != arm), waves, groups * width // 64])
                        visit[stage] = item
        yield visit
    calls = [f'CALLS {arm} 38 {38 if arm + "p" in grids else 0}' for arm in 'ST']
    require(list(lines) == [*calls, 'END ' + case], 'counter tail')


def clock_sample(item, control):
    """Return raw-count validity, clock flags and (only on support) corrected GHz."""
    totals, active, waves = [[item[f'PT_{key}_{index}'] for index in range(8)] for key in 'GBW']
    work = item['PT_DUTY']
    flags = [] if control['supported'] else ['instrument']
    if 64 * sum(waves) != item['geometry'][0]:
        flags.append('waves')
    elif work <= 0 or any(total <= 0 or not 0 <= busy <= total for total, busy in zip(totals, active)):
        flags.append('counters')
    if flags:
        return False, flags, None
    adjusted = [total - bias for total, bias in zip(totals, control['offsets'], strict=True)]
    cycles = mean(adjusted)
    rate = cycles / item['duration']
    if min(adjusted) <= 0:
        flags.append('window')
    if cycles < 262144:
        flags.append('duration')
    if not 1.05 <= rate <= 2.31:
        flags.append('range')
    if cycles <= 0 or work / (304 * cycles) > 1.05:
        flags.append('duty')
    return True, flags, None if flags else rate


def with_helper(visit, arm, field):
    return visit[arm][field] + visit.get(arm + 'p', {}).get(field, 0)


def visit_costs(visit, samples):
    before, after = (visit[arm]['duration'] for arm in 'ST')
    main = log(after / before)
    work = log(visit['T']['PT_DUTY'] / visit['S']['PT_DUTY'])
    total = log(with_helper(visit, 'T', 'duration') / with_helper(visit, 'S', 'duration'))
    costs = dict(main=main, work=work, full=total, post=total - main)
    yield 'bill', dict(costs, service=main - work)
    if all(samples[arm][2] is not None for arm in 'ST'):
        clock = log(samples['S'][2] / samples['T'][2])
        yield 'split', dict(costs, clock=clock, duty=main - work - clock)


def clock_selection(report, members, labels, forecasts):
    """Compare pre-existing unprofiled outcomes inside and outside the paired clock sample."""
    for scope, paired in [('paired', True), ('unpaired', False)]:
        cases = [row['case'] for row in members if (row['paired'] >= 4) == paired]
        times = report['clock']['first_us'][scope]
        require(len(times) == 2, 'first pass endpoints')
        if not cases:
            require(times == [None, None], 'empty first pass')
            continue
        for index, value in enumerate(times):
            actual = median(labels[case]['first']['median_us'][index] for case in cases)
            require(isclose(actual, value, abs_tol=1e-12), 'first pass clock selection')
        if report['dtype'] != 'all':
            continue
        outcomes = [log1p(labels[case]['observed'] / 100) for case in cases]
        errors = {method: round(median(abs(outcome - log1p(forecasts[case]['delta_pct'][method] / 100))
                                       for case, outcome in zip(cases, outcomes, strict=True)), 5)
                  for method in forecasts[cases[0]]['delta_pct']}
        print(report['panel'], report['cell'], scope, len(cases), 'first us', [round(value, 2) for value in times],
              'observed median log ratio', round(median(outcomes), 5), 'time errors', errors)


def paired_report(revision, panel, plan, rows):
    """Check pooled endpoint error separately from within-body change on identical support."""
    raw = blob(revision, plan['path'])
    require(sha(raw) == plan['sha256'], 'clock forecast')
    forecasts = {row['case']: row for row in map(json.loads, raw.splitlines())}
    evidence = plan['evidence']
    prefix = 'graph/eval11/' + plan.get('panel', panel).lower() + '-'
    raw = blob(evidence['reveal'], prefix + 'release.json')
    require(sha(raw) == evidence['hashes']['release.json'], 'clock release hash')
    prices = json.loads(raw)['rows']
    require(all(prices[case][key] == value for case, forecast in forecasts.items()
                for key, value in forecast['delta_pct'].items()), 'clock selection price drift')
    raw = blob(evidence['reveal'], prefix + 'labels.jsonl')
    require(sha(raw) == evidence['hashes']['labels.jsonl'], 'clock label hash')
    labels = {row['case']: row for row in map(json.loads, raw.splitlines()) if 'ga' not in plan or row['ga'] == plan['ga']}
    require(labels.keys() == forecasts.keys() == {row['case'] for row in rows}, 'clock label coverage')
    groups = defaultdict(list)
    for row in sorted(rows, key=lambda item: item['case']):
        forecast = forecasts[row['case']]
        label = labels[row['case']]
        require((forecast['ga'], forecast['natural']) == (label['ga'], label['natural']), 'clock direction')
        cell = f"GA{forecast['ga']}/" + ('add' if forecast['natural'] == 1 else 'remove')
        for dtype in ('all', forecast['dtype']):
            groups[cell, dtype].append(row)
    path = plan['path'].removesuffix('-predicted.jsonl') + '-clocks.jsonl'
    for report in map(json.loads, blob(revision, path).splitlines()):
        cell, dtype = report['cell'], report['dtype']
        members = groups.pop((cell, dtype))
        require(len(members) == report['bodies'], 'clock cell')
        clock_selection(report, members, labels, forecasts)
        for key, threshold in [('primary', 4), ('all_six', 6)]:
            pairs = [row for row in members if row['paired'] >= threshold]
            results = report['clock'][key]['pair']
            cases = [row['case'] for row in pairs]
            digest = sha((json.dumps(cases, separators=(',', ':')) + '\n').encode())
            require(digest == results['cases_sha256'] and len(pairs) == results['n'], 'paired support')
            methods = {'nominal', *forecasts[members[0]['case']]['arms']['S']['ghz']}
            require(methods == results['methods'].keys(), 'clock methods')
            errors = {}
            for method, stats in results['methods'].items():
                levels, changes = [], []
                for row in pairs:
                    arms = forecasts[row['case']]['arms']
                    gaps = [log(row['pair'][arm] / (2.1 if method == 'nominal' else arms[arm]['ghz'][method]))
                            for arm in 'ST']
                    levels.extend(map(abs, gaps))
                    changes.append(abs(gaps[1] - gaps[0]))
                for metric, values in [('both', levels), ('change', changes)]:
                    value = stats[metric]['abs_gap']
                    require(stats[metric]['n'] == len(values) and
                            (isclose(median(values), value, abs_tol=1e-12) if values else value is None),
                            f'{panel} {cell} {dtype} {key} {method} {metric}')
                if pairs:
                    errors[method] = (round(median(levels), 5), round(median(changes), 5))
            if dtype == 'all' or (len(members) != plan['groups'][cell] and key == 'primary'):
                print(panel, cell, dtype, key, len(pairs), 'level/change absolute log errors', errors)
    require(not groups, 'missing clock stratum')


def clock_controls(result, gpus):
    from ga3_10.clock_read import calibrate

    controls = {}
    for gpu in gpus:
        digest = sha((result / f'{gpu}-control/receipt.json').read_bytes())
        try:
            reading = calibrate(result, gpu)
            reading.pop('records')
        except ValueError as error:
            if str(error) not in ('invalid offset control or busy counts', 'invalid control counters'):
                raise
            reading = dict(supported=False, refused=str(error))
        controls[str(gpu)] = dict(reading, receipt=digest)
    return controls


def partial_clocks(data, row, jobs, assigned):
    """Check each committed range before the panel-level C table is available."""
    name = row['run']
    result = data / 'runs' / name / 'result'
    remaining = set(assigned)
    counts = Counter()
    for receipt in result.glob('*/receipt.json'):
        gpu, case = receipt.parent.name.split('-', 1)
        control = row['controls'][gpu]
        if case == 'control':
            continue
        require(case in remaining, 'unexpected or repeated case: ' + case)
        remaining.remove(case)
        record = dict(case=case, run=name, gpu=int(gpu), receipt=sha(receipt.read_bytes()))
        errors = []
        valid = paired = 0
        for visit in raw_visits(data, record, jobs[case], errors):
            samples = {stage: clock_sample(item, control) for stage, item in visit.items()}
            valid += all(sample[0] for sample in samples.values())
            paired += all(samples[arm][2] is not None for arm in 'ST')
        counts.update(wave=bool(errors), bill=valid >= 4, paired=paired >= 4)
    require(not remaining and counts['wave'] == row['invalid'], 'incomplete C range: ' + name)
    print(name, 'partial C', len(assigned), dict(counts))


def clock_support(data, panel, rows, jobs, runs):
    """Replay visit intersections rather than inferring paired support from two arm counts."""
    controls = {row['run']: row['controls'] for row in runs if 'controls' in row}
    counts = Counter()
    for row in rows:
        case = row['case']
        control = controls[row['run']][str(row['gpu'])]
        errors, pairs = [], []
        costs = defaultdict(list)
        rates, refused = defaultdict(list), defaultdict(Counter)
        valid = both = 0
        for visit in raw_visits(data, row, jobs[case], errors):
            samples = {stage: clock_sample(item, control) for stage, item in visit.items()}
            complete = all(sample[0] for sample in samples.values())
            valid += complete
            if complete:
                for key, terms in visit_costs(visit, samples):
                    costs[key].append(terms)
            for stage, (_, flags, rate) in samples.items():
                refused[stage].update(flags)
                if rate is not None:
                    item = visit[stage]
                    total = sum(item[f'PT_G_{index}'] for index in range(8))
                    active = sum(item[f'PT_B_{index}'] for index in range(8))
                    rates[stage].append(dict(ghz=rate, raw=total / (8 * item['duration']), gui=active / total,
                                             duty=item['PT_DUTY'] / (304 * rate * item['duration'])))
            if all(samples[arm][2] is not None for arm in 'ST'):
                pairs.append({arm: samples[arm][2] for arm in 'ST'})
                both += complete
        require(errors == row['invalid'] and dict(refused) == row['refused'], 'clock refusals: ' + case)
        require((valid, len(pairs), both) == (row['valid'], row['paired'], row['both']), 'clock support: ' + case)
        for stage in refused:
            values = rates[stage]
            fields = {'ghz', 'raw', 'gui', 'duty'} if len(values) >= 4 else set()
            require(len(values) == row[stage]['n'] and row[stage].keys() == fields | {'n'}, case)
            if len(values) >= 4:
                require(all(isclose(median(sample[key] for sample in values), row[stage][key], rel_tol=1e-12)
                            for key in fields), 'endpoint clock: ' + case)
                counts[stage] += 1
        require(('pair' in row) == (len(pairs) >= 4) and ('split' in row) == (both >= 4)
                and ('bill' in row) == (valid >= 4), 'clock field support: ' + case)
        for key in ('bill', 'split'):
            if key in row:
                require(row[key].keys() == costs[key][0].keys() and all(
                    isclose(value, mean(terms[field] for terms in costs[key]), abs_tol=1e-12)
                    for field, value in row[key].items()), 'profile ' + key + ': ' + case)
        if len(pairs) >= 4:
            require(all(isclose(median(pair[arm] for pair in pairs), row['pair'][arm], rel_tol=1e-12)
                        for arm in 'ST'), 'paired clock: ' + case)
        counts.update(paired=len(pairs) >= 4, split=both >= 4, bill=valid >= 4,
                      disjoint=min(len(rates[arm]) for arm in 'ST') >= 4 > len(pairs))
    print(panel, 'clock support', len(rows), dict(counts), flush=True)


def traffic_sizes(visits, kind, errors, calibrated):
    sizes = defaultdict(list)
    for block, visit in enumerate(visits):
        for arm, item in visit.items():
            if kind == 'R':
                total, wide, narrow = (item[key] for key in ('TCC_EA0_RDREQ_sum', 'TCC_BUBBLE_sum',
                                                             'TCC_EA0_RDREQ_32B_sum'))
                volume = 64 * (total + wide) - 32 * narrow
            else:
                total, wide, narrow = item['TCC_EA0_WRREQ_sum'], item['TCC_EA0_WRREQ_64B_sum'], 0
                volume = 32 * (total + wide)
            if wide + narrow > total:
                errors.append([block, arm, 'size'])
            sizes[arm].append(volume)
    if calibrated and not errors:
        return {arm: median(values) for arm, values in sizes.items()}


def check_traffic(data, panel, kind, plan, rows, jobs, runs, metrics):
    """Rebuild the complete record, including the edit-side GA2 conversion if present."""
    controls = {run['run']: run['controls'] for run in runs if 'controls' in run}
    stages = {'S', 'T', 'Tp'} if plan['ga'] == 2 else {'S', 'T'}
    counts = Counter()
    components = {}
    for row in rows:
        case = row['case']
        lane = controls[row['run']][str(row['gpu'])]
        errors = []
        visits = list(raw_visits(data, row, jobs[case], errors))
        require(all(visit.keys() == stages for visit in visits), 'traffic stages: ' + case)
        terms = traffic_terms(visits, kind, metrics, errors, lane['bytes_ok'])
        identity = {key: row[key] for key in ('run', 'gpu', 'case', 'receipt')}
        require(row == identity | terms, 'traffic record: ' + case)
        counts['wave'] += any(flag[-1] != 'size' for flag in errors)
        counts['size'] += any(flag[-1] == 'size' for flag in errors)
        counts['valid'] += not errors
        counts['calibrated'] += terms.get('sizes') is not None
        if not errors and kind == 'R' and plan['ga'] == 2:
            reads, writes = 'TCC_EA0_RDREQ_sum', 'TCC_EA0_WRREQ_sum'
            changes = []
            for visit in visits:
                main_write = visit['T'][writes] - visit['S'][writes]
                main = visit['T'][reads] - visit['S'][reads] + main_write
                helper = visit['Tp'][reads] + visit['Tp'][writes]
                changes.append((main, main_write, helper))
            components[case] = tuple(map(median, zip(*changes, strict=True)))
    print(panel, kind, 'raw', len(rows), dict(counts), flush=True)
    return components


def correlate(values):
    import numpy as np
    from scipy.stats import rankdata

    ranks = rankdata(values, axis=-2)
    ranks -= ranks.mean(axis=-2, keepdims=True)
    ranks /= np.linalg.norm(ranks, axis=-2, keepdims=True)
    return np.sum(ranks[..., :1] * ranks[..., 1:], axis=-2)


def ga3_support(plan, predictions, reads, steps, traffic):
    """Derive the expected strata independently of both published tables."""
    supported = defaultdict(list)
    expected = Counter()
    for case, forecast in sorted(predictions.items()):
        cell = 'GA3/add' if forecast['natural'] == 1 else 'GA3/remove'
        for dtype in ('all', forecast['dtype']):
            expected[cell, dtype] += 1
            if not reads[case]['invalid']:
                supported[cell, dtype].append(case)
    for step, report in zip(steps, traffic, strict=True):
        key = report['cell'], report['dtype']
        require(key in expected and step['panel'] == report['panel'] == plan['panel']
                and (step['cell'], step['dtype']) == key, 'unexpected GA3 stratum')
        require(step['bodies'] == report['bodies'] == expected.pop(key), 'GA3 stratum population')
        cases = supported[key]
        digest = sha((json.dumps(cases, separators=(',', ':')) + '\n').encode())
        stats = report['traffic']
        require(step['cases_sha256'] == stats['cases_sha256'] == digest and step['n'] == stats['n'] == len(cases),
                'GA3 R support')
        ranks = stats['requests']['ea_total'].get('rho', {})
        require(all(step['methods'][method]['rho_total_ea'] == ranks.get(method) for method in ('F0', 'Fp', 'F2+GA3')),
                'GA3 step rank')
    require(not expected, 'missing GA3 strata')


def ga3_ranks(revision, panel, plan, rows):
    """Replay no-helper request changes; intervals are reviewer sensitivities, not new primaries."""
    import numpy as np
    from scipy.stats import spearmanr

    forecast = blob(revision, plan['path'])
    require(sha(forecast) == plan['sha256'], 'GA3 forecast digest')
    predictions = {row['case']: row for row in map(json.loads, forecast.splitlines())}
    reveal = plan['evidence']['reveal']
    prefix = 'graph/eval11/' + plan['panel'].lower() + '-'
    prices = json.loads(blob(reveal, prefix + 'release.json'))['rows']
    labels = {row['case']: row for row in map(json.loads, blob(reveal, prefix + 'labels.jsonl').splitlines())
              if row['ga'] == 3}
    require(labels.keys() == predictions.keys() == {row['case'] for row in rows}, 'GA3 coverage')
    path = 'graph/attr11/t19/' + panel.lower()
    writes = {row['case']: row for row in map(json.loads, blob(revision, path + '-w.jsonl').splitlines())}
    require(writes.keys() == labels.keys(), 'GA3 write coverage')
    cells, joint = defaultdict(list), defaultdict(list)
    simultaneous = defaultdict(Counter)
    for row in sorted(rows, key=lambda item: item['case']):
        case = row['case']
        prediction = predictions[case]
        require(all(prices[case][key] == value for key, value in prediction['delta_pct'].items()), 'GA3 refit')
        write = writes[case]
        if row['invalid']:
            continue
        delta = row['change'][0]
        label = labels[case]
        cell = 'GA3/add' if label['natural'] == 1 else 'GA3/remove'
        observed = log1p(label['observed'] / 100)
        cells[cell].append([delta * 1e6 / prediction['padded'],
                            *(observed - log1p(prices[case][method] / 100) for method in ('F0', 'F2+GA3'))])
        if not write['invalid'] and row['sizes'] and write['sizes']:
            volume = sum((record['sizes']['T'] * 512 / prediction['padded'] -
                          record['sizes']['S'] * 512 / prediction['padded']) for record in (row, write))
            joint[cell].append([volume, *cells[cell][-1]])
            before, after = [write['counts'][arm][4:6] for arm in 'ST']
            if volume > 0 and delta > 0 and row['change'][2] < 0 and after[0] * sum(before) < before[0] * sum(after):
                simultaneous[cell][prediction['dtype']] += 1

    traffic = list(map(json.loads, blob(revision, path + '-traffic.jsonl').splitlines()))
    steps = map(json.loads, blob(revision, path + '-steps.jsonl').splitlines())
    ga3_support(plan, predictions, {row['case']: row for row in rows}, steps, traffic)
    reports = {row['cell']: row for row in traffic if row['dtype'] == 'all'}
    require(cells.keys() == reports.keys() == plan['groups'].keys(), 'GA3 directions')
    for cell, values in cells.items():
        stats = reports[cell]['traffic']['requests']['ea_total']
        sample = np.asarray(values)
        points = correlate(sample)
        require(stats['n'] == len(values) and np.allclose(points, [stats['rho'][key] for key in ('F0', 'F2+GA3')],
                                                         rtol=0, atol=1e-10), 'GA3 rank')
        rng = np.random.default_rng(11114)
        draws = np.concatenate([correlate(sample[rng.integers(len(values), size=(100, len(values)))])
                                for _ in range(100)])
        print(panel, cell, len(values), 'EA ranks F0, F2+GA3', points, 'post hoc 95%',
              np.nanquantile(draws, [.025, .975], axis=0), 'defined', np.isfinite(draws).sum(axis=0))
        paired = np.asarray(joint[cell])
        byte_stats = reports[cell]['traffic']['change']['full_change']
        byte_rho = correlate(paired[:, [0, 2, 3]])
        require(byte_stats['n'] == len(paired) and np.allclose(byte_rho, [byte_stats['rho'][key]
                for key in ('F0', 'F2+GA3')], rtol=0, atol=1e-10), 'GA3 byte rank')
        print(panel, cell, 'joint', len(paired), 'requests', correlate(paired[:, 1:]), 'bytes', byte_rho,
              'request vs byte', spearmanr(*paired[:, :2].T).statistic)
        print(panel, cell, 'joint bytes and requests up, writes and hit fraction down', dict(simultaneous[cell]))


def float_wins(data, revision, plan, runs, clocks):
    labels = map(json.loads, blob(plan['evidence']['reveal'], 'graph/eval11/l8-labels.jsonl').splitlines())
    wins = {row['case'] for row in labels if row['ga'] == 2 and row['resolved'] and row['observed'] < 0}
    jobs = json.loads((data / 'L8A-jobs.json').read_bytes())['jobs']
    requests = {row['case']: row for row in map(json.loads, blob(revision, 'graph/attr11/t19/l8a-r.jsonl').splitlines())}
    controls = {row['run']: row['controls'] for row in runs if 'controls' in row}
    require(wins <= jobs.keys() and wins <= {row['case'] for row in clocks}, 'missing L8 gain')
    counts, savings = Counter(), []
    for record in clocks:
        case = record['case']
        if case not in wins:
            continue
        require(record['valid'] == 6 and record['both'] in (0, 6), 'changed L8 win support')
        control = controls[record['run']][str(record['gpu'])]
        terms = defaultdict(list)
        for visit in raw_visits(data, record, jobs[case]):
            before, after, post = (visit[stage] for stage in ('S', 'T', 'Tp'))
            terms['full'].append(log((after['duration'] + post['duration']) / before['duration']))
            terms['work'].append(log(after['PT_DUTY'] / before['PT_DUTY']))
            terms['main'].append(log(after['duration'] / before['duration']))
            terms['post'].append(terms['full'][-1] - terms['main'][-1])
            terms['service'].append(terms['main'][-1] - terms['work'][-1])
            if record['both']:
                rates = [mean(item[f'PT_G_{index}'] - offset for index, offset in enumerate(control['offsets'])) /
                         item['duration'] for item in (before, after)]
                terms['clock'].append(log(rates[0] / rates[1]))
                terms['duty'].append(terms['service'][-1] - terms['clock'][-1])
        for field, values in terms.items():
            key = 'split' if field in ('clock', 'duty') else 'bill'
            require(isclose(mean(values), record[key][field], abs_tol=1e-12), field)
        changes = [sum(sign * visit[stage][metric] for stage, sign in [('S', -1), ('T', 1), ('Tp', 1)]
                       for metric in ('TCC_EA0_RDREQ_sum', 'TCC_EA0_WRREQ_sum'))
                   for visit in raw_visits(data, requests[case], jobs[case])]
        require(median(changes) == requests[case]['change'][0], 'EA total')
        if mean(terms['full']) < 0:
            savings.append(mean(terms['work']))
            counts.update(ea_up=int(median(changes) > 0), work_down=int(mean(terms['work']) < 0),
                          service_down=int(mean(terms['service']) < 0), post_up=int(mean(terms['post']) > 0))
            if record['both']:
                counts.update(supported=1, clock_cost_up=int(mean(terms['clock']) > 0), duty_cost_down=int(mean(terms['duty']) < 0))
    print('L8 GA2 gains', len(wins), 'matching', len(savings), 'median work', median(savings), dict(counts))


def t27_costs(visits, control, price, label):
    """Use valid raw counts (not clock support) for the additive log bill."""
    before, after = [price['arms'][arm] for arm in 'ST']
    model = log(after['total'] / before['total'])
    main_model = log(after['total'] / (before['total'] - before['post']))
    observed = log1p(label['observed'] / 100)
    original_ns = 1000 * label['first']['median_us'][1]
    paired, target = [], []
    for visit in visits:
        valid = {key for key, item in visit.items() if clock_sample(item, control)[0]}
        source, edit = visit['S'], visit['T']
        if 'T' in valid:
            work_per_group = edit['PT_DUTY'] / after['grid']
            tile = log(after['tile'] / work_per_group)
            service = log(work_per_group / (2.1 * edit['duration']))
            profile = log(edit['duration'] / original_ns)
            launch = log(after['total'] / after['tile'])
            require(isclose(launch + tile + service + profile, log(after['total'] / (2.1 * original_ns)),
                            abs_tol=1e-12), 'T endpoint decomposition')
            target.append((tile, service, profile, launch))
        if valid != visit.keys():
            continue
        main = log(edit['duration'] / source['duration'])
        work = log(edit['PT_DUTY'] / source['PT_DUTY'])
        post = -log1p(visit['Sp']['duration'] / source['duration']) if 'Sp' in visit else 0.
        primary = main - main_model
        helper = post - (model - main_model)
        profile = observed - main - post
        require(isclose(primary + helper + profile, observed - model, abs_tol=1e-12), 'paired decomposition')
        paired.append((primary, helper, primary - helper, profile, work, main - work))
    return {'paired': paired, 'T': target}


def t27_intervals(costs):
    import numpy as np

    for group, fields in [('paired', 'main post contrast profile work service'), ('T', 'tile service profile launch')]:
        values = [costs[case][group] for case in sorted(costs) if len(costs[case][group]) >= 4]
        bodies = np.array([np.mean(visits, axis=0) for visits in values])
        rng = np.random.default_rng(11114)
        draws = np.concatenate([bodies[rng.integers(len(bodies), size=(100, len(bodies)))].mean(axis=1)
                                for _ in range(100)])
        print(group, len(bodies), fields, 'means, 95%', bodies.mean(axis=0), np.quantile(draws, [.025, .975], axis=0))


def traffic_controls(result, metrics, kind):
    from add11.attribution import control

    controls = {}
    for gpu in range(8):
        lane = control(result, gpu, metrics)
        ratios = []
        for sample in lane['copy_controls']:
            item = dict(zip(metrics[1:], sample['counts'], strict=True))
            sizes = traffic_sizes([{'copy': item}], kind, [], True)
            require(sizes is not None, 'invalid copy counters')
            ratios.append(sizes['copy'] / sample['size'])
        controls[str(gpu)] = dict(lane, bytes_over_copy=ratios, bytes_ok=all(abs(value - 1) <= .05 for value in ratios))
    widths(controls, kind)
    return controls


def traffic_terms(visits, kind, metrics, errors, calibrated):
    sizes = traffic_sizes(visits, kind, errors, calibrated)
    if errors:
        return {'invalid': errors}
    counts = {stage: [median(visit[stage][key] for visit in visits) for key in metrics[1:]] for stage in visits[0]}
    result = dict(invalid=[], sizes=sizes, counts=counts)
    if kind == 'R':
        changes = []
        for visit in visits:
            def difference(key):
                return with_helper(visit, 'T', key) - with_helper(visit, 'S', key)

            reads = difference('TCC_EA0_RDREQ_sum')
            writes = difference('TCC_EA0_WRREQ_sum')
            main = visit['T']['TCC_EA0_RDREQ_sum'] - visit['S']['TCC_EA0_RDREQ_sum']
            changes.append((reads + writes, reads, writes, main, difference('TCP_TCC_READ_REQ_sum'),
                            difference('TCP_TCC_WRITE_REQ_sum')))
        result['change'] = list(map(median, zip(*changes, strict=True)))
    return result


def t27_ranks(reads, writes, prices, labels):
    import numpy as np

    require(reads.keys() == writes.keys() == prices.keys(), 'incomplete T27 traffic stratum')
    requests, volumes, hits = [], [], []
    for case in sorted(reads):
        read, write, price = reads[case], writes[case], prices[case]
        if not write['invalid']:
            before, after = [write['counts'][key][4:6] for key in 'ST']
            hits.append(after[0] / sum(after) - before[0] / sum(before))
        if read['invalid']:
            continue
        residual = log1p(labels[case]['observed'] / 100) - log1p(price['delta_pct']['F0'] / 100)
        requests.append([residual, *(read['change'][index] * 1e6 / price['padded'] for index in (0, 3, 1, 2))])
        if read['sizes'] and not write['invalid'] and write['sizes']:
            target = read['sizes']['T'] + write['sizes']['T']
            change = target - sum(level['S'] + level.get('Sp', 0) for level in (read['sizes'], write['sizes']))
            logical = -price['arms']['S']['partial_bytes']
            scale = 512 / price['padded']
            volumes.append([change, logical, change * scale, logical * scale, target * scale])

    values = np.asarray(requests)
    rng = np.random.default_rng(11114)
    draws = np.concatenate([correlate(values[rng.integers(len(values), size=(100, len(values))), :3])
                            for _ in range(100)])
    require(np.isfinite(draws).all(), 'undefined T27 draw')
    print('EA total, main reads, reads, writes', len(values), 'positive', (values[:, 1:] > 0).sum(axis=0),
          'negative', (values[:, 1:] < 0).sum(axis=0), 'median total', median(values[:, 1]))
    print('total, main rho', correlate(values[:, :3]), '95%', np.quantile(draws, [.025, .975], axis=0),
          'difference 95%', np.quantile(draws[:, 0] - draws[:, 1], [.025, .975]))
    print('hit fraction', len(hits), 'negative', sum(value < 0 for value in hits), 'median', median(hits))
    if volumes:
        sample = np.asarray(volumes)
        print('joint bytes', len(sample), 'positive', sum(sample[:, 0] > 0), 'medians', np.median(sample, axis=0),
              'rho raw, normalized', correlate(sample[:, :2]), correlate(sample[:, 2:4]))


def t27_published(revision, data, runs):
    """Verify the committed prefix separately from any later private captures."""
    prefix = f'graph/attr11/{data.name}/'
    if not git('ls-tree', revision, 'polymorphic-tensile/' + prefix + 'runs.jsonl', '--full-tree'):
        return {}, {}
    records = list(map(json.loads, blob(revision, prefix + 'runs.jsonl').splitlines()))
    require([item['run'] for item in records] == [folder.name for _, folder, _ in runs[:len(records)]]
            and not blob(revision, prefix + 'attempts.jsonl'), 'inspect T27 attempts or order')
    published, calibration, ledger = {}, {}, []
    for item in records:
        name = item['run']
        panel, kind, *_ = name.split('-')
        folder = data / 'runs' / name
        result = folder / 'result'
        meta = item['metadata']
        raw = (result / 'ledger.jsonl').read_bytes()
        require(sha(raw) == meta['ledger_sha256'] and sha((folder / 'worker.log').read_bytes()) == item['worker_sha256']
                and sha((result / 'use.jsonl').read_bytes()) == item['use_sha256'] and all(
                    json.loads((result / (key + '.json')).read_bytes()) == meta[key] for key in ('start', 'end')), name)
        ledger.extend(map(json.loads, raw.splitlines()))
        rows = list(map(json.loads, blob(revision, prefix + panel.lower() + '-' + kind.lower() + '.jsonl').splitlines()))
        jobs = json.loads((data / (panel + '-jobs.json')).read_bytes())
        require([row['case'] for row in rows] == jobs['order'] and all(row['run'] == name for row in rows)
                and sum(bool(row['invalid']) for row in rows) == item['invalid'], 'published jobs')
        for row in rows:
            receipt = result / f"{row['gpu']}-{row['case']}" / 'receipt.json'
            require(sha(receipt.read_bytes()) == row['receipt'], 'published receipt')
        if kind == 'C':
            clock_support(data, panel, rows, jobs['jobs'], records)
        else:
            calibration[name] = item['controls']
        published[name] = {row['case']: row for row in rows}
    events = map(json.loads, blob(revision, 'orchestration/ledger/ledger.jsonl').splitlines())
    require(ledger == [event for event in events if str(event.get('tranche', '')).startswith('attr11' + data.name + '-')],
            'T27 ledger mismatch')
    print(data.name, 'published passes', len(records), 'events', len(ledger))
    return published, calibration


def tree_budget(data, revision, plan, digest):
    pin = '5da92c0d2e7'
    name = 'graph/attr11/t34/budget.json'
    raw = blob(pin, name)
    registry = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    record = json.loads(raw)
    table = plan['predicted_delta']['L15T']
    require(blob(revision, name) == raw and sha(raw) == registry['polymorphic-tensile/' + name]['sha256']
            and record['contract'].startswith('12d1d27b330') and record['forecast_pin'].startswith('6f68f2f94d0')
            and record['forecast'] == digest and record['table'] == table and record['jobs'] == 264
            and record['secondary'] == plan['contract']['secondary'] and record['experiment'] == 'attr11t34'
            and record['schedule'] == [f'L15T-{kind}-0000-0088' for kind in 'CRW']
            and record['gpus'] == list(range(8)) and record['last_start_exclusive'] == '2026-12-18T04:33:00-08:00'
            and record['stop'] == '2026-12-18T04:39:00-08:00', 'T34 tree contract')
    prior = blob(pin, 'graph/attr11/t27/budget.json')
    require(sha(prior) == record['prior_seal'] and prior == blob('e3cd11acb7a', 'graph/attr11/t27/budget.json')
            and sha(blob(pin, table['path'])) == table['sha256'] == sha(blob(revision, table['path']))
            and sha((data / 'L15T-jobs.json').read_bytes()) == table['jobs_sha256']
            and (data / 'v1').samefile(data.parent / 't27/v1'), 'T34 input drift')
    for path, value in (plan['staged'] | json.loads(prior)['replacement'] | record['extra']).items():
        require(sha(blob(pin, path)) == value, path)
    print('T34 tree schedule', pin, sha(raw)[:12], table['bodies'], 'bodies')
    return pin, record


def t27_runs(data, revision, plan, digest, evaluator, tree=None):
    from ga3_10.clock_read import calibrate

    pin = 'e3cd11acb7a'
    path = 'graph/attr11/t27/budget.json'
    seal = blob(pin, path)
    amendment = json.loads(seal)
    registry = json.loads(blob(revision, 'orchestration/ledger/frozen.json'))
    require(seal == blob(revision, path) and sha(seal) == registry['polymorphic-tensile/' + path]['sha256']
            and amendment['forecast'] == digest and amendment['prior'] == plan['staged']['tools/attr11/run27.py'],
            'T27 runner seal')
    for name, expected in (plan['staged'] | amendment['replacement']).items():
        require(sha(blob(pin, name)) == expected, name)
    schedule = [f'L15P-{kind}-0000-0168' for kind in 'CRW']
    previous = datetime.fromisoformat('2026-12-18T02:45:25-08:00')
    if tree:
        pin, budget = tree
        schedule = budget['schedule']
        prior = json.loads(blob(revision, 'graph/attr11/t19/accounting.json'))['total']
        previous = datetime.fromisoformat(prior['ended'])
    tag = 'attr11' + data.name
    labels = {row['case']: row for row in map(json.loads, blob(evaluator, 'graph/eval11/l15-labels.jsonl').splitlines())}
    spent = timedelta()
    runs = []
    for folder in (data / 'runs').glob('L15*'):
        require((folder / 'status').read_text().strip() == '0', 'inspect failed attempt: ' + folder.name)
        start = json.loads((folder / 'result/start.json').read_bytes())
        runs.append((datetime.fromisoformat(start['started']), folder, start))
    require(0 < len(runs) <= len(schedule), 'T27 run count')
    runs.sort(key=lambda entry: entry[0])
    published, calibration = t27_published(revision, data, runs)
    traffic = {}
    for mode, (begin, folder, start) in zip(schedule, runs):
        result = folder / 'result'
        panel, kind, *_ = mode.split('-')
        spec = plan['predicted_delta'][panel]
        jobs = json.loads((data / (panel + '-jobs.json')).read_bytes())['jobs']
        end = json.loads((result / 'end.json').read_bytes())
        finish = datetime.fromisoformat(end['ended'])
        release = datetime.fromisoformat(json.loads((result / 'release.json').read_bytes())['started'])
        require(folder.name == mode + '-1' and start['mode'] == mode and start['commit'].startswith(pin)
                and start['experiment'] == tag and start['freeze'] == digest and not start['hold']
                and start['jobs_sha256'] == spec['jobs_sha256'] and start['jobs'] == len(jobs), mode)
        if tree:
            require(begin < datetime.fromisoformat(budget['last_start_exclusive']) and
                    finish <= datetime.fromisoformat(budget['stop']), 'T34 deadline')
        require(previous < begin < release < finish and finish - begin < timedelta(seconds=300)
                and spent <= timedelta(seconds=300), 'chronology or reserve: ' + mode)
        spent += finish - begin
        previous = finish
        require(spent <= timedelta(seconds=600) and start['rocm'] == '7.2.0' and start['gpus'] == list(range(8))
                and start['initial'] == end['codes'] == end['final'] == [0] * 8, 'budget or lanes')
        for point in (start['before'], end['after']):
            require(point['power_cap_w'] == [750] * 8 and point['clocks'] and point['skus'] == [point['sku']] * 8, mode)
        events = list(map(json.loads, (result / 'ledger.jsonl').read_bytes().splitlines()))
        for edge in ('timed-start', 'timed-exit'):
            records = [item for item in events if item['kind'] == edge]
            require(sorted(int(item['gpu']) for item in records) == start['gpus'], edge)
            for event in records:
                stamp = datetime.fromisoformat(event['time'])
                require(event['sha256'] == digest and event['commit'] == start['commit'] and
                        event['tranche'] == tag + '-' + mode and (begin <= stamp <= release if edge == 'timed-start'
                        else release <= stamp <= finish and event['returncode'] == 0), edge)
        metrics = plan['metrics'][kind]
        if kind == 'C':
            controls = {gpu: calibrate(result, gpu) for gpu in start['gpus']}
        else:
            controls = traffic_controls(result, metrics, kind)
            if folder.name in published:
                require(calibration[folder.name] == controls, 'T27 traffic controls')
            traffic[panel, kind] = {}
        prices = {row['case']: row for row in map(json.loads, blob(revision, spec['path']).splitlines())}
        costs = {}
        counts, seen = Counter(), set()
        for path in result.glob('*/receipt.json'):
            receipt = json.loads(path.read_bytes())
            case, gpu = receipt['case'], receipt['gpu']
            require(path.parent.name == f'{gpu}-{case}' and gpu in start['gpus'] and receipt['status'] == 0
                    and release <= datetime.fromisoformat(receipt['started']) < datetime.fromisoformat(receipt['ended'])
                    <= finish, 'out of window: ' + case)
            if case in ('control', 'launch', 'copy'):
                continue
            require(case not in seen and case in jobs, 'wrong job: ' + case)
            seen.add(case)
            record = dict(run=folder.name, gpu=gpu, case=case, receipt=sha(path.read_bytes()))
            errors = []
            visits = list(raw_visits(data, record, jobs[case], errors))
            counts['wave_flagged'] += bool(errors)
            if kind != 'C':
                computed = traffic_terms(visits, kind, metrics, errors, controls[str(gpu)]['bytes_ok'])
                traffic[panel, kind][case] = computed
                counts['size_flagged'] += any(error[-1] == 'size' for error in errors)
                counts['accepted'] += not errors
                counts['calibrated'] += computed.get('sizes') is not None
            if folder.name in published:
                row = published[folder.name][case]
                require(row['gpu'] == gpu and row['receipt'] == record['receipt'], 'T27 lane or digest')
                if kind != 'C':
                    require(row == record | computed, 'T27 traffic: ' + case)
            if kind == 'C':
                costs[case] = t27_costs(visits, controls[gpu], prices[case], labels[case])
                support = Counter()
                for visit in visits:
                    valid = {key for key, item in visit.items() if not clock_sample(item, controls[gpu])[1]}
                    support.update(valid)
                    support['pair'] += {'S', 'T'} <= valid
                counts.update(key for key, count in support.items() if count >= 4)
                counts['T_only'] += support['T'] >= 4 > support['pair']
        require(seen == jobs.keys(), 'partial stratum')
        print(mode, begin.isoformat(), (finish - begin).total_seconds(), 'cumulative', spent.total_seconds(),
              len(seen), dict(counts), flush=True)
        if costs:
            t27_intervals(costs)
        if kind == 'W':
            t27_ranks(traffic[panel, 'R'], traffic[panel, 'W'], prices, labels)
    print(data.name, 'completed passes', len(runs), 'of', len(schedule))


def check_t27(revision, evaluator, runs=False, tree_only=False):
    data = Path.home() / 'pt-data/codex-attr11/t27'
    path = 'graph/edits/codex-attr11-t27-forecast.json'
    raw = blob(revision, path)
    seal = json.loads(blob(revision, 'orchestration/ledger/frozen.json'))['polymorphic-tensile/' + path]
    require(sha(raw) == seal['sha256'] and raw == blob('6f68f2f94d0', path), 'T27 freeze')
    plan = json.loads(raw)
    proof = plan['evidence']
    for name, digest in plan['staged'].items():
        require(sha(blob('6f68f2f94d0', name)) == digest, name)
    for name, digest in plan['peers'].items():
        source = '64281460328' if name.startswith('sk11/') else '068b9378bfc'
        require(sha(blob(source, 'tools/' + name)) == sha((data / 'v1/peer' / name).read_bytes()) == digest, name)
    original = json.loads(blob(revision, 'graph/edits/codex-attr11-forecast.json'))
    require(all(plan[key] == original[key] for key in ('metrics', 'definitions')) and
            all(original['binaries'][name] == digest for name, digest in plan['binaries'].items()
                if not name.startswith('double/')), 'T1 stack')
    require(sha((data / 'v1/double/probe.cpp').read_bytes()) == plan['binaries']['double/probe.cpp'], 'probe')
    prefix = 'graph/eval11/l15-'
    for name, digest in proof['hashes'].items():
        require(sha(blob(evaluator, prefix + name)) == sha(blob('e60b0636fd5', prefix + name)) == digest, name)
    projection = blob('64281460328', 'graph/sk11/held-l15.json')
    require(sha(projection) == proof['forecast_sha256'], 'K10 forecast')
    bills = json.loads(projection)['rows']
    frame = {row['id']: row for row in json.loads(blob(evaluator, prefix + 'plan.json'))['rows']}
    packets = json.loads(blob(evaluator, prefix + 'packets.json'))
    jobs = json.loads(blob(evaluator, prefix + 'jobs.json'))
    gates = json.loads(blob(evaluator, prefix + 'gate.json'))['rows']
    costs = json.loads(blob(evaluator, prefix + 'release.json'))['rows']
    seen = set()
    for panel, kind, count in [('L15P', 'parallel', 168), ('L15T', 'tree', 88)]:
        spec = plan['predicted_delta'][panel]
        vector = blob(revision, spec['path'])
        manifest = (data / (panel + '-jobs.json')).read_bytes()
        require(sha(vector) == spec['sha256'] and sha(manifest) == spec['jobs_sha256'] and
                spec['passes'] == 'CRW' and count == spec['bodies'], panel)
        tasks = json.loads(manifest)
        rows = list(map(json.loads, vector.splitlines()))
        require(tasks['build'] == dict(jobs['build'], probe=plan['binaries']['double/probe'],
                                       probe_source=plan['binaries']['double/probe.cpp']) and
                len(rows) == len(tasks['order']) == count and set(tasks['order']) == tasks['jobs'].keys() ==
                {row['case'] for row in rows}, 'T27 jobs')
        for row in rows:
            case = row['case']
            source = frame[case]
            require(case not in seen and row['kind'] == source['kind'] == kind and row['delta_pct'] == costs[case]
                    and tasks['jobs'][case] == dict(jobs['jobs'][case], weight=1, gates=gates[case]['gates'])
                    and row['packets_sha256'] == bills[case]['packets_sha256'], 'T27 incumbent: ' + case)
            seen.add(case)
            height, width, batch, _ = source['shape']
            tile_m, tile_n, depth_u = source['tile']
            tiles = source['tiles']
            require(row['padded'] == 2 * tiles * tile_m * tile_n * depth_u * source['iters'] and batch == 1
                    and row['natural'] == source['parts'] > row['parts'] == 1, 'T27 work')
            for arm in 'ST':
                end = row['arms'][arm]
                main, *helpers = packets[case][arm]['launches']
                post = arm == 'S' and kind == 'parallel'
                partials = height * width * row['natural'] if post else tiles * tile_m * tile_n * (row['natural'] - 1)
                require(end['grid'] == main['groups'] and end['waves'] * 64 == end['grid'] * main['width'] and
                        end['partial_bytes'] == (16 * partials if arm == 'S' else 0) and len(helpers) == int(post)
                        and end['post_grid'] == (helpers[0]['groups'] if post else 0)
                        and end['proxy_grid'] == ((height * width + 255) // 256 if post else 0)
                        and end['post'] >= 0 and (end['post'] > 0) == post and end['tile'] > 0
                        and isclose(end['tile'] + end['post'] + 9900, end['total'], rel_tol=1e-12)
                        and [end['total']] == bills[case]['cycles'][arm], 'T27 endpoint: ' + case + arm)
        print(panel, kind, count, sha(vector)[:12], sha(manifest)[:12])
    require(seen == frame.keys() == bills.keys() == costs.keys(), 'T27 coverage')
    print('T27 frozen', seal['time'], sha(raw)[:12], len(seen), 'bodies')
    tree = None
    if tree_only:
        data = data.with_name('t34')
        tree = tree_budget(data, revision, plan, sha(raw))
    if runs:
        t27_runs(data, revision, plan, sha(raw), evaluator, tree)


def audit(revision, evaluator, *panels):
    if panels and panels[0] in ('--t27', '--t34'):
        require(panels[1:] in ((), ('--runs',)), __doc__)
        return check_t27(revision, evaluator, '--runs' in panels, panels[0] == '--t34')
    data = Path.home() / 'pt-data/codex-attr11'
    followup = '--t19' in panels
    clocks = '--clocks' in panels
    prefix = 'graph/attr11/'
    if followup:
        data /= 't19'
        prefix += 't19/'
    forecast = 'graph/edits/codex-attr11-' + ('t19-' if followup else '') + 'forecast.json'
    frozen = blob(revision, forecast)
    experiment = json.loads(frozen)
    plans = experiment['predicted_delta']
    holds = [span(json.loads(blob(evaluator, 'graph/eval11/' + panel.lower() + '-trace.json')))
             for panel in panels if panel not in ('--t19', '--clocks')]
    runs = list(map(json.loads, blob(revision, prefix + 'runs.jsonl').splitlines()))
    if followup:
        holds.append(span(json.loads(blob('92b67d9a08a', 'graph/sk11/gate.json'))))
        holds.append(span(json.loads(blob('88b39b93d53', 'graph/sk11/timed.json'))))
        attempts = list(map(json.loads, blob(revision, prefix + 'attempts.jsonl').splitlines()))
        require([row['run'] for row in attempts] == ['L8A-R-0000-0448-1'], 'unknown failed attempt')
        runs = attempts + runs
    claimed = defaultdict(set)
    assignments = {}
    ga3_reads = {}
    invalid = Counter()
    for row in runs:
        name = row['run']
        panel, kind, low, high, _ = name.split('-')
        folder = data / 'runs' / name
        raw = folder / 'result'
        meta = row.get('metadata', row)
        start, end = meta['start'], meta['end']
        left, right = span(meta)
        require(left < right and (right-left).total_seconds() < 300 and not start['hold'] and
                all(right < begin or finish < left for begin, finish in holds), 'hold or time violation: ' + name)
        require(start['commit'] and start['freeze'] == sha(frozen) and blob(start['commit'], forecast) == frozen and
                start['jobs_sha256'] == plans[panel]['jobs_sha256'] == sha((data / (panel + '-jobs.json')).read_bytes())
                and start['jobs'] == int(high) - int(low), name)
        require(sha((folder / 'worker.log').read_bytes()) == row['worker_sha256'] and
                sha((raw / 'ledger.jsonl').read_bytes()) == meta['ledger_sha256'], name)
        for part in ('start', 'end'):
            require(json.loads((raw / (part + '.json')).read_bytes()) == meta[part], name)
        for point in (start['before'], end['after']):
            require(point['power_cap_w'] == [750] * 8 and point['clocks'] and point['skus'] == [point['sku']] * 8, name)
        status = (folder / 'status').read_text().strip()
        if followup:
            require(start['commit'].startswith('fa274607159'), 'T19 pin')
            holds.append((left, right))
            if 'metadata' not in row:
                exits = [event['returncode'] for event in map(json.loads, (raw / 'ledger.jsonl').read_bytes().splitlines())
                         if event['kind'] == 'timed-exit']
                require(status == '1' and row['accepted'] == 0 and exits == end['codes'] == [1] * 8 and
                        (raw / 'failed').exists(), 'cutoff')
                continue
            order = json.loads((data / (panel + '-jobs.json')).read_bytes())['order']
            assignments[name] = set(order[int(low):int(high)])
            if kind in ('R', 'W'):
                controls = traffic_controls(raw, experiment['metrics'][kind], kind)
                require(controls == row['controls'], 'T19 traffic controls: ' + name)
            if kind == 'C' and clocks:
                require(clock_controls(raw, start['gpus']) == row['controls'], 'T19 clock controls: ' + name)
        require(status == '0' and sha((raw / 'use.jsonl').read_bytes()) == row['use_sha256'], name)
        require(start['initial'] == end['codes'] == end['final'] == [0] * len(start['gpus']) and
                set(map(str, start['gpus'])) == row['controls'].keys(), name)
        subset = set(range(int(low), int(high)))
        key = panel, kind
        require(not claimed[key].intersection(subset), 'duplicate dispatch: ' + name)
        claimed[key].update(subset)
        invalid[key] += row['invalid']
    for key, indices in sorted(claimed.items()):
        panel, kind = key
        require(indices == set(range(len(indices))) and len(indices) <= plans[panel]['bodies'], 'gap')
        if followup and clocks and kind == 'C' and len(indices) < plans[panel]['bodies']:
            jobs = json.loads((data / (panel + '-jobs.json')).read_bytes())['jobs']
            for row in runs:
                if row['run'].startswith(panel + '-C-') and row['run'] in assignments:
                    partial_clocks(data, row, jobs, assignments[row['run']])
        if len(indices) == plans[panel]['bodies']:
            path = prefix + panel.lower() + '-' + kind.lower() + '.jsonl'
            rows = list(map(json.loads, blob(revision, path).splitlines()))
            actual = {record['case'] for record in rows}
            expected = json.loads((data / (panel + '-jobs.json')).read_bytes())['jobs']
            require(len(rows) == len(actual) and actual == expected.keys() and
                    sum(bool(record['invalid']) for record in rows) == invalid[key], path)
            if followup:
                for record in rows:
                    name, case = record['run'], record['case']
                    receipt = data / 'runs' / name / 'result' / f"{record['gpu']}-{case}" / 'receipt.json'
                    require(name.startswith(f'{panel}-{kind}-') and case in assignments[name] and
                            sha(receipt.read_bytes()) == record['receipt'], case)
                if kind in ('R', 'W'):
                    components = check_traffic(data, panel, kind, plans[panel], rows, expected, runs,
                                               experiment['metrics'][kind])
                    if kind == 'R' and plans[panel]['ga'] == 2:
                        ranks(revision, panel, plans[panel], rows, components)
                if kind == 'C' and clocks:
                    clock_support(data, panel, rows, expected, runs)
                if kind == 'R' and plans[panel]['ga'] == 3:
                    ga3_reads[panel] = rows
                if kind == 'W' and panel in ga3_reads:
                    ga3_ranks(revision, panel, plans[panel], ga3_reads.pop(panel))
                if key == ('L8A', 'C'):
                    float_wins(data, revision, plans[panel], runs, rows)
                if key == ('L8A', 'W') and len(claimed[panel, 'R']) == len(indices):
                    byte_ranks(revision, panel, plans[panel])
            if kind == 'C':
                if clocks:
                    paired_report(revision, panel, plans[panel], rows)
                print(panel, 'paired at least four, all six, fewer than six valid, paired with flags',
                      sum(record['paired'] >= 4 for record in rows), sum(record['paired'] == 6 for record in rows),
                      sum(record['valid'] < 6 for record in rows),
                      sum(record['paired'] >= 4 and bool(record['invalid']) for record in rows))
        print(panel, kind, len(indices), 'invalid', invalid[key])


if __name__ == '__main__':
    audit(*sys.argv[1:])
