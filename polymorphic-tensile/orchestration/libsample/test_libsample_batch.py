"""Usage: python3 -m unittest discover -s polymorphic-tensile/orchestration/libsample"""
import json
import os
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import libsample_batch as worker


def row(number, dtype='f16'):
    return dict(id=str(number), file='logic', layout='TN', dtype=dtype, precision=dtype + '_r',
                size_class='small/shortK', M=number, N=80, K=128, mt='32x32x16', logic_index=42)


def client_output(cases, index=7, uid='uid', skip=False):
    stdout = ''
    stderr = ''
    for case in cases:
        if case['M'] == 99:
            stderr += 'error: NO solution found!\n'
            continue
        columns = 'transA,transB,m,n,k,a_type,b_type,c_type,d_type'
        values = f"T,N,{case['M']},80,128" + (',' + case['a_type']) * 4
        if 'uniform_check' in case:
            axis = 'row' if case['uniform_check'] == 'row' else 'col'
            verdict = 'FAIL' if axis == 'row' and case['uniform_summation_order'] == 0 else 'pass'
            columns += f',{axis}_uniform,bad,first'
            values += ',' + ('skip' if skip else verdict) + ',0,0'
        stdout += (f'[0]:{columns}\n    {values}\n    --Solution index: {index}\n'
                   f'    --Solution UID: {uid}\n    --Solution name: test_MT32x32x16_SU4_SUM0_\n')
    return CompletedProcess([], 0, stdout, stderr)


@patch.dict(os.environ, {'PT_GPU': '4', 'HIP_VISIBLE_DEVICES': '4'})
class BatchTest(unittest.TestCase):
    def test_libraries_pinning_and_order(self):
        rows = [row(24), row(48, 'bf16'), row(99), row(24)]
        with TemporaryDirectory() as directory, patch.object(worker, 'bench') as run:
            source, output = Path(directory) / 'in', Path(directory) / 'out'
            source.write_text(json.dumps(rows))
            run.side_effect = lambda library, cases: client_output(cases)
            with patch('sys.argv', ['batch', str(source), str(output)]):
                worker.main()
            records = list(map(json.loads, output.read_text().splitlines()))
        self.assertEqual([rec['id'] for rec in records], [item['id'] for item in rows])
        self.assertEqual([call.args[0] for call in run.call_args_list], ['Equality'] * 2 + ['GridBased'] * 2)
        self.assertEqual(records[2]['status'], 'no_incumbent')
        self.assertNotIn('observed', records[2])
        self.assertTrue(records[0]['axis_exact'] and records[0]['uso1_ok'])
        self.assertEqual(records[0]['observed']['su_on_rows'], 'FAIL')
        self.assertEqual(records[0]['solution_index'], 7)
        self.assertEqual(records[0]['gpu'], '4')
        checks = run.call_args_list[-1].args[1]
        self.assertEqual(len(checks), 8)
        for case in checks:
            self.assertEqual((case['algo_method'], case['solution_index'], case['initialization']),
                             (2, 7, 'norm_dist'))

    def test_incomplete_or_changed_identity_fails_closed(self):
        case = worker.problem(row(32))
        checks = worker.gates(case, 7)
        for bad in (client_output(checks[:-1]), client_output(checks, uid='other'),
                    client_output(checks, index=8), client_output([dict(item, M=33) for item in checks])):
            with patch.object(worker, 'bench', side_effect=[client_output([case]), bad]):
                with self.assertRaises(ValueError):
                    worker.run_chunk([row(32)], 'GridBased')
        with self.assertRaises(ValueError):
            worker.discover([case], client_output([]))

    def test_skip_is_invalid(self):
        with patch.object(worker, 'bench', side_effect=lambda library, cases: client_output(cases, skip=True)):
            record, = worker.run_chunk([row(32)], 'GridBased')
        self.assertEqual(record['status'], 'invalid')
        self.assertNotIn('axis_ok', record)
        self.assertEqual(list(record['observed'].values()), ['skip'] * 4)

    def test_invalid_problem_rejected(self):
        for invalid in (dict(row(32), batch=2), dict(row(32), precision='bf16_r')):
            with self.assertRaises(ValueError):
                worker.problem(invalid)
