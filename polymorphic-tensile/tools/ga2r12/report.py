"""Usage: tools/cover11/cpu.sh python3 -B -m ga2r12.report [--write]. Public H0 replay without native builds."""

import argparse
from collections import Counter
from statistics import median

from ga2r12 import exposed
from ga3_10.frontier import CYCLES_PER_US
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha


EDIT = ROOT / 'graph/edits/codex-ga2r12-h0.json'


def rank(rows, method):
    ordered = sorted(rows, key=lambda row: row['predicted_pct'][method])
    return {str(pct): dict(pairs=round(len(rows) * pct / 100),
                           gains=sum(row['resolved'] and row['observed'] < 0
                                     for row in ordered[:round(len(rows) * pct / 100)]))
            for pct in (10, 30, 50)}


def endpoints(rows):
    def pair(function):
        return [median(function(row, index) for row in rows) for index in range(2)]

    def error(row, index):
        return row['cycles']['P1'][index] / CYCLES_PER_US - row['median_us'][index]

    return dict(n=len(rows), outputs=Counter(row['out'] for row in rows),
                median_k=median(row['mnk'][2] for row in rows), median_mn=median(row['elements'] for row in rows),
                measured_us=pair(lambda row, index: row['median_us'][index]),
                P1_bias_us=pair(error), P1_over_count=[sum(error(row, index) > 0 for row in rows) for index in range(2)],
                clock_delta_pct=pair(lambda row, index: 100 * (row['cycles']['B'][index] / row['cycles']['P1'][index] - 1)),
                predicted_pct={method: median(row['predicted_pct'][method] for row in rows) for method in ('P1', 'B')})


def diagnostic(rows):
    matches = [row for row in rows if row['service']]
    return dict(ranking={method: rank(rows, method) for method in exposed.METHODS},
                gains=endpoints([row for row in rows if row['resolved'] and row['observed'] < 0]),
                slower=endpoints([row for row in rows if row['resolved'] and row['observed'] > 0]),
                post=dict(n=len(matches), larger=sum(row['service']['post'] > row['native_post'] for row in matches),
                          floor_binds=sum(row['service']['write'] > row['paid_epilogue']['F0'] for row in matches),
                          native_us=median(row['native_post'] / CYCLES_PER_US for row in matches),
                          R17_us=median(row['service']['post'] / CYCLES_PER_US for row in matches)))


def report():
    raw = (exposed.OUT / 'h0-rows.jsonl').read_bytes()
    document = (exposed.OUT / 'h0.json').read_bytes()
    results = parse(document)
    require(sha(raw) == results['rows_sha256'] and results['model'] == exposed.P1, 'changed estimates')
    rows = list(map(parse, raw.splitlines()))
    summaries = {}
    for site in exposed.SOURCES:
        same = [row for row in rows if row['site'] == site]
        require(exposed.strata(same) == results['sites'][site], 'different H0 statistics')
        summaries[site] = diagnostic(same)
    return dict(schema='ga2r12/descriptive/1', edit='gsu_strict', deployment=False,
                regime='Exposed gfx942 static 304 CU 750 W USO1 GA2 2->1. No cross-machine pooling or new timing.',
                ops=['Keep the same incumbent, change the split only', 'Cross service and clock with P1 fallbacks'],
                nodes=['GlobalSplitU', 'GlobalAccumulation', 'GRID_FILL', 'POSTGSU', 'REDUCTION_TRAFFIC',
                       'L2_MISS_BYTES', 'TIME'], structural_changes=[],
                edges=['perf:REDUCTION_TRAFFIC->TIME', 'perf:GRID_FILL->TIME', 'perf:L2_MISS_BYTES->TIME'],
                predicted_delta=dict(path='A: credit S native post, replace with matched R17 and incremental write floor; '
                                     'B: Fp8 both arms; C: both where supported. No refill. T/S time ratio minus one.',
                                     source='graph/codex-ga2r12/h0-rows.jsonl:cycles,predicted_pct,clock_abstain,post_abstain'),
                measured_delta=dict(source='Same rows: observed in percent, resolved; median_us=[S,T] diagnostic only.',
                                    provenance='Original exposed first passes; A/C retrospective and not validation.',
                                    ranking='Top 10/30/50 percent by ascending predicted delta, stable plan order. '
                                    'Counts of edits and resolved gains, not verification time.',
                                    endpoints='All pairs in [S,T] order. Bias is predicted minus measured, per row.',
                                    sites=summaries),
                evidence=dict(report='graph/codex-ga2r12/h0.json:sites (including cell, logic_file and batch)',
                              report_sha256=sha(document), rows_sha256=sha(raw), contract='notes/codex-ga2r12.md:H−1'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    publish(EDIT, encode(report()), parser.parse_args().write)
