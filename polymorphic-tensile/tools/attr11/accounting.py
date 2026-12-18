#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.accounting [--t19 | --t27 | --t34] [--raw] [--write | --partial]."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from attr11 import released
from attr11.atlas import save
from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9 import trace
from perfwave9.panel import compact


def utilization(runs):
    lanes, initial, final, samples = [], [], [], 0
    idle = busy = seconds = lane_seconds = 0.
    for run in runs:
        info = run['metadata']
        width = len(info['start']['gpus'])
        lanes.append(width)
        initial.extend(info['start']['initial'])
        final.extend(info['end']['final'])
        weight = width * info['usage_samples']
        samples += weight
        idle += weight * info['zero_use_fraction']
        busy += weight * info['mean_use_pct']
        seconds += info['elapsed_s']
        lane_seconds += width * info['elapsed_s']
    require(samples > 0 and len(initial) == len(final) == sum(lanes), 'incomplete utilization')
    return dict(chunks=len(runs), jobs=sum(run['metadata']['start']['jobs'] for run in runs),
                started=runs[0]['metadata']['start']['started'], ended=runs[-1]['metadata']['end']['ended'],
                seconds=seconds, max_seconds=max(run['metadata']['elapsed_s'] for run in runs),
                lanes={str(key): value for key, value in Counter(lanes).items()}, lane_seconds=lane_seconds,
                control_sets=sum(lanes), refused_sets=sum(not control.get('supported', control.get('bytes_ok'))
                    for run in runs for control in run['controls'].values()),
                preflight_zero=initial.count(0), final_zero=final.count(0), lane_samples=samples,
                mean_use_pct=busy / samples, zero_use_fraction=idle / samples)


def ledger(runs, attempts, raw, tag='attr11', folder=Path.home() / 'pt-data/codex-attr11/runs'):
    rows = [entry for line in (ROOT / 'orchestration/ledger/ledger.jsonl').read_bytes().splitlines()
            if (entry := parse(line)).get('tranche', '').startswith(tag + '-')]
    events = sorted(map(compact, rows))
    require(len(set(events)) == len(events), 'duplicate PTQ events')
    tranches = {tag + '-' + run['run'].rsplit('-', 1)[0] for run in runs + attempts}
    require({row['tranche'] for row in rows} <= tranches, 'unexpected tranche')
    if raw:
        local = []
        for receipt in runs + attempts:
            path = folder / receipt['run'] / 'result/ledger.jsonl'
            expected = receipt.get('metadata', receipt).get('ledger_sha256')
            if not expected:
                require(not path.exists(), 'unrecorded ledger')
                continue
            contents = path.read_bytes()
            require(sha(contents) == expected, 'raw ledger changed')
            local.extend(compact(parse(line)) for line in contents.splitlines())
        require(sorted(local) == events, 'missing or extra PTQ events')
    kinds = Counter(row['kind'] for row in rows)
    starts = sum(len(run['controls']) for run in runs)
    require(kinds['timed-start'] == kinds['timed-exit'] >= starts, 'missing PTQ worker records')
    return dict(rows=len(events), kinds=kinds, completed_lane_exits=starts,
                sorted_compact_sha256=sha(b''.join(events)))


def coverage(runs, plan, complete):
    seen, groups = Counter(), defaultdict(list)
    expected = {f'{panel}-{kind}': info['bodies'] for panel, info in plan.items() for kind in info['passes']}
    for receipt in runs:
        mode, _ = receipt['run'].rsplit('-', 1)
        key, low, high = mode.rsplit('-', 2)
        info = receipt['metadata']
        start, end = info['start'], info['end']
        require(key in expected and mode == start['mode'] and seen[key] == int(low) < int(high) <= expected[key]
                and start['jobs'] == int(high) - int(low), 'missing or duplicate range')
        require(not start['hold'] and 0 < info['elapsed_s'] < 300 and start['rocm'] == '7.2.0'
                and set(receipt['controls']) == set(map(str, start['gpus']))
                and start['initial'] == end['codes'] == [0] * len(start['gpus']), 'chunk gates')
        trace.metadata([start['before'], end['after']])
        seen[key] = int(high)
        groups[key].append(receipt)
    require(not complete or seen == expected, 'missing passes')
    return {key: utilization(items) for key, items in groups.items()}


def window(runs, attempts, *, tree=False):
    from datetime import datetime

    from attr11 import budget27, budget34
    from attr11.suite27 import PANELS, PASSES

    verified(budget27.SEAL, released.T27_RUNNER)
    schedule = [f'{group}-{kind}-0000-{size:04}' for group, (_, size) in PANELS.items() for kind in PASSES]
    if tree:
        verified(budget34.SEAL, released.T34_RUNNER)
        schedule = budget34.MODES
    require(all(run['metadata']['start']['gpus'] == list(range(8)) for run in runs)
            and [run['run'].rsplit('-', 1)[0] for run in runs] == schedule[:len(runs)], 'wrong order or lanes')
    times = []
    for run in runs + attempts:
        info = run.get('metadata', run)
        if 'start' not in info:
            require(not run['released'], 'unaccounted release')
            continue
        start, end = info['start']['started'], info['end']['ended']
        times.append((start, end, run['run'], info.get('elapsed_s')))
    intervals, table = [], []
    for start, end, name, observed in sorted(times, key=lambda row: datetime.fromisoformat(row[0])):
        if tree:
            require(datetime.fromisoformat(start) < budget34.CUTOFF and datetime.fromisoformat(end) <= budget34.STOP,
                    'late T34 receipt')
        before = budget27.spent(intervals, datetime.fromisoformat(start))
        elapsed = budget27.spent([(start, end)])
        require(observed is None or abs(elapsed - observed) < 1e-6, 'T27 interval differs from receipt')
        intervals.append((start, end))
        table.append(dict(run=name, started=start, ended=end, prior_s=before, elapsed_s=elapsed,
                          cumulative_s=budget27.spent(intervals)))
    require([item['run'] for item in table if item['run'] in {run['run'] for run in runs}]
            == [run['run'] for run in runs], 'nonchronological pass order')
    return dict(budget_seconds_used=budget27.spent(intervals), intervals=table)


def tree_reserve(runs, attempts):
    """Scheduling estimate made before W ended, not a measurement on any tree case."""
    require([run['run'].rsplit('-', 1)[0] for run in runs] ==
            [f'L15P-{kind}-0000-0168' for kind in 'CRW'] and not attempts, 'incomplete parallel study')
    clock, read = [run['metadata']['elapsed_s'] for run in runs[:2]]
    expected = (clock + read) * (1 + 88 / 168) + read
    require(expected > 300, 'no projected reserve shortfall')
    return dict(group='L15T', bodies=88, jobs=264, status='not acquired; no counter claim',
                projected_prior_to_last_s=expected, limit_s=300,
                rule='parallel W estimated at R duration; tree C and R at 88/168 of parallel C and R')


def audit(args):
    if args.t34:
        from attr11 import budget34, clock34, suite27
        from attr11.budget27 import FORECAST_PIN
        from attr11.budget34 import TAG

        out, forecast, pin = budget34.OUT, suite27.FROZEN, FORECAST_PIN
        source = dict(tag=TAG, folder=budget34.DATA / 'runs')
    elif args.t27:
        from attr11.budget27 import FORECAST_PIN
        from attr11.suite27 import DATA, FROZEN, OUT, TAG

        out, forecast, pin = OUT, FROZEN, FORECAST_PIN
        source = dict(tag=TAG, folder=DATA / 'runs')
    elif args.t19:
        from attr11.suite19 import DATA, FROZEN, OUT, TAG

        out, forecast, pin = OUT, FROZEN, released.T19_PIN
        source = dict(tag=TAG, folder=DATA / 'runs')
    else:
        out, forecast, pin = released.OUT, released.FORECAST, released.PIN
        source = {}

    def read(name):
        return list(map(parse, (out / (name + '.jsonl')).read_bytes().splitlines()))

    runs, attempts = read('runs'), read('attempts')
    cutoffs = [row for row in attempts if row['released']]
    require(len({row['run'] for row in runs + attempts}) == len(runs) + len(attempts), 'attempts')
    frozen = verified(forecast, pin)
    plan = parse(frozen)['predicted_delta']
    if args.t34:
        budget34.sources(parse(frozen))
        plan = {budget34.GROUP: plan[budget34.GROUP]}
    if args.t19 or args.t27 or args.t34:
        runner = released.T34_RUNNER if args.t34 else released.T27_RUNNER if args.t27 else pin
        require(all(run['metadata']['start']['experiment'] == TAG and run['metadata']['start']['commit'] == runner
                    and run['metadata']['start']['freeze'] == sha(frozen) for run in runs), 'acquisition pin')
    if args.t19:
        require(len(cutoffs) == 1 and cutoffs[0]['run'] == 'L8A-R-0000-0448-1' and cutoffs[0]['accepted'] == 0
                and cutoffs[0]['end']['codes'] == [1] * 8, 'T19 cutoff history')
    else:
        require(not cutoffs, 'unexpected released failure')
    omitted = None
    if args.t27 and not args.partial and len(runs) == 3:
        omitted = tree_reserve(runs, attempts)
        plan = {'L15P': plan['L15P']}
    passes = coverage(runs, plan, not args.partial)
    refused = len(attempts) - len(cutoffs)
    result = dict(scope='New successful ranges only for utilization; PTQ includes pre-release failures.',
                  rocm='7.2.0', sku='M3000100', power_cap_w=750, pre_release_attempts=refused,
                  total=utilization(runs), by_pass=passes, ptq=ledger(runs, attempts, args.raw, **source))
    if args.t27:
        require(parse(frozen)['contract']['cumulative_seconds'] == 600, 'T27 budget')
        result.update(window(runs, attempts), omitted=omitted)
    if args.t34:
        result.update(window(runs, attempts, tree=True), clock_proof=clock34.prove(runs[0]['metadata']['start']))
    if cutoffs:
        result.update(scope='Successful ranges only for utilization; PTQ also includes refusals and the failed release.',
                      cutoff_attempts=len(cutoffs), cutoff_lane_seconds=sum(row['lane_seconds'] for row in cutoffs))
    print('ranges', len(runs), 'jobs', result['total']['jobs'], 'pre-release', refused, 'ptq', result['ptq'])
    if not args.partial:
        save('accounting.json', result, args.write, out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    tranche = parser.add_mutually_exclusive_group()
    tranche.add_argument('--t19', action='store_true', help='audit only the separate T19 tranches')
    tranche.add_argument('--t27', action='store_true', help='audit only the separate T27 tranches')
    tranche.add_argument('--t34', action='store_true', help='audit only the separate T34 tree tranches')
    parser.add_argument('--raw', action='store_true', help='also compare the complete private event multiset')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--partial', action='store_true', help='audit a checkpoint, no publication')
    audit(parser.parse_args())
