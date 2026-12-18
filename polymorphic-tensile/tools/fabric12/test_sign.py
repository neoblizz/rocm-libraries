"""Usage: tools/fabric12/cpu.sh test -k sign"""

import pytest

from fabric12.sign import components, measured


def test_sign_pair_before_reducing():
    visits = [[100, 10, 0, 10, 1, 1], [100, 10, 0, 20, 0, 0], [100, 10, 0, 10, 10, 0]] * 2
    outside, main_read, main_write, helper, total, reads, writes = components(visits)
    assert (outside, main_read, main_write, helper, total, reads, writes) == (10, -100, 0, 2, -90, -99, 1)
    assert outside != main_write + helper


def test_sign_can_be_negative_and_bad_anchor_is_not_accepted():
    visits = [[0, 20, 100, 2, 3, 4]] * 6
    sample = dict(invalid=[], change=[89, 103, -14, 100],
                  counts={stage: [0, 0, 0, 0, read, 0, 0, write]
                          for stage, read, write in [('S', 0, 20), ('T', 100, 2), ('Tp', 3, 4)]})
    assert measured(visits, sample)['outside'] == -11
    sample['change'][0] += 1
    with pytest.raises(ValueError, match='mismatch'):
        measured(visits, sample)


@pytest.mark.parametrize('visits', [[[0] * 6] * 5, [[0] * 5] * 6, [[-1] * 6] * 6, [[True] * 6] * 6])
def test_sign_requires_complete_integer_counts(visits):
    with pytest.raises(ValueError, match='invalid paired visits'):
        components(visits)
