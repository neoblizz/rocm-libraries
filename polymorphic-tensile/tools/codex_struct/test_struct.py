#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/test_struct.py — offline regression tests."""

from dataclasses import replace
from unittest.mock import patch
import unittest

import device
import freeze
import identify
import model
import panel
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


if __name__ == '__main__':
    unittest.main()
