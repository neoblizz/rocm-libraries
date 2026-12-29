# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Records written with earlier names are read under today's (``names``)."""

import copy
import json

import pytest
from kintsugi.advisor.zeroshot import names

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
    ("part.deep", "status", {"old": "new"}),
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
        "part": {"status": "new", "deep": {"status": "other"}},
    }
    assert OLD == before  # a copy: the document that was read is not changed
    assert found["libraries"] is not OLD["libraries"]


def test_a_moved_key_keeps_its_position():
    found = names.translate({"first": 1, "old": 2, "last": 3}, [("", "old", "new")])
    assert list(found) == ["first", "new", "last"]
    assert json.dumps(found) == '{"first": 1, "new": 2, "last": 3}'


def test_a_record_with_todays_names_comes_back_equal():
    once = names.translate(OLD, RULES)
    assert names.translate(once, RULES) == once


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
    found = names.translate(document, RULES)
    assert found == {
        ("part" if key == "section" else key): value for key, value in document.items()
    }


def test_only_a_string_value_is_replaced():
    rules = [("", "status", {"1": "one", "True": "yes"})]
    assert names.translate({"status": 1}, rules) == {"status": 1}
    assert names.translate({"status": True}, rules) == {"status": True}
    assert names.translate({"status": "1"}, rules) == {"status": "one"}


def test_current_applies_the_rules_of_its_kind_subject_by_subject(monkeypatch):
    first = {"job": (("", "a", "b"),), "library": (("", "a", "never"),)}
    second = {"job": (("", "b", "c"),)}
    monkeypatch.setattr(names, "SUBJECTS", (first, second))
    assert names.rules("job") == [("", "a", "b"), ("", "b", "c")]
    assert names.current("job", {"a": 1}) == {"c": 1}
    assert names.current("library", {"a": 1}) == {"never": 1}
    assert names.current("freeze", {"a": 1}) == {"a": 1}


def test_an_unknown_kind_is_refused():
    with pytest.raises(ValueError, match="unknown kind of record 'jobs'; known: job, library"):
        names.current("jobs", {})


def test_every_rule_is_of_a_known_kind_and_well_formed():
    for subject in names.SUBJECTS:
        assert set(subject) <= set(names.KINDS)
        for rules in subject.values():
            for where, key, new in rules:
                paths = (where,) if isinstance(where, str) else where
                assert all(isinstance(path, str) for path in paths) and isinstance(key, str)
                assert isinstance(new, str) or (
                    isinstance(new, dict)
                    and new
                    and all(isinstance(k, str) and isinstance(v, str) for k, v in new.items())
                )
                # A value that is both old and new would make a second reading change the record.
                assert isinstance(new, str) or not set(new) & set(new.values())
