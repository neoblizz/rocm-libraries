#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_zeros.py [--check] after fetching pt/graph-core.

Audit the coverage revision and prove its reported RDNA structural zeros by
coefficient-independent equality of log-cost inputs. No random draws or fits.
"""

import argparse
import hashlib
import json
import math
import subprocess
from collections import Counter
from fractions import Fraction
from tempfile import TemporaryDirectory

from codex_graph_audit import records
from codex_graph_compare import COVERAGE, V3, load_peer
from codex_graph_evidence import OUT, ROOT, check, publish, table
from codex_graph_final import common, load, read_json, replay_folds
from codex_graph_patterns import catalogue, replay_menus
from codex_graph_revised import LEDGER


def verify_sources(revision, count):
    sources = read_json('measurements.sources', revision)['sources']
    check(len(sources) == count, 'source count')
    for key, expected in sources.items():
        ref = key if ':' in key else f'{revision}:polymorphic-tensile/{key}'
        raw = subprocess.check_output(['git', 'cat-file', 'blob', ref], cwd=ROOT)
        check(expected == {'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}, key)


def verify_coverage():
    verify_sources(COVERAGE, 42)
    before = records(V3, LEDGER)
    fields = Counter()
    removed = Counter()
    for line, row in records(COVERAGE, LEDGER).items():
        original = before[line]
        fields.update(field for field in row if row[field] != original[field])
        if row['dtypeB'] != original['dtypeB']:
            path, number = row['source'].rsplit(':', 1)
            check(records(COVERAGE, path)[int(number)]['stratum'] == 'f8/bf8->f32' and
                  (row['dtype'], row['dtypeB']) == ('fp8', 'bf8'), 'subtype ' + row['mid'])
        if row['exclude'] != original['exclude']:
            check(not original['exclude'] and row['exclude'].startswith('singleton arm') and
                  min(map(int, row['n'].split('+'))) == 1, 'exclusion ' + row['mid'])
            removed[row['edit_id']] += 1
    check(fields == dict(coverage=163, cell_key=97, problem_key=97, dtypeB=50, exclude=20), 'ledger drift')
    check(removed == dict(v1_su0=1, fairpair_env=11, fairpair_lib=8), 'retired acquisition counts')


def signature(cell, state):
    """Sufficient invariant for equality of every term of graph_core.log_cost."""
    regime = state['regime']
    height, width = cell['M'], cell['N']
    channels = state['C']

    def reciprocal(field):
        def weighted(count, size):
            return Fraction(size, max(1, min(channels, count)))
        return (weighted(state[field], height) + weighted(state[field + '_B'], width)) / (height + width)

    alias = state['S_stagger'] >= 2 and regime['rho'] < .5 and cell['K'] * regime['bpe'] in (16384, 32768)
    pack = cell.get('layoutA') in ('StripA', 'PanelPitchA') and not cell.get('prepacked', True)
    return dict(arch=cell['arch'], rho=regime['rho'], channels=channels, iterations=state['iters_per_wg'],
                global_reciprocal=str(reciprocal('D_g')), local_reciprocal=str(reciprocal('D_l')),
                excess=state['reuse_excess'], alias=alias, split=state['g'],
                partial_elements=height * width * cell.get('batch', 1) if state['g'] > 1 else 0,
                packing_bytes=regime['a_bytes'] if pack else 0,
                roof_us=regime['t_est_us'] if pack or state['g'] > 1 else None)


def paths(item, edges):
    names = ['der:strideShift->SU_eff', 'der:SU_eff->K_START_SPREAD', 'der:StaggerUMapping->K_START_SPREAD',
             'perf:StaggerU->K_START_SPREAD', 'der:K_START_SPREAD->CHANNEL_DIVERSITY',
             'perf:CHANNEL_DIVERSITY->CHANNEL_CAMPING', 'perf:CHANNEL_CAMPING->TIME',
             'perf:StaggerUMapping->SHARED_OPERAND_REUSE', 'perf:SHARED_OPERAND_REUSE->TIME',
             'perf:WG_CHANNEL_SPAN->WG_SPAN_PENALTY', 'perf:WG_SPAN_PENALTY->TIME',
             'perf:StaggerU->POW2_K_ALIAS', 'perf:POW2_K_ALIAS->TIME']
    if item.edit.get('uso'):
        names.extend(edge for edge in edges if edge.startswith(f"clamp:USO{item.edit['uso']}->"))
    if item.edit.get('kring'):
        names.append('perf:KRing->SCALAR_LOOP_OVERHEAD')
    return names


def box_inputs(cell, state):
    common = signature(cell, state)
    channels = common['channels']

    def pressure(field):
        return float((channels * Fraction(common.pop(field)) - 1) / (channels - 1))

    values = dict(kappa_camp=pressure('global_reciprocal'), kappa_local=pressure('local_reciprocal'),
                  kappa_reuse=common.pop('excess'))
    common['shape'] = tuple(cell[field] for field in ('M', 'N', 'K', 'batch'))
    common['time_us'] = state['regime']['t_est_us']
    return common, values


def envelope(item, bounds, prior):
    """Sharp extrema: align only terms of one sign, simultaneously, at the most exposed roof."""
    shared, before = box_inputs(item.base, item.before)
    other, after = box_inputs(item.edit, item.after)
    if shared != other:
        return None
    knee, decay = bounds['rho0'][0], bounds['I0'][1]
    ratio = shared['rho'] / knee
    slope = decay / (decay + shared['iterations'])
    limits = []
    for direction in (-1, 1):
        constants = dict(prior, rho0=knee, I0=decay)
        delta = 0.0
        for name, value in before.items():
            lower, upper = bounds[name]
            check(lower == 0 and min(value, after[name]) >= 0, 'nonnegative penalty required')
            constants[name] = upper if direction * (after[name] - value) > 0 else 0
            factor = constants[name] * (slope if name == 'kappa_camp' else 1)
            delta += (math.log1p((ratio * (1 + factor * after[name])) ** 4) -
                      math.log1p((ratio * (1 + factor * value)) ** 4)) / 4
        for arm in ('anchored', 'structure'):
            check(abs(item.price(constants, arm) - delta) < 1e-10, 'unattained bound ' + item.key)
        limits.append(100 * math.expm1(delta))
    check(limits[0] <= 0 <= limits[1], 'zero penalty must be feasible')
    return limits, before, after


def incompatible(samples, edges):
    constants = read_json('constants-v2', COVERAGE)['constants']
    bounds = {name: constants[name]['bounds'] for name in ('rho0', 'I0', 'kappa_camp', 'kappa_local', 'kappa_reuse')}
    prior = next(iter(samples.values())).core.load_constants(None)
    bounded, nonzero, conflicts = 0, 0, []
    for item in samples.values():
        if not item.ok or item.family == 'streamk+ws':
            continue
        interval = envelope(item, bounds, prior)
        if interval is None:
            continue
        bounded += 1
        (low, high), before, after = interval
        if low == high:
            continue
        nonzero += 1
        row = item.row
        price = float(item.published['loco_structure_pct'])
        check(low - .000501 <= price <= high + .000501, 'held-out estimate outside envelope')
        measured = float(row['meas_pct'])
        gap = max(low - measured, measured - high)
        if gap <= max(1, item.noise) + 1e-7:
            continue
        sign = (low == 0 and measured < 0) or (high == 0 and measured > 0)
        names = paths(item, edges)
        conflicts.append(dict(id='cx.limit.' + item.key, mid=item.key, edit_id=row['edit_id'],
                              base_edit=row['base_edit'], ops=row['edit'].split(';'), edge_ids=names,
                              node_ids=sorted({edges[name][field] for name in names for field in ('source', 'target')}),
                              problem=row['problem_key'], pin=row['solution'], before=before, after=after,
                              predicted_pct=price, limits_pct=[round(low, 8), round(high, 8)], measured_pct=measured,
                              gap_pp=round(gap, 8), threshold_pp=max(1, item.noise), measured_floor=item.floor,
                              noise_kind=row['noise_kind'], reason='sign' if sign else 'magnitude',
                              coverage=row['coverage'], evidence=row['source']))
    check((bounded, nonzero, len(conflicts)) == (757, 623, 18), 'price envelope coverage')
    check(sum(entry['reason'] == 'sign' for entry in conflicts) == 15 and
          sum(entry['measured_floor'] for entry in conflicts) == 5, 'incompatibility counts')
    return dict(bounded=bounded, nonzero=nonzero, bounds=bounds,
                graph_path='channel pressure + local pressure + shared reuse -> three smooth roof terms -> TIME',
                rule='constant-independent guards cancel; align like-signed pressure changes, zero opposing ones',
                point='LOCO structure at the published precision', conflicts=conflicts)


def prove(samples):
    graph = read_json('graph-v2', COVERAGE)
    nodes = {node['id'] for node in graph['nodes']}
    edges = {edge['id']: edge for edge in graph['edges']}
    report = read_json('eval/structural_zeros', COVERAGE)
    listed = {row['mid']: row for row in report['rows']}
    checked, counts, cases = 0, Counter(), []
    for item in samples.values():
        if not item.ok or item.family == 'streamk+ws':
            continue
        checked += 1
        start = signature(item.base, item.before)
        finish = signature(item.edit, item.after)
        check((start == finish) == (item.key in listed), 'state mismatch ' + item.key)
        if start != finish:
            continue
        record = listed.pop(item.key)
        before = list(item.core.final_action(item.base))
        after = list(item.core.final_action(item.edit))
        check(before == record['base_action'] and after == record['edit_action'], 'action ' + item.key)
        differing = {index for index in range(len(before)) if before[index] != after[index]} - {3}
        measured = float(item.row['meas_pct'])
        kind = 'identity' if not differing else 'unpriced_feature' if differing == {11} else 'active'
        if kind == 'active' and abs(measured) > max(1, item.noise):
            kind = 'active_actionable'
        check(kind == record['class'] and measured == record['meas_pct'], 'class ' + item.key)
        counts[kind] += 1
        if kind != 'active_actionable':
            continue
        names = paths(item, edges)
        touched = {edges[name][field] for name in names for field in ('source', 'target')}
        check(touched <= nodes, 'node references ' + item.key)
        cases.append(dict(id='cx.zero.' + item.key, mid=item.key, family=item.family,
                          base_edit=item.row['base_edit'], ops=item.row['edit'].split(';'),
                          node_ids=sorted(touched), edge_ids=names, problem=item.row['problem_key'],
                          pin=item.row['solution'], regime=start, predicted_pct=0, measured_pct=measured,
                          threshold_pp=max(1, item.noise), noise_kind=item.row['noise_kind'],
                          noise_pct=item.noise if item.row['noise_pct'] else None, measured_floor=item.floor,
                          coverage=item.row['coverage'],
                          evidence=item.row['source']))
    check(checked == 832 and not listed and len(report['rows']) == sum(counts.values()) == 134, 'zero coverage')
    return dict(schema_version='codex.graph-zero/1', id='cx.zero', session='codex-graph',
                peer_revision=COVERAGE, graph='graph/graph-v2.json', graph_schema=graph['schema'], ledger=LEDGER,
                scope='retrospective proof, not a new forecast, calibration or acquisition',
                graph_path='same global and local channel pressure, reuse, alias, split and pack inputs -> '
                           'equal graph_core.log_cost terms -> zero structural latency change; KRing unpriced',
                unit='latency percent relative to base_edit; positive slower',
                checked=checked, proved=dict(counts), cells=cases, pressure_envelope=incompatible(samples, edges))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    verify_coverage()
    with TemporaryDirectory() as directory:
        core, ingest = load_peer(directory, COVERAGE)
        samples = load(core, ingest, COVERAGE, excluded=133)
        results, prices = replay_folds(samples, core.load_constants(None), COVERAGE)
        _, scores, _ = common(samples, prices, retired=('m23298ba0c4',))
        catalogue(directory, samples, COVERAGE)
        menus = replay_menus(core, samples, COVERAGE)
        report = prove(samples)
    publish(OUT / 'coverage-common.csv', table(scores), args.check)
    publish(ROOT / 'graph/edits/codex-graph-zeros.json', json.dumps(report, indent=2, allow_nan=False) + '\n', args.check)
    print(len(samples), 'rows;', len(results), 'fold arms;', len(menus), 'menus;', report['proved'])


if __name__ == '__main__':
    main()
