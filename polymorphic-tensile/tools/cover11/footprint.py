#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cover11.footprint L3 [--write --ledger]. No label inputs."""

import argparse
from collections import Counter, defaultdict

from cover11 import census
from ga3_10.roster import blob
from graph_origami.evidence import parse, require, sha
from perfwave9.panel import compact, save


def summarize(rows, screen):
    files = screen['files']
    selected = defaultdict(Counter)
    totals = Counter()
    strata = {axis: defaultdict(Counter) for axis in ('dtype', 'layout', 'macro', 'size', 'direction')}
    for row in rows:
        cell = row['macro_class'] + '/' + row['size_class']
        require(cell == row['stratum'] and row['logic_file'] in files, 'different file or cell')
        selected[row['logic_file']][cell + '/' + row['noise_cell']] += 1
    require(len(rows) == len({row['body'] for row in rows}) == screen['selected']
            and len(selected) == screen['selected_files'], 'not one row per unique body')
    reasons = Counter()
    for file, details in files.items():
        source = Counter(files=1, solutions=details['solutions'], exact_keys=details['keys'],
                         file_cells=len(details['by_stratum']))
        cells = details['by_stratum']
        require(sum(sum(item.values()) for item in cells.values()) == source['exact_keys'], 'key count drift')
        for counts in cells.values():
            reasons.update(counts)
        require(details['selected'] == dict(selected[file]) and selected[file] <= Counter(details['eligible']),
                'selected stratum outside supply')
        for field in ('eligible', 'selected'):
            covered = set()
            for bucket, count in details[field].items():
                cell, mode, split = bucket.rsplit('/', 2)
                macro, size = cell.split('/', 1)
                require(cell in cells and count > 0, 'missing cell or invalid count')
                covered.add(cell)
                for axis, value in [('macro', macro), ('size', size), ('direction', mode + '/' + split)]:
                    strata[axis][value][field] += count
                source[field] += count
            source[field + '_cells'] += len(covered)
            source[field + '_files'] += int(bool(covered))
        require(source['eligible'] == sum(cell.get('eligible', 0) for cell in cells.values()), 'eligible drift')
        for axis in ('dtype', 'layout'):
            strata[axis][details[axis]].update(source)
        totals.update(source)
    require(dict(reasons) == screen['reasons'] and totals['eligible_cells'] == screen['eligible_cells']
            and totals['selected_cells'] == screen['selected_cells'] and totals['selected'] == screen['selected']
            and {key: item['selected'] for key, item in strata['direction'].items() if item['selected']}
            == screen['directions'], 'screen count drift')
    return dict(totals=totals, reasons=reasons, strata=strata)


def report(admission):
    group = admission['cohort']
    artifacts = {}
    for name in ('plan.json', 'screen.json'):
        raw = blob(f'graph/eval11/{group.lower()}-{name}', admission['peer'])
        require(sha(raw) == admission['peer_sha256'][name], 'panel source drift')
        artifacts[name] = parse(raw)
    frame = artifacts['plan.json']
    result = summarize(frame['rows'], artifacts['screen.json'])
    require(result['totals']['selected'] == admission['checks']['bodies'], 'unverified selection')
    return dict(schema='cover11/footprint/1', cohort=group, plan=admission['plan_sha256'], peer=admission['peer'],
                screen=frame['screen_sha256'], gate=admission['peer_sha256']['gate.json'],
                units='Eligible counts ExactLogic keys; selected counts distinct registered texts, not key weights. '
                      'Cells are file x macro-area class x problem size. No timing labels.', **result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    tag = args.group.lower()
    admission = parse((census.OUT / (tag + '-admission.json')).read_bytes())
    require(admission['cohort'] == args.group, 'different cohort')
    result = report(admission)
    target = census.OUT / (tag + '-footprint.json')
    save(target, compact(result), args.write)
    print(sha(target.read_bytes()), result['totals'])
    if args.ledger:
        census.ledger(tag + '-footprint', target, result['units'], **result['totals'], strata=result['strata'],
                      reasons=result['reasons'], checks=admission['checks'], timing_labels=0)


if __name__ == '__main__':
    main()
