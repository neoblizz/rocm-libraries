#!/usr/bin/env python3
"""Usage: ATTR11_SERIES=t34 bash tools/attr11/queue.sh stage|all. Same tree capture, separate tranches."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from attr11 import budget27, budget34, run, run27
from attr11.budget34 import DATA, GROUP, SEAL, TAG
from attr11.suite27 import FROZEN
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, PTQ, digest, output


def validate(plan):
    run27.validate(plan)
    output(PTQ, 'check-frozen', SEAL)
    budget34.sources(plan)


def stage(target):
    from perfwave9.stage import snapshot

    pin = git('rev-parse', 'HEAD')
    require(git('ls-remote', '--heads', 'origin', 'pt/codex-attr11').split() ==
            [pin, 'refs/heads/pt/codex-attr11'], 'unpublished acquisition pin')
    output(PTQ, 'check-frozen', FROZEN)
    plan = parse(verified(FROZEN, budget27.FORECAST_PIN))
    validate(plan)
    table = plan['predicted_delta'][GROUP]
    require(sha(verified(table['path'], pin)) == table['sha256'] and digest(DATA / f'{GROUP}-jobs.json') ==
            table['jobs_sha256'], 'changed tree inputs')
    snapshot(target, pin, [FROZEN, budget27.SEAL, SEAL, LEDGER.with_name('frozen.json'),
                           *(ROOT / name for name in budget34.sources(plan))])
    print('pushed T34 snapshot', pin, digest(SEAL))


def budget(mode):
    prior, intervals = [], []
    for folder in DATA.glob('L15*-*/result'):
        if not any(folder.iterdir()):
            continue
        start = parse((folder / 'start.json').read_bytes())
        end = parse((folder / 'end.json').read_bytes())
        require(start['experiment'] == TAG and start['freeze'] == digest(FROZEN) and start['mode'] in budget34.MODES
                and start['commit'] == git('rev-parse', 'HEAD'), 'unrelated T34 attempt')
        intervals.append((start['started'], end['ended']))
        if (folder / 'release.json').exists():
            require(end['codes'] == [0] * 8, 'earlier failed release')
            prior.append((start['started'], start['mode']))
    budget34.reserve(mode, prior, intervals, datetime.now(timezone.utc))


def execute(mode, target, locked):
    for path in (SEAL, budget27.SEAL, ROOT / budget27.CHECK, *(ROOT / name for name in budget34.EXTRA)):
        worker.committed(path)
    run.DATA, run.FROZEN, run.PROGRAM = DATA, FROZEN, DATA / 'v1'
    run.subset, run.validate = budget34.subset, validate
    gpus = list(map(int, target.split(',')))
    require(gpus == list(range(8)), 'T34 requires all eight lanes')
    if locked:
        try:
            run.locked(mode, gpus)
        except Exception:
            (run.RESULT / 'failed').touch()
            raise
        return
    require(not LEDGER.exists() and not run.RESULT.exists(), 'stale run')
    data, _, _ = run.inputs(mode)
    budget(mode)
    require(not run.capture.HOLD.exists() and len(data['jobs']) == 88, 'HOLD or wrong tree support')
    args = SimpleNamespace(gpus=gpus, folder=run.RESULT, timed=True, lane='add11', mode=mode)
    identity = dict(rocm=Path('/opt/rocm/.info/version').read_text().strip(), hold=False, experiment=TAG,
                    jobs_sha256=data['plan_sha256'])
    worker.pool(args, data, FROZEN, ['-m', 'attr11.run34', mode, target, 'locked'], identity, TAG + '-' + mode)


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
