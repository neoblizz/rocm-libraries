#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.report SCORE_PIN. Print tables from a published score."""

import argparse

from graph_origami.evidence import encode, parse, require, sha, verified
from splitcost.inventory import EDITS, LOCAL, PRIMARY
from splitcost.prepare import published
from splitcost.protocol import OUT
from splitcost.register import STRATA
from splitcost.score import FREEZE, FROZEN_SHA


def cell(stat, digits=3, interval=True):
    if stat['estimate'] is None:
        return '—'
    value = f"{stat['estimate']:.{digits}f}"
    if interval and stat['ci95']:
        low, high = stat['ci95']
        value += f' [{low:.{digits}f}, {high:.{digits}f}]'
    return value


def line(*fields):
    print('|', ' | '.join(map(str, fields)), '|')


def header(*fields):
    print()
    line(*fields)
    line(*(['---'] * len(fields)))


def transfer(data):
    for arch in (PRIMARY, LOCAL):
        group = data['arches'][arch]['groups']['transfer']
        for unit in ('uid', 'problem'):
            stats = group[unit]
            yield arch, f"{unit} ({stats['count']})", stats


def cuts(row):
    if row['exact']:
        return ('exact',)
    coverage = 'extrapolated' if row['extrapolated'] else 'inside'
    return 'transfer', row['stratum'], row['layout'], coverage


def tables(data):
    header('Arch', 'Unit', 'Log loss vs zero', 'Log loss vs ext', 'Signed-change error vs zero (pp)',
           'Absolute-size error vs zero (pp)')
    for arch, unit, stats in transfer(data):
        model = stats['models']['ext+cost']
        line(arch, unit, cell(model['vs_zero']['loss'], 4), cell(model['vs_ext']['loss'], 4),
             cell(model['vs_zero']['signed_change_mae_pp'], 2), cell(model['vs_zero']['absolute_size_mae_pp'], 2))

    header('Arch', 'Unit', 'Price', 'Log loss', 'Log bias', 'Spearman', 'Change / size error (pp)',
           'Sign hit', 'Within floor: change / size')
    for arch, unit, stats in transfer(data):
        for name in ('zero', 'ext', 'ext+cost', 'ext+round'):
            model = stats['models'][name]
            errors = ' / '.join(cell(model[key + '_mae_pp'], 2, False) for key in ('signed_change', 'absolute_size'))
            within = ' / '.join(cell(model[key + '_within_floor'], 3, False) for key in ('signed', 'absolute'))
            line(arch, unit, name, cell(model['loss']), cell(model['bias_log']), cell(model['rank']),
                 errors, cell(model['sign_accuracy'], 3, False), within)

    header('Arch', 'Cut', 'Complete / assigned', 'Beyond 1 / 2 floors', 'Faster: price / raw / resolved',
           'Predicted %', 'Observed %', 'Sign hit', 'Log loss vs zero')
    for arch in (PRIMARY, LOCAL):
        groups = data['arches'][arch]['groups']
        for name in ('transfer', *STRATA, 'inside', 'extrapolated', 'NN', 'TN', 'exact'):
            if name not in groups or not groups[name]['complete']:
                continue
            group = groups[name]
            stats = group['problem']
            model = stats['models']['ext+cost']
            count = stats['count']
            faster = round(count * model['predicted_speedups']['estimate'])
            resolved = round(count * stats['speedups']['estimate'])
            sample = [row for row in data['rows'] if row['arch'] == arch and 'observed' in row and name in cuts(row)]
            require(len(sample) == count, 'wrong stratum denominator')
            observed = sum(row['observed'] < 0 for row in sample)
            above = ' / '.join(str(round(count * stats[key + '_resolved']['estimate'])) for key in ('sign', 'size'))
            line(arch, name, f"{count} / {group['assigned']}", above, f'{faster} / {observed} / {resolved}',
                 cell(model['predicted'], 2), cell(stats['observed'], 2), cell(model['sign_accuracy']),
                 cell(model['vs_zero']['loss']))


def report(pin):
    published(pin, FREEZE)
    scores = parse(verified(OUT / 'scores.json', pin))
    edit = parse(verified(EDITS / 'codex-splitcost-test.json', pin))
    require(scores['freeze'] == FREEZE and scores['freeze_sha256'] == FROZEN_SHA
            and sha(encode(scores)) == edit['evidence']['graph/splitcost/scores.json']
            and all(row['prices'] is None or row['prices']['stock'] == row['prices']['zero'] for row in scores['rows']),
            'mismatched edit, scores or control')
    tables(scores)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('score_pin')
    report(parser.parse_args().score_pin)
