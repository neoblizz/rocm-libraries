#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_d.py PEER [RELEASE [RESULT DATA_DIR [PEER_RESULT]]] (D only)."""

from collections import defaultdict
from pathlib import Path
import sys

from review9_c import DATA, infer, load_c, logical, packets, peer_pairs, release, replay, require, seal, verify_peer


def main(peer, decision=None, result=None, directory=None, scores=None):
    freeze = 'f3c9ea955e3'
    frame, prices, work = load_c(freeze, 'd')
    rows = {row['id']: row for row in frame['rows']}
    evidence = defaultdict(dict)
    for (key, arm, post), packet in packets(DATA / 'd-packed.tsv', prices, work).items():
        evidence[key][arm, post] = packet
    forecast = verify_peer(peer, rows, prices, 'd')
    if not decision:
        return
    digest, released = release(decision, rows, prices, 'd', freeze)
    require(released == forecast, 'different D forecast')
    if result:
        measured = replay(result, Path(directory), decision, digest, rows, evidence, work['jobs'], seal(freeze, 'd-'), 'd')
        if scores:
            peer_pairs(measured, forecast, work['jobs'], scores, 'd')
        panels = logical(measured, forecast['rows'], work['jobs'], forecast['methods'])
        infer(rows, panels, 'd')


if __name__ == '__main__':
    main(*sys.argv[1:])
