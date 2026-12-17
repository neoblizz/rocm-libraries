#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:$BUILD/py python3 -B -m unittest kstart.test_forecast (probe fixture)."""

from copy import deepcopy
from unittest import TestCase

from kstart import frame
from guard import read
from kstart.forecast import forecast, route, verify_tranche
from kstart.registry import STORE
from kstart.score import bitwise_counts, observation
from kstart.test_probe import LAUNCH, PLAN, ROW, fixture


class Forecast(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.row = dict(ROW, axis='M', packets=frame.packets_for(LAUNCH, False))
        cls.kernel = PLAN['kernels'][ROW['uid']]
        cls.gate = dict(frame.parse_frame(fixture('gate'), LAUNCH, 'gate'), refusal=None)
        cls.timed = dict(frame.parse_frame(fixture('measure'), LAUNCH, 'measure', cls.gate['identity']), refusal=None)
        cls.rates = dict(M=None, N=None)
        cls.item = forecast(cls.row, cls.kernel, cls.gate, cls.rates)

    def test_null_and_identity(self):
        self.assertEqual(self.item['delta_pct'], dict(stock=0., ext=0., kstart=0., zero=0.))
        row = observation(self.item, self.gate, self.timed)
        self.assertEqual((row['delta_pct'], row['sham_pct']), (0., 0.))
        self.assertEqual(bitwise_counts([row])['M']['on_clean'], 1)

    def test_no_weight_on_structural_edges(self):
        plan = read(STORE / 'panel.json')
        path = route(plan)
        self.assertIn('clamp:USO1->StaggerU', path['edge_ids'])
        self.assertIn('K_START_SPREAD', path['nodes'])
        self.assertEqual(path['candidate']['magnitude'], dict(form='unpriced'))
        with self.assertRaises(ValueError):
            route(dict(plan, rates=dict(M=.01, N=None)))

    def test_bare_receipt_continuity(self):
        original = read(STORE / 'gate-bare-raw.json')
        verify_tranche(original, original)
        changed = deepcopy(original)
        changed['attempts'][0]['begin']['pins']['key']['index'] += 1
        for combined in (changed, dict(original, attempts=original['attempts'][1:])):
            with self.assertRaises(ValueError):
                verify_tranche(combined, original)

    def test_invalid_gate(self):
        changed = deepcopy(self.gate)
        changed['outputs']['cols:3']['differences'] = 1
        for gate in (changed, dict(self.gate, packets=self.gate['packets'][1:]), self.timed):
            with self.assertRaises(ValueError):
                forecast(self.row, self.kernel, gate, self.rates)

    def test_wrong_or_partial_timing(self):
        shortened = deepcopy(self.timed)
        shortened['blocks']['M'].pop()
        for sample in (None, shortened, dict(self.timed, identity='0' * 64), dict(self.timed, host=[]),
                       dict(self.timed, version=['changed']), dict(self.timed, packets=self.timed['packets'][1:])):
            with self.assertRaises(ValueError):
                observation(self.item, self.gate, sample)

    def test_refusals_are_not_zero(self):
        busy = dict(refusal='prelaunch_busy')
        refused = forecast(self.row, self.kernel, busy, self.rates)
        self.assertNotIn('delta_pct', refused)
        self.assertNotIn('delta_pct', observation(refused, busy, None))
        self.assertNotIn('delta_pct', observation(self.item, self.gate, busy))
        with self.assertRaises(ValueError):
            observation(refused, busy, self.timed)
