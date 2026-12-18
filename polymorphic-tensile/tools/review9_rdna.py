#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_rdna.py daafdb1f540 [LIBRARY] (CPU only)."""

from collections import Counter
from math import isclose, log, prod
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory

from review9_clock import blob
from review9_panel import ROOT, digest, encoded, read, require, resolve, unbundle


def screened(commit, aliases, rows):
    archive = blob(commit, 'graph/gfx1201-9/archive.json')
    screen = json.loads(blob(commit, 'graph/gfx1201-9/screen.json'))
    require(digest(archive) == screen['archive'], 'archive hash')
    prior = set()
    for source in json.loads(archive).values():
        prior.update(source['indices'])
    close(aliases, prior)
    kept = {row['id']: row['uid'] for row in rows if row['uid'] not in prior}
    require(sorted(kept) == sorted(screen['cleared']), 'archive exclusion mismatch')
    predictions = blob(commit, 'graph/gfx1201-9/predictions.jsonl')
    forecast = list(map(json.loads, predictions.splitlines()))
    require(len(forecast) == len(kept) and {row['id']: row['uid'] for row in forecast} == kept, 'forecast frame')
    count = 0
    for row in forecast:
        for pair, values in row['contrasts'].items():
            after, before = (row['ends'][key]['cycles'] for key in pair.split('/'))
            require(values['log_ratio']['zero'] == 0, pair)
            for method, base in before.items():
                require(isclose(values['delta_cycles'][method], after[method] - base, abs_tol=1e-10)
                        and isclose(values['log_ratio'][method], log(after[method] / base), abs_tol=1e-12), pair)
            count += 1
    print('retained', len(forecast), digest(predictions), 'contrasts', count)


def close(aliases, blocked):
    count = 0
    while count != len(blocked):
        count = len(blocked)
        for group in aliases:
            if not group.isdisjoint(blocked):
                blocked.update(group)


def inspect(commit, directory, phase=9, wgm=False, windows=None):
    directory = Path(directory)
    prefix = 'single/' if windows is not None else 'wgm/' if wgm else ''
    registered = blob(commit, f'graph/gfx1201-{phase}/{prefix}panel.jsonl')
    rows = list(map(json.loads, registered.splitlines()))
    for field in ('id', 'uid', 'solution_index', 'body', 'code', 'symbol'):
        require(len({row[field] for row in rows}) == len(rows), field)
    axis = (ROOT / 'orchestration/libsample/gfx1201/predictions.jsonl').read_bytes()
    previous = {row['solution_index']: row['uid'] for row in map(json.loads, axis.splitlines())}
    if phase == 10:
        prior = blob('117f0c31d76', 'graph/gfx1201-9/panel.jsonl')
        previous.update({row['solution_index']: row['uid'] for row in map(json.loads, prior.splitlines())})
        require(len(previous) == 1564, 'axis and previous draw')
    if wgm:
        original = blob('d19955a9e48', 'graph/gfx1201-10/panel.jsonl')
        previous.update({row['solution_index']: row['uid'] for row in map(json.loads, original.splitlines())})
        require(len(previous) == 1828, 'axis and both previous draws')
    if windows is not None:
        earlier = blob('5549aed7a84', 'graph/gfx1201-10/wgm/panel.jsonl')
        previous.update({row['solution_index']: row['uid'] for row in map(json.loads, earlier.splitlines())})
        require(len(previous) == 2092, 'axis and prior three draws')
    blocked = set(previous) | set(previous.values())
    for phase in (5, 6, 7):
        for keys in json.loads((ROOT / f'graph/steer{phase}/exposure-ledger.json').read_bytes())['keys'].values():
            blocked.update(encoded(int(uid)) for uid in keys['uid'] if int(uid))
            blocked.update(keys['body'] + keys['symbol'])
            blocked.update(int(key.split('|')[1]) for key in keys['index'] if key.startswith('gfx1201|'))
    for path in (ROOT / 'graph').glob('*/CANDIDATES-*.json'):
        for row in json.loads(path.read_bytes()):
            blocked.update(row.get(key) for key in ('uid', 'symbol', 'body'))
            if row.get('arch') == 'gfx1201':
                blocked.add(row['index'])
    for path in (ROOT / 'orchestration/ledger').glob('libsample_*.jsonl'):
        for row in map(json.loads, path.read_bytes().splitlines()):
            for key in ('uid', 'found_uid', 'picked_uid'):
                value = row.get(key)
                if value:
                    blocked.add(encoded(value) if isinstance(value, int) else value)
    aliases, prior_codes = [], set()
    pending = {row['solution_index']: row for row in rows}
    for table in read(directory / 'TensileLiteLibrary_lazy_gfx1201_Mapping.dat.zlib').values():
        raw = read(directory / (table + '.dat.zlib'))
        if all(item['internalArgsSupport']['version'] == 0 for item in raw['solutions']):
            continue
        with TemporaryDirectory() as work:
            bodies = unbundle(directory / (table + '.co'), 1201, Path(work))
        matcher = raw['library']['rows'][0]
        picks = {}
        if matcher['predicate']['type'] == 'GridBasedMatching':
            picks = {tuple(item['key']): item['index'] for item in matcher['library']['table']}
        for item in raw['solutions']:
            index, uid, name = item['index'], encoded(item['solutionUid']), item['kernelName']
            code = bodies[name]
            signature = (uid, digest(name.encode()), digest(code), digest(code.rstrip(b'\0')))
            aliases.append({index, *signature})
            if index in previous:
                require(previous.pop(index) == uid, index)
                prior_codes.add(signature[-1])
            if index not in pending:
                continue
            row = pending.pop(index)
            if windows is not None:
                record = windows[row['id']]
                start, begin, end = (record[key] for key in ('decode', 'positive', 'join'))
                require(0 <= start < begin < end <= len(code) and record['uid'] == uid and
                        digest(code[start:end]) == record['window'] and
                        digest(code[begin:end]) == record['positive_bytes'], index)
            require(signature == tuple(row[key] for key in ('uid', 'symbol', 'body', 'code')), index)
            size = item['sizeMapping']
            require(row['size_sha256'] == digest((json.dumps(size, indent=2, sort_keys=True) + '\n').encode()), uid)
            require(picks[row['M'], row['N'], 1, row['K']] == index and size['globalSplitU'] == 1, uid)
            low = 1 + 32768 * size['globalSplitUCoalesced'] + 16384 * size['globalSplitUWorkGroupMappingRoundRobin']
            upper = size['staggerU'] + 256 * size['staggerStrideShift'] + 8192 * size['staggerUMapping']
            require(row['words'] == [low + 65536 * upper, low] and row['threads'] == prod(size['workGroup']), uid)
            require(resolve(row, size)['starts'] == row['starts'], uid)
    require(not previous and not pending, 'missing registrations')
    close(aliases, blocked)
    hits = [row['id'] for row in rows if row['uid'] in blocked]
    print(digest(registered), len(rows), 'prior text groups', len(prior_codes), 'overlap', hits)
    print(Counter(row['cohort'] for row in rows), Counter(row['layout'] for row in rows))
    require(not hits, 'exposure')
    return aliases, rows


def main(commit, directory=Path.home() / 'pt-build/gfx1201/release/Tensile/library/gfx1201'):
    aliases, rows = inspect(commit, directory)
    if commit != 'daafdb1f540':
        screened(commit, aliases, rows)


if __name__ == '__main__':
    main(*sys.argv[1:])
