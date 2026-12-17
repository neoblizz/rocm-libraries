#!/usr/bin/env python3
"""Usage: python3 tools/test_codex_mech.py -v. No device, no optimizer."""

from copy import deepcopy
from dataclasses import replace
import unittest

from codex_mech import (LOCAL, PRIOR, SKINNY, WHOLE, Services, Tile, split_ratio, split_terms,
                        stream_ratio, stream_terms)
from codex_mech_graph import OUT, admitted_work, overlay, prior, validate
from codex_mech_local import read as local_read, sha
from codex_mech_id import gates


class Admission(unittest.TestCase):
    def test_gate_receipts(self):
        local, remote = gates()
        self.assertEqual(local, (OUT / 'gate.txt').read_bytes())
        self.assertEqual(remote, (OUT / 'sk-gate.jsonl').read_bytes())

    def test_contradictory_hash(self):
        raw = (OUT / 'gate.txt').read_bytes()
        digests = {row.split()[3]: row.split()[-1] for row in raw.splitlines() if row.startswith(b'GATE ')}
        for original, corrupt in [(digests[b'rows'], digests[b'exact']),
                                  (digests[b'cols'], sha(bytes(2 * LOCAL.rows * LOCAL.cols)).encode())]:
            self.assertEqual(raw.count(original), 2)
            with self.assertRaisesRegex(ValueError, 'digest contradicts'):
                local_read(raw.replace(original, corrupt))


class Structure(unittest.TestCase):
    def test_zero_private_and_saturated(self):
        base, edit = (split_terms(LOCAL, 2, parts) for parts in (1, 2))
        self.assertEqual([base['pairs'], edit['pairs']], [1, 1])
        self.assertEqual([base['shortfall'], edit['shortfall']], [3, 1])
        inactive = Services(rdna_private=0)
        self.assertLess(split_ratio(base, edit), 1)
        self.assertGreater(split_ratio(base, edit, inactive), 1)
        for rows in (64 * 96, 65 * 96):
            full = replace(LOCAL, rows=rows)
            base, edit = (split_terms(full, 2, parts) for parts in (1, 2))
            self.assertEqual(split_ratio(base, edit), split_ratio(base, edit, inactive))

    def test_period(self):
        for depth, factor in [(64, 8), (192, 8), (256, 2)]:
            cell = replace(LOCAL, rows=64 * 96, depth=12288, step=depth)
            self.assertEqual(split_terms(cell, 2, factor // 2)['replay'], 0)
            self.assertGreater(split_terms(cell, 2, factor)['replay'], 0)
            self.assertEqual(split_terms(cell, 2, factor, True)['replay'], 0)

    def test_fragment_counts_by_iteration(self):
        for total, steps, grid, sk_tiles in [(416, 48, 277, 416), (714, 16, 286, 428),
                                            (5, 13, 12, 5), (304, 12, 304, 304), (6, 1, 3, 3)]:
            tile = Tile(total, 1, steps, 1, 1, 1, 1, 1)
            work = stream_terms(tile, grid, sk_tiles, 1, 'tree')
            groups, extras = divmod(sk_tiles * steps, grid)
            units = iter(range(sk_tiles * steps))
            workers = [{next(units) // steps for _ in range(groups + (worker < extras))}
                       for worker in range(grid)]
            self.assertEqual(work['segments'], total - sk_tiles + sum(map(len, workers)))
            self.assertEqual(work['peak_segments'], (total - sk_tiles) // grid + max(map(len, workers)))
            self.assertEqual(work['cuts'], sum(map(len, workers)) - sk_tiles)
            self.assertEqual(work['rounds'], max(sum(index in owned for owned in workers) - 1
                                                  for index in range(sk_tiles)))
            self.assertGreaterEqual(work['longest'], work['avg_sk'] - 1e-12)
            if total == 416:
                self.assertEqual(work['cuts'], 150)

    def test_owner_wait(self):
        cell = Tile(1, 1, 12, 1, 1, 1, 2, 2)
        work = stream_terms(cell, 4, 1, 1, 'tree')
        self.assertEqual(work['longest'], 3 + 1 + 3)
        self.assertEqual(work['fix_bytes'], 24)
        self.assertEqual(work['rounds'], 3)

    def test_parallel_transfer_not_cut(self):
        cell = Tile(19, 1, 236, 1, 1, 1, 2, 2)
        work = stream_terms(cell, 304, 16, 16, 'parallel(DP)')
        self.assertEqual(work['cuts'], 285)
        self.assertEqual(work['fix_bytes'], 304 * 8)
        self.assertEqual((work['raw'], work['rounds'], work['longest']), (15, 0, 32))

    def test_whole_and_skinny(self):
        work = stream_terms(WHOLE, 304, 304, 1, 'tree')
        self.assertEqual((work['cuts'], work['rounds']), (0, 0))
        self.assertEqual(stream_ratio(work, 60), 1)
        work = stream_terms(SKINNY, 304, 152, 1, 'tree')
        self.assertEqual(work['rounds'], 1)
        self.assertLess(stream_ratio(work, 60, Services(cdna_private=1)), stream_ratio(work, 60))
        self.assertGreater(stream_ratio(work, 60, Services(cdna_private=0)), 1)

    def test_invalid_path(self):
        for args in [(304, 152, 1, 'queue'), (304, 151, 1, 'tree'), (304, 1, 1, 'parallel(DP)'),
                     (304, 152, 2, 'tree'), (305, 152, 1, 'tree'), (False, 152, 1, 'tree')]:
            with self.assertRaises(ValueError):
                stream_terms(SKINNY, *args)
        for value in (0, PRIOR.dispatch_us, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                stream_ratio({}, value)

    def test_ambiguous_extra_iters(self):
        cell = Tile(2, 1, 5, 1, 1, 1, 1, 1)
        self.assertEqual(stream_terms(cell, 4, 2, 1, 'tree')['cuts'], 3)
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            admitted_work(cell, 4, 2, 1, 'tree')
        self.assertEqual(admitted_work(replace(cell, depth=6), 4, 2, 1, 'tree')['cuts'], 2)
        self.assertEqual(admitted_work(cell, 4, 2, 2, 'parallel(DP)')['transfers'], 4)

    def test_overlay_and_frozen_graph(self):
        graph = overlay()
        self.assertEqual(prior()['overlay'], graph)
        damaged = deepcopy(graph)
        damaged['edges'][0]['source'] = 'Unknown'
        with self.assertRaises(ValueError):
            validate(damaged)
        graph['edges'][1]['magnitude']['params'] = ['fitted_shape']
        with self.assertRaises(ValueError):
            validate(graph)


if __name__ == '__main__':
    unittest.main()
