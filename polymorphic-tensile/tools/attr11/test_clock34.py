"""Usage: tools/attr11/cpu.sh python3 -B -m pytest -q tools/attr11/test_clock34.py."""

from decimal import Decimal

import pytest

from attr11 import budget27, budget34, clock34, read34
from graph_origami.evidence import parse


def test_clock_lead_requires_the_actual_sealed_tree_start():
    runs = list(map(parse, (budget34.OUT / 'runs.jsonl').read_bytes().splitlines()))
    first, second, _ = [run['metadata']['start'] for run in runs]
    with pytest.raises(ValueError, match='unexplained clock lead'):
        read34.original_order(first, budget27.FORECAST_PIN)
    assert read34.tree_order(first, budget27.FORECAST_PIN) == 40.259
    assert read34.tree_order(second, budget27.FORECAST_PIN) < 0
    for changed in [dict(first, mode=second['mode']), dict(first, started='2026-12-18T11:38:19.741+00:00'),
                    dict(first, experiment='attr11t27')]:
        with pytest.raises(ValueError, match='wrong tree C witness'):
            read34.tree_order(changed, budget27.FORECAST_PIN)
    with pytest.raises(ValueError, match='late forecast'):
        read34.tree_order(first, first['commit'])


def test_clock_brackets_must_be_ordered_and_complete():
    samples = [['120.2', '100', '120.4']] * 3
    assert clock34.bracket(samples, 101, True) == Decimal('20.2')
    for invalid in [samples[:2], [*samples[:2], ['120', '105', '120.2']], [*samples[:2], ['120', '100', '121']]]:
        with pytest.raises(ValueError, match='clock'):
            clock34.bracket(invalid, 101, True)
