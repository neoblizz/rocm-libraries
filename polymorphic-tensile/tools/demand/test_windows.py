#!/usr/bin/env python3
"""Usage: python3 -B -m unittest discover -s polymorphic-tensile/tools/demand -p test_windows.py."""

from pathlib import Path
from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory
import unittest

from descriptors import descriptor_profile
from guard import encode, read, sha, stamp, write
from metadata import check_metadata
from probe import FILE, OUT, decompress
from probe import CAL, COORDS, SYMBOLS, WINDOWS, compress, pins, registration, revision_time, verified
from test_probe import transcript
from windows import ACQUISITION, refused


class Attempts(unittest.TestCase):
    def test_invalid_metadata(self):
        import csv
        import io

        record = read(OUT / FILE)[9]
        data = decompress(record['csv'])
        fields = record['receipt']['pins']['pmc']
        rows = list(csv.reader(io.StringIO(data.decode('ascii'))))
        for name, value in [('Process_Id', 'bad'), ('Start_Timestamp', 'bad'), ('End_Timestamp', 'bad'),
                            ('Kernel_Id', '0'), ('Start_Timestamp', '1'), ('End_Timestamp', '1')]:
            invalid = io.StringIO()
            writer = csv.writer(invalid)
            writer.writerow(rows[0])
            index = rows[0].index(name)
            for row in rows[1:]:
                writer.writerow(row[:index] + [value] + row[index + 1:])
            with self.assertRaises(ValueError):
                check_metadata(invalid.getvalue().encode(), fields)

    def test_descriptor_identity(self):
        archived = read(OUT / FILE)
        for ordinal in (9, 18):
            data = decompress(archived[ordinal]['csv'])
            fields = archived[ordinal]['receipt']['pins']['pmc']
            self.assertEqual(len(descriptor_profile(data, fields)), 30)
            for wrong in (data.replace(b'.kd', b'', 1), data.replace(b'.kd', b'.kd.kd'),
                          data.replace(b'rocclr_copyBuffer', b'rocclr_unknown'),
                          data.replace(SYMBOLS[1].encode(), SYMBOLS[0].encode()),
                          data.replace(b'19456', b'77824'), data + data.splitlines(True)[-1]):
                with self.assertRaises(ValueError):
                    descriptor_profile(wrong, fields)

    def test_complete_sequence(self):
        plan = registration(ACQUISITION)
        source = transcript()
        start = datetime.fromtimestamp(revision_time(ACQUISITION), timezone.utc)
        header = b'Dispatch_Id,Agent_Id,Queue_Id,Grid_Size,Workgroup_Size,Kernel_Name,Counter_Name,Counter_Value\n'
        clocks = dict(sclk='(132Mhz)', mclk='(900Mhz)')
        attempts = []
        for index, (mode, mib, pitch) in enumerate(WINDOWS):
            identity = pins(plan, ACQUISITION, index)
            frame = source.replace(b'19 4096 time', f'{mib} {pitch} {mode}'.encode())
            record = dict(pins=identity, rc=0, before=clocks, after=clocks, outcome='complete',
                          started=(start + timedelta(seconds=index * 2 + 1)).isoformat(timespec='microseconds'),
                          ended=(start + timedelta(seconds=index * 2 + 2)).isoformat(timespec='microseconds'),
                          stderr_sha256=sha(b''))
            item = dict(receipt=record)
            if mode == 'profile':
                profile = ''.join(f'profile {burst} {math} {arm} {"01234567" * 114}\n'
                                  for burst, math, arm in COORDS)
                frame = frame.split(b'clock 0 0 ', 1)[0] + profile.encode() + b'complete\n'
                csv = header + b''.join(
                    f'{call},Agent 3,9,77824,256,{SYMBOLS[int(call > len(CAL))]},{event},1216\n'.encode()
                    for call in range(1, 123) for event in identity['pmc'])
                record.update(csv_sha256=sha(csv))
                item.update(csv=compress(csv))
            record.update(stdout_sha256=sha(frame))
            item.update(stdout=compress(frame))
            attempts.append(item)
        device, events, counters = verified(attempts, ACQUISITION, plan)
        self.assertEqual(len(events), 9)
        self.assertEqual(len(counters), 9)
        self.assertTrue(all(len(groups) == 2 for groups in counters.values()))
        for invalid in (attempts[:-1], [attempts[1], *attempts[1:]], [*attempts, attempts[-1]]):
            with self.assertRaises(ValueError):
                verified(invalid, ACQUISITION, plan)

    def test_prelaunch_only(self):
        plan = registration(ACQUISITION)
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            start = dict(pins=pins(plan, ACQUISITION, 2), started='2026-12-17T10:00:00.101010+00:00',
                         before=None, after=None, rc=None, outcome='failed')
            end = dict(start, outcome='prelaunch_busy', ended='2026-12-17T10:00:02.101010+00:00')
            write(directory / 'start.json', start)
            write(directory / 'end.json', end)
            self.assertEqual(refused(directory, plan, 2, 0), end)
            for index, after in ((1, 0), (2, stamp(start['started']))):
                with self.assertRaises(ValueError):
                    refused(directory, plan, index, after)
            for extra in [dict(rc=0), dict(before={}), dict(launched_utc=end['ended']),
                          dict(ended=start['started']), dict(outcome='launched_failure')]:
                (directory / 'end.json').write_bytes(encode(dict(end, **extra)))
                with self.assertRaises(ValueError):
                    refused(directory, plan, 2, 0)
            (directory / 'end.json').write_bytes(encode(end))
            (directory / 'stderr').touch()
            with self.assertRaises(ValueError):
                refused(directory, plan, 2, 0)
