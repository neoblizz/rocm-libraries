"""Usage: tools/model12/cpu.sh test -k work_probe (invented spans, never GPU data)."""

from itertools import product

import pytest

from busyrate9 import meter
from model12 import work_probe, work_rates


def simulated(tiles, words, block, parts=2, threads=256):
    fields = ['VISIT', tiles, words, block]
    waves = tiles * threads // 64
    for slot in (0, 1, 1, 0):
        if slot ^ (block % 2):
            fields += [1, 15, (parts - 1) * waves * 60, waves * 200, int(parts == 2)]
        else:
            fields += [0, 10, parts * waves * 100, 0, 0]
    return ' '.join(map(str, fields))


@pytest.mark.parametrize('parts,threads', product(work_probe.SPLITS, work_probe.THREADS))
def test_wave_counts_mirror_and_signed_cost(parts, threads):
    lines = [simulated(tiles, words, block, parts, threads) for tiles, words, block in product(
        work_probe.counts(parts), work_probe.WORDS, range(work_probe.VISITS))]
    summaries = work_rates.summarize([meter.DEVICE, *lines, 'END'], parts, threads, 4)
    assert len(summaries) == 18
    for row in summaries:
        assert row['terminal']['median'] == 100 / (threads // 64)
        assert row['nonterminal']['median'] == -40 / (threads // 64)
        assert row['event_pct']['median'] == 50
        assert row['work_pct']['median'] == pytest.approx(100 * (((parts - 1) * 60 + 200) / (parts * 100) - 1))


@pytest.mark.parametrize('field,value', [(3, '1'), (4, '1'), (5, 'nan'), (6, '0'), (7, '1'), (12, '0'), (13, '32768')])
def test_bad_role_or_event_aborts(field, value):
    fields = simulated(1, 4, 0).split()
    fields[field] = value
    with pytest.raises(ValueError):
        work_rates.visit(' '.join(fields), 2, 256, 1, 4, 0)


def test_cannot_mix_partial_capture_or_launch():
    with pytest.raises(ValueError):
        work_rates.estimate({'0': {}})
    with pytest.raises(ValueError):
        work_rates.summarize([meter.DEVICE, simulated(1, 1, 0), 'END'], 2, 256, 1)
