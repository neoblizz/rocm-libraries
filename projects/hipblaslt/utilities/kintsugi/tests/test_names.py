# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Records written with earlier names are read under today's (``names``)."""

import copy
import json
import re
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import coverage, driver, freeze, names, provenance

from . import zeroshot_fakes as fakes

ARCH = "gfx1201"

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


# --- records of schema 3 and before: the verdict, the outcomes and the checks ----------------
# What a whole record becomes is compared under the rules of this subject alone (``_mine``):
# the other subjects rename other keys of the same records. What today's code makes of an
# earlier record is asked of ``names.current``, with every rule.


def _mine(kind, document):
    return names.translate(document, names.VERDICTS[kind])


def _earlier_job(passes):
    """A job record as ``kintsugi.zero-shot-job/3`` wrote it, of one library and one MX library
    whose certificates passed or did not: the keys and values that have another name today,
    and what the verdict reads beside them."""
    search = driver.search_constants()
    row = {
        "type": "a",
        "layout": "NN",
        "mx": None,
        "outcome": "accepted",
        "kernels": 13,
        "certificate_passes": passes,
        "logic_file": "library.yaml",
        "validation": "accepted",
        "library_free": True,
        "search": search,
    }
    names_ = ("a NN", "a NN scaled")
    reasons = [] if passes else [f"certificate {name}: not passed" for name in names_]
    return {
        "schema": "kintsugi.zero-shot-job/3",
        "source": "zero-shot",
        "arch": ARCH,
        "out_dir": "/job",
        "scope": {"all_types": True, "types": ["a"]},
        "outcome": "accepted",
        "libraries": [row],
        "mx_libraries": [dict(row, mx="a NN scaled", logic_file="scaled.yaml")],
        "per_type": {
            "a": {
                "kernels": 13,
                "libraries": 1,
                "accepted": 1,
                "certified": int(passes),
                "layouts": {"NN": 13},
                "mx_libraries": 1,
                "mx_accepted": 1,
            }
        },
        "coverage": {"passes": True, "reasons": []},
        "library_free": {
            "all_library_free": True,
            "session": {"status": "guarded", "violations": 0},
        },
        "always_on": {"unmet": []},
        "provenance": fakes.complete_provenance(),
        "verdict": {"status": "complete" if passes else "incomplete", "reasons": reasons},
    }


@pytest.mark.parametrize("passes", [True, False])
def test_an_earlier_job_record_reads_with_todays_names(passes):
    earlier = _earlier_job(passes)
    kept = copy.deepcopy(earlier)
    job = _mine("job", earlier)
    assert earlier == kept
    assert job["outcome"] == "built"
    assert job["verdict"]["status"] == ("checks_passed" if passes else "checks_failed")
    assert job["verdict"]["reasons"] == earlier["verdict"]["reasons"]  # text is never rewritten
    for row in (job["libraries"][0], job["mx_libraries"][0]):
        assert (row["outcome"], row["selection_check_passed"], row["loader_check"]) == (
            "built",
            passes,
            "accepted",
        )
        assert "certificate_passes" not in row and "validation" not in row
    assert job["per_type"]["a"] == {
        "kernels": 13,
        "libraries": 1,
        "built": 1,
        "selection_checks_passed": int(passes),
        "layouts": {"NN": 13},
        "mx_libraries": 1,
        "mx_built": 1,
    }
    # Everything without another name is as it was read, and a second reading changes nothing.
    renamed = ("outcome", "libraries", "mx_libraries", "per_type", "verdict")
    assert {k: v for k, v in job.items() if k not in renamed} == {
        k: v for k, v in earlier.items() if k not in renamed
    }
    assert _mine("job", job) == job
    # With every rule, the names of this subject are the same.
    full = names.current("job", earlier)
    assert (full["outcome"], full["verdict"]) == (job["outcome"], job["verdict"])
    assert [row["outcome"] for row in full["libraries"] + full["mx_libraries"]] == ["built"] * 2
    assert [row["selection_check_passed"] for row in full["libraries"]] == [passes]
    assert [row["loader_check"] for row in full["mx_libraries"]] == ["accepted"]
    assert full["per_type"]["a"]["built"] == 1 and full["per_type"]["a"]["mx_built"] == 1


EARLIER_OUTCOMES = {
    "accepted": "built",
    "unchecked": "written_not_loaded",
    "failed": "failed",
    "withdrawn: library-free audit missing or failed": (
        "withdrawn: file-read audit missing or failed"
    ),
    "not built": "not built",  # the coverage check's word for a library the job has no row of
}


@pytest.mark.parametrize("earlier, today", EARLIER_OUTCOMES.items())
def test_every_earlier_outcome_of_a_library_reads_as_todays_wherever_a_job_holds_it(earlier, today):
    """In its row, and where the coverage check repeats it for a library it misses."""
    missed = {"type": "a", "layout": "NN", "outcome": earlier, "problem": "its header differs"}
    job = _earlier_job(True)
    job["libraries"][0]["outcome"] = job["mx_libraries"][0]["outcome"] = earlier
    job["coverage"] = {
        "passes": False,
        "reasons": [f"uncovered: a NN: {earlier}"],
        "uncovered": [dict(missed)],
        "forms": {"uncovered": [dict(missed, type="a+UseScaleAB=Scalar")]},
        "mx": {"uncovered": [dict(missed, case="a NN scaled")]},
    }
    found = _mine("job", job)
    gate = found["coverage"]
    holders = (
        found["libraries"][0],
        found["mx_libraries"][0],
        gate["uncovered"][0],
        gate["forms"]["uncovered"][0],
        gate["mx"]["uncovered"][0],
    )
    assert [holder["outcome"] for holder in holders] == [today] * 5
    assert gate["reasons"] == [f"uncovered: a NN: {earlier}"]  # a reason is text: as recorded
    assert _mine("library", {"outcome": earlier}) == {"outcome": today}
    assert _mine("job", found) == found
    assert names.current("job", job)["coverage"]["mx"]["uncovered"][0]["outcome"] == today


def test_todays_verdict_of_an_earlier_job_record_is_the_one_it_was_given():
    """The verdict is recomputed from the rows, never read: an earlier record has to give
    today's code the same answer, in today's words."""
    assert driver.verdict(names.current("job", _earlier_job(True))) == {
        "status": "checks_passed",
        "reasons": [],
    }
    assert driver.verdict(names.current("job", _earlier_job(False))) == {
        "status": "checks_failed",
        "reasons": ["selection check a NN: not passed", "selection check a NN scaled: not passed"],
    }
    # Unread, the earlier record passes none of today's checks of a row: nothing in it has
    # the name a check looks for.
    unread = driver.verdict(_earlier_job(True))
    assert unread["status"] == "checks_failed"
    assert {
        "job outcome: accepted",
        "library a NN: accepted",
        "selection check a NN: not passed",
        "loader check a NN: not run",
        "library a NN scaled: accepted",
        "selection check a NN scaled: not passed",
        "loader check a NN scaled: not run",
    } <= set(unread["reasons"])


def test_the_coverage_gate_takes_the_libraries_of_an_earlier_job_record():
    earlier = _earlier_job(True)
    for record in (earlier, {"job_id": "library-1", "state": "succeeded", "result": earlier}):
        libraries, scope, out_dir, notes = coverage.load_job(record)
        assert [library["outcome"] for library in libraries] == ["built", "built"]
        assert [library["mx"] for library in libraries] == [None, "a NN scaled"]
        assert scope is None and str(out_dir) == "/job" and notes == []


def test_an_earlier_library_record_reads_with_todays_names():
    earlier = {
        "type": "a",
        "layout": "NN",
        "outcome": "accepted",
        "logic_file": "library.yaml",
        "validation": {"status": "accepted", "sha256": "0" * 64},
        "rounds": [
            {"stop": None, "certificate_reasons": ["heldout: worst 0.2000 > 0.05"]},
            {"stop": "certificate passes", "certificate_reasons": []},
        ],
        "certificate": {"passes": True, "reasons": [], "stop": "certificate passes", "domain": {}},
        "sizes": {"validation": 512, "splits": {"validation": [[1, 2, 3, 1]]}},
    }
    kept = copy.deepcopy(earlier)
    record = _mine("library", earlier)
    assert earlier == kept
    assert record == {
        "type": "a",
        "layout": "NN",
        "outcome": "built",
        "logic_file": "library.yaml",
        "loader_check": {"status": "accepted", "sha256": "0" * 64},
        "rounds": [
            {"stop": None, "selection_check_reasons": ["heldout: worst 0.2000 > 0.05"]},
            {"stop": "round check passed", "selection_check_reasons": []},
        ],
        "selection_check": {
            "passes": True,
            "reasons": [],
            "stop": "round check passed",
            "domain": {},
        },
        # the sample of sizes called validation is not the loader's check: it keeps its name
        "sizes": {"validation": 512, "splits": {"validation": [[1, 2, 3, 1]]}},
    }
    assert _mine("library", record) == record
    full = names.current("library", earlier)
    assert full["outcome"] == "built" and full["loader_check"] == record["loader_check"]
    assert full["selection_check"]["stop"] == full["rounds"][1]["stop"] == "round check passed"
    assert "certificate" not in full and "validation" not in full
    # Another stop of the rounds is text of its own and stays.
    other = "stalled: hole-targeted search found no new kernel"
    stalled = dict(earlier, rounds=[{"stop": other}], certificate={"stop": other})
    found = _mine("library", stalled)
    assert found["rounds"] == [{"stop": other}] and found["selection_check"] == {"stop": other}


def _built(tmp_path, monkeypatch):
    """A frozen job of the fake build, written with today's names."""
    fakes.install(monkeypatch)
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )
    out = tmp_path / "job"
    assert driver.main(["--arch", ARCH, "--out", str(out)]) == 0
    return out.resolve()


def test_a_freeze_that_sealed_the_earlier_verdict_word_verifies_and_reads_as_today(
    tmp_path, monkeypatch
):
    out = _built(tmp_path, monkeypatch)
    record, mark = out / freeze.RECORD, out / freeze.MARK
    document = json.loads(record.read_text())
    assert document["verdict"] == {"status": "checks_passed", "reasons": []}
    # The same freeze as the earlier version wrote it: its verdict word, under its own digest.
    document["verdict"]["status"] = "complete"
    for path in (record, mark):
        path.chmod(0o644)
    record.write_text(json.dumps(document, indent=1, sort_keys=True, default=str) + "\n")
    mark.write_text(freeze._sha(record) + "\n")
    assert json.loads(record.read_text())["verdict"]["status"] == "complete"
    check = freeze.verify(out)
    assert check["status"] == "verified", check
    assert check["verdict"] == {"status": "checks_passed", "reasons": []}


def test_a_worker_record_with_the_earlier_names_is_reconciled_with_its_library(
    tmp_path, monkeypatch
):
    out = _built(tmp_path, monkeypatch)
    row = json.loads((out / freeze.JOB).read_text())["libraries"][0]
    logic = Path(row["logic_file"])
    path = logic.parent / f"record_{row['layout']}.json"
    record = json.loads(path.read_text())
    earlier = {"loader_check": "validation", "selection_check": "certificate"}
    stored = {earlier.get(key, key): value for key, value in record.items()}
    stored["outcome"] = "accepted"
    assert stored["validation"]["sha256"] == freeze._sha(logic) and "loader_check" not in stored
    path.parent.chmod(0o755)
    path.chmod(0o644)
    path.write_text(json.dumps(stored))
    entry = freeze._reconcile(out, row)
    assert entry["sha256"] == freeze._sha(logic) and entry["record_sha256"] == freeze._sha(path)
    # The check it would have failed without the earlier name: the validated bytes.
    del stored["validation"]["sha256"]
    path.write_text(json.dumps(stored))
    with pytest.raises(freeze.FreezeError, match="not the ones the worker validated"):
        freeze._reconcile(out, row)


# --- results of a build from the logic tree --------------------------------------------------


def test_an_earlier_result_of_a_build_from_the_logic_tree_reads_with_todays_names():
    """One library (``engine.analytical``, ``gpu.build``) and a set (``engine.build_libraries``)
    as they were returned before: the outcome and the loader's verdict wherever each is
    stated. The bench's own ``validation`` of a timed size is another thing and stays."""
    attempt = {"backend": "origami-analytical", "outcome": "failed", "validation": "no_selection"}
    retry = {"backend": "roofline", "outcome": "accepted", "validation": "accepted"}
    one = {
        "kind": "analytical",
        "outcome": "unchecked",
        "logic_file": "library.yaml",
        "validation": {"status": "unchecked", "detail": "not importable here"},
        "sizes": [{"m": 64, "validation": {"failures": 0}}],
        "attempts": [dict(attempt), dict(retry)],
    }
    today = {"backend": "origami-analytical", "outcome": "failed", "loader_check": "no_selection"}
    again = {"backend": "roofline", "outcome": "built", "loader_check": "accepted"}
    found = _mine("build", one)
    assert found == {
        "kind": "analytical",
        "outcome": "written_not_loaded",
        "logic_file": "library.yaml",
        "loader_check": {"status": "unchecked", "detail": "not importable here"},
        "sizes": [{"m": 64, "validation": {"failures": 0}}],
        "attempts": [today, again],
    }
    row = {"type": "f16", "outcome": "accepted", "validation": "accepted", "attempts": [attempt]}
    many = {
        "kind": "library-set",
        "outcome": "partial",
        "data_types": [dict(row), dict(row, type="bf16", outcome="failed", validation="refused")],
        "libraries": [dict(one, outcome="accepted", attempts=[dict(attempt), dict(retry)])],
    }
    found = _mine("build", many)
    assert found["outcome"] == "partial"
    assert found["data_types"] == [
        {"type": "f16", "outcome": "built", "loader_check": "accepted", "attempts": [today]},
        {"type": "bf16", "outcome": "failed", "loader_check": "refused", "attempts": [today]},
    ]
    (library,) = found["libraries"]
    assert library["outcome"] == "built" and library["loader_check"]["status"] == "unchecked"
    assert library["attempts"] == [today, again]
    assert library["sizes"] == [{"m": 64, "validation": {"failures": 0}}]
    assert _mine("build", found) == found
    failed = {"kind": "library-set", "outcome": "failed", "validation": {"reason": "failed"}}
    assert _mine("build", failed) == {
        "kind": "library-set",
        "outcome": "failed",
        "loader_check": {"reason": "failed"},
    }
