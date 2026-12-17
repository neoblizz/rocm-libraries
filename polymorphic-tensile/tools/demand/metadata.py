#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/demand/metadata.py. Additional probe receipt checks."""

import csv
import io
import re

from guard import check, read, sha
from probe import FILE, OUT, decompress, pinned
from windows import TARGET


DATA_COMMIT = '2030b852aea2bab60dd0e09eff6248a2b718f4d9'
CONSTANTS_COMMIT = '15ac5d5179fd6100852b025ef0412626ebb0af74'


def check_metadata(raw, schedule):
    rows = list(csv.DictReader(io.StringIO(raw.decode('ascii')), strict=True))
    positive = ('Process_Id', 'Thread_Id', 'Queue_Id', 'Dispatch_Id', 'Kernel_Id', 'Start_Timestamp', 'End_Timestamp')
    unsigned = ('Correlation_Id', 'LDS_Block_Size', 'Scratch_Size', 'VGPR_Count', 'Accum_VGPR_Count', 'SGPR_Count')
    intervals = {}
    for row in rows:
        check(None not in row and all(row.values()) and re.fullmatch('Agent [1-9][0-9]*', row.get('Agent_Id', ''))
              and all(re.fullmatch('[1-9][0-9]*', row.get(field, '')) for field in positive)
              and all(re.fullmatch('0|[1-9][0-9]*', row.get(field, '')) for field in unsigned), 'non-numeric metadata')
        dispatch = int(row['Dispatch_Id'])
        interval = (int(row['Start_Timestamp']), int(row['End_Timestamp']))
        check(intervals.setdefault(dispatch, interval) == interval, 'mixed intervals')
    last = 0
    check(sorted(intervals) == list(range(1, len(schedule) + 1)), 'missing intervals')
    for ordinal in range(1, len(schedule) + 1):
        start, end = intervals[ordinal]
        check(last <= start < end, 'overlapping or inverted single-queue dispatch')
        last = end
    return len(rows)


def verify():
    from descriptors import descriptor_profile

    pinned(OUT / 'constants.json', CONSTANTS_COMMIT)
    pinned(TARGET, DATA_COMMIT)
    raw = pinned(OUT / FILE, DATA_COMMIT)
    check(sha(raw) == read(TARGET)['reader_sha256'], 'archived reader hash')
    records = read(OUT / FILE)
    check(len(records) == 27, 'window count')
    total = 0
    for record in records[9:]:
        data = decompress(record['csv'])
        check(sha(data) == record['receipt']['csv_sha256'], 'counter bytes')
        descriptor_profile(data, record['receipt']['pins']['pmc'])
        total += len(data.splitlines()) - 1
    check(total == 18414, 'counter rows')
    return total


if __name__ == '__main__':
    print(verify(), 'counter rows with valid metadata')
