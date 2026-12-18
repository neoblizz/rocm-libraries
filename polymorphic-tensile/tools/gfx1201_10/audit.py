#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.audit. Verify the entire timed prefix."""

from datetime import datetime
import re

from gfx1201_9.panel import LEDGERS, json_lines, read_lines
from gfx1201_9.score import replay
from gfx1201_10.panel import SESSION
from gfx1201_10.worker import CHUNKS, FROZEN, PROTOCOL, RECEIPTS, forecast, order
from graph_origami.evidence import git, parse, require, sha, unique, verified


def logs(runs):
    kinds = {'gfx1201_10_' + run for run in runs}
    entries = []
    with (LEDGERS / 'ledger.jsonl').open('rb') as stream:
        for raw in stream:
            if SESSION.encode() in raw:
                entry = parse(raw)
                if entry.get('session') == SESSION and entry['kind'] in kinds:
                    require(entry['forecast_commit'] == FROZEN and entry['kind'] == 'gfx1201_10_' + entry['run'],
                            'unexpected ledger attribution')
                    entries.append((entry['chunk'], entry))
    return unique(entries)


def snapshot(state, allow_holders=False):
    require(state['workload_matches'] == 0 and state['smi_rc'] == 0 and state['smi_use'] in (0, None)
            and re.fullmatch('[0-9a-f]{64}', state['snapshot']) and state['dxg_holders'] >= 0,
            'bad device metadata')
    if not allow_holders and state['dxg_holders']:
        require(state.get('all_exited') is True and state.get('recheck', {}).get('dxg_holders') == 0,
                'unresolved device holder')
        snapshot(state['recheck'])


def chunk(meta, records, logged, *, pilot=False):
    require(meta['chunk'] in logged and all(logged[meta['chunk']][key] == value for key, value in meta.items()),
            'missing or inconsistent ledger')
    require(0 < meta['lock_s'] < 300 and re.fullmatch('[0-9a-f]{64}|absent', meta['steering']), 'lock or steering')
    snapshot(meta['initial']['before_gap'], allow_holders=True)
    snapshot(meta['initial'])
    snapshot(meta['final'], allow_holders=pilot)
    require(0 < len(records) <= 24 and meta['first'] == records[0]['id'] and meta['last'] == records[-1]['id']
            and meta['statuses'] == {'ok': len(records)} and sha(json_lines(records)) == meta['receipts_sha256']
            and all(row['chunk'] == meta['chunk'] and row['run'] == meta['run'] and row['status'] == 'ok'
                    and row['rc'] == 0 for row in records), 'incomplete or rejected chunk')
    if not pilot:
        require(meta['passed_postcheck'] is True, 'failed postcheck')


def cover(attempts, chunks, logged):
    require([entry['chunk'] for entry in chunks] == list(logged), 'missing or unlogged chunk')
    offset = 0
    for meta in chunks:
        size = sum(meta['statuses'].values())
        chunk(meta, attempts[offset:offset + size], logged)
        offset += size
    require(offset == len(attempts), 'unsealed timed receipts')


def prefix(items, admissions):
    from gfx1201_10.release import RELEASE, packets

    seal = git('log', '-1', '--format=%H', '--', str(RELEASE))
    release_hash = sha(verified(RELEASE, seal))
    protocol_hash = sha(verified(PROTOCOL, seal))
    attempts = read_lines(RECEIPTS) if RECEIPTS.exists() else []
    chunks = read_lines(CHUNKS) if CHUNKS.exists() else []
    require([(row['run'], row['id']) for row in attempts] == order(items)[:len(attempts)], 'non-prefix')
    cover(attempts, chunks, logs(('primary', 'replica')))
    for revision in {meta['commit'] for meta in chunks}:
        git('merge-base', '--is-ancestor', seal, revision)
        git('merge-base', '--is-ancestor', revision, 'HEAD')
    previous = int(git('show', '-s', '--format=%ct', seal))
    offset = 0
    for meta in chunks:
        require(meta['release'] == release_hash and meta['protocol'] == protocol_hash, 'changed timing protocol')
        end = datetime.fromisoformat(meta['at']).timestamp() + 1
        for row in attempts[offset:offset + meta['statuses']['ok']]:
            require(previous < row['t0'] and 0 < row['dt'] and row['t0'] + row['dt'] < end, 'receipt chronology')
            previous = row['t0'] + row['dt'] - 1e-5
            key = row['id']
            replay(row, *items[key])
            require(packets(items[key], row) == packets(items[key], admissions[key]), 'gate drift')
            offset += 1
    return attempts


if __name__ == '__main__':
    from gfx1201_10.release import check

    items = forecast()
    print(len(prefix(items, check(items, live=False))), 'sealed timed receipts')
