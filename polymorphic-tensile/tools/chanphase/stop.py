#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.stop [--write] (CPU only)."""

import sys

from chanphase import phase, quarantine, run
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified


PUBLICATION = '8edbb1d3770fdacc3414ec92951aa2459bfc2251'
RESULT = run.FOLDER + 'reader-stop.json'
EDIT = 'graph/edits/codex-chanphase-reader-stop.json'


def report():
    checks, headers, newlines, terminated = quarantine.verify(PUBLICATION)
    raw = parse(verified(quarantine.RAW, PUBLICATION))
    try:
        next(phase.decode(raw['orphaned_bytes']))
    except ValueError as error:
        require(str(error) == 'counter line endings' and not terminated, 'unexpected parser failure')
    else:
        raise ValueError('unexpected record: refusal must precede even the first matrix')
    purpose, role, page, within = phase.sites()[checks]
    artifacts = ((run.FIRST_PLAN, run.FIRST), (run.REFUSAL, quarantine.PIN), (run.PLAN, quarantine.PIN),
                 (run.EDIT, quarantine.PIN), (run.PERMIT, quarantine.TICKET),
                 (run.FOLDER + 'ledger7.json', quarantine.TICKET), (quarantine.RAW, PUBLICATION),
                 ('tools/chanphase/quarantine.py', PUBLICATION), ('tools/chanphase/phase.py', run.FIRST))
    evidence = {name: dict(commit=pin, sha256=sha(verified(name, pin))) for name, pin in artifacts}
    return dict(schema='chanphase/reader-stop/1', arch='gfx942', evidence=evidence,
                decision='USO1 -> TIME unpriced: per-page phase not identified on a fresh allocation',
                validity='invalid capture; neither a positive nor a negative test of the law',
                registered=len(phase.sites()), checked_outputs=checks, exit_status=raw['rejected']['end']['status'],
                first_unchecked=dict(ordinal=checks + 1, purpose=purpose, role=role, page=page, within=within,
                                     reason=raw['rejected']['stdout'].splitlines()[-1]),
                orphaned_file=dict(bytes=raw['orphaned_bytes']['size'], dispatch_headers=headers,
                                   newlines=newlines, final_newline=terminated, bound_in_end_receipt=False),
                evaluation=None, first_errors=None, old_rule_diagnostic=None, incumbent_keys=[],
                scored_labels=0, gemm_dispatches=0, permits_next_design=False)


def projection(document):
    prior = parse(verified(run.EDIT, quarantine.PIN))
    require(document['evaluation'] is None and not document['permits_next_design'], 'not an invalid capture')
    return prior | dict(schema='codex-chanphase/reader-result/1', status=document['decision'],
                        measured_delta=dict(time=None, labels=None, minimum_share=None, minimum_labels=None),
                        limitation=document['validity'], permits_next_design=False, eligible_for_pricing=False,
                        constants=None, consequence='Do not install PAGE_PHASE or infer a zero time delta.',
                        evidence=dict(path=RESULT, sha256=sha(encode(document)), sources=document['evidence']))


if __name__ == '__main__':
    require(sys.argv[1:] in ([], ['--write']), __doc__)
    data = report()
    publish(ROOT / RESULT, encode(data), '--write' in sys.argv)
    publish(ROOT / EDIT, encode(projection(data)), '--write' in sys.argv)
    print(data['decision'], data['validity'], sep='; ')
