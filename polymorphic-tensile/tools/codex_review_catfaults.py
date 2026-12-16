#!/usr/bin/env python3
"""Usage: codex_review_catfaults.py TRUSTED_MAG_REV [--strict] — catalogue and clamp guards on copies only."""

import argparse
from contextlib import redirect_stdout
from importlib import import_module
from io import StringIO
import json
import sys
from types import SimpleNamespace
from unittest.mock import patch

from codex_review_graphrows import Snapshot
from codex_review_mag_guard import reader
from codex_review_mag_id import FIT
from codex_review_queue import require
from codex_review_support import EVIDENCE
from codex_review_tierfit import EDIT, FILES, FIT as SPLIT_FIT, FOLDS, LEDGER, MODULES
from codex_review_tierraw import RAW


PATTERNS = 'graph/patterns/graph-core-'
SPLIT = PATTERNS + 'uso1-split.json'
CAP = PATTERNS + 'col-band-cap.json'
PRIOR = 'graph/constants-v2.json'
REPORT = 'graph/eval/graph-mag-patterns.json'
BOUND = 'graph/eval/graph-mag-split-recovery-bound.json'


def faults(root, catalogue):
    def change(path, label, modify):
        original = (root / path).read_bytes()
        data = json.loads(original)
        modify(data)
        require(data != json.loads(original), label)
        return label, path, (json.dumps(data, indent=1) + '\n').encode()

    def block(data):
        return next(entry for entry in data['measured_recovery'] if len(entry['pairs']) >= 2)

    def replacement(data):
        records = block(data)['pairs']
        records[1] = records[0]

    def different_contrast(data):
        records = [entry for entry in data['measured_recovery'] if entry['pairs']]
        records[0]['pairs'][0], records[1]['pairs'][0] = records[1]['pairs'][0], records[0]['pairs'][0]

    yield change(SPLIT, 'omit', lambda data: block(data)['pairs'].pop())
    yield change(SPLIT, 'duplicate', replacement)
    yield change(SPLIT, 'wrong-contrast-group', different_contrast)
    for key, value in [('floor_pct', 99.), ('recovery_vs_trigger_pct', 42.), ('trigger_mid', 'absent'),
                       ('problem', 'wrong'), ('solution', 'unbound')]:
        yield change(SPLIT, key, lambda data: block(data)['pairs'][0].update({key: value}))
    yield 'observation', LEDGER, (root / LEDGER).read_bytes() + b'\n'
    if catalogue:
        yield change(CAP, 'guard', lambda data: data['handoff_guard']['predicates'].update(DU_eq=16))
        yield change(FIT, 'id-calibration', lambda data: data['windows']['primary']['constants'].update(rho0=8.))
        yield change(PRIOR, 'phase1-calibration', lambda data: data['constants']['rho0'].update(value=8.))
        yield change(SPLIT, 'unknown-schema', lambda data: data.update(schema='invalid'))
    else:
        yield change(SPLIT_FIT, 'calibration', lambda data: data['arms']['anchored']['constants'].update(launch_us=99.))


def check(root, invoke, refusal, expected_path, catalogue):
    destination = root / 'test.json'
    expected = (root / expected_path).read_bytes()

    def run():
        destination.unlink(missing_ok=True)
        with redirect_stdout(StringIO()):
            require(invoke(str(destination)) == 0, 'nonzero command')
        return destination.read_bytes()

    require(run() == expected, 'positive control before')
    admitted, changed, total = [], [], 0
    for label, name, mutated in faults(root, catalogue):
        target = root / name
        original = target.read_bytes()
        total += 1
        try:
            target.write_bytes(mutated)
            result = run()
        except refusal:
            require(not destination.exists(), 'refused after publication')
        else:
            admitted.append(label)
            if result != expected:
                changed.append(label)
        finally:
            target.write_bytes(original)
    require(run() == expected, 'positive control after')
    print('catalogue' if catalogue else 'bound', 'admitted', len(admitted), '/', total, ', '.join(admitted))
    print('changed report', len(changed), ', '.join(changed))
    return len(admitted)


def audit(snapshot):
    names = (*EVIDENCE, 'kernel-substitution', 'uso-preference-reset')
    files = [LEDGER, FIT, PRIOR, EDIT, SPLIT_FIT, FOLDS, REPORT, BOUND, *(PATTERNS + name + '.json' for name in names)]
    with reader(snapshot, (*MODULES, 'graph_mag_patterns'), sorted(set(files) | set(FILES))) as (peer, root):
        def catalogue(out):
            with patch.object(sys, 'argv', ['graph_mag_patterns.py', '--out', out]):
                return peer.main()

        missed = check(root, catalogue, peer.Refused, REPORT, True)
        split = import_module('graph_mag_split')

        def recovery(out):
            return split.cmd_recovery_bound(SimpleNamespace(out=out, raw=str(RAW), cells=split.CELLS_CSV))

        return missed + check(root, recovery, split.Refused, BOUND, False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--strict', action='store_true')
    args = parser.parse_args()
    missed = audit(Snapshot(args.mag))
    require(not args.strict or missed == 0, 'substitutions admitted')
