#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.read27 [--write] [--ledger] [--cached] [--partial]."""

from attr11 import budget27, read
from attr11.released import T27_RUNNER
from attr11.suite27 import DATA, FROZEN, OUT, PANELS, TAG, subset
from graph_origami.evidence import verified


if __name__ == '__main__':
    counts = {key: size for key, (_, size) in PANELS.items()}
    verified(budget27.SEAL, T27_RUNNER)
    read.main(read.Series(DATA, OUT, FROZEN, budget27.FORECAST_PIN, T27_RUNNER, TAG, counts, subset,
                          keep_clock_visits=True, amended_sources=budget27.sources), __doc__)
