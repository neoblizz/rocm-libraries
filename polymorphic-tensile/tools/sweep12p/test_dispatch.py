"""Usage: tools/cover11/cpu.sh python3 -B -m unittest sweep12p.test_dispatch."""

import unittest

from sweep12p.dispatch import attribute


class Dispatch(unittest.TestCase):
    def setUp(self):
        self.sequence = [(arm, stage, (groups, 256)) for _ in range(4) for arm in 'ST' for _ in range(2)
                         for stage, groups in enumerate([1] if arm == 'S' else [2, 3])]
        self.rows = [dict(kernel=300 + stage, groups=groups, width=width, id=index, start=index * 5,
                          end=index * 5 + 4, queue=1, counts=[4 * groups])
                     for index, (_, stage, (groups, width)) in enumerate(self.sequence)]

    def test_unique(self):
        rows = self.rows + [dict(self.rows[0], id=100, kernel=22)]
        self.assertEqual(attribute(rows, self.sequence, ['SQ_WAVES_sum']),
                         {'S-main': [4, 4], 'T-main': [4, 8], 'T-helper': [4, 12]})

    def test_refusals(self):
        extra = [dict(row, kernel=row['kernel'] + 2, id=row['id'] + 50) for row in self.rows]
        for rows in (self.rows[:1], self.rows[:-1], self.rows + extra, self.rows[::-1],
                     [dict(self.rows[0], counts=[0])] + self.rows[1:]):
            with self.assertRaises(ValueError):
                attribute(rows, self.sequence, ['SQ_WAVES_sum'])
