#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.local RAW_SHA (offline)."""

import sys

from graph_origami.evidence import encode, parse, require, sha, verified
from guard import stamp
from usotail import acquire, fullgate, natural
from usotail.registry import RESULTS


def checked(publication):
    rows = fullgate.controller(natural.U4, 'check', publication)
    require(len(rows) == 6 and all(row['refusal'] is None for row in rows), 'incomplete local validation')
    raw = parse(verified(RESULTS / 'local-full-raw.json', publication))['attempts']
    for record in raw:
        natural.positive_clocks(record)
    busy = parse(verified(RESULTS / 'local-busy.json', publication))
    plan, cases = fullgate.inputs()
    key = rows[3]['key']['id']
    approval = busy['begin']['pins']['approval']
    sources = {path: sha(verified(path, natural.U4)) for path in fullgate.FILES}
    pins = fullgate.bound(natural.U4, plan, cases[key], approval, sources)
    end, result = acquire.validate(busy, pins, stamp(raw[2]['closing']['right']))
    require(result == dict(refusal='prelaunch_busy') and end < stamp(raw[3]['begin']['pins']['approval']['checked'])
            and encode(approval['permits']) == encode(raw[3]['begin']['pins']['approval']['permits']),
            'not a deferred window')
    return rows


if __name__ == '__main__':
    for row in checked(sys.argv[1]):
        print(row['key']['index'], [row['validation']['outputs'][key][0]
                                   for key in ('rows:0', 'cols:0', 'rows:1', 'cols:1')])
