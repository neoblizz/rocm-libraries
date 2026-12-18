"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_predicates. Synthetic W5 terms."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import predicates
from graph_origami.evidence import sha


class PredicatesTest(unittest.TestCase):
    def setUp(self):
        self.case = dict(id='row', solution_index=123, uid='0u1', symbol=sha(b'example'), K=5560)
        self.terms = [dict(type='BoundSizeMultiple', value=32, index=-1), dict(type=predicates.XCC, value=[1, -1])]
        self.solution = dict(index=123, solutionUid=1, kernelName='example',
                             problemPredicate=dict(type='And', value=self.terms))
        self.line = 'row 123 1 example 1 1 BoundSizeMultiple:0 WorkgroupMappingXCCCheck:positive_count'

    def test_keep_multiple_refusal_and_other_terms(self):
        names, failed = predicates.inspect(self.case, self.solution, self.line)
        self.assertEqual(names, ['BoundSizeMultiple', predicates.XCC])
        self.assertEqual(failed, ['BoundSizeMultiple'])
        line = self.line.replace(':0', ':1').replace('example 1 1', 'example 0 0')
        self.assertEqual(predicates.inspect(dict(self.case, K=32), self.solution, line)[1], ['hardware', 'task'])

    def test_reject_wrong_binding_and_partial_output(self):
        for change in (dict(solution_index=124), dict(uid='0u2'), dict(symbol=sha(b'other')), dict(K=32)):
            with self.assertRaises(ValueError):
                predicates.inspect(dict(self.case, **change), self.solution, self.line)
        for line in (self.line.rsplit(' ', 1)[0], self.line.replace('BoundSize', 'Free1Size'),
                     self.line.replace('positive_count', '1')):
            with self.assertRaises(ValueError):
                predicates.inspect(self.case, self.solution, line)
        self.terms[1]['value'] = [2, -1]
        with self.assertRaisesRegex(ValueError, 'XCC'):
            predicates.inspect(self.case, self.solution, self.line)
