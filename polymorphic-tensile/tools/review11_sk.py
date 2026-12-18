#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_sk.py [SK_REV] [--prices | --offer]. Offline GA4 supply and exposure audit."""

from collections import Counter, defaultdict
import gzip
import json
from math import isfinite, log
from pathlib import Path
from struct import pack
import sys

from detaxis.packet import uid_number
from review9_clock import blob, require, sha


FIELDS = ('uid', 'symbol', 'body', 'code', 'problem')


def coverage(row):
    recipe = row['recipe']
    size = recipe['size']
    height, width, _ = size['macroTile']
    rows, cols, _, depth = row['shape']
    require(not size['hasTemporalHint'] and recipe['transA'] + recipe['transB'] == row['layout'], 'hint encoding')
    if not (size['nonTemporalA'] or size['nonTemporalB']):
        return 'zero-hint'
    narrow = ((rows <= 2 * height and recipe['transB'] == 'N' and cols // rows > 5) or
              (cols <= 2 * width and recipe['transA'] == 'T' and rows // cols > 5))
    return 'hint-exception' if narrow and depth % 16 == size['depthU'] % 16 == 0 else 'refused'


def check(row):
    size = row['recipe']['size']
    rows, cols, batch, depth = row['shape']
    height, width, plane = size['macroTile']
    tiles = -(-rows // height) * -(-cols // width)
    iters = -(-depth // size['depthU'])
    parallel = tiles <= 76 and iters >= 64
    limit = min(304 // tiles, iters // 8)
    parts = limit if parallel else max(value for value in (1, 2, 3, 4, 6, 8, 12, 16) if value <= limit)
    require(batch == plane == 1 and parts == row['parts'] > 1 and tiles == row['tiles'] and iters == row['iters'] and
            row['kind'] == ('parallel' if parallel else 'tree') and size['globalAccumulation'] == 4 and
            row['problem'] == f'gfx942|{rows}|{cols}|{depth}|1', 'shape or split')
    for arm, split in [('S', parts), ('T', 1)]:
        item = row['arms'][arm]
        main, *post = item['launches']
        groups = tiles * split
        workspace = groups * height * width * 8 if split > 1 else 0
        require(item['pick'] == row['index'] and item['uid'] == row['uid'] and item['flags'] == '111111' and
                main['groups'] == item['grid'] == groups and main['width'] == row['threads'] and
                main['symbol'] == row['symbol'] and item['workspace'] == workspace <= item['budget'] and
                item['budget'] == (256 << 20 if arm == 'S' else 0) and len(post) == int(parallel and split > 1), arm)
        words = main['raw']
        require(len(words) == 46 and words[:2] == [1, 0] and words[3:8] == [groups, rows, cols, batch, depth] and
                words[18] == iters and words[20] & (1 << 29) and words[21:24] == [iters // split, groups,
                split if post else tiles] and words[28:34] == [4 if workspace else 0, 0] + [4 if post else 3, 0] * 2,
                'SK3 geometry or pointer slots')
        for call in item['launches']:
            require(sha(pack(f"<{len(call['raw'])}I", *call['raw'])) == call['sha'], 'packet digest')
        if post:
            require(post[0]['symbol'] == row['helper'] and len(post[0]['raw']) == 26 and
                    post[0]['raw'][16:20] == [rows, cols, 1, parts], 'reduction helper')
    before, after = (row['arms'][arm]['launches'][0]['raw'] for arm in ('S', 'T'))
    changed = {index for index, pair in enumerate(zip(before, after, strict=True)) if pair[0] != pair[1]}
    require(changed <= {3, 16, 21, 22, 23, 28, 30, 32}, 'unrelated main edit')


def prices(pin, rows, chosen, bound):
    path = 'graph/sk11/freeze.json'
    raw = blob(pin, path)
    freeze = json.loads(raw)
    registry = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))['polymorphic-tensile/' + path]
    require(sha(raw) == registry['sha256'] and freeze['product'].startswith('aae621c0749'), 'freeze')
    for name, digest in freeze['staged'].items():
        require(sha(blob(pin, name)) == digest, name)
    for name in ('prices', 'gate', 'jobs'):
        require(sha(blob(pin, f'graph/sk11/{name}.json')) == freeze[name + '_sha256'], name)
    report = json.loads(blob(pin, 'graph/sk11/prices.json'))
    data = (Path.home() / 'pt-data/codex-sk11/all-prices.json').read_bytes()
    bills = json.loads(data)
    require(sha(data) == report['all_sha256'] and bound == report['bound_sha256'] and
            bills.keys() == {row['id'] for row in rows} and
            freeze['predictions'] == {row['id']: bills[row['id']] for row in chosen}, 'population')
    for row in rows:
        bill = bills[row['id']]
        refused = coverage(row) == 'refused'
        require(bill['body'] == row['body'] and bill['uid'] == row['uid'] and bill['kind'] == row['kind'] and
                bill['hints'] == [row['recipe']['size']['nonTemporal' + arg] for arg in 'AB'] and
                bill['zero'] == dict(delta_pct=0, delta_cycles=0, log_ratio=0) and
                (bill['F0'] is None) == refused, 'identity or support')
        for arm in ('S', 'T'):
            item, cost = row['arms'][arm], bill['endpoints'][arm]
            require(all(item[field] == cost[field] for field in ('grid', 'budget', 'workspace', 'reduction')) and
                    cost['calls'] == len(item['launches']) and cost['parts'] * row['tiles'] == item['grid'] and
                    cost['packets'] == [call['sha'] for call in item['launches']], 'unbound price')
            if refused:
                require(cost['sentinel'] == 'DBL_MAX' and cost['cycles'] is cost['stock_cycles'] is None, 'sentinel')
                continue
            reads = cost['grid'] - (row['tiles'] if cost['calls'] == 1 else 0)
            height, width = row['shape'][:2] if cost['calls'] == 2 else row['tile'][:2]
            require(cost['partial_writes'] == reads and cost['partial_bytes'] == reads * height * width * 16 /
                    (row['tiles'] if cost['calls'] == 2 else 1) and isfinite(cost['cycles']) and cost['cycles'] > 0,
                    'partial traffic or cost')
        if not refused:
            before, after = (bill['endpoints'][arm]['cycles'] for arm in ('S', 'T'))
            require(bill['F0'] == dict(delta_cycles=after - before, delta_ns_at_model_clock=(after - before) / 2.1,
                                       delta_pct=100 * (after / before - 1), log_ratio=log(after / before)), 'delta')
    print('frozen', sha(raw), 'finite', sum(bill['F0'] is not None for bill in bills.values()))


def compact(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def keys(row):
    return {str(uid_number(row['uid'])), row['symbol'], row['body'], row['problem'], row.get('code', row['body'])}


def offer(pin, rows, chosen, report):
    raw = blob(pin, 'graph/sk11/l15-supply.json')
    supply = json.loads(raw)
    base = 'graph/eval11/'
    history = blob('f94efca888f', base + 'history.json')
    require(sha(history) == supply['evidence']['history'], 'registry')
    blocked = {value for key, values in json.loads(history)['keys'].items() if key != 'macro' for value in values}
    for name in 'a gf w l3 l4 l5 l6 l7 l8 l9 l11 l12 l13 l14'.split():
        data = blob('f94efca888f', base + name + '-plan.json')
        require(sha(data) == supply['evidence']['plans'][name.upper()]['plan'], name)
        plan = json.loads(data)
        for row in plan['rows']:
            blocked.update(keys(row))
    for name, source in plan['history']['proof_sources'].items():
        proof = blob(source['revision'], source['path'].removeprefix('polymorphic-tensile/'))
        require(sha(proof) == plan['history']['proof_ledgers'][name], 'proof')
        book = json.loads(proof)
        for values in book['keys'].values():
            blocked.update(values)
        blocked.update(book.get('trimmed', {}).get('keys', []))
    zero = [row for row in rows if coverage(row) == 'zero-hint']
    print('prior problem hits: exposed', sum(row['problem'] in blocked for row in chosen),
          'zero-hint', sum(row['problem'] in blocked for row in zero))
    for row in chosen:
        blocked.update(keys(row))
    snapshot = gzip.decompress((Path.home() / 'pt-data/codex-sk11/host.json.gz').read_bytes())
    require(sha(snapshot) == report['host_sha256'], 'Double directory')
    links = defaultdict(set)
    for release in json.loads(snapshot)['releases'].values():
        for item in release['directory'].values():
            identity = {str(item['solutionUid']), item['symbol'], item['abi']['body'], item['abi']['code']}
            for value in identity:
                links[value].update(identity)
    from review11_panel import close
    close(blocked, links)
    candidates = {row['id']: row for row in zero if blocked.isdisjoint(keys(row))}
    require(candidates.keys() == {row['id'] for row in supply['rows']} and
            len(candidates) == len(supply['rows']), 'eligibility mismatch')
    for offered in supply['rows']:
        row = candidates[offered['id']]
        require(sha(compact(row)) == offered['row_sha256'] and all(row[key] == value for key, value in offered.items()
                if key not in ('command_sha256', 'row_sha256')), 'projection')
        height, width, _, depth = row['shape']
        fields = [row['id'], height, width, depth, row['layout'], 'f64', 'f64', 2]
        for arm in ('S', 'T'):
            endpoint = row['arms'][arm]
            fields.extend([arm, 1, 0, 0, 3, row['index'], uid_number(row['uid']), endpoint['workspace']])
            for call in endpoint['launches']:
                fields.extend([call[key] for key in ('groups', 'width', 'symbol', 'sha')])
            if len(endpoint['launches']) == 1:
                fields.append(0)
        require(sha(' '.join(map(str, [*fields, 'ST'])).encode()) == offered['command_sha256'], 'ST dispatch')
    used, draw = set(), []
    for name in sorted(candidates, key=lambda name: (sha(compact([9421115, name])), name)):
        values = keys(candidates[name])
        if used.isdisjoint(values):
            draw.append(name)
            used.update(values)
        if len(draw) == 256:
            break
    require(len(draw) == 256, 'short draw')
    closed = set()
    for name in draw:
        group = keys(candidates[name])
        close(group, links)
        require(closed.isdisjoint(group), 'transitive draw alias ' + name)
        closed.update(group)
    print('offer', len(candidates), sha(raw), 'draw', sha(compact(draw)), Counter(candidates[key]['kind'] for key in draw))


def audit(pin='f254b91fa7c', mode=None):
    raw = (Path.home() / 'pt-data/codex-sk11/bound.json').read_bytes()
    binding, exposed, jobs = (blob(pin, f'graph/sk11/{key}.json') for key in ('binding', 'exposed', 'jobs'))
    report, sample, dispatch = map(json.loads, (binding, exposed, jobs))
    require(sha(raw) == report['bound_sha256'] and sha(binding) == dispatch['build']['binding'] and
            sha(exposed) == report['exposed_sha256'] == dispatch['plan_sha256'], 'source drift')
    rows = json.loads(raw)
    require(len(rows) == 3093 and report['distinct']['all'] ==
            {field: len({row[field] for row in rows}) for field in FIELDS}, 'supply')
    used, chosen, cells = set(), [], Counter()
    for row in sorted(rows, key=lambda item: sha(f'["sk11-exposed-v1","{item["id"]}"]\n'.encode())):
        check(row)
        cell = row['layout'], row['kind']
        keys = {row[field] for field in FIELDS}
        if cells[cell] == 8 or not used.isdisjoint(keys):
            continue
        job = dispatch['jobs'][row['id']]
        require(job['forced_gpu'] == cells[cell] and all(job[key] == row[key] for key in FIELDS), 'assignment')
        fields = job['command'].split()
        height, width, _, depth = row['shape']
        expected = [row['id'], height, width, depth, row['layout'], 'f64', 'f64', 3]
        for arm in ('S', 'T', 'A'):
            endpoint = row['arms']['S' if arm == 'A' else arm]
            expected.extend([arm, 1, 0, 0, 3, row['index'], uid_number(row['uid']), endpoint['workspace']])
            for call in endpoint['launches']:
                expected.extend([call[key] for key in ('groups', 'width', 'symbol', 'sha')])
            if len(endpoint['launches']) == 1:
                expected.append(0)
        require(fields[:-2] == list(map(str, expected)) and set(fields[-2:]) == {'SA', 'ST'}, 'command')
        used.update(keys)
        cells[cell] += 1
        chosen.append(row)
    require(chosen == sample['rows'] and len(chosen) == len(dispatch['jobs']) == 64 and len(cells) == 8, 'draw')
    print('GA4', len(rows), report['distinct']['all'], 'exposed', len(chosen), sha(exposed))
    print('hint rule', Counter(map(coverage, rows)), Counter((row['kind'], coverage(row)) for row in chosen))
    remaining = [row for row in rows if coverage(row) == 'zero-hint' and
                 used.isdisjoint(row[field] for field in FIELDS)]
    print('after exposed only', len(remaining), {field: len({row[field] for row in remaining}) for field in FIELDS})
    if mode == '--offer':
        offer(pin, rows, chosen, report)
    elif mode:
        require(mode == '--prices', 'unknown audit mode')
        prices(pin, rows, chosen, sha(raw))


if __name__ == '__main__':
    audit(*sys.argv[1:])
