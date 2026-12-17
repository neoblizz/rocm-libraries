#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m underfill.registration [--write]. Register only the three F3 cohorts."""

import argparse

from graph_origami.evidence import encode, publish, require, sha
from splitx.protocol import read
from underfill.audit import decode
from underfill.design import EDITS, OUT
from underfill.protocol import (ARMS, BOUNDS, PRIOR, gate_set, locked_plan, path, request, selection)


def register(write=False):
    frame = locked_plan()
    for file, digest in ((EDITS / 'codex-underfill-arms-freeze.json', ARMS),
                         (EDITS / 'codex-underfill-probe-freeze.json', PRIOR), (OUT / 'bounds.json', BOUNDS)):
        require(sha(encode(read(file))) == digest, 'F3 digest mismatch')
    for arch, stage in (('gfx1201', 'probe'), ('gfx942', 'probe'), ('gfx942', 'panel')):
        gate = decode(stage + '-gate', arch)
        require(gate == gate_set(frame, stage, arch) and not gate['refused'], 'unexpected gate attrition')
        publish(path(stage, arch, 'request'), encode(request(stage, arch, gate)), write)
        require(len(list(selection(frame, stage, arch))) == len(gate['passed']), 'selection changed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    register(parser.parse_args().write)
