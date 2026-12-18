"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sign12/test_join.py."""

import pytest

from sign12 import join, rates


def mock(gpu, command):
    yield 'DEVICE gfx942 304 7 7 2100'
    for visit in range(15):
        for step in range(5):
            words = 1 << ((step + visit) % 5)
            for position, mode in enumerate(([0, 1, 1, 0], [1, 0, 0, 1])[(visit + int(gpu)) % 2]):
                elapsed = .001 * (1 + mode * (2 * int(gpu) + 1))
                yield ' '.join(['BLOCK', *command['argv'], *map(str, (words, visit, position, mode)),
                                *([str(elapsed)] * 8)])
    yield 'PASS'


def test_full_comparisons_and_mirroring():
    jobs = {gpu: {command['id']: list(mock(gpu, command)) for command in join.commands()} for gpu in join.DEVICES}
    result = rates.estimate(jobs)
    assert len(result['cells']) == 120 and result['admitted']
    assert all(cell['H_us'] == 2 for cell in result['cells'])
    assert result['gates']['0']['contrasts']['4'] == dict(n=40, negative=40, median_us=-2)
    assert result['gates']['1']['contrasts']['8'] == dict(n=30, negative=30, median_us=-18)
    first = jobs['0']['join-2-2-1']
    for visit in range(15):
        for position in range(4):
            index = 1 + 4 * (5 * visit + (-visit) % 5) + position
            first[index] = ' '.join(first[index].split()[:8] + ['0.002'] * 8)
    failed = rates.estimate(jobs)
    assert not failed['admitted'] and failed['gates']['0']['nonpositive'] == 1
    assert all(cell['H_us'] is None for cell in failed['cells'])


def test_reject_missing_slots_wrong_order_or_nonpositive_events():
    command = join.commands()[0]
    source = list(mock('0', command))
    for corrupted in (source[:-1], source[:-2] + ['PASS'], [source[0], source[2], source[1], *source[3:]],
                      [source[0], source[1].replace('0.001', '0'), *source[2:]],
                      [source[0], source[1].replace('0.001', 'nan'), *source[2:]]):
        with pytest.raises(ValueError):
            list(rates.visits('0', command, corrupted))


@pytest.mark.parametrize('bad', [4, 8])
def test_no_positive_or_tied_serial_contrast(bad):
    cells = {(parts, width, tiles, words): parts - 1 if parts == bad else 1
             for parts in join.SPLITS for width in join.BYTES for tiles in join.grids(parts) for words in join.WORDS}
    assert not rates.contrasts(cells)['passed']
