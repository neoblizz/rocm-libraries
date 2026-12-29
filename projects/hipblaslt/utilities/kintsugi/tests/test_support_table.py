# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The support table of a zero-shot job: one cell per data type and transpose; CPU fakes only."""

import copy
import json

import pytest
from kintsugi.advisor.zeroshot import driver, freeze, provenance, support

from . import zeroshot_fakes as fakes

ARCH = "gfx1201"
PLAIN = ("NN", "NT", "TN", "TT")
BLOCK = "BLK32_UE8M0_32_8_EXT+BLK32_UE8M0_32_8_EXT"


def probed(label, statuses, reason="no kernel"):
    """A coverage row: ``statuses`` gives each transpose its status."""
    layouts = {
        layout: {"status": status, "reason": "" if status == "served" else f"{reason} {layout}"}
        for layout, status in statuses.items()
    }
    served = "served" in statuses.values()
    return {
        "type": label,
        "served": served,
        "reason": "" if served else reason,
        "layouts": layouts,
    }


def library(label, layout, kernels=2, certified=False, mx=None, **changes):
    return {
        "type": label,
        "layout": layout,
        "mx": mx,
        "outcome": "accepted",
        "kernels": kernels,
        "certificate_passes": certified,
        "logic_file": f"/job/{label}/{layout}.yaml",
        "elapsed_s": 1.5,
        **changes,
    }


def job(served, not_served=(), libraries=(), mx_libraries=(), types=None, **more):
    labels = [row["type"] for row in served]
    return {
        "source": "zero-shot",
        "arch": ARCH,
        "out_dir": "/job",
        "scope": {"all_types": types is None, "types": sorted(types or labels)},
        "served_types": list(served),
        "not_served": list(not_served),
        "libraries": list(libraries),
        "mx_libraries": list(mx_libraries),
        **more,
    }


def cells(table, label):
    return next(row for row in table["rows"] if row["data_type"] == label)["cells"]


def test_a_cell_says_what_the_job_has_for_a_data_type_and_transpose():
    """Each state from its own evidence: a certificate, a file, a failure, the scope, a
    coverage status."""
    record = job(
        served=[
            probed("a", dict.fromkeys(PLAIN, "served") | {"TT": "excluded"}),
            probed("b", dict.fromkeys(PLAIN, "served") | {"NT": "inconclusive", "TN": "gap"}),
        ],
        not_served=[probed("c", dict.fromkeys(PLAIN, "excluded"), "the API cannot request it")],
        libraries=[
            library("a", "NN", kernels=5, certified=True),
            library("a", "NT", kernels=3),
            library("a", "TN", outcome="failed", logic_file=None, kernels=4),
        ],
        types=["a"],
    )
    table = support.matrix(record)
    assert cells(table, "a") == {
        "NN": {"state": "certified", "kernels": 5},
        "NT": {"state": "built", "kernels": 3},
        "TN": {"state": "failed"},  # the kernels of a library that was not written are not counted
        "TT": {"state": "not_supported", "reason": "no kernel TT"},
    }
    assert cells(table, "b") == {
        "NN": {"state": "not_requested"},
        "NT": {"state": "undetermined", "reason": "no kernel NT"},
        "TN": {"state": "undetermined", "reason": "no kernel TN"},
        "TT": {"state": "not_requested"},
    }
    # A data type without a supported transpose states its reason once, on the row.
    row = table["rows"][-1]
    assert row == {
        "data_type": "c",
        "cells": dict.fromkeys(PLAIN, {"state": "not_supported"}),
        "reason": "the API cannot request it",
    }
    assert [row["data_type"] for row in table["rows"]] == ["a", "b", "c"]
    assert table["arch"] == ARCH and table["columns"] == list(PLAIN) and table["mx_columns"] == []
    assert table["libraries"] == {
        "requested": 3,
        "built": 2,
        "certified": 1,
        "failed": 1,
        "kernels": 8,
    }
    assert set(table["states"]) == set(support.STATES)
    assert {cell["state"] for row in table["rows"] for cell in row["cells"].values()} == set(
        support.STATES
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"outcome": "failed"},
        {"outcome": "unchecked"},  # a file TensileLite's loader did not accept
        {"outcome": "withdrawn: library-free audit missing or failed", "logic_file": None},
        {"logic_file": None},
    ],
    ids=["failed", "unchecked", "withdrawn", "no file"],
)
def test_only_an_accepted_library_with_its_file_is_built(changes):
    record = job([probed("a", {"NN": "served"})], libraries=[library("a", "NN", **changes)])
    table = support.matrix(record)
    assert cells(table, "a") == {"NN": {"state": "failed"}}
    assert table["libraries"]["built"] == 0 and table["libraries"]["failed"] == 1


def test_a_certificate_counts_only_when_it_is_true():
    for value in (None, False, 1, "true"):
        row = library("a", "NN", certified=value)
        table = support.matrix(job([probed("a", {"NN": "served"})], libraries=[row]))
        assert cells(table, "a")["NN"]["state"] == "built", value


def test_a_library_the_gate_rejects_is_not_built():
    """The gate's problem with a file (not the file of this problem type, shared with another
    library) leaves the pair without a library: the table says so too."""
    record = job(
        [probed("a", {"NN": "served", "NT": "served"})],
        libraries=[library("a", "NN"), library("a", "NT")],
        coverage={
            "uncovered": [
                {"type": "a", "layout": "NT", "outcome": "accepted", "problem": "wrong header"},
                {"type": "a", "layout": "NN", "outcome": "failed"},  # states no problem
            ]
        },
    )
    assert cells(support.matrix(record), "a") == {
        "NN": {"state": "built", "kernels": 2},
        "NT": {"state": "failed"},
    }


def test_a_requested_transpose_without_a_library_row_failed():
    record = job([probed("a", {"NN": "served", "NT": "served"})], libraries=[library("a", "NN")])
    assert cells(support.matrix(record), "a")["NT"] == {"state": "failed"}


def test_complex_data_types_add_the_conjugate_transposes_in_their_order():
    conjugate = ("NC", "CN", "TC", "CT", "CC")
    statuses = dict.fromkeys(("CC", "NN", "TC", "NT", "CT", "TN", "CN", "TT", "NC"), "served")
    record = job([probed("z", statuses), probed("a", dict.fromkeys(PLAIN, "served"))], types=["z"])
    table = support.matrix(record)
    assert table["columns"] == [*PLAIN, *conjugate]
    assert list(cells(table, "z")) == [*PLAIN, *conjugate]
    assert list(cells(table, "a")) == list(PLAIN)
    text = table["text"]
    at = text.index("Complex data types, conjugate transposes (C: transposed and conjugated):")
    assert text[at + 1].split() == ["data", "type", *conjugate]
    assert text[at + 2].split()[0] == "z" and not text[at + 3].startswith("a ")


def test_a_variant_library_gets_a_row_of_the_transposes_it_has():
    record = job(
        [probed("a", {"NN": "served", "TN": "served"})],
        libraries=[
            library("a", "NN"),
            library("a", "TN"),
            library("a+UseScaleAB=Scalar", "TN", kernels=7, certified=True),
        ],
    )
    table = support.matrix(record)
    assert table["rows"][-1] == {
        "data_type": "a+UseScaleAB=Scalar",
        "cells": {"TN": {"state": "certified", "kernels": 7}},
    }
    assert table["libraries"]["built"] == 3
    grid = table["text"][2:5]
    assert [line.split()[0] for line in grid] == ["data", "a", "a+UseScaleAB=Scalar"]
    assert grid[2].split()[1:] == ["-", "certified", "7"]
    assert table["text"][-1].startswith("-: a problem-type variant without a library of its own")


def mx_job():
    """Type ``m``: TN has two block-scaled cases with a library and one left out of the
    request; TT has one requested case without a library and one that did not settle."""
    case = f"m TN {BLOCK}"
    return job(
        [probed("m", {"NN": "served", "TN": "served", "TT": "served"})],
        libraries=[library("m", layout) for layout in ("NN", "TN", "TT")],
        mx_libraries=[
            library("m", "TN", 30, True, mx=f"{case} column/column"),
            library("m", "TN", 12, False, mx=f"{case} column/swizzled"),
        ],
        coverage={
            "mx": {
                "served": [
                    "m NN none+none column/column",  # the base problem type: not an MX case
                    f"{case} column/column",
                    f"{case} column/swizzled",
                    f"{case} swizzled/column",
                    "m TT none+none swizzled/column",
                ],
                "required": [
                    f"{case} column/column",
                    f"{case} column/swizzled",
                    "m TT none+none swizzled/column",
                ],
                "inconclusive": [{"case": f"m TT {BLOCK} swizzled/column", "reason": "r"}],
            }
        },
    )


def test_mx_cells_count_the_libraries_of_a_transposes_mx_cases():
    table = support.matrix(mx_job())
    row = table["rows"][0]
    assert row["mx"] == {
        "TN": {
            "cases": 3,
            "certified": 1,
            "built": 2,
            "failed": 0,
            "not_requested": 1,
            "undetermined": 0,
            "kernels": 42,
        },
        "TT": {
            "cases": 1,
            "certified": 0,
            "built": 0,
            "failed": 1,
            "not_requested": 0,
            "undetermined": 1,
            "kernels": 0,
        },
    }
    assert table["mx_columns"] == ["TN", "TT"]
    # The MX libraries count with the base ones.
    assert table["libraries"] == {
        "requested": 6,
        "built": 5,
        "certified": 1,
        "failed": 1,
        "kernels": 48,
    }
    text = table["text"]
    at = text.index("data type  MX TN           MX TT")
    assert text[at + 1] == "m          built 2/3 (42)  failed 0/1, 1 undetermined"
    assert text[at - 1].endswith("with their kernel count:")
    # Each word the MX cells use is explained, "undetermined" included.
    assert "undetermined: " + support.STATES["undetermined"] in text


@pytest.mark.parametrize(
    "cell, text",
    [
        (dict(cases=2, certified=2, built=2, failed=0, kernels=9), "certified 2/2 (9)"),
        (dict(cases=3, certified=2, built=2, failed=1, kernels=9), "certified 2/3 (9)"),
        (dict(cases=2, certified=1, built=2, failed=0, kernels=9), "built 2/2 (9)"),
        (dict(cases=2, certified=0, built=0, failed=2, kernels=0), "failed 0/2"),
        (dict(cases=2, not_requested=2), "not requested 0/2"),
        (dict(cases=0, undetermined=3), "3 undetermined"),
        (None, "-"),
    ],
)
def test_an_mx_cell_reads_as_libraries_over_supported_cases(cell, text):
    empty = dict.fromkeys(
        ("cases", "certified", "built", "failed", "not_requested", "undetermined", "kernels"), 0
    )
    assert support._mx_text(None if cell is None else {**empty, **cell}) == text


def test_mx_cases_of_a_record_without_a_required_list_follow_the_scope():
    record = mx_job()
    del record["coverage"]["mx"]["required"]
    assert support.matrix(record)["rows"][0]["mx"]["TN"]["failed"] == 1  # in scope: wanted
    record["scope"] = {"all_types": False, "types": ["other"]}
    assert support.matrix(record)["rows"][0]["mx"]["TN"]["not_requested"] == 1


def test_the_text_is_a_grid_then_the_unsupported_types_then_the_words_used():
    record = job(
        served=[
            probed("f16->f16/f32", dict.fromkeys(PLAIN, "served") | {"TT": "excluded"}),
            probed("f32->f32/f32", dict.fromkeys(PLAIN, "served")),
        ],
        not_served=[
            probed(f"t{index}->f32/f32", dict.fromkeys(PLAIN, "excluded")) for index in range(12)
        ],
        libraries=[
            library("f16->f16/f32", "NN", kernels=164, certified=True),
            library("f16->f16/f32", "NT", kernels=9),
            library("f16->f16/f32", "TN", outcome="failed", logic_file=None),
        ],
        types=["f16->f16/f32"],
    )
    assert support.matrix(record)["text"] == [
        "gfx1201: 2 of 3 libraries built (1 certified), 1 failed; 173 kernels",
        "Libraries by data type (input->output/compute) and transA transB, with kernel counts:",
        "data type     NN             NT             TN             TT",
        "f16->f16/f32  certified 164  built 9        failed         not supported",
        "f32->f32/f32  not requested  not requested  not requested  not requested",
        "Not supported by TensileLite on gfx1201 in any transpose (12 data types): t0->f32/f32,",
        "  t1->f32/f32, t2->f32/f32, t3->f32/f32, t4->f32/f32, t5->f32/f32, t6->f32/f32, t7->f32/f32,",
        "  t8->f32/f32, t9->f32/f32, t10->f32/f32, t11->f32/f32",
        "certified: " + support.STATES["certified"],
        "built: " + support.STATES["built"],
        "failed: " + support.STATES["failed"],
        "not requested: " + support.STATES["not_requested"],
        *support._wrapped("not supported: " + support.STATES["not_supported"]),
    ]
    assert all(len(line) <= support.WIDTH for line in support.matrix(record)["text"])


def test_the_table_holds_no_path_and_no_time():
    """Two builds of one request have the same table, wherever and however long they ran."""
    first = mx_job()
    second = copy.deepcopy(first)
    second["out_dir"] = "/elsewhere"
    for row in second["libraries"] + second["mx_libraries"]:
        row["logic_file"] = row["logic_file"].replace("/job", "/elsewhere")
        row["elapsed_s"] = 99.0
    table = support.matrix(first)
    assert table == support.matrix(second)
    assert "/job" not in json.dumps(table) and "elapsed" not in json.dumps(table)


def test_a_record_written_before_the_table_gets_one():
    """An older record: no scope, no coverage section, rows without a certificate. Every
    type counts as requested, as the gate reads a record without a scope."""
    old = {
        "source": "zero-shot",
        "arch": ARCH,
        "served_types": [probed("fp16", {"NN": "served", "NT": "served"})],
        "libraries": [
            {"type": "fp16", "layout": "NN", "outcome": "accepted", "logic_file": "x", "kernels": 4}
        ],
    }
    table = support.of(old)
    assert cells(table, "fp16") == {
        "NN": {"state": "built", "kernels": 4},
        "NT": {"state": "failed"},
    }
    assert support.of({**old, support.KEY: table}) is table  # a record with its table: that one
    assert support.of({**old, support.KEY: {"rows": "?"}}) == table  # not a table: derived
    assert support.matrix({})["rows"] == [] and support.matrix({})["text"] == [
        "job: 0 of 0 libraries built (0 certified), 0 failed; 0 kernels"
    ]


def test_a_build_records_its_table_and_the_freeze_seals_it(tmp_path, monkeypatch):
    fakes.install(monkeypatch, labels=("a", "b"), overrides={("b", "TN"): {"logic_file": None}})
    out = tmp_path / "job"
    result = driver.build_all(ARCH, out, progress=lambda _m: None, types=["b"])
    table = result[support.KEY]
    assert table == support.matrix(result)
    assert cells(table, "a") == dict.fromkeys(PLAIN, {"state": "not_requested"})
    assert cells(table, "b") == {
        **dict.fromkeys(PLAIN, {"state": "certified", "kernels": 2}),
        "TN": {"state": "failed"},
    }
    saved = fakes.load(out / "zero-shot-job.json")
    assert saved[support.KEY] == table  # in the bytes the freeze seals
    assert result["freeze"]["status"] == "frozen" and freeze.verify(out)["status"] == "verified"


def test_the_cli_prints_the_table_and_ends_with_the_verdict(tmp_path, monkeypatch, capsys):
    fakes.install(monkeypatch)
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )
    out = tmp_path / "job"
    assert driver.main(["--arch", ARCH, "--out", str(out)]) == 0
    printed = capsys.readouterr().out.splitlines()
    table = fakes.load(out / "zero-shot-job.json")[support.KEY]
    assert table["text"][0] == f"{ARCH}: 4 of 4 libraries built (4 certified), 0 failed; 8 kernels"
    assert printed[-1 - len(table["text"]) : -1] == table["text"]
    assert printed[-1].startswith("COMPLETE: 4 libraries in ")


def test_the_command_prints_the_table_of_a_job_on_disk(tmp_path, monkeypatch, capsys):
    fakes.install(monkeypatch)
    out = tmp_path / "job"
    result = driver.build_all(ARCH, out, progress=lambda _m: None)
    text = "\n".join(result[support.KEY]["text"]) + "\n"
    for path in (out, out / "zero-shot-job.json"):
        assert support.main([str(path)]) == 0
        assert capsys.readouterr().out == text
    assert support.main([str(out), "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == result[support.KEY]
    # A record written before the table existed prints the same one.
    old = fakes.load(out / "zero-shot-job.json")
    del old[support.KEY]
    (tmp_path / "old.json").write_text(json.dumps(old))
    assert support.main([str(tmp_path / "old.json")]) == 0
    assert capsys.readouterr().out == text
    # A kintsugi_job answer, as the client saves it, holds the record as its result.
    (tmp_path / "build-result.json").write_text(json.dumps({"job_id": "j", "result": old}))
    assert support.main([str(tmp_path / "build-result.json")]) == 0
    assert capsys.readouterr().out == text
    (tmp_path / "other.json").write_text("{}")
    (tmp_path / "broken.json").write_text(json.dumps({**old, "libraries": [None]}))
    for name in ("other.json", "broken.json", "absent.json"):
        path = tmp_path / name
        assert support.main([str(path)]) == 2
        captured = capsys.readouterr()
        assert captured.out == "" and captured.err.startswith(f"support: {path}: ")
