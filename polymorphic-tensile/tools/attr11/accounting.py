#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.accounting [--raw] [--write | --partial]."""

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


def audit(args):
    if args.t19:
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
    if args.t19:
        require(all(run['metadata']['start']['experiment'] == TAG and run['metadata']['start']['commit'] == pin
                    and run['metadata']['start']['freeze'] == sha(frozen) for run in runs), 'T19 pin')
        require(len(cutoffs) == 1 and cutoffs[0]['run'] == 'L8A-R-0000-0448-1' and cutoffs[0]['accepted'] == 0
                and cutoffs[0]['end']['codes'] == [1] * 8, 'T19 cutoff history')
    else:
        require(not cutoffs, 'unexpected released failure')
    passes = coverage(runs, plan, not args.partial)
    refused = len(attempts) - len(cutoffs)
    result = dict(scope='New successful ranges only for utilization; PTQ includes pre-release failures.',
                  rocm='7.2.0', sku='M3000100', power_cap_w=750, pre_release_attempts=refused,
                  total=utilization(runs), by_pass=passes, ptq=ledger(runs, attempts, args.raw, **source))
    if cutoffs:
        result.update(scope='Successful ranges only for utilization; PTQ also includes refusals and the failed release.',
                      cutoff_attempts=len(cutoffs), cutoff_lane_seconds=sum(row['lane_seconds'] for row in cutoffs))
    print('ranges', len(runs), 'jobs', result['total']['jobs'], 'pre-release', refused, 'ptq', result['ptq'])
    if not args.partial:
        save('accounting.json', result, args.write, out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--t19', action='store_true', help='audit only the separate T19 tranches')
    parser.add_argument('--raw', action='store_true', help='also compare the complete private event multiset')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--partial', action='store_true', help='audit a checkpoint, no publication')
    audit(parser.parse_args())
