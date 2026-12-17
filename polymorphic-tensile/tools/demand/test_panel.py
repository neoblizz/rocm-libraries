#!/usr/bin/env python3
"""Usage: python3 -B -m unittest discover -s polymorphic-tensile/tools/demand -p test_panel.py."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bitwise import summary, table
from guard import sha
from protocol import approval, canonical_packet, check_receipt, exact_digest, parse_frame, permit, scheduled
from validate import validate_pair


REVISION = 'a' * 40
LINE = 'APPROVED panel ' + REVISION
ISSUED = 'issued 2026-12-16T01:02:03Z'
SPEC = [8, 16, 32, 'T', 7, 10, 'b' * 64, 1, 0x20040101, 8, 256, 0x4c080008]


def sample():
    lines = ['DEVICE gfx942 304 70226015 70226015 2100000', 'PICK 7 10 ' + SPEC[6]]
    identity = ''
    for pattern in ('exact', 'rows', 'cols', 'general'):
        for arm in (0, 1):
            if pattern == 'exact':
                image = canonical_packet(SPEC, arm, 172)
                lines.append(f'BIND {arm} 172 256 1 1 256 1 1 0 0 {image}')
                identity += image
            digest = exact_digest(*SPEC[:3]) if pattern == 'exact' else sha((pattern + str(arm)).encode())
            lines.append(f'GATE {pattern} {arm} 0 128 {digest}')
            identity += digest
    signature = sha(identity.encode())
    lines.append('IDENTITY ' + signature)
    gate = '\n'.join([*lines, 'END', ''])
    for block in range(10):
        for slot in range(4):
            arm = int(slot in (1, 2)) ^ (block % 2)
            lines.append(f'SLOT {block} {slot} {arm} 8 1.000000000 0.250000000')
    return gate, '\n'.join([*lines, 'END', '']), signature


class Panel(unittest.TestCase):
    def test_timed_summary_must_match(self):
        gate, measured, signature = sample()
        untimed = dict(parse_frame(gate, SPEC), refusal=None)
        timed = dict(parse_frame(measured, SPEC, signature), refusal=None)
        validate_pair(untimed, timed, signature)
        for change in (measured.replace('70226015 70226015 2100000', '79999999 79999999 1'),
                       measured.replace('GATE rows 0 0 128', 'GATE rows 0 3 128'),
                       measured.replace('GATE cols 1 0 128', 'GATE cols 1 0 16')):
            other = dict(parse_frame(change, SPEC, signature), refusal=None)
            self.assertEqual(other['identity'], signature)
            with self.assertRaises(ValueError):
                validate_pair(untimed, other, signature)
        for field, value in [('identity', 'b' * 64), ('packets', untimed['packets'][::-1]), ('outputs', {}),
                             ('refusal', 'REJECT'), ('host', []), ('blocks', timed['blocks'][:-1])]:
            with self.assertRaises(ValueError):
                validate_pair(untimed, dict(timed, **{field: value}), signature)

    def test_bitwise_coverage(self):
        rows = [dict(id=index, uid=str(index), index=index, problem='test', starts=2, stratum='low')
                for index in (1, 2)]
        gate, measured, signature = sample()
        evidence = {1: dict(parse_frame(gate.replace('rows 0 0', 'rows 0 3'), SPEC), refusal=None),
                    2: dict(refusal='REJECT dispatch')}
        records = table(rows, evidence)
        self.assertEqual(summary(records), dict(planned=2, unverified=1, uso1_pass_both=1,
                                                off_rows=1, off_cols=0, off_either=1))
        self.assertEqual(records[1]['cols']['uso1'], 'unverified')
        with self.assertRaises(ValueError):
            table(rows, {1: evidence[1]})
        with self.assertRaises(ValueError):
            table(rows, {1: dict(parse_frame(measured, SPEC, signature), refusal=None), 2: evidence[2]})

    def test_packets(self):
        gate, measured, signature = sample()
        self.assertEqual(parse_frame(gate, SPEC)['identity'], signature)
        self.assertEqual(len(parse_frame(measured, SPEC, signature)['blocks']), 10)
        for candidate in (gate.replace('PICK 7', 'PICK 6'), gate.replace('7 10', '7 11'),
                          gate.replace('GATE cols 1 0', 'GATE cols 1 1'), gate.replace('128 ', '0 ', 1),
                          gate.replace('PICK', 'REJECT'), measured, gate + 'END\n'):
            with self.assertRaises(ValueError):
                parse_frame(candidate, SPEC)
        packet = canonical_packet(SPEC, 0, 172)
        for offset in range(0, 172, 4):
            corrupted = bytearray.fromhex(packet)
            corrupted[offset] ^= 1
            with self.assertRaises(ValueError):
                parse_frame(gate.replace(packet, corrupted.hex()), SPEC)
        for candidate in (measured.replace('SLOT 0 1', 'SLOT 0 0'), measured.replace('8 1.000000000', '7 1.000000000'),
                          measured.replace('1.000000000', 'nan'), measured.split('SLOT 9 3')[0] + 'END\n',
                          measured.replace('0.250000000', '0.000000000'), measured + 'extra\n'):
            with self.assertRaises(ValueError):
                parse_frame(candidate, SPEC, signature)
        with self.assertRaises(ValueError):
            parse_frame(measured, SPEC, 'f' * 64)

    def test_approval(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'steering'
            clause = LINE + '\n' + ISSUED + '\n'
            path.write_text(clause)
            self.assertEqual(permit(path, 'gate', REVISION)['pair_sha256'], sha(clause.encode()))
            for bad in (clause * 2, ' ' + clause, clause[:30], clause.replace('issued', 'bad'),
                        clause.replace('panel', 'freeze'), clause.replace('2026', '2099')):
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    permit(path, 'gate', REVISION)

    def test_not_a_busy_retry(self):
        authorization = approval('gate', REVISION, LINE, ISSUED, '2026-12-16T01:02:04.000000+00:00')
        pins = dict(stage='gate', approval=authorization)

        def moment(seconds):
            return f'2026-12-16T01:02:{seconds:02},001000000+00:00'

        before = dict(workstation_before=moment(7), remote=moment(5), workstation_after=moment(8))
        after = dict(workstation_before=moment(13), remote=moment(11), workstation_after=moment(14))
        receipt = dict(pins=pins, started='2026-12-16T01:02:06.000000+00:00', ended='2026-12-16T01:02:10.000000+00:00',
                       rc=None, before=None, after=None, outcome='prelaunch_busy')
        envelope = dict(receipt=receipt, clock_before=before, clock_after=after, stdout=None)
        check_receipt(envelope, pins, 0)
        for field, value in [('rc', 0), ('before', {}), ('launched', True), ('pins', {}),
                             ('ended', '2026-12-16T01:02:12.000000+00:00')]:
            with self.assertRaises(ValueError):
                check_receipt(dict(envelope, receipt=dict(receipt, **{field: value})), pins, 0)
        changed = deepcopy(envelope)
        changed['clock_before']['remote'] = moment(2)
        with self.assertRaises(ValueError):
            check_receipt(changed, pins, 0)

    def test_gate_must_be_untimed(self):
        with self.assertRaises(ValueError):
            scheduled({'rows': []}, 'gate', {})
