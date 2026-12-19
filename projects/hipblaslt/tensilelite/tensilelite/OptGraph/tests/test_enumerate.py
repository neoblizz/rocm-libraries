# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

import hashlib
import json
import re
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from ... import LibraryIO
from .. import (
    Fingerprint,
    dumps,
    enumerate_edits,
    equivalence_groups,
    load_logic,
    solution_fingerprints,
)
from ..__main__ import main
from ..enumerate import _candidates, _logical_id, _names, _source


def test_exact_edits_contract(logic_file, incumbents):
    plan = enumerate_edits(logic_file)
    encoded = dumps(plan).encode()
    assert encoded == dumps(enumerate_edits(logic_file)).encode()
    assert encoded == (json.dumps(plan, sort_keys=True, indent=2) + "\n").encode()
    assert plan["schema"] == "optgraph.edits/1" and plan["arch"] == "gfx942"
    assert not plan["unresolved"]
    source = plan["source"]
    root = Path(__file__).resolve().parents[6]
    assert source["logic_file"] == logic_file.relative_to(root).as_posix()
    assert source["logic_sha256"] == hashlib.sha256(logic_file.read_bytes()).hexdigest()
    assert re.fullmatch("[0-9a-f]{40}", source["tensilelite_git"])
    assert type(source["tensilelite_dirty"]) is bool
    assert source["library_type"] == "Equality"
    assert source["legality_scope"] == "generator_only"
    assert source["edit_id_scheme"] == "logic-row-v1"
    edits = plan["edits"]
    assert len({row["id"] for row in edits}) == 4
    assert [(row["param"], row["from"], row["to"], row["direction"]) for row in edits] == [
        ("GlobalSplitU", 2, 1, "removal"),
        ("WorkGroupMapping", 8, 1, "change"),
        ("GlobalSplitU", 1, 2, "addition"),
        ("WorkGroupMapping", 8, 1, "change"),
    ]
    for ordinal, row in enumerate(edits):
        index = ordinal // 2
        assert row["solution_index"] == row["exact_index"] == index
        assert row["solution_name"] == incumbents[index]["SolutionNameMin"]
        assert row["kernel_name"] == incumbents[index]["KernelNameMin"]
        assert row["solution_id"] == incumbents[index]["SolutionUID"]
        assert row["problem"] == dict(
            m=[4096, 6144][index], n=1024, batch=1, k=[16384, 24576][index]
        )
        assert row["runtime_expressible"] is True and row["legal"] is True
        assert row["reject_reasons"] == []
        assert isinstance(row["derived_changes"], dict)
        assert row["code_object_sha256"] is None and row["code_object_reason"]
        assert re.fullmatch("[0-9a-f]{64}", row["active_signature"])
        assert re.fullmatch("[0-9a-f]{64}", row["id"])
    assert edits[0]["active_signature"] == edits[1]["active_signature"]
    assert all(group["level"] == "active_signature" for group in plan["equivalence"])


def test_auto_gsu_requires_matching_hardware(logic_file, monkeypatch):
    auto = logic_file.with_name("aquavanjaram_Cijk_Alik_Bjlk_S_MX_B_UserArgs.yaml")
    data = LibraryIO.read(str(auto), customizedLoader=True)
    data["CUCount"] = 228
    monkeypatch.setattr(LibraryIO, "read", lambda *args, **kwargs: data)
    plan = enumerate_edits(auto)
    assert plan["source"]["library_type"] == "GridBased"
    assert [row["solution_index"] for row in plan["unresolved"]] == [0, 2, 1]
    for entry in plan["unresolved"]:
        assert "calculateAutoGSU" in entry["reasons"]["GlobalSplitU"]
    assert [row["param"] for row in plan["edits"]] == ["WorkGroupMapping"] * 3


def test_auto_gsu_is_resolved_on_each_exact_key(logic_file):
    auto = logic_file.with_name("aquavanjaram_Cijk_Alik_Bjlk_S_MX_B_UserArgs.yaml")
    plan = enumerate_edits(auto)
    assert not plan["unresolved"]
    assert [row["param"] for row in plan["edits"]] == ["GlobalSplitU", "WorkGroupMapping"] * 3
    splits = plan["edits"][::2]
    assert [(row["solution_index"], row["from"], row["to"]) for row in splits] == [
        (0, 1, 2),
        (2, 304, 1),
        (1, 1, 2),
    ]
    for split, mapping in zip(splits, plan["edits"][1::2], strict=True):
        assert split["active_signature"] == mapping["active_signature"]
        assert "AutoGSU" not in mapping["derived_changes"]
        assert split["derived_changes"]["AutoGSU"] == [-1, split["from"]]
        assert split["id"] == _logical_id(plan["source"]["logic_sha256"], split)
    assert dumps(plan) == dumps(enumerate_edits(auto))


def test_one_auto_slot_can_add_and_remove_without_rebinding(logic_file, monkeypatch):
    auto = logic_file.with_name("aquavanjaram_Cijk_Alik_Bjlk_S_MX_B_UserArgs.yaml")
    data = LibraryIO.read(str(auto), customizedLoader=True)
    data["ExactLogic"] = [
        [[16, 32, batch, depth], [2, 1.0]]
        for batch, depth in [(1, 383), (1, 384), (2, 960), (1, 384), (0, 384)]
    ]
    monkeypatch.setattr(LibraryIO, "read", lambda *args, **kwargs: deepcopy(data))
    plan = enumerate_edits(auto)
    splits = [row for row in plan["edits"] if row["param"] == "GlobalSplitU"]
    assert [(row["from"], row["to"], row["direction"]) for row in splits] == [
        (1, 2, "addition"),
        (2, 1, "removal"),
        (5, 1, "removal"),
        (2, 1, "removal"),
    ]
    assert len({row["id"] for row in splits}) == 4
    assert len({row["active_signature"] for row in plan["edits"]}) == 1
    for row in splits:
        assert row["legal"] and row["runtime_expressible"]
        assert row["derived_changes"] == {
            "AutoGSU": [-1, row["from"]],
            "WorkspaceCheck": [[4, 0, row["from"]], [4, 0, row["to"]]],
        }
    (gap,) = plan["unresolved"]
    assert gap["exact_index"] == 4 and "positive" in gap["reasons"]["problem"]
    legacy = enumerate_edits(auto, edit_id_scheme=None)
    for row in legacy["edits"]:
        expected = dumps({name: value for name, value in row.items() if name != "id"})
        assert hashlib.sha256(expected.encode()).hexdigest() == row["id"]


@pytest.mark.parametrize("status", ["", " M modified.py\n", "A  added.py\n", "?? untracked.py\n"])
def test_source_records_dirty_flag_not_file_names(logic_file, monkeypatch, status):
    check_output = subprocess.check_output

    def git_output(command, **kwargs):
        if "status" in command:
            return status
        return check_output(command, **kwargs)

    monkeypatch.setattr(subprocess, "check_output", git_output)
    source = _source(logic_file)
    assert source["tensilelite_dirty"] is bool(status)
    assert ".py" not in dumps(source)


def test_cli_outside_git_fails_with_input_error(logic_file, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "missing"))
    monkeypatch.setattr(sys, "argv", ["OptGraph", str(logic_file)])
    with pytest.raises(SystemExit) as failure:
        main()
    assert failure.value.code == 2
    output = capsys.readouterr()
    assert not output.out and "Git checkout" in output.err
    assert "Traceback" not in output.err and str(tmp_path) not in output.err


def test_zero_extent_preserves_row_without_an_edit(logic_file, monkeypatch):
    data = LibraryIO.read(str(logic_file), customizedLoader=True)
    data["ExactLogic"][0][0] = [0, 0, 1, 32]
    monkeypatch.setattr(LibraryIO, "read", lambda *args, **kwargs: data)
    plan = enumerate_edits(logic_file)
    assert [row["exact_index"] for row in plan["edits"]] == [1, 1]
    (gap,) = plan["unresolved"]
    assert gap["exact_index"] == gap["solution_index"] == 0
    assert gap["problem"] == dict(m=0, n=0, batch=1, k=32)
    assert "positive" in gap["reasons"]["problem"]


@pytest.mark.parametrize("slot", [True, -1, 2])
def test_invalid_slot_cannot_alias_an_incumbent(logic_file, monkeypatch, slot):
    data = LibraryIO.read(str(logic_file), customizedLoader=True)
    data["ExactLogic"][0][1][0] = slot
    monkeypatch.setattr(LibraryIO, "read", lambda *args, **kwargs: data)
    with pytest.raises(ValueError, match=r"ExactLogic\[0\].*slot"):
        enumerate_edits(logic_file)


@pytest.mark.parametrize("sizes", [[False, 2, 1, 4], [1, 2, 3.5, 4], [1, 2, 3]])
def test_invalid_exact_dimensions(tmp_path, sizes):
    path = tmp_path / "logic.yaml"
    path.write_text(
        "ArchitectureName: gfx942\nIndexOrder: [2, 3, 0, 1]\nSolutions: [{}]\n"
        f"ExactLogic: [[{sizes}, [0, 1.0]]]\n"
    )
    with pytest.raises(ValueError, match=r"ExactLogic\[0\]"):
        load_logic(path)


def test_duplicate_declared_index_preserves_exact_table_slot(logic_file):
    path = logic_file.with_name(
        "aquavanjaram_Cijk_Ailk_Bljk_F8NH_HHS_BH_Bias_HAS_SAB_SAV_UserArgs.yaml"
    )
    plan = enumerate_edits(path)
    rows = plan["edits"]
    matched = [
        row for row in rows if row["solution_index"] == 53 and row["param"] == "GlobalSplitU"
    ]
    assert [(row["exact_index"], row["solution_id"], row["from"]) for row in matched] == [
        (59, "0uR2vpftg41Y", 16),
        (63, "0uR2vpftg41Y", 16),
    ]
    unresolved = {row["solution_index"]: row["reasons"] for row in plan["unresolved"]}
    for index in (43, 44):
        assert "NoReject" in unresolved[index]["incumbent"]
        assert not any(row["solution_index"] == index for row in rows)


def test_missing_kernel_symbol_uses_library_naming(logic_file):
    path = (
        logic_file.parents[1]
        / "GridBased/aquavanjaram_Cijk_Ailk_Bjlk_SB_Bias_BiasSrcD_Grad_HA_SAV_UserArgs.yaml"
    )
    logic = load_logic(path)
    solution = logic.solutions[0]
    assert not solution.get("KernelNameMin")
    original = deepcopy(solution.getAttributes())
    name, symbol = _names(solution)
    assert solution.getAttributes() == original
    logic.library.applyNaming(False)
    expected = logic.library.solutions[0].kernelName
    assert name == original["SolutionNameMin"] and symbol == expected
    plan = enumerate_edits(path)
    rows = [row for row in plan["edits"] if row["solution_index"] == 0]
    assert rows and {row["kernel_name"] for row in rows} == {expected}
    assert {row["solution_name"] for row in rows} == {solution["SolutionNameMin"]}


def test_runtime_support_and_mapping_policy(incumbents, logic_file):
    solution = deepcopy(incumbents[0])
    support = solution["InternalSupportParams"]
    support.update(SupportUserGSU=False, SupportCustomWGM=False)
    requests, _ = _candidates(solution, None)
    assert len(requests) == 1 and requests[0]["runtime_expressible"] is False
    support.update(SupportUserGSU=True, SupportCustomWGM=True)
    solution["ProblemType"]["GroupedGemm"] = True
    requests, _ = _candidates(solution, 4)
    assert not requests[0]["runtime_expressible"]
    assert requests[1]["to"] == 4 and requests[1]["runtime_expressible"]
    assert len(_candidates(solution, 8)[0]) == 1
    solution["WorkGroupMapping"] = 1
    assert _candidates(solution, None)[0][1]["to"] == 8
    solution["WorkGroupMapping"] = 0
    assert "WorkGroupMapping" in _candidates(solution, None)[1]
    with pytest.raises(ValueError, match="WGM override"):
        enumerate_edits(logic_file, wgm=0)


@pytest.mark.parametrize("flag, order", [(True, []), (False, [1])])
def test_packed_wgm_is_not_a_scalar_override(incumbents, flag, order):
    solution = deepcopy(incumbents[0])
    solution["InternalSupportParams"]["UseSFC"] = flag
    solution["SpaceFillingAlgo"] = order
    requests, unresolved = _candidates(solution, 4)
    assert [request["param"] for request in requests] == ["GlobalSplitU"]
    assert "packed" in unresolved["WorkGroupMapping"]


def test_code_object_grouping(logic_file, tmp_path):
    binary = tmp_path / "fixture.co"
    binary.write_bytes(b"shared object fixture")
    plan = enumerate_edits(logic_file, code_objects={0: binary, 1: binary})
    expected = hashlib.sha256(binary.read_bytes()).hexdigest()
    assert {row["code_object_sha256"] for row in plan["edits"]} == {expected}
    members = sorted({row["solution_id"] for row in plan["edits"]})
    assert {"level": "code_object", "members": members} in plan["equivalence"]


def test_legacy_plan_uses_unmarked_whole_row_digests(logic_file):
    legacy = enumerate_edits(logic_file, edit_id_scheme=None)
    assert "edit_id_scheme" not in legacy["source"]
    assert len(legacy["edits"]) == 4
    for row in legacy["edits"]:
        canonical = dumps({key: value for key, value in row.items() if key != "id"})
        assert row["id"] == hashlib.sha256(canonical.encode()).hexdigest()


def test_logical_ids_survive_object_binding(logic_file, tmp_path):
    binary = tmp_path / "fixture.co"
    binary.write_bytes(b"shared object fixture")
    plan = enumerate_edits(logic_file)
    assert plan == enumerate_edits(logic_file, edit_id_scheme="logic-row-v1")
    bound = enumerate_edits(logic_file, code_objects={0: binary, 1: binary})
    assert plan["source"]["edit_id_scheme"] == "logic-row-v1"
    assert dumps(plan) != dumps(bound)
    assert len({row["id"] for row in plan["edits"]}) == 4
    for before, after in zip(plan["edits"], bound["edits"], strict=True):
        assert before["code_object_sha256"] is None and after["code_object_sha256"]
        assert before["id"] == after["id"]
        expected = {
            "logic_sha256": plan["source"]["logic_sha256"],
            "exact_index": before["exact_index"],
            "solution_index": before["solution_index"],
            "param": before["param"],
            "from": before["from"],
            "to": before["to"],
        }
        assert before["id"] == hashlib.sha256(dumps(expected).encode()).hexdigest()
    with pytest.raises(ValueError, match="edit ID scheme"):
        enumerate_edits(logic_file, edit_id_scheme="not-recognized")


def test_logical_id_only_depends_on_identity():
    logic_hash = "a" * 64
    row = {"exact_index": 1, "solution_index": 2, "param": "GlobalSplitU", "from": 4, "to": 1}
    identity = _logical_id(logic_hash, row)
    annotated = dict(
        row,
        active_signature="b" * 64,
        code_object_reason="not bound",
        reject_reasons=["example"],
        derived_changes={"example": [1, 2]},
    )
    assert _logical_id(logic_hash, annotated) == identity
    assert _logical_id("c" * 64, row) != identity
    for field in row:
        changed = "WorkGroupMapping" if field == "param" else row[field] + 1
        assert _logical_id(logic_hash, {**row, field: changed}) != identity


def test_equivalence_order_and_optional_dominance():
    rows = [
        Fingerprint("b", "one", None),
        Fingerprint("a", "one", None),
        Fingerprint("c", "two", None),
    ]
    expected = [
        {"level": "active_signature", "members": ["a", "b"]},
        {"level": "active_signature", "members": ["c"]},
    ]
    assert equivalence_groups(rows) == equivalence_groups(reversed(rows)) == expected
    groups = equivalence_groups(rows, lambda row: None if row.solution_id == "b" else "same")
    assert groups == expected + [{"level": "dominance", "members": ["a", "c"]}]


def test_fingerprints_without_exact_logic(logic_file):
    free = logic_file.parents[1] / "FreeSize/aquavanjaram_Cijk_Ailk_Bljk_HHS_BH_Bias_UserArgs.yaml"
    plan = enumerate_edits(free)
    assert not plan["edits"]
    fingerprints = list(solution_fingerprints(free))
    assert len(fingerprints) == 2
    assert equivalence_groups(fingerprints) == plan["equivalence"]
    combined = fingerprints + list(solution_fingerprints(logic_file))
    assert equivalence_groups(combined) == equivalence_groups(reversed(combined))


def test_reject_wrong_architecture_or_problem_order(tmp_path):
    path = tmp_path / "logic.yaml"
    path.write_text("ArchitectureName: gfx950\n")
    with pytest.raises(ValueError, match="gfx942"):
        load_logic(path)
    path.write_text(
        "ArchitectureName: gfx942\nIndexOrder: [0, 1, 2, 3]\nExactLogic: [[[2, 4, 1, 8], [0, 1.0]]]\n"
    )
    with pytest.raises(ValueError, match="IndexOrder"):
        load_logic(path)
    path.write_text("ArchitectureName: gfx942\nSolutions: []\nLibraryType: Matching\n")
    with pytest.raises(ValueError, match="matching distance"):
        load_logic(path)


def test_cli_stdout_file_and_error(logic_file, tmp_path, capsysbinary, monkeypatch):
    argv = ["OptGraph", str(logic_file), "--wgm", "4"]
    monkeypatch.setattr(sys, "argv", argv)
    main()
    stdout = capsysbinary.readouterr().out
    plan = json.loads(stdout)
    assert plan["source"]["edit_id_scheme"] == "logic-row-v1"
    assert plan["edits"][1]["to"] == 4
    output = tmp_path / "edits.json"
    monkeypatch.setattr(sys, "argv", [*argv, "-o", str(output)])
    main()
    assert not capsysbinary.readouterr().out
    assert stdout == output.read_bytes()
    monkeypatch.setattr(sys, "argv", [*argv[:-1], "256"])
    with pytest.raises(SystemExit) as failure:
        main()
    assert failure.value.code == 2
    assert b"WGM override" in capsysbinary.readouterr().err
