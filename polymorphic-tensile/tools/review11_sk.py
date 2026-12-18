#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_sk.py [SK_REV [--prices | --offer [EVAL_REV]] | --gate EVAL_REV [SK_REV]]."""

from collections import Counter, defaultdict
import gzip
import json
from math import isfinite, log
from pathlib import Path
from struct import pack
import sys

import msgpack

from detaxis.packet import uid_number
from review9_clock import blob, git, require, sha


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


def catalog(manifests, evidence):
    data = Path.home() / 'pt-data'
    mapping = json.loads((data / 'codex-eval11/gfx942-extents.json').read_bytes())
    entries = []
    for group, releases in manifests.items():
        for name, release in releases.items():
            if group == 'base':
                path = 'codex-eval10/l-index' if name == 'EqBias' else 'codex-perfwave9/index'
            else:
                owner = {'x1': 'cover11', 'x2': 'cover11', 'x3': 'xcov11', 'x4': 'tcov11'}[group[:2]]
                path = f'codex-{owner}/index'
            for table, descriptor in release['tables'].items():
                raw = (data / path / name / (table + '.mpk')).read_bytes()
                header, records, _ = msgpack.unpackb(raw, strict_map_key=False)
                require(header.items() <= descriptor.items() and len(records) == descriptor['kernels'] and
                        ('index' not in descriptor or sha(raw) == descriptor['index']), table)
                for record in records.values():
                    recipe = record['recipe']
                    body = record['abi']['body']
                    if 'code' in record['abi']:
                        code = record['abi']['code']
                        require(mapping.setdefault(body, code) == code, 'conflicting extent')
                    entries.append((str(uid_number(recipe['uid'])), recipe['symbol_sha256'], body))
    require(sha(compact(mapping)) == evidence['mapping_sha256'] == evidence['including_legacy_sha256'], 'extent map')
    require({entry[2] for entry in entries} == mapping.keys() and
            len(entries) == evidence['prior_entries'] + evidence['legacy_entries'], 'prior catalog')
    return [(uid, symbol, body, mapping[body]) for uid, symbol, body in entries]


def offer(pin, rows, chosen, report, full=False):
    raw = blob(pin, 'graph/sk11/l15-supply.json')
    supply = json.loads(raw)
    base = 'graph/eval11/'
    history = blob('f94efca888f', base + 'history.json')
    require(sha(history) == supply['evidence']['history'], 'registry')
    prior = json.loads(history)['keys']
    ledger = {key: set(prior.get(key, [])) for key in FIELDS}
    manifests = {}

    def expose(row):
        ledger['uid'].add(str(uid_number(row['uid'])))
        for field in FIELDS[1:]:
            if field in row:
                ledger[field].add(row[field])

    for name in 'a gf w l3 l4 l5 l6 l7 l8 l9 l11 l12 l13 l14'.split():
        data = blob('f94efca888f', base + name + '-plan.json')
        require(sha(data) == supply['evidence']['plans'][name.upper()]['plan'], name)
        plan = json.loads(data)
        if name == 'a':
            manifests['base'] = plan['releases']
        for row in plan['rows']:
            expose(row)
    for name, source in plan['history']['proof_sources'].items():
        proof = blob(source['revision'], source['path'].removeprefix('polymorphic-tensile/'))
        require(sha(proof) == plan['history']['proof_ledgers'][name], 'proof')
        book = json.loads(proof)
        manifests[name] = book['releases']
        for field, values in book['keys'].items():
            ledger[field].update(values)
        ledger['code'].update(book.get('trimmed', {}).get('keys', []))
    blocked = set().union(*ledger.values())
    zero = [row for row in rows if coverage(row) == 'zero-hint']
    print('prior problem hits: exposed', sum(row['problem'] in blocked for row in chosen),
          'zero-hint', sum(row['problem'] in blocked for row in zero))
    for row in chosen:
        expose(row)
        blocked.update(keys(row))
    snapshot = gzip.decompress((Path.home() / 'pt-data/codex-sk11/host.json.gz').read_bytes())
    require(sha(snapshot) == report['host_sha256'], 'Double directory')
    entries = []
    for release in json.loads(snapshot)['releases'].values():
        for item in release['directory'].values():
            entries.append((str(item['solutionUid']), item['symbol'], item['abi']['body'], item['abi']['code']))
    if full:
        entries.extend(catalog(manifests, supply['evidence']))
    links = defaultdict(set)
    for entry in entries:
        for value in entry:
            links[value].update(entry)
    from review11_panel import close
    close(blocked, links)
    if full:
        for entry in entries:
            if entry[0] in blocked:
                for field, value in zip(FIELDS[:4], entry, strict=True):
                    ledger[field].add(value)
        digest = sha(compact({field: sorted(values) for field, values in ledger.items()}))
        require(digest == supply['evidence']['closed_sha256'], 'alias closure')
        print('catalog', len(entries), 'closed', digest)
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
    return supply, draw


def registration(revision, supply, draw, rows):
    root = 'graph/eval11/'
    raw = {key: blob(revision, root + 'l15-' + key + '.json') for key in ('plan', 'jobs', 'screen', 'packets')}
    plan, jobs, screen, packets = (json.loads(raw[key]) for key in ('plan', 'jobs', 'screen', 'packets'))
    require(plan['cohort'] == 'L15' and plan['seed'] == 9421115 and plan['ids_sha256'] == sha(compact(draw)) and
            plan['primary'] == dict(GA4=['F0', 'zero'], draws=10000, seed=11015) and
            plan['secondary'] == ['tree', 'parallel'] and plan['forecasts'] == {'codex-sk11': 'all'}, 'contract')
    require(plan['offer_sha256'] == sha(compact(supply)) and plan['screen_sha256'] == sha(raw['screen']) and
            supply['evidence'] == screen['evidence'] and screen['components'] == len(draw) and
            screen['hits'] == dict.fromkeys(FIELDS, 0), 'screen')
    for name, prior in supply['evidence']['plans'].items():
        require(sha(blob(revision, root + name.lower() + '-plan.json')) == prior['plan'], 'prior ' + name)
    require(plan['price_revision'].startswith('359f4dadf66') and
            plan['freeze_sha256'] == sha(blob('359f4dadf66', 'graph/sk11/freeze.json')) and
            plan['all_sha256'] == json.loads(blob('359f4dadf66', 'graph/sk11/prices.json'))['all_sha256'] and
            jobs['build'] == json.loads(blob('359f4dadf66', 'graph/sk11/jobs.json'))['build'], 'K4 drift')
    require(jobs['plan_sha256'] == sha(raw['plan']) and
            jobs['packets_sha256'] == plan['packets_sha256'] == sha(raw['packets']) and
            jobs['jobs'].keys() == packets.keys() == set(draw), 'job manifest')
    source = {row['id']: row for row in supply['rows']}
    bound = {row['id']: row for row in rows}
    strata = defaultdict(list)
    for key, item in zip(draw, plan['rows'], strict=True):
        row, job = bound[key], jobs['jobs'][key]
        require(item == dict(source[key], noise_cell=row['kind']) and row['arms'] == packets[key] and
                sha(job['command'].encode()) == item['command_sha256'] and
                sha(compact(packets[key])) == job['packets_sha256'] and job['release'] == row['layout'] and
                all(job[field] == row[field] for field in (*FIELDS, 'kind')), key)
        strata[row['kind']].append((sha(('pw11-L15-replicate:' + row['uid']).encode()), key))
    repeats = sorted(key for cell in strata.values() for _, key in sorted(cell)[:(len(cell) + 9) // 10])
    require(len(repeats) == 26 and repeats == plan['replicate'] == jobs['replicate'], 'replica drift')
    print('registered', {key: sha(value) for key, value in raw.items()}, 'repeats', len(repeats))


def admission(pin, forecast=None):
    from review11_packets import blind

    prefix = 'graph/eval11/l15-'
    raw = {key: blob(pin, prefix + key + '.json') for key in ('plan', 'jobs', 'packets', 'screen', 'gate')}
    plan, jobs, gate = (json.loads(raw[key]) for key in ('plan', 'jobs', 'gate'))
    run = gate['run']
    git('merge-base', '--is-ancestor', 'f647b5253a4', run['commit'])
    git('merge-base', '--is-ancestor', run['commit'], pin)
    for key in ('plan', 'jobs', 'packets', 'screen'):
        path = prefix + key + '.json'
        require(raw[key] == blob('f647b5253a4', path) and sha(raw[key]) == gate['snapshot'][path], path)
    for path, digest in gate['snapshot'].items():
        require(sha(blob(run['commit'], path)) == digest, path)
    rows = {row['id']: dict(row, ga=4, release=row['layout']) for row in plan['rows']}
    require(len(rows) == 256 and run['codes'] == [0, 0] and {entry['gpu'] for entry in gate['rows'].values()} == {4, 5}
            and all(entry['gates']['S'][0] == entry['gates']['T'][0] for entry in gate['rows'].values()), 'admission')
    blind(pin, prefix, 'l15-blind2', rows, jobs, raw['jobs'])
    print('gate', sha(raw['gate']))
    if not forecast:
        return
    path = 'graph/sk11/held-l15.json'
    data = blob(forecast, path)
    document = json.loads(data)
    registry = json.loads(blob(forecast, 'orchestration/ledger/frozen.json'))
    require(sha(data) == registry['polymorphic-tensile/' + path]['sha256'] and
            document['gate_commit'] == git('rev-parse', pin).decode().strip() and
            all(document[key + '_sha256'] == sha(value) for key, value in raw.items()) and
            all(document[key] == plan[key] for key in ('primary', 'price_revision', 'freeze_sha256', 'caveat', 'all_sha256'))
            and document['ordered_ids_sha256'] == plan['ids_sha256'] and document['rows'].keys() == rows.keys() and
            document['methods'] == ['F0', 'zero'], 'projection envelope')
    bills = (Path.home() / 'pt-data/codex-sk11/all-prices.json').read_bytes()
    require(sha(bills) == plan['all_sha256'] == json.loads(blob('359f4dadf66', 'graph/sk11/prices.json'))['all_sha256'],
            'bill drift')
    saved = json.loads(bills)
    for case, row in rows.items():
        item, bill = document['rows'][case], saved[case]
        require(all(item[key] == row[key] for key in (*FIELDS, 'kind', 'code_object', 'command_sha256', 'row_sha256'))
                and item['packets_sha256'] == jobs['jobs'][case]['packets_sha256'] and
                item['natural'] == item['parts'] == row['parts'] > item['target_parts'] == 1 and item['ga'] == 4,
                'wrong launch ' + case)
        require(item['bill_sha256'] == sha(compact(bill)) and bill['hints'] == [0, 0] and
                item['cycles'] == {arm: [bill['endpoints'][arm]['cycles']] for arm in 'ST'} and
                item['F0'] == bill['F0'] and item['zero'] == bill['zero'] and item['caveat'] == plan['caveat'] and
                item['delta_pct'] == {'gsu_strict': {'edit': [bill['F0']['delta_pct'], 0]}}, 'price drift ' + case)
    edit = json.loads(blob(forecast, 'graph/edits/codex-sk11-l15.json'))
    require(edit['predicted_delta']['sha256'] == sha(data) and edit['measured_delta'] is None, 'edit')
    print('projection', len(rows), sha(data))


def audit(pin='f254b91fa7c', mode=None, evaluator=None):
    require(not evaluator or mode == '--offer', 'evaluator requires --offer')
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
        supply, draw = offer(pin, rows, chosen, report, full=bool(evaluator))
        if evaluator:
            prices('359f4dadf66', rows, chosen, sha(raw))
            registration(evaluator, supply, draw, rows)
    elif mode:
        require(mode == '--prices', 'unknown audit mode')
        prices(pin, rows, chosen, sha(raw))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--gate']:
        admission(*sys.argv[2:])
    else:
        audit(*sys.argv[1:])
