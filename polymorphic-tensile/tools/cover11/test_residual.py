"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cover11/test_residual.py."""

from cover11 import census, residual


def test_joint_enum_is_not_evidence_of_conversion():
    row = dict(reason=census.TYPES, family='GridBased', dtype='f8n/b8n/bf16')
    problem = dict(DataType=13, DataTypeA=11, DataTypeB=12, MacDataTypeA=11, MacDataTypeB=12)
    assert residual.category(row, problem) == 'explicit_mixed_mac_equals_storage'
    assert residual.category(row, dict(problem, MacDataTypeB=4)) == 'other_typed_grid'
    assert residual.category(row, dict(problem, DataTypeB=11)) == 'other_typed_grid'
    assert residual.category(row, dict(problem, OutputAmaxD=True)) == 'amax'


def test_auxiliary_input_is_not_a_pure_bias_output():
    row = dict(reason=census.AUX)
    problem = dict(Gradient=True, UseBias=1, BiasSrc='B', UseE=False)
    assert residual.category(row, problem) == 'bias_gradient_B'
    assert residual.category(row, dict(problem, UseE=True)) == 'other_gradient_or_E'
