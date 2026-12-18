#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.release x4e x4v [--write --ledger]."""

import argparse
from collections import Counter, defaultdict
import re
from unittest.mock import patch

from cover11 import coverage as parent, report
from ga3_10.roster import blob
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import IDENTITY, compact, save
from perfwave9.panel_d import token
from perfwave9.trace import metadata
from tcov11 import census, closure, dense, fresh, mixed


def gate(tag):
    result = parse((census.OUT / (tag + '-gate.json')).read_bytes())
    run = result['run']
    pin = run['commit']
    require(re.fullmatch('[a-f0-9]{40}', pin) and run['codes'] == [0] and result['device'].startswith('DEVICE gfx942 304 '),
            'different probe or failed run')
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-tcov11')
    metadata([run['before'], run['after']])
    path = ROOT / 'graph/edits' / ('codex-tcov11-' + tag + '.json')
    raw = verified(path, pin)
    book = parse(blob('orchestration/ledger/frozen.json', pin))
    require(sha(raw) == book[str(path.relative_to(ROOT.parent))]['sha256'], 'not frozen at dispatch')
    prediction = parse(raw)
    if tag == 'x4pa':
        require(prediction['evidence']['proof_screen'] == sha(verified(census.OUT / 'x4p-screen.json', pin)),
                'changed plain control exclusions')
    files = {key: verified(census.OUT / (tag + '-' + key), pin) for key in ('plan.json', 'jobs.json', 'packets.tsv',
                                                                         'selector.json')}
    require(prediction['evidence']['inputs'] == {key: sha(value) for key, value in files.items()}
            and result['rows'].keys() == prediction['predicted_delta'].keys()
            and run['jobs_sha256'] == sha(files['jobs.json']), 'changed proof or jobs')
    frame = parse(files['plan.json'])
    stream = files['packets.tsv']
    require(frame == mixed.draw(tag) and mixed.cpu_pack(frame) == stream and mixed.reciprocal(frame, stream) ==
            parse(files['selector.json']), 'selector control or specimen drift')
    jobs = parse(files['jobs.json'])
    build = mixed.receipt(frame, stream.decode(), census.DATA / ('pool-' + mixed.abi(frame) + '.log'))
    require(build == jobs['build'], 'build drift')
    parent.check_gate(frame['rows'], result, jobs)
    return pin


def coverage(name):
    pin = gate(name + 'a')
    with patch.multiple(parent, census=census, inventory=dense, releases=dense, wire=mixed):
        data = parent.coverage(name, 1)
    codes = {}
    for job in dense.tables(sorted(data['releases'])):
        header, items, choices = dense.build(job, name)
        require(header['keys'] == len(choices) and header['solutions'] == len(items), 'incomplete alias directory')
        for item in items.values():
            body, code = (item['abi'][key] for key in ('body', 'code'))
            require(codes.setdefault(body, code) == code, 'conflicting text extents')
    texts = {codes[body] for body in data['keys']['body']}
    require({body for body, code in codes.items() if code in texts} == set(data['keys']['body']),
            'unpadded proof alias outside closure')
    data['trimmed'] = dict(keys=sorted(texts), unpadded=len(set(codes.values())), mapping_sha256=sha(compact(codes)),
                           direct={case: codes[row['body']] for case, row in data['proofs'].items()})
    data['dispatch'] = pin
    return data


def summaries(name, blocked):
    files, modes, totals = {}, Counter(), Counter()
    distinct = defaultdict(set)
    sources = parse(census.OUTPUT.read_bytes())['files']
    for job in dense.tables(sorted(dense.groups(name))):
        header, items, choices = dense.load(job)
        counts, directions, strata = Counter(), Counter(), defaultdict(Counter)
        for shape, index in choices:
            item = items[index]
            reason = dense.schedule(item, blocked)
            if not reason:
                reason, row = dense.candidate(shape, item, blocked)
                if row:
                    for field in (*IDENTITY, 'code'):
                        value = token(row, field)
                        require(value not in blocked[field], 'history collision')
                        distinct[field].add(value)
                    directions[f"GA{row['ga']}/{row['natural']}->{row['parts']}"] += 1
            rows, cols, _, depth = shape
            macro = dense.source_macro(shape, item)
            cell = macro + '/' + closure.size_class(rows, cols, depth)
            strata[cell][reason] += 1
            counts[reason] += 1
        require(sum(counts.values()) == header['keys'] and sum(directions.values()) == counts['eligible'],
                'incomplete census')
        require({key: sum(values.values()) for key, values in strata.items()} ==
                sources[header['path']]['by_macro_size'], 'strata differ from source')
        files[header['path']] = dict(release=header['release'], keys=header['keys'], eligible=counts['eligible'],
                                     reasons=counts, modes=directions, by_stratum=strata)
        modes.update(directions)
        totals.update(files=1, solutions=len(items), keys=header['keys'], eligible=counts['eligible'],
                      fresh_files=int(bool(counts['eligible'])))
    return dict(files=files, totals=totals, modes=modes, distinct={key: len(values) for key, values in distinct.items()})


def joint(ledgers, predecessors, pending):
    pool, codes = closure.universe(ledgers)
    blocked, prior = closure.closure(ledgers, predecessors, catalog=(pool, codes))
    del blocked['code']
    fresh.extra_plans(blocked, codes, pending)
    closure.close(pool, codes, blocked)
    known = blocked.pop('code')
    summary = closure.signature(blocked)
    summary.update(alias_entries=len(pool), pending={tag: sha(raw) for tag, raw in pending.items()},
                   mapping_sha256=sha(compact(codes)), trimmed=len(known), trimmed_sha256=sha(compact(sorted(known))))
    blocked['code'] = known
    return blocked, dict(prior=prior, joint=summary)


def fresh_supply(names, cut):
    ledgers, predecessors, pending = fresh.declared(cut)
    for name in cut['complete']:
        ledgers[name] = parse((census.OUT / (name + '-exclusions.json')).read_bytes())
    for tag in cut['pending']:
        pending[tag] = (census.OUT / (tag + '-plan.json')).read_bytes()
    blocked, result = joint(ledgers, predecessors, pending)
    classes = {name: summaries(name, blocked) for name in names}
    if 'x4p' in names:
        from tcov11 import preflight

        require(set(dense.TARGETS) <= ledgers.keys() and not pending, 'D27a requires complete proof ledgers')
        result['d27a'] = preflight.prospective(cut['eval11'], predecessors, blocked, classes['x4p'])
    return dict(schema='tcov11/released-supply/1', cut=cut, **result,
                classes=classes,
                units='Excludes all earlier registered panels and proof plans. Before mutual independence; no draw.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('names', nargs='+', choices=dense.TARGETS)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    names = args.names
    dest = census.OUT / (names[0] + '-fresh.json')
    cut = {} if args.write else parse(dest.read_bytes())['cut']
    prior = parse((ROOT / 'graph/edits/codex-tcov11-x4t-interface.json').read_bytes())['counts']['combined_source']
    complete = []
    for name in ('x4e', 'x4v', 'x4m', 'x4p'):
        path = census.OUT / (name + '-exclusions.json')
        record = ROOT / 'graph/edits' / ('codex-tcov11-' + name + '-interface.json')
        if name in names:
            data = coverage(name)
            save(path, compact(data), args.write)
            with patch.object(report, 'census', census):
                edit = report.record(data, prior)
            edit.update(id=record.stem, regime='MI300X 304 CU, protected USO1, ' + name + ' ' + dense.TARGETS[name])
            edit['counts']['previous_cut'] = 'C48 and preceding X4 releases only; X3 not added'
            edit['evidence'].update(unpadded_exclusions=len(data['trimmed']['keys']), dispatch=data['dispatch'],
                                    prediction='graph/edits/codex-tcov11-' + name + 'a.json')
            save(record, encode(edit), args.write)
        if path.exists() and (args.write or name in cut['complete']):
            complete.append(name)
            prior = parse(record.read_bytes())['counts']['combined_source']
    if args.write:
        cut = dict(complete=complete, pending=sorted(path.stem[:-5] for path in census.OUT.glob('x4??-plan.json')
                                                   if path.stem[:3] not in ('x4t', *complete)),
                   **{peer: git('rev-parse', 'origin/pt/codex-' + peer) for peer in ('eval11', 'xcov11')})
    result = fresh_supply(names, cut)
    save(dest, compact(result), args.write)
    print(sha(compact(result)), result['joint'])
    for name, item in result['classes'].items():
        print(name, item['totals'], item['modes'], item['distinct'])
        if args.ledger:
            census.ledger(name + '-supply', dest, result['units'], cut=cut, totals=item['totals'],
                          distinct=item['distinct'], closure=result['joint']['sha256'])


if __name__ == '__main__':
    main()
