"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sweep12p/test_e1.py."""

from math import log
from statistics import stdev

import pytest

from sweep12p.e1_score import measure


def test_median_log():
    values = [dict(S=before, T=after) for before, after in zip((1, 1, 1, 4, 100), (1, 4, 2, 5, 100))]
    result = measure(values, log(2))
    assert result['log_ratio'] == log(4)
    assert result['agree'] and result['sd_log']['T'] == stdev(map(log, [1, 4, 2, 5, 100])) and result['noisy']
    assert not measure([dict(S=1, T=1)] * 5, -1)['agree']
    with pytest.raises(ValueError):
        measure(values[:3], log(2))
    with pytest.raises(ValueError):
        measure([dict(S=1, T=float('nan'))] * 5, log(2))
