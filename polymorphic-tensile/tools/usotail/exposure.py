#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.exposure [--write]."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from usotail.registry import FIELDS, RESULTS
from usotail.worker import DESIGN


LEDGER = '918d7ca3d7fe882b29ee4d1af05832c091ccc0d086a4a03a7d2035dcba0780cc'
STEER = 'd9871fcac46133b4763f80a50de3818fa7d156c0'


def document():
    git('merge-base', '--is-ancestor', STEER, 'origin/pt/graph-steer-6')

    def source(path):
        return subprocess.check_output(['git', 'show', STEER + ':polymorphic-tensile/' + path], cwd=ROOT)

    audit = source('tools/steer6/exposure_ledger.py')
    ledger = source('graph/steer6/exposure-ledger.json')
    require(sha(ledger) == LEDGER, 'wrong ledger')
    sets = {}
    with TemporaryDirectory() as directory:
        path = Path(directory) / 'ledger.json'
        path.write_bytes(ledger)
        for name in ('local', 'probe', 'panel'):
            raw = verified(RESULTS / f'{name}.json', DESIGN)
            plan = parse(raw)
            release = plan['release']['libraries']['library/libhipblaslt.so']
            candidates = RESULTS / f'{name}-candidates.json'
            rows = [dict({key: row[key] for key in FIELDS}, build=release, declared_soft=[]) for row in plan['rows']]
            require(verified(candidates, DESIGN) == encode(rows), 'incomplete ledger input')
            result = subprocess.check_output([sys.executable, '-B', '-', 'admit', candidates, '--ledger', path,
                                              '--ledger-sha256', LEDGER, '--release', release], input=audit, cwd=ROOT)
            sets[name] = dict(plan=sha(raw), candidates=sha(encode(rows)), report=result.decode('ascii').splitlines())
    return dict(ledger=LEDGER, steering=STEER, auditor=sha(audit), design=DESIGN, sets=sets)


if __name__ == '__main__':
    output = document()
    publish(RESULTS / 'ledger6.json', encode(output), sys.argv[1:] == ['--write'])
    for cohort, item in output['sets'].items():
        print(cohort, item['report'][-2])
