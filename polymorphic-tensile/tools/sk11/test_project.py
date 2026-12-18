"""Usage: tools/sk11/cpu.sh test. Exercise projection only on disclosed K3 bodies."""

from copy import deepcopy
import unittest

from graph_origami.evidence import parse, sha
from perfwave9.panel import compact
from sk11 import controller, jobs, packets, project


class Projection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        forecast = parse(controller.FREEZE.read_bytes())
        cls.caveat = forecast['caveat']
        cls.bills = forecast['predictions']
        cls.rows = parse(packets.EXPOSED.read_bytes())['rows']

    def test_finite_is_not_enough(self):
        passed = []
        for row in self.rows:
            bill = self.bills[row['id']]
            if any(bill['hints']):
                with self.assertRaisesRegex(ValueError, 'unsupported'):
                    project.project(row, bill, self.caveat)
            else:
                output = project.project(row, bill, self.caveat)
                self.assertEqual(output['delta_pct']['gsu_strict']['edit'], [bill['F0']['delta_pct'], 0.])
                self.assertEqual(output['bill_sha256'], sha(compact(bill)))
                passed.append(row['kind'])
        self.assertCountEqual(passed, ['tree'] * 12 + ['parallel'] * 7)

    def test_packet_and_price_drift(self):
        row = next(item for item in self.rows if item['kind'] == 'parallel' and not any(self.bills[item['id']]['hints']))
        frozen = self.bills[row['id']]
        for path, value in [(('endpoints', 'S', 'packets'), frozen['endpoints']['T']['packets']),
                            (('endpoints', 'T', 'parts'), row['parts']), (('F0', 'delta_pct'), 0.),
                            (('zero', 'delta_pct'), 1.), (('body',), 'other')]:
            bill = deepcopy(frozen)
            entry = bill
            for key in path[:-1]:
                entry = entry[key]
            entry[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                project.project(row, bill, self.caveat)

    def test_offer_and_command(self):
        row = self.rows[0]
        command = jobs.command(row, aa=False)
        offered = dict(id=row['id'], uid=row['uid'], row_sha256=sha(compact(row)), command_sha256=sha(command.encode()))
        project.check_offer(row, offered, command)
        with self.assertRaisesRegex(ValueError, 'S/T command'):
            project.check_offer(row, offered, jobs.command(row, aa=True))
        with self.assertRaisesRegex(ValueError, 'row differs'):
            project.check_offer(row, dict(offered, uid='other'), command)

    def test_no_partial_or_replacement_roster(self):
        with self.assertRaisesRegex(ValueError, 'L15 draw'):
            project.check_roster(self.rows, {row['id']: row for row in self.rows})
        with self.assertRaisesRegex(ValueError, 'duplicate key'):
            project.check_roster(self.rows * 4, {})

    def test_no_label_reader(self):
        self.assertEqual(set(project.FILES), {'plan', 'jobs', 'packets', 'screen', 'gate'})
        with self.assertRaises(KeyError):
            project.registered(project.REGISTRATION, 'labels')
        with self.assertRaisesRegex(ValueError, 'gate commit'):
            project.admission('other-panel')

    def test_complete_blind_gate(self):
        cases = parse(controller.GATE.read_bytes())['cases']
        for record in cases.values():
            del record['gates']['A']
        gate = dict(schema='eval11/blind/1', device='DEVICE gfx942 304 synthetic', run={'codes': [0, 0]},
                    rows=cases, replicates={})
        project.check_blind(cases, gate)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            project.check_blind(cases, dict(gate, rows={}))
        for replacement in ({'failed': ['S']}, {'pairs': {'ST': []}}, {'gates': {'S': [], 'T': []}}):
            bad = deepcopy(gate)
            next(iter(bad['rows'].values())).update(replacement)
            with self.assertRaisesRegex(ValueError, 'gate failure'):
                project.check_blind(cases, bad)
