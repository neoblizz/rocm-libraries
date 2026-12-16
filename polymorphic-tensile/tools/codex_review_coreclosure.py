#!/usr/bin/env python3
"""Usage: codex_review_coreclosure.py TRUSTED_REV [--extended]. Fixed CPU closure and address counterexamples."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_review_corefolds import load
from codex_review_graphrows import Snapshot
from codex_review_library import unique
from codex_review_queue import require


GATE = dict(arch='gfx1201', M=14336, N=128, K=4096, dtype='f16', transA='T', transB='N', MT0=64, MT1=128,
            DU=64, SU=32, shift=1, mapping=0, PGR=2, WGM=8, GSU=1, batch=1)
SERIAL = dict(GATE, M=1024, N=512, MT1=64, DU=128, dtype='fp8', mapping=3)
TRIGGER = 'add_node(USO,mode=1)'
COLUMN = 'add_node(USO,mode=2)'


def assignments(model, cell, source):
    result, _, errors = model.apply_edit(cell, model.parse_edit(source))
    require(not errors, (source, errors))
    return result


def effective(cell):
    return tuple(cell.get(key, 0) for key in ('uso', 'SU', 'mapping', 'shift'))


def paths(snapshot, model, folder):
    base = dict(GATE, mapping=1)
    full = assignments(model, base, TRIGGER)
    col = assignments(model, base, COLUMN)
    require(effective(full) == (1, 0, 0, 0) and effective(col) == (2, 32, 0, 1), 'USO positive')
    for operation in ('remove_node(USO)', COLUMN):
        try:
            together = assignments(model, base, TRIGGER + ';' + operation)
        except ValueError as error:
            if 'contradictory assignments in one edit:' in str(error):
                together = base if operation.startswith('remove') else col
            else:
                require(operation == COLUMN and 'twice' in str(error), str(error))
                together = col
        separate = assignments(model, full, operation)
        require(effective(together) == effective(base if operation.startswith('remove') else col), 'batch closure')
        yield 'staged ' + operation, effective(separate), effective(together)
    graph = json.loads(snapshot.text('graph/graph-v2.json'), object_pairs_hook=unique)
    edited = dict(graph, edges=[edge for edge in graph['edges'] if edge['id'] != 'clamp:USO1->StaggerU'])
    require(len(edited['edges']) + 1 == len(graph['edges']), 'missing clamp fixture')
    observed = []
    for name, payload in [('normal', graph), ('cut', edited)]:
        path = folder / (name + '.json')
        path.write_text(json.dumps(payload))
        try:
            exported = model.Graph(v2_path=str(path), with_v1=False)
            result = model.predict(base, model.parse_edit(TRIGGER), model.load_constants(None), graph=exported)
            observed.append((effective(result['edited']), result['delta_pct'], result['closure']))
        except ValueError:
            require(name == 'cut', 'uncut graph rejected')
            observed.append(None)
    require(observed[0][0] == effective(full), 'full graph')
    yield 'exported clamp deletion has effect or is refused', observed[0] != observed[1], True
    for request in ('add_node(USO,mode=9)', 'add_node(USO,mode=1,mode=2)',
                    'rewire_edge(UnknownDriver,UnknownTarget)', 'set(StagggerU=0)'):
        try:
            result = model.predict(base, model.parse_edit(request), model.load_constants(None))
            rejected = bool(result.get('refusals') or result.get('error') or result.get('delta_pct') is None)
        except (KeyError, ValueError):
            rejected = True
        yield 'refuse ' + request, rejected, True
    try:
        allowed = model.requirement_ok(base, 'not_a_clause')
    except ValueError:
        allowed = False
    yield 'unknown correctness clause admitted', allowed, False
    state, _, rejects = model.apply_edit(dict(GATE, TPS='DP', GSU=7), model.parse_edit('add_node(WorkQueueStealing)'))
    yield 'steal forces Stream-K and split clamp or refuses', bool(rejects) or (state.get('TPS'), state['GSU']) == ('SK', 1), True


def correlated(layout, active):
    height, width, depth = GATE['M'], GATE['MT0'], GATE['K']
    period, grain = 4096, 256
    centers = set()
    for tile in range(height // width):
        offset = tile * (width * depth * 2 + (grain if layout else 0))
        stagger = ((tile & 31) if active else 0) * (1 << GATE['shift']) * GATE['DU'] * 2
        require(depth * 2 % period == 0 and GATE['DU'] * 2 <= grain, 'single-class row')
        require((offset + stagger) % grain == 0, 'alignment')
        centers.add((offset + stagger) % period // grain)
    return len(centers)


def extended(model):
    for edit in ('add_node(USO,mdoe=2)', 'set(StaggerU=3)'):
        try:
            _, _, errors = model.apply_edit(GATE, model.parse_edit(edit))
            refused = bool(errors)
        except ValueError:
            refused = True
        yield 'invalid ' + edit, refused, True
    for edit in ('set(DepthU=256)', 'set(GlobalSplitU=4)'):
        probe = dict(GATE, SU_eff_override=32)
        actual = assignments(model, probe, edit)
        fresh = assignments(model, GATE, edit)
        expected = model.mechanism_state(fresh, model.load_constants(None))['SU_eff']
        require(expected == 8, (edit, 'fresh clamp'))
        yield 'effective restoration ' + edit, model.mechanism_state(actual, model.load_constants(None))['SU_eff'], expected
    queue, static = 'add_node(WorkQueueStealing)', 'add_node(StreamK,WA=static)'
    for edit in (queue + ';' + static, static + ';' + queue):
        try:
            cell, _, refusals = model.apply_edit(GATE, model.parse_edit(edit))
            ready = bool(refusals) or (cell['TPS'], cell['WA'], cell['WQS']) == ('SK', 'queue', 1)
        except ValueError:
            ready = True
        yield 'stealing assignment or refusal ' + edit, ready, True


def classes(model):
    priors = model.load_constants(None)
    def state(cell):
        return model.mechanism_state(cell, priors)
    for layout, active in [(False, True), (True, False), (True, True)]:
        case = dict(GATE, SU=32 if active else 0, layoutA='PanelPitchA' if layout else 'natural', panel_pitch=256)
        result = state(case)
        require((result['P'], result['C']) == (4096, 16), 'model phase constants')
        yield f'panel={layout} stagger={active} joint A phases', result['D_g'], correlated(layout, active)
    serial = state(SERIAL)
    require((serial['tiles0'], serial['tiles1'], serial['SU_eff']) == (16, 8, 16), 'serial fixture')
    starts = [[(tile + 16 * column) & 15 for column in range(8)] for tile in range(16)]
    require(len({row[0] for row in starts}) == 16, 'serial M classes')
    yield 'serial start invariant along N', model.correctness(SERIAL)['COL_UNIFORM'], all(len(set(row)) == 1 for row in starts)
    for coalesced in (0, 1):
        case = dict(GATE, K=14336, SU=0, GSU=4, GSUC=coalesced, GA=2)
        offsets = [index * (56 if coalesced else 1) * case['DU'] for index in range(4)]
        expected = len({(offset * 2) % 4096 // 256 for offset in offsets})
        yield f'GSUC={coalesced} S_split', state(case)['S_split'], expected
        yield f'GSUC={coalesced} helper', model.split_phases(14336, 64, 4, coalesced, 2, 4096, 256, 16), expected
    override = dict(GATE, SU_eff_override=32)
    capped = assignments(model, override, 'set(StaggerU=2)')
    yield 'stale effective-count override after cap', state(capped)['SU_eff'], 2


def uniformity(model):
    prior = model.load_constants(None)
    failures = []
    for split, accumulation in [(1, 0), (4, 0), (4, 1), (4, 2), (4, None), (-1, 0), (4, 9)]:
        cell = dict(GATE, GSU=split)
        if accumulation is not None:
            cell['GA'] = accumulation
        expect = (split, accumulation) in ((1, 0), (4, 2))
        status = []
        for trigger, clause in [('remove_node(StaggerU)', 'both'), (TRIGGER, 'both'), (COLUMN, 'col')]:
            try:
                prediction = model.predict(cell, model.parse_edit(trigger), prior)
                changed = prediction['edited']
                approved = model.requirement_ok(changed, clause)
                repeatable = model.correctness(changed)['RUN_TO_RUN']
                options = model.compensate(cell, trigger, clause, k=prior, available=())['ranked']
                retained = any(item['edit'] == 'keep (trigger only)' for item in options)
                status.append((bool(prediction['refusals']), approved, repeatable, retained))
            except ValueError:
                retained = False
                status.append('rejected')
            if retained != expect:
                failures.append((split, accumulation, trigger))
        print('GSU, GA', split, accumulation, 'remove, policy 1, policy 2 (refused, requirement, repeat, ranked):', status)
    print('retention discrepancies vs fail-closed rule', len(failures), failures)
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--extended', action='store_true')
    parser.add_argument('--uniform', action='store_true', help='require resolved, non-atomic accumulation for USO claims')
    args = parser.parse_args()
    snapshot = Snapshot(args.revision)
    with TemporaryDirectory() as temporary, load(snapshot) as model:
        if args.uniform:
            return uniformity(model)
        trials = [*paths(snapshot, model, Path(temporary)), *classes(model)]
        if args.extended:
            trials.extend(extended(model))
    failures = 0
    for label, actual, expected in trials:
        mismatch = actual != expected
        failures += int(mismatch)
        print('FAIL' if mismatch else 'ok', label, actual, 'expected', expected)
    print(snapshot.rev[:11], failures, '/', len(trials), 'discrepancies')
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(main())
