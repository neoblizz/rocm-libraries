#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m tcov11.coverage [--write --ledger]. X4t exposed evidence."""

import argparse
from unittest.mock import patch

from cover11 import coverage as parent, report
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.trace import metadata
from tcov11 import census, inventory
from tcov11.proof import interface


TARGET = census.OUT / 'x4t-exclusions.json'
STAGE = 'd301f376971'


def verified_gate():
    gate = parse((census.OUT / 'x4ta-gate.json').read_bytes())
    run = gate['run']
    require(run['commit'].startswith(STAGE) and run['codes'] == [0] and gate['device'].startswith('DEVICE gfx942 304 '),
            'wrong dispatch or proof revision')
    metadata([run['before'], run['after']])
    proof = parse(verified('graph/edits/codex-tcov11-x4ta.json', STAGE))
    for field, name in [('plan', 'plan.json'), ('packets', 'packets.tsv')]:
        require(sha(verified(census.OUT / ('x4ta-' + name), STAGE)) == proof['evidence'][field], 'unbound exposure')
    require(run['jobs_sha256'] == sha(verified(census.OUT / 'x4ta-jobs.json', STAGE))
            and gate['rows'].keys() == proof['predicted_delta'].keys(), 'wrong inputs or cases')


def coverage():
    verified_gate()
    with interface(parent):
        data = parent.coverage('x4t', 1)
    job, = inventory.tables(sorted(data['releases']))
    _, items, _ = inventory.load(job)
    codes = {}
    for item in items.values():
        body, code = (item['abi'][field] for field in ('body', 'code'))
        require(codes.setdefault(body, code) == code, 'ambiguous ELF body')
    blocked = {codes[body] for body in data['keys']['body']}
    require({body for body, code in codes.items() if code in blocked} == set(data['keys']['body']),
            'unpadded proof alias outside X4t closure')
    data['trimmed'] = dict(keys=sorted(blocked), unpadded=len(set(codes.values())), mapping_sha256=sha(compact(codes)),
                           direct={case: codes[row['body']] for case, row in data['proofs'].items()})
    return data


def guard(data):
    baseline = parse(verified('graph/edits/codex-cover11-x2g-interface.json', STAGE))
    with patch.object(report, 'census', census):
        record = report.record(data, baseline['counts']['combined_source'])
    record['id'] = 'codex-tcov11-x4t-interface'
    record['regime'] += '; explicit F8/B8 TN to BF16, GA3 exposed; both GA2 problems already seen'
    record['counts']['previous_cut'] = 'C48 only, concurrent X3 not summed'
    record['evidence'].update(unpadded_exclusions=len(data['trimmed']['keys']),
                              prediction='graph/edits/codex-tcov11-x4ta.json', stage=STAGE)
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = coverage()
    save(TARGET, compact(result), args.write)
    edit = guard(result)
    save(ROOT / 'graph/edits/codex-tcov11-x4t-interface.json', encode(edit), args.write)
    print(sha(compact(result)), edit['correctness'], edit['evidence']['exclusions'], result['trimmed'])
    if args.ledger:
        census.ledger('x4t-coverage', TARGET, edit['status'], **edit['correctness'], counts=edit['counts'],
                      excluded=edit['evidence']['exclusions'], code=len(result['trimmed']['keys']))
