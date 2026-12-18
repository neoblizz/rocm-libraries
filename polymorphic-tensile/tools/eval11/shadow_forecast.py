#!/usr/bin/env python3
"""Usage: masked PYTHONPATH=tools python3 -B -m eval11.shadow_forecast [--observe CPU_PIN]. No timing release."""

import argparse
from datetime import timedelta
import math
import subprocess

from eval10.timed import REGISTRY, blob
from eval11 import release, shadow, shadow_plan
from eval11.registry import path
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.worker import PTQ


REGISTRATION = '700da730c446caf9f6449c93e84d422aa229286a'
FILE = path('W', 'forecast.json')
OWNER = shadow_plan.OWNER
METHODS = ['zero', 'stock', 'issue', 'traffic', 'total']
EDIT = 'polymorphic-tensile/graph/edits/codex-cpu11-w-forecast.json'


def inputs():
    raw = verified(path('W', 'plan.json'), REGISTRATION)
    plan = parse(raw)
    jobs = verified(path('W', 'jobs.json'), REGISTRATION)
    screen = verified(path('W', 'screen.json'), REGISTRATION)
    require(plan['cohort'] == 'W' and plan['forecasts'] == {OWNER: 'all'} and plan['primary'] == shadow_plan.PRIMARY
            and plan['jobs_sha256'] == shadow_plan.JOBS == sha(jobs) and plan['screen_sha256'] == sha(screen)
            and not any(parse(screen)['hits'].values()) and plan['venue'] == shadow_plan.venue(), 'wrong E88 inputs')
    return plan, sha(raw), parse(jobs)


def projection(case, job, row, wire):
    """Check supplied endpoints and transmitted differences. No model calls or substitutions."""
    require(job['id'] == case['id'] and all(case[key] == row[key] for key in ('id', 'uid', 'index', 'code'))
            and row['command_sha256'] == sha(encode(job)) and job['image'] == row['image'], 'W command identity')
    arms = row['arms']
    require(set(arms) == set(wire.LABELS) and set(row['contrasts']) == set(wire.PAIRS), 'W arm set')
    for tag, arm in arms.items():
        positive = tag in 'NGHU'
        require(arm['traversal'] == wire.TRAVERSAL[tag] and arm['positive'] is positive
                and arm['order'] == (8 if tag in 'NGU' else 1) and arm['valu_slots'] == (33 if positive else 0),
                'W traversal or setup path')
        require(set(arm['cycles']) == set(METHODS[1:]) and
                all(math.isfinite(value) and value > 0 for value in arm['cycles'].values()), 'W endpoint price')
    require(arms['N']['cycles'] == arms['G']['cycles'] == arms['U']['cycles']
            and arms['B']['cycles'] == arms['J']['cycles'], 'W control or clone')
    result = {}
    for pair in wire.PAIRS:
        after, before = (arms[tag]['cycles'] for tag in pair.split('/'))
        item = row['contrasts'][pair]
        require(item['delta_cycles'] == dict(zero=0, **{name: after[name] - before[name] for name in METHODS[1:]})
                and item['log_ratio'] == dict(zero=0, **{name: math.log(after[name] / before[name])
                                                        for name in METHODS[1:]}), 'W contrast differs from endpoints')
        result[pair] = item['log_ratio']
    return result


def contract(registration, peer):
    plan, digest, jobs = inputs()
    pin = peer['revision']
    registered = release.chronology(registration)[1]
    require(registration['revision'] == REGISTRATION and registration['branch'] == release.OWN
            and registered <= release.chronology(peer)[1] <= registered + timedelta(minutes=45), 'W chronology')
    document = release.frozen(OWNER, 'W', peer)
    anchor = git('rev-parse', shadow.CONTROL)
    git('merge-base', '--is-ancestor', anchor, pin)
    for name in ('wire', 'forecast', 'native'):
        source = f'polymorphic-tensile/tools/cpu11/{name}.py'
        require(blob(pin, source) == blob(anchor, source), 'W1 price or traversal implementation changed')
    pilot = parse(shadow.peer('pilot.json'))
    wire = shadow.wire()
    ids = [row['id'] for row in plan['rows']]
    require(document['schema'] == 'cpu11/held-W/1' and document['cohort'] == 'W' and document['scope'] == 'all'
            and document['protocol'] == pilot['protocol'] and document['wire'] == pilot['wire']
            and document['forecast'] == anchor and document['control_release'] == plan['controls']['control_release']
            and document['registration'] == REGISTRATION and document['plan_sha256'] == digest
            and document['methods'] == METHODS and document['contrasts'] == plan['contrasts'] == list(wire.PAIRS)
            and document['ids'] == ids == plan['replicate'] and len(set(ids)) == shadow.SIZE
            and document['rows'].keys() == set(ids) and all(document[key] == plan[key] for key in
                ('primary', 'seed', 'cases_sha256', 'jobs_sha256', 'roster_sha256', 'paths_sha256', 'support_sha256')),
            'W forecast scope, protocol or registration')
    require(document['venue'] == plan['venue'], 'W venue changed')
    edit = blob(pin, EDIT)
    graph = parse(edit)
    require(sha(edit) == parse(blob(pin, REGISTRY))[EDIT]['sha256'] and graph['measured_delta'] is None
            and graph['predicted_delta']['sha256'] == peer['sha256'] and graph['regime']['venue'] == plan['venue'],
            'W graph freeze differs from forecast')
    rows = {key: projection(case, job, document['rows'][key], wire)
            for key, case, job in zip(ids, plan['rows'], jobs, strict=True)}
    return dict(schema='eval11/w-forecast/1', panel='W', registration=registration, plan_sha256=digest,
                peers={OWNER: peer}, graph_sha256=sha(edit), methods=METHODS, rows=rows, timing_authorized=False)


def observe(pin):
    record = contract(release.push(release.OWN, REGISTRATION), release.observe(OWNER, 'W', pin))
    save(FILE, compact(record), True)
    subprocess.run([PTQ, 'freeze', FILE], check=True)
    return record


def check():
    require(FILE.is_file(), 'P7: open peer on W')
    raw = verified(FILE, 'HEAD')
    receipt = parse(raw)
    ledger = parse(blob('HEAD', REGISTRY))
    require(sha(raw) == ledger[FILE.relative_to(ROOT.parent).as_posix()]['sha256'] and
            raw == compact(contract(receipt['registration'], receipt['peers'][OWNER])), 'W witness drift')
    return receipt


def witness():
    record = check()
    previous = record['peers'][OWNER]
    peer = release.observe(OWNER, 'W', previous['revision'])
    require(peer['pushed'] == previous['pushed'] and peer['sha256'] == previous['sha256'], 'amended W forecast')
    release.frozen(OWNER, 'W', peer)
    return {OWNER: peer}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observe')
    args = parser.parse_args()
    record = observe(args.observe) if args.observe else check()
    print('W forecast only', len(record['rows']), record['peers'][OWNER]['pushed'], sha(compact(record)))
