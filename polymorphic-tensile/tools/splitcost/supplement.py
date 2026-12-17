#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.supplement [--write]. CPU only, no labels."""

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from graph_origami.evidence import ROOT, encode, publish, require, sha
from splitcost.inventory import EDITS, HOST, LOCAL, PRIMARY, history
from splitcost.protocol import OUT, PLAN, plan, read
from splitcost.register import PROBES, candidates, draft, graph
from splitcost.screen import LEDGER, PEER, STEER, blob, peer, screen
from splitx.protocol import command


def supplement(frame, blocked):
    for arch in (PRIMARY, LOCAL):
        for offset, index in enumerate(PROBES[arch]):
            origin = next(row for row in frame['rows'] if row['arch'] == arch and row['index'] == index)
            kernel = frame['panels'][arch]['kernels'][origin['uid']] | dict(anchors=[origin['anchor']])
            height, width = origin['cell']['MT0'], origin['cell']['MT1']
            require(origin['role'] == 'probe' and origin['level'] == 0, 'not an original probe')
            small = (3, 2) if arch == LOCAL and index == 4115 else (2, 2)
            if small != (2, 2):
                require('gfx1201|64|256|512|1' in blocked, 'unexplained exposed grid exclusion')
            levels = [(-1, *small, (4, 2)[offset])]
            if arch == PRIMARY:
                maximum = (128 << 20) // (8 * height * width)
                _, across, down = min((abs(count * height - maximum // count * width), count, maximum // count)
                                      for count in range(2, maximum) if not maximum % count)
                levels.append((3, across, down, 2))
            for level, across, down, parts in levels:
                for depth in (512, 1024):
                    shape = [height * across, width * down, 1, depth]
                    row = draft(arch, kernel, origin['anchor'], shape, parts, 'probe', origin['lane'])
                    require(row['problem'] not in blocked and row['padded'] == row['workspace']
                            and depth % (parts * row['cell']['DU']) == 0, 'S1 collision, allocation or granularity')
                    command(frame, row)
                    yield row | dict(level=level)


def amendment(write=False):
    screen()
    frame, runtime = plan(), read(OUT / 'runtime.json')
    blocked = history()[0]['problem'] | {row[key] for row in frame['rows'] for key in ('problem', 'source')}
    rows = list(supplement(frame, blocked))
    require(len(rows) == len({row['problem'] for row in rows}) == 12, 'incomplete S1')
    union = frame | dict(rows=frame['rows'] + rows)
    raw = blob(STEER, 'graph/steer6/exposure-ledger.json')
    require(sha(raw) == LEDGER, 'wrong ledger')
    reports = {}
    with TemporaryDirectory() as folder:
        ledger = Path(folder) / 'ledger.json'
        ledger.write_bytes(raw)
        for arch in (PRIMARY, LOCAL):
            libraries = runtime['libraries'][arch]
            selected = [row for row in union['rows'] if row['arch'] == arch]
            values = candidates(selected, union['panels'][arch] | dict(libraries=libraries))
            path = OUT / f'CANDIDATES-union-{arch}.json'
            publish(path, encode(values), write)
            report = subprocess.check_output([sys.executable, '-B', '-', 'admit', path, '--ledger', ledger,
                                              '--ledger-sha256', LEDGER, '--release', libraries[HOST[0]]],
                                             input=blob(STEER, 'tools/steer6/exposure_ledger.py'), cwd=ROOT)
            require(b'0 VIOLATION, 0 UNDECLARED-SOFT, 0 warning' in report, 'S1 exposure')
            reports[arch] = dict(sha256=sha(encode(values)), report=report.decode().splitlines())
    result = dict(schema='splitcost/S1/1', plan_sha256=PLAN, rows=rows, peer=PEER, crosswalk=peer(union, runtime),
                  ledger=STEER, ledger_sha256=LEDGER, reports=reports,
                  excluded=dict(problem='gfx1201|64|256|512|1', reason='ledger 6', grid=[2, 2]))
    publish(OUT / 'supplement.json', encode(result), write)
    export = graph('s1', {'graph/splitcost/plan.json': PLAN, 'graph/splitcost/supplement.json': sha(encode(result))},
                   [row | dict(predicted_delta_pct=None, measured_delta_pct=None) for row in rows])
    publish(EDITS / 'codex-splitcost-s1.json', encode(export), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    amendment(parser.parse_args().write)
