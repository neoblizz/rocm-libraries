#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.replacement TICKET_SHA RAW_SHA [--write]."""

import argparse

from chanphase import fenced, phase, readout, run
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


RESULT = run.FOLDER + 'fenced-result.json'
EDIT = 'graph/edits/codex-chanphase-fenced-result.json'


def report(ticket, publication):
    pin = parse(verified(fenced.PERMIT, ticket))['registration']
    record = fenced.receipt(pin, ticket, publication)
    columns = readout.old_rule()
    result = phase.score(phase.decode(record['pmc']))
    totals = result['totals']
    require(totals['challenge'] == 42032 and totals['anchor_recheck'] == 2512, 'wrong evaluation support')
    passed = result['identified']
    artifacts = ((run.FIRST_PLAN, run.FIRST), (run.EDIT, pin), (fenced.PLAN, pin), (fenced.BUILD, pin),
                 (fenced.EDIT, pin), (fenced.PERMIT, ticket), (fenced.RAW, publication),
                 (run.INPUT, run.RESULT), (readout.PRIOR_RAW, readout.PRIOR),
                 (run.FOLDER + 'reader-stop.json', fenced.REFUSAL),
                 (run.FOLDER + 'reader-headers.json', fenced.DIAGNOSIS))
    evidence = {name: dict(commit=revision, sha256=sha(verified(name, revision))) for name, revision in artifacts}
    return dict(schema='chanphase/readout/1', arch='gfx942', evidence=evidence,
                decision='page-conditioned reader passed' if passed else 'stop: map unidentified',
                dispatches=len(phase.sites()), fitted_labels=len(phase.ORIGINS) * phase.XCDS,
                evaluation=result, old_rule_diagnostic=readout.compare(result['phases'], columns) if passed else None)


def projection(data):
    result = readout.projection(data)
    result['evidence']['path'] = RESULT
    require(result['predicted_delta'] == fenced.projection()['predicted_delta'], 'changed forecast')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ticket')
    parser.add_argument('publication')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    data = report(args.ticket, args.publication)
    publish(ROOT / RESULT, encode(data), args.write)
    publish(ROOT / EDIT, encode(projection(data)), args.write)
    print(data['decision'], data['evaluation']['totals'], data['evaluation']['minima'])
    print('first errors:', data['evaluation']['first_errors'])
    print('old law, descriptive only:', data['old_rule_diagnostic'])
