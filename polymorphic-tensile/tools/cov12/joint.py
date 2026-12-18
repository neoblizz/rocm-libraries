#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cov12.joint [--write | --live eqf|eqs]. Both builders' identities."""

import argparse

from cov12 import census, controls, d18, eqwire
from eval12 import history, screen
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh


PEER = 'a20155978a433afe8fce3da5a3e7390acbdb32fb'
DIGEST = '8778d52f570a58d4b84c3499959252f900b6be1c2f9dce602be92fce77ad2696'
CATALOG = census.OUT / 'b0-aliases.json'
OUT = census.OUT / 'joint.json'
CONTROL = '5ca61fe8003'


def tokens(entries):
    for number, symbol, body, code in entries:
        yield 'uid', number
        yield 'symbol', symbol
        yield 'text', body
        yield 'text', code


def bridges(before, after, old, added):
    shared = set(tokens(added)).intersection(tokens(old))
    prior = {}
    for number, component in before.items():
        require(prior.setdefault(after[number], component) == component, 'new alias bridge between old components')
    require(len(prior) == len(set(before.values())), 'split prior component')
    return dict(shared_tokens=len(shared), bridges=0, old_components=len(prior), components=len(set(after.values())))


def additions():
    first = verified(controls.CATALOG, CONTROL)
    second = CATALOG.read_bytes()
    require(sha(second) == DIGEST and len(parse(second)) == 651, 'wrong B0a catalog')
    return parse(first), parse(second)


def audit():
    first, second = additions()
    old = parse(history.CACHE.read_bytes())
    source = parse(verified(history.ARTIFACT, census.EVAL))
    require(sha(compact(old)) == source['catalog'], 'wrong L15 catalog')
    previous = screen.components(old)
    with_first = screen.components(old + first)
    combined = screen.components(old + first + second)
    return dict(schema='cov12/aliases/1', base=source['catalog'], C16=CONTROL, B0a=PEER,
                equality=bridges(previous, with_first, old, first), peer=bridges(with_first, combined, old + first, second),
                joint=bridges(previous, combined, old, first + second), total=len(old + first + second),
                inputs={file.name: sha(file.read_bytes()) for file in (controls.CATALOG, CATALOG)},
                digest=sha(compact(old + first + second)))


def close(revisions, *, live=False):
    git('merge-base', '--is-ancestor', PEER, revisions[d18.PEER])
    original, extra = additions()
    raw = OUT.read_bytes()
    report = parse(raw)
    require(report['inputs'] == {file.name: sha(file.read_bytes()) for file in (controls.CATALOG, CATALOG)}
            and not any(report[name]['bridges'] for name in ('equality', 'peer', 'joint')), 'unaudited catalogs')
    excluded, rows = {}, []
    for tag in controls.TAGS:
        path = controls.path(tag, 'plan.json')
        plan = verified(path, CONTROL)
        excluded[str(path.relative_to(ROOT.parent))] = sha(plan)
        rows.extend(parse(plan)['rows'])
    blocked, entries, manifests, proof = d18.close([], revisions, own_plans=excluded if live else None)
    entries.extend(original + extra)
    require(sha(compact(entries)) == report['digest'] and len(entries) == report['total'], 'different alias directory')
    fresh.close(blocked, entries)
    proof.update(additions=dict(audit=sha(raw), catalog=report['digest'], entries=len(original + extra)),
                 closed=history.digest({key: blocked[key] for key in fresh.packets.KEYS}),
                 counts={key: len(blocked[key]) for key in fresh.packets.KEYS})
    if live:
        proof['joint'] = history.check(rows, blocked, entries)
    else:
        require(all(sha(verified(controls.path(tag, 'plan.json'), revisions[d18.OWNER])) in excluded.values()
                    for tag in controls.TAGS), 'unregistered builder controls')
        require(all(str(uid_number(row['uid'])) in blocked['uid'] and all(row[key] in blocked[key]
                    for key in ('symbol', 'body', 'code', 'problem')) for row in rows),
                'missing control exclusion')
    return blocked, entries, manifests, proof


def recheck(tag):
    receipt = parse((eqwire.DATA / f'{tag}-d18.json').read_bytes())['closure']
    revisions = receipt['tips']
    require(revisions == d18.tips(), 'new tip during gate setup; recheck D18')
    current = close(revisions, live=True)[3]
    require(all(current[key] == receipt[key] for key in ('plans', 'rechecked', 'joint')), 'different live D18 inputs')
    (eqwire.DATA / f'{tag}-joint.json').write_bytes(compact(current))
    print(tag, current['closed'], current['joint'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--live', choices=controls.TAGS)
    args = parser.parse_args()
    if args.live:
        recheck(args.live)
    else:
        result = audit()
        save(OUT, compact(result), args.write)
        print(result)
        test = close(d18.tips(), live=True)[3]
        print(test['closed'], test['joint'])
