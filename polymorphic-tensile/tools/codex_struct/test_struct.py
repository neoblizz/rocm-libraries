#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/test_struct.py — offline regression tests."""

from dataclasses import replace
import json
from math import isfinite
from unittest.mock import patch
import unittest

import numpy as np

import device
import diagnostics
import freeze
import identify
import integration
import model
import panel
import recovery
import score
import stats
import topology


class Registration(unittest.TestCase):
    def test_registration_seal(self):
        original = panel.PANEL.read_bytes()
        for field in ('uid', 'symbol_sha256', 'index', 'shift', 'occupancy'):
            changed = panel.load(original)
            changed['pins'][0][field] = ''
            with patch.object(panel.Path, 'read_bytes', return_value=panel.encode(changed)):
                with self.assertRaisesRegex(ValueError, 'changed registration'):
                    topology.binding()

    def test_probe(self):
        build = panel.load(device.BUILD_RECORD.read_bytes())
        self.assertEqual(build['probe'], panel.digest(device.specialize()))
        self.assertEqual(build['plan'], panel.digest(device.plan()))
        self.assertEqual(build['objects'], device.LIBRARIES | device.OBJECTS)

    def test_exposure(self):
        record = panel.document(topology.binding())
        self.assertEqual(panel.encode(record), panel.PANEL.read_bytes())
        self.assertEqual(sum(case.role == 'test' for case in panel.CASES), 22)

    def test_aliases(self):
        for field in ('uid', 'symbol_sha256', 'tile'):
            pins = topology.binding()
            model, check = pins[10580], pins[10582]
            fields = ['height', 'width', 'step'] if field == 'tile' else [field]
            pins[10580] = replace(model, **{key: getattr(check, key) for key in fields})
            with self.assertRaisesRegex(ValueError, 'alias'):
                panel.document(pins)

    def test_unknown_index_but_known_tile(self):
        pins = topology.binding()
        pins[10450] = replace(pins[10450], height=96, width=128, step=64)
        with self.assertRaisesRegex(ValueError, 'peer collision'):
            panel.exclusion(pins, False)


class Topology(unittest.TestCase):
    def test_stale_graph(self):
        with topology.snapshot() as (model, directory, _):
            path = directory / topology.OVERLAY
            path.write_bytes(panel.blob(topology.STALE, topology.OVERLAY))
            with self.assertRaisesRegex(ValueError, 'stale'):
                topology.assert_fresh(model, directory)

    def test_witness(self):
        receipt = topology.document()
        self.assertEqual(panel.encode(receipt), topology.TOPOLOGY.read_bytes())
        for name, row in receipt['predictions'].items():
            case, = [case for case in panel.CASES if case.name == name]
            self.assertEqual(bool(row['change_pp']), case.family == 'under')
        probe = receipt['predictions']['D4']
        self.assertAlmostEqual(probe['stale']['edit_pct'], 4.42107439)
        self.assertAlmostEqual(probe['published']['edit_pct'], -47.78946280)

    def test_p3_denominators(self):
        pins = topology.binding()
        with topology.snapshot() as (core, directory, _):
            path = directory / 'stale.json'
            path.write_bytes(panel.blob(topology.STALE, topology.OVERLAY))
            prices = {key: value['value'] for key, value in core.PRIOR_CONSTANTS.items()}
            prices.update(panel.load((directory / topology.CONSTANTS).read_bytes())['p3_constants'])
            for graph in (core.Graph(), core.Graph(path)):
                for case in panel.CASES:
                    pin = pins[case.index]
                    projected = topology.canonical(core, graph, case, pin, prices)
                    reference, _, _ = model.closure(core, graph, case, pin)
                    direct = core.predict(reference, core.parse_edit(case.edit), graph=graph, k=prices)
                    self.assertAlmostEqual(projected['recovery_pct'], direct['delta_pct'])


class Projection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = model.document()
        cls.rows = cls.record['predictions']

    def test_freeze(self):
        self.assertEqual(panel.encode(self.record), model.PRIORS.read_bytes())

    def test_driver(self):
        for name, row in self.rows.items():
            reference, edit = row['arms']
            cuts = row['prediction']['controls_pct']
            if row['family'] == 'cap':
                self.assertEqual((reference['word'], edit['word']), (0x02200001, 0x02020001))
                self.assertEqual(edit['regime']['b_phases'], 4)
                self.assertEqual(reference['regime']['b_phases'], reference['regime']['groups'])
                self.assertEqual(cuts['no_reuse'], 0.)
                self.assertLess(row['prediction']['delta_pct'], 0.)
            else:
                self.assertEqual(reference['word'], 1)
                self.assertIn(edit['word'], (2, 8))
                self.assertEqual(cuts['no_reuse'], row['prediction']['delta_pct'])
            if name.startswith('U'):
                self.assertEqual(reference['regime']['groups'], 40)
                self.assertEqual(cuts['wgp_only'], cuts['no_idle'])
                self.assertLess(row['prediction']['delta_pct'], cuts['wgp_only'])
            if row['family'] == 'full':
                self.assertEqual(cuts['no_post'], 0.)
                self.assertEqual(cuts['no_idle'], row['prediction']['delta_pct'])

    def test_cold_order(self):
        for short, long in [('K1s', 'K1l'), ('K2s', 'K2l'), ('K3s', 'K3l'), ('D4', 'D5')]:
            first, second = (self.rows[name]['prediction'] for name in (short, long))
            self.assertLess(first['delta_pct'], second['delta_pct'])
            self.assertGreater(first['controls_pct']['no_cold'], second['controls_pct']['no_cold'])

    def test_estimator_round_trip(self):
        services = model.Services(0.04, 0.7, 0.35)
        trials = {}
        for name in identify.ID_CASES:
            ratio = 1 + model.contrast(self.rows[name]['arms'], services)['delta_pct'] / 100
            trials[name] = [[[1., 1.], [ratio, ratio]] for _ in range(7)]
        fitted, decisions = identify.estimate(trials, self.record)
        self.assertTrue(all(item['identified'] for item in decisions.values()))
        for key in decisions:
            self.assertAlmostEqual(getattr(fitted, key), getattr(services, key))
        trials['F1'] = trials['IF']
        with self.assertRaisesRegex(ValueError, 'wrong ID set'):
            identify.estimate(trials, self.record)

    def test_fallback_and_partial(self):
        trials = {name: [[[1., 1.], [1., 1.]] for _ in range(7)] for name in identify.ID_CASES}
        result, decisions = identify.estimate(trials, self.record)
        self.assertFalse(any(item['identified'] for item in decisions.values()))
        self.assertEqual(result, model.Services(**self.record['constants']))
        trials['IC'].pop()
        with self.assertRaisesRegex(ValueError, 'partial'):
            identify.estimate(trials, self.record)


class Admission(unittest.TestCase):
    def test_run_identity_chronology_and_prefill(self):
        case = panel.CASES[0]
        raw = (device.RAW / 'id-gate.txt').read_bytes()
        run, stamp = raw.splitlines()[0].split()[-2:]
        observed = next(line.split()[-1] for line in raw.splitlines() if line.startswith(b'GATE IC 0 cols '))
        start = max(score.revision_dates(freeze.ID_RUN))
        end = min(score.revision_dates(freeze.ID_REV))
        for field, damaged in [(run, b'f' * 40), (stamp, start.isoformat().encode()),
                               (stamp, end.isoformat().encode()), (stamp, b'2000-01-01T00:00:00+00:00'),
                               *[(observed, panel.digest(bytes([byte]) * (2 * case.rows * case.cols)).encode())
                                 for byte in (0, 0x55, 0xff)]]:
            with self.subTest(damaged=damaged), self.assertRaises(ValueError):
                score.verify_start(raw.replace(field, damaged), 'id', 'gate', freeze.ID_RUN, start, end)

    def test_opaque_digest_needs_archive(self):
        raw = (device.RAW / 'id-gate.txt').read_bytes()
        observed = next(line.split()[-1] for line in raw.splitlines() if line.startswith(b'GATE IC 0 cols '))
        with patch.object(panel.Path, 'read_bytes', return_value=raw.replace(observed, b'a' * 64)):
            with self.assertRaisesRegex(ValueError, 'changed id-gate.txt'):
                score.chronology()

    def test_freeze(self):
        observations, prospective = freeze.assemble()
        self.assertEqual(panel.encode(observations), freeze.ID_RECORD.read_bytes())
        self.assertEqual(panel.encode(prospective), device.FROZEN.read_bytes())
        self.assertFalse(any(rule['identified'] for rule in observations['decisions'].values()))
        for row in prospective['predictions'].values():
            self.assertIsNone(row['measured_delta'])
            if row['family'] == 'cap':
                self.assertNotIn(freeze.CU_DEFAULT, row['edge_ids'])
                self.assertIn('der:archCaps.FillSlots->CONCURRENCY_WINDOW', row['edge_ids'])

    def test_corrupted_trials(self):
        build = panel.load(device.BUILD_RECORD.read_bytes())
        gate = (device.RAW / 'id-gate.txt').read_bytes()
        timed = (device.RAW / 'id-measure.txt').read_bytes()
        device.read(timed, 'id', build, gate)
        lines = timed.splitlines(keepends=True)
        for record, field in [('BUILD', 2), ('DEVICE', 1), ('BIND', 6), ('BIND', 7), ('BIND', 8),
                              ('BIND', 9), ('BIND', 10), ('BIND', 11), ('BIND', 12), ('BIND', 13),
                              ('BIND', 14), ('BIND', 15), ('BIND', 16), ('GATE', 5), ('GATE', 6),
                              ('GATE', 7), ('SLOT', 2), ('SLOT', 3), ('SLOT', 4), ('SLOT', 5),
                              ('SLOT', 6), ('SLOT', 7), ('SLOT', 8), ('END', 2)]:
            original = next(line for line in lines if line.startswith(record.encode() + b' '))
            tokens = original.split()
            for mutation in (tokens[:field] + tokens[field + 1:], tokens[:field] + [b'-1'] + tokens[field + 1:]):
                damaged = b' '.join(mutation) + b'\n'
                with self.subTest(record=record, field=field), self.assertRaises(ValueError):
                    if record == 'SLOT' or record == 'END':
                        device.read(timed.replace(original, damaged, 1), 'id', build, gate)
                    else:
                        self.assertIn(original, gate)
                        device.read(gate.replace(original, damaged, 1), 'id', build)
        for damaged in (timed[:-1], timed + b'\n', timed.replace(b'SLOT ', b'\nSLOT ', 1),
                        b''.join(line for line in lines if not line.startswith(b'SLOT IU 6 '))):
            with self.assertRaises(ValueError):
                device.read(damaged, 'id', build, gate)


class Evaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record, cls.scores = score.score()

    def test_replay(self):
        self.assertEqual(panel.encode(self.record), score.HELD.read_bytes())
        self.assertEqual(panel.encode(self.scores), score.SCORE.read_bytes())
        self.assertEqual(set(self.record['edits']), set(self.scores['primary']['panels']['pooled']['cases']))
        self.assertEqual(self.scores['all_valid']['identical_to'], 'primary')

    def test_bootstrap(self):
        for name, group in self.scores['primary']['panels'].items():
            rows = [self.record['edits'][key] for key in group['cases']]
            for level in ('problems', 'equal_pin'):
                keys = [tuple(row['problem']) if level == 'problems' else row['index'] for row in rows]
                unique = list(dict.fromkeys(keys)) if level == 'problems' else sorted(set(keys))
                draws = np.random.default_rng(20261216).choice(len(unique), size=(10000, len(unique)))
                baseline, replacement = [], []
                for key in unique:
                    selected = [row for row, index in zip(rows, keys, strict=True) if index == key]
                    actual = np.log1p(np.array([row['measured_delta'] for row in selected]) / 100)
                    predicted = np.log1p(np.array([row['prices']['model'] for row in selected]) / 100)
                    baseline.append(np.median(abs(actual)))
                    replacement.append(np.median(abs(predicted - actual)))
                gaps = np.median(np.take(replacement, draws), axis=1) - np.median(np.take(baseline, draws), axis=1)
                np.testing.assert_allclose(np.quantile(gaps, [.025, .975]), group[level]['model']['gap_ci'],
                                           rtol=0., atol=1e-12, err_msg=name)

    def test_tied_ranks(self):
        tied = np.array([3., 3., 1., 2.])
        ordered = np.arange(4.)
        expected = np.corrcoef([3.5, 3.5, 1., 2.], ordered)[0, 1]
        self.assertAlmostEqual(float(stats.rank_correlation(tied, ordered)), expected)
        self.assertFalse(isfinite(stats.rank_correlation(ordered, np.ones(4))))

    def test_mixed_verdict(self):
        results = self.scores['primary']
        self.assertTrue(all(not result['passes'] for result in results['decision'].values()))
        self.assertLess(results['panels']['under']['problems']['model']['gap_ci'][1], 0.)
        self.assertGreater(results['panels']['cap']['problems']['model']['gap_ci'][0], 0.)
        self.assertEqual(results['k_order']['hits'], 1)
        self.assertEqual(results['k_order']['complete'], 3)
        incomplete = dict(self.record['edits'])
        del incomplete['K2l']
        self.assertEqual(stats.ordering(incomplete)['complete'], 2)
        self.assertIsNone(stats.ordering(incomplete)['pairs']['K2'])


class Limits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bounds = diagnostics.document()
        cls.proposals = recovery.document()
        cls.forecasts = panel.load(device.FROZEN.read_bytes())['predictions']

    def test_receipts(self):
        self.assertEqual(panel.encode(self.bounds), diagnostics.BOUNDS.read_bytes())
        self.assertEqual(panel.encode(self.proposals), recovery.RECOVERY.read_bytes())

    def test_best_possible_bound(self):
        extreme = model.Services(reuse=0., idle=1., post=0.)
        for key, record in self.bounds['edits'].items():
            trial = self.forecasts[key]
            best = model.contrast(trial['arms'], extreme)['delta_pct']
            value = 'upper_pct' if trial['family'] == 'cap' else 'lower_pct'
            self.assertAlmostEqual(best, record['envelope'][value])
            measured = record['measured_delta']
            self.assertEqual(record['beats_zero'], stats.loss(record['prediction_pct'], measured)
                             < stats.loss(0., measured))
        self.assertEqual(self.bounds['panels']['pooled']['outside_with_null'],
                         'C1 C2 C3 C4 C5 C6 K1l K2l K3l U2 F4 F5'.split())
        for key in ('K1l', 'K2l', 'K3l'):
            limit = self.bounds['edits'][key]['envelope']
            self.assertLess(0., limit['max_compatible_excess_over_hot_with_null'])
            self.assertLess(limit['max_compatible_excess_over_hot_with_null'], limit['excess_over_hot'])

    def test_noncommon_term(self):
        trial = panel.load(device.FROZEN.read_bytes())['predictions']['K1l']
        trial['arms'][0]['units_us'][model.ESCAPE] = 0.
        with self.assertRaisesRegex(ValueError, 'common-floor'):
            diagnostics.envelope(trial, -25., 1.)

    def test_pattern_amendments(self):
        updates = self.proposals['pattern_updates']
        self.assertEqual(updates[recovery.CAP]['measured_recovery'], updates[recovery.START]['measured_recovery'])
        self.assertEqual({key for item in updates.values() for key in item['measured_recovery']}, set(self.forecasts))
        for name, item in updates.items():
            source = panel.blob(panel.MAG, item['source'])
            self.assertEqual(item['sha256'], panel.digest(source))
            pattern = panel.load(source)
            self.assertEqual(pattern['id'], name)
            for operation in item['patch']:
                self.assertIn(operation['path'], ('/expected_recovery/sign', '/limits', '/limits/0', '/limits/-'))
                if operation['op'] == 'test':
                    old = pattern['limits'][0] if operation['path'] == '/limits/0' else pattern['expected_recovery']['sign']
                    self.assertEqual(old, operation['value'])

    def test_cohort_vs_launch(self):
        for case in panel.CASES:
            if case.role != 'test':
                continue
            row = self.proposals['edits'][case.name]
            first, last = row['launch_groups']
            self.assertEqual(last, case.parts * first)
            if case.cap:
                self.assertFalse(row['band_handoff_eligible'])
                self.assertEqual(first, 2 * row['cohort_groups'])
                self.assertEqual(row['E1_SU'], 2)
            else:
                self.assertIsNone(row['cohort_groups'])
                self.assertEqual(row['workspace_bytes'], 4 * case.parts * case.rows * case.cols)


class GraphReplay(unittest.TestCase):
    def test_terminal_cuts(self):
        replay = integration.document()
        self.assertEqual(panel.encode(replay), integration.REPLAY.read_bytes())
        self.assertEqual(len(replay['changed']), 10)
        self.assertLess(replay['panels']['pooled']['problems']['restored_vs_cut_ci'][1], 0)
        self.assertEqual(replay['panels']['pooled']['equal_pin']['restored_vs_cut_ci'][1], 0)
        controls = replay['preview']['terminal_cuts']
        self.assertEqual(controls['perf:PRIVATE_SLOT_DEFICIT->TIME']['changed'], replay['changed'])
        self.assertEqual(controls['perf:COLD_STREAM_FLOOR->TIME']['changed'],
                         'K1l K2l K3l F2 F3 F4'.split())
        self.assertEqual(len(controls['perf:PARTIAL_PASS->TIME']['changed']), 16)
        self.assertEqual(len(controls['perf:B_PHASE_LOSS->TIME']['changed']), 6)

    def test_sealed_projection(self):
        frozen = panel.load(device.FROZEN.read_bytes())
        with topology.snapshot() as (core, folder, _):
            model.extend(core, folder, frozen['overlay'])
            raw = (folder / 'extended.json').read_bytes()
            integration.validate_extension(raw, frozen)
            self.assertEqual((json.dumps(panel.load(raw), indent=1) + '\n').encode(), raw)
            for change in ('delete', 'expression', 'sign', 'constant', 'target'):
                data = panel.load(raw)
                terminal = next(edge for edge in data['edges'] if edge['id'] == 'perf:B_PHASE_LOSS->TIME')
                if change == 'delete':
                    data['edges'].remove(terminal)
                elif change == 'expression':
                    terminal['magnitude']['form'] = '0'
                elif change == 'sign':
                    terminal['sign'] = '-'
                elif change == 'constant':
                    data['constants_prior']['struct_reuse']['value'] = 0
                else:
                    terminal['target'] = 'GRID_FILL'
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'changed extended graph'):
                    integration.validate_extension((json.dumps(data, indent=1) + '\n').encode(), frozen)
            frozen['predictions']['C1']['edge_ids'].append('perf:unknown->TIME')
            with self.assertRaisesRegex(ValueError, 'dead forecast link'):
                integration.validate_extension(raw, frozen)

    def test_wrong_active_launch_pin(self):
        rows = panel.load(score.HELD.read_bytes())['edits']
        with topology.snapshot() as (core, folder, _):
            rows['C1']['uid'] = rows['C2']['uid']
            with self.assertRaisesRegex(ValueError, 'identity mismatch'):
                integration.fill_cut(core, folder, rows)


if __name__ == '__main__':
    unittest.main()
