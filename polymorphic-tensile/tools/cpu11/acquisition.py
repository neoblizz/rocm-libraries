"""Usage: tools/gfx1201_10/cpu.sh -m cpu11.acquisition. Check public W seals, not event data."""

from pathlib import Path
from typing import NamedTuple

from cpu11 import contrast, evaluate, forecast, heldout, registration, supply, support, venue, wire
from cpu11.qualification import B24, BURST, sealed, stamp
from graph_origami.evidence import ROOT, encode, git, parse, require, sha, unique, verified
from perfwave9.panel import compact


EVAL = 'origin/pt/codex-eval11'
E91 = 'fce8dfd0999792f49b0d8c973a5fc13eec6fcd21'
W3C = 'b841f74aa3415b66a2237e05935ac57ce46d4234'
B29 = '2da70e82ab04e7e8a38d0da70d342dda26980b2d'
CHUNK = 24


class Inputs(NamedTuple):
    plan: dict
    jobs: list
    proofs: dict
    prices: dict
    edit: dict
    commands: dict
    evidence: dict


def registered():
    """Recreate every command from the committed W1 supply; no private module or native build needed."""
    git('merge-base', '--is-ancestor', heldout.E88, E91)
    git('merge-base', '--is-ancestor', E91, EVAL)
    raw = supply.blob(heldout.E88, 'graph/eval11/w-plan.json')
    commands = supply.blob(heldout.E88, 'graph/eval11/w-jobs.json')
    require(sha(raw) == heldout.PLAN and sha(commands) == heldout.JOBS, 'not the E88 inputs')
    plan, jobs = parse(raw), parse(commands)
    heldout.check_plan(plan, jobs)
    venue.check(plan['venue'], venue.authority())
    rows, paths, manifest = (verified(path, forecast.WIRE) for path in (support.CASES, support.PROOFS, support.SUPPORT))
    require([sha(rows), sha(paths), sha(manifest)] == [plan[key] for key in
            ('roster_sha256', 'paths_sha256', 'support_sha256')], 'different W1 roster or proofs')
    roster = unique((row['id'], row) for row in map(parse, rows.splitlines()))
    proofs = unique((row['index'], row) for row in map(parse, paths.splitlines()))
    cases = plan['rows']
    registration.replay_draw(cases, roster)
    selected = {case['index']: proofs[case['index']] for case in cases}
    require(sha(compact(selected)) == plan['proofs_sha256'] and
            registration.commands(cases, roster, selected, heldout.JOBS) == jobs, 'different proof or wire')
    return plan, jobs, selected


def match(plan, jobs, document, observation):
    ids = plan['replicate']
    prices = document['rows']
    require(document['primary'] == plan['primary'] and document['venue'] == plan['venue'] and
            document['ids'] == ids and prices.keys() == set(ids), 'different prediction cohort')
    projected = {}
    for case, job in zip(plan['rows'], jobs, strict=True):
        key = case['id']
        row = prices[key]
        require(row['command_sha256'] == sha(encode(job)) and row['image'] == job['image'] and
                all(row[field] == case[field] for field in ('id', 'index', 'uid', 'code')), 'unpaired prediction')
        projected[key] = {pair: row['contrasts'][pair]['log_ratio'] for pair in wire.PAIRS}
    require(observation['timing_authorized'] is False and observation['methods'] == heldout.METHODS and
            observation['rows'] == projected, 'different W forecast witness')


def witnessed(plan, jobs):
    git('merge-base', '--is-ancestor', W3C, 'origin/pt/codex-cpu11')
    for module in (contrast, evaluate, wire, registration, heldout, forecast):
        verified(Path(module.__file__), W3C)
    observations, witness, observed = sealed(E91, 'graph/eval11/w-forecast.json')
    peer, draw = observations['peers']['codex-cpu11'], observations['registration']
    prices, prediction, proposed = sealed(W3C, str(heldout.HELD.relative_to(ROOT)))
    edit, graph, frozen = sealed(W3C, str(heldout.EDIT.relative_to(ROOT)))
    registered_at, pushed = stamp(draw['pushed']), stamp(peer['pushed'])
    require(draw['revision'] == heldout.E88 and peer['revision'] == W3C and
            registered_at <= proposed <= frozen <= pushed <= min(registered_at + 2700, observed) and
            observed <= venue.committed(E91), 'forecast chronology')
    require(observations['plan_sha256'] == prices['plan_sha256'] == heldout.PLAN and
            prediction['sha256'] == peer['sha256'] == edit['predicted_delta']['sha256'] == sha(verified(heldout.HELD, W3C))
            and graph['sha256'] == observations['graph_sha256'] == sha(verified(heldout.EDIT, W3C)) and
            edit['measured_delta'] is None and edit['regime']['venue'] == plan['venue'], 'unbound W3c record')
    match(plan, jobs, prices, observations)
    return prices['rows'], edit, dict(forecast=prediction, graph=graph, witness=witness,
                                      registered=draw['pushed'], pushed=peer['pushed'])


def chunks(ids, kind):
    phases = {'gate': ('gate',), 'timed': wire.EVENTS}[kind]
    require(len(ids) == len(set(ids)) == heldout.PRIMARY['n'] == 4 * CHUNK, 'wrong W population')
    for phase in phases:
        for start in range(0, len(ids), CHUNK):
            suffix = f'{start // CHUNK + 1:02d}'
            yield f'wh-{phase}-{suffix}', ['python3', '-B', '../../stage/w_panel.py', phase, suffix], ids[start:start + CHUNK]


def schedule(plan, frozen, kind):
    ids = plan['replicate']
    expected = {tag: command for tag, command, _ in chunks(ids, kind)}
    require(frozen['kind'] == kind and frozen['commands'] == expected and frozen['cases'] == ids and
            frozen['registration'] == heldout.E88 and frozen['jobs_sha256'] == heldout.JOBS and
            frozen['plan_sha256'] == heldout.PLAN, 'changed schedule or launch list')
    require(frozen['qualification'] == plan['venue'] and frozen['binding'] == plan['venue']['binding'] and
            frozen['ordinals'] == ['0'] and frozen['deadline'] == venue.COMPLETION, 'W venue drift')


def images(manifest, report, jobs):
    expected = unique((item['shadow'], {key: item[key] for key in ('bytes', 'native', 'sites')})
                      for item in manifest['images'].values())
    require(report['images'] == expected and {job['image'] for job in jobs} == expected.keys(), 'different W images')
    return {'w-images/' + name + '.hsaco': name for name in expected}


def gate(plan, jobs, evidence):
    git('merge-base', '--is-ancestor', B24, B29)
    git('merge-base', '--is-ancestor', B29, BURST)
    commands, prior, when = sealed(B29, 'graph/burst11/wh-gate.json')
    schedule(plan, commands, 'gate')
    require(stamp(evidence['registered']) <= when <= venue.committed(B29), 'gate chronology')
    trial, _, _ = sealed(B24, 'graph/burst11/d25-timed.json')
    raw = supply.blob(B29, 'graph/burst11/w-images.json')
    report = parse(raw)
    require(report['script'] == sha(supply.blob(B29, 'tools/burst11/w_images.py')), 'image builder drift')
    expected = images(parse(verified(support.SUPPORT, forecast.WIRE)), report, jobs)
    expected.update({'jobs/w-images/images.json': sha(raw), 'jobs/d25-timed/receipt.json': venue.RECEIPT,
                     'stage/w-jobs.json': heldout.JOBS, 'stage/w_panel.py': sha(supply.blob(B29, 'tools/burst11/w_panel.py'))})
    require(commands['files'] == {**trial['files'], **expected} and
            commands['files']['stage/w.py'] == sha(supply.blob(B29, 'tools/burst11/w.py')) and
            commands['worker_sha256'] == trial['worker_sha256'] == sha(supply.blob(B29, 'orchestration/slurm_worker.py')),
            'not the qualified worker, kit or images')
    evidence.update(gate=prior, images_sha256=sha(raw), worker_sha256=commands['worker_sha256'])
    return commands


def preflight():
    plan, jobs, proofs = registered()
    prices, edit, evidence = witnessed(plan, jobs)
    commands = gate(plan, jobs, evidence)
    return Inputs(plan, jobs, proofs, prices, edit, commands, evidence)


if __name__ == '__main__':
    print('W public preflight, not timing authority:', sha(encode(preflight().evidence)))
