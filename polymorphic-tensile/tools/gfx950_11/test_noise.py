"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest gfx950_11.test_noise"""

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest

from gfx950_11 import census, gate, noise, noise_audit, noise_compute as compute, receipt
from graph_origami.evidence import encode, parse, sha
from perfwave9 import trace


def synthetic(command):
    case, arms, pairs = trace.decode(command)
    lines = ['DEVICE gfx950 256 70226015 70226015 2400000', 'CASE ' + case]
    for arm, (identity, space, _, _) in arms.items():
        lines.extend(['ARM ' + arm, 'EDIT ' + identity, 'BIND ' + identity, f'SPACE {arm} {space}'])
    for pattern in range(4):
        for arm in sorted(arms):
            if not pattern:
                lines.extend(arms[arm][2])
            lines.append(f'GATE {arm} {pattern} 8 17 8 17 1')
    counts = Counter({arm: 8 for arm in arms})
    for pair in pairs:
        lines.append('PAIR ' + pair)
        counts.update(pair)
        for block in range(8):
            for slot in range(4):
                edited = int((slot in (1, 2)) != (block % 2 == 1))
                arm = pair[edited]
                counts[arm] += 52
                helper = counts[arm] if len(arms[arm][2]) > 1 else 0
                lines.append(f'SLOT {block} {slot} {edited} 48 {counts[arm]} {helper} 1.0 2.0')
    for arm in sorted(arms):
        lines.append(f'CALLS {arm} {counts[arm]} {counts[arm] if len(arms[arm][2]) > 1 else 0}')
    lines.append('END ' + case)
    return '\n'.join(lines)


class Calibration(unittest.TestCase):
    def test_public_trace_replay(self):
        plan = parse(noise.PLAN.read_bytes())
        capture = parse(noise.STREAMS.read_bytes())
        report, edit = noise_audit.compare(plan, capture)
        self.assertEqual(report, parse(noise.REPORT.read_bytes()))
        self.assertEqual(edit, parse(noise.EDIT.read_bytes()))
        self.assertEqual(len(report['proof']['windows']), 25)
        self.assertEqual(set(report['rows']), set(noise.ORDER))
        self.assertEqual(report['refused'], {})
        self.assertEqual(report['proof']['commit'][:11], 'cae1e1dc121')
        self.assertEqual(report['prediction_commit'][:11], '71b1e752ed3')
        for case, row in report['rows'].items():
            expected = [row[step]['st']['observed'] for step in ('first', 'repeat')]
            self.assertEqual(edit['cases'][case]['measured_delta_pct'], expected)
            self.assertEqual(row['above_both_floors'], case != 'ga4-37')

    def test_public_trace_rejects_relabelled_packet_or_missing_repeat(self):
        plan = parse(noise.PLAN.read_bytes())
        capture = parse(noise.STREAMS.read_bytes())
        bundle = capture['records']['ga4-49']
        repeat = bundle.pop('repeat-st')
        with self.assertRaisesRegex(ValueError, 'incomplete body'):
            noise_audit.replay(plan, capture)
        repeat['stdout'] = repeat['stdout'].replace('PACK W 0 ', 'PACK Q 0 ')
        repeat['sha256'] = sha(repeat['stdout'].encode())
        bundle['repeat-st'] = repeat
        with self.assertRaisesRegex(ValueError, 'expected PACK W'):
            noise_audit.replay(plan, capture)

    def test_pci_vram_and_heap(self):
        fields = dict(compute.WITNESS, revision='0x00', vram_bytes=compute.HEAP_KIB * 1024)
        self.assertTrue(compute.witnessed(fields))
        for key, value in [('device', '0x75a8'), ('vendor', '0x0000'), ('global_pool_kib', 0), ('revision', ''),
                           ('vram_bytes', 288 * 2**30 + 2**20), ('vram_bytes', fields['vram_bytes'] - 1),
                           ('vram_bytes', fields['vram_bytes'] + 1)]:
            self.assertFalse(compute.witnessed(dict(fields, **{key: value})))
        info = 'Agent 2\n  Name: gfx950\n Segment: GLOBAL; FLAGS: COARSE GRAINED\n Size: 301973504(0x11ffc000) KB'
        self.assertEqual(compute.heap(info), compute.HEAP_KIB)
        with self.assertRaises(ValueError):
            compute.heap(info.replace('COARSE', 'FINE'))

    def test_commands(self):
        for case, item in noise.cases().items():
            gate_case, base, pairs = trace.decode(item['commands']['gate'])
            self.assertEqual((case, []), (gate_case, pairs))
            self.assertEqual(item['commands']['st'], item['commands']['gate'] + ' QW')
            _, same, pairs = trace.decode(item['commands']['aa'])
            alias = 'L' if case.startswith('ga4') else 'W'
            self.assertEqual(list(same), ['Q', alias])
            self.assertEqual(pairs, ['Q' + alias])
            self.assertEqual(same['Q'], base['Q'])
            self.assertEqual(same['Q'][1], same[alias][1])
            self.assertEqual([line.replace('PACK Q ', f'PACK {alias} ') for line in same['Q'][2]], same[alias][2])
            self.assertNotEqual(same[alias][2][0].split()[4], base['W'][2][0].split()[4])

    def test_full_reader_and_staged_reader(self):
        reader = ModuleType('reader')
        exec(noise.reader(), vars(reader))
        self.assertFalse(compute.validate(reader, (census.OUT / 'gate.txt').read_text(), gate.control()[0].decode(), False)['failed'])
        cases = noise.cases()
        schedule = list(compute.passes(noise.ORDER))
        self.assertEqual([step for step, _, _ in schedule], ['gate'] * 5 + ['first'] * 10 + ['repeat'] * 10)
        for step, case, pair in schedule:
            timed = step != 'gate'
            command = cases[case]['commands'][pair if timed else step]
            raw = synthetic(command)
            decoded = compute.validate(reader, raw, command, timed)
            self.assertEqual(decoded, compute.validate(trace, raw, command, timed))
            self.assertFalse(decoded['failed'])
            with self.assertRaises(ValueError):
                compute.validate(reader, raw.replace('PACK Q 0', 'PACK Q 1'), command, timed)

    def test_hardware_and_floor(self):
        binding = parse(receipt.OUTPUT.read_bytes())['binding']
        raw = dict(binding, mclk_mhz=2000, sclk_mhz=94)
        reported = noise_audit.verify_card(raw, binding)
        self.assertEqual(noise_audit.verify_card(reported, binding), reported)
        with self.assertRaises(ValueError):
            noise_audit.verify_card(dict(raw, power_cap_w=750), binding)
        for shift, mirror, expected in [(-3, 1, 3), (0, 4, 4), (0.5, 1, 2)]:
            result = noise_audit.summarize(dict(observed=shift, floor=mirror), dict(observed=20, floor=2))
            self.assertEqual(result['floor_pp'], expected)

    def test_pass_order_and_idle_gaps(self):
        proof = dict(started='2026-12-18T09:00:00+00:00', ended='2026-12-18T09:00:10+00:00', windows=[
            dict(name='gate', started='2026-12-18T09:00:02+00:00', ended='2026-12-18T09:00:03+00:00'),
            dict(name='first', started='2026-12-18T09:00:06+00:00', ended='2026-12-18T09:00:08+00:00')])
        names = ['gate', 'first']
        noise_audit.verify_windows(proof, names)
        with self.assertRaisesRegex(ValueError, 'order'):
            noise_audit.verify_windows(proof, names[::-1])
        proof['windows'][1]['started'] = '2026-12-18T09:00:04+00:00'
        with self.assertRaisesRegex(ValueError, 'idle gap'):
            noise_audit.verify_windows(proof, names)

    def test_pinned_worker_manifest(self):
        files = noise.materials()
        public = parse(receipt.OUTPUT.read_bytes())
        self.assertEqual(sha(files['slurm_worker.py']), public['worker_sha256'])
        worker = ModuleType('slurm_worker')
        exec(files['slurm_worker.py'], vars(worker))
        record = dict(worker=public['worker_sha256'], binding=compute.binding(public))
        pins = {noise.JOB + '/' + name: sha(data) for name, data in files.items()}
        raw = encode(dict(kind='timed', ordinals=['0'], worker_sha256=record['worker'], files=pins,
                          commands={compute.TAG: compute.COMMAND}, binding=record['binding']))
        prior = dict(sha256=sha(raw), commit='a' * 40)
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            for name, data in files.items():
                target = root / noise.JOB / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            args = record, prior, raw, compute.TAG, compute.COMMAND, root
            self.assertEqual(worker.check_freeze(*args), ['0'])
            (root / noise.JOB / 'probe.cpp').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'artifact changed'):
                worker.check_freeze(*args)
