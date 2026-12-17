#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m split8.peer [--write]. Audit actual wave-2 picks, not labels."""

import argparse

from codex_review_library import read
from detaxis.registry import blob
from graph_origami.evidence import encode, parse, publish, require, sha, unique
from split8.protocol import FREEZE, OUT, plan, uid_number
from split8.screen import problem
from split8.wave2 import LIBS, PEER, SAMPLE, identities


ACTUAL = '7f5a3304f926f733716f774b8695081cf0bf5957'
LEDGER = 'orchestration/ledger/libsample_mi300x_wave2.jsonl'


def audit():
    frame = plan()
    frozen = parse(FREEZE.read_bytes())
    keep = [row for row in frame['rows'] if row['id'] in frozen['forecasts']]
    aliases = [item for row in keep for item in frame['kernels'][row['uid']]['aliases']]
    selected = dict(uid={uid_number(item['uid']) for item in aliases},
                    symbol={item['symbol'] for item in aliases}, macro={item['macro'] for item in aliases},
                    body={row['body'] for row in keep}, problem={row['problem'] for row in keep})
    amendment = parse((OUT / 'wave2.json').read_bytes())
    panel = unique((row['id'], row) for row in parse(blob(PEER, SAMPLE))['sample'])
    raw = blob(ACTUAL, LEDGER)
    records = unique((row['id'], row) for row in map(parse, raw.splitlines()))
    require(panel.keys() == records.keys() and len(keep) == len(frozen['forecasts']) == 57, 'peer coverage')
    inventory = identities(amendment['libraries'])
    names = unique(((lib, item['index']), item['name']) for lib, root in LIBS.items()
                   for table in root.glob('*.co') for item in read(table.with_suffix('.dat.zlib'))['solutions'])
    changed = []
    for key, record in records.items():
        nominal = panel[key]
        require(all(nominal[field] == record[field] for field in ('M', 'N', 'K', 'index', 'uid', 'lib')),
                'wrong nominal record')
        index = record['lib'], record['found_index']
        identity = inventory[index]
        require(identity['uid'] == uid_number(record['found_uid']) and record['kernel'] == names[index],
                'wrong actual record')
        if identity['uid'] != nominal['uid']:
            changed.append(key)
        identity = dict(identity, problem=problem(record['M'], record['N'], record['K']))
        require(not any(value in selected[field] for field, value in identity.items()), 'actual overlap: ' + key)
    return dict(peer=ACTUAL, path=LEDGER, sha256=sha(raw), rows=len(records), changed=sorted(changed),
                eligible=len(keep), overlaps={key: 0 for key in selected}, freeze_sha256=sha(FREEZE.read_bytes()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = audit()
    publish(OUT / 'peer.json', encode(result), args.write)
    print('changed', result['changed'], 'actual overlap', result['overlaps'])
