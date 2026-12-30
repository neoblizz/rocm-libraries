# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A zero-shot description that gives the inputs one type and A another gets a question: the
type of the inputs is not dropped. The server's matrix is the CPU fake of the request-label
tests, which serves every row of TensileLite's typed-GEMM table."""

import pytest
from kintsugi.advisor import spec
from kintsugi.advisor.zeroshot import coverage

from . import test_request_labels as labels
from .advisor_cases import needs_generator

pytestmark = needs_generator  # the server's rows are TensileLite's table

ARCH = labels.ARCH
ASKED = "The description gives two values for a_type. Which type?"
server = labels.server


def read(text):
    return spec.from_arguments({"mode": "library", "description": text}, zero_shot=True)


@pytest.mark.parametrize(
    "words",
    [
        "with both inputs fp8, --a_type bf8",
        "with both inputs fp8, --a_type bf8, bf16 output",
        "--a_type bf8, both inputs fp8",  # A first
        "with fp8 inputs, A: bf8",
        "with fp16 inputs and matrix a is bf16",
        "with int8 operands, input a is fp16",
        "with both inputs f8_fnuz, --a_type bf8",  # another float than the one with the encoding
    ],
)
def test_an_inputs_type_beside_another_type_for_a_is_asked_about(server, words):
    text = f"library for {ARCH} {words}"
    request = read(text)
    assert request.questions == [ASKED], (text, request.questions)
    parsed = labels.parse(server, description=text)
    assert not parsed["ready"] and labels.served(parsed) == [] and parsed["next_tool"] is None
    assert ASKED in parsed["questions"]


@pytest.mark.parametrize(
    "words,char",
    [
        ("with both inputs fp8, --a_type fp8", "F8"),  # the same type twice
        ("with both inputs fp8, --a_type f8_fnuz", "F8N"),  # the option gives the encoding
        ("with both inputs f8_fnuz, --a_type fp8", "F8"),  # the inputs give it
        ("with bf8_fnuz inputs, A: bf8", "B8"),
        ("with both inputs f8_fnuz, matrix A is fp8, --a_type fp8", "F8"),  # A twice
    ],
)
def test_one_8_bit_float_with_and_without_its_encoding_reads_as_before(server, words, char):
    # Whether the two are one type depends on the encoding the target computes, which the
    # reader does not have: no question, and the word for A is taken, as before.
    text = f"library for {ARCH} {words}"
    request = read(text)
    assert request.spec.a == char and request.questions == [], (text, request.questions)
    parsed = labels.parse(server, description=text)
    wanted = coverage.labels_for(char)
    assert wanted and parsed["ready"] and labels.served(parsed) == wanted, text


def test_what_gave_the_inputs_one_type_reads_as_before(server):
    # The inputs alone, and the inputs beside another type for B: A is the inputs' type.
    alone = read(f"library for {ARCH} with both inputs fp8")
    assert (alone.spec.a, alone.spec.b) == ("F8", None) and alone.questions == []
    pair = f"library for {ARCH} with both inputs fp8, --b_type bf8"
    request = read(pair)
    assert (request.spec.a, request.spec.b) == ("F8", "B8") and request.questions == []
    parsed = labels.parse(server, description=pair)
    assert parsed["ready"] and labels.served(parsed) == coverage.labels_for("F8", "B8")
    # An assignment is still the question of the selectors, and a field that of the fields.
    assigned = read(f"library for {ARCH} with both inputs fp8, a_type=bf8")
    assert assigned.questions == [
        "The description gives a_type more than once (B8, F8). Which value?"
    ]
    field = spec.from_arguments(
        {"mode": "library", "description": f"library for {ARCH} with fp8 inputs", "a_type": "bf8"},
        zero_shot=True,
    )
    assert any("a_type conflicts with the description" in q for q in field.questions)
    # Beside a label the label's reader asks, once: about the option, and about the inputs.
    beside = read(f"library for {ARCH} f8->bf16/f32 with both inputs fp8, --a_type bf8")
    assert beside.questions == [ASKED]
    beside = read(f"library for {ARCH} f8xb8->f16/f32 with both inputs bf8, --a_type fp8")
    assert beside.questions == [ASKED]
    # Two types for the inputs are asked about once, also beside a type for A.
    twice = read(f"library for {ARCH} with fp8 inputs and bf8 inputs, --a_type bf8")
    assert twice.questions.count(ASKED) == 1
    # A request that is not zero-shot asks about no conflict, as before.
    plain = spec.parse_text(f"library for {ARCH} with both inputs fp8, --a_type bf8")
    assert plain.spec.a == "B8" and not any("two values" in q for q in plain.questions)
