#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.score34 [--write]. Replay T27's tree secondaries only."""

import argparse
from math import isclose

from attr11 import accounting, atlas, budget27, budget34, clock34, released, score27, suite27
from attr11.budget34 import GROUP, OUT, SEAL
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


OBSERVED = ROOT / 'graph/edits/codex-attr11-t34-observed.json'


def receipts():
    runs = list(map(parse, (OUT / 'runs.jsonl').read_bytes().splitlines()))
    receipt = parse((OUT / 'accounting.json').read_bytes())
    require(len(runs) == 3 and not (OUT / 'attempts.jsonl').read_bytes() and receipt['total']['jobs'] == 264
            and all(receipt[key] == value for key, value in accounting.window(runs, [], tree=True).items())
            and receipt['clock_proof'] == clock34.prove(runs[0]['metadata']['start']), 'wrong tree receipts')
    return receipt


def build(write):
    forecast = verified(suite27.FROZEN, budget27.FORECAST_PIN)
    plan = parse(forecast)
    seal = verified(SEAL, released.T34_RUNNER)
    budget34.sources(plan)
    receipt = receipts()
    rows, prices = score27.endpoints(GROUP, plan, *score27.observations(plan))
    require(len(rows) == 88 and all(row['kind'] == 'tree' and not any(arm['post'] for arm in row['arms'].values())
                                   for row in rows), 'not tree-only')
    result = score27.analyze(GROUP, rows, prices, write, OUT)
    terms = result['gaps']['terms']
    require(result['primary_negative'] is None and all(not terms[key]['positive'] and not terms[key]['negative']
            for key in ('post', 'billed_post', 'post_gap')) and isclose(terms['residual']['mean'],
            terms['main_gap']['mean'] + terms['profile_gap']['mean'], abs_tol=1e-12), 'unexpected tree charge')
    summary = dict(schema='attr11/t34/atlas/1', forecast=sha(forecast), budget=sha(seal),
                   levels=score27.levels(rows), counters=result, seed=plan['contract']['seed'],
                   draws=plan['contract']['draws'], scope='88 L15 tree secondaries only, no new latency score')
    atlas.save('atlas.json', summary, write, OUT)
    files = ['atlas.json', 'accounting.json', 'runs.jsonl', 'attempts.jsonl', 'budget.json', 'receipt.tsv',
             'clock.tsv', *(f'l15t-{name}.jsonl' for name in ('c', 'r', 'w', 'components'))]
    hashes = {str((OUT / name).relative_to(ROOT)): sha((OUT / name).read_bytes()) for name in files}
    prior = dict(commit=budget27.FORECAST_PIN, path=str(suite27.FROZEN.relative_to(ROOT)), sha256=sha(forecast),
                 table=plan['predicted_delta'][GROUP], field='delta_pct.F0; existing tree subset, unchanged')
    observed = dict(bodies=len(rows), levels=summary['levels'], counters=result, original=dict(commit=suite27.REVEAL,
                    path='graph/eval11/l15-labels.jsonl', sha256=plan['evidence']['hashes']['labels.jsonl']))
    evidence = dict(contract=budget34.CONTRACT, notes='notes/codex-attr11.md:T34', runner=released.T34_RUNNER,
                    intervals=receipt['intervals'], artifact_sha256=hashes, guide='graph/attr11/t34/README.md',
                    replay='tools/attr11/{accounting,score34}.py')
    record = {key: plan[key] for key in ('ops', 'nodes', 'edges', 'path', 'regime', 'invariant', 'structural_changes')}
    record.update(schema='attr11/t34/observed/1', deployment=False, price_changes=[], predicted_delta=prior,
                  measured_delta=observed, evidence=evidence, units='ln(T/S); requests per million padded FLOPs; '
                  'intensities in bytes per 512 padded FLOPs; nominal 2.1 GHz.',
                  caveat=plan['caveat'] + ' Tree only. No separate conversion. No new latency labels or deployment.')
    publish(OBSERVED, encode(atlas.rounded(record)), write and not OBSERVED.exists())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)
