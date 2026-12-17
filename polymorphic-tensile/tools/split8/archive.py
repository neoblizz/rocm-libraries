#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m split8.archive DOWNLOADED_STAGE [--write]. Never reruns a case."""

import argparse
from collections import Counter
from pathlib import Path
import re

from graph_origami.evidence import ROOT, encode, parse, publish, require, sha
from split8.protocol import FREEZE, GPUS, OUT


PIN = 'a281a3b50820ed1c45d7a4f10532ac9e4064f4e7'
RAW = ROOT / 'orchestration/ledger/split8-gfx942.jsonl'
RAW_HASH = '272e2039a8ca3f2b3129c32ce6d74b028b4ce009a7019e5df661212731831df3'


def archive(folder):
    raw = (folder / 'polymorphic-tensile/orchestration/ledger/ledger.jsonl').read_bytes()
    require(sha(raw) == RAW_HASH and (folder / 'exit').read_text() == '1\n', 'not the complete pool ledger')
    require(not re.search(rb'/home/|://|@', raw), 'unexpected private data')
    lines = (folder / 'driver.out').read_bytes()
    messages = Counter(line for line in lines.decode().splitlines() if line.startswith(('ValueError:', 'WARNING:')))
    guard = 'ValueError: GPU load or bus mapping'
    require(messages[guard] == 2 and messages['ValueError: worker failure; preserve the entire ledger'] == 1
            and len(messages) == 3, 'unexpected driver messages')
    records = list(map(parse, raw.splitlines()))
    failed = [gpu for gpu, code in enumerate(records[-1]['codes']) if code]
    require(failed == [0, 6] and not any(item['gpu'] in failed for item in records if item['kind'] == 'split8-case'),
            'not an empty preflight stop')
    snapshots = {}
    for key in ('before', 'after'):
        status = (folder / (key + '.status')).read_bytes()
        idle, = re.findall(r'^idle: (.*)$', status.decode(), flags=re.M)
        require(list(map(int, idle.split())) == list(GPUS) and b'No KFD PIDs currently running' in status
                and b'locked:' not in status, 'not an idle boundary')
        snapshots[key] = dict(meta=parse((folder / (key + '.json')).read_bytes()), idle=idle.split(),
                              processes=0, status_sha256=sha(status))
    receipt = dict(commit=PIN, freeze_sha256=sha(FREEZE.read_bytes()), ledger_sha256=RAW_HASH,
                   driver_sha256=sha(lines), messages=messages, exit=1, failed_preflight=failed,
                   clock='pool UTC; independent of workstation clock', snapshots=snapshots,
                   baseline_commit='5ecc792883c8a818715620243f2b4195dc23917e',
                   candidate_commit='5ecc792883c8a818715620243f2b4195dc23917e',
                   pattern_check='skipped: no pattern database; runtime launch edit, no assembly edit')
    return raw, encode(receipt)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    ledger, metadata = archive(args.folder)
    publish(RAW, ledger, args.write)
    publish(OUT / 'pool.json', metadata, args.write)
