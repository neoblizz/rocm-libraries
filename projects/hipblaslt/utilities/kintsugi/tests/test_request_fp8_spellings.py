# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A zero-shot description that names one 8-bit float for one role bare and with its FNUZ
encoding names one type, the one with the encoding: it is not asked about as two types. Two
floats for one role are still asked about, and the selection asks where the target does not
serve the encoding. The server's matrix is the CPU fake of the request-label tests, which
serves every row of TensileLite's typed-GEMM table."""

import pytest
from kintsugi.advisor import spec
from kintsugi.advisor.zeroshot import coverage

from . import test_request_labels as labels
from .advisor_cases import needs_generator

pytestmark = needs_generator  # the server's rows are TensileLite's table

ARCH = labels.ARCH
TWO_A, TWO_D = (f"The description gives two values for {name}_type. Which type?" for name in "ad")
server = labels.server


def read(text):
    return spec.from_arguments({"mode": "library", "description": text}, zero_shot=True)


def types_of(request):
    return (request.spec.a, request.spec.b, request.spec.d, request.spec.compute)


@pytest.mark.parametrize(
    "words,char",
    [
        ("with fp8 inputs (f8_fnuz inputs)", "F8N"),
        ("with f8_fnuz inputs (fp8 inputs)", "F8N"),  # in the other order
        ("with bf8 inputs (bf8_fnuz inputs)", "B8N"),
        ("with f8 inputs, that is f8_fnuz_r inputs", "F8N"),  # other spellings of the two
        ("--a_type fp8, A: f8_fnuz", "F8N"),  # A twice
        # A's type once more without a role: the tip takes a second fp8 for A's type too.
        ("with fp8 (f8_fnuz) inputs", "F8N"),
        ("with fp8 inputs (f8_fnuz)", "F8N"),
        ("with bf8_fnuz inputs, bf8", "B8N"),
    ],
)
def test_one_8_bit_float_named_bare_and_with_its_encoding_for_the_inputs(server, words, char):
    text = f"library for {ARCH} {words}"
    request = read(text)
    assert types_of(request) == (char, None, None, None), (text, request.questions)
    assert request.questions == [], (text, request.questions)
    parsed = labels.parse(server, description=text)
    wanted = coverage.labels_for(char)
    assert wanted and parsed["ready"] and labels.served(parsed) == wanted, text


def test_one_8_bit_float_named_bare_and_with_its_encoding_for_the_output(server):
    text = f"library for {ARCH} with fp16 inputs, f8_fnuz output and fp8 output"
    request = read(text)
    assert types_of(request) == ("H", None, "F8N", None) and request.questions == []
    parsed = labels.parse(server, description=text)
    assert parsed["ready"] and labels.served(parsed) == coverage.labels_for("H", d="F8N")


def test_the_two_spellings_beside_a_label_are_held_to_the_label(server):
    spelled = "with fp8 inputs (f8_fnuz inputs)"
    fnuz = labels.parse(server, description=f"{labels.sentence(labels.FNUZ)} {spelled}")
    assert fnuz["ready"] and labels.served(fnuz) == [labels.FNUZ], fnuz.get("questions")
    # The label of the other encoding is contradicted, by the inputs and without a role.
    for words in (spelled, "fp8 (f8_fnuz)"):
        ocp = labels.parse(server, description=f"{labels.sentence(labels.OCP)} {words}")
        assert not ocp["ready"] and labels.served(ocp) == [], (words, ocp)


@pytest.mark.parametrize(
    "words,asked",
    [
        ("with fp8 inputs (bf8 inputs)", TWO_A),  # two floats
        ("with fp8 inputs (bf8_fnuz inputs)", TWO_A),
        ("with f8_fnuz inputs (bf8_fnuz inputs)", TWO_A),
        ("with fp16 inputs and bf16 inputs", TWO_A),
        ("with fp16 inputs, fp8 output and bf8_fnuz output", TWO_D),
    ],
)
def test_two_floats_for_one_role_are_still_asked_about(server, words, asked):
    text = f"library for {ARCH} {words}"
    assert asked in read(text).questions
    parsed = labels.parse(server, description=text)
    assert not parsed["ready"] and labels.served(parsed) == [] and parsed["next_tool"] is None
    assert asked in parsed["questions"]


def test_a_float_without_a_role_that_is_not_the_type_of_a_is_still_asked_about(server):
    for words in ("with fp8 inputs, bf8_fnuz", "with fp16 inputs, fp8 output, f8_fnuz"):
        parsed = labels.parse(server, description=f"library for {ARCH} {words}")
        assert not parsed["ready"] and labels.served(parsed) == [], words
        assert any("no unambiguous role" in q for q in parsed["questions"]), words


def test_the_two_spellings_for_different_roles_read_as_before(server):
    request = read(f"library for {ARCH} A: fp8, B: f8_fnuz")
    assert types_of(request) == ("F8", "F8N", None, None) and request.questions == []
    request = read(f"library for {ARCH} with fp8 inputs and f8_fnuz output")
    assert types_of(request) == ("F8", None, "F8N", None) and request.questions == []


def test_what_named_one_spelling_reads_as_before(server, monkeypatch):
    # A bare word alone takes the encoding the target computes, and the same word twice is
    # one type: both were ready, and are ready for the same rows.
    bare, twice = f"library for {ARCH} with fp8 inputs", f"library for {ARCH} with fp8 inputs (fp8)"
    for text in (bare, twice):
        parsed = labels.parse(server, description=text)
        assert parsed["ready"] and labels.served(parsed) == coverage.labels_for("F8"), text
    encoded = labels.parse(server, description=f"library for {ARCH} with f8_fnuz inputs")
    assert encoded["ready"] and labels.served(encoded) == coverage.labels_for("F8N")
    monkeypatch.setattr(coverage, "fp8_encodings", lambda arch: frozenset({"FNUZ"}))
    for text in (bare, twice):
        parsed = labels.parse(server, description=text)
        assert parsed["ready"] and labels.served(parsed) == coverage.labels_for("F8N"), text
    # A request that is not zero-shot asks about no conflict and keeps the first type.
    plain = spec.parse_text(f"library for {ARCH} with fp8 inputs (f8_fnuz inputs)")
    assert plain.spec.a == "F8" and not any("two values" in q for q in plain.questions)


def test_the_selection_asks_where_the_target_does_not_serve_the_encoding(server):
    reason = "FNUZ, not OCP"
    rows = coverage._MATRIX[ARCH]
    for at, row in enumerate(rows):
        if row["type"] in coverage.labels_for("F8N"):
            layouts = {
                layout: dict(verdict, status="excluded", reason=reason)
                for layout, verdict in row["layouts"].items()
            }
            rows[at] = dict(row, status="excluded", served=False, reason=reason, layouts=layouts)
    parsed = labels.parse(
        server, description=f"library for {ARCH} with fp8 inputs (f8_fnuz inputs)"
    )
    assert not parsed["ready"] and labels.served(parsed) == [] and parsed["next_tool"] is None
    assert any(reason in q for q in parsed["questions"]), parsed["questions"]
    # The bare word alone is still the encoding the target computes.
    bare = labels.parse(server, description=f"library for {ARCH} with fp8 inputs")
    assert bare["ready"] and labels.served(bare) == coverage.labels_for("F8")
