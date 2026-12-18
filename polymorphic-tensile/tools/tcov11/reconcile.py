#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.reconcile [--preview | --write --ledger]."""

import argparse
from collections import Counter, defaultdict

from ga3_10.roster import blob
from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import IDENTITY, compact, save
from perfwave9.panel_d import token
from tcov11 import admit, census, limits, results


OUTPUT = census.OUT / 'residual-outcomes.json'
EXTENSIONS = {'x4t': 'L11', 'x4e': 'L12', 'x4v': None, 'x4m': 'L13', 'x4p': 'L14'}


def load(path, evidence):
    raw = verified(path, 'HEAD')
    evidence[str(path.relative_to(ROOT))] = sha(raw)
    return parse(raw)


def released(name, files, evidence):
    ledger = census.OUT / (name + '-exclusions.json')
    report = load(ledger, evidence)
    guard = load(ROOT / 'graph/edits' / ('codex-tcov11-' + name + '-interface.json'), evidence)
    require(report['extension'] == name and guard['evidence']['sha256'] == evidence[str(ledger.relative_to(ROOT))]
            and guard['correctness']['failed'] == 0 and guard['correctness']['passed'] == 8 * len(report['proofs']),
            'different release or proof count')
    members = set()
    for release in report['releases'].values():
        for header in release['tables'].values():
            path = header.get('path', 'gfx942/GridBased/' + header['file'])
            item = files[path]
            require(not item['extension'] and header['source'] == item['source'] and header['keys'] == item['keys']
                    and header['kernels'] == item['solutions'], 'overlap or changed source')
            item.update(extension=name, scheduled=sum(header['keys_by_schedule'].get(mode, 0) for mode in ('GA2', 'GA3')))
            members.add(path)
    for row in report['proofs'].values():
        require(row['logic_file'] in members, 'public proof outside the release')
        files[row['logic_file']]['proofs'] += 1
    require(len(members) == report['totals']['files'] and sum(files[path]['keys'] for path in members) ==
            report['totals']['exact_keys'], 'release size drift')
    return members


def measured(group, files, members, evidence, seen):
    tag = group.lower()
    admission = load(admit.target(group), evidence)
    outcome = load(ROOT / 'graph/edits' / ('codex-tcov11-' + tag + '-observed.json'), evidence)
    actual, audit = outcome['measured_delta'], outcome['evidence']
    held = census.OUT / ('held-' + tag + '.json')
    price = load(held, evidence)
    raw = blob(admission['plan'], admission['registration'])
    frame = parse(raw)
    require(frame['cohort'] == group and admission['plan_sha256'] == price['plan_sha256'] == sha(raw)
            and audit['forecast'] == evidence[str(held.relative_to(ROOT))] and not any(admission['checks']['hits'].values())
            and 0 <= audit['seconds_to_freeze'] <= 2700 and frame['primary'] == admit.primary(group), 'unbound forecast')
    rows = frame['rows']
    require(len(rows) == actual['bodies'] == admission['checks']['bodies'] and
            {row['id'] for row in rows} == price['rows'].keys() == actual['by_case'].keys() and
            Counter(row['logic_file'] for row in rows) == actual['files'], 'incomplete score population')
    supply = admission['supply']
    if group == 'L11':
        supply = {'gfx942/GridBased/' + supply['file']: supply}
    else:
        supply = supply['files']
    require(members == supply.keys(), 'missing release tables in admission')
    for path, table in supply.items():
        require(sum(table['reasons'].values()) == files[path]['keys'] and table['eligible'] ==
                table['reasons'].get('eligible', 0), 'incomplete key screen')
        files[path].update(eligible=table['eligible'], panel=group, screened=table['reasons'])
    for row in rows:
        item = files[row['logic_file']]
        require(item['panel'] == group and item['extension'] == frame['extension'], 'held outside release')
        item['timed'] += 1
        for field in (*IDENTITY, 'code'):
            value = token(row, field)
            require(value not in seen[field], 'joint held-out overlap: ' + field)
            seen[field].add(value)
    return dict(bodies=len(rows), files=len(actual['files']), modes=admission['checks']['modes'],
                primary=actual['primary'], registration=admission['registration'], forecast=audit['forecast_pin'],
                seconds_to_freeze=audit['seconds_to_freeze'], commitment=audit['commitment'], reveal=audit['evaluator'])


def counts(items):
    total = Counter()
    for item in items:
        total.update(files=1, keys=item['keys'], solutions=item['solutions'], initial_legal=item['initial_legal'],
                     released_files=int(bool(item['extension'])), released_keys=item['keys'] if item['extension'] else 0,
                     scheduled=item['scheduled'], proof_files=int(bool(item['proofs'])), proofs=item['proofs'],
                     eligible_files=int(bool(item['eligible'])), eligible=item['eligible'],
                     timed_files=int(bool(item['timed'])), timed=item['timed'])
    return total


def reconcile(preview=False):
    results.require_closed()
    evidence, panels, files = {}, {}, {}
    initial = load(census.RESIDUAL, evidence)
    refused = load(limits.EDIT, evidence)
    for path, entry in initial['files'].items():
        item = {key: entry[key] for key in ('class_name', 'dtype', 'family', 'layout', 'source', 'keys', 'solutions')}
        item.update(initial_guard=entry['reason'], initial_legal=entry.get('ignoring_history', {}).get('eligible', 0),
                    scheduled=0, eligible=0, proofs=0, timed=0, extension=None, panel=None)
        if path in refused['files']:
            require(refused['files'][path]['source'] == entry['source'], 'changed refusal')
            item['reason'] = refused['classes'][entry['class_name']]['reason']
        elif entry['serialized']:
            item['reason'] = 'No fresh key at T0: ' + entry['reason']
        files[path] = item
    seen = defaultdict(set)
    for name, group in EXTENSIONS.items():
        if preview and not (census.OUT / (name + '-exclusions.json')).exists():
            continue
        members = released(name, files, evidence)
        if group is None:
            vector = load(census.OUT / 'x4e-fresh.json', evidence)['classes']['x4v']
            require(vector['totals']['eligible'] == 0 and vector['files'].keys() == members, 'unexpected vector supply')
            for path in members:
                files[path]['screened'] = vector['files'][path]['reasons']
        elif not preview or (ROOT / 'graph/edits' / ('codex-tcov11-' + group.lower() + '-observed.json')).exists():
            panels[group] = measured(group, files, members, evidence, seen)
    classes = defaultdict(list)
    for item in files.values():
        require(item['timed'] <= item['eligible'] <= item['scheduled'] <= item['keys'], 'coverage order')
        if item['timed']:
            item['reason'] = 'Held out on the incumbent, first acquisition only.'
        elif item['eligible']:
            item['reason'] = 'Eligible before matching, no independent row drawn.'
        elif item['extension']:
            item['reason'] = 'No fresh key after proof and history.' if 'screened' in item else 'Pending admission.'
        elif 'reason' not in item:
            item['reason'] = 'No fresh schedule in the serialized pre-proof screen; not released.'
        classes[item['class_name']].append(item)
    total = counts(files.values())
    require(total['files'] == 210 and total['keys'] == 343620 and total['initial_legal'] == 26 and
            initial['totals']['fresh_keys'] == 0 and total['timed'] == sum(panel['bodies'] for panel in panels.values()),
            'unreconciled source or measurement')
    require(preview or panels.keys() == admit.PANELS.keys(), 'unresolved panel')
    return dict(schema='tcov11/residual-outcomes/1', totals=total, files=files, panels=panels, evidence=evidence,
                classes={name: counts(items) for name, items in classes.items()},
                units='Initial legal ignores history. Released counts whole new tables; scheduled precedes shape guards. '
                      'Eligible at each draw, before matching. Timed counts independent first observations, not repeats. '
                      'No claim of eligibility for unreleased tables. No price or zero imputed to a refusal.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--preview', action='store_true')
    mode.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    require(not args.ledger or args.write, 'ledger only at publication')
    result = reconcile(args.preview)
    if not args.preview:
        save(OUTPUT, compact(result), args.write)
    print(sha(compact(result)), result['totals'], sorted(result['panels']))
    if args.ledger:
        census.ledger('outcomes', OUTPUT, result['units'], totals=result['totals'], panels=sorted(result['panels']))
