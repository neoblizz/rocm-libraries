#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.release E|F [--issue BUILDER_COMMIT]"""

import argparse
from datetime import datetime
import math
import re

from eval10 import gate, panel, score, timed
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.protocol import packets as decode_packets
from splitx.score import finite


MODEL = '1d85937ff1912bcf0a80bd3648a16380bcdbb20c'
REFILL = 'polymorphic-tensile/graph/ga3-10/refill.json'
PROFILE = 'bc5a91cf3b9e395e2d3ec261ad99033610fd35ab56744ecdcc032b92c40f32c1'


def publication(branch, revision):
    require(branch in (timed.OWN, timed.PEER) and re.fullmatch('[a-f0-9]{10,40}', revision), 'unrecognized origin')
    name = branch.split('/', 1)[1]
    git('fetch', '-q', 'origin', name)
    pin = git('rev-parse', '--verify', revision + '^{commit}')
    tip = git('rev-parse', branch)
    require(git('ls-remote', '--exit-code', 'origin', 'refs/heads/' + name).split() == [tip, 'refs/heads/' + name],
            'origin moved; verify again')
    git('merge-base', '--is-ancestor', pin, tip)
    history = git('reflog', 'show', '--date=iso-strict', '--format=%H %gD %gs', branch)
    matches = re.findall(rf'^{pin} refs/remotes/{re.escape(branch)}@\{{([^}}]+)\}} update by push$', history, re.M)
    require(len(matches) == 1, 'need the unique shared origin push event')
    committed = git('log', '-1', '--no-walk', '--format=%cI', pin)
    now = datetime.now().astimezone().replace(microsecond=0)
    require(datetime.fromisoformat(committed) <= datetime.fromisoformat(matches[0]) <= now, 'invalid publication')
    return dict(branch=branch, revision=pin, committed=committed, pushed=matches[0], observed_tip=pin,
                verified_tip=tip, verified_at=now.isoformat())


def joint(revision):
    peer = publication(timed.PEER, revision)
    pin = peer['revision']
    git('merge-base', '--is-ancestor', MODEL, pin)
    added = git('diff', '--name-only', '--diff-filter=A', pin + '^', pin).splitlines()
    require(set(timed.FORECASTS.values()) <= set(added), 'need both forecasts in one new publication')
    peer['joint'] = {group: sha(timed.blob(pin, name)) for group, name in timed.FORECASTS.items()}
    for name in timed.FORECASTS.values():
        require(timed.blob(pin, name) == timed.blob(peer['verified_tip'], name), 'peer amended its forecast')
    return peer


def native_fallback(frame, packets):
    profile = verified('graph/busyrate9/post-rates.json', '117f0c31d76')
    require(sha(profile) == '16aa5657d418b54a0e336bd13363e6ad5678142e5b00aa2e4a8501e578bd610d', 'R17 drift')
    rates = parse(profile)['slots']
    decoded = decode_packets(packets)
    fallback = []
    for row in frame['rows']:
        case, cell = row['id'], row['cell']
        helper = decoded[case, 'T' if row['natural'] == 1 else 'S', 1]
        slot = rates[row['out']][str(helper['gsu'])]
        lengths = [level['elements'] for level in slot['levels']]
        elements = cell['M'] * cell['N'] * cell['batch']
        if not (cell['batch'] == 1 and min(lengths) <= elements <= max(lengths) and helper['symbol'] == slot['symbol']
                and helper['width'] == 256 and helper['groups'] == math.ceil(elements / 1024)):
            fallback.append(case)
    require(len(fallback) == 50, 'R17 support drift')
    return sorted(fallback)


def check_cycles(row, cycles, deltas, occupancy, refill_us, native=False):
    require(set(cycles) == {'S', 'T'} and len(deltas) == 8 and deltas[-1] == 0
            and all(finite(value) and value > -100 for value in deltas), 'wrong price vector')
    capacity = 304 * occupancy
    tiles = row['tiles']
    for arm, parts in [('S', row['natural']), ('T', row['parts'])]:
        values = cycles[arm]
        require(len(values) == 7 and all(finite(value) and value > 0 for value in values), 'bad endpoint cycles')
        if native:
            require(values[2:4] == values[4:6], 'expected native post at both clocks')
        extra = math.ceil(tiles * parts / capacity) - math.ceil(tiles / capacity)
        require(math.isclose(values[-1], values[-2] + extra * refill_us * 2100, rel_tol=1e-12), 'wrong refill term')
    expected = [100 * (after - before) / before for before, after in zip(cycles['S'], cycles['T'])]
    require(all(math.isclose(got, want, rel_tol=1e-12, abs_tol=1e-12) for got, want in zip(deltas, expected)),
            'not after / before')


def project(group, held, refill_us):
    frame = panel.plan(group)
    _, registration, plan_digest = panel.REGISTRATIONS[group]
    config = gate.read(timed.path(group, 'jobs.json'))
    packets = timed.path(group, 'packets.tsv').read_text()
    require(sha(compact(panel.jobs(frame, packets))) == gate.PANELS[group][0] == sha(compact(config)), 'job drift')
    blind = verified(timed.path(group, 'gate.json'), '749d0a976ef' if group == 'E' else '02b0700c7d6')
    require(sha(blind) == timed.GATES[group] and parse(blind)['rows'].keys() == config['jobs'].keys(), 'blind gate')
    methods = score.METHODS[group]
    require(held['tranche'] == group and held['plan'] == registration and held['plan_sha256'] == plan_digest
            and held['packets_sha256'] == config['build']['packets_sha256'] and tuple(held['methods']) == methods
            and held['graph_paths'] and held['rows'].keys() == config['jobs'].keys(), 'forecast registration')
    primary = held['primary']
    candidate, seed = score.PRIMARY[group]
    require((primary['edit'], primary['contrast'], primary['method'], primary['comparator']) ==
            ('gsu_strict', 'edit', candidate, 'F0') and primary['inference'] == dict(draws=10000, seed=seed),
            'wrong primary')
    prices = {}
    fallback = native_fallback(frame, packets) if group == 'F' else []
    for row in frame['rows']:
        case = row['id']
        item = held['rows'][case]
        require(all(item[key] == row[key] for key in ('uid', 'body', 'ga', 'natural', 'parts'))
                and item['comparisons'] == {'gsu_strict': {'edit': 'ST'}}, 'wrong forecast identity')
        prices[case] = item['delta_pct']['gsu_strict']['edit']
        occupancy = frame['kernels'][row['uid']]['recipe']['size']['CUOccupancy']
        check_cycles(row, item['cycles'], prices[case], occupancy, refill_us, case in fallback)
    return dict(registration=registration, plan_sha256=plan_digest, packets_sha256=held['packets_sha256'],
                methods=list(methods), primary=primary, graph_paths=held['graph_paths'], rows=prices,
                replicate=config['replicate'], native_fallback=fallback)


def contract(group, peer, prior):
    held = timed.verify_joint(peer)
    profile = timed.blob(peer['revision'], REFILL)
    require(sha(profile) == PROFILE and timed.blob(MODEL, REFILL) == profile, 'different calibration')
    projections = {key: project(key, data, parse(profile)['refill_us']) for key, data in held.items()}
    if group == 'F':
        require(prior and prior['score_sha256'] == sha(verified(timed.path('E', 'score.json'), prior['revision']))
                and peer == gate.read(timed.path('E', 'release.json'))['peer'], 'E not settled')
    return dict(schema='eval10/release/1', decision='released', panel=group, peer=peer, e_scored=prior,
                staged=timed.staged(group), profile_sha256=PROFILE, **projections[group])


def validate(group, pin):
    file = timed.path(group, 'release.json')
    raw = verified(file, pin)
    registry = parse(timed.blob(pin, timed.REGISTRY))
    require(registry[file.relative_to(ROOT.parent).as_posix()]['sha256'] == sha(raw), 'evaluator ptq freeze')
    receipt = parse(raw)
    for path in timed.inputs(group):
        verified(path, pin)
    require(raw == compact(contract(group, receipt['peer'], receipt['e_scored'])), 'release drift')
    return receipt


def issue(group, revision):
    peer = joint(revision)
    prior = None
    if group == 'F':
        prior = publication(timed.OWN, git('rev-parse', 'HEAD'))
        require(datetime.fromisoformat(prior['pushed']) <= timed.CUTOFF, 'too late for F')
        prior['score_sha256'] = sha(verified(timed.path('E', 'score.json'), prior['revision']))
        released = gate.read(timed.path('E', 'release.json'))['peer']
        require(all(peer[key] == value for key, value in released.items() if key not in ('verified_tip', 'verified_at')),
                'different forecast from E')
        peer = released
    receipt = contract(group, peer, prior)
    save(timed.path(group, 'release.json'), compact(receipt), True)
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=gate.PANELS)
    parser.add_argument('--issue')
    args = parser.parse_args()
    result = issue(args.group, args.issue) if args.issue else validate(args.group, 'HEAD')
    print(result['peer'], args.group, len(result['rows']), sha(compact(result)))
