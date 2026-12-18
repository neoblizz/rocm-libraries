#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m eval12.screen [--write]. Blind reservations, not registrations."""

import argparse
from collections import Counter, defaultdict, deque

from eval11 import stream_plan
from eval12 import census, preflight
from eval12.history import DATA, OUT, check, history, path
from graph_origami.evidence import parse, require, sha
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh


RECEIPT = OUT / 'reservations.json'
SEEDS = dict(SG=12001, ST=12002, K2=12003, FB=12004, LK=12005)
CAPS = dict(K2=32, packed=1000, mixed=1000, removals=1000, non_fp8=1000, clip2=200, clip3=200,
            native=1024, scalar=512, parent=2000)
ORDER = dict(SG=['removals', 'non_fp8', 'clip2', 'clip3'], ST=['packed', 'mixed'],
             LK=['parent'], K2=['K2'], FB=['native', 'scalar'])


def components(entries):
    parents = {}

    def root(value):
        while parents.setdefault(value, value) != value:
            parents[value] = parents[parents[value]]
            value = parents[value]
        return value

    for number, symbol, body, code in entries:
        token = root(('uid', number))
        for alias in (('sym', symbol), ('text', body), ('text', code)):
            parents[root(alias)] = token
    representative = {}
    for number, *_ in sorted(entries):
        representative.setdefault(root(('uid', number)), number)
    return {number: representative[root(('uid', number))] for number, *_ in entries}


def bucket(value):
    return int(sha(compact([census.KEY_SEED, value]))[0], 16)


def family(extension, row, component):
    if extension == 'sk11':
        return 'K2' if row['kind'] == 'parallel' else None
    if extension in ('x3s', 'x4m'):
        require((row['ga'], row['natural'], row['parts']) == (2, 1, 2), 'wrong ST direction')
        return 'packed' if extension == 'x3s' else 'mixed'
    if row['natural'] > 1:
        require(extension == 'x1' and row['parts'] == 1, 'wrong SG removal class')
        return 'removals'
    sku, shape = bucket(component), bucket(row['problem'])
    if sku < 4 or shape < 4:
        if sku < 4 and shape < 4 and extension == 'x1':
            return 'clip' + str(row['ga'])
        return None
    if extension == 'x3f':
        require(row['ga'] == 2, 'wrong X3f assignment')
        return 'native' if shape < 9 else None
    require(extension == 'x1', 'unknown class')
    if row['ga'] == 2:
        return 'scalar' if 9 <= shape < 11 else None
    return 'parent' if shape >= 11 else None


def interleave(name, options):
    seed = SEEDS[next(group for group in ORDER if name in ORDER[group])]
    files = defaultdict(list)
    for row in options:
        files[row['logic_file']].append(row)
    for rows in files.values():
        rows.sort(key=lambda row: sha(compact([seed, name, row['id']])), reverse=True)
    active = deque(sorted(files, key=lambda key: sha(compact([seed, name, key]))))
    while active:
        file = active.popleft()
        queue = files[file]
        while queue:
            if (yield queue.pop()):
                break
        if queue:
            active.append(file)


def choose(name, options, aliases, used, problems):
    chosen = []
    iterator = interleave(name, options)
    accepted = None
    while len(chosen) < CAPS[name]:
        try:
            row = iterator.send(accepted)
        except StopIteration:
            break
        alias = aliases[str(uid_number(row['uid']))]
        accepted = alias not in used and row['problem'] not in problems
        if accepted:
            chosen.append(row)
            used.add(alias)
            problems.add(row['problem'])
    return chosen


def inputs(blocked, aliases):
    evidence, strata = {}, defaultdict(list)
    for extension in ('base', *census.READERS):
        report = parse(path(extension, 'census.json').read_bytes())
        if extension != 'x1':
            require(not any(key.endswith('g>1') for key in report['directions']), 'other removals available')
        evidence[extension] = dict(census=sha(compact(report)))
    for extension in preflight.WIRES:
        record, rows = preflight.load(extension, 'd27')
        original = path(extension, 'physical.json' if extension in ('x3s', 'x4m') else 'census.json')
        require(record['census'] == sha(original.read_bytes()) and record['accepted'] == len(rows)
                and record['endpoints']['11111'] >= 2 * len(rows), 'D27 binding')
        evidence[extension].update(d27=sha(compact(record)), source=record['census'])
        for row in rows:
            require(fresh.fresh(row, blocked), 'exposed lead')
            name = family(extension, row, aliases[str(uid_number(row['uid']))])
            if name:
                strata[name].append(row)
    raw = fresh.OFFER.read_bytes()
    require(sha(raw) == stream_plan.SUPPLY, 'K6 drift')
    stream = [row for row in parse(raw)['rows'] if fresh.fresh(row, blocked)]
    strata['K2'] = [dict(row, noise_cell=row['kind']) for row in stream if family('sk11', row, None)]
    evidence['sk11'] = dict(offer=sha(raw), remaining=fresh.projection(stream))
    return evidence, strata


def reserve():
    blocked, entries, _, proof = history()
    aliases = components(entries)
    evidence, options = inputs(blocked, aliases)
    results, occupied, shapes = {}, set(), set()
    for name in CAPS:
        selected = choose(name, options[name], aliases, occupied, shapes)
        results[name] = selected
    rows = [row for selected in results.values() for row in selected]
    joint = check(rows, blocked, entries)
    document = dict(schema='eval12/reservations/1', history=proof, sources=evidence, seeds=SEEDS, caps=CAPS,
                    priority=list(CAPS), order=ORDER, joint=joint, reserved={},
                    scope='Disjoint reservations only. Registration occurs at publication of each dated plan and jobs.')
    for name, selected in results.items():
        document['reserved'][name] = dict(leads=len(options[name]), n=len(selected),
                files=len({row['logic_file'] for row in selected}), cells=Counter(row['noise_cell'] for row in selected),
                ordered_ids=sha(compact([row['id'] for row in selected])), sha256=sha(compact(selected)))
        (DATA / ('reserve-' + name + '.json')).write_bytes(compact(selected))
    return document


def reserved(group):
    record = parse(RECEIPT.read_bytes())
    require(record['order'] == ORDER and record['caps'] == CAPS and record['seeds'] == SEEDS, 'partition drift')
    result = []
    for name in ORDER[group]:
        raw = (DATA / ('reserve-' + name + '.json')).read_bytes()
        require(sha(raw) == record['reserved'][name]['sha256'], 'reservation changed')
        result.extend((name, row) for row in parse(raw))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = reserve()
    for label, item in result['reserved'].items():
        print(label, item['leads'], item['n'], item['files'], item['cells'])
    print(result['joint'], sha(compact(result)))
    save(RECEIPT, compact(result), args.write)
