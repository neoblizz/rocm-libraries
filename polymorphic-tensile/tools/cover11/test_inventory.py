"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_inventory.py."""

import pytest

from cover11 import census, inventory, releases


def test_x1_footprint_including_scale_cd():
    groups = releases.groups()
    assert len(groups) == 20
    assert {key: len(group) for key, group in groups.items() if len(group) != 4} == {'TypeFBR': 3}
    for cd, expected in [(False, (47, 50892, 13689790, 1153)), (True, (32, 34952, 9316625, 784))]:
        selected = {entry['path']: entry for group in groups.values() for entry in group.values()
                    if (entry['dtype'].split('/')[-1] in releases.FP8) == cd}
        assert census.totals(selected) == dict(zip(('files', 'solutions', 'exact_keys', 'file_cells'), expected))


def test_second_abi_refusal_behind_dtype_gate():
    problem = dict(DataType=13, DataTypeA=13, DataTypeB=13, ComputeDataType=0, DestDataType=4,
                   TransposeA=True, TransposeB=False, UseBias=1, BiasSrc='D', UseScaleAlphaVec=1,
                   Activation=True, ActivationType='hipblaslt_all', UseScaleAB='Scalar', StridedBatched=True)
    assert releases.classify(problem) == ('TypeFBH', 'TN')
    for extra in [dict(UseE=True), dict(Gradient=True), dict(UseScaleAB='Vector'), dict(OutputAmaxD=True),
                  dict(DataTypeA=11), dict(UseBias=0), dict(BiasSrc='A')]:
        assert releases.classify(problem | extra) is None


def test_x2_separate_dense_abis():
    totals = {'x2v': (5, 5371, 1450691), 'x2i': (4, 4369, 1164578), 'x2g': (1, 4678, 143664)}
    population = {item['path'] for group in releases.groups().values() for item in group.values()}
    for extension, expected in totals.items():
        groups = releases.groups(extension)
        assert all(releases.extension(name) == extension for name in groups)
        files = {item['path']: item for group in groups.values() for item in group.values()}
        counts = census.totals(files)
        assert (counts['files'], counts['solutions'], counts['exact_keys']) == expected
        assert not population.intersection(files)
        population.update(files)


def test_integer_compute_input_and_epilogue_are_descriptor_fields():
    integer = dict(aType='Int8', bType='Int8', cType='Int32', dType='Int32', computeType='Int32',
                   computeInputTypeA='Int8', computeInputTypeB='Int8', activationComputeDataType='Int32',
                   activationType='Hipblaslt_all', useScaleAlphaVec=1, useScaleAB='', useScaleCD=False,
                   useBias=0, useE=False, useGradient=False)
    assert inventory.types(integer, 'x2i') == ('i8', 'i8', 'i32')
    for change in (dict(useBias=1), dict(useScaleAB='Scalar'), dict(computeType='Float'), dict(useGradient=True),
                   dict(activationComputeDataType='Float'), dict(bType='Half'), dict(computeInputTypeB='Float')):
        with pytest.raises(ValueError, match='integer ABI'):
            inventory.types(integer | change, 'x2i')
