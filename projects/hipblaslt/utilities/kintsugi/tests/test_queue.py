# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

from dataclasses import replace

from tensilelite.Kintsugi import parameters

from ..queue import rank
from .cases import DIRECTIONAL, NON_DIRECTIONAL, edit


def test_runtime_range_comes_from_the_parameter_table(monkeypatch):
    parameter = replace(DIRECTIONAL, name="Stride", minimum=3, maximum=7, neutral=4, alternative=5)
    monkeypatch.setattr(parameters, "tunable_parameters", lambda: {parameter.name: parameter})
    removal = edit(1, parameter=parameter)
    addition = edit(2, parameter=parameter, before=4, after=7)
    rejected = edit(3, parameter=parameter, after=2)
    rows, queue = rank([addition, rejected, removal], [])
    assert queue == [removal["id"]]
    assert rows[0]["excluded"] and rows[1]["excluded"]
    assert rows[2]["excluded"] is None
    assert rank([addition, rejected, removal], [], True)[1] == [removal["id"], addition["id"]]


def test_priority_is_independent_of_input_order():
    tied = [edit(1), edit(2)]
    large_setting = edit(3, before=4, rows=1)
    small_problem = edit(4, rows=1)
    change = edit(5, parameter=NON_DIRECTIONAL)
    rows = [*tied, large_setting, small_problem, change]
    expected = [
        small_problem["id"],
        *sorted(row["id"] for row in tied),
        large_setting["id"],
        change["id"],
    ]
    assert rank(rows, [])[1] == rank(reversed(rows), [])[1] == expected
