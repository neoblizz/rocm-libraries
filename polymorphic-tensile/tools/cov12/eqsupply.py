#!/usr/bin/env python3
"""Usage: git fetch origin; tools/cover11/cpu.sh python3 -B -m cov12.eqsupply eqf eqs [--write]."""

import argparse
from collections import Counter

from cov12 import census, controls, d18, eqwire, equality, joint, supply
from cover11.coverage import check_gate
from eval12 import history, screen
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.trace import metadata


JOBS = '9d474b0f6ad'
UNION = '69a7fcfa22e'


def path(tag):
    return census.OUT / f'supply-{tag}.json'


def edit_path(tag):
    return ROOT / 'graph/edits' / f'codex-cov12-{tag}.json'


def frozen(file, pin):
    raw = verified(file, pin)
    entries = parse(git('show', pin + ':polymorphic-tensile/orchestration/ledger/frozen.json'))
    require(entries[str(file.relative_to(ROOT.parent))]['sha256'] == sha(raw), 'missing freeze')
    return raw


def exposed(tag):
    plan = verified(controls.path(tag, 'plan.json'), joint.CONTROL)
    packets = verified(controls.path(tag, 'packets.tsv'), joint.CONTROL)
    config = frozen(controls.path(tag, 'jobs.json'), JOBS)
    gate = controls.path(tag, 'gate.json').read_bytes()
    frame, jobs, record = map(parse, (plan, config, gate))
    raw, build, tasks = eqwire.serialize(frame)
    require(raw == packets and tasks == jobs['jobs'] and build == jobs['build'] and sha(plan) == jobs['plan_sha256']
            and sha(packets) == jobs['pooled_packets'] == frame['cpu']['packets'], 'changed proof or jobs')
    run = record['run']
    metadata([run['before'], run['after']])
    publication = record['d18']['freeze']
    require(record['device'].startswith('DEVICE gfx942 304 ') and run['codes'] == [0]
            and publication['jobs'] == sha(config) and record['d18']['checked'] - publication['observed'] >= 60
            and not record['replicates'], 'wrong pool gate or publication lag')
    git('merge-base', '--is-ancestor', publication['pin'], run['commit'])
    git('merge-base', '--is-ancestor', JOBS, run['commit'])
    git('merge-base', '--is-ancestor', run['commit'], 'origin/pt/codex-cov12')
    check_gate(frame['rows'], record, jobs)
    live = record['d18']['closure']
    augmented = joint.close(live['tips'], live=True)[3]
    require(all(augmented[key] == live[key] for key in ('plans', 'rechecked', 'joint')),
            'changed live registration check')
    union_path = controls.path(tag, 'joint.json')
    require(union_path.read_bytes() == compact(augmented), 'wrong live union')
    prices = eqwire.prices(frame, packets.decode('ascii'), power_cap_w=750, cus=304)
    receipt = dict(plan=sha(plan), packets=sha(packets), jobs=sha(config), gate=sha(gate), joint=sha(compact(augmented)),
                   controls=len(tasks), checks=len(tasks) * 8,
                   exposed_F0={case: result['predicted_delta'] for case, result in prices.items()})
    return frame, receipt


def scan(revisions):
    screened = parse(verified(equality.OUT, d18.PRIOR))
    blocked, entries, _, proof = joint.close(revisions)
    files, selectors, leads = equality.scan(equality.directory(), blocked)
    allowed = {case for info in screened['files'].values() for case in info['accepted']}
    require(selectors == screened['inputs']['selectors'] and {row['id'] for row, _ in leads} <= allowed,
            'different C15 selectors or new candidates')
    selected, withheld = supply.independent([row for row, _ in leads], screen.components(entries))
    proof['joint'] = history.check(selected, blocked, entries)
    proof['ordered_ids'] = sha(compact([row['id'] for row in selected]))
    require(len(selected) + len(withheld) == len(leads), 'missing C15 disposition')
    for file, info in files.items():
        info['fresh'] = [row['id'] for row in selected if row['logic_file'] == file]
        info['withheld'] = {case: withheld[case] for case in info['accepted'] if case in withheld}
        if info['category'] == 'float-plain':
            require(not info['accepted'] and not info['native_d27'] and info['candidates'] <= 1,
                    'inspect unbound native Float ABI')
            info['refusal'] = ('no disjoint bounded proof and supply for unbound Float epilogue'
                               if info['candidates'] else 'no fresh structural pair')
    return files, selected, {row['id']: kernel for row, kernel in leads}, proof


def build(tag, directory):
    files, selected, kernels, closure = directory
    extension = controls.TAGS[tag]
    group = {path: info for path, info in files.items() if info['header']['class_name'] == extension}
    rows = [row for row in selected if row['wire'] == extension]
    frame = controls.frame_for(extension, rows, kernels, group)
    proof, receipt = exposed(tag)
    require(frame['releases'] == proof['releases'] and {row['logic_file'] for row in rows} == proof['files'].keys(),
            'missing or mismatched release proof')
    require(set(receipt['exposed_F0']).isdisjoint(row['id'] for row in rows), 'exposure leak')
    raw, build, tasks = eqwire.serialize(frame)
    require(build['releases'] == {name: entry['images'] for name, entry in proof['releases'].items()},
            'not the exposed release images')
    counts = dict(files=len(group), keys=sum(info['header']['keys'] for info in group.values()),
                  d27=sum(len(info['accepted']) for info in group.values()), unique=len(rows),
                  withheld=Counter(reason for info in group.values() for reason in info['withheld'].values()),
                  unlocked=sum(bool(info['fresh']) for info in group.values()),
                  files_by_owner=Counter(info['owner'] for info in group.values() if info['fresh']),
                  pairs_by_owner=Counter(group[row['logic_file']]['owner'] for row in rows))
    require(counts['d27'] == counts['unique'] + sum(counts['withheld'].values()), 'incomplete disjoint supply')
    inputs = dict(cut=d18.PRIOR, model=census.MODEL, proofs=receipt, packets=sha(raw),
                  screen=sha(verified(equality.OUT, d18.PRIOR)), union=sha(verified(joint.OUT, UNION)),
                  control_freeze=sha(frozen(controls.EDIT, joint.CONTROL)), p1=proof['inputs']['p1'],
                  builder={name: sha(verified('tools/cov12/' + name, UNION)) for name in
                           ('joint.py', 'd18.py', 'eqwire.py', 'controls.py', 'eqgate.py', 'equality.py',
                            'supply.py', 'prepare.sh', 'plain.patch', 'pool.sh')})
    return dict(schema='cov12/equality-supply/1', **frame, files=group, inputs=inputs, closure=closure, counts=counts,
                registration=False, packet_hashes={case: value['packets_sha256'] for case, value in tasks.items()},
                scope='C15 minus controls and joint aliases. D18 reclosure and live D27 before P1 F0. No timing here.')


def edit(tag, result):
    record = supply.edit(result)
    record.update(id='codex-cov12-' + tag, ops=['bind the original X3 Equality table and live-proved epilogue',
                  'same incumbent protected GA2 GSU 1->2', 'require D18 and D27 before the P1 GA2-other price'])
    record['evidence']['supply'] = str(path(tag).relative_to(ROOT))
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tags', nargs='+', choices=controls.TAGS)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    pinned = [parse(path(tag).read_bytes())['closure']['tips'] for tag in controls.TAGS if path(tag).exists()]
    require(not pinned or all(tips == pinned[0] for tips in pinned), 'inconsistent Equality supply cut')
    data = scan(pinned[0] if pinned else d18.tips())
    for name in args.tags:
        target = path(name)
        document = build(name, data)
        raw = compact(document)
        record = encode(edit(name, document))
        save(target, raw, args.write)
        save(edit_path(name), record, args.write)
        print(name, document['counts'], sha(raw), flush=True)
