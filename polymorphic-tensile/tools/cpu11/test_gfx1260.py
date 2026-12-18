"""Usage: python3 -B -m unittest discover -s tools/cpu11. CPU-only target contract."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11.gfx1260 import EDIT, PUBLIC, RESULT, SERIES, decode, phases, record, unpriced
from graph_core import ARCH, wgm_tile
from graph_origami.evidence import parse, sha


class TargetTest(unittest.TestCase):
    def test_public_limits_do_not_populate_unknown_hardware(self):
        mock = parse(RESULT.read_bytes())
        self.assertEqual(mock['compiler_target'], PUBLIC)
        self.assertEqual(mock['patches'], {path.name: sha(path.read_bytes()) for path in SERIES.glob('*.patch')})
        self.assertEqual(mock['unpriced'], unpriced({'arch': ARCH}))
        self.assertTrue(all(value is None for value in mock['unpriced'].values()))
        self.assertEqual(record(mock), parse(EDIT.read_bytes()))
        self.assertIsNone(record(mock)['predicted_delta'])
        self.assertFalse(record(mock)['enable'])
        with self.assertRaisesRegex(ValueError, 'hardware constants'):
            unpriced({'arch': {'gfx1260': dict(ARCH['gfx1260'], granule=128)}})

    def test_reject_stale_geometry_limits_and_dispatch(self):
        header = '12 6 0 96 32 327680 2048 2048 64 128 1024 1\n4 229376\n'
        order = [wgm_tile(rank, 5, 11, 8) for rank in range(55)]
        payload = header + ''.join(f'{row} {col}\n' for row, col in order)
        tiles = decode(payload)
        fixture = parse(RESULT.read_bytes())['fixture']
        cell = fixture['mock_cell']
        self.assertEqual(phases(cell, tiles), fixture['before'])
        self.assertEqual(phases(dict(cell, SU=0), tiles), fixture['after'])
        for before, after in [('12 6', '12 5'), ('2048', '1024'), ('229376', '229377'), ('4 10', '0 0')]:
            with self.subTest(before=before), self.assertRaises(ValueError):
                decode(payload.replace(before, after))
        for changed in (dict(GSU=4), dict(K=8193), dict(mapping=2)):
            with self.assertRaises(ValueError):
                phases(cell | changed, tiles)
