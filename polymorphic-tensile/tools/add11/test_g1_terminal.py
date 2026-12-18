"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_g1_terminal.py"""

from unittest import TestCase, mock

from add11 import g1_replay, g1_terminal, replay
from graph_origami.evidence import sha
from perfwave9.panel import compact


class TerminalTest(TestCase):
    def test_descriptive_commitment_refused_before_opening_score_inputs(self):
        with mock.patch.object(replay, 'permission', return_value=('pin', dict(descriptive_only=True), {})), \
                mock.patch.object(replay, 'blob', side_effect=AssertionError('read before refusal')), \
                self.assertRaisesRegex(ValueError, 'never score'):
            g1_replay.run('sample', False)

    def test_exact_terminal_gap(self):
        cases = [str(index) for index in range(229)]
        jobs = dict(replicate=cases, jobs={case: dict(command=case) for case in cases})
        failure = dict(case='172', phase='repeat', rc=-11, start_ns=10, end_ns=11, command_sha256=sha(b'172'),
                       raw_sha256=sha(b'\nSTDERR\n'))
        stop = dict(schema='eval11/gf-terminal/1', failure=failure, first=229, repeat=168, unsealed=4, missing=57,
                    replaced=11, locks=34, sealed=397)
        evidence = dict(schema='eval11/gf-interrupted/1', terminal=stop, chunks=[{}] * 34, records=[dict(end_ns=9)] * 397)
        order = g1_terminal.boundary(evidence, jobs)
        self.assertEqual(order[:229], [('first', case) for case in cases])
        self.assertEqual(order[229:], [('repeat', case) for case in cases[:168]])
        for change in [dict(unsealed=0, repeat=172), dict(missing=56), dict(failure=dict(failure, rc=0)),
                       dict(failure=dict(failure, case='168'))]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                g1_terminal.boundary(dict(evidence, terminal=dict(stop, **change)), jobs)

    def test_first_pass_medians_never_use_repeats(self):
        plan, records, rows, gates = dict(rows=[]), [], [], {}
        for index in range(229):
            case = str(index)
            identity = dict(body=case, uid=case, logic_file='logic')
            plan['rows'].append(dict(identity, id=case))
            first, clone = dict(observed=index), dict(observed=(-1) ** index * index)
            repeat = dict(observed=500) if index < 168 else None
            rows.append(dict(identity, case=case, observed=index, first=first, clone=clone, descriptive_only=True,
                             repeat=repeat, clone_repeat=repeat))
            records.append(dict(case=case, phase='first', ST=first, SU=clone))
            if repeat:
                records.append(dict(case=case, phase='repeat', ST=repeat, SU=repeat))
            gates[case] = {}
        with mock.patch.object(g1_terminal.g1_score, 'measurements', side_effect=lambda entry, _: entry):
            result = g1_terminal.describe(plan, records, gates, b''.join(map(compact, rows)))
            self.assertIsNone(result['score'])
            self.assertEqual(result['median_observed_pct'], 114)
            self.assertEqual(result['median_absolute_clone_pp'], 114)
            rows[-1]['repeat'] = dict(observed=0)
            with self.assertRaisesRegex(ValueError, 'descriptive labels'):
                g1_terminal.describe(plan, records, gates, b''.join(map(compact, rows)))
