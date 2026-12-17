#!/usr/bin/env python3
"""Usage: python3 -B tools/demand/descriptors.py capture DIR | check | reduce DATA_SHA."""

import csv
import io
from pathlib import Path
import subprocess
import sys

import probe
import windows
from guard import check, encode, read, write
from metadata import check_metadata


ORIGINAL = probe.profile
CALIBRATE, READER = probe.SYMBOLS
FILL = '__amd_rocclr_fillBufferAligned'
COPY = '__amd_rocclr_copyBuffer'
SCHEDULE = (FILL, CALIBRATE, COPY) * 2 + (FILL, READER, COPY) * 30 + (READER,) * 90
GEOMETRY = {FILL: ('19456', '256'), COPY: ('512', '512'),
            CALIBRATE: ('77824', '256'), READER: ('77824', '256')}


def descriptor_profile(raw, counters):
    check_metadata(raw, SCHEDULE)
    rows = csv.DictReader(io.StringIO(raw.decode('ascii')), strict=True)
    check(rows.fieldnames and len(set(rows.fieldnames)) == len(rows.fieldnames), 'counter columns')
    translated = io.StringIO()
    output = csv.DictWriter(translated, fieldnames=rows.fieldnames)
    output.writeheader()
    identifiers, dispatches, run = {}, {}, set()
    for row in rows:
        check(None not in row and all(row.values()), 'missing PMC field')
        ordinal = int(row['Dispatch_Id'])
        check(1 <= ordinal <= len(SCHEDULE), 'unknown dispatch')
        name = SCHEDULE[ordinal - 1]
        check(row['Kernel_Name'] == name + '.kd' and (row['Grid_Size'], row['Workgroup_Size']) == GEOMETRY[name],
              'descriptor or geometry out of sequence')
        check(identifiers.setdefault(name, row['Kernel_Id']) == row['Kernel_Id'], 'changed kernel ID')
        run.add(tuple(row[key] for key in ('Agent_Id', 'Queue_Id', 'Process_Id', 'Thread_Id')))
        fixed = tuple(row[key] for key in rows.fieldnames if key not in ('Counter_Name', 'Counter_Value'))
        check(dispatches.setdefault(ordinal, fixed) == fixed, 'mixed counter dispatch')
        row['Kernel_Name'] = name
        output.writerow(row)
    check(len(run) == 1 and len(set(identifiers.values())) == 4 and len(dispatches) == len(SCHEDULE),
          'incomplete descriptor frame')
    return ORIGINAL(translated.getvalue().encode('ascii'), counters)


def main(args):
    probe.profile = descriptor_profile
    try:
        revision = windows.ACQUISITION
        if args[0] == 'capture':
            probe.capture(revision, Path(args[1]))
        result = windows.audit(read(probe.OUT / probe.FILE), probe.registration(revision))
        if args[0] == 'capture':
            write(windows.TARGET, result)
        check(windows.TARGET.read_bytes() == encode(result), 'changed windows')
        if args[0] == 'reduce':
            probe.pinned(windows.TARGET, args[1])
            prior = subprocess.check_output(['git', 'show', args[1] + ':polymorphic-tensile/tools/demand/descriptors.py'])
            check(probe.sha(prior) == '8990cfe94118057f8c5526bfec6e0723dc387988f611253eab5c90acd827db54',
                  'wrong acquisition parser')
            probe.pinned(Path(__file__).resolve(), 'HEAD')
            probe.pinned(Path(__file__).resolve().with_name('metadata.py'), 'HEAD')
            probe.pinned(Path(windows.__file__).resolve(), args[1])
            probe.reduce(revision, args[1])
        print('verified', len(result['windows']), 'windows;', result['reader_sha256'])
    finally:
        probe.profile = ORIGINAL


if __name__ == '__main__':
    check(sys.argv[1:] == ['check'] or (len(sys.argv) == 3 and sys.argv[1] in ('capture', 'reduce')), __doc__)
    main(sys.argv[1:])
