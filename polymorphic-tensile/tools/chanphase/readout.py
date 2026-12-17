#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m chanphase.readout TICKET_SHA RAW_SHA [--write]."""

import argparse

from chanphase import phase, run
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from usotail import address, reader


PRIOR = '31d4b6c271bc8a6fd3f86e1bb782c2f72d8d17b9'
PRIOR_RAW = 'graph/origami/usotail/reader-raw.json'
RESULT = run.FOLDER + 'reader-result.json'
EDIT = 'graph/edits/codex-chanphase-channel-result.json'


def old_rule():
    git('merge-base', '--is-ancestor', PRIOR, run.RESULT)
    git('merge-base', '--is-ancestor', run.RESULT, run.BASE)
    prior = parse(verified(PRIOR_RAW, PRIOR))
    old = verified(run.INPUT, run.RESULT)
    require(sha(old) == run.plan()['calibration']['sha256'], 'changed calibration')
    previous = parse(old)
    require(previous['evidence'][PRIOR_RAW] == dict(commit=PRIOR, sha256=sha(encode(prior))), 'wrong prior result')
    dispatches = reader.decode(prior['attempts'][0]['pmc'])
    peaks = [phase.peaks(fields, dict.fromkeys(phase.METRICS, 1.))[0] for _, fields in dispatches[:27]]
    columns = [peaks[0] ^ peak for peak in peaks[1:]]
    require(columns == previous['rule']['diagnostics']['xor_hypothesis']
            and columns[:19] == list(phase.MASKS), 'prior columns not recovered')
    return columns


def compare(phases, columns):
    """Diagnostic only: keep one origin for each pool and the old high-bit law."""
    errors = {role: dict(pages_wrong=0, xcd_challenges_wrong=0, legacy_xcd_wrong=0) for role in phase.PAGES}
    for purpose, role, page, within in phase.sites():
        base = 'A' if role != 'C' else 'C'
        offset = page * phase.PAGE + within
        predicted = address.channel(columns, offset + (address.BASE_B if role == 'B' else 0))
        misses = sum((origin ^ predicted) != phase.channel(phases, role, offset, domain)
                     for domain, origin in enumerate(phases[base][0]))
        if purpose == 'origin':
            errors[role]['pages_wrong'] += int(misses != 0)
        elif within:
            errors[role]['xcd_challenges_wrong'] += misses
        if purpose == 'legacy':
            errors[role]['legacy_xcd_wrong'] += misses
    return dict(by_role=errors, totals={key: sum(row[key] for row in errors.values()) for key in errors['A']})


def report(ticket, publication):
    registration = parse(verified(run.PERMIT, ticket))['registration']
    record = run.receipt(registration, ticket, publication)
    columns = old_rule()
    result = phase.score(phase.decode(record['pmc']))
    totals = result['totals']
    require(totals['challenge'] == 42032 and totals['anchor_recheck'] == 2512, 'wrong evaluation support')
    passed = result['identified']
    artifacts = ((run.FIRST_PLAN, run.FIRST), (run.REFUSAL, registration), (run.PLAN, registration),
                 (run.EDIT, registration), (run.PERMIT, ticket), (run.RAW, publication),
                 (run.INPUT, run.RESULT), (PRIOR_RAW, PRIOR))
    evidence = {name: dict(commit=pin, sha256=sha(verified(name, pin))) for name, pin in artifacts}
    return dict(schema='chanphase/readout/1', arch='gfx942', evidence=evidence,
                decision='page-conditioned reader passed' if passed else 'stop: map unidentified',
                dispatches=len(phase.sites()), fitted_labels=len(phase.ORIGINS) * phase.XCDS,
                evaluation=result, old_rule_diagnostic=compare(result['phases'], columns) if passed else None)


def projection(document):
    prior = parse(verified(run.EDIT, document['evidence'][run.EDIT]['commit']))
    result = document['evaluation']
    return prior | dict(schema='codex-chanphase/reader-result/1', status=document['decision'],
                        measured_delta=dict(time=None, labels=result['totals'], minimum_share=result['minima'],
                                            minimum_labels=result['minimum_distinct_labels']),
                        permits_next_design=result['identified'], eligible_for_pricing=False,
                        limitation='Only sampled addresses. Re-read every new allocation. No GEMM or time observations.',
                        evidence=dict(path=RESULT, sha256=sha(encode(document)), sources=document['evidence']))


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
    print('old law, descriptive only:', data['old_rule_diagnostic'])
