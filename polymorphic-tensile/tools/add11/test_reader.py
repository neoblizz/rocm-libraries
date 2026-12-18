"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_reader.py"""

import unittest

from add11 import reader


def transcript(post):
    grids = {'S': [(17, 128)], 'T': [(34, 128)]}
    if post:
        grids['T'].append((2, 256))
    lines, rows = [], []

    def visit(arm):
        for stage, (groups, width) in enumerate(grids[arm]):
            index = len(rows)
            rows.append(dict(id=index, agent=1, queue=2, kernel=101 + stage, groups=groups, width=width,
                             start=2 * index, end=2 * index + 1, counts=[groups * (width // 64), index]))

    for arm in 'SSTT' * 4:
        visit(arm)
    for block, order in enumerate(['ST', 'TS'] * 3):
        for slot, arm in enumerate(order):
            calls = 8 + 5 * (block + 1)
            lines.append(f'COUNT {block} {slot} {int(arm == "T")} {calls} {calls if post and arm == "T" else 0}')
            for _ in range(5):
                visit(arm)
    lines.extend(['CALLS S 38 0', 'CALLS T 38 ' + ('38' if post else '0'), 'END test'])
    return iter(lines), rows, 'test', grids


class ReaderTest(unittest.TestCase):
    def test_gate_then_alternating_fifth(self):
        for post in (False, True):
            visits, refused = reader.visits(*transcript(post))
            self.assertEqual(len(visits), 6)
            self.assertEqual(refused, [])
            self.assertEqual([item['S'][0] for item in visits[:2]], [28, 53] if post else [20, 35])
            self.assertEqual('Tp' in visits[0], post)
            if post:
                self.assertTrue(all(visit['Tp'][0] == visit['T'][0] + 1 for visit in visits))

    def test_never_rescale(self):
        data = transcript(True)
        data[1][-1]['counts'][0] *= 2
        self.assertEqual(reader.visits(*data)[1], [[5, 'S', 0, 68, 34]])

    def test_mismatched_geometry_and_gate(self):
        for index in (0, -2):
            data = transcript(True)
            data[1][index]['groups'] += 1
            with self.assertRaises(ValueError):
                reader.visits(*data)
