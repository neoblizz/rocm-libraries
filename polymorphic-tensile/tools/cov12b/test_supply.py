"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12b/test_supply.py"""

from copy import deepcopy

import pytest

from cov12b import census, checks, control, fnuz, route, supply
from graph_origami.evidence import parse, sha
from perfwave9.panel import compact


@pytest.mark.parametrize('name, digit, tags', [
    ('unreleased_multiple_key_guards', '3', {'x1d', 'x4ea'}),
    ('unreleased_allocation_bound', 'b', {'b1ab'}),
])
def test_frozen_supply(name, digit, tags):
    raw = (census.OUT / f'supply-{name}.json').read_bytes()
    frame = parse(raw)
    edit = parse((checks.EDIT / f'codex-cov12b-{name}.json').read_bytes())
    assert edit['evidence']['sha256'] == sha(raw) and not frame['registration']
    assert edit['predicted_delta']['method'] == 'F0' and edit['measured_delta'] is None
    row, = frame['rows']
    record = frame['files'][row['logic_file']]
    assert record['digit'] == digit and record['fresh'] == [row['id']]
    assert frame['counts']['unlocked'] == frame['counts']['pairs'] == 1
    assert set(frame['inputs']['proofs']['evidence']) == tags
    assert frame['closure']['joint_both']['components'] == 2
    assert not any(frame['closure']['joint_both']['hits'].values())
    assert route.d27(frame) == frame['selector']
    stream, build, jobs = route.serialize(frame)
    assert build == frame['build'] and frame['packet_hashes'] == {row['id']: jobs[row['id']]['packets_sha256']}
    arms = fnuz.bind(frame, stream.decode('ascii'))[row['id']]
    assert supply.packet_abi(arms) == frame['inputs']['proofs']['abi']
    swapped = deepcopy(arms)
    swapped['T']['launches'][0]['raw'][2] = 0
    with pytest.raises(ValueError, match='XCC'):
        supply.packet_abi(swapped)
    with pytest.raises(ValueError, match='wire'):
        fnuz.bind(dict(frame, extension='x4m'), stream.decode('ascii'))


def test_only_exposed_row_has_a_forecast():
    frame = parse(control.PLAN.read_bytes())
    public, blind = control.choose(route.screen())
    assert frame['rows'] == [public] and blind['problem'] != public['problem']
    jobs = control.jobs(False)
    assert jobs[control.JOBS] == compact(parse(control.JOBS.read_bytes()))
    assert jobs[control.EDIT] == control.EDIT.read_bytes()
    assert parse(jobs[control.EDIT])['predicted_delta']['case'] == public['id']
    with pytest.raises(ValueError, match='device profile'):
        route.prices(frame, control.PACKETS.read_text(), power_cap_w=600, cus=304)
