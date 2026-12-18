#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.worker pilot r000 | seal | run [--until N]."""

import argparse
from collections import Counter
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import time

from gfx1201_axis.frame import line
from gfx1201_axis.worker import LOCK, PTQ
from gfx1201_9.panel import json_lines, read_lines
from gfx1201_9.worker import device_check, now, run_case, signatures
from gfx1201_10.panel import CASES, DATA, INVENTORY, MANIFEST, OUT, PRICES, RULE, SCREEN, SESSION, replicas
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified


FROZEN = 'd19955a9e48751e3eaf77bbc88a3b7c3cc98acf4'
PROTOCOL = OUT / 'protocol.json'
RECEIPTS = OUT / 'receipts.jsonl'
CHUNKS = OUT / 'chunks.jsonl'
STEERING = ROOT / 'sessions' / SESSION / 'ORCHESTRATOR.md'
EXTRA = [Path(__file__).parent / name for name in ('worker.py', 'panel.py', 'predict.py', 'checked.patch')]


def steering():
    return sha(STEERING.read_bytes()) if STEERING.exists() else 'absent'


def ledger(kind, summary, **metadata):
    row = dict(session=SESSION, kind='gfx1201_10_' + kind, forecast_commit=FROZEN, summary=summary, **metadata)
    subprocess.run([PTQ, 'ledger-add', json.dumps(row, allow_nan=False)], check=True)


def checked(path):
    subprocess.run([PTQ, 'check-frozen', path], check=True, stdout=subprocess.DEVNULL)


def forecast():
    for path in (RULE, PRICES):
        checked(path)
    for name, digest in parse(verified(RULE, FROZEN))['evidence'].items():
        require(digest == sha(verified(name, FROZEN)), 'changed forecast input')
    cases = unique((row['id'], row) for row in read_lines(CASES))
    prices = unique((row['id'], row) for row in read_lines(PRICES))
    proof = parse(MANIFEST.read_bytes())
    screen = parse(SCREEN.read_bytes())
    require(list(cases) == list(prices) == screen['cleared'] and not any(screen['hits'].values()), 'panel drift')
    require(replicas(cases.values()) == screen['replicas'], 'replica drift')
    require(all(row['uid'] == prices[key]['uid'] and prices[key]['calls'] == 1 for key, row in cases.items()),
            'identity or replay count')
    return {key: (row, prices[key], proof.get(row['uid'])) for key, row in cases.items()}


def order(items):
    return [('primary', key) for key in items] + [('replica', key) for key in parse(SCREEN.read_bytes())['replicas']]


def seal():
    require(not RECEIPTS.exists() and not CHUNKS.exists(), 'timing already started')
    items = forecast()
    git('merge-base', '--is-ancestor', FROZEN, 'origin/pt/' + SESSION)
    protocol = dict(baseline_commit='9adc6cf75025dfc31a29d9a20cd549ba87c15ea9', candidate_commit=FROZEN,
                    benchmark_set=str(PRICES.relative_to(ROOT)), prices=sha(PRICES.read_bytes()),
                    rule=sha(RULE.read_bytes()), order=sha(encode(order(items))), sealed=now(),
                    signatures=signatures(DATA, INVENTORY, EXTRA), pattern_check_result='skipped',
                    repeat_count='2*(arm count + clone) ABBA/BAAB blocks; 4 warmups, 1 timed per slot; '
                                 'full mixed D checked after each replay, outside events',
                    clocks='HIP property in receipts, no pin or SMI telemetry', power_cap_w=None,
                    receipt='v3 pointer-free normalized; insert ends[tag].word LE at byte 4. '
                            'gfx1201_9.receipt:decode,schedule; last arm clones on')
    publish(PROTOCOL, encode(protocol), True)
    subprocess.run([PTQ, 'freeze', PROTOCOL], check=True)


def checked_snapshot(label):
    from gfx1201_10.audit import snapshot

    state = device_check(label, DATA)
    if state['dxg_holders']:
        holders = parse((DATA / 'holders' / label).read_bytes())['holders']
        time.sleep(1)
        require(all(not Path('/proc', pid).exists() for pid in holders), 'persistent device holder')
        state['all_exited'] = True
        state['recheck'] = device_check(label + '-recheck', DATA)
    snapshot(state)
    return state


def idle(label):
    prior = device_check(label + '-gap', DATA)
    time.sleep(2)
    state = checked_snapshot(label)
    return dict(state, before_gap=prior)


def locked(run, keys, expected):
    started = time.monotonic()
    descriptors = [int(entry.name) for entry in Path('/proc/self/fd').iterdir()
                   if entry.resolve() == Path.home() / 'pt-locks/gpu-local.lock']
    require(len(descriptors) == 1, 'missing gpu-lock.sh')
    fcntl.flock(descriptors[0], fcntl.LOCK_EX | fcntl.LOCK_NB)
    label = f'{run}-{time.time_ns()}'
    initial = idle(label + '-start')
    require(expected == steering(), 'steering changed')
    items = forecast()
    timed = run != 'pilot'
    directory = DATA / (run if timed else label)
    directory.mkdir(exist_ok=True)
    destination = RECEIPTS if timed else directory / 'gates.jsonl'
    if timed:
        from gfx1201_10.audit import prefix
        from gfx1201_10.release import RELEASE, check, packets

        checked(PROTOCOL)
        admissions = check(items)
        previous = prefix(items, admissions)
        pending = [(row['run'], row['id']) for row in previous] + [(run, key) for key in keys]
        require(pending == order(items)[:len(pending)], 'not the registered prefix')
    records = []
    with destination.open('a') as stream:
        for key in keys:
            if steering() != expected or time.monotonic() - started > 180:
                break
            result = dict(run=run, chunk=label, **run_case(directory, items[key], timed, DATA))
            if timed and result['status'] == 'ok':
                if packets(items[key], result) != packets(items[key], admissions[key]):
                    result.update(status='invalid', reason='different packet or output from untimed gate')
            stream.write(line(result))
            stream.flush()
            records.append(result)
            if result['status'] != 'ok':
                break
    require(records, 'empty chunk; check steering')
    final = checked_snapshot(label + '-end') if timed else device_check(label + '-end', DATA)
    elapsed = round(time.monotonic() - started, 3)
    meta = dict(chunk=label, run=run, first=records[0]['id'], last=records[-1]['id'], initial=initial, final=final,
                at=now(), steering=expected, lock_s=elapsed, commit=git('rev-parse', 'HEAD'),
                statuses=Counter(row['status'] for row in records), receipts_sha256=sha(json_lines(records)))
    if timed:
        meta['passed_postcheck'] = True
        meta['protocol'] = sha(PROTOCOL.read_bytes())
        meta['release'] = sha(RELEASE.read_bytes())
        with CHUNKS.open('a') as output:
            output.write(line(meta))
    else:
        (directory / 'meta.json').write_bytes(encode(meta))
    summary = f"{run} {meta['first']}..{meta['last']} {meta['statuses']['ok']}/{len(records)} gated in {elapsed}s"
    ledger(run, summary, **meta)
    print(summary, flush=True)
    require(meta['statuses'] == {'ok': len(records)} and elapsed < 300, 'review chunk')


def run(args):
    items = forecast()
    planned = order(items)
    expected = steering()
    if args.action == 'run':
        from gfx1201_10.audit import prefix
        from gfx1201_10.release import check

        admissions = check(items, live=False)
        prefix(items, admissions)
    while True:
        if args.action == 'pilot':
            phase, keys = 'pilot', args.ids
            require(0 < len(keys) <= args.batch, 'pilot size')
        else:
            completed = len(read_lines(RECEIPTS)) if RECEIPTS.exists() else 0
            batch = planned[completed:min(args.until, completed + args.batch)]
            if not batch:
                prefix(items, admissions)
                return
            phase = batch[0][0]
            keys = [key for current, key in batch if current == phase]
        require(steering() == expected, 'steering changed; review before continuing')
        subprocess.run([LOCK, '-w', '120', sys.executable, '-B', '-m', 'gfx1201_10.worker',
                        '_locked', phase, expected, *keys], check=True)
        if phase == 'pilot':
            return
        time.sleep(3)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['pilot', 'seal', 'run', '_locked'])
    parser.add_argument('ids', nargs='*')
    parser.add_argument('--until', type=int, default=356)
    parser.add_argument('--batch', type=int, default=12, choices=range(1, 25))
    args = parser.parse_args()
    if args.action == 'seal':
        seal()
    elif args.action == '_locked':
        locked(args.ids[0], args.ids[2:], args.ids[1])
    else:
        run(args)
