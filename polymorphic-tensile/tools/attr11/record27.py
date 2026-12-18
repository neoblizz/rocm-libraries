#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.record27 [--write]. Bind the SK3 diagnostic, not a new price."""

import argparse
from math import isclose

from attr11 import accounting, budget27, released
from attr11.atlas import rounded
from attr11.suite27 import FROZEN, OBSERVED, OUT, PANELS, REVEAL
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


def build(write):
    raw = verified(FROZEN, budget27.FORECAST_PIN)
    plan = parse(raw)
    seal = verified(budget27.SEAL, released.T27_RUNNER)
    budget27.sources(plan)
    atlas = parse((OUT / 'atlas.json').read_bytes())
    receipt = parse((OUT / 'accounting.json').read_bytes())
    runs = list(map(parse, (OUT / 'runs.jsonl').read_bytes().splitlines()))
    attempts = list(map(parse, (OUT / 'attempts.jsonl').read_bytes().splitlines()))
    require(sha(raw) == atlas['forecast'] and not plan['deployment'] and plan['measured_delta'] is None
            and receipt['omitted'] == atlas['omitted'] == rounded(accounting.tree_reserve(runs, attempts))
            and all(receipt[key] == value for key, value in accounting.window(runs, attempts).items())
            and receipt['total']['jobs'] == 504 and atlas['groups']['L15T']['counters'] is None,
            'T27 coverage or provenance drift')
    labels = 'graph/eval11/l15-labels.jsonl'
    label_hash = sha(released.read_at(REVEAL, labels))
    require(label_hash == plan['evidence']['hashes']['labels.jsonl'], 'prior observation drift')
    files = ['atlas.json', 'accounting.json', 'runs.jsonl', 'attempts.jsonl', 'budget.json',
             *(f'{key.lower()}-predicted.jsonl' for key in PANELS),
             *(f'l15p-{name}.jsonl' for name in ('c', 'r', 'w', 'components'))]
    artifacts = {str((OUT / name).relative_to(ROOT)): sha((OUT / name).read_bytes()) for name in files}
    for table in plan['predicted_delta'].values():
        require(artifacts[table['path']] == table['sha256'], 'delta drift')
    parallel = atlas['groups']['L15P']['counters']
    support, terms = parallel['support'], parallel['gaps']['terms']
    require(parallel['gaps']['n'] == support['valid']['n'] and parallel['T_clock']['n'] == support['T']['n']
            and parallel['paired_split']['n'] == support['both']['n'] and isclose(terms['residual']['mean'],
                sum(terms[key]['mean'] for key in ('main_gap', 'post_gap', 'profile_gap')), abs_tol=3e-12),
            'mismatched attribution')
    predicted = dict(commit=budget27.FORECAST_PIN, path=str(FROZEN.relative_to(ROOT)), sha256=sha(raw),
                     tables=plan['predicted_delta'], field='delta_pct.F0 (same K10 total); zero comparator')
    measured = dict(labels=dict(commit=REVEAL, path=labels, sha256=label_hash),
                    prior={key: cell['prior'] for key, cell in atlas['groups'].items()},
                    omitted=atlas['omitted'], parallel=dict(support=support, gaps=parallel['gaps'],
                    primary_negative=parallel['primary_negative'], T_work=parallel['T_work'], T_clock=parallel['T_clock'],
                    paired_split=parallel['paired_split'], traffic={key: parallel['traffic'][key] for key in
                    ('ranks', 'ea_total', 'full_change', 'intensity')}))
    evidence = dict(contract=plan['contract'], runner=released.T27_RUNNER, seal_sha256=sha(seal),
                    artifact_sha256=artifacts, guide='graph/attr11/t27/README.md', notes='notes/codex-attr11.md:T27–T29',
                    replay='tools/attr11/{accounting,score27,record27}.py')
    record = {key: plan[key] for key in ('ops', 'nodes', 'edges', 'path', 'regime', 'invariant', 'structural_changes')}
    record.update(schema='attr11/t27/observed/1', deployment=False, price_changes=[], predicted_delta=predicted,
                  measured_delta=measured, evidence=evidence, units='Percent 100*(T/S-1); additive gaps ln(T/S); '
                  'levels relative to first-pass medians at nominal 2.1 GHz; EA requests per million padded FLOPs.',
                  caveat=plan['caveat'] + ' S parallel helper is a VW1 / 4 B read proxy. Exposed only. '
                  'No tree counters. No transfer to abstentions, activation or other targets.')
    publish(OBSERVED, encode(record), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)
