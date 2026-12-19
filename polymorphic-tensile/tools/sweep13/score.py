#!/usr/bin/env python3
"""Usage: masked python3 -B -m sweep13.score [--write]. Verify seals and score all revealed firsts."""

import argparse
from collections import defaultdict
import json
import subprocess

from eval10 import score
from eval12 import coverage, history
from eval12.score import describe
from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact, uid_number
from sweep13 import edit
from sweep13.register import OUT, OWN, path


def identity(row):
    return dict(case=row['id'], uid=str(uid_number(row['uid'])), symbol=row['symbol'], problem=row['problem'],
                body=row['body'], file=row['logic_file'])


def join(frame, raw):
    for row, label in zip(frame['rows'], map(parse, raw.splitlines()), strict=True):
        require(row['id'] == label['case'] and all(row[key] == label[key] for key in
                ('uid', 'body', 'symbol', 'logic_file', 'problem', 'ga', 'natural', 'parts')), 'identity drift')
        yield row, label


def baseline():
    sources, files, seen = {}, set(), []
    for lane in 'ps':
        source = ROOT / f'graph/codex-sweep12{lane}'
        raw = verified(source / 'coverage.json', 'HEAD')
        ledger = parse(raw)
        sources[lane] = sha(raw)
        files.update(ledger['files'])
        if lane == 'p':
            base = ledger['cumulative']
            continue
        require(ledger['prior_sha256'] == sha(verified(coverage.INDEX, 'HEAD')), 'different shared baseline')
        for panel, item in ledger['panels'].items():
            frame = parse(verified(source / (panel.lower() + '-plan.json'), 'HEAD'))
            labels = verified(source / (panel.lower() + '-labels.jsonl'), 'HEAD')
            require(item['labels_sha256'] == sha(labels), 'prior Slurm seal')
            seen.extend(identity(row) for row, _ in join(frame, labels))
        require(coverage.counts(seen) == ledger['sweep'], 'prior Slurm drift')
    require(base['n'] == 36989 and len(seen) == 5900 and len(files) == 158, 'prior counts')
    return dict(sources=sources, kernels=base['n'] + len(seen), files=len(files)), files


def evaluate(group):
    def read(name):
        return parse(verified(path(group, name + '.json'), OWN))

    frame, prices, seal, gate = map(read, ['plan', 'prices', 'commitment', 'gate'])
    raw = path(group, 'labels.jsonl').read_bytes()
    trace = parse(path(group, 'trace.json').read_bytes())
    require(sha(raw) == seal['labels_sha256'] and seal['forecast_sha256'] == sha(compact(prices)) and
            prices['plan_sha256'] == sha(compact(frame)) and prices['gate_sha256'] == sha(compact(gate)) and
            trace['receipt_sha256'] == seal['receipt_sha256'] and not trace['gate_fingerprint_changes'] and
            trace['binding'] == gate['binding'] == read('timed-freeze')['binding'] and trace['after_push_s'] >= 60,
            'seal, chronology or node mismatch')
    seed = frame['primary']['seed']
    singleton = group in ('P19', 'P20')
    require(seed == 13000 + int(group[1:]) and frame['primary']['draws'] == (0 if singleton else 10000) and
            not any(frame['history']['joint_all']['hits'].values()), 'registration drift')
    rows = []
    for row, label in join(frame, raw):
        item = prices['rows'][row['id']]
        require((label['repeat'] is not None) == (row['id'] in frame['replicate']), 'replica drift')
        rows.append(dict(label, stratum=row['stratum'], predicted_pct=dict(P1=item['predicted_delta'],
                         F0=item['delta_pct']['F0'], zero=item['delta_pct']['zero'])))
    result = dict(panel=group, seed=seed, binding=trace['binding'], utilization=trace['utilization'],
                  draws=frame['primary']['draws'], bodies=len(rows), labels_sha256=sha(raw))
    methods = ['P1', 'F0', 'zero']
    if singleton:
        only, = rows
        require(only['resolved'] is None and only['repeat'] is not None, 'no singleton resolution')
        errors = {key: abs(score.log_ratio(value) - score.log_ratio(only['observed']))
                  for key, value in only['predicted_pct'].items()}
        result.update(all=dict(n=1, median_observed_pct=only['observed'], median_abs_log_error=errors),
                      magnitude={key + ' minus zero': dict(difference=errors[key] - errors['zero'], interval95=None)
                                 for key in ('P1', 'F0')}, passed=None, scope='descriptive singleton only')
    else:
        stats = score.paired(rows, methods, seed, [('P1', 'zero'), ('F0', 'zero')])
        result.update(all=describe(rows), magnitude=stats, passed=stats['P1 minus zero']['interval95'][1] < 0)
        for field in ('logic_file', 'stratum'):
            cells = defaultdict(list)
            for item in rows:
                cells[item[field]].append(item)
            result[field] = {name: describe(values) for name, values in cells.items()}
    return result, [identity(row) for row in frame['rows']]


def publish(write):
    prior, files = baseline()
    available = parse(verified(ROOT / 'graph/eval10/l-census.json', history.BASE))['files']
    seen, panels = [], {}

    def output(file, data):
        if write:
            file.write_bytes(compact(data))
        else:
            require(file.read_bytes() == compact(data), 'changed ' + file.name)

    for group in edit.REGIMES:
        if not path(group, 'labels.jsonl').exists():
            continue
        result, firsts = evaluate(group)
        raw = verified(path(group, 'prices.json'), OWN)
        projection = {case: dict(P1=item['predicted_delta'], F0=item['delta_pct']['F0'], zero=item['delta_pct']['zero'])
                      for case, item in parse(raw)['rows'].items()}
        output(path(group, 'release.json'), dict(schema='sweep13/replay/1', prices_sha256=sha(raw), rows=projection))
        output(path(group, 'score.json'), result)
        output(edit.destination(group), edit.record(group))
        seen.extend(firsts)
        files.update(row['file'] for row in firsts)
        panels[group] = dict(**coverage.counts(firsts), labels_sha256=result['labels_sha256'],
                             score_sha256=sha(compact(result)), cumulative_kernels=prior['kernels'] + len(seen),
                             cumulative_files=len(files), utilization=result['utilization'])
        event = dict(kind='sweep13_score', panel=group, arch='gfx942', bodies=len(firsts), sha256=sha(compact(result)),
                     labels_sha256=result['labels_sha256'], node_sha256=result['binding']['node_sha256'])
        matches = [entry for entry in map(parse, coverage.LEDGER.read_bytes().splitlines())
                   if entry['kind'] == event['kind'] and entry['panel'] == group]
        if write and not matches:
            subprocess.run([ROOT / 'orchestration/bin/ptq', 'ledger-add', json.dumps(event)], check=True)
        else:
            require(len(matches) == 1 and event.items() <= matches[0].items(), 'ledger mismatch')
        print(group, result['magnitude'], result['passed'], prior['kernels'] + len(seen), len(files))
    require(files <= available.keys() and len(available) == 859, 'denominator')
    output(OUT / 'coverage.json', dict(schema='sweep13/coverage/1', prior=prior, sweep=coverage.counts(seen),
           panels=panels, files=sorted(files), denominator=len(available),
           cumulative=dict(n=prior['kernels'] + len(seen), files=len(files)),
           scope='Pool cumulative + Slurm-only S firsts + sealed sweep13 firsts. No repeats or gates.'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    publish(parser.parse_args().write)
