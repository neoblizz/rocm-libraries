"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/xcov11/test_scope.py."""

from copy import deepcopy

import pytest

from graph_origami.evidence import parse, sha
from xcov11 import capacity, census, coverage, inventory, proof, releases, texts, wire


def test_census_reproduces_all_exclusions():
    report = releases.audit()
    assert parse((census.OUT / 'source.json').read_bytes()) == report
    assert report['classes']['x3f']['by_disposition']['build']['exact_keys'] == 1633353
    assert report['classes']['x3s']['by_disposition']['build']['exact_keys'] == 1723492
    assert releases.classify(dict(DataType=4, DestDataType=4, TransposeA=True, TransposeB=False,
                                  Sparse=1, SwizzleTensorA=True), 'GridBased', 'x3s') == (None, 'metadata_unbound')


def test_float_supply_matches_the_exposed_witness_and_layout_not_just_the_counts():
    report = parse((census.OUT / 'x3f-capacity.json').read_bytes())
    assert capacity.check(report, {'NN', 'NT', 'TN', 'TT'}) == {}
    tables = report['tables']
    capacity.check_float(tables)
    for change in (dict(NT=tables['TN'], TN=tables['NT']), dict(NN=dict(tables['NN'], specimens={})),
                   dict(TT=dict(tables['TT'], eligible=0))):
        with pytest.raises(ValueError, match='Float boundary'):
            capacity.check_float(dict(tables, **change))


def test_native_float_not_tf32_or_metadata():
    problem = dict(aType='Float', bType='Float', cType='Float', dType='Float', computeInputTypeA='Float',
                   computeInputTypeB='Float', computeType='Float', f32XdlMathOp='Float', highPrecisionAccumulate=False,
                   stridedBatched=True, groupedGemm=False, useBias=1, biasSrcWhiteList=[3], useScaleAlphaVec=True,
                   useScaleAB='', useScaleCD=False, useGradient=False, useE=False, activationType='Hipblaslt_all',
                   swizzleTensorA=False, swizzleTensorB=False)
    assert inventory.types(problem, 'x3f') == ('f32',) * 3
    for changes in (dict(f32XdlMathOp='XFloat32'), dict(sparse=1), dict(swizzleTensorA=True), dict(useE=True),
                    dict(useGradient=True), dict(highPrecisionAccumulate=True), dict(computeInputTypeA='BFloat16')):
        with pytest.raises(ValueError):
            inventory.types(dict(problem, **changes), 'x3f')


def test_padding_only_collision_is_not_a_fresh_body():
    bodies, codes, sources = texts.families([('L', 'one', [('a', 'same')]), ('x3f', 'two', [('b', 'same')])])
    assert bodies == {'a': 'same', 'b': 'same'} and codes['same'] == {'a', 'b'} and sources['same'] == {'L', 'x3f'}
    tables = [{body: dict(abi=dict(body=body, code=code)) for body, code in bodies.items()}]
    proofs = dict(keys=dict(body=['a']), proofs=dict(test=dict(body='a')))
    with pytest.raises(ValueError):
        coverage.bind_codes(proofs, tables)
    proofs['keys']['body'].append('b')
    assert coverage.bind_codes(proofs, tables)['keys'] == ['same']


def test_transport_keeps_swizzle_side_scale_and_epilogue_separate():
    row = dict(cell=dict(dtype='fp8', dtypeB='fp8'), out='bf16', layout='TN', bias=1,
               scale_ab='Scalar', scale_cd=False, swizzle='A')
    original = deepcopy(row)
    assert wire.transport(row)['cell']['dtype'] == 'fp8+AS1'
    assert wire.transport(dict(row, swizzle='B', bias=0, scale_ab='Vector'))['cell']['dtype'] == 'fp8+BV0'
    assert row == original
    with pytest.raises(ValueError):
        wire.transport(dict(row, layout='NT'))


def test_helper_symbol_substitution_requires_packet_and_membership_receipts(monkeypatch):
    frame = parse((census.OUT / 'x3fa-plan.json').read_bytes())
    raw = (census.OUT / 'x3fa-packets.tsv').read_bytes()
    build = parse((census.OUT / 'x3fa-jobs.json').read_bytes())['build']
    helper, = build['helpers']['Single']
    mutation = raw.replace(helper.encode(), ('0' + helper[1:]).encode(), 1)
    assert mutation != raw and wire.bind(frame, mutation.decode())
    monkeypatch.setattr(proof.schedule.subprocess, 'check_output', lambda *args, **kwargs: '.name: ' + helper)
    proof.check_packets(frame, raw, build, raw, raw)
    for local, pool in [(raw, mutation), (mutation, raw), (mutation, mutation)]:
        with pytest.raises(ValueError, match='CPU/pool'):
            proof.check_packets(frame, mutation, build, local, pool)
    with pytest.raises(ValueError, match='absent or repeated helper'):
        proof.check_packets(frame, mutation, dict(build, packets_sha256=sha(mutation)), mutation, mutation)
    with pytest.raises(ValueError, match='helper receipt'):
        proof.check_packets(frame, raw, dict(build, helpers={}), raw, raw)
