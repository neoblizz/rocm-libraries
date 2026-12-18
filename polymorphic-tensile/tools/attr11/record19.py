#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.record19 [--write]. Seal the exposed extension."""

import argparse
from collections import Counter
from math import isclose

from attr11 import diagnostics, released
from attr11.suite19 import FROZEN, OBSERVED, OUT, PANELS, REVEALS
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


def artifacts():
    names = ['atlas.json', 'accounting.json', 'attempts.jsonl', 'runs.jsonl']
    for key, (_, mode, _) in PANELS.items():
        names.extend(key.lower() + '-' + suffix + '.jsonl' for suffix in
                     ('predicted', 'r', 'w', 'c', 'traffic', 'clocks', 'mechanisms'))
        if mode == 2:
            names.append(key.lower() + '-ranks.json')
        else:
            names.append(key.lower() + '-steps.jsonl')
    return {str((OUT / name).relative_to(ROOT)): sha((OUT / name).read_bytes()) for name in names}


def check_pairs(result, row):
    traffic = row['traffic']
    require(result['bodies'] == row['bodies'] and result['n'] == traffic['n']
            and result['cases_sha256'] == traffic['cases_sha256'], 'different T19 R support')


def check_steps(steps, rows, panel, forecast, reads):
    roster = [dict(case=case, panel=panel, cell=released.cell(price), dtype=price['dtype'])
              for case, price in sorted(forecast.items())]
    for step, row, (group, members) in zip(steps, rows, diagnostics.groups(roster), strict=True):
        require(all(step[field] == row[field] == value for field, value in group.items()), 'misaligned price steps')
        valid = [member for member in members if not reads[member['case']]['invalid']]
        require(step['n'] == len(valid) and step['cases_sha256'] == diagnostics.support(valid), 'wrong step cases')
        check_pairs(step, row)
        ranks = row['traffic']['requests']['ea_total'].get('rho', {})
        require(all(step['methods'][method]['rho_total_ea'] == ranks.get(method)
                    for method in ('F0', 'Fp', 'F2+GA3')), 'price step rank mismatch')


def check_ranks(rank, cell, contract):
    counts = cell['counts']
    require(rank['bodies'] == counts['bodies'] and rank['n'] == counts['requests']
            and rank['seed'] == contract['seed'] and rank['draws'] == contract['draws']
            and all(entry['draws'] + entry['undefined'] == rank['draws'] for entry in rank['measures'].values()),
            'different T19 denominator')
    for method in ('F0', 'F2+GA3'):
        primary = rank['measures']['total_' + method]['estimate']
        summary = cell['ea']['rho'][method]
        require(primary == summary or isclose(primary, summary, abs_tol=2e-12), 'rank mismatch')


def build(write):
    raw = verified(FROZEN, released.T19_PIN)
    forecast = parse(raw)
    atlas = parse((OUT / 'atlas.json').read_bytes())
    accounting = parse((OUT / 'accounting.json').read_bytes())
    hashes = artifacts()
    contract, support = forecast['contract'], atlas['counts']
    require(sha(raw) == atlas['forecast'] and forecast['structural_changes'] == [] and not forecast['deployment']
            and support['bodies'] == contract['bodies'] == 4716 and accounting['total']['jobs'] == contract['jobs']
            == 3 * support['bodies'] and set(atlas['strata']) == set(PANELS), 'incomplete T19 evidence')
    tables, labels, cells, primary = {}, {}, {}, {}
    score = Counter()
    for key, plan in forecast['predicted_delta'].items():
        panel, mode, count = PANELS[key]
        require(hashes[plan['path']] == plan['sha256'] and count == plan['bodies'], 'prediction drift')
        tables[key] = {name: plan[name] for name in ('path', 'sha256', 'bodies')}
        proof = plan['evidence']
        path = f'graph/eval11/{panel.lower()}-labels.jsonl'
        require(REVEALS[panel] == proof['reveal'] and
                sha(released.read_at(proof['reveal'], path)) == proof['hashes']['labels.jsonl'], 'timing drift')
        labels[panel] = dict(commit=proof['reveal'], path=path, sha256=proof['hashes']['labels.jsonl'])
        stratum = atlas['strata'][key]
        require(plan['groups'].keys() == stratum['cells'].keys(), 'wrong direction')
        for cell, row in stratum['cells'].items():
            name = panel + '/' + cell
            score.update(stratum['scorecard'][name])
            cells[name] = dict(median_log_time=row['median_observed_log'], support=row['counts'],
                               rho_input_main=row['rho_input_main'], rho_ea_residual=row['ea']['rho'],
                               measured_ghz=row['measured_ghz'], profile_mean=row['profile_mean'],
                               method=stratum['method'], sign_score=stratum['scorecard'][name])
        rows = map(parse, (OUT / (key.lower() + '-traffic.jsonl')).read_bytes().splitlines())
        if mode == 2:
            rank = parse((OUT / (key.lower() + '-ranks.json')).read_bytes())['primary']
            check_pairs(rank, next(rows))
            check_ranks(rank, stratum['cells']['GA2/add'], contract)
            primary[panel] = rank
        else:
            steps = map(parse, (OUT / (key.lower() + '-steps.jsonl')).read_bytes().splitlines())
            prices = released.keyed((ROOT / plan['path']).read_bytes(), count)
            check_steps(steps, rows, panel, prices, released.counters(key, 'R', prices))
    require(all(score[key] == support[key] for key in ('bodies', 'resolved', 'wins'))
            and sum(rank['bodies'] for rank in primary.values()) == 2056, 'wrong T19 support')
    predicted = dict(commit=released.T19_PIN, path=str(FROZEN.relative_to(ROOT)), sha256=sha(raw), tables=tables,
                     field='delta_pct by case and method; no new price')
    measured = dict(counts=support, labels=labels, cells=cells, primary=primary, sign_score=score,
                    confirmed_win_partition={cell: values['win'] for cell, values in atlas['sign_counts'].items()})
    evidence = dict(contract=contract, artifact_sha256=hashes, guide='graph/attr11/t19/README.md',
                    notes='notes/codex-attr11.md:T19–26,T30 onward', replay='tools/attr11/{accounting,score19,record19}.py',
                    steps='Post hoc GA3 comparison of released prices on fixed request pairs; not a primary.',
                    prior='graph/edits/codex-attr11-observed.json')
    record = {key: forecast[key] for key in ('ops', 'nodes', 'edges', 'path', 'regime', 'structural_changes')}
    record.update(schema='attr11/t19/observed/1', deployment=False, price_changes=[], evidence=evidence,
                  predicted_delta=predicted, measured_delta=measured,
                  units='delta_pct and prior observed: 100*(T/S-1); costs and frequency changes: ln(T/S).',
                  caveat='Revealed, not held out. EA requests before MALL are not DRAM traffic. No causal '
                         'claim or new timing labels. Separate traffic, profile and long-clock support.')
    publish(OBSERVED, encode(record), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)
