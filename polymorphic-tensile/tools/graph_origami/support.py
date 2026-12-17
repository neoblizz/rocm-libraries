"""Usage: tools/origami_eval.py support [--write]. S1 support partition of the old stock archive."""

from collections import Counter

from graph_origami.evidence import OUT, encode, publish
from graph_origami.outcomes import rows_and_receipt
from graph_origami.score import evaluation


def classify(row):
    if row['refusal']:
        return 'unsupported.' + row['refusal']
    if row['family'] == 'streamk+ws' and not row['grid_match']:
        return 'unsupported.launch'
    if row['prices']['stock'] == 0:
        return 'projected_tie'
    return 'priced_grid_proxy' if row['grid_match'] else 'unsupported.launch'


def support(write):
    rows, receipt = rows_and_receipt()
    result = dict(schema='graph-origami/support/1', receipt=receipt,
                  scope='S1 retrospective. Grids are necessary, not sufficient. No strict flag-free pair.',
                  cases={row['id']: classify(row) for row in rows}, cohorts={})
    for cohort in ('E', 'STRUCT', 'M4'):
        panel = [row for row in rows if row['cohort'] == cohort]
        movers = [row for row in panel if classify(row) == 'priced_grid_proxy']
        result['cohorts'][cohort] = dict(counts=Counter(map(classify, panel)),
                                         moving_only=evaluation(movers, ['zero', 'p3_structure', 'stock']))
        print(cohort, result['cohorts'][cohort]['counts'])
    publish(OUT / 'stock-support.json', encode(result), write)
