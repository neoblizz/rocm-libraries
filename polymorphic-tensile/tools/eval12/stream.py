#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m eval12.stream [--write]. Bind the K2 reservation without pricing."""

import argparse
from collections import Counter

from eval11 import registry, stream_plan
from eval12 import screen
from eval12.history import BASE, check, history, path
from graph_origami.evidence import parse, require, sha, unique, verified
from perfwave9 import protocol
from perfwave9.panel import compact, save
from sk11 import fresh, price


PIN = '886c79fd3ccbd6af746d15b36a13847b4ad6424c'
METHODS = ['F0', 'main-only', 'helper-only', 'both', 'zero']
CONTRACT = dict(scope='gfx942 Double SK3 GA4 parallel only, USO1 GSU=0, zero A/B hints; tree excluded',
                primary='both minus helper-only', pass_iff='all registered, upper < 0', methods=METHODS,
                secondary='each arm against F0 and zero; signed log residual observed minus predicted',
                abstain='hinted or refused outside the estimand; never fill missing prices',
                operation='WorkspaceBudget: 256 MiB to zero on the same incumbent; 2 launches to 1')


def endpoint(row):
    fresh.packets.check_pair(row)
    require(row['kind'] == 'parallel' and price.hints(row) == [0, 0] and row['recipe']['arch'] == 'gfx942' and
            set(row['recipe']['types'].values()) == {'Double'}, 'not parallel zero-hint Double')
    source, helper = row['arms']['S']['launches']
    target, = row['arms']['T']['launches']
    height, width, batch, depth = target['raw'][4:8]
    parts = source['raw'][23]
    vw = 2 if height * width > 2048 and height % 2 == 0 else 1
    require([height, width, batch, depth] == row['shape'] and batch == 1 and
            helper['raw'][16:20] == [height, width, 1, parts] and helper['width'] == 256 and
            helper['groups'] == -(-(height * width) // (256 * vw)) and
            source['groups'] == parts * target['groups'] and parts == row['parts'], 'different helper geometry')
    return dict(vw=vw, groups=helper['groups'], grid=target['groups'], parts=parts,
                predicate_sha256=row['predicate_sha256'], flags=[row['arms'][arm]['flags'] for arm in 'ST'],
                packets=[source['sha'], helper['sha'], target['sha']])


def register():
    blocked, entries, _, proof = history(['SG', 'ST'])
    bound_raw = fresh.packets.BOUND.read_bytes()
    binding = verified(fresh.packets.REPORT, BASE)
    offer = verified(fresh.OFFER, BASE)
    builds = verified(fresh.jobs.JOBS, BASE)
    require(sha(offer) == stream_plan.SUPPLY and sha(bound_raw) == parse(binding)['bound_sha256'] and
            parse(offer)['sources'] == dict(bound=sha(bound_raw), binding=sha(binding), build=sha(builds),
                                          exposed=sha(verified(fresh.packets.EXPOSED, BASE))), 'different K4 input')
    bound = unique((item['id'], item) for item in parse(bound_raw))
    rows = [row for name, row in screen.reserved('K2') if name == 'K2']
    references = {item['id']: item for item in parse(offer)['rows']}
    require(len(rows) == 32 and all(row == dict(references[row['id']], noise_cell='parallel') for row in rows),
            'different or insufficient K6 reservation')
    commands, packets = stream_plan.bind(fresh, rows)
    geometry = {row['id']: endpoint(bound[row['id']]) for row in rows}
    kernels = {row['uid']: bound[row['id']]['recipe'] for row in rows}
    require(len(kernels) == len(geometry) == len(rows), 'not one pair per UID')
    build = parse(builds)['build']
    require(build['binding'] == sha(binding) and build == parse(verified(registry.path('L15', 'jobs.json'), BASE))['build'],
            'changed SK3 executable')
    evidence = dict(schema='eval12/sk3-admission/1', joint=check(rows, blocked, entries), history=proof,
                    d27=dict(binding=sha(binding), bound=sha(bound_raw), predicates=parse(binding)['predicates'],
                             geometry=geometry), offer=sha(offer), reservation_sha256=sha(verified(screen.RECEIPT, 'HEAD')),
                    widths=Counter(item['vw'] for item in geometry.values()), files=Counter(row['logic_file'] for row in rows))
    frame = dict(schema='eval12/plan/1', cohort='K2', rows=rows, extensions=['sk11'], history=proof,
                 edit='workspace_budget', contract=CONTRACT, forecast=PIN, screen_sha256=sha(compact(evidence)),
                 kernels_sha256=sha(compact(kernels)), packets_sha256=sha(compact(packets)),
                 primary=dict(seed=12003, draws=10000, order='plan', confidence='paired body percentile 95%',
                              magnitude='difference of medians of absolute natural-log T/S errors on first passes'),
                 replicate=registry.replicas(rows, 'K2'))
    config = dict(schema='eval12/jobs/1', builds=dict(sk11=build), jobs={case: dict(job, wire='sk11') for
                  case, job in commands.items()}, replicate=frame['replicate'], plan_sha256=sha(compact(frame)),
                  packets_sha256=frame['packets_sha256'], blocks=protocol.BLOCKS, warm=protocol.WARM, hot=protocol.HOT)
    return dict(plan=frame, kernels=kernels, screen=evidence, jobs=config, packets=packets)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    records = register()
    for name, item in records.items():
        raw = compact(item)
        save(path('K2', name + '.json'), raw, args.write)
        print(name, len(raw), sha(raw))
    print(records['screen']['widths'], records['screen']['joint'], len(records['plan']['replicate']), 'repeats')
