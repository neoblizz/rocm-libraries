"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_result. Mock W3 publication checks only."""

from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import evaluate, registration, result, wire
from cpu11.test_receipts import fixture
from cpu11.test_w_score import mock_panel


class ResultTest(unittest.TestCase):
    def test_no_observations_until_score_on_origin(self):
        with patch.object(result, 'git', return_value=''), patch.object(result.supply, 'blob') as access:
            with self.assertRaisesRegex(ValueError, 'no public'):
                result.disclosure(None, None, None)
            access.assert_not_called()

    def test_both_passes_must_reproduce_the_gate(self):
        case, proof, gate, device, _ = fixture('gate')
        case.update(index=case['solution_index'], body='mock', problem='test', file='exposed')
        source = SimpleNamespace(plan={'rows': [case]}, jobs=[wire.job(case, proof)], proofs={case['index']: proof},
                                 commands={'binding': device})
        records = {phase: [fixture(phase)[2]] for phase in wire.EVENTS}
        gates = {case['id']: gate}
        labels, observed = result.observations(source, gates, records)
        self.assertEqual(observed, [0.])
        self.assertEqual(labels[0]['repeat']['deltas']['J/H']['floor'], 0.)
        for field in ('header', 'gates', 'packets', 'identity', 'image'):
            with self.assertRaisesRegex(ValueError, 'gate drift'):
                result.observations(source, {case['id']: dict(gate, **{field: 'wrong'})}, records)
        records['repeat'] = records['first']
        with self.assertRaisesRegex(ValueError, 'pass'):
            result.observations(source, gates, records)

    def test_veto_preserves_errors_and_the_original_graph(self):
        cases, prices, first, repeat = mock_panel()
        for sample in first, repeat:
            sample[8]['deltas']['G/N']['log_ratio'] = .1
        labels = [dict(case=key, first=first[key], repeat=repeat[key]) for key in first]
        published = evaluate.evaluate(cases, prices, first, repeat, registration.BOOTSTRAP)
        source = SimpleNamespace(plan=dict(rows=cases, replicate=list(first)), prices=prices,
                                 evidence={'graph': {'sha256': 'original'}},
                                 edit=dict(predicted_delta={'id': 'frozen'}, evidence={}, measured_delta=None))
        local = result.assess(source, labels, [-.1] * len(labels), published)
        report = result.decision(source, dict(score=local, disclosure={'pin': 'synthetic'}))
        self.assertIsNone(source.edit['measured_delta'])
        self.assertEqual(report['predicted_delta'], source.edit['predicted_delta'])
        measured = report['measured_delta']
        self.assertEqual(measured['n'], 96)
        self.assertTrue(all(item['passed'] for item in measured['primary'].values()))
        self.assertFalse(measured['passed'])
        self.assertFalse(measured['dispatch'])
        self.assertIsNone(measured['new_weight'])
        self.assertEqual(measured['vetoes'], [['G/N', 8]])
        changed = deepcopy(published)
        changed['contrasts']['J/H']['both'] -= 1
        with self.assertRaisesRegex(ValueError, 'J/H'):
            result.compare(published, changed)
