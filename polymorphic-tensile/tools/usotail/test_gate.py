"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest usotail.test_gate."""

from copy import deepcopy
import unittest
from unittest.mock import patch

from graph_origami.evidence import GRAPH, ROOT, parse
from guard import read
from usotail import acquire, natural, overlay, worker
from usotail.registry import RESULTS


class GateTests(unittest.TestCase):
    def test_offline(self):
        with patch.dict(natural.LIBRARY, {}, clear=True):
            natural.refusal(False)

    def test_observation_only(self):
        graph = overlay.validate(parse((ROOT / GRAPH).read_bytes()))
        edge = next(item for item in graph['edges'] if item['id'] == 'breaks:col')
        edge['provenance'][-1]['observed']['ROW_UNIFORM'] = False
        with self.assertRaises(ValueError):
            overlay.validate(graph)

    def test_tightening(self):
        record = read(RESULTS / 'probe-gate-raw.json')['attempts'][0]
        expected = record['begin']['pins']
        acquire.validate(record, expected, 0)
        natural.positive_clocks(record)
        for field in ('sclk', 'mclk'):
            for side in ('before', 'after'):
                invalid = deepcopy(record)
                invalid['end'][side][field] = '0Mhz'
                with self.assertRaises(ValueError):
                    natural.positive_clocks(invalid)
        for change in [dict(path='other'), dict(key=expected['key'] | {'uid': ''}),
                       dict(key=expected['key'] | {'index': -1}), dict(step='probe-counter')]:
            with self.assertRaises(ValueError):
                acquire.validate(record, expected | change, 0)
        permit = expected['approval']['permits']['panel']
        for lines in [[permit['line'] + ' local only', permit['issued']], [permit['line']],
                      [permit['line'], permit['issued']] * 2]:
            with self.assertRaises(ValueError):
                worker.authorize(acquire.PERMITS, lines, expected['approval']['checked'])
