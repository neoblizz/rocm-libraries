#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.screen [--write]. No device calls."""

import argparse
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from splitcost.inventory import HOST, LOCAL, PRIMARY
from splitcost.protocol import DESIGN, OUT, PLAN, plan, read
from splitcost.register import candidates
from splitx.protocol import uid_number


STEER = 'd9871fcac46133b4763f80a50de3818fa7d156c0'
LEDGER = '918d7ca3d7fe882b29ee4d1af05832c091ccc0d086a4a03a7d2035dcba0780cc'
PEER = '619fe78f46de7df8c31a0ea47af153370443c562'
HOST_PIN = '1aec26c6c8a03a8587f43eb352f0da49f0af681c'


def blob(pin, name):
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{name}'], cwd=ROOT)


def aliases(panel):
    records = [record for kernel in panel['kernels'].values() for record in kernel['aliases']]
    require(records and all(kernel['aliases'] for kernel in panel['kernels'].values()), 'alias inverse missing')
    return dict(uid={uid_number(item['uid']) for item in records},
                **{key: {item[key] for item in records} for key in ('macro', 'symbol', 'index')})


def peer(frame, runtime):
    result = {}
    for scope, size in [('probe', 8), ('panel', 32), ('local', 6)]:
        raw = blob(PEER, f'graph/origami/usotail/{scope}.json')
        remote = parse(raw)
        arch = remote['arch']
        require(len(remote['rows']) == len(remote['kernels']) == size, 'peer frame')
        rows = [row for row in frame['rows'] if row['arch'] == arch]
        ours = aliases(frame['panels'][arch])
        theirs = aliases(remote)
        shared = runtime['libraries'][arch][HOST[0]] == remote['release']['libraries'][HOST[0]]
        if not shared:
            del ours['index'], theirs['index']
        ours.update(body={row['body'] for row in rows}, problem={row[key] for row in rows for key in ('source', 'problem')})
        theirs.update(body={row['body'] for row in remote['rows']}, problem={row['problem'] for row in remote['rows']})
        overlap = {key: len(items & theirs[key]) for key, items in ours.items()}
        require(not any(overlap.values()), 'shared peer identity')
        result[scope] = dict(sha256=sha(raw), same_release=shared, overlaps=overlap, rows=size,
                             aliases=len(theirs['uid']), own_aliases=len(ours['uid']))
    return result


def screen(write=False):
    for pin, branch in [(STEER, 'graph-steer-6'), (PEER, 'codex-usotail')]:
        git('merge-base', '--is-ancestor', pin, 'origin/pt/' + branch)
    frame = plan()
    runtime = parse(verified(OUT / 'runtime.json', HOST_PIN))
    raw = blob(STEER, 'graph/steer6/exposure-ledger.json')
    tool = blob(STEER, 'tools/steer6/exposure_ledger.py')
    require(sha(raw) == LEDGER, 'wrong ledger 6')
    reports = {}
    with TemporaryDirectory() as folder:
        ledger = Path(folder) / 'ledger.json'
        ledger.write_bytes(raw)
        for arch in (PRIMARY, LOCAL):
            libraries = runtime['libraries'][arch]
            rows = [row for row in frame['rows'] if row['arch'] == arch]
            entries = candidates(rows, frame['panels'][arch] | dict(libraries=libraries))
            path = OUT / ('CANDIDATES-runtime-gfx942.json' if arch == PRIMARY else 'CANDIDATES-gfx1201.json')
            require(verified(path, HOST_PIN if arch == PRIMARY else DESIGN) == encode(entries), 'wrong admission set')
            report = subprocess.check_output([sys.executable, '-B', '-', 'admit', path, '--ledger', ledger,
                                              '--ledger-sha256', LEDGER, '--release', libraries[HOST[0]]],
                                             input=tool, cwd=ROOT).decode().splitlines()
            require(report[0] == f'{len(entries)} candidates: 0 VIOLATION, 0 UNDECLARED-SOFT, 0 warning, 0 info',
                    'ledger 6 hits')
            reports[arch] = dict(candidates_sha256=sha(encode(entries)), release=libraries[HOST[0]], report=report)
    results = dict(schema='splitcost/screen/1', plan_sha256=PLAN, runtime_sha256=sha(encode(read(OUT / 'runtime.json'))),
                   ledger=STEER, ledger_sha256=LEDGER, tool_sha256=sha(tool), admission=reports,
                   peer=PEER, crosswalk=peer(frame, runtime))
    publish(OUT / 'screen.json', encode(results), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    screen(parser.parse_args().write)
