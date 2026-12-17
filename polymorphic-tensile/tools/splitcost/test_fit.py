"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitcost/test_fit.py."""

import numpy as np
import pytest

from splitcost.fit import BYTE_FIELDS, coverage, fit, line, through_zero
from splitcost.model import features
from splitcost.protocol import stage_frame


@pytest.mark.parametrize(('response', 'expected'), [([3, 5, 7], (1, 2)), ([3, 2, 1], (2, 0)),
                                                    ([-1, -1, -1], (0, 0)), ([-1, 1, 3], (0, 10 / 14))])
def test_nnls_faces(response, expected):
    observed = line(np.array([1, 2, 3]), np.array(response))
    assert observed == pytest.approx(expected)


def test_through_zero():
    design = np.array([0, 1, 2])
    assert through_zero(design, np.array([2, 0, -1])) == 0
    assert through_zero(design, np.array([6, 2, 4])) == 2
    assert through_zero(design * 0, design) is None
    with pytest.raises(ValueError):
        line(design + 1., np.array([np.nan, 0, 1]))


def test_probe_only_constraints():
    pairs, blocks = [], []
    for level in range(1, 7):
        design = dict(post_bytes=level * 20, excess_bytes=level * 12, dense_bytes=level * 16, extra_rounds=level - 1)
        pairs.append(dict(arch='gfx942', uid=str(level % 2), level=level, parts=2 if level % 2 else 4,
                          features=design, native_post=0))
        blocks.append([[[5. + 0.25 * level * 20, depth * 10 + 0.5 * level * 12]] * 6 for depth in (1, 2)])
    data = np.array(blocks)
    computed = fit('gfx942', pairs, data, 6106, 20)
    for key, expected in [('F', 5), ('R', 0.25), ('W', 0.5)]:
        assert computed['rates'][key] == pytest.approx(expected)
        assert computed['ci95'][key] == pytest.approx([expected, expected])
    for key, expected in [('post', 2), ('main', 1)]:
        assert sum(pair['leverage'][key] for pair in pairs) == pytest.approx(expected)
    assert all(fold['held_uid'] not in fold['training_uids'] for fold in computed['leave_one_body_out'])
    assert fit('gfx942', pairs[:3], data[:3], 6106, 20)['rates'] is None
    assert fit('gfx942', [item | dict(parts=4) for item in pairs], data, 6106, 20)['rates'] is None
    for broken in (data[:, :1], data[:, :, 1:], data * np.nan):
        with pytest.raises(ValueError):
            fit('gfx942', pairs, broken, 6106, 20)
    with pytest.raises(ValueError, match='mixed probe'):
        fit('gfx1201', pairs, data, 6106, 20)


@pytest.mark.parametrize(('arch', 'outside', 'initial'), [('gfx942', 7, 30), ('gfx1201', 9, 44)])
def test_registered_coverage(arch, outside, initial):
    rows = [row for row in stage_frame('probe')['rows'] if row['arch'] == arch]
    probes = [row for row in rows if row['role'] == 'probe']
    tests = [row for row in rows if row['role'] == 'test' and not row['exact']]
    limits = coverage(probes, tests)
    assert limits['extrapolated'] == outside
    original = coverage([row for row in probes if row['level'] in range(3)], tests)['ranges']['post_bytes']
    assert original['below'] + original['above'] == initial
    for row in rows:
        dense, post, excess = [features(row)[key] for key in BYTE_FIELDS]
        assert post + excess == 2 * dense == 2 * row['workspace']
