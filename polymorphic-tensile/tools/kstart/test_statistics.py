#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest kstart.test_statistics."""

from math import expm1, log1p
from unittest import TestCase

from kstart.statistics_panel import score, summarize


def sample(index, log_change, forecast=0., floor=.02):
    return dict(id=index, uid=index, body=index, problem=index, index=index, symbol=index, starts=2, axis='MN'[index % 2],
                lane='bare' if index % 2 else 'scheduled', active=dict(log=log_change, floor=floor),
                sham=dict(log=0., floor=floor), adjusted=dict(log=log_change, floor=floor), refusal=None,
                prices=dict(stock=0., ext=0., kstart=100 * expm1(forecast), zero=0.))


class Score(TestCase):
    def test_paired_medians_not_median_difference(self):
        rows = [sample(0, .1, .1), sample(1, .2, .1), sample(2, .3, 0.)]
        table = summarize(rows, 'uid')
        self.assertAlmostEqual(table['contrasts']['kstart-zero']['gap'], -.1)
        changed = summarize([sample(0, .1, -.1), sample(1, .2, .2), sample(2, .3, .4)], 'uid')
        self.assertAlmostEqual(changed['contrasts']['kstart-zero']['gap'], -.1)
        self.assertNotAlmostEqual(changed['contrasts']['kstart-zero']['gap'], -.2)
        self.assertIsNone(table['models']['zero']['rank']['spearman'])
        self.assertAlmostEqual(table['models']['kstart']['rank']['spearman'], -.8660254037844386)

    def test_exact_null_boundaries_and_missing(self):
        rows = [sample(0, .02), sample(1, -.04), dict(sample(2, .1), refusal='unpriced')]
        table, decision = score(rows)
        self.assertFalse(decision['supported'])
        self.assertEqual(decision['verdict'], 'tie')
        stats = table['uid']['all']['active']['resolution']
        self.assertEqual(stats['1']['planned']['fraction'], 1 / 3)
        self.assertEqual(stats['1']['complete']['fraction'], .5)
        self.assertEqual(stats['2']['complete']['hits'], 0)
        self.assertEqual(table['uid']['all']['contrasts']['kstart-ext']['ci'], [0., 0.])
        self.assertEqual(table['uid'], table['problem'])

    def test_refuse_invalid_prices_or_keys(self):
        row = sample(0, .01)
        with self.assertRaises(ValueError):
            score([row, row])
        with self.assertRaises(ValueError):
            score([dict(row, prices=dict(row['prices'], zero=.001))])
        with self.assertRaises(ValueError):
            score([sample(0, .1, floor=0)])
        for field in ('index', 'uid'):
            with self.assertRaises(ValueError):
                score([dict(row, **{field: None})])

    def test_percent_tails_strict_and_planned(self):
        rows = [sample(index, log1p(value)) for index, value in enumerate([-.101, -.10, .10, .101])]
        stats = summarize([*rows, dict(sample(4, 1), refusal='busy')], 'uid')
        self.assertEqual(stats['tail']['planned']['fraction'], .4)
        self.assertEqual(stats['tail']['complete']['fraction'], .5)
        self.assertEqual(stats['active']['resolution']['2']['faster_planned']['fraction'], .4)
        with self.assertRaises(ValueError):
            summarize([dict(rows[0], starts=1)], 'uid')
