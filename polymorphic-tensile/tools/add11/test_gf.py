"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m pytest -q tools/add11/test_gf.py"""

from unittest import TestCase

from add11 import g1_gf as gf, g1_pilot, g1_wire
from graph_origami.evidence import parse
from graph_origami.panel import uid_string
from perfwave9 import schedule
from perfwave9.panel import compact


class IdentityTest(TestCase):
    def setUp(self):
        entry = dict(index=77, uid='35561', symbol='symbol', body='body', code='code')
        self.directory = {77: entry}
        self.blocked = {field: set() for field in gf.AXES}
        shape = [24, 80, 1, 128]
        sample = dict(entry, file='table', shape=shape, id='gs-5', ga=2, natural=1, parts=2, stored=-1)
        self.supply = {('table', 77, tuple(shape)): sample}
        problem = 'gfx1201|24|80|128|1'
        uid = uid_string(35561)
        case = 'gf11-' + gf.sha(compact([11007, uid, problem]))[:16]
        self.row = dict(sample, uid=uid, problem=problem, id=case)

    def identify(self, *rows):
        return gf.identify(rows, self.supply, self.directory, self.blocked)

    def test_pack_input_uses_decimal_uid_and_new_case(self):
        sample, = self.identify(self.row)
        self.assertEqual(sample['uid'], '35561')
        self.assertEqual(sample['id'], self.row['id'])
        self.assertNotIn('problem', sample)

    def test_no_registration_substitution(self):
        for field, value in [('id', 'gs-5'), ('uid', '35561'), ('file', 'another'), ('code', 'other'),
                             ('parts', 1), ('problem', 'gfx1201|24|80|1|128'), ('shape', [24, 80, 128, 1])]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.identify(dict(self.row, **{field: value}))
        with self.assertRaisesRegex(ValueError, 'repeated'):
            self.identify(self.row, self.row)

    def test_pilot_or_historical_alias_is_disqualifying(self):
        for field, value in dict(self.directory[77], problem=self.row['problem']).items():
            self.blocked[field].add(value)
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'exposed or repeated ' + field):
                self.identify(self.row)
            self.blocked[field].clear()

    def test_control_is_cloned_but_not_priced(self):
        frame = parse(g1_pilot.PILOT.read_bytes())['frame']
        bound = g1_wire.bind(frame, g1_pilot.PACKETS.read_text())
        commands = {}
        for row in frame['rows']:
            ends = bound[row['id']]
            commands[row['id']] = dict(command=schedule.command(row, dict(ends, U=ends['S']), ['SU', 'ST']),
                                       packets_sha256=gf.sha(compact(ends)))
        digests = {case: gf.sha(compact(ends)) for case, ends in bound.items()}
        jobs = dict(jobs=commands, bound_arms_sha256=digests.copy(), bound_map_sha256=gf.sha(compact(digests)))
        self.assertEqual(gf.binding(frame, bound, jobs), digests)
        digests['g1-00'] = gf.sha(compact(dict(bound['g1-00'], U=bound['g1-00']['S'])))
        jobs['bound_map_sha256'] = gf.sha(compact(digests))
        with self.assertRaisesRegex(ValueError, 'ST map'):
            gf.binding(frame, bound, jobs)
        jobs['bound_map_sha256'] = gf.sha(compact(jobs['bound_arms_sha256']))
        jobs['bound_arms_sha256'] = digests
        with self.assertRaisesRegex(ValueError, 'ST map'):
            gf.binding(frame, bound, jobs)
        commands['g1-00']['command'] = commands['g1-00']['command'].replace(' U ', ' T ')
        with self.assertRaisesRegex(ValueError, 'serialized dispatch'):
            gf.binding(frame, bound, jobs)
