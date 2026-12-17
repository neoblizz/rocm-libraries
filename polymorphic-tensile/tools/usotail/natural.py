#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.natural [--write] or probe|panel RAW_SHA."""

import re
import sys

from graph_origami.evidence import encode, publish, require, sha, verified
from guard import read
from usotail import acquire, worker
from usotail.registry import DATA, LIBRARY, LOCAL, RESULTS


DRIVER = 'eee1d016724e7bba8133040163c55dac81c3acc7'
U4 = '221454f1dc9b9f2f7302ba94b6413e500f9a9c0e'
FAILED = RESULTS / 'local-prepick.json'
FULL = RESULTS / 'local-release.json'


def positive_clocks(record):
    if record['begin']['pins']['key']['lane'] != 'local' and record['end']['launched']:
        for side in ('before', 'after'):
            for key in ('sclk', 'mclk'):
                require(re.fullmatch('[1-9][0-9]*Mhz', record['end'][side][key]), 'nonpositive idle clock')


def checked(name, publication):
    require(name in ('panel', 'probe'), 'natural remote gates')
    report = acquire.checked(name + '-gate', DRIVER, publication)
    for item in read(RESULTS / (name + '-gate-raw.json'))['attempts']:
        positive_clocks(item)
    return report


def verify_refusal(record, errors, plan, cases, sources):
    case = next(iter(cases.values()))
    expected = worker.bound('local-gate', DRIVER, plan, case, record['begin']['pins']['approval'], sources)
    acquire.envelope(record, expected, acquire.revision(DRIVER))
    end = record['end']
    require(end['outcome'] == 'rejected' and end['status'] == 1 and record['pmc'] is None
            and record['stdout'] == 'DEVICE gfx1201 32 70226015 70226015 2520000\nREJECT hipBLASLt status\n'
            and errors == b'Warning: Resource leak detected by SharedSignalPool, 103 Signals leaked.\n'
            and end['stderr_sha256'] == sha(errors), 'unrecognized refusal')


def refusal(write):
    plan, cases, sources = acquire.setup('local-gate', DRIVER)
    if write:
        key = next(iter(cases))
        item = acquire.capture('local-gate', DRIVER, {key: cases[key]})['attempts'][0]
        diagnostic = (DATA / 'work/local-gate/receipts' / key / 'stderr').read_bytes()
    else:
        acquire.revision(U4)
        verified(FAILED, U4)
        verified(FULL, U4)
        value = read(FAILED)
        item, diagnostic = value['record'], value['diagnostic'].encode('ascii')
    verify_refusal(item, diagnostic, plan, cases, sources)
    publish(FAILED, encode(dict(record=item, diagnostic=diagnostic.decode('ascii'), accepted=False)), write)
    if write:
        directory = LIBRARY[LOCAL]
        images = {path.name: sha(path.read_bytes()) for path in directory.iterdir()
                  if path.is_file() and not path.is_symlink()}
        require(len(images) == len(list(directory.iterdir())), 'irregular release')
    else:
        images = read(FULL)['images']
    require(len(images) == 309 and all(
        images[name] == digest for name, digest in plan['release']['images'].items()), 'incomplete local release')
    publish(FULL, encode(dict(images=images, design=worker.DESIGN, plan=sha(encode(plan)),
                              purpose='untimed default OFF gates; no kernel or problem change')), write)


if __name__ == '__main__':
    if len(sys.argv) == 3:
        result = checked(*sys.argv[1:])
        for row in result['rows']:
            print(row['key']['index'], row['refusal'] or [row['validation']['outputs'][key][0]
                                                         for key in ('rows:0', 'cols:0', 'rows:1', 'cols:1')])
    else:
        refusal(sys.argv[1:] == ['--write'])
