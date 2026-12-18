#!/usr/bin/env python3
"""Usage: ATTR11_SERIES=t36 bash tools/attr11/queue.sh stage|all. One exposed timing window."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from attr11 import budget27, budget34, suite27
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, PTQ, digest, output


TAG = 'attr11t36'
MODE = 'L15-D-0000-0256'
NAME = MODE + '-1'
GPUS = list(range(8))
DATA = suite27.DATA.with_name('t36')
JOBS = DATA / 'L15-jobs.json'
OUT = suite27.OUT.with_name('t36')
FROZEN = ROOT / 'graph/edits/codex-attr11-t36-forecast.json'
RESULT = ROOT.parent / 'result'
HOLD = Path.home() / 'pt-locks/pool/HOLD'
STAGED = ('orchestration/bin/ptq', 'orchestration/ptpool.sh', 'tools/perfwave9/worker.py',
          'tools/graph_origami/evidence.py', 'tools/attr11/suite27.py', 'tools/attr11/budget27.py',
          'tools/attr11/budget34.py', 'tools/attr11/run36.py')


def inputs():
    output(PTQ, 'check-frozen', FROZEN)
    record = parse(FROZEN.read_bytes())
    require(record['experiment'] == TAG and record['budget']['mode'] == MODE and
            set(record['staged']) == set(STAGED), 'wrong T36 seal')
    for name, expected in record['staged'].items():
        worker.committed(ROOT / name)
        require(digest(ROOT / name) == expected, 'T36 staged code drift')
    raw = JOBS.read_bytes()
    require(sha(raw) == record['evidence']['hashes']['jobs.json'], 'changed E107 jobs')
    return parse(raw)


def stage(target):
    from perfwave9.stage import snapshot

    pin = git('rev-parse', 'HEAD')
    require(git('ls-remote', '--heads', 'origin', 'pt/codex-attr11').split() ==
            [pin, 'refs/heads/pt/codex-attr11'], 'unpublished T36 pin')
    publication = dict(revision=pin, committed=git('log', '-1', '--no-walk', '--format=%cI', pin),
                       verified_at=datetime.now(timezone.utc).isoformat())
    inputs()
    for name, expected in parse(FROZEN.read_bytes())['controller'].items():
        require(sha(verified(name, pin)) == expected, 'changed T36 controller')
    snapshot(target, pin, [FROZEN, LEDGER.with_name('frozen.json'), *(ROOT / name for name in STAGED)])
    worker.write(target / 'publication.json', publication)
    print('pushed T36 snapshot', pin, digest(FROZEN))


def reserve(publication, clock, now):
    before, pool, after = clock
    require(datetime.fromisoformat(publication['committed']) <= datetime.fromisoformat(publication['verified_at'])
            and datetime.fromisoformat(publication['verified_at']).timestamp() <= before <= after
            and pool <= now.timestamp(), 'T36 publication or clock bracket')
    require(now.timestamp() + after - pool < budget34.CUTOFF.timestamp(), 'T36 last start')
    return budget27.spent([], now)


def elapsed(start, end):
    prior = reserve(start['publication'], start['clock'], datetime.fromisoformat(start['started']))
    _, pool, after = start['clock']
    require(prior == start['prior_s'] == 0 and
            datetime.fromisoformat(end['ended']).timestamp() + after - pool <= budget34.STOP.timestamp(),
            'T36 prior attempt or hard stop')
    return budget27.spent([(start['started'], end['ended'])])


def execute(mode, target, locked):
    require(mode == MODE and target == '0,1,2,3,4,5,6,7' and ROOT.parent == (DATA / NAME).resolve(),
            'T36 needs one complete all-GPU window')
    require(not HOLD.exists(), 'HOLD')
    config = inputs()
    publication = parse((ROOT.parent / 'publication.json').read_bytes())
    require(publication['revision'] == git('rev-parse', 'HEAD') and
            publication['committed'] == git('log', '-1', '--no-walk', '--format=%cI', 'HEAD'), 'T36 pin drift')
    clock = list(map(float, (ROOT.parent / 'result.clock').read_text().splitlines()))
    env, binary = worker.runtime(config['build'], Path.home() / 'pt-data/codex-sk11/probe')
    prior = reserve(publication, clock, datetime.now(timezone.utc))
    require(not HOLD.exists(), 'HOLD before T36')
    args = SimpleNamespace(gpus=GPUS, folder=RESULT, timed=True, lane='l15', mode=mode)
    if locked:
        start = parse((RESULT / 'start.json').read_bytes())
        args.batch_deadline = datetime.fromisoformat(start['started']).timestamp() + 260
        worker.work(args, config, env, binary, freeze=FROZEN, repeat=True)
        return
    require(not LEDGER.exists() and not RESULT.exists() and
            [path.name for path in DATA.glob('L15-*') if path.is_dir()] == [NAME], 'prior T36 attempt')
    worker.write(DATA / 'dispatched.json', dict(mode=mode, freeze=digest(FROZEN), publication=publication))
    identity = dict(experiment=TAG, jobs_sha256=digest(JOBS), hold=False, prior_s=prior, publication=publication,
                    clock=clock, rocm=Path('/opt/rocm/.info/version').read_text().strip())
    worker.pool(args, config, FROZEN, ['-m', 'attr11.run36', mode, target, 'locked'], identity, TAG + '-' + mode)
    start, end = (parse((RESULT / name).read_bytes()) for name in ('start.json', 'end.json'))
    elapsed(start, end)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode')
    parser.add_argument('target')
    parser.add_argument('locked', nargs='?', choices=['locked'])
    args = parser.parse_args()
    if args.mode == 'stage':
        stage(Path(args.target))
    else:
        execute(args.mode, args.target, args.locked)
