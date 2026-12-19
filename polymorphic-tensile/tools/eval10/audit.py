#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.audit E|F|G|L|L2 DIR [--write]  # pool transcript to evidence"""

import argparse
from pathlib import Path
import runpy

from eval10 import gate, timed
from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9 import trace
from perfwave9.panel import compact, save
from perfwave9.trace import stamp


def barriers(folder, batches, entries, *, gpus=gate.GPUS):
    release = stamp(gate.read(folder / 'release.json')['started'])
    last_primary = 0
    first_repeat = float('inf')
    for gpu in gpus:
        begin, end = [item for item in entries if item.get('gpu') == str(gpu)]
        ready, primary, stop = [gate.read(folder / f'{name}{gpu}.json') for name in ('ready', 'primary', 'exit')]
        boundary = stamp(primary['finished'])
        previous = stamp(stop['started'])
        require(stamp(begin['time']) <= stamp(ready['ready']) <= release <= previous <= boundary
                <= stamp(stop['finished']) <= stamp(end['time']) and begin['started'] == end['started']
                and primary['gpu'] == gpu, 'invalid locked interval')
        for index in range(stop['batches']):
            batch = batches[f'gpu{gpu}-{index:04}']
            started, finished = stamp(batch['started']), stamp(batch['finished'])
            require(previous <= started < finished <= stamp(stop['finished']), 'invalid batch window')
            if batch['replicate']:
                first_repeat = min(first_repeat, started)
            else:
                require(finished <= boundary, 'late primary')
            previous = finished
        last_primary = max(last_primary, boundary)
    require(last_primary <= first_repeat < float('inf'), 'replica before all primary markers')
    return first_repeat - last_primary


def chronology(publication, windows, batches):
    before, pool, after = windows['clock_bracket_s']
    first = min(stamp(batch['started']) for batch in batches.values())
    require(stamp(publication['pushed']) <= stamp(publication['verified_at']) <= before
            and stamp(publication['pushed']) < first + before - pool, 'launch preceding publication')
    return [trace.workstation(first + endpoint - pool) for endpoint in (before, after)]


def collect(group, folder):
    from eval10.release import validate

    start, end = [gate.read(folder / f'{file}.json') for file in ('start', 'end')]
    trace.metadata([start['before'], end['after']])
    pin = start['commit']
    publication = start['publication']
    require(start['mode'] == group and start['lane'] == group.lower() and start['gpus'] == gate.GPUS
            and start['initial'] == end['codes'] == [0] * 8 and pin == publication['revision']
            and start['committed'] == publication['committed'] == git('log', '-1', '--no-walk', '--format=%cI', pin),
            'incomplete pool run')
    receipt = validate(group, pin)
    timed.ordering(group, receipt, publication)
    release = timed.path(group, 'release.json')
    jobs = verified(timed.path(group, 'jobs.json'), pin)
    config = parse(jobs)
    require(sha(verified(release, pin)) == start['freeze'] and sha(jobs) == start['jobs_sha256'] == gate.PANELS[group][0]
            and receipt['peer']['joint'][group] == start['prices'] and start['jobs'] == len(config['jobs']),
            'not the frozen jobs')
    entries = trace.ledger(folder, start, release, 'eval10-' + group)
    proof, counts = gate.transcripts(folder, config['jobs'], config['replicate'], timed=True)
    windows = trace.windows(folder, start, end, counts)
    windows['after_barrier_s'] = barriers(folder, proof['batches'], entries)
    windows['first_batch_bracket'] = chronology(publication, windows, proof['batches'])
    if group in timed.DEADLINES:
        windows['end_bracket'] = timed.completion(windows['clock_bracket_s'], end['ended'])
    windows['ptq'] = runpy.run_path(str(timed.PTQ))['tranche_summary'](entries)
    require('GPU idle' in windows['ptq'] and 'n/a' not in windows['ptq'], 'missing pool bracket')
    blind = parse(verified(timed.path(group, 'gate.json'), pin))
    require(proof['device'] == blind['device'], 'changed GPU or HIP runtime')
    different = [(run, case, arm) for run in ('rows', 'replicates') for case, row in proof[run].items()
                 for arm in 'ST' if row['gates'][arm] != blind['rows'][case]['gates'][arm]]
    return dict(schema='eval10/evidence/1', start=start, end=end, ledger=entries, windows=windows,
                gate_fingerprint_changes=different, **proof)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=gate.PANELS)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    evidence = collect(args.group, args.folder)
    raw = compact(evidence)
    require(len(raw) < 5_000_000, 'oversized evidence')
    save(timed.path(args.group, 'trace.json'), raw, args.write)
    windows = evidence['windows']
    print(sha(raw), len(evidence['rows']), len(evidence['replicates']), 'fingerprint changes',
          len(evidence['gate_fingerprint_changes']), windows['first_batch_bracket'])
    print('seconds', windows['suite_s'], 'busy=0 %', windows['idle_pct'], windows['ptq'])
