"""Usage: masked python3 -B -m sweep12s.edit S02 [--write]."""

import argparse
import json
from statistics import median

from graph_origami.evidence import ROOT, parse, require, sha
from sweep12s.register import path


def edit(group):
    files = {suffix: path(group, suffix) for suffix in (
        'plan.json', 'screen.json', 'jobs.json', 'packets.tsv', 'gate.json', 'prices.json',
        'timed-freeze.json', 'commitment.json', 'labels.jsonl', 'trace.json', 'score.json')}
    prices = files['prices.json'].read_bytes()
    rows = parse(prices)['rows']
    gate = parse(files['gate.json'].read_bytes())
    require(rows.keys() == gate['rows'].keys(), 'incomplete prices')
    record = dict(id='codex-sweep12s-' + group.lower(), architecture='gfx942', binding=gate['binding'],
                  status='forecast', regime='X1 scalar fp8/bf8 GA2/GA3 protected USO, batch one',
                  ops=['rewire incumbent natural GlobalSplitU to serialized target parts; retain body, tile, DepthU and USO'],
                  nodes=['GlobalSplitU', 'WORKSPACE', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'POSTGSU', 'TIME'],
                  edges=['req:GlobalSplitU->WORKSPACE', 'perf:GlobalSplitU->GRID_FILL', 'perf:GRID_FILL->TIME',
                         'perf:GlobalSplitU->REDUCTION_TRAFFIC', 'perf:REDUCTION_TRAFFIC->TIME', 'perf:POSTGSU->TIME'],
                  path='serialized S/T launch -> grid fill, reduction traffic, post kernel -> frozen P1 671aebfb541 endpoint cycles -> 100*(T/S-1)',
                  predicted_delta=dict(source='prices.json:rows[case].predicted_delta', sha256=sha(prices),
                                       median_pct=median(row['predicted_delta'] for row in rows.values())),
                  measured_delta=None, evidence=[str(file.relative_to(ROOT)) for file in files.values() if file.exists()])
    if group == 'S05':
        record['regime'] = 'C20 X3 Equality Float and packed A, GA2 1->2, protected USO, batch one'
    elif int(group[1:]) >= 7:
        record['regime'] = 'X3f GridBased Single native f32, GA2 1->2, protected USO, batch one'
    if files['score.json'].exists():
        score = parse(files['score.json'].read_bytes())
        seal = parse(files['commitment.json'].read_bytes())
        require(score['binding'] == gate['binding'] and seal['forecast_sha256'] == sha(prices) and
                seal['labels_sha256'] == sha(files['labels.jsonl'].read_bytes()), 'edit mismatch')
        record.update(status='revealed', primary=score['magnitude']['P1 minus zero'],
                      measured_delta=dict(source='labels.jsonl:observed by case', sha256=seal['labels_sha256'],
                                          median_pct=score['all']['median_observed_pct']))
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    record = edit(args.group)
    target = ROOT / 'graph/edits' / (record['id'] + '.json')
    text = json.dumps(record, indent=2) + '\n'
    if args.write:
        target.write_text(text)
    require(target.read_text() == text, 'edit drift')
