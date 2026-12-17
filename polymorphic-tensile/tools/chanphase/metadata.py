#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.metadata [--write]. Headers only."""

import re
import sys

from chanphase import quarantine, run, stop
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from usotail.pack import unpack


PATH = run.FOLDER + 'reader-headers.json'


def headers():
    checks, count, _, _ = quarantine.verify(stop.PUBLICATION)
    blob = verified(quarantine.RAW, stop.PUBLICATION)
    data = parse(blob)
    rows = re.findall(r'^DISPATCH ([1-9][0-9]*) ([1-9][0-9]*) ([1-9][0-9]*) ([1-9][0-9]*)$',
                      unpack(data['orphaned_bytes']), re.MULTILINE)
    require(len(rows) == count == 421 and checks == 422, 'different capture')
    identity = rows[0][1:]
    require(all(int(row[0]) == 3 * ordinal - 2 and row[1:] == identity for ordinal, row in enumerate(rows, 1)),
            'dispatch sequence, kernel, queue or agent changed')
    output = data['rejected']['stdout'].splitlines()[3:-1]
    window = [dict(ordinal=ordinal, check=output[ordinal - 1] if ordinal <= checks else None,
                   dispatch=int(rows[ordinal - 1][0]) if ordinal <= count else None)
              for ordinal in range(400, checks + 2)]
    return dict(raw=dict(path=quarantine.RAW, commit=stop.PUBLICATION, sha256=sha(blob)),
                checked_outputs=checks, headers=count, identity=dict(zip(('kernel', 'queue', 'agent'), map(int, identity))),
                dispatch_rule='3 * ordinal - 2 on all available headers', window=window, broken='captured != 423',
                limit='Missing headers are not evidence of missing callbacks. No matrix or label examined.')


if __name__ == '__main__':
    require(sys.argv[1:] in ([], ['--write']), __doc__)
    publish(ROOT / PATH, encode(headers()), '--write' in sys.argv)
