"""Usage: tools/gfx1201_10/cpu.sh -m pytest -q tools/burst12/test_controls.py"""

import pytest

from burst12.controls import event_counts, view


def test_silent_is_not_a_zero_price():
    names = ['SQ_WAVES', 'SQ_INSTS_VALU']
    rows = [dict(counts=[16, 0])] * 760
    counts = event_counts(rows, names, 16)
    assert counts['SQ_WAVES']['exact'] == 760
    assert not counts['SQ_INSTS_VALU']['all_positive']
    assert event_counts(rows, names, 15)['SQ_WAVES']['exact'] == 0
    with pytest.raises(ValueError):
        event_counts(rows[:-1], names, 16)


def test_reader_view_does_not_rewrite_packet_bytes():
    gpu = dict(devices={'0': dict(runtime=70125424, driver=70125424)}, max_mhz=2400)
    raw = b'DEVICE gfx1201 32 70125424 70125424 2400000 Generic\nBIND Generic\nEND\n'
    assert view(raw, gpu, 'Generic').partition(b'\n')[2] == raw.partition(b'\n')[2]
    with pytest.raises(ValueError):
        view(raw, gpu, 'Other')
