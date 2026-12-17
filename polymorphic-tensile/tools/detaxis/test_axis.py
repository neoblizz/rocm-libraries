"""Usage: cd polymorphic-tensile; PYTHONPATH=tools:tools/demand python3 -B -m unittest detaxis.test_axis."""

import unittest

from detaxis.axis import compare, predict
from detaxis import retro
from detaxis.cpu import check_packets, report
from detaxis.registry import OUT
from graph_origami.evidence import encode, parse


class AxisTests(unittest.TestCase):
    cell = dict(arch='gfx942', batch=1, GSU=1, M=512, N=256, K=1024, MT0=64, MT1=64, DU=64,
                transA='T', transB='N', dtype='f16', dtypeB='f16', layoutA='natural')
    size = dict(staggerU=8, staggerUMapping=0, staggerStrideShift=1, PrefetchGlobalRead=2,
                macroTile=[64, 64, 1], depthU=64, globalSplitUCoalesced=False,
                globalSplitUWorkGroupMappingRoundRobin=False)
    word = 0x01080001

    def test_crossed(self):
        for left, right in ('TN', 'TT', 'NN', 'NT'):
            for mapping, axis in enumerate(('cols', 'rows')):
                prediction = predict(dict(self.cell, transA=left, transB=right), dict(self.size, staggerUMapping=mapping),
                                     self.word | mapping << 29)
                self.assertEqual(prediction['preserved'], [axis])
                self.assertEqual(compare(prediction, dict(rows=0, cols=0))['violations'], [])
                self.assertEqual(compare(prediction, dict(rows=1, cols=1))['violations'], [axis])

    def test_inactive(self):
        for field in [dict(M=63), dict(K=128)]:
            self.assertEqual(predict(self.cell | field, self.size, self.word)['preserved'], ['rows', 'cols'])

    def test_fail_closed(self):
        for fields in [dict(GSU=2), dict(batch=True), dict(M=1), dict(DU=32)]:
            with self.assertRaises(ValueError):
                predict(self.cell | fields, self.size, self.word)
        for fields in [dict(staggerUMapping=1), dict(staggerUMapping=False), dict(staggerU=3)]:
            with self.assertRaises(ValueError):
                predict(self.cell, self.size | fields, self.word)
        for invalid in [dict(rows=0), dict(rows=-1, cols=0), dict(rows=False, cols=0)]:
            with self.assertRaises(ValueError):
                compare(dict(preserved=['rows']), invalid)

    def test_reproduce(self):
        self.assertEqual(encode(retro.document()), retro.OUTPUT.read_bytes())

    def test_cpu_ab(self):
        for cohort in ('axis', 'column'):
            plan = parse((OUT / f'{cohort}.json').read_bytes())
            self.assertEqual(encode(report(plan, False)), (OUT / f'cpu-{cohort}.json').read_bytes())

    def test_disjoint_column(self):
        from detaxis.column import identities, stratum
        prior = set()
        for cohort in ('axis', 'column'):
            plan = parse((OUT / f'{cohort}.json').read_bytes())
            for row in plan['rows']:
                keys = identities(row, plan['kernels'][row['uid']])
                if cohort == 'column':
                    self.assertEqual(row['stratum'], stratum(row))
                    self.assertTrue(prior.isdisjoint(keys))
                prior.update(keys)

    def test_bad_packets(self):
        for field in ('index', 'symbol', 'body', 'uid', 'grid', 'problem', 'launch', 'predictions'):
            plan = parse((OUT / 'axis.json').read_bytes())
            row = plan['rows'][0]
            if field == 'launch':
                row[field][-1] = row[field][-1][:-2] + '01'
            elif field == 'predictions':
                row[field]['flip']['preserved'] = ['cols', 'rows']
            else:
                row[field] = plan['rows'][1][field]
            with self.subTest(field=field), self.assertRaises((ValueError, KeyError)):
                check_packets(plan)
