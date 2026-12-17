#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/test_struct.py — offline regression tests."""

from dataclasses import replace
import unittest

import panel
import topology


class Registration(unittest.TestCase):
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


if __name__ == '__main__':
    unittest.main()
