#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.record [--write]. Bind the final exposed edit."""

import argparse

from attr11 import released
from attr11.report import table
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


RECORD = ROOT / 'graph/edits/codex-attr11-observed.json'


def artifacts():
    names = ['atlas.json', 'scorecard.json', 'hypotheses.json', 'accounting.json', 'ledger-read.json',
             'runs.jsonl', 'attempts.jsonl', 'l3-requests.jsonl', 'l4-bootstrap.json', 'l4-ga2.jsonl',
             'l4-native.jsonl', 'l4-native.json']
    for panel, passes in released.PASSES.items():
        names.extend(f'{panel.lower()}-{suffix}.jsonl' for suffix in
                     [*passes.lower(), 'predicted', 'traffic', 'clocks', 'mechanisms'])
    return {f'graph/attr11/{name}': sha((released.OUT / name).read_bytes()) for name in names}


def attribution(atlas):
    result = {}
    for row in table('L4', 'ga2'):
        if row['dtype'] != 'all':
            continue
        cell = atlas['panels']['L4']['cells'][row['cell']]
        require(cell['counts']['profile'] == row['n'], 'profile support drift')
        errors = cell['median_abs_log_error']
        shifts = row['methods']['Fp8']['terms']
        result[row['cell']] = dict(all_bodies=cell['counts']['bodies'], profile_n=row['n'],
                                  error_difference=round(errors['Fp8'] - errors['F0'], 12),
                                  mean_main_price_shift=shifts['shift_main']['mean'],
                                  mean_relative_post_price_shift=shifts['shift_post']['mean'])
    require(set(result) == {'GA2/add', 'GA2/remove'}, 'GA2 directions')
    return result


def build(write):
    def read(name):
        return parse((released.OUT / (name + '.json')).read_bytes())

    raw = verified(released.FORECAST, released.PIN)
    forecast = parse(raw)
    atlas, score, accounting = map(read, ['atlas', 'scorecard', 'accounting'])
    support = atlas['counts']
    require(sha(raw) == score['forecast'] == atlas['forecast'] == read('ledger-read')['forecast']
            and support['bodies'] == forecast['contract']['bodies'] == 8203
            and accounting['total']['jobs'] == support['bodies'] + 2 * support['with_width_passes'] == 20609,
            'wrong freeze or incomplete acquisition')
    tests = read('hypotheses')
    require(not tests['deployment'] and [row['rank'] for row in tests['ranked']] == list(range(1, 6))
            and all(row['panel'] and len(row['arms']) >= 2 and row['primary'] and row['falsifier']
                    for row in tests['ranked']), 'incomplete proposed tests')
    forecasts, labels, cells = {}, {}, {}
    hashes = artifacts()
    for panel, plan in forecast['predicted_delta'].items():
        require(hashes[plan['path']] == plan['sha256'], 'forecast table drift')
        forecasts[panel] = {key: plan[key] for key in ('path', 'sha256', 'bodies')}
        proof = plan['evidence']
        path = f'graph/eval11/{panel.lower()}-labels.jsonl'
        label_hash = proof['hashes']['labels.jsonl']
        require(sha(released.read_at(proof['reveal'], path)) == label_hash, 'changed timing history')
        labels[panel] = dict(commit=proof['reveal'], path=path, sha256=label_hash)
        for cell, row in atlas['panels'][panel]['cells'].items():
            cells[f'{panel}/{cell}'] = dict(median_log_time=row['median_observed_log'], support=row['counts'],
                                            rho_input_main=row['rho_input_main'], rho_ea_residual=row['ea']['rho'],
                                            measured_ghz=row['measured_ghz'], profile_mean=row['profile_mean'])
    require(cells.keys() == score['directions'].keys(), 'different cells')
    measured = dict(counts=support, labels=labels, cells=cells, l4_fp8_minus_f0=attribution(atlas),
                    sign_score=score['totals'], confirmed_win_partition={key: counts['win']
                        for key, counts in atlas['sign_counts'].items()})
    predicted = dict(commit=released.PIN, path=str(released.FORECAST.relative_to(ROOT)), sha256=sha(raw),
                     tables=forecasts, field='delta_pct by case and method')
    evidence = dict(contract=forecast['contract'], l3_fabric=dict(commit=released.L3_COUNTERS,
                    path='graph/edits/codex-add11-ea.json'), artifact_sha256=hashes,
                    guide='graph/attr11/README.md', notes='notes/codex-attr11.md',
                    replay='tools/attr11/{accounting,scorecard,atlas,report,record}.py')
    record = {key: forecast[key] for key in ('ops', 'nodes', 'edges', 'path', 'regime', 'structural_changes')}
    record.update(schema='attr11/observed/1', deployment=False, price_changes=[], evidence=evidence,
                  predicted_delta=predicted, measured_delta=measured,
                  units='Forecast and prior eval11 observed: 100*(T/S-1); time costs ln(T/S), GHz change ln(T/S).',
                  caveat='Revealed only. No new timings. L3 requests only, not HBM. Matched clocks on long support. '
                         'Profile signs do not change original labels. Associations and accounting, not causal effects.')
    publish(RECORD, encode(record), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)
