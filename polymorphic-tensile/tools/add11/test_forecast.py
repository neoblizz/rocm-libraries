"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_forecast.py"""

import unittest

from add11 import forecast


class WireTest(unittest.TestCase):
    def test_exact_round_trip(self):
        arms = dict(S=[10.], T=[11.])
        methods = ['PA', 'zero']
        vector = forecast.percentages(arms, methods)
        self.assertEqual(vector, [100 * (11 / 10 - 1), 0])
        row = dict(cycles=arms, delta_pct={'gsu_strict': dict(edit=vector)})
        document = dict(rows={'case': row}, methods=methods)
        forecast.validate(document)
        vector[0] = 100 * (11 - 10) / 10
        with self.assertRaises(ValueError):
            forecast.validate(document)

    def test_invalid_proof(self):
        for costs in ([], [1., 2.], [0.], [float('nan')]):
            with self.assertRaises(ValueError):
                forecast.percentages(dict(S=costs, T=[1.]), ['PA', 'zero'])
