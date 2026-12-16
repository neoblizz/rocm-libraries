#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_zeros.py [--check] after fetching pt/graph-core.

Audit the coverage revision and prove its reported RDNA structural zeros by
coefficient-independent equality of log-cost inputs. No random draws or fits.
"""

import argparse
import hashlib
import json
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


def verify_coverage():
    sources = read_json('measurements.sources', COVERAGE)['sources']
    check(len(sources) == 42, 'source count')
    for key, expected in sources.items():
        ref = key if ':' in key else f'{COVERAGE}:polymorphic-tensile/{key}'
        raw = subprocess.check_output(['git', 'cat-file', 'blob', ref], cwd=ROOT)
        check(expected == {'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}, key)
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
                checked=checked, proved=dict(counts), cells=cases)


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
