"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12b/test_charge.py"""

import pytest

from cov12b import charge


def trace(negative_visits=0):
    lines = ['DEVICE gfx942 304 70226015 70226015 2100000']
    for visit in range(15):
        for step in range(5):
            count = charge.GRID[(step + visit) % 5]
            change = -1 if visit < negative_visits else 1
            order = [(slot ^ (visit & 1)) for slot in [0, 1, 1, 0]]
            slots = ' '.join(f'{arm} {2 + arm * change}' for arm in order)
            lines.append(f'CELL 2 256 {count} {visit} {slots}')
    return lines + ['END']


def test_fixed_order_and_positive_majority():
    assert charge.summarize(trace(3), 2, 256)[0]['elements_per_us'] == 32768
    assert charge.summarize(trace(4), 2, 256)[0]['elements_per_us'] is None
    broken = trace()
    broken[2], broken[3] = broken[3], broken[2]
    with pytest.raises(ValueError, match='order drift'):
        charge.summarize(broken, 2, 256)
    with pytest.raises(ValueError, match='incomplete'):
        charge.summarize(trace()[:-1], 2, 256)


def test_final_writer_not_split_partial_grid():
    row = dict(ga=2, auxiliary='f16', gradient=None, out='f16', epilogue='relu', cell=dict(M=5, N=13, batch=1))
    cells = charge.summarize(trace(), 2, 256)
    main = dict(width=256, groups=72)
    post = dict(width=256, groups=4096)
    natural = charge.endpoint(row, dict(gsu=1, launches=[main]), cells)
    split = charge.endpoint(row, dict(gsu=2, launches=[main, post]), cells)
    assert natural['writer'] == 'main' and natural['bracket'] == [16, 128]
    assert split['writer'] == 'post' and split['active'] == 304
    assert natural['billed'] == split['billed'] == 128 and split['e_bytes'] == 130
    assert natural['cycles'] == 2100 * 128 / (72 * 32768) and split['cycles'] < natural['cycles']
    cells[1]['elements_per_us'] = None
    with pytest.raises(ValueError, match='unsupported service'):
        charge.endpoint(row, dict(gsu=1, launches=[main]), cells)
    with pytest.raises(ValueError, match='unpriced'):
        charge.endpoint(dict(row, gradient='D'), dict(gsu=2, launches=[main, post]), cells)
