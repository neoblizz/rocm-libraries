"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12b/test_odd.py"""

from copy import deepcopy

import pytest

from cov12b import odd, odd_price, odd_scan, odd_service
from graph_origami.evidence import parse


@pytest.fixture(scope='module')
def diagnostic():
    report = parse(odd_service.SCREEN.read_bytes())
    frame = report['diagnostic']
    raw, receipt = odd_scan.packets(frame)
    assert receipt == report['preflight'] and receipt['d27']['flags'] == {'11111': 8}
    return report, odd.bind(frame, raw.decode('ascii'))


def test_native_cut_not_a_draw(diagnostic):
    report, packets = diagnostic
    assert not report['registration'] and report['profile'] == odd_price.rates()
    assert report['closure']['joint']['components'] == 2 and not any(report['closure']['joint']['hits'].values())
    assert {row['problem'] for row in report['diagnostic']['rows']} == {'gfx942|512|256|511|1', 'gfx942|512|256|1023|1'}
    assert all(counts['v_dot2_f32_f16'] == counts['v_mfma_f32_32x32x8_f16'] == 136
               for counts in report['static_opcodes'].values())
    assert odd_service.record(report) == parse(odd_service.EDIT.read_bytes())
    for arms in packets.values():
        assert [call['space'] for arm in 'ST' for call in arms[arm]['launches']] == [0, 1050624, 1050624]


def test_reject_wrong_bias_or_split(diagnostic):
    report, packets = diagnostic
    frame = odd_scan.subset(report['diagnostic'], odd.CONTROL)
    row, = frame['rows']
    kernel = frame['kernels'][odd.CONTROL]
    for field, value in (('gradient', 'A'), ('bias_type', 'bf16'), ('bias_workspace', 0)):
        with pytest.raises(ValueError, match='B-gradient output'):
            odd.identity(dict(row, **{field: value}), kernel)
    with pytest.raises(ValueError, match='wrong odd incumbent'):
        odd.identity(dict(row, cell=dict(row['cell'], K=512)), kernel)
    for offset in (7, 28, 30):
        arm = deepcopy(packets[row['id']]['T'])
        arm['launches'][0]['raw'][offset] ^= 1
        with pytest.raises(ValueError, match='gradient main packet'):
            odd.validate(row, kernel, 'T', arm, *arm['launches'])
    for field, value in (('groups', 64), ('space', 1048576), ('symbol', '0' * 64)):
        arm = deepcopy(packets[row['id']]['T'])
        arm['launches'][1][field] = value
        with pytest.raises(ValueError, match='gradient PostGSU packet'):
            odd.validate(row, kernel, 'T', arm, *arm['launches'])
    with pytest.raises(ValueError, match='wrong gradient allocation'):
        odd.validate(row, kernel, 'T', arm, arm['launches'][0], None)
