"""Usage: PYTHONPATH=polymorphic-tensile/tools python3 -B -m unittest usotail.test_frame."""

import json
from pathlib import Path
import unittest

from usotail.frame import bound_launch, parse_frame, sha


ROOT = Path(__file__).resolve().parents[2] / 'graph/origami/usotail'


class FrameTests(unittest.TestCase):
    def test_empty_gates(self):
        launch = json.loads((ROOT / 'probe.json').read_text())['rows'][0]['launch']
        index, uid, symbol = launch[4:7]
        raw = (f'DEVICE gfx942 304 70226015 70226015 2100000\nPICK {index} {uid} {symbol}\n'
               f'IDENTITY {sha(b"")}\nEND\n')
        for image in [launch, launch[:12], launch[:13], launch + [launch[-1]], launch[:13] + [launch[-2]]]:
            with self.assertRaises(ValueError):
                parse_frame(raw, 'gate', image)

    def test_binding(self):
        for name in ('local', 'probe', 'panel'):
            plan = json.loads((ROOT / (name + '.json')).read_text())
            for row in plan['rows']:
                kernel = plan['kernels'][row['uid']]
                launch = bound_launch(row, kernel)
                for change in [dict(index=True), dict(index=row['index'] + 1), dict(uid=''), dict(body=''),
                               dict(launch=launch[:-1]), dict(launch=launch[:-1] + [launch[-2]]),
                               dict(launch=launch[:3] + ['other'] + launch[4:])]:
                    with self.assertRaises(ValueError):
                        bound_launch(row | change, kernel)
