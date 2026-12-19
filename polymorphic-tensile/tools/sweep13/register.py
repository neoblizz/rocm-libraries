#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m sweep13.register [--write|--check] under the D18 lock."""

import argparse
from pathlib import Path
import subprocess

from eval12 import history, plan, screen
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from sk11 import fresh
from sweep12p import auxiliary, b1, gradient, physical, register as prior
from sweep12s import register as slurm


OUT = ROOT / 'graph/codex-sweep13'
DATA = Path.home() / 'pt-data/codex-sweep13'
OWN = 'origin/pt/codex-sweep13'
OFFERS = {'P17': ('B8', auxiliary), 'P19': ('B9', gradient), 'P20': ('S29', b1)}


def path(group, suffix):
    return OUT / (group.lower() + '-' + suffix)


def extend(blocked, entries, proof):
    evidence = proof['phase13'] = {}

    def read(branch, name):
        ref = 'origin/pt/' + branch
        pin = proof['tips'].setdefault(ref, git('rev-parse', ref))
        raw = subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{name}'], cwd=ROOT.parent)
        evidence[name] = sha(raw)
        return parse(raw)

    freeze = read('claude-steer-12', 'graph/claude-steer-12/e1c-freeze.json')
    sample = parse(verified('graph/codex-sweep12p/e1-sample.json', freeze['rows_ref']))['sample']
    rosters = {}
    for panel in {item['panel'] for item in sample}:
        source = 'graph/codex-sweep12p/' + panel.lower() + '-plan.json'
        data = verified(source, freeze['rows_ref'])
        require(sha(data) == proof['plans']['polymorphic-tensile/' + source], 'E1c plan drift')
        rosters[panel] = {row['id']: row for row in parse(data)['rows']}
    known = {item['uid']: rosters[item['panel']][item['case']] for item in sample}
    require(len(known) == freeze['rows'] == 272 and all(key == row['uid'] for key, row in known.items()), 'E1c')
    second = read('p13-cli', 'sessions/codex-p13-cli/e2-freeze.json')['rows']
    require(len(second) == 8 and all(row['solution_uid'] in known for row in second), 'E2 exposure')
    prefix = 'sessions/codex-p13-origami/'
    third = read('p13-cli', prefix + 'e3-sample.json')
    require(evidence[prefix + 'e3-sample.json'] == '8315ea5769e5f9e813b1685b1ae3f62c9d1dd53e4335857327bea1e6eb5de1cf',
            'E3 sample drift')
    added = {}
    for shard in third['shards']:
        name = prefix + shard['path']
        for item in read('p13-cli', name)['rows']:
            rows, cols, batch, depth = item['dimensions']
            added[item['index']] = dict(uid=item['solution_uid'], problem=f'gfx942|{rows}|{cols}|{depth}|{batch}',
                                        **{key: item[key + '_sha256'] for key in ('symbol', 'body', 'code')})
        require(evidence[name] == shard['sha256'], 'E3 shard drift')
    require(set(added) == set(range(400)), 'incomplete E3/E3R')
    evidence.update(E1c=len(known), E2=len(second), E3_including_E3R=len(added), E4_subset=[21, 184, 234, 292])
    fresh.include(blocked, [*known.values(), *added.values()])
    branch = 'codex-rdna13'
    ref = 'origin/pt/' + branch
    tip = proof['tips'][ref] = git('rev-parse', ref)
    names = git('ls-tree', '-r', '--name-only', tip, '--', 'polymorphic-tensile/graph/' + branch).splitlines()
    for name in names:
        if name.endswith('.json') and any(key in Path(name).name for key in ('plan', 'reserv', 'register', 'cohort')):
            packet = read(branch, name.split('/', 1)[1])
            fresh.include(blocked, packet['rows'])
    fresh.close(blocked, entries)
    proof['after'] = history.digest({key: blocked[key] for key in fresh.packets.KEYS})


def prepare(write, check):
    blocked, entries, manifests, proof = prior.closure('P17', ['P17'])
    proof['withdrawn'] = sha(verified('graph/codex-sweep12p/p17-plan.json', 'origin/pt/codex-sweep12p'))
    proof['tips'][OWN] = git('rev-parse', OWN)
    extend(blocked, entries, proof)
    offers = {}
    for group, (key, carrier) in OFFERS.items():
        offers[group], proof[key] = carrier.intake(proof)
    require(offers['P17'] == parse(verified('graph/codex-sweep12p/p17-plan.json', 'HEAD'))['rows'], 'P17 redraw')
    combined = sum(offers.values(), [])
    proof['joint_five'] = history.check(combined, blocked, entries)
    excluded = {field: values.copy() for field, values in blocked.items()}
    fresh.include(excluded, combined)
    fresh.close(excluded, entries)
    candidates, offer, digest = physical.supply()
    leads = [row for row in candidates if fresh.fresh(row, excluded)]
    covered = set().union(*(parse(verified(f'graph/codex-sweep12{lane}/coverage.json', 'HEAD'))['files'] for lane in 'ps'))
    require(len(leads) == 8 and all(row['logic_file'] in covered for row in leads), 'review changed C9 supply')
    offers['K01'] = slurm.draw(leads, screen.components(entries), covered, 13001)
    require(len(offers['K01']) == len(leads), 'C9 draw drift')
    proof['joint_all'] = history.check(combined + offers['K01'], blocked, entries)
    print('Joint', proof['joint_five'], flush=True)
    if check:
        for group, rows in offers.items():
            require(parse(verified(path(group, 'plan.json'), OWN))['rows'] == rows, 'offer mismatch')
        return
    prior.DIGITS = '0123456789abcdef'
    counts = prior.remaining(blocked, entries, screen.components(entries), combined)
    print('Remaining', counts, flush=True)
    proof.update(remaining=counts, supply=proof['S29']['supply'], rule='Exact reauthorized B10 offers, joint D18; no redraw')
    OUT.mkdir(exist_ok=True)
    for group, rows in offers.items():
        plan.EXTENSIONS[group] = [rows[0]['wire']]
        if group == 'K01':
            terms = dict(slurm.CONTRACT, scope='X1-F residual; one admitted Slurm node')
            proof.update(allocation='X1-F', physical_manifest=digest, cap=80, limit=1200,
                         rule='C9 residual file then GA/direction/dtype round robin; sweep12s.draw')
        else:
            terms = prior.contract(group)
            terms['scope'] = terms['scope'].split(' on pool')[0].split('; pool lane')[0] + '; one admitted Slurm node'
        plan.CONTRACTS[group] = terms
        screen.SEEDS[group] = 13000 + int(group[1:])
        result = plan.register(group, [], False, (blocked, entries, manifests, proof, rows))
        print(group, sha(result['plan.json']), parse(result['plan.json'])['replicate'], flush=True)
        for suffix, data in result.items():
            if write:
                save(path(group, suffix), data, True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--write', action='store_true')
    args = parser.parse_args()
    prepare(args.write, args.check)
