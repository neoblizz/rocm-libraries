#!/usr/bin/env python3
"""Usage: python3 -B tools/demand/windows.py capture|check [BUSY_DIR] | busy PATH INDEX AFTER_UTC."""

from pathlib import Path
import sys

import guard
from guard import check, digest, encode, read, sha, stamp, write
from probe import FILE, OUT, WINDOWS, pinned, pins, registration, revision_time, verified


ACQUISITION = 'a493078a3d0904b51a1d0ef449d35902101f4957'
ENVIRONMENT = 'MI300X bare node'
TARGET = OUT / 'windows.json'


def refused(directory, plan, index, after):
    check(not directory.is_symlink() and all(not path.is_symlink() and path.stat().st_nlink == 1
                                             for path in directory.iterdir())
          and {path.name for path in directory.iterdir()} == {'start.json', 'end.json'}, 'busy files')
    start, end = [read(directory / name) for name in ('start.json', 'end.json')]
    baseline = dict(pins=pins(plan, ACQUISITION, index), started=start['started'], before=None,
                    after=None, rc=None, outcome='failed')
    check(encode(start) == encode(baseline) and after < stamp(start['started']) < stamp(end['ended'])
          and encode(end) == encode(dict(baseline, outcome='prelaunch_busy', ended=end['ended'])),
          'not an authenticated prelaunch busy refusal')
    return end


def audit(document, plan, busy=None):
    verified(document, ACQUISITION, plan)
    after = revision_time(ACQUISITION)
    attempts = []
    files = set(busy.iterdir()) if busy else set()
    for ordinal, item in enumerate(document):
        identity = pins(plan, ACQUISITION, ordinal)
        prior = []
        while files and busy / f'{ordinal:02}.{len(prior):02}' in files:
            path = busy / f'{ordinal:02}.{len(prior):02}'
            interrupted = refused(path, plan, ordinal, after)
            prior.append(interrupted)
            after = stamp(interrupted['ended'])
            files.remove(path)
        receipt = item['receipt']
        after = guard.accepted(receipt, identity, after)
        attempts.append(dict(ordinal=ordinal, environment=ENVIRONMENT, started=receipt['started'],
                             ended=receipt['ended'], source=plan['source'], plan_sha256=identity['plan_sha256'],
                             attempts_before=prior, receipt_sha256=sha(encode(receipt))))
    check(not files and len(attempts) == len(WINDOWS), 'missing attempt or out-of-order busy records')
    earlier = pinned(OUT / 'refused.json', ACQUISITION)
    check(stamp(read(OUT / 'refused.json')['receipt']['ended']) < stamp(attempts[0]['started']), 'chronology')
    return dict(registration=ACQUISITION, refused_sha256=sha(earlier), reader_sha256=digest(OUT / FILE),
                toolchain=dict(hip='7.2.26015-fc0010cf6a', amd_clang='22.0.0git', target='x86_64-unknown-linux-gnu',
                               executable_sha256=plan['reader'], image_sha256=plan['image'], isa_sha256=plan['isa']),
                windows=attempts)


if __name__ == '__main__':
    plan = registration(ACQUISITION)
    if sys.argv[1] == 'busy':
        print(refused(Path(sys.argv[2]), plan, int(sys.argv[3]), stamp(sys.argv[4]))['ended'])
    else:
        check(sys.argv[1] in ('capture', 'check') and len(sys.argv) in (2, 3), 'arguments')
        result = audit(read(OUT / FILE), plan, None if len(sys.argv) == 2 else Path(sys.argv[2]))
        if sys.argv[1] == 'capture':
            write(TARGET, result)
        check(encode(result) == TARGET.read_bytes(), 'attempt ledger drift')
        print(len(result['windows']), 'bound windows', digest(TARGET))
