#!/usr/bin/env python3
"""Usage: tools/codex_review_axis8.py. Derive historical driver axes and check raw A/K gates on CPU."""

from collections import Counter
from struct import unpack_from

from codex_review_demand6 import validation
from codex_review_exposure8 import BASE, PRIMARY, blob, data, encode, git, parse, require, sha, unique
from codex_review_kprobe6 import decode
from graph_origami.fresh import numeric


def integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def predict(row, kernel):
    cell, recipe = row['cell'], kernel['recipe']
    size = recipe['size']
    require(row['arch'] == cell['arch'] == recipe['arch'] == PRIMARY and cell['batch'] == cell['GSU'] == 1
            and min(cell['M'], cell['N']) > 1 and cell['DU'] == size['depthU']
            and size['macroTile'] == [cell['MT0'], cell['MT1'], 1], 'not a dense GSU1 problem')
    require(row['uid'] == recipe['uid'] and row['symbol'] == recipe['symbol_sha256']
            and integer(row['index']) and row['index'] == recipe['index'] >= 0
            and row['launch'][4:7] == [row['index'], numeric(row['uid']), row['symbol']], 'wrong incumbent')
    count, shift, driver = (size[name] for name in ('staggerU', 'staggerStrideShift', 'staggerUMapping'))
    require(all(integer(number) for number in (count, shift, driver)) and 0 <= count <= 255
            and 0 <= shift < 32 and driver in (0, 1), 'unsupported mapping')
    high = count | shift << 8 | driver << 13
    require(row['launch'][8] >> 16 == high, 'stagger override')
    loops = cell['K'] // cell['DU']
    require(cell['K'] > 0 and (count << shift) < 2**32, 'unsupported loop range')
    while (count << shift) > loops:
        count >>= 1
    extent = cell['MN'[driver]]
    tile = size['macroTile'][driver]
    starts = {(group & max(0, count - 1)) << shift for group in range((extent + tile - 1) // tile)}
    require(len(starts) == row['starts'] and (loops > 1 or starts == {0}), 'different number of starts')
    protected = ('rows', 'cols') if len(starts) == 1 else ('cols' if driver == 0 else 'rows',)
    return 'MN'[driver], protected, high


def inputs():
    fact = data('edits/codex-usotail-determinism')
    sources = {}
    for label in ('A6', 'A7', 'K1', 'K3', 'K5', 'K6', 'K8'):
        source = fact['evidence'][label]
        git('merge-base', '--is-ancestor', source['commit'], BASE)
        raw = blob(source['commit'], source['path'])
        require(sha(raw) == source['sha256'] and raw == blob(BASE, source['path']), 'wrong source')
        sources[label] = parse(raw)
    return fact['facts'], sources


def differences(row, kernel, raw, stage, high, previous):
    if stage == 'A7':
        fields, signature = validation(row, kernel, raw)
        outputs = {axis: [fields[axis, arm] for arm in (0, 1)] for axis in ('rows', 'cols')}
    else:
        kind = {'K3': 'probe', 'K6': 'gate', 'K8': 'measure'}[stage]
        packet = decode(row, raw, kind, previous)
        outputs, signature = packet['outputs'], packet['identity']
    words = [unpack_from('<I', bytes.fromhex(line.split()[-1]), 4)[0] for line in raw.splitlines()
             if line.startswith(('BIND 0 ', 'BIND 1 '))]
    require(words == [row['launch'][8], row['launch'][8] & 0xffff] and words[0] >> 16 == high,
            'wrong OFF or USO1 packet')
    return [{axis: outputs[axis][arm][0] for axis in ('rows', 'cols')} for arm in (0, 1)], signature


def retrospective():
    facts, sources = inputs()
    summary, seen = {}, set()
    for name, plan, stages, expected in [('A6', 'A6', ['A7'], 111), ('K1', 'K1', ['K3'], 8),
                                         ('K8', 'K5', ['K6', 'K8'], 10)]:
        frame, fact = sources[plan], facts[name]
        cases = unique((case['id'], case) for case in fact['cases'])
        rows = unique((row['id'], row) for row in frame['rows'])
        missing = {case['id'] for case in fact['unverified']}
        require(len(cases) == expected and len(missing) == (9 if name == 'K8' else 0)
                and set(rows) == missing | cases.keys() and not missing & cases.keys()
                and all(len(sources[stage]['attempts']) == expected for stage in stages), 'wrong support')
        tally = Counter()
        for ordinal, case in enumerate(cases.values()):
            row = rows[case['id']]
            kernel = frame['kernels'][row['uid']]
            require(all(row[field] == case[field] for field in ('index', 'symbol', 'uid', 'problem'))
                    and case['body'] == kernel['abi']['text_sha256'] and case['body'] not in seen, 'wrong body')
            seen.add(case['body'])
            driver, protected, high = predict(row, kernel)
            previous = '-'
            for ref, stage in zip(case['receipts'], stages, strict=True):
                record = sources[stage]['attempts'][ordinal]
                require(ref == dict(source=stage, attempt=ordinal, sha256=sha(encode(record))), 'receipt mismatch')
                (off, clamp), previous = differences(row, kernel, record['stdout'], stage, high, previous)
                require(encode([off, clamp]) == encode([case['off_differences'], case['uso1_differences']])
                        and not any(clamp.values()), 'wrong bitwise evidence')
            failure = '+'.join(axis for axis in off if off[axis]) or 'neither'
            tally[f'{driver}:preserve_{"+".join(protected)}:failed_{failure}'] += 1
            tally['violations'] += int(any(off[axis] for axis in protected))
        summary[name] = dict(missing=len(missing), gated=len(cases), **tally)
    return summary


if __name__ == '__main__':
    print(encode(retrospective()).decode(), end='')
