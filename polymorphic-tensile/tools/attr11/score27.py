#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.score27 [--write]. No private or GPU dependencies."""

import argparse
from math import isclose
from statistics import mean, median

import numpy as np

from attr11 import atlas, budget27, profile27, released, traffic
from attr11 import diagnostics as stats
from attr11.suite27 import FROZEN, OUT, PANELS, PASSES, REVEAL
from eval10.score import audit_method, correlations
from graph_origami.evidence import parse, require, sha, verified
from graph_origami.score import spearman
from perfwave9.panel import compact
from perfwave9.score import log_ratio


def prior_file(plan, name):
    raw = released.read_at(REVEAL, 'graph/eval11/l15-' + name)
    require(sha(raw) == plan['evidence']['hashes'][name], 'E107 drift')
    return raw


def observations(plan):
    require(plan['evidence']['reveal'] == REVEAL and plan['contract']['draws'] == stats.DRAWS
            and plan['contract']['seed'] == stats.SEED, 'T27 protocol drift')

    labels = released.keyed(prior_file(plan, 'labels.jsonl'), 256)
    releases = parse(prior_file(plan, 'release.json'))['rows']
    packets = parse(prior_file(plan, 'packets.json'))
    require(labels.keys() == packets.keys() == releases.keys(), 'case drift')
    return labels, releases, packets


def endpoints(key, plan, labels, releases, packets):
    kind, size = PANELS[key]
    table = plan['predicted_delta'][key]
    raw = verified(table['path'], budget27.FORECAST_PIN)
    require(table['kind'] == kind and table['passes'] == PASSES and table['bodies'] == size
            and sha(raw) == table['sha256'], 'forecast drift')
    forecast = released.keyed(raw, size)
    require(forecast.keys() == {case for case, row in labels.items() if row['kind'] == kind}, 'wrong stratum')
    rows = []
    for case in sorted(forecast):
        item, label = forecast[case], labels[case]
        arms = item['arms']
        require(label['pair'] == 'ST' and label['first']['observed'] == label['observed']
                and item['delta_pct'] == releases[case] and item['packets_sha256'] == sha(compact(packets[case]))
                and all(item[field] == label[field] for field in ('kind', 'ga', 'natural', 'parts'))
                and arms['S']['grid'] == arms['T']['grid'] * item['natural'] and arms['T']['partial_bytes'] == 0,
                'wrong intervention or label')
        observed, predicted = log_ratio(label['observed']), log_ratio(releases[case]['F0'])
        endpoints = {name: profile27.endpoint(arms[name], duration * 1000) for name, duration in
                     zip('ST', label['first']['median_us'], strict=True)}
        rows.append(dict(case=case, panel='L15', kind=kind, padded=item['padded'], arms=arms, **endpoints,
                         predicted=predicted, observed=observed, residual={'F0': observed - predicted},
                         resolved=label['resolved']))
    return rows, forecast


def prior(key, plan, evidence):
    labels, releases, packets, score = evidence
    rows, forecast = endpoints(key, plan, labels, releases, packets)
    kind, size = PANELS[key]
    history = score['GA4/' + kind]
    audit = audit_method([dict(labels[case], predicted_pct=releases[case]) for case in forecast], 'F0', True)
    require(history['n'] == size and all(audit[field] == history['methods']['F0'][field] for field in
            ('hits', 'resolved', 'median_abs_log_error', 'median_predicted_pct', 'gains', 'spearman')), 'E107 replay')
    return rows, forecast


def describe(values):
    return dict(**stats.directions(values), mean=mean(values) if values else None)


def levels(rows):
    result = {}
    for name in 'ST':
        values = [row[name] for row in rows]
        result[name] = dict(median_factor=median(item['level'] for item in values),
                            high=sum(item['level'] > 1 for item in values), minimum=min(item['level'] for item in values),
                            median_all_cost_scale=median(item['required'] for item in values),
                            above_2_31=sum(item['required'] > 2.31 for item in values),
                            below_duration_scale=sum(item['first_ns'] < 262144 / 2.31 for item in values),
                            grid=median(item['grid'] for item in values), waves=median(item['waves'] for item in values))
    helpers = [row['arms']['S'] for row in rows if row['arms']['S']['post']]
    result['proxy'] = dict(helpers=len(helpers),
                           different_grid=sum(arm['proxy_grid'] != arm['post_grid'] for arm in helpers),
                           different_rounds=sum(-(-arm['proxy_grid'] // 304) != -(-arm['post_grid'] // 304) for arm in helpers))
    return result


def terms(rows, key, intervals=()):
    selected = [row for row in rows if key in row]
    result = dict(n=len(selected), cases_sha256=stats.support(selected), terms={})
    if not selected:
        return result
    for field in selected[0][key]:
        result['terms'][field] = describe([row[key][field] for row in selected])
    if intervals:
        values = np.array([[row[key][field] for field in intervals] for row in selected])
        draws = np.concatenate([values[index].mean(axis=1) for index in stats.draws(selected)])
        for index, field in enumerate(intervals):
            result['terms'][field].update(mean_interval=stats.interval(draws[:, index]))
    return result


def supported(rows, minimum):
    result = {}
    for field in ('busy_T', 'S', 'T', 'valid', 'paired', 'both'):
        selected = [row for row in rows if row['support'][field] >= minimum]
        entry = dict(n=len(selected), cases_sha256=stats.support(selected))
        if field in ('S', 'T'):
            entry.update(ghz=stats.med([row[field]['ghz'] for row in selected]),
                         duty=stats.med([row[field]['duty'] for row in selected]))
        if field == 'paired':
            entry['ghz'] = {name: stats.med([row['pair'][name] for row in selected]) for name in 'ST'}
        result[field] = entry
    return result


def rank_test(rows):
    valid = [row for row in rows if 'ea_total' in row]
    names = ('total', 'main_read', 'total_minus_main')
    result = dict(n=len(valid), cases_sha256=stats.support(valid))
    if len(valid) < 2:
        return result
    values = np.array([[row['residual']['F0'], row['ea_total'], row['ea_main_read']] for row in valid])
    estimate = correlations(values)
    samples = np.concatenate([correlations(values[indices]) for indices in stats.draws(valid)])
    measures = [*estimate, estimate[0] - estimate[1]]
    for name, point, draws in zip(names, measures, [*samples.T, samples[:, 0] - samples[:, 1]], strict=True):
        limits = stats.interval(draws)
        result[name] = dict(estimate=float(point) if np.isfinite(point) else None, **limits,
                            undefined=stats.DRAWS - limits['draws'])
    return result


def fabric(rows, samples):
    for row in rows:
        read, write = (samples[kind][row['case']] for kind in 'RW')
        for entry in (read, write):
            expected = {'S', 'T', 'Sp'} if row['kind'] == 'parallel' else {'S', 'T'}
            require(set(entry.get('counts', {})) == (set() if entry['invalid'] else expected), 'traffic stages')
        traffic.read(row, read)
        traffic.write(row, write)
        if 'ea_total' in row:
            row['T_requests'] = row['main_requests_T'] + read['counts']['T'][7] * 1e6 / row['padded']
        if 'full_change' in row:
            row['logical_bytes'] = -row['arms']['S']['partial_bytes']
            row['ea_bytes'] = row['full_change'] * row['padded'] / 512
            row['logical_change'] = 512 * row['logical_bytes'] / row['padded']
            row['T_bytes'] = row['read_T'] + row['write_T']
    paired = [row for row in rows if 'full_change' in row]
    result = {key: stats.movement(rows, key) for key in (*released.PAIR, 'T_requests', 'T_bytes', 'read_T', 'write_T',
              'read_change', 'write_change', 'post_read_change', 'post_write_change', 'hit_change', 'full_change')}
    result.update(ranks=rank_test(rows), joint_sha256=stats.support(paired),
                  valid_W=sum(not item['invalid'] for item in samples['W'].values()))
    for name, logical, measured in [('bytes', 'logical_bytes', 'ea_bytes'), ('intensity', 'logical_change', 'full_change')]:
        result[name] = stats.agreement([row[logical] for row in paired], [row[measured] for row in paired])
    for name, field in [('total', 'ea_total'), ('main_read', 'ea_main_read')]:
        estimate = result['ranks'].get(name, {}).get('estimate')
        point = result[field].get('rho', {}).get('F0')
        require(estimate == point or isclose(estimate, point, abs_tol=1e-12), 'EA cross-check')
    return result


def analyze(key, rows, forecast, write, out=OUT):
    samples = {kind: released.counters(key, kind, forecast) for kind in PASSES}
    for row in rows:
        profile27.inspect(row, samples['C'][row['case']])
    gaps = terms(rows, 'gaps', ('main_gap', 'post_gap', 'main_minus_post', 'profile_gap', 'residual'))
    passed = bool(gaps['n']) and all(gaps['terms'][field]['mean_interval']['interval95'][1] < 0
                                    for field in ('main_gap', 'main_minus_post'))
    result = dict(support=supported(rows, 4), all_six=supported(rows, 6), gaps=gaps,
                  primary_negative=passed if key == 'L15P' else None, paired_split=terms(rows, 'split'),
                  T_work=terms(rows, 'T_busy', ('tile_work',)), T_clock=terms(rows, 'T_clock', ('tile_work',)),
                  T_wave_errors=sum(row['support']['wave_errors_T'] for row in rows), traffic=fabric(rows, samples))
    require(gaps['n'] == result['support']['valid']['n'] and result['T_work']['n'] == result['support']['busy_T']['n']
            and result['T_clock']['n'] == result['support']['T']['n'] and result['paired_split']['n'] ==
            result['support']['both']['n'], 'support mismatch')
    atlas.save(key.lower() + '-components.jsonl', rows, write, out)
    print(key, 'profiles', gaps['n'], 'T GHz', result['T_clock']['n'], 'primary', result['primary_negative'])
    return result


def build(write):
    raw = verified(FROZEN, budget27.FORECAST_PIN)
    plan = parse(raw)
    evidence = (*observations(plan), parse(prior_file(plan, 'score.json'))['cells'])
    receipt = parse((OUT / 'accounting.json').read_bytes())
    omitted = receipt['omitted']
    groups = {}
    for key, (kind, count) in PANELS.items():
        rows, forecast = prior(key, plan, evidence)
        observed = [row['observed'] for row in rows]
        predicted = [row['predicted'] for row in rows]
        residual = [row['residual']['F0'] for row in rows]
        prior_data = dict(kind=kind, bodies=count, resolved=sum(row['resolved'] for row in rows),
                          levels=levels(rows), residual=describe(residual), median_log_observed=median(observed),
                          median_log_predicted=median(predicted), rho=spearman(predicted, observed))
        if omitted and key == omitted['group']:
            require(key == 'L15T' and not any((OUT / f'l15t-{kind.lower()}.jsonl').exists() for kind in PASSES),
                    'unreported acquisition')
            groups[key] = dict(prior=prior_data, counters=None)
        else:
            groups[key] = dict(prior=prior_data, counters=analyze(key, rows, forecast, write))
    result = dict(schema='attr11/t27/atlas/1', forecast=sha(raw), groups=groups, omitted=omitted,
                  draws=stats.DRAWS, seed=stats.SEED, units='S,T endpoint factors at 2.1 GHz; gaps ln(T/S); '
                  'requests per million padded operations, intensities bytes per 512 padded operations')
    atlas.save('atlas.json', result, write, OUT)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)
