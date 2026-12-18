"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_g1_score.py"""

from math import expm1
from unittest import TestCase

from add11 import g1_receipts, g1_replay, g1_score, g1_stop
from graph_origami.evidence import sha
from perfwave9.panel import compact


def pair(effect, control=0., mirror=0.):
    return dict(ST=dict(observed=effect, floor=0.), SU=dict(observed=control, floor=mirror))


class ResolutionTest(TestCase):
    def test_leave_one_out_absolute_log_floor(self):
        drifts = {'case': .4, 'left': .01, 'right': .04}
        result = g1_score.resolution('case', pair(-3.5), pair(4.), drifts)
        self.assertEqual(result['between_log'], .035)
        self.assertEqual(result['between_pp'], 100 * expm1(.035))
        self.assertTrue(result['resolved'])
        self.assertFalse(result['confirmed'])
        self.assertFalse(g1_score.resolution('case', pair(3.5), pair(4.), drifts)['resolved'])
        drifts['left'] = .08
        self.assertFalse(g1_score.resolution('case', pair(-5.), pair(-4.), drifts)['resolved'])

    def test_control_and_mirrors_are_strict(self):
        for sample in (pair(6., -6.), pair(6., 6.), pair(6., mirror=6.), pair(-2.9)):
            result = g1_score.resolution('case', sample, pair(10.), {'case': 0., 'other': 0.})
            self.assertFalse(result['resolved'])

    def test_replay_requires_exact_control_fingerprints(self):
        gates = {arm: [[8, 'bits']] * 4 for arm in 'STU'}
        slots = [[1.] * 32, [.9] * 32]
        run = dict(failed=False, gates=gates, pairs=dict(ST=slots, SU=slots))
        self.assertEqual(g1_score.measurements(run, gates)['ST']['observed'], 0.)
        gates['U'][1] = [8, 'other']
        with self.assertRaisesRegex(ValueError, 'gate'):
            g1_score.measurements(run, gates)

    def test_unresolved_calls_remain_in_magnitude_and_precision(self):
        rows = []
        for case, change in [('a', -1.), ('b', -15.)]:
            row = g1_score.resolution(case, pair(change), pair(change), {'a': .01, 'b': .01})
            rows.append(dict(row, case=case, predicted_pct={'F0': -18., 'zero': 0.},
                             direction='GA2/g1', dtype='f16', layout='NN', size_class='small/shortK'))
        result = g1_score.populations(rows)
        primary = result['GA2']
        self.assertEqual(primary['contrast']['n'], 2)
        self.assertEqual(primary['methods']['F0']['gains']['precision'], .5)
        self.assertEqual(primary['methods']['F0']['resolved'], 1)
        self.assertFalse(primary['methods']['F0']['s94']['held_out_cell'])
        self.assertTrue(result['direction:GA2/g1']['methods']['F0']['s94']['held_out_cell'])


class ReceiptsTest(TestCase):
    def test_cover_excludes_either_shared_identity_not_just_exact_pairs(self):
        panel = [dict(code='used', shape=[1, 2, 1, 4])]
        supply = panel + [dict(code='used', shape=[1, 3, 1, 4]), dict(code='other', shape=panel[0]['shape'])]
        self.assertEqual(g1_stop.coverage(panel, supply),
                         dict(registered=1, candidates=3, code_only=1, shape_only=1, both=1, neither=0))
        supply.append(dict(code='other', shape=[1, 3, 1, 4]))
        self.assertEqual(g1_stop.coverage(panel, supply)['neither'], 1)

    def test_stopped_repeats_cannot_be_scored_or_replaced(self):
        jobs = dict(replicate=['a', 'b'], jobs={'b': dict(command='bound')})
        permit = dict(start_sha256='start', failed_raw='prior')
        stop = dict(schema='eval11/gf-stop/1', phase='repeat', case='b', sealed=2, unsealed=1, remaining=1,
                    commit=g1_replay.RECOVERY, command_sha256=sha(b'bound'), stdout_bytes=0, stderr_bytes=0,
                    artifacts={'start.json': 'start', 'e42-before-first-gate.raw': 'prior'}, raw_sha256=sha(b'\nSTDERR\n'))
        self.assertEqual(g1_stop.boundary(stop, jobs, permit),
                         dict(planned=4, sealed=2, unsealed=1, missing=1, failed_process=4, scored=0))
        for key, change in [('phase', 'first'), ('remaining', 0), ('unsealed', 0), ('stdout_bytes', 1)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                g1_stop.boundary(dict(stop, **{key: change}), jobs, permit)

    def test_unlogged_or_reordered_replicas(self):
        jobs = dict(replicate=['a'], jobs=dict(a=dict(command='bound')))
        start = dict(commit='pin', freeze='seal', jobs_sha256=sha(compact(jobs)), mode='measure')
        records, chunks = [], []
        for index, phase in enumerate(('first', 'repeat')):
            entry = dict(case='a', phase=phase, rc=0, device=g1_receipts.DEVICE, command_sha256=sha(b'bound'),
                         start_ns=100 + 2 * index, end_ns=101 + 2 * index, failed=False)
            records.append(entry)
            chunks.append(dict(offset=index, count=1, phase=phase, freeze='seal', commit='pin', lock_s=2.,
                               receipts_sha256=sha(compact(entry))))
        evidence = dict(start=start, records=records, chunks=chunks)
        self.assertEqual(g1_receipts.chunks(evidence, jobs, 'seal')['total_s'], 4.)
        with self.assertRaisesRegex(ValueError, 'unlogged'):
            g1_receipts.chunks(dict(evidence, chunks=chunks[:-1]), jobs, 'seal')
        with self.assertRaisesRegex(ValueError, 'order'):
            g1_receipts.chunks(dict(evidence, records=records[::-1]), jobs, 'seal')
        records[1]['case'] = 'new'
        with self.assertRaisesRegex(ValueError, 'order'):
            g1_receipts.chunks(evidence, jobs, 'seal')

    def test_exact_controller_boundaries_in_first_and_repeat(self):
        jobs = dict(replicate=['a', 'b', 'c'], jobs={name: dict(command='bound') for name in 'abc'})
        start = dict(commit='pin', freeze='seal', jobs_sha256=sha(compact(jobs)), mode='measure')
        records, chunks = [], []
        for index, case in enumerate('abcabc'):
            phase = 'first' if index < 3 else 'repeat'
            entry = dict(case=case, phase=phase, rc=0, device=g1_receipts.DEVICE, command_sha256=sha(b'bound'),
                         start_ns=100 + 2 * index, end_ns=101 + 2 * index, failed=False)
            records.append(entry)
            chunks.append(dict(offset=index, count=1, phase=phase, freeze='seal', commit='pin', lock_s=2.,
                               receipts_sha256=sha(compact(entry))))
        resumed = dict(start=start, records=records, chunks=chunks, continuation=dict(commit='next'))
        with self.assertRaisesRegex(ValueError, 'unbound'):
            g1_receipts.chunks(resumed, jobs, 'seal')
        with self.assertRaisesRegex(ValueError, 'unsealed'):
            g1_receipts.chunks(resumed, jobs, 'seal', resume_at=1)
        for chunk in chunks[1:]:
            chunk['commit'] = 'next'
        self.assertEqual(g1_receipts.chunks(resumed, jobs, 'seal', resume_at=1)['records'], 6)
        with self.assertRaisesRegex(ValueError, 'boundary'):
            g1_receipts.chunks(resumed, jobs, 'seal', resume_at=6)
        for chunk in chunks[4:]:
            chunk['commit'] = 'last'
        check = dict(resume_at=1, repeat_epoch=(4, 'last'))
        self.assertEqual(g1_receipts.chunks(resumed, jobs, 'seal', **check)['records'], 6)
        for offset, revision in [(2, 'last'), (4, 'next'), (5, 'last'), (6, 'last')]:
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                g1_receipts.chunks(resumed, jobs, 'seal', resume_at=1, repeat_epoch=(offset, revision))
        chunks[-1]['commit'] = 'third-attempt'
        with self.assertRaisesRegex(ValueError, 'unsealed'):
            g1_receipts.chunks(resumed, jobs, 'seal', **check)
        chunks[-1]['commit'] = 'last'
        chunks[0]['commit'] = 'next'
        with self.assertRaisesRegex(ValueError, 'unsealed'):
            g1_receipts.chunks(resumed, jobs, 'seal', **check)

    def test_interruption_never_promotes_timed_calls(self):
        record = dict(raw_sha256='repeatable', start_ns=1, end_ns=2, phase='gate', pairs={})
        stop = dict(mode='gate', timed_calls=0, unsealed=[record] * 12, sealed=216)
        records = [None] * 216 + [dict(record, start_ns=4, end_ns=5) for _ in range(12)]
        g1_receipts.interrupted(records, stop)
        with self.assertRaisesRegex(ValueError, 'untimed'):
            g1_receipts.interrupted(records, dict(stop, timed_calls=1))
        records[-1]['raw_sha256'] = 'different'
        with self.assertRaisesRegex(ValueError, 'gate'):
            g1_receipts.interrupted(records, stop)

    def test_continuation_requires_both_prefix_hashes_and_the_next_command(self):
        start = dict(commit='pin', freeze='seal', jobs_sha256='jobs')
        first = dict(case='a', phase='first', end_ns=10)
        command = dict(case='b', phase='first', command_sha256='cmd')
        restored = dict(command, start_ns=13, raw_sha256='complete')
        evidence = dict(start=start, records=[first, restored], chunks=[dict(time='now', count=1, offset=0)])
        counts = dict(BIND=3, PACK=0, GATE=0, PAIR=0, SLOT=0, CALLS=0, END=0)
        stop = dict(start, **command, schema='eval11/gf-pause/1', error='No space left on device', mode='measure',
                    stdout_counts=counts, sealed=1, chunks=1, pending=1, failed_raw_sha256='partial',
                    receipts_sha256=sha(compact(first)), ledger_sha256=sha(b'{"count": 1, "offset": 0, "time": "now"}\n'))
        self.assertEqual(g1_replay.resumed(evidence, stop)['gap_s'], 3e-9)
        gate = dict(stop, mode='gate', unsealed=[dict(case='b', phase='gate')])
        with self.assertRaisesRegex(ValueError, 'receipt prefix'):
            g1_receipts.prefix(evidence, gate)
        gate['receipts_sha256'] = sha(compact(first) + compact(gate['unsealed'][0]))
        self.assertEqual(g1_receipts.prefix(evidence, gate), 1)
        for key, change in [('case', 'a'), ('command_sha256', 'new'), ('failed_raw_sha256', 'complete'),
                            ('stdout_counts', dict(counts, SLOT=1)), ('pending', 2), ('commit', 'changed'),
                            ('receipts_sha256', 'new'), ('ledger_sha256', 'new')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                g1_replay.resumed(evidence, dict(stop, **{key: change}))
        evidence['chunks'][0]['count'] = 2
        with self.assertRaisesRegex(ValueError, 'prefix'):
            g1_replay.resumed(evidence, stop)

    def test_only_the_published_controller_can_change_between_epochs(self):
        start = dict(prices={'owner': 'forecast'}, driver='original', probe='probe', commit='base')
        publication = dict(branch='origin/pt/codex-eval11', revision='pin', committed='2026-12-17T22:00:01-08:00',
                           pushed='2026-12-17T22:00:02-08:00', verified_at='2026-12-17T22:00:03-08:00')
        continuation = dict(start, driver='new', commit='pin', publication=publication)
        chunks = [dict(offset=0, count=1), dict(offset=1, count=1)]
        records = [dict(end_ns=1), dict(start_ns=2_000_000_000_000_000_000)]
        evidence = dict(start=start, continuation=continuation, chunks=chunks, records=records)
        pause = dict(chunks=1, sealed=1)
        permit = dict(prices=start['prices'], driver='new', guard='guard', start_sha256=sha(compact(start)),
                      canonical_ledger=sha(compact(chunks[0])))
        self.assertEqual(g1_replay.controller(evidence, pause, permit)['publication'], publication)
        for key in ('prices', 'probe', 'driver', 'commit'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'controller'):
                altered = dict(evidence, continuation=dict(continuation, **{key: 'other'}))
                g1_replay.controller(altered, pause, permit)
        publication['verified_at'] = publication['committed']
        with self.assertRaisesRegex(ValueError, 'chronology'):
            g1_replay.controller(evidence, pause, permit)

    def test_scorecard_matches_all_frozen_margins(self):
        common = dict(n=2, methods={}, resolved=1, median_floor_pp=4., median_observed_pct=8., always_slower={})
        comparison = dict(difference=-.1, interval95=[-.2, .01])
        result = dict(common, contrast=comparison)
        projected = dict(common, comparisons={'F0 minus zero': comparison.copy()})
        report = dict(primary=dict(GA2=comparison), summaries=dict(GA2=projected), cells={'GA2/g1': projected},
                      restricted={'GA2/size_class/small/shortK': projected})
        results = {'GA2': result, 'direction:GA2/g1': result, 'size_class:small/shortK': result}
        g1_replay.cross_check(results, report)
        projected['comparisons']['F0 minus zero']['difference'] = .1
        with self.assertRaisesRegex(ValueError, 'margin'):
            g1_replay.cross_check(results, report)

    def test_d23_checks_sealed_only_digest_and_both_ledger_encodings(self):
        start, continuation = dict(commit='base', probe='same'), dict(commit='second')
        publication = dict(branch='origin/pt/codex-eval11', revision='third', committed='2026-12-17T23:20:01-08:00',
                           pushed='2026-12-17T23:20:02-08:00', verified_at='2026-12-17T23:20:03-08:00')
        last = dict(start, commit='third', driver='final', publication=publication)
        chunks = [dict(time='now', offset=0, count=1), dict(offset=1, count=1)]
        records = [dict(end_ns=10), dict(start_ns=2_000_000_000_000_000_000)]
        evidence = dict(start=start, continuation=continuation, resolution=last, records=records, chunks=chunks)
        artifacts = {'ledger/ledger.jsonl': sha(b'{"count": 1, "offset": 0, "time": "now"}\n'),
                     'start.json': sha(compact(start)), 'continuation.json': sha(compact(continuation))}
        stop = dict(sealed=1, unsealed=1, chunks=1, artifacts=artifacts, commit='second')
        permit = dict(receipts_sha256=sha(compact(records[0])), chunks_sha256=sha(compact(chunks[0])),
                      driver='final', guard='guard', stop='stop', pending=1, pending_sha256='remaining')
        self.assertEqual(g1_replay.final_repeat(evidence, stop, permit)['fresh_repeats'], 1)
        for key in ('receipts_sha256', 'chunks_sha256', 'driver'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                g1_replay.final_repeat(evidence, stop, dict(permit, **{key: 'changed'}))
        for key in artifacts:
            with self.subTest(key=key), self.assertRaises(ValueError):
                g1_replay.final_repeat(evidence, dict(stop, artifacts={**artifacts, key: 'changed'}), permit)
