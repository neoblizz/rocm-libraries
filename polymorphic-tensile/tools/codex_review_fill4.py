#!/usr/bin/env python3
"""Usage: codex_review_fill4.py MAG_REV MECH_REV [--library DIR] — M2 forecast checks and edge cuts, no outcomes."""

import argparse
from collections import Counter
from hashlib import sha256
import math
from pathlib import Path
import re

from codex_review_corebounds import features
from codex_review_corefolds import load
from codex_review_cross4 import read
from codex_review_graphrows import exact
from codex_review_holdout4 import holdout
from codex_review_id4 import near, timeline
from codex_review_identity4 import LIBRARY, geometry
from codex_review_library import encoded
from codex_review_mag import contrast, digest, dimensions, pair
from codex_review_mag_id import close
from codex_review_mall4 import FROZEN as M1
from codex_review_phase3 import keyed
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_r2pins import metadata
from codex_review_support4 import collisions, keys
from codex_review_tier3 import ARMS, PLAN as TRAIN, PROBE as OLD, action, problem, workspace
from codex_review_tierraw import PROVENANCE
from codex_review_transfer4 import FROZEN as MODEL, LOCK, PRICES, rdna


DESIGN = 'a203ffda77e'
EXPAND = 'd49194d85d3'
BIND = '368b0573440'
FREEZE = 'ad8d825786c'
PROJECTION = '5e8aad9d9e8'
COMPARISON = '3829472704d'
PLAN = 'data/graph_mag2_m2_set_gfx1201.csv'
PROBE = 'data/graph_mag2_m2_probe_gfx1201.csv'
CONSTANTS = 'graph/graph-mag2-fill-constants.json'
FROZEN = 'graph/edits/graph-mag2-m2-frozen.json'
PIN = 'beef742a68a906876a943d937944d04b8e2e150f1e2518018bc79cd2594f97bb'
MECH = 'graph/edits/codex-mech-cross-split.json'
COMPARE = 'graph/codex-mech/peer-split-design.json'
FORMS = ('nofill', 'fill_cu', 'fill_wgp')


def table(snapshot, path):
    return {key: row for (key,), row in keyed(snapshot.csv(path).values(), 'cell_id').items()}


def stage(target):
    early, more, source = (published('graph-mag-2', rev) for rev in (DESIGN, EXPAND, FREEZE))
    require(ancestor(early.rev, more.rev) and ancestor(more.rev, source.rev) and digest(target, FROZEN) == PIN,
            'M2 order or digest')
    timeline(target, ((BIND, (PROBE, CONSTANTS)), (FREEZE, (FROZEN,))), start=EXPAND)
    frozen, coeff = read(source, FROZEN), read(source, CONSTANTS)
    for record in frozen['inputs'].values():
        require(digest(source, record['path']) == record['sha256'], 'M2 source')
    original, plan, expanded = (table(snapshot, PLAN) for snapshot in (early, source, more))
    require(len(original) == 8 and len(plan) == 16 and list(plan.items())[:8] == list(original.items())
            and plan == expanded and source.text(PLAN) == target.text(PLAN), 'M2 extension')
    probes = table(source, PROBE)
    require(list(plan) == list(probes), 'probe order')
    _, held, _ = holdout(target)
    candidates = {key: row | dict(arch='gfx1201', dtype='f16', solution=row['pin']) for key, row in probes.items()}
    overlap = collisions(candidates, {mid: keys(row) for mid, row in held.items()})
    for key, row in probes.items():
        exact(row, complete=1, e_kernel=int(key in overlap), admitted=int(key not in overlap), prov=PROVENANCE,
              why='pin shares a kernel key with E' if key in overlap else '')
    kept = {key: probes[key] for key in plan if key not in overlap}
    require(len(kept) == 11 and list(kept) == [item['cell_id'] for item in frozen['cells']], 'M2 support')
    near(frozen, dict(primary='fill_wgp', edit=dict(measured_edits={name: action(parts) for name, parts in ARMS.items()})))
    near(coeff['inputs']['m1_flat_constants'], read(source, M1)['constants']['flat']['constants'])
    print('M2 probes/eligible/indices', len(plan), len(kept), len({item['pin'] for item in kept.values()}))
    return source, plan, probes, kept, frozen, coeff


def bindings(probes, library):
    records = metadata(library, {int(row['pin']) for row in probes.values()})
    require(len(records) == len({row['solutionUid'] for row in records.values()}), 'UID alias')
    for item in probes.values():
        record = records[int(item['pin'])]
        mapping, problem_type = record['sizeMapping'], record['problemType']
        require(problem_type['transA'] and not problem_type['transB'] and
                all(problem_type[operand + 'Type'] == 'Half' for operand in 'abcd'), 'TN f16')
        require(mapping['globalSplitU'] in (-1, 1) and not mapping['globalSplitUCoalesced'] and
                mapping['globalAccumulation'] == 2, 'not incumbent MSB')
        exact(item, pin=record['index'], kernel=record['kernelName'], uid=encoded(record['solutionUid']),
              occupancy=mapping['CUOccupancy'], PGR=mapping['PrefetchGlobalRead'], wgm=mapping['workGroupMapping'],
              su=mapping['staggerU'], shift=mapping['staggerStrideShift'], map=mapping['staggerUMapping'], **geometry(record))
        group, = re.findall(r'_WG(\d+)_(\d+)_(\d+)_', item['kernel'])
        require(list(map(int, group)) == mapping['workGroup'], 'WG symbol')
    return records


def cell(descriptor, probe):
    group, = re.findall(r'_WG(\d+)_(\d+)_(\d+)_', probe['kernel'])
    width, = re.findall(r'_WS(32|64)_', probe['kernel'])
    count, remainder = divmod(math.prod(map(int, group)), int(width))
    require(not remainder and count > 0, 'partial wave')
    return problem(descriptor, probe) | dict(wg_waves=count, resident_wg=32 * int(probe['occupancy']))


def fill(state, arm, params):
    ratio = state['rho'] / params['rho0']
    active = min(state['n_wg'], state['n_res_cap'])
    if params['fill_bw_frac'] == 0:
        return 0., 1., 1.
    compute = min(1., active / 64)
    if params['fill_wgp']:
        compute = min(1., active * min(1., arm['wg_waves'] / 4) / 32)
    memory = min(1., active * params['fill_bw_frac'] / 64)
    value = math.log(((ratio / memory)**4 + compute**-4) / (ratio**4 + 1)) / 4
    return value, compute, memory


def level(arm, state, params):
    ratio = state['rho'] / params['rho0']
    camping = params['kappa_camp'] * features(state)[0] / (1 + state['iters_per_wg'] / params['I0'])
    log_camp = math.log((1 + (ratio * (1 + camping))**4) / (1 + ratio**4)) / 4
    penalty, _, _ = fill(state, arm, params)
    split = state['g']
    value = log_camp + penalty
    if split > 1:
        clock = state['regime']['t_est_us']
        traffic = 2 * workspace(arm, split) / 640000 * params['reduce_eff']
        value += math.log1p(traffic / clock) + math.log1p(params['launch_us'] / clock)
        value += math.log1p(params['split_wg_cost'] * (split - 1))
    return value


def price(graph, arms, params):
    delta = level(*arms[1], params) - level(*arms[0], params)
    near(contrast(graph, arms, params), delta)
    return delta


def training(graph, source, settings, coeff):
    trials = coeff['inputs']['phase2_split_cells']
    require(digest(source, trials['path']) == trials['sha256'], 'training frame')
    plan, probes = table(source, TRAIN), table(source, OLD)
    kept = [row for row in source.csv(trials['path']).values() if row['retained'] == '1']
    require(len(kept) == coeff['rows'] == 20 and len(set(row['cell_id'] for row in kept)) == coeff['problems'] == 5,
            'training coverage')
    for form, params in settings.items():
        costs = []
        for row in kept:
            key = row['cell_id']
            base = cell(plan[key], probes[key])
            arms = pair(graph, base, change=action(ARMS[row['arm']]))
            residual = price(graph, arms, params) - math.log1p(float(row['delta_pct']) / 100)
            costs.append(math.hypot(1, residual / math.hypot(.01, float(row['floor_pct']) / 100)) - 1)
        near(coeff['arms'][form], dict(cost=math.fsum(costs)))


def estimate(source, plan, probes, frozen, coeff):
    out, groups, effects = {}, Counter(), []
    with load(source) as graph:
        prior = graph.load_constants(None) | coeff['inputs']['m1_flat_constants']
        settings = {form: prior | coeff['arms'][form]['constants'] for form in FORMS}
        training(graph, source, settings, coeff)
        primary = settings['fill_wgp']
        for entry in frozen['cells']:
            key = entry['cell_id']
            probe = probes[key]
            base = cell(plan[key], probe)
            count = int(probe['base_grid'])
            near(entry, dict(pin=int(probe['pin']), resident=base['resident_wg'], wg_waves=base['wg_waves'],
                             kernel_key='MT{MT0}x{MT1}x{DU}'.format(**base), base_grid=count))
            require(list(entry['arms']) == list(entry['paths']) == list(ARMS), 'missing contrast')
            for name, parts in ARMS.items():
                arms = pair(graph, base, change=action(parts))
                for (arm, state), split in zip(arms, (1, parts), strict=True):
                    near(state, dict(n_wg=count * split, n_res_cap=base['resident_wg'], g=split))
                values = {form: price(graph, arms, params) for form, params in settings.items()}
                near(entry['arms'][name], {form: round(100 * math.expm1(value), 4) for form, value in values.items()})
                computed = graph.predict(arms[0][0], graph.parse_edit(action(parts)), primary)
                terms = [dict(mechanism=term['mechanism'], dlog=round(term['dlog'], 6), edge_ids=term['edge_ids'])
                         for term in computed['structured']['priced_terms'] if term['dlog']]
                near(entry['paths'][name], terms)
                cut = price(graph, arms, primary | dict(fill_bw_frac=0.))
                before, compute, memory = fill(arms[0][1], arms[0][0], primary)
                after, _, _ = fill(arms[1][1], arms[1][0], primary)
                near(values['fill_wgp'] - cut, after - before)
                require(after <= before + 1e-14, 'fill sign')
                if parts == 1:
                    groups[compute <= .25, 32 <= count < 64, memory < 1] += 1
                    near(before, after)
                effects.append(100 * (math.exp(values['fill_wgp']) - math.exp(cut)))
                out[key, name] = values | dict(cut=cut, compute=compute, memory=memory, fill=after - before)
    print('C2/C3/memory-underfilled', dict(groups), 'full effect pp min/max/active',
          min(effects), max(effects), sum(abs(value) > 1e-9 for value in effects))
    return out


def comparison(source, peer, plan, kept, forecasts):
    timeline(peer, ((PROJECTION, (MECH,)), (COMPARISON, (COMPARE,))), start=PRICES)
    frozen, report, previous = (read(peer, path) for path in (MECH, COMPARE, MODEL))
    require(digest(peer, MODEL) == LOCK and report['peer_sha256'] == PIN, 'peer forecast pin')
    near(frozen, dict(constants=previous['constants'], peer_design=source.rev,
                      sha256={path: digest(source, path) for path in (PLAN, PROBE)}))
    support = [(key, arm) for key in kept for arm in ARMS if arm != 'uso1']
    require(len(support) == 33, 'matched support')
    conflicts, groups, terms = [], Counter(), []
    for (key, arm), row, control in zip(support, frozen['predictions'], report['contrasts'], strict=True):
        probe, proposed = kept[key], forecasts[key, arm]
        parts = ARMS[arm]
        shape = dimensions(plan[key], 'MNK') + dimensions(probe, ('MT0', 'MT1', 'DU'))
        exact(probe, wgm=8)
        expected = rdna(shape, int(probe['occupancy']), parts, False, 1, 0, frozen['constants'])
        label = f'm2/{key}/{arm}/clamp'
        identity = dict(index=int(probe['pin']), uid=probe['uid'], symbol=sha256(probe['kernel'].encode()).hexdigest(),
                        solname_sha=probe['solname_sha'])
        near(row, dict(**expected, arm=arm, kernel=probe['pin'], cell=key, key=label, identity=identity,
                       reference='clamp', edit=action(parts), base_edit=action(1)))
        baseline = forecasts[key, 'uso1']
        adjusted = {form: 100 * math.expm1(proposed[form] - baseline[form]) for form in (*FORMS, 'cut')}
        cost = adjusted['fill_wgp']
        ours = expected['pred_pct']
        groups[row['regime']['stratum']] += 1
        if cost * ours < 0:
            conflicts.append((probe['pin'], arm))
        near(control, dict(key=label, ours_fill_pp=ours - expected['off_pct']))
        near(control['predictions'], dict(ours=ours, off=expected['off_pct']))
        for form in FORMS:
            close(control['predictions'][form], adjusted[form], (key, form), .0003)
        close(control['predictions']['wgp_cut'], adjusted['cut'], key, .0004)
        terms.append((probe['pin'], arm, round(cost - adjusted['cut'], 4), round(ours - expected['off_pct'], 4)))
    print('peer strata', dict(groups), 'opposite signs', conflicts, 'isolated pp WGP/peer',
          [item for item in terms if item[0] in ('10445', '10638') and item[1] == 's8'])


def audit(target, peer, library):
    source, plan, probes, kept, frozen, coeff = stage(target)
    bindings(probes, library)
    forecasts = estimate(source, plan, kept, frozen, coeff)
    comparison(source, peer, plan, kept, forecasts)
    return forecasts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('mech')
    parser.add_argument('--library', type=Path, default=LIBRARY)
    options = parser.parse_args()
    audit(published('graph-mag-2', options.graph), published('codex-mech', options.mech), options.library)
