#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m detaxis.gates axis|column DRIVER RAW_SHA [--write]."""

import argparse
from collections import Counter

from detaxis.acquire import checked
from detaxis.axis import AXES, EDGES, compare
from detaxis.packet import FIELDS
from detaxis.registry import OUT
from graph_origami.evidence import ROOT, encode, publish, require, sha, verified


def column_checks(rows, arms):
    strata, by_id = {}, {}
    for row in rows:
        name = row['layout'] + '/' + row['stratum']
        group = strata.setdefault(name, dict(registered=0, tested=0, off_cols=0, e1_rows=0, e1_cols=0))
        group['registered'] += 1
        by_id[row['id']] = group
    for arm in arms:
        group = by_id[arm['key']['id']]
        failed = arm['observed']['failed']
        if arm['arm'] == 'off':
            group['off_cols'] += int('cols' in failed)
        if arm['arm'] == 'e1':
            require(arm['prediction']['starts'] > 1 and arm['prediction']['preserved'] == ['cols'],
                    'outside column-mode registration')
            group['tested'] += 1
            group['e1_rows'] += int('rows' in failed)
            group['e1_cols'] += int('cols' in failed)
    return dict(strata=strata, accepted=all(group['registered'] == group['tested'] and not group['e1_cols']
                                            for group in strata.values()),
                discriminating=any(group['e1_rows'] for group in strata.values()))


def score(plan, results):
    require(results and [row['id'] for row in plan['rows']] == list(results), 'not the registered panel')
    arms, missing, failures = [], [], []
    counts, paired, discriminating = Counter(), Counter(), Counter()
    cells = {}
    for row in plan['rows']:
        record = results[row['id']]
        key = {field: row[field] for field in FIELDS}
        if record['refusal'] is not None:
            require(record['validation'] is None, 'partial refusal')
            missing.append(dict(key=key, reason=record['refusal'], receipt_sha256=record['receipt_sha256']))
            continue
        validation = record['validation']
        require(not validation['slots'] and validation['outputs'].keys() == row['predictions'].keys(),
                'timing or arm discrepancy')
        observed = {}
        for name, prediction in row['predictions'].items():
            outputs = validation['outputs'][name]
            outcome = compare(prediction, {axis: outputs[axis]['differences'] for axis in AXES})
            if outcome['violations']:
                failures.append(dict(id=row['id'], arm=name, axes=outcome['violations']))
            driver = prediction['driver'] if prediction['starts'] > 1 else 'single'
            if driver != 'single':
                cell = cells.setdefault(row['layout'] + '/' + driver, dict(tested=0, broke=0, natural=0,
                                                                             natural_broke=0))
                unprotected, = set(AXES) - set(prediction['preserved'])
                broke = int(unprotected in outcome['failed'])
                cell['tested'] += 1
                cell['broke'] += broke
                cell['natural'] += int(name == 'off')
                cell['natural_broke'] += int(name == 'off') * broke
                discriminating[driver] += broke
            failed = '+'.join(outcome['failed']) or 'neither'
            observed[name] = failed
            counts['/'.join((name, row['layout'], driver, failed))] += 1
            arms.append(dict(key=key, arm=name, layout=row['layout'], dtype=row['cell']['dtype'],
                             prediction=prediction, observed=outcome, identity=validation['identity'],
                             receipt_sha256=record['receipt_sha256']))
        if 'flip' in observed:
            paired[row['layout'] + '/' + observed['off'] + '->' + observed['flip']] += 1
    verdict = 'falsified' if failures else 'incomplete' if missing else 'passed'
    extra = dict(column=column_checks(plan['rows'], arms)) if plan.get('cohort') == 'column' else {}
    return dict(time=None, verdict=verdict, registered=len(results), tested=len(results) - len(missing),
                observed_arms=len(arms), protected_checks=sum(len(item['prediction']['preserved']) for item in arms),
                violations=failures, missing=missing, counts=dict(counts), paired=dict(paired),
                discrimination=cells, unprotected_breaks={driver: discriminating[driver] for driver in 'MN'},
                supports_mechanism=verdict == 'passed' and all(discriminating[driver] for driver in 'MN'),
                **extra), arms


def document(stage, driver, publication):
    plan, results = checked(stage, driver, publication)
    summary, arms = score(plan, results)
    edits = ['retain OFF', 'add_node(USO,mode=1)']
    nodes = ['USO', 'StaggerU', 'StaggerUMapping', 'SU_eff', 'K_START_SPREAD', 'ROW_UNIFORM', 'COL_UNIFORM']
    if stage == 'axis':
        edits.append('rewire StaggerUMapping: M <-> N (bit 29 on active OFF only)')
    else:
        edits.extend(['add_node(USO,mode=2)', 'set(StaggerU=$E1_SU) when E1 guard holds'])
    evidence = dict(panel=verified_control(stage, driver), plan_sha256=sha(encode(plan)),
                    driver=driver, publication=publication, path=f'graph/detaxis/{stage}-raw.json',
                    raw_sha256=sha(verified(OUT / f'{stage}-raw.json', publication)))
    return dict(schema='codex-detaxis/gates/1', edit_ops=edits, nodes=nodes, edges=EDGES,
                regime=f'gfx942 single batch static GSU=1; {stage} scoped ExactLogic incumbents',
                predicted_delta=dict(path=EDGES, time=None, bitwise='zero differences on each preserved axis'),
                measured_delta=summary, evidence=evidence, arms=arms)


def verified_control(stage, driver):
    from graph_origami.evidence import parse
    return parse(verified(OUT / f'control-{stage}.json', driver))['panel']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['axis', 'column'])
    parser.add_argument('driver')
    parser.add_argument('raw')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = document(args.stage, args.driver, args.raw)
    print(report['measured_delta'])
    publish(ROOT / f'graph/edits/codex-detaxis-{args.stage}.json', encode(report), args.write)
