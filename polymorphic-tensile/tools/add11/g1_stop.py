#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.g1_stop [--write] (E47 metadata only, no timing reads)."""

import argparse
from collections import Counter

from add11 import admission, g1_receipts, g1_replay, replay
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9.panel import compact


STOP = 'd6d904a49585763a3ca6f4cf0f6402b055fd7540'
REPORT = ROOT / 'graph/edits/codex-add11-gf-stop.json'


def coverage(panel, supply):
    codes = {row['code'] for row in panel}
    shapes = {tuple(row['shape']) for row in panel}
    require(len(codes) == len(shapes) == len(panel), 'repeated registration identity')
    counts = Counter((row['code'] in codes, tuple(row['shape']) in shapes) for row in supply)
    return dict(registered=len(panel), candidates=sum(counts.values()), code_only=counts[True, False],
                shape_only=counts[False, True], both=counts[True, True], neither=counts[False, False])


def boundary(stop, jobs, permit):
    order = [(phase, case) for phase in ('first', 'repeat') for case in jobs['replicate']]
    completed = stop['sealed'] + stop['unsealed']
    require(stop['schema'] == 'eval11/gf-stop/1' and stop['commit'] == g1_replay.RECOVERY and
            0 < stop['unsealed'] < 12 and len(jobs['replicate']) <= stop['sealed'] < completed < len(order) and
            len(order) - completed == stop['remaining'] and order[completed] == (stop['phase'], stop['case']) and
            sha(jobs['jobs'][stop['case']]['command'].encode()) == stop['command_sha256'], 'GF stop order drift')
    require(stop['stdout_bytes'] == stop['stderr_bytes'] == 0 and stop['raw_sha256'] == sha(b'\nSTDERR\n') and
            stop['artifacts']['start.json'] == permit['start_sha256'] and
            stop['artifacts']['e42-before-first-gate.raw'] == permit['failed_raw'], 'different GF stop')
    return dict(planned=len(order), sealed=stop['sealed'], unsealed=stop['unsealed'], missing=stop['remaining'],
                failed_process=completed + 1, scored=0)


def run(write):
    git('merge-base', '--is-ancestor', g1_replay.RECOVERY, STOP)
    git('merge-base', '--is-ancestor', STOP, admission.PEER)
    proof, _, _, jobs, document, record = g1_receipts.released()
    permit = g1_replay.authorization()
    stop = parse(replay.blob(STOP, 'GF', 'stop.json'))
    for suffix in ('jobs.json', 'plan.json'):
        require(sha(replay.blob(STOP, 'GF', suffix)) == document['hashes'][suffix], 'changed GF inputs')
    panel = parse(replay.blob(STOP, 'GF', 'plan.json'))['rows']
    wire = record['evidence']['wire']
    support = parse(verified('graph/add11/g1-support.json', wire))
    supply = verified('graph/add11/g1-supply.jsonl', wire)
    require(sha(supply) == support['supply_sha256'], 'different G1 support')
    overlaps = coverage(panel, map(parse, supply.splitlines()))
    require(overlaps['candidates'] == support['total'] and not overlaps['neither'], 'incomplete supply cover')
    status = boundary(stop, jobs, permit)
    record.update(schema='add11/gf-stop/1', acquisition=status, replacement_screen=overlaps,
                  disposition='E47: incomplete, no inference from a prefix; no fresh code-and-shape-disjoint A20 key.')
    record['evidence'].update(prices=g1_receipts.FREEZE, blind_gate=proof, recovery=g1_replay.RECOVERY,
                              evaluator=STOP, stop=stop, stop_sha256=sha(compact(stop)), supply_sha256=sha(supply),
                              replay='tools/add11/g1_stop.py:run,boundary,coverage')
    publish(REPORT, encode(record), write)
    print(status, overlaps)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    run(parser.parse_args().write)
