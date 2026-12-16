#!/usr/bin/env python3
"""Usage: python3 tools/test_codex_graph_model.py (CPU, stdlib)."""

import math
import unittest
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from unittest.mock import patch

import codex_graph_model as model
from codex_graph_cap import forecast, handoff_cap, path_nodes, ratios, validate_case
from codex_graph_checks import preimage, recovery_cards
from codex_graph_evidence import HISTORICAL_SHA256, P3_PLAN_SHA256, ROOT, Regime, collect, csv_rows, snapshot_bytes
from codex_graph_external import cyclic_lag, issue, manifest, rdna_prices
from codex_graph_external_score import validate_arms, validate_snapshot
from codex_graph_schema import EDGES, links


class GraphTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = collect()
        cls.by_key = {row.key: row for row in cls.rows}

    def test_rank_definitions(self):
        self.assertEqual(model.ranks([3, 4, 1, 3]), [2.5, 4, 1, 2.5])
        self.assertIsNone(model.spearman([1, 1], [1, 2]))
        self.assertAlmostEqual(model.spearman([0, 1, 2], [3, 1, 1]), -math.sqrt(3) / 2)

    def test_reference_direction_and_units(self):
        null = self.by_key['e3/null_K64:su32/clamp']
        self.assertAlmostEqual(null.delta_pct, 100 * (70.73 / 71.16 - 1))
        self.assertEqual(model.trace(null.regime, 'clamp').delta(), 0)
        self.assertAlmostEqual(self.by_key['p2-gfx942/11/sk3'].delta_pct, -85.9)
        self.assertEqual(self.by_key['ws/12/steal_increment'].reference, 'queue')
        self.assertAlmostEqual(self.by_key['ws/12/steal_increment'].delta_pct, 3.8473247)

    def test_all_holdouts_are_disjoint(self):
        eligible = [row for row in self.rows if row.scope in ('test', 'intent')]
        for axis in ('case', 'occupancy', 'depth', 'token', 'joint'):
            groups = {}
            for row in eligible:
                name = row.case if axis == 'case' else model.strata(row.regime)[axis]
                groups.setdefault(name, []).append(row)
            for name, held in groups.items():
                scale, train = model.fit_fold(self.rows, held, axis, name)
                cold = {row.regime.problem for row in held}
                self.assertTrue(cold.isdisjoint(row.regime.problem for row in train))
                perturbed = [replace(row, delta_pct=999) if row.regime.problem in cold else row
                             for row in self.rows]
                self.assertEqual(scale, model.fit_fold(perturbed, held, axis, name)[0])

    def test_menus_obey_requirement(self):
        regime = Regime(14336, 128, 4096, 'f16', '64x128x64')
        for axis, unsafe in [('column', 'map1'), ('row', 'map0'), ('both', 'column')]:
            with self.assertRaises(ValueError):
                model.propose(regime, axis, {unsafe, 'su0_replace'})
        self.assertEqual(model.trace(regime, 'column').delta(), 0.0)
        self.assertGreater(model.trace(regime, 'clamp').delta(), 0.0)
        self.assertEqual(model.trace(replace(regime, mapping=1), 'clamp').delta(), 0.0)
        self.assertGreater(model.trace(regime, 'strip+withA').delta(), model.trace(regime, 'strip').delta())

    def test_held_grid_and_stealing(self):
        stale = self.by_key['p2-gfx942/21/sk3']
        self.assertEqual((stale.regime.grid, stale.realized_grid), (301, '451'))
        for row in self.rows:
            if row.edit == 'steal_increment':
                queue, steal, increment = [model.trace(row.regime, edit).delta() / 100
                                           for edit in ('queue', 'steal', 'steal_increment')]
                self.assertAlmostEqual((1 + queue) * (1 + increment), 1 + steal)
                self.assertGreater(increment, 0)
            if row.edit == 'hybrid_static':
                self.assertEqual(model.trace(row.regime, 'sk3'), model.trace(row.regime, row.edit))

    def test_resource_overlap(self):
        decode = Regime(14336, 128, 4096, 'f16', '64x128x64')
        square = replace(decode, rows=8192, cols=8192)
        self.assertGreater(model.overlap(decode, 'clamp').delta(), 0)
        self.assertEqual(model.overlap(decode, 'column').delta(), 0)
        hidden = model.overlap(square, 'clamp')
        self.assertGreater(hidden.compute, max(hidden.native, hidden.edited))
        self.assertEqual(hidden.delta(), 0)
        self.assertGreater(model.overlap(square, 'strip+withA').delta(), model.overlap(square, 'strip').delta())
        with self.assertRaises(ValueError):
            model.overlap(replace(decode, gsu=2), 'clamp')
        for row in self.rows:
            if row.case == 'stream' and row.scope == 'test':
                self.assertEqual(model.overlap(row.regime, row.edit).delta(), model.trace(row.regime, row.edit).delta())

    def test_mandatory_pairs_use_the_whole_support(self):
        same = [0, 4096, 8192]
        self.assertEqual(model.forced_coincidence(same, 4096, 128, 256), 1)
        self.assertEqual(model.forced_coincidence(same, 4096, 128, 257), 0)
        self.assertEqual(model.forced_coincidence(same, 3584, 128, 64), 0)
        self.assertEqual(model.forced_coincidence([0, 4096, 255], 4096, 2, 2), 1 / 3)
        self.assertEqual(model.forced_coincidence([4095, 4095], 4096, 2, 2), 0)
        self.assertEqual(model.forced_coincidence([0, 128], 64, 2, 64), 1)
        self.assertEqual(model.forced_coincidence([0], 64, 2, 64), 0)

    def test_phase_interval_and_projection(self):
        self.assertEqual(model.class_mask(4095, 0, 2, 2), (1 << 15) | 1)
        self.assertEqual(model.class_mask(0, 256, 64, 2), (1 << 16) - 1)
        self.assertEqual(model.class_mask(1, 0, 1, 4096), (1 << 16) - 1)
        self.assertEqual(model.coincidence_bounds([0, 0, 255, 300], 4096, 2, 2), (1 / 6, 2 / 3))
        self.assertEqual(model.coincidence_bounds([1], 1, 1, 1), (0, 0))
        self.assertEqual(model.Envelope(-1, 5).delta(), 0)
        self.assertEqual(model.Envelope(-3, -2).delta(), -2)
        self.assertEqual(model.Envelope(3, 4).delta(), 3)
        region = Regime(4096, 128, 14336, 'f8/f8->f32', '128x64x128', mapping=0)
        self.assertEqual(model.envelope(region, 'map0'), model.Envelope(0, 0))
        for row in self.rows:
            if row.scope not in ('test', 'control'):
                continue
            interval = model.envelope(row.regime, row.edit)
            lower_point = model.overlap(row.regime, row.edit, footprint=True).delta()
            self.assertLessEqual(interval.lower_pct, min(lower_point, interval.delta()))
            self.assertGreaterEqual(interval.upper_pct, max(lower_point, interval.delta()))
            if row.case == 'stream':
                self.assertEqual(interval.lower_pct, interval.upper_pct)

    def test_cap_guard_and_price_envelope(self):
        native = Regime(28672, 512, 8192, 'f16', '128x256x32', mapping=1, shift=2)
        variants, estimates = forecast(native)
        self.assertEqual(estimates['starts'], [2, 32, 2])
        self.assertEqual(variants[-1], replace(native, stagger=2, mapping=0))
        lower, upper = estimates['e1_col_envelope_pct']
        self.assertLess(lower, estimates['predicted_pct']['e1_col'])
        self.assertLess(estimates['predicted_pct']['e1_col'], upper)
        for control in (replace(native, cols=128), replace(native, mapping=0), replace(native, rows=128)):
            variants, estimates = forecast(control)
            self.assertFalse(estimates['fires'])
            self.assertEqual(variants[1], variants[2])
            self.assertEqual(estimates['e1_col_envelope_pct'], [0, 0])

    def test_handoff_requires_positive_host_evidence(self):
        native = Regime(8192, 512, 8192, 'f16', '128x256x32', mapping=1, shift=2)
        host = dict(uso=2, grouped=False, persistent=False, fusedA2A=False, summations=1, defaultControls=True)
        band = dict(host, uid=366143595390346780, WGM=8, WGMXCC=1, internalStagger=True, strided=True,
                    dense=True, betaZero=True, noEpilogue=True, deviceScalarAlpha=False)
        for patch_name, proof in [('E1g', host), ('band', band)]:
            self.assertEqual(handoff_cap(native, patch_name, proof), 2)
            for field, value in proof.items():
                missing = {key: item for key, item in proof.items() if key != field}
                self.assertIsNone(handoff_cap(native, patch_name, missing), field)
                changed = not value if isinstance(value, bool) else value + 1
                self.assertIsNone(handoff_cap(native, patch_name, {**proof, field: changed}), field)
            self.assertIsNone(handoff_cap(native, patch_name, dict(proof, E1_SU=2)))
            for field, value in [('gsu', 2), ('mapping', 0), ('mapping', 2), ('batch', 2), ('depth', 8193),
                                 ('gsu', True), ('mapping', True), ('batch', True), ('rows', 8192.0),
                                 ('mt', '128x256x32x1'), ('mt', '64x128'), ('mt', '128x256x0')]:
                self.assertIsNone(handoff_cap(replace(native, **{field: value}), patch_name, proof), field)
        for field, value in [('stagger', 16), ('shift', 1), ('dtype', 'f16/bf16->f16'), ('mt', '128x256x64')]:
            self.assertIsNone(handoff_cap(replace(native, **{field: value}), 'band', band), field)

    def test_unseen_column_plan(self):
        native = Regime(24576, 512, 8192, 'f16', '128x256x32', mapping=1, shift=2)
        self.assertNotIn(native.problem, {row.regime.problem for row in self.rows})
        prices, proposal = rdna_prices(native, 94)
        self.assertEqual(proposal, 'cap')
        self.assertAlmostEqual(100 * math.expm1(prices[proposal]), -1.13636363636)
        self.assertAlmostEqual(100 * math.expm1(prices['column']), 3.73376623377)
        other = replace(native, depth=6144)
        self.assertNotIn(other.problem, {row.regime.problem for row in self.rows})
        prices, proposal = rdna_prices(other, 94)
        self.assertEqual(proposal, 'cap')
        self.assertAlmostEqual(100 * math.expm1(prices[proposal]), -1.48305084746)
        self.assertAlmostEqual(100 * math.expm1(prices['column']), 4.87288135593)
        self.assertEqual(cyclic_lag([0, 31, 1], 32), 2)
        self.assertEqual(set(issue(native, 'cap')), set(issue(native, 'transpose')))
        with self.assertRaises(ValueError):
            rdna_prices(native, 94, requirement='both')
        for bad in (replace(native, cols=513), replace(native, gsu=2), replace(native, arch='gfx950')):
            with self.assertRaises(ValueError):
                rdna_prices(bad, None)

    def test_external_paths(self):
        graph = manifest()
        edges = {edge['id']: edge for edge in EDGES + graph['edges']}
        self.assertTrue(set(graph['edge_ids']) <= edges.keys())
        for path in graph['paths']:
            active = [edges[key] for key in path['edge_ids']]
            reached = {'Latency'}
            while more := {edge['source'] for edge in active if edge['target'] in reached} - reached:
                reached.update(more)
            self.assertEqual(set(path['node_ids']), reached, path['option'])
            self.assertTrue({'CU', 'Extent', 'Dtype', 'DepthU', 'K', 'GlobalSplitU'} <= reached)

    def test_p3_snapshots_and_reference_arm(self):
        for kind in ('frozen', 'measured'):
            path = f'data/feature_enable_p3_{kind}_gfx942.csv'
            payload = (ROOT / path).read_bytes()
            validate_snapshot(path, payload)
            with self.assertRaises(ValueError):
                validate_snapshot(path, payload[:-1])
        path = 'data/feature_enable_p3_measured_gfx942.csv'
        arms = {row['arm']: row for row in csv_rows(path, (ROOT / path).read_bytes()) if row['cell'] == '11'}
        validate_arms(arms)
        for key, value in [('edit_valid', 'FAIL'), ('edit_uid', ''), ('n_edit', '11'),
                           ('edit_final', '7'), ('edit_mean_us', 'nan'), ('edit_probe_ok', '0')]:
            with self.assertRaises(ValueError):
                validate_arms({**arms, 'sk4': {**arms['sk4'], key: value}})
        with self.assertRaises(ValueError):
            validate_arms({arm: row for arm, row in arms.items() if arm != 'sk4'})

    def test_frozen_evidence(self):
        self.assertEqual(len(HISTORICAL_SHA256), 42)
        self.assertEqual(len(P3_PLAN_SHA256), 2)
        with self.assertRaisesRegex(ValueError, 'no snapshot'):
            snapshot_bytes('data/unregistered.csv')
        for path in HISTORICAL_SHA256.keys() | P3_PLAN_SHA256.keys():
            payload = snapshot_bytes(path)
            with patch('pathlib.Path.read_bytes', return_value=payload[:-1]):
                with self.assertRaisesRegex(ValueError, 'changed evidence'):
                    snapshot_bytes(path)

    def test_cap_input_contract(self):
        case = dict(name='pinned', solution_index='9468')
        summary = dict(cell='pinned', solution='9468', runs_col='9', runs_e1='9', off_us='12')
        interval = dict(cell='pinned', n='9', ranks='2..8', nominal_coverage='0.9609')
        validate_case(case, summary, interval)
        for changed in [(dict(case, solution_index='-1'), summary, interval),
                        (case, dict(summary, runs_e1='8'), interval),
                        (case, summary, dict(interval, ranks='1..9'))]:
            with self.assertRaises(ValueError):
                validate_case(*changed)
        runs = [dict(lib=arm, rep=str(rep), rounds='15', off_us='12', inproc_floor_pct='1',
                     on_vs_off_pct='0', x_vs_off_pct='0', nul_vs_off_pct='0')
                for arm in ('col', 'e1') for rep in range(1, 10)]
        self.assertEqual(ratios(runs)['e1_vs_col_pct'], 0)
        runs[0]['off_us'] = '-1'
        with self.assertRaises(ValueError):
            ratios(runs)
        nodes = [dict(id=name) for name in ('StaggerU', 'StaggerUMapping', 'K_START_SPREAD')]
        graph = dict(schema_version='codex.delta/1', nodes=nodes, edges=deepcopy(EDGES))
        links = ['mask', 'driver']
        self.assertEqual(len(path_nodes(graph, links)), 3)
        mask, driver = [next(edge for edge in graph['edges'] if edge['id'] == key) for key in links]
        mask['source'], driver['source'] = driver['source'], mask['source']
        with self.assertRaises(ValueError):
            path_nodes(graph, links)

    def test_regime_paths_and_conditional_sign(self):
        edges = {edge['id']: edge for edge in EDGES}
        inputs = {'Extent', 'K', 'CU', 'Dtype', 'MacroTile0', 'MacroTile1', 'DepthU', 'GlobalSplitU'}
        for edit in ('column', 'panel', 'b4', 'sk3', 'queue', 'steal_increment'):
            active = [edges[key] for key in links(edit).split()]
            reached = {'Latency'}
            while more := {edge['source'] for edge in active if edge['target'] in reached} - reached:
                reached.update(more)
            self.assertFalse(inputs - reached, edit)
        synthetic = Regime(64, 16, 1016, 'f16', '16x16x8', shift=4, stagger=4)
        clamp = model.rdna_service(synthetic, 'clamp').pressure
        self.assertEqual(clamp, 0)
        for kind in ('keep', 'panel'):
            self.assertGreater(model.rdna_service(synthetic, kind).pressure, clamp)
        for key in ('pitchA', 'pitchB', 'pairs', 'split'):
            self.assertEqual(edges[key]['sign'], '+/-')

    def test_independent_reduction(self):
        strip = self.by_key['strip-bench/gate128/strip']
        self.assertEqual(strip.count, 80)
        self.assertAlmostEqual(strip.delta_pct, 0.303, places=3)
        self.assertAlmostEqual(strip.vs_clamp_pct, -32.32, places=2)
        self.assertIn('fails', self.by_key['strip-bench/q128/strip'].detail)
        self.assertAlmostEqual(self.by_key['strip-cost/down128/strip+withA'].delta_pct, 147.04, places=2)
        self.assertAlmostEqual(self.by_key['uso_col_optb_ab/llama3-8b-down:128/b4'].delta_pct,
                               14.81, places=2)
        self.assertEqual(Counter(row.scope for row in self.rows if row.case == 'stream'),
                         {'test': 61, 'intent': 2, 'invalid': 8})

    def test_identity_and_grid_drift_are_diagnostics(self):
        repeats = [row for row in self.rows if row.case == 'selection' and 'repeat clamp' in row.detail]
        self.assertEqual(Counter(row.scope for row in repeats), {'filtered': 1, 'repeat': 3})
        self.assertTrue(all(len(set(row.pin.split('>'))) == 1 for row in repeats))
        scores, prices = model.folds(self.rows)
        self.assertEqual(sum(row['scope'] == 'history' for row in prices), 20)
        drift = {(row.study, row.cell) for row in self.rows if row.scope == 'intent'}
        self.assertEqual(drift, {('p2-gfx942', '21'), ('p2-gfx942', '27')})
        menus = {(row['study'], row['cell']) for row in model.decisions(self.rows, scores)}
        self.assertTrue(menus.isdisjoint(drift))

    def test_graph_references_and_recovery(self):
        _, predictions = model.folds(self.rows)
        graph = model.graph_record(self.rows, predictions)
        ids = {name: {record['id'] for record in graph[name]} for name in ('nodes', 'edges', 'edits', 'patterns')}
        for name, keys in ids.items():
            self.assertEqual(len(keys), len(graph[name]))
        for edge in graph['edges']:
            self.assertTrue({edge['source'], edge['target']} <= ids['nodes'])
            if edge['type'] in ('performance', 'substitution'):
                self.assertTrue(all(edge[key] for key in ('sign', 'magnitude', 'regime', 'provenance')))
        keys = [key for edit in graph['edits'] for key in edit['row_keys']]
        self.assertCountEqual(keys, [row['key'] for row in predictions])
        for item in graph['edits'] + graph['patterns']:
            self.assertTrue(set(item['edge_ids']) <= ids['edges'])
            self.assertTrue(set(item['node_ids']) <= ids['nodes'])
        for entry in graph['patterns']:
            self.assertIn(entry['trigger_edge_id'], ids['edges'])
            self.assertIn(entry['compensation_edit_id'], ids['edits'])
            self.assertNotIn('su0_', entry['compensation_edit_id'])
            self.assertNotIn('grid-mismatch', entry['compensation_edit_id'])
        cases = {entry['compensation_edit_id']: entry for entry in graph['patterns']}
        self.assertEqual(cases['cx.column.axis-repair']['paired_vs_clamp_n'], 11)
        self.assertEqual(cases['cx.panel.panel']['n'], 12)
        self.assertLess(cases['cx.strip.strip']['paired_vs_clamp_pct'], -30)
        self.assertGreater(cases['cx.strip+withA.strip+withA']['paired_vs_clamp_pct'], 80)
        self.assertEqual(cases['cx.steal_increment.steal_increment']['baseline'], 'queue')

    def test_recovery_pricing_uses_matched_reference(self):
        cards, summary, bounds = recovery_cards(self.rows)
        self.assertEqual(len(summary), 41)
        self.assertEqual(len({(card['axis'], card['decision_line']) for card in cards}), len(cards))
        path = 'graph/codex/decisions.csv'
        decisions = {row['_line']: row for row in csv_rows(path, (ROOT / path).read_bytes())}
        for card in cards:
            menu = decisions[card['decision_line']]
            if menu['fold'] == 'removal':
                self.assertEqual(card['axis'], 'case')
            if card['choice'] == menu['baseline']:
                self.assertFalse(card['pattern'])
                self.assertEqual(card['observed_increment_pct'], 0)
            else:
                self.assertTrue(card['pattern'])
            if card['failed_null'] or card['tie']:
                self.assertFalse(card['priced_both'])
            if card['increment'] == 'paired':
                row = self.by_key['/'.join((menu['study'], menu['cell'], card['choice']))]
                self.assertEqual(row.vs_clamp_pct, card['observed_increment_pct'])
        active = [decisions[card['decision_line']] for card in cards if card['axis'] == 'case' and card['active_hits']]
        self.assertEqual([(menu['study'], menu['cell']) for menu in active], [('p2-gfx942', '42')])
        self.assertEqual(len(bounds), 39)
        self.assertEqual([sum(bool(row[key]) for row in bounds) for key in ('arm', 'increment', 'both')], [12, 20, 7])
        possible = [row for row in bounds if row['viable_min'] is not None]
        self.assertEqual(Counter(row['fold'] for row in possible), {'remap': 5, 'stream': 1})
        regions = sorted((row['viable_min'], row['viable_max']) for row in possible if row['fold'] == 'remap')
        self.assertTrue(all(left[1] < right[0] for left, right in zip(regions, regions[1:])))

    def test_exposure_preimage(self):
        self.assertEqual(preimage(model.Path()), (0, 1))
        self.assertIsNone(preimage(model.Path(), 1.1))
        self.assertEqual(preimage(model.Path(pressure=-1, reuse=.5)), (.5, 1))
        self.assertEqual(preimage(model.Path(pressure=1, reuse=-.5)), (0, .5))
        self.assertEqual(preimage(model.Path(pressure=1), 0), (0, math.log1p(.01)))


if __name__ == '__main__':
    unittest.main()
