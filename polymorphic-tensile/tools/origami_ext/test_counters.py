#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/origami_ext/test_counters.py"""

import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import acquire
import counter_score


def word(name, offset, value):
    return f'[{offset}..{offset + 3}] {name}: {value.to_bytes(4, "little").hex(" ")} ({value})'


class Admission(unittest.TestCase):
    def test_bound_documents(self):
        for path, key in [(counter_score.EDIT, 'gfx950:30:sk3'), (counter_score.LAYOUT_EDIT, 'gfx942:22:slab')]:
            original = acquire.read(path)
            extra = original['evidence'][len(counter_score.registered(path)['evidence']):]
            measured = original['measured_delta']
            counter_score.publish(path, measured, extra, False)
            for kind in ('prediction', 'hash', 'omit', 'bool', 'evidence'):
                record = acquire.read(path)
                target = record['measured_delta']
                if path == counter_score.EDIT:
                    target = target['gfx950']
                if kind == 'prediction':
                    record['predicted_delta']['comparisons'][key]['busy_pct'] += 1
                elif kind == 'hash':
                    record['predicted_delta']['plan_sha256'] = '0' * 64
                elif kind == 'omit':
                    del record['predicted_delta']['comparisons'][key]
                    del target['contrasts'][key]
                elif kind == 'bool':
                    target['rows'][key]['agreement']['mfma'] = 1
                else:
                    record['evidence'].pop(0)
                with self.subTest(path=path.name, kind=kind), self.assertRaises(ValueError), \
                        patch.object(Path, 'read_bytes', return_value=counter_score.encode(record)):
                    counter_score.publish(path, measured, extra, False)

    def test_published_frame(self):
        plan, pins, _ = acquire.manifests()
        path = counter_score.OUT / 'counter-gfx950.json'
        receipt = acquire.read(path)
        self.assertEqual(len(counter_score.verify(receipt, plan, pins)), 11)
        for field, value in [('rc', False), ('rc', 1), ('index', 0), ('header', [1] * 8),
                             ('uid', ''), ('repeat', False), ('segment', 'prefix')]:
            damaged = acquire.read(path)
            damaged['slots'][-1][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                counter_score.verify(damaged, plan, pins)
        for field, value in [('collector_sha256', '0' * 64), ('images', {}), ('objects', {}),
                             ('explicit_uso', False), ('slots', receipt['slots'][1:])]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                counter_score.verify(dict(receipt, **{field: value}), plan, pins)
        first = counter_score.reduce_device('gfx942')
        self.assertFalse(first['primary'])
        self.assertEqual(len(first['mismatched']), 5)
        self.assertTrue(counter_score.reduce_device('gfx950')['primary'])

    def test_fabric(self):
        counts = dict(TCC_EA0_RDREQ_sum=6, TCC_BUBBLE_sum=2, TCC_EA0_RDREQ_32B_sum=3)
        self.assertEqual(counter_score.fabric_bytes(counts), 2 * 128 + 64 + 3 * 32)
        with self.assertRaises(ValueError):
            counter_score.fabric_bytes(dict(counts, TCC_EA0_RDREQ_sum=4))

    def test_packet(self):
        plan = acquire.manifests()[0]['dispatches']['gfx950:30:inc']
        first = 2 | (32 << 16) | (3 << 24) | (1 << 29)
        second = 8 | (1 << 16) | (256 << 22)
        text = word('internalArgs', 4, first) + '\n' + word('internalArgs1', 8, second)
        self.assertEqual(acquire.packet(text, plan), [first, second])
        for changed in (text.replace('[4..7]', '[5..8]'), text.replace(f'({first})', f'({first + 2**32})'),
                        text + '\n[4..7] internalArgs: broken',
                        text.replace(word('internalArgs', 4, first), word('internalArgs', 4, first ^ 0xc000)),
                        text.replace(word('internalArgs1', 8, second), word('internalArgs1', 8, second ^ (1 << 22)))):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                acquire.packet(changed, plan)
        with self.assertRaises(ValueError):
            acquire.packet(text, plan, True)

    def test_helper(self):
        plan, pins, _ = acquire.manifests()
        pin = pins['records']['gfx950:11']['pins']['sk3']
        row = plan['dispatches']['gfx950:11:sk3']
        names = acquire.PASSES['core']
        rows = []
        for dispatch, symbol, shape in [('7', pin['symbol'], row), ('8', 'Cijk_DD_PostGSU4_VW2', row['helper'])]:
            for name in names:
                count = shape['grid'] * shape['wg'] // 64 if name == 'PT_W_X0' else int(name == 'PT_BUSY')
                rows.append(dict(Dispatch_Id=dispatch, Agent_Id='Agent 2', Queue_Id='1', Kernel_Name=symbol,
                                 Grid_Size=str(shape['grid'] * shape['wg']), Workgroup_Size=str(shape['wg']),
                                 Counter_Name=name, Counter_Value=str(count) if count else '0.00000000e+00'))
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'input.csv'

            def check(frame):
                with path.open('w', newline='') as stream:
                    writer = csv.DictWriter(stream, acquire.xcc.CSV_COLS)
                    writer.writeheader()
                    writer.writerows(frame)
                return acquire.counters(path, pin, row, names)

            self.assertEqual(len(check(rows)), 2)
            for fault in (rows[:-1], rows + rows[-1:], [dict(event, Agent_Id='bad') for event in rows],
                          [dict(event, Agent_Id='Agent ２') for event in rows],
                          [dict(event, Queue_Id='bad') for event in rows],
                          [dict(event, Kernel_Name='Cijk_Bogus_PostGSU999_VW2') if event['Dispatch_Id'] == '8'
                           else event for event in rows]):
                with self.assertRaises(ValueError):
                    check(fault)

    def test_receipt(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'trial'
            path.with_suffix('.out').write_bytes(b'')
            path.with_suffix('.err').write_bytes(b'')
            digest = hashlib.sha256(b'').hexdigest()
            good = dict(start='2026-12-17T05:06:00.000000+00:00', end='2026-12-17T05:06:01.000000+00:00',
                        rc=0, plan_sha256=acquire.PLAN_SHA, stdout=digest, stderr=digest)

            def check(text):
                path.with_suffix('.json').write_text(text)
                return acquire.process(path, [], {}, True)[0]

            self.assertEqual(check(json.dumps(good)), good)
            for fault in (json.dumps(dict(good, rc=False)), json.dumps(dict(good, rc=0.0)),
                          '{"rc":1,' + json.dumps(good)[1:], json.dumps(dict(good, end=good['start'])),
                          json.dumps(dict(good, start='2026-12-17T05:05:48.000000+00:00'))):
                with self.assertRaises(ValueError):
                    check(fault)

    def test_zero_and_integrality(self):
        self.assertEqual(acquire.integer('0.00000000e+00'), 0)
        for value in ('1_4', '1e4', '1e-999', '0.00000001e+00', '٠', 'nan', '0.3'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                acquire.integer(value)


if __name__ == '__main__':
    unittest.main()
