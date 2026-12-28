# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The run-time conditions of the default methodology: what a plan made from the default alone
times, what it names as unstated, and how an override states or removes a condition; CPU
fakes only, under a library-free session guard."""

import json
import re
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import conditions, evaluation, methodology

from . import zeroshot_fakes as fakes
from .test_mechanized import (  # noqa: F401 - session_guard is the session fixture
    BAR,
    LABEL,
    _challenge,
    _frozen_job,
    _record,
    _replay,
    _rows,
    _write,
    session_guard,
)


def _source(path):
    """A hipBLASLt file, read at import: the tests run under a guard that denies some."""
    found = Path(__file__).resolve().parents[3] / path
    return found.read_text() if found.is_file() else None


CLIENT = _source("clients/bench/src/client.cpp")
DOCUMENTS = {
    name: _source(name)
    for name in (
        "utilities/geko/geko/bench/log.py",
        "docs/how-to/how-to-use-hipblaslt-offline-tuning.rst",
        "docs/how-to/how-to-general-batched-gemm.rst",
        "docs/conceptual/hipblaslt-clients.rst",
        "clients/scripts/performance/problems/matmul_probset2_bench.yaml",
        "clients/bench/README.md",
    )
}
DEFAULT = methodology.default()
TIMING = DEFAULT["steps"]["timing"]["command"]
# What no document states for a stock library, as a plan made from the default names it.
UNSTATED = [
    "methodology: padded_leading_dimensions: conditions entry padded_leading_dimensions gives "
    "no integer parameter padding",
    "methodology: padded_batch_strides: conditions entry padded_batch_strides gives no integer "
    "parameter padding",
    "methodology: alpha_host_scalar: no conditions entry alpha_host_scalar",
]
# An override that states them, with values of this test.
STATED = {
    "conditions": {
        "alpha_host_scalar": {
            "arguments": "--alpha 2",
            "source": "a value of this test",
            "status": "owner-instruction",
        },
        "padded_leading_dimensions": {"parameters": {"padding": 3}},
        "padded_batch_strides": {"parameters": {"padding": 5}},
    }
}


@pytest.fixture(autouse=True)
def _fresh_sources():
    conditions.clear_cache()
    yield
    conditions.clear_cache()


def _planned(tmp_path, monkeypatch, libraries=None, **call):
    """A frozen fixture job planned with the default methodology and the overrides of
    ``call``: ``(server, job, out, plan, stored plan)``. ``libraries`` edit the fake ones."""
    monkeypatch.setattr(evaluation, "scorer_identity", lambda: fakes.SCORER_MODULE)
    monkeypatch.setattr(evaluation, "predict", _replay())
    monkeypatch.setattr(evaluation, "predict_baseline", fakes.baseline_replay)
    server, job, out = _frozen_job(tmp_path, monkeypatch, labels=(LABEL,), overrides=libraries)
    _challenge(server, job)
    plan = server.handlers.call("kintsugi_evaluation_plan", dict(job_id=job["job_id"], **call))
    return server, job, out, plan, json.loads((out / "evaluation/plan.json").read_text())


def _arguments(document, layout="NN"):
    """``{condition: the words its cases add to the base command}`` of one library."""
    return {
        entry["condition"]: entry["options"].partition(" --print_kernel_info ")[2]
        for entry in document["steps"]["timing"]
        if entry.get("condition") and entry["layout"] == layout
    }


def _rows_of(document, layout):
    library = next(row for row in document["conditions"]["libraries"] if row["layout"] == layout)
    return {row["condition"]: row for row in library["conditions"]}


# --- the default document --------------------------------------------------------------------


def test_the_default_states_every_condition_a_document_gives_arguments_for():
    stated = DEFAULT["conditions"]
    known = {found.setting or found.name: found for found in conditions.conditions()}
    assert set(stated) <= set(known)
    # A host alpha other than 1 has no documented value; mode 2 of the alpha vector is never
    # requested by the host, so no library is planned under it.
    assert set(known) - set(stated) == {"alpha_host_scalar", "alpha_vector_mode_2"}
    # A value the methodology must choose is a parameter, and the default chooses none.
    assert not [name for name, entry in stated.items() if "parameters" in entry]
    needing = [name for name, found in known.items() if found.parameters and name in stated]
    assert needing == ["padded_leading_dimensions", "padded_batch_strides", "workspace"]
    for name in needing:
        assert "parameter" in stated[name]["source"] and "override" in stated[name]["note"]
    assert DEFAULT["settings"]["condition_sizes"]["value"] == 1
    assert "request_capture" not in DEFAULT["settings"]
    assert TIMING.endswith(" --print_kernel_info {condition}")
    statuses = {name: entry["status"] for name, entry in stated.items()}
    # Only the value of a nonzero beta comes from other bench inputs than the product's.
    assert {name for name, status in statuses.items() if status == "inferred"} == {
        "beta",
        "c_differs_from_d",
    }
    assert set(statuses.values()) == {"documented", "inferred"}


def test_every_literal_of_the_default_conditions_is_in_a_document():
    literals = set()
    for entry in DEFAULT["conditions"].values():
        words = entry["arguments"].split()
        for option, value in zip(words, words[1:]):
            if option.startswith("--") and not value.startswith(("--", "{")):
                literals.add((option, value))
    assert literals == {
        ("--beta", "1"),
        ("--batch_mode", "1"),
        ("--scaleA", "1"),
        ("--scaleB", "1"),
        ("--scaleA", "2"),
        ("--scaleB", "2"),
        ("--scaleC", "1"),
        ("--scaleD", "1"),
    }
    if CLIENT is None or None in DOCUMENTS.values():
        pytest.skip("the hipBLASLt sources are not checked out")
    # a nonzero beta, as the bench inputs in the tree write it
    assert 'row["beta"] = float(beta)' in DOCUMENTS["utilities/geko/geko/bench/log.py"]
    tuning = DOCUMENTS["docs/how-to/how-to-use-hipblaslt-offline-tuning.rst"]
    assert re.search(r"hipblaslt-bench .*--beta 1\.000000", tuning)
    # the codes of the enumerated options, from the bench's option table
    options = conditions.bench_options()
    assert "1 = General Batched GEMM" in options["batch_mode"]["help"]
    for name in ("scaleA", "scaleB"):
        assert "1 = scalar, 2 = vector" in options[name]["help"]
    for name in ("scaleC", "scaleD"):
        assert options[name]["help"].endswith("0 = None, 1 = scalar")
    batched = DOCUMENTS["docs/how-to/how-to-general-batched-gemm.rst"]
    assert "./hipblaslt-bench --batch_mode 1" in batched
    probset = DOCUMENTS["clients/scripts/performance/problems/matmul_probset2_bench.yaml"]
    assert "scaleA: 2" in probset and "scaleB: 2" in probset
    # the client documentation and the bench's README list the scale options with a value
    for name in ("clients/bench/README.md", "docs/conceptual/hipblaslt-clients.rst"):
        for option in ("scaleA", "scaleB"):
            assert re.search(rf"^\s*--{option} <value>", DOCUMENTS[name], re.M), (name, option)


def test_the_default_conditions_pass_the_in_tree_help_capture():
    if DOCUMENTS["clients/bench/README.md"] is None:
        pytest.skip("the bench sources are not checked out")
    capture = methodology.Capture(DOCUMENTS["clients/bench/README.md"])
    options = conditions.bench_options()
    for entry in DEFAULT["conditions"].values():
        for word in entry["arguments"].split():
            if word.startswith("--"):
                # listed, and with a value exactly where the bench's parser reads one
                assert capture.arity[word] is not options[word[2:]]["flag"], word
    validation = methodology.check(DEFAULT, DOCUMENTS["clients/bench/README.md"])[2]
    assert validation["validated"] is True


# --- a plan made from the default alone ------------------------------------------------------


def test_a_plan_from_the_default_alone_times_the_documented_conditions(tmp_path, monkeypatch):
    _, _, out, plan, document = _planned(tmp_path, monkeypatch, gates=BAR)
    assert plan["methodology"]["source"] == "built-in default"
    # diagnostic for the conditions without a documented value, and for nothing else: neither
    # the command's own alpha 1 and beta 0 nor a base case is a reason
    assert plan["label"] == "diagnostic" and plan["diagnostic_reasons"] == UNSTATED
    assert _arguments(document) == {
        "beta": "--beta 1 --c_equal_d",
        "c_differs_from_d": "--beta 1",
        "c_equals_d": "--c_equal_d",
        "bias_f32_r": "--bias_vector --bias_type f32_r --bias_source d",
        "bias_f16_r": "--bias_vector --bias_type f16_r --bias_source d",
        "activation_gelu": "--activation_type gelu",
        "activation_relu": "--activation_type relu",
        "activation_silu": "--activation_type swish",
        "activation_clamp": "--activation_type clamp",
        "alpha_vector": "--scaleAlpha_vector",
    }
    timing = document["steps"]["timing"]
    assert all(" --alpha 1 --beta 0 " in entry["options"] for entry in timing)
    beta = next(entry for entry in timing if entry.get("condition") == "beta")
    assert beta["request"] == {"beta": 1.0, "c_equals_d": True}  # the later --beta counts
    fresh = {entry["case"] for entry in timing if entry["sample"] == "fresh"}
    for layout in fakes.LAYOUTS:
        for name, row in _rows_of(document, layout).items():
            if row["status"] != "planned":
                continue
            cases = [
                entry
                for entry in timing
                if entry.get("condition") == name and entry["layout"] == layout
            ]
            # one fresh size on both sides, or none and the reason
            assert row["cases"] == (0 if "unstated" in row else 1), row
            assert len(cases) == 2 * row["cases"]
            assert all(entry["case"].split("@")[0] in fresh for entry in cases)
    unstated = {name for name, row in _rows_of(document, "NN").items() if row.get("unstated")}
    assert unstated == {"padded_leading_dimensions", "padded_batch_strides", "alpha_host_scalar"}
    # the stored plan is what its inputs produce
    check = evaluation.freeze_module.verify(out)
    assert evaluation.check_plan(out, check)[1] == plan["plan_sha256"]


def test_the_default_names_a_small_workspace_it_cannot_state(tmp_path, monkeypatch):
    split = [{"GlobalSplitU": -1, "_WorkspaceSizePerElemC": 4}, {}]
    libraries = {(LABEL, "NT"): {"solutions": split}}
    _, _, _, plan, document = _planned(tmp_path, monkeypatch, libraries=libraries)
    words = (
        "methodology: workspace: conditions entry workspace gives no integer parameter "
        "workspace_bytes"
    )
    assert plan["diagnostic_reasons"] == [*UNSTATED, words]
    assert _rows_of(document, "NT")["workspace"]["cases"] == 0
    assert _rows_of(document, "NN")["workspace"]["status"] == "excluded"  # no kernel splits


def test_the_default_states_the_modes_a_library_may_enable(tmp_path, monkeypatch):
    libraries = {
        (LABEL, "NT"): {"header": dict(fakes.HEADER, UseScaleAB="Scalar")},
        (LABEL, "TN"): {
            "header": dict(fakes.HEADER, UseScaleAB="Vector", UseScaleCD=True, UseScaleAlphaVec=5)
        },
        (LABEL, "TT"): {"header": dict(fakes.HEADER, StridedBatched=False)},
    }
    _, _, _, plan, document = _planned(tmp_path, monkeypatch, libraries=libraries)
    assert _arguments(document, "NT")["scale_ab_scalar"] == "--scaleA 1 --scaleB 1"
    rich = _arguments(document, "TN")
    assert rich["scale_ab_vector"] == "--scaleA 2 --scaleB 2"
    assert rich["scale_cd"] == "--scaleC 1 --scaleD 1"
    assert rich["alpha_device_scalar"] == "--device_scalar_alpha"
    general = _arguments(document, "TT")
    assert general == {"general_batched": "--batch_mode 1"}
    case = next(e for e in document["steps"]["timing"] if e.get("condition") == "general_batched")
    assert evaluation._case_fields(case)[2]["batch"] > 1  # at a batched fresh size
    # a library that needs a general batch still needs a timing command of its own (§10)
    others = [reason for reason in plan["diagnostic_reasons"] if f"{LABEL} TT" not in reason]
    assert [reason for reason in others if "strided" not in reason] == UNSTATED


# --- overrides -------------------------------------------------------------------------------


def test_an_override_states_what_the_default_leaves_out(tmp_path, monkeypatch):
    server, job, out, plan, document = _planned(
        tmp_path, monkeypatch, gates=BAR, methodology_overrides=STATED
    )
    assert plan["label"] == "promotion" and plan["diagnostic_reasons"] == []
    assert plan["methodology"]["source"] == "built-in default with overrides"
    changed = {change["path"]: change["to"] for change in plan["methodology"]["overridden"]}
    assert changed == {
        "conditions.alpha_host_scalar": STATED["conditions"]["alpha_host_scalar"],
        "conditions.padded_leading_dimensions.parameters": {"padding": 3},
        "conditions.padded_batch_strides.parameters": {"padding": 5},
    }
    record, default = document["methodology"]["document"]["conditions"], DEFAULT["conditions"]
    assert {name: record[name] for name in default if name not in STATED["conditions"]} == {
        name: entry for name, entry in default.items() if name not in STATED["conditions"]
    }
    # a parameter an override gives: the documented arguments stay, the value is the caller's
    padded = record["padded_leading_dimensions"]
    assert padded["arguments"] == default["padded_leading_dimensions"]["arguments"]
    assert padded["status"] == "override" and padded["source"] == "call override"
    assert record["alpha_host_scalar"]["status"] == "owner-instruction"
    timing = document["steps"]["timing"]
    alpha = next(entry for entry in timing if entry.get("condition") == "alpha_host_scalar")
    assert alpha["options"].endswith(" --print_kernel_info --alpha 2")
    assert " --alpha 1 --beta 0 " in alpha["options"] and alpha["request"] == {"alpha": 2.0}
    padded = next(e for e in timing if e.get("condition") == "padded_leading_dimensions")
    size = evaluation._case_fields(padded)[2]
    assert padded["request"]["ldd"] == size["m"] + 3
    strided = next(e for e in timing if e.get("condition") == "padded_batch_strides")
    size = evaluation._case_fields(strided)[2]
    assert size["batch"] > 1 and strided["request"]["stride_d"] == size["m"] * size["n"] + 5
    # results recorded under that plan are complete, each condition summarized apart
    receipt = plan["plan_sha256"]
    recorded = _record(server, job, _write(out, _rows(out, receipt)), receipt)
    assert recorded["status"] == "complete", recorded["reasons"][:5]
    assert {"beta", "alpha_host_scalar", "padded_batch_strides"} <= set(
        recorded["bar"]["conditions"]
    )


def test_a_partial_override_changes_one_condition_and_keeps_the_rest(tmp_path, monkeypatch):
    call = {
        "conditions": {"beta": {"arguments": "--beta 0.5 --c_equal_d"}},
        "settings": {"condition_sizes": {"value": 2}},
    }
    _, _, _, plan, document = _planned(tmp_path, monkeypatch, methodology_overrides=call)
    assert [change["path"] for change in plan["methodology"]["overridden"]] == [
        "conditions.beta.arguments",
        "settings.condition_sizes.value",
    ]
    assert plan["diagnostic_reasons"] == UNSTATED  # nothing else changed
    timing = document["steps"]["timing"]
    beta = [
        entry
        for entry in timing
        if entry.get("condition") == "beta"
        and entry["layout"] == "NN"
        and entry["side"] == "zero-shot"
    ]
    assert len(beta) == 2 and len({entry["case"] for entry in beta}) == 2  # two sizes now
    assert all(entry["options"].endswith(" --beta 0.5 --c_equal_d") for entry in beta)
    assert all(entry["request"]["beta"] == 0.5 for entry in beta)
    apart = next(entry for entry in timing if entry.get("condition") == "c_differs_from_d")
    assert apart["options"].endswith(" --beta 1")  # the default's, untouched
    record = document["methodology"]["document"]["conditions"]
    assert record["beta"]["status"] == "override" and record["beta"]["source"] == "call override"
    assert record["c_differs_from_d"] == DEFAULT["conditions"]["c_differs_from_d"]


MISSING = [
    # a condition removed from the default
    ({"conditions": {"beta": None}}, {"beta": "no conditions entry beta"}),
    (
        {"conditions": {"bias": None}},
        {"bias_f32_r": "no conditions entry bias", "bias_f16_r": "no conditions entry bias"},
    ),
    # a parameter that is not a positive integer
    (
        {"conditions": {"padded_batch_strides": {"parameters": {"padding": 0}}}},
        {
            "padded_batch_strides": "conditions entry padded_batch_strides gives no integer "
            "parameter padding"
        },
    ),
    # the settings every condition needs
    (
        {"settings": {"condition_sizes": None}},
        {"beta": "no setting condition_sizes", "alpha_vector": "no setting condition_sizes"},
    ),
    (
        {"steps": {"timing": {"command": TIMING.replace(" {condition}", "")}}},
        {
            "beta": "the timing command has no {condition} placeholder",
            "activation_gelu": "the timing command has no {condition} placeholder",
        },
    ),
]


@pytest.mark.parametrize("call, named", MISSING)
def test_a_missing_condition_setting_is_named_by_the_plan(tmp_path, monkeypatch, call, named):
    overrides = {
        section: {**STATED.get(section, {}), **entries} for section, entries in call.items()
    }
    overrides = {**STATED, **overrides}
    server, job, _, plan, document = _planned(
        tmp_path, monkeypatch, gates=BAR, methodology_overrides=overrides
    )
    assert plan["label"] == "diagnostic"
    rows, timing = _rows_of(document, "NN"), document["steps"]["timing"]
    for name, words in named.items():
        assert f"methodology: {name}: {words}" in " | ".join(plan["diagnostic_reasons"])
        assert rows[name]["status"] == "planned" and rows[name]["cases"] == 0
        assert any(words in reason for reason in rows[name]["unstated"])
        assert not [entry for entry in timing if entry.get("condition") == name]
    # nothing but what the override took away is named
    assert all(reason.startswith("methodology: ") for reason in plan["diagnostic_reasons"])
    if "conditions" in call:
        assert {reason.split(": ")[1] for reason in plan["diagnostic_reasons"]} == set(named)
    gate = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert gate["gates"]["plan"]["status"] == "fail" and not gate["eligible"]


def test_an_override_of_a_condition_is_checked_like_the_default(tmp_path, monkeypatch):
    from kintsugi.mcp.tools import InvalidArguments

    refused = (
        ({"conditions": {"gamma": {"arguments": "--beta 1"}}}, "unknown condition 'gamma'"),
        ({"conditions": {"beta": {"value": 1}}}, "condition beta: unknown fields"),
        ({"conditions": {"beta": {"arguments": ""}}}, "condition beta: no arguments"),
        (
            {"conditions": {"beta": {"arguments": "--beta=1 --c_equal_d"}}},
            "the value of an option is the next word",
        ),
    )
    server, job, out = _frozen_job(tmp_path, monkeypatch, labels=(LABEL,))
    _challenge(server, job)
    for call, words in refused:
        with pytest.raises(InvalidArguments, match=words):
            server.handlers.call(
                "kintsugi_evaluation_plan", {"job_id": job["job_id"], "methodology_overrides": call}
            )
        assert not (out / "evaluation/plan.json").exists()
