#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.quarantine publish | verify RAW_SHA."""

import sys

from chanphase import phase, run
from graph_origami.evidence import ROOT, git, verified
from guard import check, digest, encode, read, sha, stamp, write
from usotail.acquire import device
from usotail.natural import positive_clocks
from usotail.pack import pack


PIN = '2ed0010eb4bd8fdcdabece915233b145b0685306'
TICKET = '59c96fff07b26c5d354f67c1a9ab82b617765bb8'
RAW = run.FOLDER + 'reader-rejected.json'
RECORD = '20e256f0de56ac9825d95e32226b8de2bbe7d0bb1e7faf9e1cb862e18688ed07'
LOG = '65a7baa29f8f0beb3bbb7db44cf2b4a519c4cde97c1ee1d980d255a23d06e535'
COUNTERS = 'b577416b5fadc658ba913eaa52fe8f7f6ba3e632e15f05e067a346346815d380'


def rejection(record, expected, previous):
    """Verify the failed attempt, never return a usable PMC or an accepted launch."""
    try:
        run.validate(record, expected, previous)
    except ValueError as error:
        if str(error) != 'reader failed':
            raise
    else:
        raise ValueError('not the registered reader failure')
    end = record['end']
    check(end['outcome'] == 'rejected' and phase.integer(end['status']) and end['status'] == 1
          and record['pmc'] is None and end['pmc_sha256'] is None
          and stamp(record['begin']['started']) < stamp(end['launched']) < stamp(end['ended']),
          'not a launched rejection')
    for side in ('before', 'after'):
        device(end[side], 'bare')
    positive_clocks(record)
    check(end['before']['model'] == end['after']['model'], 'device changed')
    checks = record['stdout'].count('CHECK ')
    prefix = ''.join(phase.output().splitlines(keepends=True)[:3 + checks])
    check(0 < checks < len(phase.sites()) and record['stdout'] == prefix + 'REJECT dispatch sequence\n',
          'not the exact reader prefix and refusal')
    return checks


def regular(folder, names):
    check(folder.is_dir() and not folder.is_symlink() and {item.name for item in folder.iterdir()} == names
          and all(item.is_file() and not item.is_symlink() and item.stat().st_nlink == 1 for item in folder.iterdir()),
          'unexpected capture directory')


def package():
    local, remote = run.DATA / 'pages', run.DATA / 'quarantine'
    regular(local, {'record.json', 'opening.json', 'request.json', 'closing.json'})
    regular(remote, {'begin.json', 'end.json', 'closing.json', 'stdout', 'stderr', 'counters'})
    record = read(local / 'record.json')
    for name, item in [('opening', record['begin']['opening']), ('request', record['begin']['pins']),
                       ('closing', record['closing'])]:
        check((local / (name + '.json')).read_bytes() == encode(item), 'workstation transcript mismatch')
    for name in ('begin', 'end', 'closing'):
        check((remote / (name + '.json')).read_bytes() == encode(record[name]), 'remote transcript mismatch')
    check((remote / 'stdout').read_bytes() == record['stdout'].encode('ascii') and not (remote / 'stderr').read_bytes(),
          'remote output mismatch')
    log = run.DATA / 'collect-rejection.log'
    check(digest(log) == LOG and digest(remote / 'counters') == COUNTERS, 'retrieval mismatch')
    return dict(schema='chanphase/quarantine/1', registration=PIN, ticket=TICKET, rejected=record,
                retrieval_log=log.read_text('ascii'), orphaned_bytes=pack(remote / 'counters'))


def validate(data):
    check(set(data) == {'schema', 'registration', 'ticket', 'rejected', 'retrieval_log', 'orphaned_bytes'}
          and data['schema'] == 'chanphase/quarantine/1' and data['registration'] == PIN and data['ticket'] == TICKET,
          'wrong quarantine')
    document = run.setup(PIN, TICKET)
    record = data['rejected']
    expected = run.bound(document, TICKET, record['begin']['pins']['approval'])
    checks = rejection(record, expected, run.revision(TICKET))
    check(sha(encode(record)) == RECORD and sha(data['retrieval_log'].encode('ascii')) == LOG
          and data['orphaned_bytes']['sha256'] == COUNTERS, 'changed refusal or retrieval')
    return checks


def verify(publication):
    from usotail.pack import unpack
    git('merge-base', '--is-ancestor', TICKET, publication)
    published = run.revision(publication)
    verified(RAW, publication)
    data = read(ROOT / RAW)
    checks = validate(data)
    check(stamp(data['rejected']['closing']['right']) < published + 1, 'publication order')
    partial = unpack(data['orphaned_bytes'])
    return checks, partial.count('\nDISPATCH '), partial.count('\n'), partial.endswith('\n')


if __name__ == '__main__':
    if sys.argv[1:] == ['publish']:
        data = package()
        print('Rejected after', validate(data), 'checks; no PMC accepted.')
        write(ROOT / RAW, data)
    elif len(sys.argv) == 3 and sys.argv[1] == 'verify':
        print('Quarantine only (checks, headers, newlines, final newline):', verify(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
