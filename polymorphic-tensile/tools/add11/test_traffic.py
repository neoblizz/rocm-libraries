"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_traffic.py"""

from collections import Counter
import unittest

from add11 import capture, traffic
from graph_origami.evidence import parse, sha


class TrafficTest(unittest.TestCase):
    def test_live_planes_and_post(self):
        for ga in (2, 3):
            self.assertFalse(any(traffic.payload(ga, 1, 17).values()))
        self.assertEqual(traffic.payload(2, 2, 17), dict(write_main=136, read_main=0, read_post=136, post=1))
        self.assertEqual(traffic.payload(3, 2, 17), dict(write_main=68, read_main=68, read_post=0, post=0))
        for invalid in ((1, 2, 1), (3, 4, 1), (2, 2, 0)):
            with self.assertRaises(ValueError):
                traffic.payload(*invalid)

    def test_exposed_census(self):
        record = parse(capture.FROZEN.read_bytes())
        jobs = capture.JOBS.read_bytes()
        self.assertEqual(record['jobs_sha256'], sha(jobs))
        predictions = record['predicted_delta']
        self.assertEqual(parse(jobs)['jobs'].keys(), predictions.keys())
        self.assertEqual(Counter(item['ga'] for item in predictions.values()), {2: 181, 3: 2467})
        self.assertEqual(len({item['body'] for item in predictions.values()}), 2648)
        chunks = capture.batches(predictions)
        self.assertEqual(list(chunks), capture.PARTS)
        self.assertEqual([len(values) for values in chunks.values()], [8] + [264] * 10)
        self.assertEqual({case: part for part, cases in chunks.items() for case in cases},
                         {case: item['chunk'] for case, item in predictions.items()})
        for item in predictions.values():
            self.assertEqual(item['delta'], traffic.payload(item['ga'], 2, item['elements']))
            self.assertEqual([item['arms'][arm]['parts'] for arm in 'ST'], [1, 2])
