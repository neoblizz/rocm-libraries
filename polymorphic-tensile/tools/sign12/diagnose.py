"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.diagnose [--write]. Exposed panels, no SG2 input."""

import argparse
from collections import defaultdict
from math import isclose, log1p
from statistics import median

from graph_origami.evidence import encode, publish, require, sha
from model12 import replay
from perfwave9.panel import compact
from sign12 import exposed


P10 = 'c5fbceab18c39db37006158108112e6df368b21c'


def counts(rows, key='predicted'):
    calls = [row for row in rows if row[key] < 0]
    wins = sum(row['gain'] for row in calls)
    losses = sum(row['loss'] for row in calls)
    gains = sum(row['gain'] for row in rows)
    strict = sum(row['resolved'] and row[key] * row['observed'] > 0 for row in rows)
    return dict(n=len(rows), gains=gains, missed=gains - wins, calls=len(calls), wins=wins, losses=losses,
                unresolved_calls=len(calls) - wins - losses, net=wins - losses, strict=strict,
                always_slower=sum(row['loss'] for row in rows))


def split_by(rows, classifier, reduce=counts):
    buckets = defaultdict(list)
    for row in rows:
        buckets[classifier(row)].append(row)
    return {group: reduce(items) for group, items in buckets.items()}


def cell(row):
    return f"GA{row['ga']}/{row['edit']}"


def schedule(row):
    return f"g{row['split']}/LSU{row['lsu']}/{row['trips']:g}"


def bill(rows):
    for row in rows:
        require(isclose(row['main_log'] + row['reduction_log'], log1p(row['predicted'] / 100), abs_tol=1e-12),
                'bill does not telescope')
    fields = ('before', 'after', 'charge', 'main_log', 'reduction_log', 'clock_log', 'predicted', 'observed')
    return dict(**counts(rows), median={key: median(row[key] for row in rows) for key in fields},
                median_gap_cycles=median(row['after'] - row['before'] for row in rows))


def category(row):
    if row['gain']:
        return 'win' if row['predicted'] < 0 else 'missed'
    if row['loss']:
        return 'false-call' if row['predicted'] < 0 else 'slower'
    return 'unresolved'


def strata(rows):
    return dict(overall=counts(rows), cells=split_by(rows, cell),
                panel=split_by(rows, lambda row: row['panel'] + '/' + cell(row)),
                operands=split_by(rows, lambda row: cell(row) + '/' + row['operand']),
                output=split_by(rows, lambda row: cell(row) + '/' + row['out']),
                ga3_removal=split_by([row for row in rows if cell(row) == 'GA3/remove'], schedule),
                scalar=split_by([row for row in rows if cell(row) == 'GA3/remove' and row['scale'] == 'Scalar'],
                                lambda row: row['panel'] + '/' + ('fixed-short' if schedule(row) == 'g2/LSU4/4'
                                                                  else 'other')))


def diagnose(rows):
    earlier = [row for row in rows if row['panel'] in exposed.S33]
    history = [row for row in earlier if row['edit'] == 'remove']
    sg = [row for row in rows if row['panel'] == 'SG']
    removal = [row for row in sg if row['edit'] == 'remove']
    sweep = [row for row in rows if row['panel'] in exposed.SWEEP]
    for items, key, expected in ((history, 'historical', (448, 144, 73, 56, 15)),
                                 (removal, 'predicted', (123, 28, 13, 12, 3))):
        report = counts(items, key)
        require(tuple(report[field] for field in ('gains', 'calls', 'wins', 'losses', 'unresolved_calls')) == expected,
                'prior denominator drift')
    return dict(s33_historical=counts(history, 'historical'), s33_replay=strata(earlier), sg=strata(sg), sweep=strata(sweep),
                sg_bills=split_by(removal, lambda row: f"GA{row['ga']}/g{row['split']}/{category(row)}", bill),
                sg_fixed=split_by([row for row in removal if row['ga'] == 3 and schedule(row) == 'g2/LSU4/4'],
                                  category, bill),
                sg_gains=[row['case'] for row in removal if row['gain']])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    inputs, rows = {}, []
    for group in (*exposed.S33, 'SG', *exposed.SWEEP):
        batch, hashes = exposed.collect(group, P10)
        inputs[group] = dict(files=hashes, projection=sha(compact(batch)), n=len(batch))
        rows.extend(batch)
        print(group, len(batch), flush=True)
    result = dict(schema='sign12/diagnosis/1', exposed=exposed.BASE, sweep_pin=P10, p1=replay.FREEZE,
                  inputs=inputs, description='GA3 schedule: serialized split count, LocalSplitU, K/(DepthU*g). '
                  'Short fixed is the exposed g2/LSU4/four-trip cell; not an estimated cutoff.', **diagnose(rows))
    publish(exposed.OUT / 'diagnosis.json', encode(result), args.write)


if __name__ == '__main__':
    main()
