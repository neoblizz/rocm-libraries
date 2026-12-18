"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_inventory.py."""

from cover11 import census, releases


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
