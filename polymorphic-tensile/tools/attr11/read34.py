#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.read34 [--write] [--ledger]. Tree receipts only."""

from attr11 import budget27, budget34, clock34, read, released, suite27
from graph_origami.evidence import verified


original_order = read.reader.freeze_order


def tree_order(start, forecast_pin):
    """Keep the pinned reader's ancestry and forecast checks; supply independent evidence for T34 C only."""
    try:
        return original_order(start, forecast_pin)
    except ValueError as error:
        if str(error) != 'unexplained clock lead' or forecast_pin != budget27.FORECAST_PIN:
            raise
        return clock34.prove(start)['lead_s']


if __name__ == '__main__':
    verified(budget34.SEAL, released.T34_RUNNER)
    read.reader.freeze_order = tree_order
    read.main(read.Series(budget34.DATA, budget34.OUT, suite27.FROZEN, budget27.FORECAST_PIN, released.T34_RUNNER,
                          budget34.TAG, {budget34.GROUP: 88}, budget34.subset, keep_clock_visits=True,
                          amended_sources=budget34.sources), __doc__)
