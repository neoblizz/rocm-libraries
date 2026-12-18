#!/usr/bin/env python3
"""Usage: tools/sk11/cpu.sh fresh [--write --ledger]. Plans and identities only. No draw, labels or estimates."""

import argparse
from collections import Counter
import gzip
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import msgpack

from codex_review_library import unbundle
from eval10.library import RELEASES
from graph_origami.backend import cache_hint
from graph_origami.evidence import ROOT, parse, require, sha
from perfwave9.inventory import HISTORY as LEGACY
from perfwave9.panel import compact, save, uid_number
from sk11 import census, jobs, packets


PIN = '91274cfb63f9dbdcfe405ac3b20970e1aeab9995'
HISTORY = 'c5ca8bf2ddae8acd1c26e46321e298862b2a8b90177fd2e36c2c689f625ef940'
PRIOR = ('A', 'L3', 'L4', 'L5', 'L6', 'L7', 'L8', 'L9', 'L11', 'L12', 'L13', 'L14', 'GF', 'W')
DATA = Path.home() / 'pt-data'
OFFER = census.OUT / 'l15-supply.json'
ID = ('uid', 'symbol', 'body', 'code')


def blob(path, pin=PIN):
    require(path.startswith('polymorphic-tensile/graph/') and path.endswith(('-plan.json', '-exclusions.json', '/history.json')),
            'identity plans and disclosures only')
    return subprocess.check_output(['git', 'show', f'{pin}:{path}'], cwd=ROOT)


def prior():
    base = 'polymorphic-tensile/graph/eval11/'
    raw = blob(base + 'history.json')
    require(sha(raw) == HISTORY, 'different registry')
    keys = parse(raw)['keys']
    blocked = {key: set(keys.get(key, [])) for key in packets.KEYS}
    plans, receipts = {}, {}
    for group in PRIOR:
        raw = blob(base + group.lower() + '-plan.json')
        frame = parse(raw)
        plans[group] = frame
        receipts[group] = dict(plan=sha(raw), n=len(frame['rows']))
        include(blocked, frame['rows'])
    release = plans['L14']['history']
    require(release['registry_sha256'] == HISTORY and release['a_plan_sha256'] == receipts['A']['plan']
            and not release['extra_proofs'] and all(receipts[group]['plan'] == entry['plan']
            for group, entry in release['predecessors'].items()) and
            set(release['predecessors']) == set(PRIOR) - {'A', 'L14', 'GF', 'W'}, 'unbound predecessor')
    manifests = {'base': plans['A']['releases']}
    for group, source in release['proof_sources'].items():
        raw = blob(source['path'], source['revision'])
        require(sha(raw) == release['proof_ledgers'][group], 'proof ledger drift')
        proof = parse(raw)
        manifests[group] = proof['releases']
        for key, values in proof['keys'].items():
            blocked[key].update(values)
        blocked['code'].update(proof.get('trimmed', {}).get('keys', []))
    evidence = dict(pin=PIN, history=HISTORY, plans=receipts, proofs=release['proof_ledgers'],
                    mapping_sha256=release['trimmed']['mapping_sha256'])
    return blocked, manifests, evidence


def include(blocked, rows):
    for row in rows:
        blocked['uid'].add(str(uid_number(row['uid'])))
        for key in ('problem', 'symbol', 'body'):
            blocked[key].add(row[key])
        if 'code' in row:
            blocked['code'].add(row['code'])


def cache(group, release):
    if group == 'base':
        return DATA / ('codex-eval10/l-index' if release == 'EqBias' else 'codex-perfwave9/index')
    owner = {'x1': 'cover11', 'x2': 'cover11', 'x3': 'xcov11', 'x4': 'tcov11'}[group[:2]]
    return DATA / ('codex-' + owner) / 'index'


def catalog(manifests, evidence):
    entries = []
    codes = parse((DATA / 'codex-eval11/gfx942-extents.json').read_bytes())
    require(set(manifests['base']) == RELEASES.keys() | LEGACY.keys(), 'different base releases')
    for group, releases in manifests.items():
        for name, release in releases.items():
            if group == 'base' and name in LEGACY:
                continue
            for prefix, expected in release['tables'].items():
                path = cache(group, name) / name / (prefix + '.mpk')
                raw = path.read_bytes()
                header, items, _ = msgpack.unpackb(raw, strict_map_key=False)
                require(header.items() <= expected.items() and len(items) == expected['kernels']
                        and (group == 'base' or sha(raw) == expected['index']), 'different index: ' + name)
                for item in items.values():
                    abi, recipe = item['abi'], item['recipe']
                    body = abi['body']
                    if 'code' in abi:
                        require(codes.setdefault(body, abi['code']) == abi['code'], 'inconsistent trimmed text')
                    entries.append((str(uid_number(recipe['uid'])), recipe['symbol_sha256'], body, codes[body]))
    require(sha(compact(codes)) == evidence['mapping_sha256'] and {row[2] for row in entries} == codes.keys(),
            'different L14 catalog')
    evidence.update(prior_entries=len(entries), prior_padded=len(codes), prior_trimmed=len(set(codes.values())))
    for name, folder in LEGACY.items():
        for prefix, expected in manifests['base'][name]['tables'].items():
            image = folder / (prefix + '.co')
            require(sha(image.read_bytes()) == expected['image'], 'legacy image drift')
            with TemporaryDirectory() as scratch:
                symbols = unbundle(image, 942, Path(scratch))
            bodies = {sha(symbol.encode()): (sha(data), sha(data.rstrip(b'\0'))) for symbol, data in symbols.items()}
            raw = (cache('base', name) / name / (prefix + '.mpk')).read_bytes()
            header, items, _ = msgpack.unpackb(raw, strict_map_key=False)
            require(header == expected and len(items) == header['kernels'] and len(bodies) == header['bodies'],
                    'different historical index')
            for item in items.values():
                recipe = item['recipe']
                symbol = recipe['symbol_sha256']
                body, code = bodies[symbol]
                require(body == item['abi']['body'] and codes.setdefault(body, code) == code, 'legacy extent drift')
                entries.append((str(uid_number(recipe['uid'])), symbol, body, code))
    evidence.update(legacy_entries=len(entries) - evidence['prior_entries'], including_legacy_sha256=sha(compact(codes)))
    return entries


def double_entries(report):
    raw = gzip.decompress(packets.HOST.read_bytes())
    require(sha(raw) == report['host_sha256'], 'different Double snapshot')
    return [(str(item['solutionUid']), item['symbol'], item['abi']['body'], item['abi']['code'])
            for release in parse(raw)['releases'].values() for item in release['directory'].values()]


def close(blocked, entries):
    """Expand UID, symbol, padded and stripped main extent together. Do not flood all keys of a blocked shape."""
    numbers, symbols, bodies, codes = [blocked[key] for key in ID]
    while True:
        start = sum(map(len, blocked.values()))
        for number, symbol, body, code in entries:
            if number in numbers or symbol in symbols or body in bodies or code in codes or body in codes or code in bodies:
                numbers.add(number)
                symbols.add(symbol)
                bodies.add(body)
                codes.add(code)
        if start == sum(map(len, blocked.values())):
            return


def fresh(row, blocked):
    return str(uid_number(row['uid'])) not in blocked['uid'] and row['symbol'] not in blocked['symbol'] and (
        row['body'] not in blocked['body'] and row['code'] not in blocked['code'] and
        row['problem'] not in blocked['problem'])


def projection(rows):
    return {kind: dict(n=len(group), **{key: len({row[key] for row in group}) for key in packets.KEYS})
            for kind in (*packets.KINDS, 'all') if (group := [row for row in rows if kind in ('all', row['kind'])])}


def offer():
    report = parse(packets.REPORT.read_bytes())
    require(sha(packets.BOUND.read_bytes()) == report['bound_sha256'] and
            sha(packets.EXPOSED.read_bytes()) == report['exposed_sha256'], 'changed input set')
    rows = [row for row in parse(packets.BOUND.read_bytes()) if not any(cache_hint(row['recipe']['size'], operand)
                                                                       for operand in 'AB')]
    exposed = {key: set() for key in packets.KEYS}
    include(exposed, parse(packets.EXPOSED.read_bytes())['rows'])
    current = double_entries(report)
    close(exposed, current)
    unexposed = [row for row in rows if fresh(row, exposed)]
    blocked, manifests, evidence = prior()
    entries = catalog(manifests, evidence)
    for key in blocked:
        blocked[key].update(exposed[key])
    evidence['preclosure'] = {key: len(values) for key, values in blocked.items()}
    close(blocked, entries + current)
    candidates = [row for row in unexposed if fresh(row, blocked)]
    evidence['postclosure'] = {key: len(values) for key, values in blocked.items()}
    evidence['closed_sha256'] = sha(compact({key: sorted(values) for key, values in blocked.items()}))
    evidence['double_entries'] = len(current)
    fields = (*packets.KEYS, 'id', 'shape', 'tile', 'tiles', 'iters', 'parts', 'kind', 'layout', 'logic_file', 'logic',
              'index', 'predicate_sha256', 'code_object', 'helper')
    output = [dict({key: row[key] for key in fields}, command_sha256=sha(jobs.command(row, aa=False).encode()),
                   row_sha256=sha(compact(row))) for row in candidates]
    return dict(schema='sk11/l15-supply/1', domain='gfx942 Double SK3, zero A/B cache hints, full D27, dense batch 1',
                status='Eligibility only; evaluator owns registration, selection of sample and live gate.', evidence=evidence,
                sources=dict(binding=sha(packets.REPORT.read_bytes()), bound=report['bound_sha256'],
                             exposed=report['exposed_sha256'], build=sha(jobs.JOBS.read_bytes())),
                no_ab_hints=projection(rows), after_exposed=projection(unexposed), eligible=projection(candidates),
                strata=Counter(row['layout'] + '/' + row['kind'] for row in candidates), rows=output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    supply = offer()
    save(OFFER, compact(supply), args.write)
    print(supply['eligible'], supply['strata'], sha(compact(supply)))
    if args.ledger:
        census.ledger('supply', OFFER, 'L15 offer only; no A/B hints, joint closure before evaluator draw',
                      eligible=supply['eligible'])


if __name__ == '__main__':
    main()
