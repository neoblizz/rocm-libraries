#!/usr/bin/env python3
"""Usage: masked python3 -B -m sweep13.edit [--write]. Record frozen predictions, then verified firsts."""

import argparse
from statistics import median

from graph_origami.evidence import ROOT, parse, require, sha
from perfwave9.panel import compact
from sweep13.register import path


REGIMES = {'P17': 'B8 Half E + ReLU', 'P19': 'B9e NN gradient B',
           'P20': 'B3 FNUZ Equality, F allocation', 'K01': 'C9 X1-F scalar fp8/bf8 residual'}


def destination(group):
    return ROOT / 'graph/edits' / f'codex-sweep13-{group.lower()}.json'


def record(group):
    names = ['plan.json', 'screen.json', 'jobs.json', 'packets.tsv', 'gate.json', 'prices.json',
             'timed-freeze.json', 'commitment.json', 'labels.jsonl', 'trace.json', 'score.json']
    files = {name: path(group, name) for name in names}
    prices = parse(files['prices.json'].read_bytes())
    gate = parse(files['gate.json'].read_bytes())
    require(prices['gate_sha256'] == sha(files['gate.json'].read_bytes()) and
            prices['rows'].keys() == gate['rows'].keys(), 'unbound forecasts')
    predicted = {case: value['predicted_delta'] for case, value in prices['rows'].items()}
    nodes = ['GlobalSplitU', 'WORKSPACE', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'POSTGSU', 'TIME']
    edges = ['req:GlobalSplitU->WORKSPACE', 'perf:GlobalSplitU->GRID_FILL', 'perf:GRID_FILL->TIME',
             'perf:GlobalSplitU->REDUCTION_TRAFFIC', 'perf:REDUCTION_TRAFFIC->TIME', 'perf:POSTGSU->TIME']
    if group in ('P17', 'P19'):
        nodes.append('EPILOGUE')
        edges.extend(['perf:POSTGSU->EPILOGUE', 'perf:EPILOGUE->TIME'])
    result = dict(id='codex-sweep13-' + group.lower(), architecture='gfx942', binding=gate['binding'],
                  status='forecast', regime=REGIMES[group] + ', batch one, protected USO', nodes=nodes, edges=edges,
                  ops=['rewire GlobalSplitU natural -> parts per plan row; retain incumbent tile, DepthU and body'],
                  path='serialized S/T -> grid fill, reduction traffic, post kernel and applicable epilogue -> '
                       '671aebfb541 P1 with frozen binding -> 100*(T/S-1); prices.json:rows[case].path',
                  predicted_delta=dict(sha256=sha(files['prices.json'].read_bytes()), pct=predicted,
                                       median_pct=median(predicted.values())), measured_delta=None,
                  evidence=[str(file.relative_to(ROOT)) for file in files.values() if file.exists()])
    if files['score.json'].exists():
        score = parse(files['score.json'].read_bytes())
        seal = parse(files['commitment.json'].read_bytes())
        raw = files['labels.jsonl'].read_bytes()
        measured = {row['case']: row['observed'] for row in map(parse, raw.splitlines())}
        require(score['binding'] == gate['binding'] and seal['forecast_sha256'] == result['predicted_delta']['sha256']
                and seal['labels_sha256'] == sha(raw) and measured.keys() == predicted.keys(), 'unsealed data')
        result.update(status='revealed', primary=score['magnitude']['P1 minus zero'],
                      measured_delta=dict(pct=measured, median_pct=median(measured.values()), sha256=sha(raw)))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    for group in REGIMES:
        edit = record(group)
        if parser.parse_args().write:
            destination(group).write_bytes(compact(edit))
        else:
            require(destination(group).read_bytes() == compact(edit), 'different graph record')
        print(group, edit['status'], edit['predicted_delta']['median_pct'])
