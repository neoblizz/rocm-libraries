#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.placement [--write]. Reconstruct T6 from pinned inputs."""

import argparse
from datetime import datetime, timezone
import re

from graph_origami.evidence import ROOT, encode, git, publish, require, sha, verified
from splitcost.protocol import DATA, OUT, PLAN, plan, read


PROBE_ARCHIVE = '5386f4c5dcadb2666bfdf70ff81ad36bcdd03a67'
PROBE_PERMITS = ('cc190899476d3998bf18e0274e5296c36940ab07', '9bde59ab6509e29bc3fb4e5facabdd97ab30f867')


def publication():
    records = read(OUT / 'probe-raw.json')
    reference = 'refs/remotes/origin/pt/codex-splitcost'
    entries = git('reflog', 'show', '--format=%gD|%H|%gs', '--date=iso-strict', reference).splitlines()
    result = {}
    for lane, pin in zip(('local', 'bare'), PROBE_PERMITS, strict=True):
        entry, = [line for line in entries if line.endswith('|' + pin + '|update by push')]
        stamp = re.fullmatch(reference + r'@\{([^}]+)\}\|[a-f0-9]{40}\|update by push', entry)[1]
        pushed = datetime.fromisoformat(stamp).astimezone(timezone.utc)
        opening = next(row['end']['clock_brackets'][0]['workstation_start'] for row in records
                       if row['begin']['lane'] == lane)
        require(pushed.timestamp() + 1 <= datetime.fromisoformat(opening).timestamp(), 'insufficient push margin')
        result[lane] = dict(pin=pin, first_bracket=opening, workstation_ref_update_utc=pushed.isoformat(),
                            ref_event='update by push', precision='whole second', entry_sha256=sha(entry.encode()))
    return result


def amend(write):
    stop = verified(OUT / 'scheduled-stop.json', PROBE_ARCHIVE)
    frame = plan()
    old = [row for row in frame['rows'] if row['role'] == 'test']
    unseen = [row for row in old if row['lane'] == 'scheduled']
    started = {row['id'] for row in old if row['lane'] != 'scheduled'}
    require(len(unseen) == 40 and len(started) == 111, 'unexpected assignment')
    path = OUT / 'placement.json'
    if write:
        steering = (ROOT / 'sessions/codex-splitcost/ORCHESTRATOR.md').read_text()
        block = steering.split('Lane decision (answers C10', 1)[1].split('Publication order:', 1)[0]
        require('No retry of the scheduled allocation' in block and 'gate that remainder on the bare' in block,
                'missing T6 decision')
        folder = DATA / 'runs/test-gate'
        attempts = list(folder.glob('*/*.begin.json'))
        require(not list((folder / 'scheduled').iterdir()) and {read(item)['id'] for item in attempts} == started,
                'started or missing gate case')
        local = dict(decision_sha256=sha(block.encode()), probe_publication=publication())
    else:
        local = read(path)['workstation_receipts']
    result = dict(schema='splitcost/placement/1', plan_sha256=PLAN, stop_sha256=sha(stop),
                  authority='T6: no retry; only the unstarted scheduled remainder moves to bare',
                  timed_lanes=dict(gfx942='bare', gfx1201='local'), workstation_receipts=local,
                  original_gate_ids=sorted(started),
                  remainder=[dict(id=row['id'], original_sha256=sha(encode(row)), lane='bare',
                                  amended_sha256=sha(encode(row | dict(lane='bare')))) for row in unseen])
    publish(path, encode(result), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    amend(parser.parse_args().write)
