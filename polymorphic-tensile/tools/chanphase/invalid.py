#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.invalid [--write] (CPU refusal replay)."""

import sys

from chanphase import fenced, phase, replacement, run, stop
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


PIN = '4c6e09ffbafef45a0a49cbdf6a9eeb35bca282e3'
TICKET = '640f4a1743f74c9b362556fa77609e69bd5dbe8a'
RAW = 'c757f3efc2575461950bc0e4d195d846e56a90f2'
RESULT = run.FOLDER + 'fenced-invalid.json'
EDIT = 'graph/edits/codex-chanphase-fenced-stop.json'
ERROR = 'fewer events than reader loads'


def counts(records):
    floor = phase.GROUPS * phase.REPEAT
    totals = {name: [] for name in phase.METRICS}
    short = []
    for ordinal, (expected, (site, matrices)) in enumerate(zip(phase.sites(), records, strict=True), 1):
        require(expected == site, 'address order')
        per_xcd = {}
        for name, matrix in zip(phase.METRICS, matrices, strict=True):
            require(len(matrix) == phase.XCDS and all(len(row) == phase.CHANNELS
                    and all(phase.integer(value) and value >= 0 for value in row) for row in matrix), 'bad matrix')
            per_xcd[name] = list(map(sum, matrix))
            totals[name].append(sum(per_xcd[name]))
        deficits = {name: floor - values[-1] for name, values in totals.items() if values[-1] < floor}
        if deficits:
            purpose, role, page, within = site
            short.append(dict(ordinal=ordinal, purpose=purpose, role=role, page=page, within=within,
                              deficits=deficits, per_xcd=per_xcd, totals={key: values[-1] for key, values in totals.items()}))
    require(short, 'no counter-floor violation')
    summary = {name: dict(dispatches=len(values), minimum=min(values), maximum=max(values),
                          below_floor=sum(value < floor for value in values)) for name, values in totals.items()}
    return dict(floor_per_metric=floor, metrics=summary, invalid_dispatches=short)


def report():
    record = fenced.receipt(PIN, TICKET, RAW)
    try:
        replacement.report(TICKET, RAW)
    except ValueError as error:
        require(str(error) == ERROR, 'not the observed counter-floor refusal')
    else:
        raise ValueError('not an invalid capture')
    audit = counts(phase.decode(record['pmc']))
    previous = parse(verified(stop.RESULT, fenced.REFUSAL))
    require(previous['evaluation'] is None and previous['first_unchecked']['ordinal'] == 423, 'lost P8 refusal')
    artifacts = ((run.FIRST_PLAN, run.FIRST), ('tools/chanphase/phase.py', run.FIRST), (stop.RESULT, fenced.REFUSAL),
                 (stop.EDIT, fenced.REFUSAL), (fenced.PLAN, PIN), (fenced.BUILD, PIN), (fenced.EDIT, PIN),
                 ('tools/chanphase/replacement.py', PIN), (fenced.PERMIT, TICKET), (fenced.RAW, RAW))
    evidence = {name: dict(commit=pin, sha256=sha(verified(name, pin))) for name, pin in artifacts}
    return dict(schema='chanphase/fenced-invalid/1', arch='gfx942', evidence=evidence,
                decision='USO1 -> TIME unpriced: per-page phase not identified: two invalid captures',
                original=dict(outcome=previous['validity'], first_unchecked=previous['first_unchecked']),
                replacement=dict(exit_status=record['end']['status'], checked_outputs=record['stdout'].count('CHECK '),
                                 refusal=ERROR, counts=audit, raw_sha256=record['pmc']['sha256']),
                evaluation=None, first_label_errors=None, old_rule_diagnostic=None, incumbent_keys=[],
                permits_next_design=False, rule='No omitted site, imputation, relaxed floor or further acquisition.')


def projection(data):
    frozen = parse(verified(fenced.EDIT, PIN))
    require(data['evaluation'] is None and data['replacement']['refusal'] == ERROR, 'not a refusal')
    return frozen | dict(schema='codex-chanphase/reader-result/1', status=data['decision'],
                         measured_delta=dict(time=None, labels=None, minimum_share=None, minimum_labels=None),
                         limitation='P7 callback count mismatch. P10 incomplete event count, not a label error.',
                         permits_next_design=False, eligible_for_pricing=False, constants=None,
                         consequence='Keep PAGE_PHASE out of the price. No GEMM test, no recovery weight.',
                         evidence=dict(path=RESULT, sha256=sha(encode(data)), sources=data['evidence']))


if __name__ == '__main__':
    require(sys.argv[1:] in ([], ['--write']), __doc__)
    data = report()
    publish(ROOT / RESULT, encode(data), '--write' in sys.argv)
    publish(ROOT / EDIT, encode(projection(data)), '--write' in sys.argv)
    print(data['decision'], data['replacement']['counts'])
