"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sign12/test_score.py."""

from eval12.score import sign_test, signs
from sign12.score import CONTROL, EDGE, SEED, historical, paired_net


def sample(observed, resolved, control, edge):
    return dict(resolved=resolved, observed=observed, predicted_pct={CONTROL: control, EDGE: edge})


def test_primary_can_pass_while_losing_to_p1():
    rows = ([sample(-5, True, -1, -1)] * 52 + [sample(5, True, 1, -1)] * 8
            + [sample(1, False, 1, -1)] * 40 + [sample(5, True, 1, 1)] * 900)
    primary = sign_test(rows, EDGE, SEED, prior_gates=True)
    assert primary['passed'] and primary['calls']['net'] == 44
    assert primary['calls']['precision'] == .52 and primary['calls']['unresolved'] == 40
    paired = paired_net(rows)
    assert paired['net'] == -8 and paired['interval95_hits'] == [-14, -3]
    comparator = sign_test(rows, EDGE, SEED, against=CONTROL)
    assert comparator['calls']['net'] == 44 and paired['difference'] == comparator['difference']
    assert paired['interval95'] == comparator['interval95']


def test_zero_is_binary_non_gain_not_strict_hit():
    rows = [sample(1, True, 0, -0.), sample(-1, True, 0, 0)]
    counts = signs(rows, EDGE)
    assert counts['calls'] == 0 and counts['binary_hits'] == 1 and counts['strict_hits'] == 0
    assert not sign_test(rows, EDGE, SEED, prior_gates=True)['passed']
    assert paired_net(rows)['interval95_hits'] == [0., 0.]
    assert historical(counts)['precision']['above'] is None


def test_exact_history_is_not_rounded_gate():
    tied = historical(dict(wins=73, calls=144, resolved_gains=448))
    assert not tied['precision']['above'] and not tied['recall']['above']
    opposite = historical(dict(wins=32, calls=63, resolved_gains=198))
    assert opposite['precision']['above'] and not opposite['recall']['above']
    assert 32 / 63 < .51 and 32 / 198 > .16
