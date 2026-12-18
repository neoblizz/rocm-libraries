#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_attr.py ATTR_REV EVAL_REV [--t27 | [--t19 [--clocks]] [REVEALED_PANEL ...]]."""

from collections import Counter, defaultdict
import csv
from datetime import datetime
import gzip
import json
from math import isclose, log, log1p
from pathlib import Path
from statistics import mean, median
import sys

from review9_clock import blob, require, sha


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


def ranks(revision, panel, plan, rows):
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
                       *(observed - log1p(prices[case][method] / 100) for method in ('F0', 'F2+GA3'))])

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
    generator = np.random.default_rng(11114)
    sample = np.concatenate([estimates(data[generator.integers(len(data), size=(100, len(data)))])
                             for _ in range(100)])
    names = ('total_F0', 'main_read_F0', 'total_F2+GA3', 'total_minus_main', 'F0_minus_F2+GA3')
    for name, point, draws in zip(names, estimates(data), sample.T, strict=True):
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
    require(list(lines) == ['CALLS S 38 0', f'CALLS T 38 {38 if "Tp" in grids else 0}', 'END ' + case], 'counter tail')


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


def clock_support(data, panel, rows, jobs, runs):
    """Replay visit intersections rather than inferring paired support from two arm counts."""
    controls = {row['run']: row['controls'] for row in runs if 'controls' in row}
    counts = Counter()
    for row in rows:
        case = row['case']
        control = controls[row['run']][str(row['gpu'])]
        errors, pairs = [], []
        rates, refused = defaultdict(list), defaultdict(Counter)
        valid = both = 0
        for visit in raw_visits(data, row, jobs[case], errors):
            samples = {stage: clock_sample(item, control) for stage, item in visit.items()}
            complete = all(sample[0] for sample in samples.values())
            valid += complete
            for stage, (_, flags, rate) in samples.items():
                refused[stage].update(flags)
                if rate is not None:
                    rates[stage].append(rate)
            if all(samples[arm][2] is not None for arm in 'ST'):
                pairs.append({arm: samples[arm][2] for arm in 'ST'})
                both += complete
        require(errors == row['invalid'] and dict(refused) == row['refused'], 'clock refusals: ' + case)
        require((valid, len(pairs), both) == (row['valid'], row['paired'], row['both']), 'clock support: ' + case)
        for stage in refused:
            values = rates[stage]
            require(len(values) == row[stage]['n'] and (len(values) >= 4) == ('ghz' in row[stage]), case)
            if len(values) >= 4:
                require(isclose(median(values), row[stage]['ghz'], rel_tol=1e-12), 'endpoint clock: ' + case)
                counts[stage] += 1
        require(('pair' in row) == (len(pairs) >= 4) and ('split' in row) == (both >= 4)
                and ('bill' in row) == (valid >= 4), 'clock field support: ' + case)
        if len(pairs) >= 4:
            require(all(isclose(median(pair[arm] for pair in pairs), row['pair'][arm], rel_tol=1e-12)
                        for arm in 'ST'), 'paired clock: ' + case)
        counts.update(paired=len(pairs) >= 4, split=both >= 4, bill=valid >= 4,
                      disjoint=min(len(rates[arm]) for arm in 'ST') >= 4 > len(pairs))
    print(panel, 'clock support', len(rows), dict(counts), flush=True)


def ga3_traffic(data, row, job, kind, calibrated):
    """Check rejection reasons before using any of the six paired visits."""
    errors = []
    visits = list(raw_visits(data, row, job, errors))
    sizes = defaultdict(list)
    for block, visit in enumerate(visits):
        require(set(visit) == {'S', 'T'}, 'GA3 post')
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
    require(errors == row['invalid'], 'GA3 refusal: ' + row['case'])
    if errors:
        require(not {'change', 'counts', 'sizes'}.intersection(row), 'GA3 refused metrics')
        return None
    levels = {arm: median(values) for arm, values in sizes.items()} if calibrated else None
    require(levels == row['sizes'], 'GA3 bytes: ' + row['case'])
    return visits


def ga3_ranks(data, revision, panel, plan, rows, runs):
    """Replay no-helper request changes; intervals are reviewer sensitivities, not new primaries."""
    import numpy as np
    from scipy.stats import rankdata, spearmanr

    forecast = blob(revision, plan['path'])
    require(sha(forecast) == plan['sha256'], 'GA3 forecast digest')
    predictions = {row['case']: row for row in map(json.loads, forecast.splitlines())}
    reveal = plan['evidence']['reveal']
    prefix = 'graph/eval11/' + plan['panel'].lower() + '-'
    prices = json.loads(blob(reveal, prefix + 'release.json'))['rows']
    labels = {row['case']: row for row in map(json.loads, blob(reveal, prefix + 'labels.jsonl').splitlines())
              if row['ga'] == 3}
    jobs = json.loads((data / (panel + '-jobs.json')).read_bytes())['jobs']
    require(labels.keys() == predictions.keys() == jobs.keys(), 'GA3 coverage')
    controls = {run['run']: run['controls'] for run in runs if 'controls' in run}
    path = 'graph/attr11/t19/' + panel.lower()
    writes = {row['case']: row for row in map(json.loads, blob(revision, path + '-w.jsonl').splitlines())}
    require(writes.keys() == jobs.keys(), 'GA3 write coverage')
    cells, joint = defaultdict(list), defaultdict(list)
    for row in sorted(rows, key=lambda item: item['case']):
        case = row['case']
        prediction = predictions[case]
        require(all(prices[case][key] == value for key, value in prediction['delta_pct'].items()), 'GA3 refit')
        write = writes[case]
        visits, other = [ga3_traffic(data, record, jobs[case], kind,
                                     controls[record['run']][str(record['gpu'])]['bytes_ok'])
                         for kind, record in [('R', row), ('W', write)]]
        if visits is None:
            continue
        delta = median(sum(visit['T'][key] - visit['S'][key] for key in ('TCC_EA0_RDREQ_sum', 'TCC_EA0_WRREQ_sum'))
                       for visit in visits)
        require(delta == row['change'][0], 'GA3 EA: ' + case)
        label = labels[case]
        cell = 'GA3/add' if label['natural'] == 1 else 'GA3/remove'
        observed = log1p(label['observed'] / 100)
        cells[cell].append([delta * 1e6 / prediction['padded'],
                            *(observed - log1p(prices[case][method] / 100) for method in ('F0', 'F2+GA3'))])
        if other is not None and row['sizes'] and write['sizes']:
            volume = sum((record['sizes']['T'] * 512 / prediction['padded'] -
                          record['sizes']['S'] * 512 / prediction['padded']) for record in (row, write))
            joint[cell].append([volume, *cells[cell][-1]])

    def correlate(values):
        ranks = rankdata(values, axis=-2)
        ranks -= ranks.mean(axis=-2, keepdims=True)
        ranks /= np.linalg.norm(ranks, axis=-2, keepdims=True)
        return np.sum(ranks[..., :1] * ranks[..., 1:], axis=-2)

    reports = {row['cell']: row for row in map(json.loads, blob(revision, path + '-traffic.jsonl').splitlines())
               if row['dtype'] == 'all'}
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


def check_t27(revision, evaluator):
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


def audit(revision, evaluator, *panels):
    if panels == ('--t27',):
        return check_t27(revision, evaluator)
    data = Path.home() / 'pt-data/codex-attr11'
    followup = '--t19' in panels
    clocks = '--clocks' in panels
    require(not clocks or followup, 'clock replay requires T19')
    prefix = 'graph/attr11/'
    if followup:
        data /= 't19'
        prefix += 't19/'
    forecast = 'graph/edits/codex-attr11-' + ('t19-' if followup else '') + 'forecast.json'
    frozen = blob(revision, forecast)
    plans = json.loads(frozen)['predicted_delta']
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
                widths(row['controls'], kind)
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
                if kind == 'R' and plans[panel]['ga'] == 2:
                    ranks(revision, panel, plans[panel], rows)
                if kind == 'C' and clocks:
                    clock_support(data, panel, rows, expected, runs)
                if kind == 'R' and plans[panel]['ga'] == 3 and len(claimed.get((panel, 'W'), ())) == len(indices):
                    ga3_ranks(data, revision, panel, plans[panel], rows, runs)
                if key == ('L8A', 'C'):
                    float_wins(data, revision, plans[panel], runs, rows)
                if key == ('L8A', 'W') and len(claimed[panel, 'R']) == len(indices):
                    byte_ranks(revision, panel, plans[panel])
            if kind == 'C':
                print(panel, 'paired at least four, all six, fewer than six valid, paired with flags',
                      sum(record['paired'] >= 4 for record in rows), sum(record['paired'] == 6 for record in rows),
                      sum(record['valid'] < 6 for record in rows),
                      sum(record['paired'] >= 4 and bool(record['invalid']) for record in rows))
        print(panel, kind, len(indices), 'invalid', invalid[key])


if __name__ == '__main__':
    audit(*sys.argv[1:])
