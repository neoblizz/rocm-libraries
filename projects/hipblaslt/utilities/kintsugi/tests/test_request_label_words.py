# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The words a label has for the 8-bit floats, ``b8``, ``f8n`` and ``b8n``, in the description
of a zero-shot library request that names no label: each is the type it names or a question,
never another type, and a request of another mode does not read them. The server's matrix is
the CPU fake of the request-label tests, which serves every row of TensileLite's typed-GEMM
table."""

import pytest
from kintsugi.advisor import spec
from kintsugi.advisor.zeroshot import coverage

from . import test_request_labels as labels
from .advisor_cases import needs_generator

pytestmark = needs_generator  # the server's rows are TensileLite's table

ARCH = labels.ARCH
WORDS = [("b8", "B8"), ("f8n", "F8N"), ("b8n", "B8N")]
TWO_A, TWO_D = (f"The description gives two values for {name}_type. Which type?" for name in "ad")
server = labels.server
parse, served = labels.parse, labels.served


def read(**arguments):
    return spec.from_arguments({"mode": "library", **arguments}, zero_shot=True)


@pytest.mark.parametrize("word,char", WORDS)
def test_an_8_bit_word_of_a_label_is_a_word_of_a_zero_shot_library_request(server, word, char):
    text = f"library for {ARCH} with {word} inputs and bf16 output"
    prose = read(description=text)
    assert (prose.spec.a, prose.spec.d) == (char, "B") and prose.questions == []
    wanted = coverage.labels_for(char, d="B")
    parsed = parse(server, description=text)
    assert wanted and parsed["ready"] and served(parsed) == wanted, parsed.get("questions")
    # As an output and after an option it is that type: the rows that hold it, and no other.
    both = parse(server, description=f"library for {ARCH} with {word} inputs and {word} output")
    assert both["ready"] and served(both) == coverage.labels_for(char, d=char) != []
    option = parse(server, description=f"library for {ARCH} --a_type {word} --d_type bf16")
    assert option["ready"] and served(option) == wanted, option.get("questions")
    # A request that is not zero-shot reads its sentence with the words it had.
    plain = spec.parse_text(f"library for {ARCH} with {word} inputs")
    assert plain.spec.a is None and any("Which input data type" in q for q in plain.questions)


@pytest.mark.parametrize("word,char", WORDS)
def test_an_8_bit_word_of_a_label_is_never_dropped_for_another_type(server, word, char):
    # The words of a label with a word for its arrow: asked about. It was ready for fp32.
    worded = parse(server, description=f"library for {ARCH} {word} to f32/f32")
    assert not worded["ready"] and served(worded) == [] and worded["next_tool"] is None
    assert any("no unambiguous role" in q for q in worded["questions"])
    # Beside another input type, without a role of its own: asked about. It was ready for fp32.
    stray = parse(server, description=f"library for {ARCH} with fp32 inputs, {word}")
    assert not stray["ready"] and served(stray) == [] and stray["next_tool"] is None
    assert any("no unambiguous role" in q for q in stray["questions"])
    # Against a type field: the conflict of a description with a field. It was ready for fp16.
    field = parse(server, description=f"library for {ARCH} with {word} inputs", a_type="fp16")
    assert not field["ready"] and served(field) == []
    assert any("a_type conflicts with the description" in q for q in field["questions"])
    # f8n and b8n hold their encoding: with _fnuz they are no types, and are asked for.
    for unread in ("f8n_fnuz", "b8n_fnuz"):
        request = read(description=f"library for {ARCH} with {unread} inputs")
        assert request.spec.a is None, unread
        assert any("Which input data type" in q for q in request.questions), unread


@pytest.mark.parametrize("word,char", WORDS)
def test_an_8_bit_word_of_a_label_beside_another_float_for_its_role_is_asked_about(
    server, word, char
):
    other = "b8n" if word == "f8n" else "f8n"  # another float, or the other encoding's float
    for clause, asked in (
        (f"with both inputs {word}, --a_type {other}, bf16 output", TWO_A),
        (f"with both inputs fp16, --a_type {word}", TWO_A),
        (f"with {word} inputs ({other} inputs)", TWO_A),
        (f"with fp16 inputs, fp16 output and {word} output", TWO_D),
    ):
        parsed = parse(server, description=f"library for {ARCH} {clause}")
        assert not parsed["ready"] and served(parsed) == [], clause
        assert parsed["next_tool"] is None and asked in parsed["questions"], (clause, parsed)


@pytest.mark.parametrize(
    "words,char",
    [
        ("with bf8 inputs (b8 inputs)", "B8"),  # b8 is bf8: one type named twice
        ("with fp8 inputs (f8n inputs)", "F8N"),  # the bare word and the word with its encoding
        ("with f8n inputs (f8 inputs)", "F8N"),
        ("with bf8 inputs (b8n inputs)", "B8N"),
        ("with b8 inputs (b8n inputs)", "B8N"),
        ("with b8 inputs (bf8_fnuz inputs)", "B8N"),
        ("with fp8 (f8n) inputs", "F8N"),  # neither has a role: the first is A's type
        ("with b8n inputs, b8", "B8N"),
        ("with both inputs fp8, --a_type f8n", "F8N"),  # the inputs and A
        ("with both inputs b8n, --a_type b8", "B8N"),
    ],
)
def test_an_8_bit_word_of_a_label_beside_the_bare_word_of_its_float_is_one_type(
    server, monkeypatch, words, char
):
    text = f"library for {ARCH} {words}"
    request = read(description=text)
    assert request.spec.a == char and request.questions == [], (text, request.questions)
    parsed = parse(server, description=text)
    wanted = coverage.labels_for(char)
    assert wanted and parsed["ready"] and served(parsed) == wanted, (text, parsed)
    # On a target that computes FNUZ the bare word was that type already: the same rows.
    monkeypatch.setattr(coverage, "fp8_encodings", lambda arch: frozenset({"FNUZ"}))
    fnuz = parse(server, description=text)
    assert fnuz["ready"] and served(fnuz) == coverage.labels_for(char.rstrip("N") + "N"), text


@pytest.mark.parametrize("word,char", WORDS)
def test_only_a_library_request_reads_an_8_bit_word_of_a_label_without_a_label(server, word, char):
    sized = f"{word} inputs on {ARCH}, 64x64x64"
    for arguments in (
        {"mode": "analytical", "description": sized},
        {"mode": "gpu", "description": sized},
        {"description": f"{sized}, cpu only"},  # no mode given: the CPU mode
        {"description": f"analytical model, {sized}"},
        {"description": f"{word} inputs on {ARCH}"},  # no mode at all
        {"mode": "analytical", "description": f"library for {ARCH} with {word} inputs"},
    ):
        request = spec.from_arguments(arguments, zero_shot=True)
        assert request.spec.a is None, arguments
        assert any("Which input data type" in q for q in request.questions), arguments
        # The server that reads no existing logic asks, and names no tool it would refuse.
        parsed = server.handlers.call("kintsugi_parse_request", dict(arguments))
        assert not parsed["ready"] and parsed["next_tool"] is None, arguments
        assert any("Which input data type" in q for q in parsed["questions"]), arguments
    # A library request by its field alone, or by mode= in the text, reads the word.
    for arguments in (
        {"mode": "library", "description": f"{word} inputs on {ARCH}"},
        {"description": f"mode=library {word} inputs on {ARCH}"},
    ):
        request = spec.from_arguments(arguments, zero_shot=True)
        assert request.spec.a == char and request.questions == [], arguments
        parsed = server.handlers.call("kintsugi_parse_request", dict(arguments))
        assert parsed["ready"] and served(parsed) == coverage.labels_for(char), arguments
    # A server that reads the logic tree reads its library requests with the words it had.
    normal = spec.from_arguments({"mode": "library", "description": f"{word} inputs on {ARCH}"})
    assert normal.spec.a is None
