"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sweep12s."""

from sweep12s.score import secondary


def test_d19_cutoffs():
    rows = [dict(long=True, observed=10., predicted_pct={'F2+GA3': 10., 'Fp8': 0.})] * 32
    assert secondary(rows[:9], 12201)['status'] == 'insufficient'
    assert secondary(rows[:10], 12201)['status'] == 'descriptive'
    assert secondary(rows[:31], 12299, True)['status'] == 'descriptive'
    assert secondary(rows, 12299, True)['passed']
    assert secondary(rows, 12201)['status'] == 'descriptive'


def test_missing_and_short_never_imputed():
    rows = [dict(long=False), dict(long=True, predicted_pct={'Fp8': 0})]
    assert secondary(rows, 12201) == dict(n=0, not_computed=1, seed=12201, status='not computed')
