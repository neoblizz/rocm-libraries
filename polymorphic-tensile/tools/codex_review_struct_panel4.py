#!/usr/bin/env python3
"""Usage: codex_review_struct_panel4.py STRUCT_REV [--guards] — CPU panel, release and direct recovery checks."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import prod
from pathlib import Path
import subprocess
import sys

from codex_review_cross4 import read
from codex_review_d0build4 import BASE, V2
from codex_review_efreeze4 import LEDGER, MODEL
from codex_review_eguard4 import damaged
from codex_review_fill_guard4 import snapshot
from codex_review_holdout4 import LOCK, SPLIT
from codex_review_id4 import near, timeline
from codex_review_identity4 import LIBRARY
from codex_review_mag import digest
from codex_review_pub4 import STRUCT_BASE, published
from codex_review_queue import ceildiv, require
from codex_review_r2pins import metadata
from codex_review_struct4 import GROUPS, ID, REGISTRY, RESERVED, TEST, pool, reservations
from codex_review_structure4 import graphs, invoke, verify


MAG = '34a55cd11db'
STALE = '3bf087d08f2'
REGISTER = '29b3a5e09e4'
RESTORE = '0cb92e8c984'
PANEL = 'graph/codex-struct/panel.json'
PLAN = 'tools/codex_struct/panel.py'
TOPOLOGY = 'graph/edits/codex-struct-topology.json'
PANEL_SHA = 'd9032db5a5a253497b242177e043d431d6e5779d3bd6f2e4b028037f026c2e8d'
DESIGN = (10555, 10591)
GRID = 'perf:GRID_FILL->TIME'


def registration(source):
    timeline(source, ((REGISTER, (PANEL,)), (RESTORE, (TOPOLOGY,))), start=RESERVED)
    require(digest(source, PANEL) == PANEL_SHA and source.text(PLAN) == published('codex-struct', REGISTER).text(PLAN),
            'unregistered panel')
    panel = read(source, PANEL)
    near(panel, dict(schema='codex-struct/panel/1'))
    pins = {row['index']: row for row in panel['pins']}
    cases = {row['name']: row for row in panel['cases']}
    require(tuple(pins) == ID + TEST + DESIGN and len(panel['pins']) == 15 and
            len(cases) == len(panel['cases']) == 30, 'duplicate or missing ID')
    return pins, cases, panel['exclusion']


def release(pins, directory):
    records = metadata(directory, set(pins))
    for index, entry in records.items():
        params = entry['sizeMapping']
        near(entry['problemType'], dict(transA=True, transB=False, **{key + 'Type': 'Half' for key in 'abcd'}))
        near(params, dict(globalSplitU=1, globalSplitUCoalesced=False, globalSplitUWorkGroupMappingRoundRobin=False,
                          globalAccumulation=2, workGroupMapping=8, staggerU=32, workspaceSizePerElemC=4,
                          WavefrontSize=32, workAssignment='StaticGrid'))
        require(prod(params['workGroup']) == 32 * params['waveNum'], 'workgroup size')
        near(pins[index], dict(index=index, uid=str(entry['solutionUid']),
                               symbol_sha256=sha256(entry['kernelName'].encode()).hexdigest(),
                               height=params['macroTile'][0], width=params['macroTile'][1], step=params['depthU'],
                               waves=params['waveNum'], occupancy=params['CUOccupancy'], mapping=params['staggerUMapping'],
                               shift=params['staggerStrideShift'], prefetch=params['PrefetchGlobalRead']))
    for keys in (('height', 'width', 'step'), ('uid',), ('symbol_sha256',)):
        require(len({tuple(row[key] for key in keys) for row in pins.values()}) == 15, ('alias', keys))
    print('release: 15 distinct reverse bindings, symbols and tiles; f16 TN, WGM8, SU32, GA2')


def problem(case):
    return ('gfx1201', *[str(case[key]) for key in ('rows', 'cols', 'depth')], '1')


def exclude(source, cases, expected, directory):
    mag = published('graph-mag-2', MAG)
    base = published('codex-struct', STRUCT_BASE)
    near(expected['inputs'], {MAG + ':' + REGISTRY: digest(mag, REGISTRY), MAG + ':' + SPLIT: LOCK,
                              STRUCT_BASE + ':' + LEDGER: digest(base, LEDGER)})
    query = {problem(row) for row in cases.values() if row['role'] != 'design'}
    require(len(query) == 25 and len({problem(row) for row in cases.values()}) == 30, 'shape reuse')
    rows = pool(mag)
    reservations(source, rows, directory)
    labels = {label: key for key, label in GROUPS.items()} | {'E': 'E'}
    frames = defaultdict(list)
    for row in rows:
        if row.problem[0] == 'gfx1201':
            frames[labels[row.group]].append((row.problem, not row.identity.pin))
    for row in base.csv(LEDGER).values():
        if row['arch'] == 'gfx1201':
            key = tuple(row[field] for field in ('arch', 'M', 'N', 'K', 'batch'))
            frames['whole_previous_ledger'].append((key, not row['solution'].isdigit()))
    require(len(frames['whole_previous_ledger']) == 863 and frames.keys() == expected['gfx1201'].keys(), 'frame')
    for label, group in frames.items():
        hits = {key for key, _ in group} & query
        count = sum(bool(missing) for _, missing in group)
        near(expected['gfx1201'][label], dict(rows=len(group), unknown_index=count, problem_hits=[]))
        require(not hits, ('previously observed shape', label, hits))
        print(label, 'rows, distinct problems, unknown pin, overlaps', len(group), len({key for key, _ in group}),
              count, len(hits))


def cell(row, pin):
    return dict(M=row['rows'], N=row['cols'], K=row['depth'], batch=1, arch='gfx1201', dtype='f16', bpe_d=2,
                transA='T', transB='N', layoutA='natural', WGM=8, MT0=pin['height'], MT1=pin['width'], DU=pin['step'],
                PGR=pin['prefetch'], occupancy=pin['occupancy'], resident_wg=pin['occupancy'] * 32,
                wg_waves=pin['waves'], SU=32, shift=pin['shift'], mapping=pin['mapping'],
                GSU=1, GSUC=0, GSUWGMRR=0, GA=2)


def geometry(pins, cases):
    report = defaultdict(list)
    for label, row in cases.items():
        pin, parts = pins[row['index']], row['parts']
        index = row['index']
        role = 'design' if index in DESIGN else 'id' if index in ID else 'test'
        require(row['role'] == role and row['depth'] % (pin['step'] * parts) == 0, label)
        if role != 'design':
            require(row['rows'] % pin['height'] == row['cols'] % pin['width'] == 0, 'partial tile')
        across, down = ceildiv(row['rows'], pin['height']), ceildiv(row['cols'], pin['width'])
        groups = across * down
        family = 'cap' if parts == 1 else 'under' if groups < 64 else 'full'
        require(row['family'] == family and pin['mapping'] == int(parts == 1), 'regime')
        if family == 'cap':
            require(down == 2 and across >= 32 and pin['shift'] == 2, 'not two N tiles with M fan-out')
        report[role, family].append((groups, parts, index))
    require({key: len(group) for key, group in report.items()} == {
        ('design', 'cap'): 3, ('design', 'under'): 2, ('id', 'cap'): 1, ('id', 'under'): 1, ('id', 'full'): 1,
        ('test', 'cap'): 6, ('test', 'under'): 10, ('test', 'full'): 6}, 'cohort drift')
    for key, group in report.items():
        print(*key, 'groups/parts', dict(Counter((groups, parts) for groups, parts, _ in group)), 'pins',
              dict(Counter(pin for _, _, pin in group)))
    for pair in ('K1', 'K2', 'K3'):
        short, long = [cases[pair + suffix] for suffix in 'sl']
        require(short['depth'] < long['depth'] and short | {'depth': long['depth'], 'name': long['name']} == long,
                ('not a matched K pair', pair))
    shared = set.intersection(*({item[2] for item in report['test', family]} for family in ('under', 'full')))
    print('test under/full shared pins', sorted(shared))


def controls(source, cases, pins):
    previous, mag = [published('graph-mag-2', rev) for rev in (STALE, MAG)]
    record = read(source, TOPOLOGY)
    near(record, dict(schema='codex-struct/topology/1', stale=previous.rev, repaired=mag.rev, measured_delta=None,
                      panel_sha256=PANEL_SHA, stale_sha256=digest(previous, V2)))
    require(record['predictions'].keys() == cases.keys() and
            all(digest(mag, path) == value for path, value in record['inputs'].items()), 'source coverage')
    with graphs(mag) as (model, _, current, _, rebuilt):
        path = Path(model.GRAPH_DIR) / 'stale.json'
        path.write_text(previous.text(V2))
        stale = model.Graph(path, model.V1_PATH)
        require(rebuilt.v2 == current.v2 and BASE in record['inputs'], 'stale rebuild')
        costs = {key: item['value'] for key, item in model.PRIOR_CONSTANTS.items()}
        costs.update(read(mag, MODEL)['p3_constants'])
        known = {edge['id'] for edge in current.v2['edges']}
        old = {edge['id'] for edge in stale.v2['edges']}
        require(old < known and GRID in known - old and len(known - old) == 6 and
                record['added_edges'] == sorted(known - old), 'missing edge delta')
        moved, counts = [], Counter()
        for label, row in cases.items():
            cap = row['family'] == 'cap'
            trigger = 'add_node(USO,mode=2)' if cap else 'add_node(USO,mode=1)'
            change = 'set(StaggerU=2)' if cap else f"add_node(SummationSplit,g={row['parts']},GSUC=0,GA=2)"
            base = cell(row, pins[row['index']])
            extent = 1 << min(5, (base['K'] // (base['DU'] << base['shift'])).bit_length() - 1)
            near(model.mechanism_state(base), dict(SU_eff=extent))
            require(model.e1_start_count(base) == (2 if cap else None), 'E1 guard')
            saved = record['predictions'][label]
            near(saved, dict(index=row['index'], role=row['role'], problem=list(map(int, problem(row)[1:])),
                             reference=trigger, edit=change))
            for name, graph in (('stale', stale), ('published', current)):
                ref = invoke(model, graph, costs, base, trigger)
                edited = invoke(model, graph, costs, base, trigger + ';' + change)
                direct = invoke(model, graph, costs, ref['edited'], change)
                for result in (ref, edited, direct):
                    verify(result, old if name == 'stale' else known)
                    require(not result['refusals'] and not result['structured']['partial'], 'refused or incomplete')
                near(ref['edited'], dict(mapping=0, SU=32 if cap else 0, shift=2 if cap else 0, GSU=1))
                near(edited['edited'], dict(mapping=0, SU=2 if cap else 0, shift=2 if cap else 0, GSU=row['parts']))
                near(model.mechanism_state(ref['edited']), dict(SU_eff=32 if cap else 0, S_stagger=32 if cap else 1))
                near(model.mechanism_state(edited['edited']), dict(SU_eff=2 if cap else 0, S_stagger=2 if cap else 1))
                relative = 100 * ((100 + edited['delta_pct']) / (100 + ref['delta_pct']) - 1)
                near(direct['delta_pct'], relative)
                near(saved[name], dict(edit_pct=edited['delta_pct'], reference_pct=ref['delta_pct'], recovery_pct=relative,
                                       cuts=sorted(edited['cut_terms']), fill=GRID in edited['structured']['mechanism_edge_ids']))
            newer, older = saved['published'], saved['stale']
            near(newer['reference_pct'], older['reference_pct'])
            near(saved['change_pp'], newer['edit_pct'] - older['edit_pct'])
            require(not newer['cuts'] and (saved['change_pp'] != 0) == (row['family'] == 'under'), 'fill locality')
            if saved['change_pp']:
                moved.append(label)
            counts[row['role'], extent] += 1
        print('effective shipped SU', dict(counts), 'GRID_FILL changes', moved)
        print('D4 edit vs shipped, reference vs shipped, recovery vs reference',
              *(record['predictions']['D4']['published'][field] for field in ('edit_pct', 'reference_pct', 'recovery_pct')))
    return record['predictions']


def mutations(source):
    text = source.text(PANEL)
    for field, value in [('uid', ''), ('uid', '366143595504560442'), ('symbol_sha256', 'a' * 64), ('index', 10450),
                         ('occupancy', 0), ('shift', 1), ('step', 0), ('waves', False)]:
        document = read(source, PANEL)
        document['pins'][0][field] = value
        yield field + '=' + str(value)[:18], (json.dumps(document, indent=2) + '\n').encode()
    yield 'shape', text.replace('"rows": 9216', '"rows": 4608', 1).encode()
    yield 'partial', text[:-3].encode()
    yield 'duplicate', text.replace('"shift": 2,', '"shift": 1, "shift": 2,', 1).encode()
    yield 'nonfinite', text.replace('"waves": 4,', '"waves": NaN,', 1).encode()


RELEASE_MODULES = ('feature_enable_p2', 'feature_enable', 'streamk_corpus', 'logic_param_stats',
                   'codex_struct/panel', 'codex_struct/topology', 'codex_mech_local', 'codex_mech', 'codex_graph2_probe',
                   'codex_graph2', 'codex_graph2_freeze', 'codex_graph_model', 'codex_graph_schema', 'codex_graph_evidence',
                   *('codex_review_' + name for name in 'r2pins library fp8 corefolds window overlay guard phase3 queue '
                     'coreclosure graphrows sk4 evidence remote column'.split()))


def guards(source):
    with snapshot(source, (PANEL, TOPOLOGY), RELEASE_MODULES) as (root, env):
        env.pop('PYTHONPATH', None)
        commands = {'git-tables': [PLAN], 'release': [PLAN, '--release'], 'forecast': ['tools/codex_struct/topology.py']}
        def run(name, positive=False):
            proc = subprocess.run([sys.executable, '-B', *commands[name]], env=env, cwd=root,
                                  capture_output=True, timeout=50)
            if positive or proc.returncode == 0:
                target = TOPOLOGY if name == 'forecast' else PANEL
                require(not proc.returncode and sha256((root / target).read_bytes()).hexdigest().encode() in proc.stdout,
                        (name, 'control failure', proc.stderr.splitlines()[-1:]))
                return True
            require(b'Error:' in proc.stderr and b'ModuleNotFoundError:' not in proc.stderr, 'not an input refusal')
            return False
        for name in commands:
            run(name, True)
        accepted = {name: [] for name in commands}
        variants = list(mutations(source))
        for label, raw in variants:
            with damaged(root, {PANEL: raw}):
                for name in commands:
                    if run(name):
                        accepted[name].append(label)
        for name in commands:
            run(name, True)
            print(name, 'admitted', len(accepted[name]), 'of', len(variants), accepted[name])
        require(not accepted['forecast'] and not accepted['release'], 'changed release or forecast evidence accepted')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--guards', action='store_true', help='exercise CPU-only peer checkers in isolated copies')
    parser.add_argument('--library', type=Path, default=LIBRARY, help='metadata for independent checks; native uses own release')
    options = parser.parse_args()
    target = published('codex-struct', options.revision)
    bindings, roster, exclusion = registration(target)
    release(bindings, options.library)
    exclude(target, roster, exclusion, options.library)
    geometry(bindings, roster)
    controls(target, roster, bindings)
    if options.guards:
        guards(target)
