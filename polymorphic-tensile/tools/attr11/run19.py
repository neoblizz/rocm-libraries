#!/usr/bin/env python3
"""Usage: ATTR11_SERIES=t19 bash tools/attr11/queue.sh stage|all. Separate freeze, same T1 worker."""

import argparse
from pathlib import Path
from types import SimpleNamespace

from attr11 import common, run
from attr11.suite19 import DATA, FROZEN, PANELS, PROGRAM, TAG, subset
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, PTQ, digest, output


def staged():
    sources = common.staged()
    for name in ('tools/attr11/run19.py', 'tools/attr11/suite19.py'):
        sources[name] = digest(ROOT / name)
    return sources


def validate(plan):
    require(plan['schema'] == 'attr11/t19/forecast/1' and plan['staged'] == staged() and
            plan['predicted_delta'].keys() == PANELS.keys() and plan['contract']['priority'] == list(PANELS),
            'different T19 runner or census')


def stage(target):
    from perfwave9.stage import snapshot

    pin = git('rev-parse', 'HEAD')
    require(git('ls-remote', '--heads', 'origin', 'pt/codex-attr11').split() ==
            [pin, 'refs/heads/pt/codex-attr11'], 'unpublished acquisition pin')
    output(PTQ, 'check-frozen', FROZEN)
    plan = parse(verified(FROZEN, pin))
    validate(plan)
    for group, item in plan['predicted_delta'].items():
        require(sha(verified(item['path'], pin)) == item['sha256']
                and digest(DATA / f'{group}-jobs.json') == item['jobs_sha256'], 'changed inputs')
    snapshot(target, pin, [FROZEN, LEDGER.with_name('frozen.json'), *(ROOT / name for name in staged())])
    print('pushed T19 snapshot', pin, digest(FROZEN))


def execute(mode, target, locked):
    """Select the independently sealed T19 inputs for this process. Never edit T1's sealed capture code."""
    run.DATA, run.FROZEN, run.PROGRAM = DATA, FROZEN, PROGRAM
    run.subset, run.validate = subset, validate
    gpus = list(map(int, target.split(',')))
    if locked:
        try:
            run.locked(mode, gpus)
        except Exception:
            (run.RESULT / 'failed').touch()
            raise
        return
    require(not LEDGER.exists() and not run.RESULT.exists() and gpus and len(set(gpus)) == len(gpus)
            and set(gpus) <= set(range(8)), 'stale run or invalid GPUs')
    data, _, _ = run.inputs(mode)
    require(len(data['jobs']) <= common.LIMIT * len(gpus) and not run.capture.HOLD.exists(), 'HOLD or oversized')
    args = SimpleNamespace(gpus=gpus, folder=run.RESULT, timed=True, lane='add11', mode=mode)
    identity = dict(rocm=Path('/opt/rocm/.info/version').read_text().strip(), hold=False, experiment=TAG,
                    jobs_sha256=data['plan_sha256'])
    worker.pool(args, data, FROZEN, ['-m', 'attr11.run19', mode, target, 'locked'], identity, TAG + '-' + mode)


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
