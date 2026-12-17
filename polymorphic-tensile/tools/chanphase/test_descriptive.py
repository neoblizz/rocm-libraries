"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m unittest chanphase.test_descriptive (synthetic only)."""

import unittest

from chanphase import descriptive, phase
from chanphase.test_phase import fixture


def synthetic(error=None, other_short=False):
    for ordinal, (site, matrices) in enumerate(fixture(error), 1):
        if ordinal == 5436 or (other_short and ordinal == 5450):
            for domain, row in enumerate(matrices[1]):
                row[row.index(20000)] = 480 if domain == 7 else 19954
        yield site, matrices


class TestDescriptive(unittest.TestCase):
    def test_whole_page(self):
        data = descriptive.describe(synthetic((5435, 2)))
        self.assertEqual(data['scorer']['totals']['challenge_wrong'], 0)
        self.assertEqual(data['scorer']['first_errors'], [])
        self.assertEqual(data['scorer']['minimum_distinct_labels'], 16)
        self.assertEqual(len(phase.sites()), 5824)

    def test_next_page_not_shifted(self):
        data = descriptive.describe(synthetic((5450, 6)))
        witness, = data['original_first_errors']
        self.assertEqual((witness['ordinal'], witness['role'], witness['page'], witness['xcd']), (5450, 'C', 121, 6))
        self.assertEqual(data['scorer']['totals']['challenge_wrong'], 1)

    def test_exclusion_cannot_grow(self):
        with self.assertRaisesRegex(ValueError, 'additional unsupported page'):
            descriptive.describe(synthetic(other_short=True))
