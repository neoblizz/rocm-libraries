# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Helpers that other modules call have public names; each former name is an alias of one."""

import pytest

from .. import structure
from ..space import evidence

ALIASES = [
    (evidence, "_finite", "finite"),
    (evidence, "_query_section", "query_section"),
    (structure, "_Incumbent", "Incumbent"),
    (structure, "_Library", "Library"),
    (structure, "_Uncertified", "Uncertified"),
    (structure, "_constructed", "constructed"),
    (structure, "_explain", "explain_refusal"),
    (structure, "_neighbors", "neighbors"),
    (structure, "_pair", "is_pair"),
    (structure, "_raised", "raised"),
    (structure, "_registry", "registered_values"),
    (structure, "_same", "same"),
    (structure, "_state_changes", "state_changes"),
]


@pytest.mark.parametrize(
    "module, former, public",
    ALIASES,
    ids=[f"{module.__name__}.{new}" for module, _, new in ALIASES],
)
def test_a_former_name_is_the_public_one(module, former, public):
    assert getattr(module, former) is getattr(module, public)


def test_the_evidence_helpers_are_exported():
    assert {"finite", "query_section"} <= set(evidence.__all__)
