"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12b/test_odd.py"""

from copy import deepcopy
import struct

import pytest

from cov12b import odd, odd_control as control, odd_live, odd_price, odd_replay, odd_scan, odd_service
from eval12 import forecast
from graph_origami.evidence import parse, sha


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


@pytest.mark.parametrize('depth', [511, 1023])
def test_exact_odd_fixture_identity(depth):
    prefix, count = depth - 1, 1 << (depth.bit_length() - 1)
    for left in range(1, 8):
        for right in range(1, 6):
            dot, bias = 0, 0
            for inner in range(depth):
                vary = inner >= prefix - count // 2
                sign = -1 if inner < (prefix - count) // 2 else 1
                first = left * (1 + vary) if inner != prefix else 0
                second = right * sign * (2 - vary) if inner != prefix else 0
                dot += first * second
                bias += second
            assert dot == 2 * left * right * count and bias * 2 == 3 * right * count


def test_frozen_tn_only_forecast_and_receipt():
    frame, digest = control.registered(odd_live.REGISTRATION)
    row, = frame['rows']
    assert row['uid'] == odd.CONTROL and row['cell']['K'] == 511 and frame['preflight']['d27']['flags'] == {'11111': 2}
    edit = parse(control.EDIT.read_bytes())
    assert edit['measured_delta'] is None and edit['evidence']['plan'] == digest
    assert 'EPILOGUE' in edit['nodes'] and 'perf:EPILOGUE->TIME' in edit['edges']
    assert edit['evidence']['jobs'] == sha(control.JOBS.read_bytes())
    packet, build, jobs = odd_live.serialize(frame, frame['preflight'])
    assert build == parse(control.JOBS.read_bytes())['build'] and packet == control.PACKETS.read_bytes()
    assert edit['evidence']['packets'] == sha(packet)
    item, = edit['predicted_delta'].values()
    forecast.check_price(row, item, jobs[row['id']], False, expected_method=odd_price.METHOD)
    bound = odd.bind(frame, packet.decode('ascii'))[row['id']]
    for arm, longest, main, helper in (('S', 512, 512, 0), ('T', 256, 2048, 98304)):
        bill = odd_price.endpoint(row, frame['kernels'][row['uid']], bound[arm])
        assert bill == item['b_service'][arm] and bill['cycles'] > 0 and all(cost > 0 for cost in bill['terms'].values())
        assert bill['longest_issued_k'] == longest and bill['main_store_bytes'] == main
        assert bill['helper_sector_bytes'] == helper
        assert item['cycles'][arm]['F0+B'] == item['cycles'][arm]['F0'] + bill['cycles']


def test_exposed_full_oracle_is_not_a_cross_split_equality_claim():
    files = parse(odd_replay.OUT.read_bytes())
    record = parse(control.GATE.read_bytes())
    odd_replay.verify(files, record)
    row, = record['rows'].values()
    assert row['gates']['S'][0] == row['gates']['T'][0]
    assert row['gates']['S'][3] != row['gates']['T'][3]
    row['gates']['S'][3][1] ^= 1
    with pytest.raises(ValueError, match='wrong public gradient admission'):
        odd_replay.verify(files, record)
    with pytest.raises(ValueError, match='transcript mismatch'):
        odd_replay.verify(dict(files, **{'gpu7-0000.out': ''}), record)


def test_public_exact_digest_from_independent_half_encoding():
    frame, _ = control.registered(odd_live.REGISTRATION)
    row, = frame['rows']
    rows, cols, depth = (row['cell'][name] for name in 'MNK')
    assert (rows, cols, depth) == (512, 256, 511)
    count = 1 << (depth.bit_length() - 1)

    def term(position, value):
        bits, = struct.unpack('<H', struct.pack('<e', value))
        return ((bits ^ position) * (position + 1)) & 0xffffffff

    digest = 0
    for position in range(0, rows * cols, 256):
        column, offset = divmod(position, rows)
        digest ^= term(position, (1 + offset % 7) * (1 + column % 5) * count / 512)
    for column in range(cols):
        digest ^= term(column, (1 + column % 5) * 3 * count / 64)
    gates = parse(control.GATE.read_bytes())['rows'][row['id']]['gates']
    assert gates['S'][0] == gates['T'][0] == [8, digest]
