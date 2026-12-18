"""Usage: masked python3 -B -m sweep12s.replication --pin; push receipt; then --decide once."""

import argparse
from collections import defaultdict
from datetime import datetime

from eval10.release import origin_push
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from sweep12s.register import OUT, OWN, path
from sweep12s.score import d28, d28b, joined, registration, secondary


CUT = datetime.fromisoformat('2026-12-18T10:55:46-08:00')
RECEIPT = OUT / 'd19-cut.json'
RESULT = OUT / 'd19.json'


def published_at(cut):
    for event in git('reflog', 'show', '--date=iso-strict', '--format=%H %gD %gs', OWN).splitlines():
        if event.endswith(' update by push'):
            pushed = event.split('@{')[1].split('}')[0]
            if datetime.fromisoformat(pushed) <= cut:
                return event.split()[0], pushed
    raise ValueError('no confirmed publication by cutoff')


def pin_cut():
    require(datetime.now().astimezone() >= CUT and not RECEIPT.exists() and not RESULT.exists(), 'cannot pin')
    revision, pushed = published_at(CUT)
    witness = origin_push(OWN, revision)
    require(witness['pushed'] == pushed, 'ambiguous publication')
    save(RECEIPT, compact(dict(cut=CUT.isoformat(), publication=witness)), True)
    print(revision, pushed)


def panels(pin):
    files = git('ls-tree', '-r', '--name-only', pin, '--', str(OUT.relative_to(ROOT.parent))).splitlines()
    groups = [name.split('/')[-1].split('-')[0].upper() for name in files if name.endswith('-labels.jsonl')]
    return sorted(groups, key=lambda group: int(group[1:]))


def decide():
    require(datetime.now().astimezone() >= CUT and not RESULT.exists(), 'one decision only at cutoff')
    receipt = verified(RECEIPT, OWN)
    witness = parse(receipt)['publication']
    pin = witness['revision']
    require((pin, witness['pushed']) == published_at(CUT) and witness['branch'] == OWN and
            parse(receipt)['cut'] == CUT.isoformat(), 'cutoff drift')
    nodes, proof, bodies = defaultdict(list), {}, set()
    for group in panels(pin):
        hashes = {suffix: sha(verified(path(group, suffix), pin)) for suffix in (
            'plan.json', 'prices.json', 'labels.jsonl', 'trace.json', 'commitment.json', 'gate.json', 'timed-freeze.json')}
        _, rows, trace = joined(group)
        freeze = parse(verified(path(group, 'timed-freeze.json'), pin))
        binding = trace['binding']
        require(binding == freeze['binding'] and datetime.fromisoformat(trace['end']) <= CUT and
                all(hashes[key + '.json'] == freeze[key + '_sha256'] for key in ('plan', 'prices', 'gate')),
                'timing freeze mismatch')
        key = binding['node_sha256'] + ':' + sha(compact(binding))
        for row in rows:
            require(row['body'] not in bodies, 'duplicate body')
            bodies.add(row['body'])
        nodes[key].extend(rows)
        proof[group] = dict(binding=key, hashes=hashes, long_cases=[row['case'] for row in rows if row['long']])
        if int(group[1:]) >= 6:
            proof[group].update(registration=registration(group), d28_cases=[row['case'] for row in rows if row['d28']])
        if int(group[1:]) >= 7:
            proof[group]['d28b_cases'] = [row['case'] for row in rows if row['d28b']]
    require(nodes, 'no published labels')
    results = {key: secondary(rows, 12299, True) for key, rows in nodes.items()}
    record = dict(schema='sweep12s/D19/1', revision=pin, cut=CUT.isoformat(), receipt_sha256=sha(receipt),
                  order=list(proof), evidence=proof, draws=10000, nodes=results,
                  D28={key: d28(rows, True) for key, rows in nodes.items()},
                  D28b={key: d28b(rows, True) for key, rows in nodes.items()})
    save(RESULT, compact(record), True)
    print(results, record['D28'], record['D28b'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--pin', action='store_true')
    mode.add_argument('--decide', action='store_true')
    if parser.parse_args().pin:
        pin_cut()
    else:
        decide()
