#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.predicates [--write --ledger]."""

import argparse
from collections import Counter

import yaml

from ga3_10.roster import blob
from graph_origami.evidence import ROOT, git, parse, require, sha, unique, verified
from perfwave9 import inventory
from perfwave9.panel import compact, save, uid_number
from tcov11 import admit, census, dense


E75 = 'aab5345a0e8'
EDIT = ROOT / 'graph/edits/codex-tcov11-l12-refused.json'
AXES = {'Free0SizeMultiple': (0, 0, 'AssertFree0ElementMultiple'),
        'Free1SizeMultiple': (1, 0, 'AssertFree1ElementMultiple'),
        'BoundSizeMultiple': (3, -1, 'AssertSummationElementMultiple')}


def multiples(predicates, state):
    rules = {}
    for predicate in predicates:
        name = predicate['type']
        if 'Multiple' not in name:
            continue
        require(name in AXES and name not in rules and predicate['index'] == AXES[name][1]
                and isinstance(predicate['value'], int) and predicate['value'] > 0, 'unknown dimension multiple')
        rules[name] = predicate['value']
    require(all(rules.get(name, 1) == state.get(field, 1) for name, (_, _, field) in AXES.items()),
            'different source and serialized assertion')
    return rules


def violations(shape, rules):
    return {name: dict(value=shape[AXES[name][0]], multiple=multiple, remainder=shape[AXES[name][0]] % multiple)
            for name, multiple in rules.items() if shape[AXES[name][0]] % multiple}


def rules_for(job, header, items):
    raw = (census.prior.BASE / header['path']).read_bytes()
    document = yaml.load(raw, Loader=yaml.CSafeLoader)
    problem = document['ProblemType']
    require(problem['OperationType'] == 'GEMM' and problem['NumIndicesC'] == 3 and problem['IndicesFree'] == [0, 1]
            and problem['IndicesSummation'] == [3] and set(problem['IndexAssignmentsA']) == {0, 2, 3}
            and set(problem['IndexAssignmentsB']) == {1, 2, 3}, 'outside the three-axis GEMM guard')
    states = unique((entry['SolutionUID'], document['DefaultSolution'] | entry) for entry in document['Solutions'])
    table = inventory.read(job[1] / (job[2] + '.dat.zlib'))
    rules = {}
    for solution in table['solutions']:
        index = solution['index']
        kernel = items[index]
        uid = kernel['recipe']['uid']
        require(index not in rules and solution['solutionUid'] == uid_number(uid) and
                solution['libraryLogicIndex'] == kernel['logic_index'] == states[uid]['SolutionIndex'] and
                solution['problemPredicate']['type'] == 'And', 'unbound assertion')
        rules[index] = multiples(solution['problemPredicate']['value'], states[uid])
    require(rules.keys() == items.keys() and len(states) == len(items), 'incomplete dimension rules')
    return rules


def audit_extension(name, blocked=None):
    files, faults, totals = {}, [], Counter()
    for job in dense.tables(sorted(dense.groups(name))):
        header, items, choices = dense.load(job)
        rules = rules_for(job, header, items)
        path = header['path']
        counts = Counter()
        for shape, index in choices:
            bad = violations(shape, rules[index])
            counts.update(bad.keys())
            if not bad:
                continue
            kernel = items[index]
            fault = dict(file=path, index=index, uid=kernel['recipe']['uid'], shape=shape, faults=bad)
            if blocked is not None:
                fault['previously_eligible'] = (not dense.schedule(kernel, blocked)
                                                and dense.candidate(shape, kernel, blocked)[0] == 'eligible')
            faults.append(fault)
        require(path not in files, 'duplicate audit table')
        files[path] = dict(source=header['source'], table=header['table'], rules_sha256=sha(compact(rules)),
                           solutions=len(items), keys=len(choices), violations=counts)
        totals.update(files=1, solutions=len(items), keys=len(choices))
    totals['illegal'] = len(faults)
    return dict(files=files, faults=faults, totals=totals)


def check_clean(name):
    require(name in ('x4m', 'x4p'), 'not a prospective mixed or plain draw')
    audit = audit_extension(name)
    require(not audit['faults'], 'problem predicate refusal: do not register or price this release')
    return sha(compact(audit))


def binding(frame, refusal, faults):
    registered = unique(((row['logic_file'], row['index'], row['uid'],
                          tuple(row['cell'][field] for field in ('M', 'N', 'batch', 'K'))), row) for row in frame['rows'])
    cases = {row['id'] for row in frame['rows']}
    rejected = refusal['rejections']
    done = [case for batch in refusal['batches'].values() for case in batch['completed']]
    require(len(done) == len(set(done)) and not set(done).intersection(rejected) and
            set(done) | rejected.keys() <= cases and len(cases) == len(registered), 'inconsistent refusal roster')
    violations_by_case = {}
    for fault in faults:
        key = fault['file'], fault['index'], fault['uid'], tuple(fault['shape'])
        if key not in registered:
            continue
        row = registered[key]
        case = row['id']
        require(fault['previously_eligible'] and case not in done, 'violation is not a live negative')
        if case in rejected:
            refusal_row = rejected[case]
            require(refusal_row['expected'] == {field: row[field] for field in ('index', 'problem', 'symbol', 'uid')}
                    and refusal_row['release'] == row['release'] and refusal_row['pick']['arm'] == 'S'
                    and refusal_row['pick']['index'] != row['index'] and refusal_row['reason'] == 'REJECT incumbent mismatch',
                    'wrong refusal identity')
        violations_by_case[case] = dict(fault, live=case in rejected)
    require(rejected and rejected.keys() <= violations_by_case.keys(), 'unexplained incumbent mismatch')
    return dict(registered=len(cases), completed=len(done), rejections=rejected, illegal=violations_by_case,
                unreached=len(cases) - len(done) - len(rejected), timed_slots=refusal['timed_slots'])


def diagnose():
    evaluator = git('rev-parse', E75)
    git('merge-base', '--is-ancestor', evaluator, 'origin/pt/codex-eval11')
    raw = {name: blob('graph/eval11/l12-' + name + '.json', evaluator) for name in ('plan', 'jobs', 'refusal')}
    frame, jobs, refusal = map(parse, raw.values())
    registration = jobs['registration']
    require(frame['cohort'] == refusal['panel'] == 'L12' and not refusal['timed_slots'] and
            sha(raw['plan']) == refusal['plan_sha256'] == jobs['plan_sha256'] and sha(raw['jobs']) == refusal['jobs_sha256']
            and raw['plan'] == blob('graph/eval11/l12-plan.json', registration)
            and raw['jobs'] == blob('graph/eval11/l12-jobs.json', refusal['pin']), 'wrong L12 material')
    blocked = admit.joint(frame['history'], dict(registration=registration, builder=frame['cover_revision'], cohort='L12'))
    reports = {name: audit_extension(name, blocked if name == 'x4e' else None) for name in dense.TARGETS}
    faults = reports['x4e']['faults']
    measured = binding(frame, refusal, faults)
    measured['previously_eligible'] = sum(item['previously_eligible'] for item in faults)
    prior = parse(verified(ROOT / 'graph/edits/codex-tcov11-x4e-interface.json', frame['cover_revision']))
    return dict(schema=prior['schema'], id=EDIT.stem, status='Refused at live top1; no forecast or latency observation',
                regime='E73 X4e Equality, protected split, same ExactLogic and live incumbent required',
                ops=[dict(op='require serialized free and bound multiples before registration and before pricing'),
                     dict(op='refuse the entire panel on any live top1 identity mismatch; retain all exposures')],
                nodes=['EXACT_KEY', 'PROBLEM_PREDICATE', 'INCUMBENT', 'GSU'],
                edges=['req:EXACT_KEY->PROBLEM_PREDICATE', 'req:PROBLEM_PREDICATE->INCUMBENT', 'req:INCUMBENT->GSU'],
                graph_path='Exact key -> solution predicate -> live top1 agreement -> protected split or refusal',
                structural_changes=[], predicted_delta=None, measured_delta=None, correctness=measured,
                evidence=dict(registration=registration, evaluator=evaluator, alias_closure=frame['history']['closure_sha256'],
                              **{key: sha(value) for key, value in raw.items()}), extensions=reports,
                units='Post-refusal diagnosis, not prospective performance evidence. Only the two live negatives were seen; '
                      'other illegal rows are static assertions. No replacement or sample salvaged.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = diagnose()
    save(EDIT, compact(result), args.write)
    print(sha(compact(result)), {key: record['totals'] for key, record in result['extensions'].items()})
    print('illegal in old supply', result['correctness']['previously_eligible'], 'registered',
          len(result['correctness']['illegal']))
    if args.ledger:
        census.ledger('l12-refused', EDIT, result['status'], registration=result['evidence']['registration'],
                      timed=0, rejected=len(result['correctness']['rejections']), illegal=len(result['correctness']['illegal']))
