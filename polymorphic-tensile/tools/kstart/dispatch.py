#!/usr/bin/env python3
"""Usage: python3 -B -m kstart.dispatch {gate,measure} PIN run LANE HOST [N] | publish | check RAW_SHA."""

import sys

from graph_origami.evidence import encode, require
from kstart import acquire
from kstart.admission import preflight
from kstart.panel import reproduce


def verify(stage, pin):
    require(stage in ('gate', 'measure'), 'panel only')
    plan, freeze, _, _ = acquire.setup(stage, pin)
    preflight(plan, stage, freeze)
    require(encode(plan) == encode(reproduce()), 'not the registered panel')


def checked(stage, pin, publication):
    verify(stage, pin)
    return acquire.checked(stage, pin, publication)


if __name__ == '__main__':
    stage, pin, action, *args = sys.argv[1:]
    verify(stage, pin)
    if action == 'run':
        acquire.run(stage, pin, *args)
    else:
        require((action == 'publish' and not args) or (action == 'check' and len(args) == 1), __doc__)
        if action == 'publish':
            acquire.capture(stage, pin)
        frames = acquire.checked(stage, pin, args[0] if args else None)
        print(sum(not row['refusal'] for row in frames.values()), 'complete of', len(frames))
