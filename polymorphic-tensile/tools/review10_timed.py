#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_timed.py REVISION [--prefix] (gfx1201, CPU only)."""

from argparse import ArgumentParser
from collections import Counter
from datetime import datetime
import json
from math import isfinite

from review9_clock import git
from review10_pilots import PIN, ROOT, SEAL, blob, decode, panel, require, sha


BASE = 'graph/gfx1201-10/'
PUBLISHED = datetime.fromisoformat('2026-12-17T16:36:45-08:00').timestamp()


def schedule(width):
    for direction in (1, -1):
        for start in range(width):
            order = [(start + index * direction) % width for index in range(width)]
            block = start if direction == 1 else start + width
            for slot, arm in enumerate(order + order[::-1]):
                yield block, slot, arm


def snapshot(state):
    require(state['smi_rc'] == 0 and state['smi_use'] in (0, None) and state['workload_matches'] == 0 and
            len(bytes.fromhex(state['snapshot'])) == 32, 'snapshot')
    if state['dxg_holders']:
        require(state['all_exited'] is True and not state['recheck']['dxg_holders'], 'device holders')
        snapshot(state['recheck'])


def transcript(row, item, pilot):
    key = row['id']
    require(all(row[field] == pilot[field] for field in ('uid', 'index', 'identity', 'normalized', 'images', 'gates',
                                                        'runtime', 'driver', 'clock_khz', 'gpu', 'arch', 'wgp')), key)
    lines = decode(ROOT / row['run'] / key, row, *item)
    price = item[1]
    require(price['calls'] == 1, key)
    for (block, slot, arm), duration, enqueue in zip(schedule(len(price['arms']) + 1), row['event_us'],
                                                      row['enqueue_us'], strict=True):
        require(0 < duration and 0 <= enqueue and isfinite(duration + enqueue) and
                next(lines) == f'SLOT {block} {slot} {arm} 1 {duration:.9f} {enqueue:.9f}', key)
    require(list(lines) == ['END'], key)


def audit(revision, prefix=False):
    items = panel()
    sealed = {}
    for name in ('protocol.json', 'release.json', 'jobs.jsonl', 'admissions.jsonl'):
        raw = blob(SEAL, BASE + name)
        require(raw == blob(revision, BASE + name), name)
        sealed[name] = raw
    jobs = list(map(json.loads, sealed['jobs.jsonl'].splitlines()))
    pilots = {row['id']: row for row in map(json.loads, sealed['admissions.jsonl'].splitlines())}
    raw = blob(revision, BASE + 'receipts.jsonl').splitlines(keepends=True)
    rows = list(map(json.loads, raw))
    require(0 < len(rows) <= len(jobs) == 356 and (prefix or len(rows) == len(jobs)), 'incomplete run')
    chunks = list(map(json.loads, blob(revision, BASE + 'chunks.jsonl').splitlines()))
    ledger = [entry for entry in map(json.loads, blob(revision, 'orchestration/ledger/ledger.jsonl').splitlines())
              if entry.get('session') == 'codex-gfx1201-10' and entry['kind'] in ('gfx1201_10_primary', 'gfx1201_10_replica')]
    require(len({chunk['chunk'] for chunk in chunks}) == len(chunks), 'duplicate chunk')
    for commit in {chunk['commit'] for chunk in chunks}:
        git('merge-base', '--is-ancestor', SEAL, commit)
        git('merge-base', '--is-ancestor', commit, revision)
    previous = PUBLISHED
    offset = 0
    gaps = {}
    for chunk, entry in zip(chunks, ledger, strict=True):
        name = chunk['chunk']
        require(entry['forecast_commit'].startswith(PIN) and entry['kind'] == 'gfx1201_10_' + chunk['run']
                and all(entry[key] == value for key, value in chunk.items()) and chunk['passed_postcheck'] is True
                and chunk['protocol'] == sha(sealed['protocol.json']) and chunk['release'] == sha(sealed['release.json'])
                and 0 < chunk['lock_s'] < 300, name)
        snapshot(chunk['initial'])
        snapshot(chunk['final'])
        size = chunk['statuses']['ok']
        stop = offset + size
        require(0 < size <= 24 and chunk['statuses'] == {'ok': size} and chunk['first'] == rows[offset]['id']
                and chunk['last'] == rows[stop-1]['id'] and sha(b''.join(raw[offset:stop])) == chunk['receipts_sha256'], name)
        for job, row in zip(jobs[offset:stop], rows[offset:stop], strict=True):
            key = row['id']
            require(name == row['chunk'] and chunk['run'] == row['run'] and
                    all(job[field] == row[field] for field in ('id', 'run', 'uid', 'index', 'identity')), key)
            require(row['t0'] > previous and row['dt'] > 0, key)
            previous = row['t0'] + row['dt'] - 1e-5
            transcript(row, items[key], pilots[key])
        started = int(name.split('-')[-1]) / 1e9
        require(PUBLISHED < started <= rows[offset]['t0'] and previous < datetime.fromisoformat(chunk['at']).timestamp() + 1
                and 0 < previous - started < 300, name)
        gap = previous - rows[offset]['t0'] - chunk['lock_s']
        if gap > .001:
            gaps[name] = round(gap, 3)
        offset = stop
    require(offset == len(rows), 'unsealed tail')
    print('wall span exceeds monotonic lock', len(gaps), 'chunks; maximum excess seconds', max(gaps.values(), default=0))
    print('t0', datetime.fromtimestamp(rows[0]['t0']).astimezone().isoformat(), 'chunks', len(chunks),
          Counter(row['run'] for row in rows), 'slots', sum(len(row['event_us']) for row in rows),
          'final holders', Counter(chunk['final']['dxg_holders'] for chunk in chunks))
    return rows


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--prefix', action='store_true', help='audit published prefix without claiming completeness')
    audit(**vars(parser.parse_args()))
