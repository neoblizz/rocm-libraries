"""Usage: tools/model12/cpu.sh test -k ga4 (CPU-only algebra and guard checks)."""

import pytest

from model12 import ga4, probe


def table():
    main = [dict(threads=threads, grid=grid, cycles=threads + 2 * grid)
            for threads in probe.THREADS for grid in probe.GRIDS]
    helper = [dict(vw=vw, groups=groups, parts=parts, cycles=vw * 1000 + groups * parts)
              for vw in (1, 2) for groups in probe.GROUPS for parts in probe.PLANES]
    return dict(matrix=main, stage=[dict(row, cycles=1) for row in main], helper=helper)


@pytest.mark.parametrize('height,width,expected', [(2, 1024, (1, 8)), (2, 1025, (2, 5)), (3, 1024, (1, 12)),
                                                    (2048, 2, (2, 8)), (1, 1, (1, 1))])
def test_helper_packet_threshold_and_partial_group(height, width, expected):
    assert ga4.helper_grid(height, width, 1) == expected


def test_interpolate_only_in_grid_and_planes():
    model = ga4.Service(table())
    assert model.iteration('matrix', 128, 17) == pytest.approx(162)
    assert model.iteration('matrix', 256, 76) == 408
    assert model.post(2, 4864, 76) == 2000 + 4864 * 76
    assert model.post(1, 9, 7) == pytest.approx(1063)
    assert model.post(2, 9, 7) == pytest.approx(2063)
    for args in ((4, 1, 4), (1, 4865, 4), (1, 1, 3), (2, 1, 77)):
        with pytest.raises(ValueError):
            model.post(*args)
    for args in ((96, 8), (64, 77), (64, 0)):
        with pytest.raises(ValueError):
            model.iteration('stage', *args)


def test_incomplete_table_or_duplicate_rejected():
    rates = table()
    rates['matrix'].pop()
    with pytest.raises(ValueError):
        ga4.Service(rates)
    rates = table()
    rates['helper'].append(rates['helper'][-1])
    with pytest.raises(ValueError):
        ga4.Service(rates)


@pytest.mark.parametrize('panel_bytes,lds,service', [(32, 10, 4 * 80), (400, 10, 400), (32, 500, 500)])
def test_factorial_has_one_post_and_no_other_term(panel_bytes, lds, service):
    shape = dict(threads=64, grid=8, mfma_per_wave=4, panel_bytes=panel_bytes, iters=3,
                 vw=2, groups=8, parts=4)
    before = dict(cycles=20000, post=4400)
    after = dict(cycles=24000, post=0, loop=12000, lds=lds, weight=.5)
    result = ga4.replace(shape, before, after, ga4.Service(table()))
    corrected_s, corrected_t = 20000 - 4400 + 2032, 24000 - 12000 + .5 * 3 * service
    assert list(result['cycles']['S'].values()) == [20000, 20000, corrected_s, corrected_s]
    assert list(result['cycles']['T'].values()) == [24000, corrected_t, 24000, corrected_t]
    assert result['delta_pct']['both'] == 100 * (corrected_t / corrected_s - 1)
    assert result['delta_pct']['zero'] == 0
    with pytest.raises(ValueError):
        ga4.replace(shape, before, dict(after, post=1), ga4.Service(table()))
