"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_registration. Exposed fixtures only."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import registration, supply, w2
from graph_origami.evidence import sha
from perfwave9.panel import compact


class RegistrationTest(unittest.TestCase):
    def setUp(self):
        plan, cases, proofs = w2.inputs()
        self.selected = [dict(case, index=case['solution_index'],
                              problem=supply.problem_key((case['M'], case['N'], 1, case['K'])))
                         for case in cases.values()]
        self.roster = {case['id']: case for case in self.selected}
        self.proofs = {case['index']: proofs[case['id']] for case in self.selected}
        self.digest = sha(compact(plan['jobs']))

    def check(self, rows):
        return registration.commands(rows, self.roster, self.proofs, self.digest)

    def test_rebuild_commands_only_in_registration_order(self):
        self.assertEqual(sha(compact(self.check(self.selected))), self.digest)
        with self.assertRaisesRegex(ValueError, 'order'):
            self.check(self.selected[::-1])
        with self.assertRaisesRegex(ValueError, '96'):
            registration.bind(self.selected, self.digest)

    def test_different_image_or_noncommand_field(self):
        case = self.selected[0]
        for changed in (dict(case, starts=True), dict(case, logic_index=-1), dict(case, id='unknown')):
            with self.assertRaisesRegex(ValueError, 'incumbent'):
                self.check([changed, *self.selected[1:]])
        index = case['index']
        self.proofs[index] = dict(self.proofs[index], image='0' * 64)
        with self.assertRaisesRegex(ValueError, 'job list'):
            self.check(self.selected)

    def test_duplicates_on_every_axis(self):
        first, second, *others = self.selected
        for key in ('id', *supply.AXES, 'problem'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'duplicate W ' + key):
                self.check([first, dict(second, **{key: first[key]}), *others])
