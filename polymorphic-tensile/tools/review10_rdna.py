#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_rdna.py [revision [library]] (offline registration)."""

from collections import defaultdict
import json
from math import ceil
from pathlib import Path
import sys

from review9_rdna import blob, close, digest, inspect, require


def main(commit='b148bf1764b', directory=Path.home() / 'pt-build/gfx1201/release/Tensile/library/gfx1201'):
    aliases, rows = inspect(commit, directory, 10)
    archive = blob('117f0c31d76', 'graph/gfx1201-9/archive.json')
    audit = json.loads(blob(commit, 'graph/gfx1201-10/screen.json'))
    require(digest(archive) == audit['archive_sha256'], 'archive changed')
    blocked = {index for group in json.loads(archive).values() for index in group['indices']}
    close(aliases, blocked)
    strata = defaultdict(list)
    for row in rows:
        require(row['uid'] not in blocked, row['id'])
        rank = digest(('gfx1201-10/1217:replica:' + row['uid']).encode())
        strata[row['cohort'], row['sum']].append((rank, row['id']))
    selected = sorted(pair for group in strata.values() for pair in sorted(group)[:ceil(len(group)/3)])
    require(len(rows) == 264 and [key for _, key in selected] == audit['replicas'], 'replicas')
    print('archive overlap 0; replicas', len(selected), 'strata', len(strata))


if __name__ == '__main__':
    main(*sys.argv[1:])
