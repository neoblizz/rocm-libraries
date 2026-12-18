#!/usr/bin/env python3
"""Usage: ATTR11_SERIES=t27 bash tools/attr11/queue.sh stage|all. T1 capture with a cumulative budget."""

import argparse
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from attr11 import common, run
from attr11.suite27 import DATA, FROZEN, PANELS, PASSES, PROGRAM, TAG, subset
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, PTQ, digest, output


def staged():
    sources = common.staged()
    for name in ('tools/attr11/run27.py', 'tools/attr11/suite27.py'):
        sources[name] = digest(ROOT / name)
    return sources


def validate(plan):
    require(plan['schema'] == 'attr11/t27/forecast/1' and plan['staged'] == staged()
            and list(PANELS) == plan['contract']['priority'] and plan['predicted_delta'].keys() == PANELS.keys()
            and all(item['passes'] == PASSES for item in plan['predicted_delta'].values()), 'T27 capture drift')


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
    print('pushed T27 snapshot', pin, digest(FROZEN))


def budget(mode):
    """Reserve the entire T1 chunk ceiling. No retries after release or partial strata out of order."""
    prior, spent = [], 0.
    for path in DATA.glob('L15*-*/result/start.json'):
        start = parse(path.read_bytes())
        folder = path.parent
        require(start['experiment'] == TAG and start['freeze'] == digest(FROZEN), 'unrelated T27 attempt')
        if not (folder / 'end.json').exists():
            require(not (folder / 'release.json').exists() and not (folder / 'ledger.jsonl').exists(), 'missing end')
            continue
        end = parse((folder / 'end.json').read_bytes())
        spent += (datetime.fromisoformat(end['ended']) - datetime.fromisoformat(start['started'])).total_seconds()
        if (folder / 'release.json').exists():
            require(end['codes'] == [0] * 8, 'earlier failed release')
            prior.append((start['started'], start['mode']))
    schedule = [f'{group}-{kind}-0000-{size:04}' for group, (_, size) in PANELS.items() for kind in PASSES]
    require([key for _, key in sorted(prior)] + [mode] == schedule[:len(prior) + 1], 'out-of-order pass')
    require(0 <= spent <= 300, 'less than one full chunk left in T27 budget')


def execute(mode, target, locked):
    run.DATA, run.FROZEN, run.PROGRAM = DATA, FROZEN, PROGRAM
    run.subset, run.validate = subset, validate
    gpus = list(map(int, target.split(',')))
    require(gpus == list(range(8)), 'need all eight lanes')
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
    require(not run.capture.HOLD.exists() and len(data['jobs']) <= 21 * len(gpus), 'HOLD or oversized chunk')
    args = SimpleNamespace(gpus=gpus, folder=run.RESULT, timed=True, lane='add11', mode=mode)
    identity = dict(rocm=Path('/opt/rocm/.info/version').read_text().strip(), hold=False, experiment=TAG,
                    jobs_sha256=data['plan_sha256'])
    worker.pool(args, data, FROZEN, ['-m', 'attr11.run27', mode, target, 'locked'], identity, TAG + '-' + mode)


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
