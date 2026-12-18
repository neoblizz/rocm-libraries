"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m pytest -q tools/tcov11/test_mixed.py."""

import pytest

from graph_origami.evidence import parse, sha
from perfwave9 import protocol, schedule
from perfwave9.panel import compact
from tcov11 import census, dense, mixed


def plan():
    frame = parse((census.OUT / 'x4ma-plan.json').read_bytes())
    stream = (census.OUT / 'x4ma-packets.tsv').read_text()
    return frame, stream


def test_mixed_reproduces_both_orientations_and_unscaled_helper():
    frame, stream = plan()
    controls = parse((census.OUT / 'x4ma-selector.json').read_bytes())
    jobs = parse((census.OUT / 'x4ma-jobs.json').read_bytes())
    packets = mixed.bind(frame, stream)
    assert len(packets) == 6 and packets.keys() == controls.keys() == jobs['jobs'].keys()
    assert {row['cell']['dtype'] for row in frame['rows']} == {'fp8', 'f16'}
    assert jobs['plan_sha256'] == sha(compact(frame)) and jobs['build']['packets_sha256'] == sha(stream.encode())
    assert jobs['build']['input_sha256'] == sha(mixed.pack_input(frame))
    for row in frame['rows']:
        case = row['id']
        assert row['ga'] == 2 and row['natural'] == 1 and row['parts'] == 2
        assert [len(call['raw']) * 4 for call in packets[case]['T']['launches']] == (
            [136, 96] if row['epilogue'] == 'plain' else [188, 144])
        assert mixed.command(row, packets[case], ['ST']) == jobs['jobs'][case]['command']
        assert controls[case]['both'] == sha(''.join(line for line in stream.splitlines(True)
                                                 if line.split()[0] == case).encode())


@pytest.mark.parametrize('alter', ['storage', 'mac', 'bias', 'mode', 'uid', 'code', 'gsu', 'ambiguous'])
def test_launch_is_not_inferred_from_name_or_packet_size(alter):
    frame, stream = plan()
    row = frame['rows'][0]
    kernel = frame['kernels'][row['uid']]
    if alter == 'storage':
        row['cell']['dtypeB'] = row['cell']['dtype']
    if alter == 'mac':
        kernel['compute_inputs'][0] = 'Float8_fnuz'
    if alter == 'bias':
        kernel['bias'] = row['bias'] = 1
    if alter == 'mode':
        row['epilogue'] = 'full'
    if alter == 'uid':
        kernel['recipe']['uid'] = '0uA'
    if alter == 'code':
        row['code'] = '0' * 64
    if alter == 'gsu':
        row['parts'] = 4
    if alter == 'ambiguous':
        kernel['refused'].append([[row['cell'][key] for key in ('M', 'N', 'batch', 'K')], 'ambiguous_logic_index'])
    with pytest.raises(ValueError):
        mixed.bind(frame, stream)


def test_invalid_postgsu_words_and_missing_or_foreign_helper_rejected():
    frame, stream = plan()
    post = next(line for line in stream.splitlines() if line.split()[4] == '1')
    wrong = post[:-2] + 'ff'
    with pytest.raises(ValueError, match='PostGSU'):
        mixed.bind(frame, stream.replace(post, wrong))
    with pytest.raises(ValueError, match='geometry'):
        mixed.bind(frame, stream.replace(post + '\n', ''))
    folders = {name: dense.folder(name) for name in frame['releases']}
    if all(path.exists() for path in folders.values()):
        swapped = stream.replace(post.split()[8], 'unregistered_helper')
        with pytest.raises(ValueError, match='helper'):
            schedule.helpers(frame, swapped, releases=folders)
    assert len(protocol.packets(stream)) == 18


def test_ambiguous_source_index_has_no_macro_even_on_rejected_schedule():
    frame, _ = plan()
    kernel = next(iter(frame['kernels'].values()))
    shape = (4096, 32, 1, 16384)
    refused = dict(kernel, threads=64, refused=[[list(shape), 'ambiguous_logic_index']])
    assert dense.schedule(refused, {}) == 'matrix_or_workgroup'
    assert dense.source_macro(shape, refused) == 'ambiguous-index'
    assert dense.candidate(shape, refused, {}) == ('ambiguous_logic_index', None)
    assert dense.source_macro((16, 16, 1, 128), refused) == dense.source_macro(shape, kernel) != 'ambiguous-index'


@pytest.mark.parametrize(('tag', 'count', 'calls'), [('x4ea', 10, 29), ('x4va', 1, 3)])
def test_reciprocal_controls_bind_each_equality_arm_and_only_that_arm(tag, count, calls):
    frame = parse((census.OUT / (tag + '-plan.json')).read_bytes())
    stream = (census.OUT / (tag + '-packets.tsv')).read_text()
    controls = parse((census.OUT / (tag + '-selector.json')).read_bytes())
    packets = mixed.bind(frame, stream)
    assert len(packets) == count and len(protocol.packets(stream)) == calls
    assert controls.keys() == packets.keys()
    for row in frame['rows']:
        case = row['id']
        control = controls[case]
        assert control['source'] != control['control'] and control['family'] == 'Equality'
        assert control['both'] == sha(''.join(line for line in stream.splitlines(True) if line.split()[0] == case).encode())
        assert len(packets[case]['S']['launches']) == 1
        assert len(packets[case]['T']['launches']) == (2 if row['ga'] == 2 else 1)
        assert packets[case]['S']['gsu'] == row['natural'] != row['parts'] == packets[case]['T']['gsu']
    row = frame['rows'][0]
    row['logic_file'] = row['logic_file'].replace('Equality', 'GridBased')
    with pytest.raises(ValueError, match='incumbent'):
        mixed.bind(frame, stream)


def test_plain_controls_only_use_protected_keys_and_bind_every_fresh_file_mode():
    from tcov11 import controls

    screen = parse(controls.SCREEN.read_bytes())
    frame = parse((census.OUT / 'x4pa-plan.json').read_bytes())
    stream = (census.OUT / 'x4pa-packets.tsv').read_text()
    controls_by_id = parse((census.OUT / 'x4pa-selector.json').read_bytes())
    packets = mixed.bind(frame, stream)
    assert set(packets) == controls_by_id.keys()
    assert screen['before']['fresh'] == 116 and screen['totals']['fresh'] == 95
    assert {key: sum(values.values()) for key, values in screen['reservations'].items()} == {'L12': 179, 'L13': 132}
    assert len(protocol.packets(stream)) == 34 and len(frame['rows']) == len(packets) == 13
    assert {(row['logic_file'], 'GA' + str(row['ga'])) for row in frame['rows']} == controls.cells(screen['files'])
    for row in frame['rows']:
        case = row['id']
        assert controls_by_id[case]['both'] == sha(''.join(line for line in stream.splitlines(True)
                                                    if line.split()[0] == case).encode())
        assert any(all(row[key] == item[key] for key in ('index', 'uid', 'problem', 'body'))
                   for item in screen['files'][row['logic_file']]['witnesses'])
        assert len(packets[case]['T']['launches']) == (2 if row['ga'] == 2 else 1)
    floating = next(row for row in frame['rows'] if row['out'] == 'f32')
    kernel = frame['kernels'][floating['uid']]
    kernel['recipe']['types']['mi'] = 'Float'
    assert dense.schedule(kernel, {}) == 'matrix_or_workgroup'
    with pytest.raises(ValueError, match='different serialized incumbent'):
        mixed.bind(frame, stream)
    kernel['recipe']['types']['mi'] = 'XFloat32'
    kernel['compute_inputs'][0] = 'Half'
    with pytest.raises(ValueError, match='plain MAC'):
        mixed.bind(frame, stream)
