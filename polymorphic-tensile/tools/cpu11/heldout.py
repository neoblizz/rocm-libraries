"""Usage: tools/cpu11/shadow.sh heldout EVAL_REGISTRATION --write|--check. W3 CPU forecast only."""

import argparse
from pathlib import Path
import re

from cpu11 import evaluate, forecast, pilot, pilot_score, registration, supply, venue, w2, wire
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from perfwave9.panel import compact


E46 = '7038daa5251b3afb6e4c8343a9503d70e068100a'
E88 = '700da730c446caf9f6449c93e84d422aa229286a'
PLAN = '637714872acbf7ec098f66c3fcf6a9b06316f74f9d83ed56fe465ee8b955c29d'
JOBS = '24f6eff676a117a4e94468bcfb1802c52ed452ad5b40af0b2dc771d562bb995a'
COMMITMENT = 'd18595041a4b2cbc73cab7d4bab86582cd1270e85e31b301dadeb78df8f92934'
HELD = supply.OUT / 'held-w.json'
EDIT = forecast.EDIT_PATH.with_name('codex-cpu11-w-forecast.json')
PRIMARY = evaluate.primary(registration.BOOTSTRAP)
METHODS = ['zero', *forecast.METHODS]


def clearance():
    pin = git('log', '-1', '--format=%H', '--', str(pilot_score.DECISION))
    require(pin, 'W1b not disclosed')
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-cpu11')
    score = verified(pilot_score.RESULTS, pin)
    decision = parse(verified(pilot_score.DECISION, pin))
    require(sha(score) == COMMITMENT == decision['evidence'][str(pilot_score.RESULTS.relative_to(ROOT))]
            and parse(score)['controls_clear'] is True and decision['measured_delta']['controls_clear'] is True,
            'W1b did not clear the predeclared control rule')
    pilot.verify()
    return pin


def check_plan(plan, jobs):
    rows = plan['rows']
    require(plan['schema'] == 'eval11/W/1' and plan['cohort'] == 'W' and plan['seed'] == registration.DRAW
            and plan['wire_seed'] == wire.SEED and plan['primary'] == PRIMARY and len(rows) == PRIMARY['n'],
            'wrong W cohort, seeds, primary or population')
    require(plan['forecasts'] == {'codex-cpu11': 'all'} and plan['replicate'] == [case['id'] for case in rows]
            and plan['contrasts'] == list(wire.PAIRS), 'wrong W scope or repeat barrier')
    require(sha(compact(rows)) == plan['cases_sha256'] and sha(compact(jobs)) == plan['jobs_sha256']
            and [job['id'] for job in jobs] == [case['id'] for case in rows], 'W plan does not bind its commands')


def registration_inputs(revision):
    require(re.fullmatch('[a-f0-9]{11,40}', revision), 'supply a pinned evaluator commit')
    pin = git('rev-parse', '--verify', revision + '^{commit}')
    git('merge-base', '--is-ancestor', E46, pin)
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-eval11')
    qualified = venue.authority()
    require(venue.committed(qualified['release']) <= venue.committed(pin), 'registration before Linux clearance')
    controls = clearance()
    require(int(git('show', '-s', '--format=%ct', controls)) <= int(git('show', '-s', '--format=%ct', pin)),
            'registration before disclosure')
    raw = supply.blob(pin, 'graph/eval11/w-plan.json')
    require(pin == E88 and sha(raw) == PLAN, 'not the E88 registration')
    plan = parse(raw)
    jobs = parse(supply.blob(pin, 'graph/eval11/w-jobs.json'))
    check_plan(plan, jobs)
    venue.check(plan['venue'], qualified)
    source = plan['controls']
    git('merge-base', '--is-ancestor', controls, source['control_release'])
    git('merge-base', '--is-ancestor', source['control_release'], 'origin/pt/codex-cpu11')
    require(plan['jobs_sha256'] == JOBS and source['score_sha256'] == COMMITMENT and
            source['environment_sha256'] == sha(encode(w2.inputs()[0]['local'])) and
            source['controls_sha256'] == {phase: sha(verified(path, controls))
                                          for phase, path in pilot_score.FILES.items()}, 'different W1b or E49 seal')
    proofs, evidence = registration.bind(plan['rows'], plan['jobs_sha256'])
    require(sha(compact(proofs)) == plan['proofs_sha256'], 'different W proof map')
    require(all(plan[key] == evidence[key] for key in ('roster_sha256', 'paths_sha256', 'support_sha256',
                                                       'cases_sha256', 'jobs_sha256')), 'different W supply')
    return plan['rows'], jobs, proofs, dict(evidence, registration=pin, plan_sha256=sha(raw), control_release=controls,
                                          venue=plan['venue'], venue_authority_sha256=sha(encode(qualified)))


def prices(cases, jobs, proofs):
    rows = forecast.forecasts(cases, proofs)
    result = unique((row['id'], row) for row in rows)
    for case, job, row in zip(cases, jobs, rows, strict=True):
        require(case['id'] == row['id'] == job['id'] and sha(encode(job)) == row['command_sha256']
                and all(row[field] == case[field] for field in ('uid', 'index', 'code'))
                and row['image'] == job['image'] and set(row['contrasts']) == set(wire.PAIRS), 'wrong forecast binding')
        for delta in row['contrasts'].values():
            require(delta['log_ratio'].keys() == delta['delta_cycles'].keys() == set(METHODS), 'missing comparator')
    return result


def run(revision, write):
    cases, jobs, proofs, evidence = registration_inputs(revision)
    rows = prices(cases, jobs, proofs)
    document = dict(schema='cpu11/held-W/1', cohort='W', seed=registration.DRAW, primary=PRIMARY,
                    methods=METHODS, contrasts=list(wire.PAIRS), protocol=forecast.PROTOCOL, forecast=w2.FREEZE,
                    scope='all', ids=list(rows), rows=rows, **evidence)
    publish(HELD, compact(document), write)
    edit = forecast.graph_edit('E46 held-out single-start, all registered bodies', forecast.PILOT, HELD, rows, PRIMARY)
    edit['regime'].update(registration=evidence['registration'], plan_sha256=evidence['plan_sha256'],
                          platform='native Linux ROCm 7.1, B23 HIP 0 only', venue=evidence['venue'])
    edit['predicted_delta']['sha256'] = sha(compact(document))
    for module in (registration, evaluate, venue):
        path = Path(module.__file__)
        edit['evidence'][str(path.relative_to(ROOT))] = sha(path.read_bytes())
    publish(EDIT, encode(edit), write)
    forecast.freeze([HELD, EDIT], write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('registration')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    run(args.registration, args.write)
