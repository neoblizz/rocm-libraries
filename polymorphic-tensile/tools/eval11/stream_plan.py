#!/usr/bin/env python3
"""Usage: masked PYTHONPATH=tools python3 -B -m eval11.stream_plan [--write]. L15; no price-based sampling."""

import argparse
from collections import Counter
from contextlib import contextmanager
from importlib import import_module
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from eval10.timed import REGISTRY, blob
from eval11 import registry
from graph_origami.evidence import git, parse, require, sha, unique, verified
from perfwave9.panel import compact, save, uid_number


OWNER = 'codex-sk11'
BRANCH = 'origin/pt/' + OWNER
OFFER = '4281dd15b2b43df9fbaeb36b0ee764035e790b90'
SUPPLY = '45e4f9bd2652f76ff54f8c4a0423ff00d11b7edf4953492b1e915bf34824a971'
K4 = '359f4dadf66a6b002584ec1c7d41616be1d89a93'
BILLS = '5f0f73f7a7a660ab94b3653a5011aa4328d968632e166920868a4b372a11fbe1'
R91 = '63f30de0d664e986ee925502e176ccd12918cd7cff1295827e793bc373aba539'
PREFIX = 'polymorphic-tensile/graph/sk11/'
SEED = 9421115
SIZE = 256
PRIMARY = dict(GA4=['F0', 'zero'], draws=10000, seed=11015)
SECONDARY = ['tree', 'parallel']


@contextmanager
def reader():
    git('merge-base', '--is-ancestor', K4, OFFER)
    git('merge-base', '--is-ancestor', OFFER, BRANCH)
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for package, modules in [('sk11', ('census', 'capture', 'packets', 'jobs', 'fresh')), ('gfx950_11', ('census',))]:
            (root / package).mkdir()
            (root / package / '__init__.py').touch()
            for name in modules:
                relative = f'{package}/{name}.py'
                (root / relative).write_bytes(blob(OFFER, 'polymorphic-tensile/tools/' + relative))
        sys.path.insert(0, directory)
        try:
            fresh = import_module('sk11.fresh')
            require(Path(fresh.__file__).parent == root / 'sk11', 'wrong K6 reader')
            for module, key in ((fresh.packets, 'REPORT'), (fresh.packets, 'EXPOSED'), (fresh.jobs, 'JOBS')):
                target = root / getattr(module, key).name
                data = blob(OFFER, PREFIX + target.name)
                require(data == blob(K4, PREFIX + target.name), 'input changed since K4')
                target.write_bytes(data)
                setattr(module, key, target)
            yield fresh
        finally:
            sys.path.pop(0)
            for name in list(sys.modules):
                if name.split('.')[0] in ('sk11', 'gfx950_11'):
                    del sys.modules[name]


def keys(row):
    return (str(uid_number(row['uid'])), row['symbol'], row['body'], row['code'], row['problem'])


def draw(rows, size=SIZE):
    ordered = sorted(rows, key=lambda row: (sha(compact([SEED, row['id']])), row['id']))
    selected, used = [], set()
    for row in ordered:
        fields = set(enumerate(keys(row)))
        if not used.isdisjoint(fields):
            continue
        selected.append(dict(row, noise_cell=row['kind']))
        used.update(fields)
        if len(selected) == size:
            return selected
    raise ValueError('L15 draw short; no replacements')


def components(rows, entries):
    """No two selected identities may share a connected component, even through an unselected alias."""
    parents = {}

    def root(token):
        while parents.setdefault(token, token) != token:
            parents[token] = parents[parents[token]]
            token = parents[token]
        return token

    for number, symbol, padded, trimmed in entries:
        component = root(('number', number))
        for token in (('symbol', symbol), ('text', padded), ('text', trimmed)):
            parents[root(token)] = component
    selected = [root(('number', keys(row)[0])) for row in rows]
    require(len(set(selected)) == len(rows), 'L15 indirect alias collision')
    return len(selected)


def screen(fresh, offer, rows):
    blocked, manifests, evidence = fresh.prior()
    require(len(evidence['plans']) == 14 and evidence['plans']['L12']['n'] == 84
            and all(sha(verified(registry.path(group, 'plan.json'), 'HEAD')) == info['plan']
                    for group, info in evidence['plans'].items()), 'missing or altered prior exposure')
    registry.withdrawal('L12', evidence['plans']['L12']['plan'])
    entries = fresh.catalog(manifests, evidence)
    double = fresh.double_entries(parse(fresh.packets.REPORT.read_bytes()))
    fresh.include(blocked, parse(fresh.packets.EXPOSED.read_bytes())['rows'])
    fresh.close(blocked, entries + double)
    digest = sha(compact({key: sorted(values) for key, values in blocked.items()}))
    require(digest == offer['evidence']['closed_sha256'], 'different L15 exposure closure')
    hits = {name: len({keys(row)[index] for row in rows} & blocked[name])
            for index, name in enumerate(fresh.packets.KEYS)}
    require(not any(hits.values()) and all(fresh.fresh(row, blocked) for row in rows), 'L15 exposure')
    return dict(schema='eval11/l15-screen/1', hits=hits, components=components(rows, entries + double),
                evidence=offer['evidence'], eligible=offer['eligible'], after_exposed=offer['after_exposed'],
                no_ab_hints=offer['no_ab_hints'], sources=offer['sources'], selected=fresh.projection(rows))


def bind(fresh, rows):
    bound = unique((row['id'], row) for row in parse(fresh.packets.BOUND.read_bytes()))
    jobs, packets = {}, {}
    for selected in rows:
        key = selected['id']
        actual = bound[key]
        command = fresh.jobs.command(actual, aa=False)
        require(sha(compact(actual)) == selected['row_sha256'] and sha(command.encode()) == selected['command_sha256']
                and all(actual[field] == value for field, value in selected.items()
                        if field not in ('command_sha256', 'row_sha256', 'noise_cell')), 'different L15 incumbent or wire')
        packets[key] = actual['arms']
        height, width, _, depth = actual['shape']
        jobs[key] = dict(command=command, release=actual['layout'], weight=2 * height * width * depth,
                         packets_sha256=sha(compact(packets[key])), kind=actual['kind'],
                         **{field: actual[field] for field in fresh.packets.KEYS})
    return jobs, packets


def register():
    raw = blob(OFFER, PREFIX + 'l15-supply.json')
    require(sha(raw) == SUPPLY, 'wrong K6 offer')
    with reader() as fresh:
        supply = fresh.offer()
        require(compact(supply) == raw and len(supply['rows']) == 771, 'K6 replay drift')
        rows = draw(supply['rows'])
        ids = [row['id'] for row in rows]
        require(sha(compact(ids)) == R91 and Counter(row['kind'] for row in rows) == {'tree': 88, 'parallel': 168},
                'draw differs from independent R91')
        proof = screen(fresh, supply, rows)
        commands, arms = bind(fresh, rows)
        build = parse(fresh.jobs.JOBS.read_bytes())['build']
    frozen = blob(K4, PREFIX + 'freeze.json')
    prices = blob(K4, PREFIX + 'prices.json')
    require(sha(frozen) == parse(blob(K4, REGISTRY))[PREFIX + 'freeze.json']['sha256'] and
            parse(frozen)['prices_sha256'] == sha(prices) and parse(prices)['all_sha256'] == BILLS, 'unfrozen K4')
    plan = dict(schema='eval11/L15/1', cohort='L15', seed=SEED, rows=rows, ids_sha256=R91, forecasts={OWNER: 'all'},
                primary=PRIMARY, secondary=SECONDARY, replicate=registry.replicas(rows, 'L15'),
                domain=supply['domain'], edit='same SK3 incumbent; ample workspace on S, zero on T; GSU=0 on both',
                pass_iff='complete panel; upper paired percentile 95% bound strictly below zero',
                metrics='first-pass median absolute log errors; observed minus predicted bias; signs, gains, rank, resolution',
                offer=OFFER, offer_sha256=SUPPLY, price_revision=K4, all_sha256=BILLS, freeze_sha256=sha(frozen),
                caveat=parse(prices)['caveat'], screen_sha256=sha(compact(proof)), packets_sha256=sha(compact(arms)))
    jobs = dict(schema='eval11/L15-jobs/1', build=build, plan_sha256=sha(compact(plan)),
                jobs=commands, replicate=plan['replicate'], packets_sha256=plan['packets_sha256'])
    return dict(plan=plan, jobs=jobs, screen=proof, packets=arms)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    bundle = register()
    for name, item in bundle.items():
        raw = compact(item)
        require(len(raw) < 5_000_000, 'oversized L15 registration')
        save(registry.path('L15', name + '.json'), raw, args.write)
        print(name, len(raw), sha(raw))
    print(bundle['screen']['hits'], len(bundle['plan']['replicate']), 'repeats')
