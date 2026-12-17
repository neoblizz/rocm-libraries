#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.workspace [--write] (host predicates; no device)."""

import argparse

from codex_review_library import read as deserialize
from graph_origami.evidence import ROOT, encode, publish, require, sha, unique, verified
from splitx.audit import initial_gate
from splitx.protocol import DATA, INITIAL, PLAN, allocation, plan, uid_number
from splitx.register import BASE, EDITS, LIB, LOCAL, graph_record


DENSE_LIMIT = 128 * 2**20
ARTIFACT = EDITS / 'codex-splitx-support.json'
PREDICATE = 'projects/hipblaslt/tensilelite/include/Tensile/ContractionTaskPredicates.hpp'
TASK = dict(type='And', value=[dict(type='WorkspaceCheck'), dict(type='LaunchLimits')])


def workspace(row, budget):
    cell = row['cell']
    require(cell['batch'] == 1 and row['parts'] in (2, 4), 'not a registered split')
    logical = 4 * row['parts'] * cell['M'] * cell['N']
    capacity = allocation(row)
    require(logical == row['workspace'] <= capacity, 'bad payload or tile count')
    return dict(partial_store_bytes=logical, post_read_bytes=logical, allocation_bytes=capacity,
                within_gsu_limit=logical <= DENSE_LIMIT, within_budget=capacity <= budget)


def compiled(arch, panel):
    name, = [key for key in panel['images'] if '_Contraction_' in key and key.endswith('.dat.zlib')]
    path = (LIB if arch == LOCAL else DATA / arch) / name
    require(sha(path.read_bytes()) == panel['images'][name], 'wrong compiled table')
    entries = unique((entry['index'], entry) for entry in deserialize(path)['solutions'])
    for uid, kernel in panel['kernels'].items():
        entry = entries[kernel['recipe']['index']]
        require(entry['solutionUid'] == uid_number(uid) and entry['taskPredicate'] == TASK
                and sha(encode(entry['sizeMapping'])) == kernel['mapping_sha256']
                and entry['sizeMapping']['workspaceSizePerElemC'] == 4
                and entry['sizeMapping']['globalAccumulation'] == 2, 'wrong predicate or accumulation')
    return panel['images'][name]


def document():
    frame = plan()
    original = initial_gate(frame)
    tables = {arch: compiled(arch, panel) for arch, panel in frame['panels'].items()}
    evidence = {'graph/splitx/plan.json': PLAN, 'graph/splitx/initial.json': INITIAL,
                PREDICATE: sha(verified(ROOT.parent / PREDICATE, BASE))}
    rows = []
    for row in frame['rows']:
        case = row['id']
        sizes = workspace(row, frame['limit'])
        passes = sizes['within_gsu_limit'] and sizes['within_budget']
        status = original['refused'].get(case, 'pass' if case in original['passed'] else 'not-attempted')
        require(passes == (status != 'support-status-3'), 'workspace predicate does not separate the four refusals')
        rows.append({key: row[key] for key in ('id', 'arch', 'uid', 'index', 'stratum', 'parts')} | sizes |
                    dict(initial=status, workspace_eligible=passes, predicted_delta_pct=None, measured_delta_pct=None))
    record = graph_record('support', evidence, rows)
    record['nodes'].append('WORKSPACE')
    record['edges'].insert(0, 'req:SummationSplit->WORKSPACE')
    record.update(source_revision=BASE, tables=tables, task_predicate=TASK,
                  limits_bytes=dict(logical=DENSE_LIMIT, capacity=frame['limit']),
                  requirement='For g>1, GA2 FP32: 4*g*M*N <= logical AND 4*g*T*MT0*MT1 <= capacity',
                  traffic='8*g*M*N partial payload bytes (not HBM bytes); padding adds zero logical traffic',
                  scope='WorkspaceCheck only; necessary, not sufficient. No dispatch or new price.')
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    publish(ARTIFACT, encode(document()), parser.parse_args().write)
