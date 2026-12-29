# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Records written with earlier names are read under today's (``names``)."""

import copy
import json
import re

import pytest
from kintsugi.advisor.zeroshot import freeze, names

OLD = {
    "status": "old",
    "libraries": [
        {"type": "a", "flag": True, "inner": {"was": 1}},
        {"type": "b", "flag": False, "now": "kept", "was": "left"},
    ],
    "mx_libraries": [{"type": "c", "flag": None}],
    "per_type": {"a": {"was": 2}, "b": "not a mapping"},
    "section": {"status": "old", "deep": {"status": "other"}},
}
RULES = (
    ("", "status", {"old": "new"}),
    (names.ROWS, "flag", "check"),
    ("libraries[]", "was", "now"),
    ("libraries[].inner", "was", "now"),
    ("per_type{}", "was", "now"),
    ("", "section", "part"),
    ("part", "status", {"old": "new"}),  # after the section took its new name
    ("part.deep", "status", {"other": "deeper"}),
    ("section", "status", {"old": "never: the section has another name by now"}),
)


def test_a_rule_moves_a_key_or_replaces_a_value_where_its_path_leads():
    before = copy.deepcopy(OLD)
    found = names.translate(OLD, RULES)
    assert found == {
        "status": "new",
        "libraries": [
            {"type": "a", "check": True, "inner": {"now": 1}},
            # the new key is already there: the old one stays beside it, untouched
            {"type": "b", "check": False, "now": "kept", "was": "left"},
        ],
        "mx_libraries": [{"type": "c", "check": None}],
        "per_type": {"a": {"now": 2}, "b": "not a mapping"},
        "part": {"status": "new", "deep": {"status": "deeper"}},
    }
    assert found["libraries"][0]["check"] is True and found["mx_libraries"][0]["check"] is None
    assert OLD == before  # a copy: the document that was read is not changed


def test_the_copy_shares_nothing_with_the_document():
    document = {"untouched": {"list": [{"deep": [1]}]}, "old": {"inner": []}}
    for rules in ([], [("", "old", "new")]):
        found = names.translate(document, rules)
        assert found["untouched"] == document["untouched"]
        assert found["untouched"] is not document["untouched"]
        assert found["untouched"]["list"] is not document["untouched"]["list"]
        assert found["untouched"]["list"][0]["deep"] is not document["untouched"]["list"][0]["deep"]
        moved = found["new" if rules else "old"]
        assert moved == {"inner": []} and moved["inner"] is not document["old"]["inner"]


def test_a_moved_key_keeps_its_position():
    found = names.translate({"first": 1, "old": 2, "last": 3}, [("", "old", "new")])
    assert list(found) == ["first", "new", "last"]
    assert json.dumps(found) == '{"first": 1, "new": 2, "last": 3}'


@pytest.mark.parametrize("held", [None, 0, "", [], {}, "kept"])
def test_a_key_does_not_move_onto_one_that_is_there_whatever_it_holds(held):
    document = {"old": 1, "new": held}
    assert names.translate(document, [("", "old", "new")]) == {"old": 1, "new": held}


def test_a_record_with_todays_names_comes_back_equal():
    once = names.translate(OLD, RULES)
    kept = copy.deepcopy(once)
    assert names.translate(once, RULES) == kept and once == kept
    # A record that holds an earlier and today's name of one thing is as stable.
    both = {"libraries": [{"was": 1, "now": 2, "flag": 3, "check": 4}], "status": "new"}
    kept = copy.deepcopy(both)
    assert names.translate(both, RULES) == kept and both == kept


@pytest.mark.parametrize(
    "rules, words",
    [
        ([("", "a", "b"), ("", "b", "c")], "the rules at '' both give and take away b"),
        ([("", "b", "c"), ("", "a", "b")], "the rules at '' both give and take away b"),
        ([("x[]", "a", "b"), (("y", "x[]"), "b", "c")], "the rules at 'x[]' both give"),
        ([("", "k", {"a": "b"}), ("", "k", {"b": "c"})], "the rules at '', values of 'k' both"),
        ([("", "k", {"a": "b", "b": "c"})], "the rules at '', values of 'k' both give"),
        ([("", "a", "a")], "the rules at '' both give and take away a"),
    ],
)
def test_rules_that_a_second_reading_would_apply_again_are_refused(rules, words):
    """With ``a`` to ``b`` and ``b`` to ``c``, a record holding ``a`` and ``b`` reads as ``a``
    and ``c``, and that reads as ``b`` and ``c``: no reading is the record's."""
    for document in ({"a": 1, "b": 2}, {}, None):
        with pytest.raises(ValueError, match=re.escape(words)):
            names.translate(document, rules)
    with pytest.raises(ValueError, match=re.escape(words)):
        names.check(rules)


def test_names_at_other_places_or_of_other_keys_are_not_a_chain():
    rules = [
        ("", "a", "b"),
        ("b", "b", "c"),  # inside the section: another place
        ("", "k", {"b": "x"}),  # a value, not a key
        ("", "m", {"x": "b"}),  # of another key
    ]
    names.check(rules)
    assert names.translate({"a": {"b": 1}, "k": "b", "m": "x"}, rules) == {
        "b": {"c": 1},
        "k": "x",
        "m": "b",
    }


@pytest.mark.parametrize("document", [None, [], [{"status": "old"}], "old", 3, True])
def test_what_is_not_a_mapping_is_returned_as_it_is(document):
    assert names.translate(document, RULES) is document


@pytest.mark.parametrize(
    "document",
    [
        {"libraries": None, "per_type": [], "section": "text"},
        {"libraries": {"flag": 1}, "mx_libraries": [None, 3, ["flag"]], "per_type": {"a": None}},
        {"libraries": [{"inner": []}], "status": ["old"], "section": {"status": {"old": 1}}},
    ],
)
def test_a_record_of_another_shape_is_left_alone_where_it_differs(document):
    expected = {
        ("part" if key == "section" else key): value
        for key, value in copy.deepcopy(document).items()
    }
    assert names.translate(document, RULES) == expected


def test_only_a_string_value_is_replaced():
    rules = [("", "status", {"1": "one", "True": "yes"})]
    for value in (1, True, 1.0, None, ["1"], {"1": 1}):
        found = names.translate({"status": value}, rules)["status"]
        assert found == value and type(found) is type(value)
    assert names.translate({"status": "1"}, rules) == {"status": "one"}


DEPTH = 100_000  # far deeper than the interpreter's stack


def _nested(depth):
    """``({"extra": [[... [0] ...]]}, the innermost list)``, built without recursion."""
    innermost = inner = [0]
    for _ in range(depth):
        inner = [inner]
    return {"extra": inner}, innermost


def test_a_record_nested_deeper_than_the_stack_is_copied():
    document, innermost = _nested(DEPTH)
    found = names.translate(document, [("", "extra", "more")])
    layer, depth = found["more"], 0
    while isinstance(layer[0], list):
        layer, depth = layer[0], depth + 1
    assert depth == DEPTH and layer == [0] and layer is not innermost
    layer[0] = 1
    assert innermost == [0]


def test_a_freeze_document_nested_deeper_than_the_stack_is_a_mismatch_not_a_crash(tmp_path):
    """What the JSON decoder takes, the reader takes: before it read through ``names``, such
    a freeze was refused for its schema, and it still is."""
    raw = ('{"schema": "bad", "extra": ' + "[" * 600 + "0" + "]" * 600 + "}").encode()
    assert isinstance(json.loads(raw), dict)
    (tmp_path / freeze.RECORD).write_bytes(raw)
    (tmp_path / freeze.MARK).write_text(freeze._sha(tmp_path / freeze.RECORD) + "\n")
    check = freeze.verify(tmp_path)
    assert check["status"] == "mismatch" and check["detail"] == "unknown freeze schema 'bad'"


def test_a_container_met_twice_is_copied_once():
    shared = {"values": [1, 2]}
    document = {"first": shared, "second": shared, "list": [shared]}
    document["list"].append(document["list"])  # and one that holds itself
    found = names.translate(document, [("", "first", "one")])
    assert found["one"] == {"values": [1, 2]} and found["one"] is not shared
    assert found["one"] is found["second"] is found["list"][0]
    assert found["list"][1] is found["list"] and found["list"] is not document["list"]


def test_what_json_does_not_have_is_copied_too():
    document = {"pair": (1, [2]), "set": {3}}
    found = names.translate(document, [])
    assert found == document and found["pair"][1] is not document["pair"][1]
    assert found["set"] is not document["set"]


def test_current_applies_the_rules_of_its_kind_subject_by_subject(monkeypatch):
    first = {"job": (("", "section", "part"),), "library": (("", "a", "other"),)}
    second = {"job": (("part", "a", "b"),)}  # by the name the first subject gave the section
    monkeypatch.setattr(names, "SUBJECTS", (first, second))
    assert names.rules("job") == [("", "section", "part"), ("part", "a", "b")]
    assert names.current("job", {"section": {"a": 1}}) == {"part": {"b": 1}}
    assert names.current("library", {"a": 1}) == {"other": 1}
    assert names.current("freeze", {"a": 1}) == {"a": 1}
    monkeypatch.setattr(names, "SUBJECTS", (second, first))
    assert names.current("job", {"section": {"a": 1}}) == {"part": {"a": 1}}


def test_an_unknown_kind_is_refused():
    with pytest.raises(ValueError, match="unknown kind of record 'jobs'; known: job, library"):
        names.current("jobs", {})


def test_every_rule_is_of_a_known_kind_and_well_formed():
    for subject in names.SUBJECTS:
        assert set(subject) <= set(names.KINDS)
    for kind in names.KINDS:
        rules = names.rules(kind)
        names.check(rules)  # no chain, across the subjects too
        for where, key, new in rules:
            paths = (where,) if isinstance(where, str) else where
            assert paths and all(isinstance(path, str) for path in paths)
            assert isinstance(key, str) and key
            assert (isinstance(new, str) and new) or (
                isinstance(new, dict)
                and new
                and all(isinstance(k, str) and isinstance(v, str) for k, v in new.items())
            )
