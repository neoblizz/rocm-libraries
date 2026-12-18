"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_extensions.py"""

from types import SimpleNamespace

import pytest

from detaxis.registry import expand
from eval11 import blind, extensions, registry


def specimen(number, file, cell):
    return dict(uid=f'0u{number}', id=f'case{number}', body=f'body{number}', symbol=f'symbol{number}',
                problem=f'problem{number}', logic_file=file, stratum=cell, ga=2 + number % 2,
                natural=1 + (number // 2) % 2, macro='example')


def test_file_first_and_no_reuse_in_direction_fill():
    rare = specimen(1, 'rare', 'small')
    common = [specimen(number, 'common', 'large') for number in range(2, 10)]
    for number, field in enumerate(registry.IDENTITY):
        common[number][field] = rare[field]
    chosen = extensions.choose({('rare', 'small'): [rare], ('common', 'large'): common}, 12)
    assert chosen[0] == rare and len(chosen) == 5
    registry.crosscheck({field: set() for field in registry.IDENTITY}, chosen)


def test_blind_halves_cover_every_registered_job_without_reordering_or_editing_commands():
    jobs = {str(number): {'command': str(number)} for number in range(1999, -1, -1)}
    first, second = [blind.half(jobs, part) for part in (0, 1)]
    assert len(first) == len(second) == 1000 and first.keys().isdisjoint(second)
    assert first | second == jobs and list(first) == sorted(jobs)[::2]
    with pytest.raises(ValueError, match='gate chunk'):
        blind.half(jobs, 2)


def test_proof_exposure_propagates_across_release_boundaries():
    exposed = specimen(1, 'file', 'small')
    blocked = {field: set() for field in registry.FIELDS}
    registry.include(blocked, [exposed])
    kernels = {}
    for number, body, symbol in [(3, 'third', 'shared'), (2, exposed['body'], 'shared'), (4, 'clean', 'unique')]:
        kernels[number] = dict(abi=dict(body=body), recipe=dict(uid=f'0u{number}', index=number, symbol_sha256=symbol),
                               release=str(number), macro='macro')
    expand(list(extensions.aliases(kernels)), blocked)
    assert blocked['uid'] == {'1', '2', '3'} and blocked['body'] == {'body1', 'third'}
    assert 'unique' not in blocked['symbol']


def test_unpublished_exclusion_set_never_registers(tmp_path):
    interface = SimpleNamespace(census=SimpleNamespace(OUT=tmp_path))
    assert extensions.proof_keys(interface, {}, {}, [], {}, True) == ({}, None)
    with pytest.raises(FileNotFoundError):
        extensions.proof_keys(interface, {}, {}, [], {}, False)


def test_replication_waits_for_both_label_disclosures(monkeypatch, tmp_path):
    monkeypatch.setattr(registry, 'OUT', tmp_path)
    with pytest.raises(ValueError, match='both label'):
        extensions.l4_prerequisites()


def test_joint_wave_requires_both_new_proof_ledgers(tmp_path):
    interface = SimpleNamespace(census=SimpleNamespace(OUT=tmp_path))
    for name in ('x2v', 'x2i'):
        with pytest.raises(FileNotFoundError, match=name):
            extensions.proof_keys(interface, {}, {}, [], {}, False, name)
    assert [blind.binary(panel).name for panel in extensions.WAVE.values()] == ['abi1', 'abi2v', 'abi2i']
    with pytest.raises(ValueError, match='no typed'):
        blind.binary('unregistered')


@pytest.mark.parametrize(('field', 'wrong'), [('gradient', 'A'), ('bias_workspace', 64), ('bias_bytes', 256),
                                             ('natural', 2), ('ga', 3), ('out', 'f16')])
def test_d18_both_outputs_required(field, wrong):
    row = dict(ga=2, natural=1, parts=2, out='bf16', gradient='B', release='GradB', bias_bytes=64,
               bias_workspace=256, cell=dict(N=32, batch=1, dtype='bf16', dtypeB='bf16'))
    extensions.gradient_contract([row])
    assert blind.binary('L7').name == 'abi2g'
    with pytest.raises(ValueError, match='D18'):
        extensions.gradient_contract([row, dict(row, **{field: wrong})])
