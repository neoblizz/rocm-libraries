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
    """``{condition: the words its cases add to the base command}`` of one library, the same
    on each side."""
    found = {side: {} for side in methodology.SIDES}
    for entry in document["steps"]["timing"]:
        if entry.get("condition") and entry["layout"] == layout:
            words = entry["options"].partition(" --print_kernel_info ")[2]
            assert found[entry["side"]].setdefault(entry["condition"], words) == words
    assert found["zero-shot"] == found["baseline"]
    return found["zero-shot"]


def _rows_of(document, layout):
    library = next(row for row in document["conditions"]["libraries"] if row["layout"] == layout)
    return {row["condition"]: row for row in library["conditions"]}


# --- the default document --------------------------------------------------------------------


def test_the_default_states_every_condition_a_document_gives_arguments_for():
    stated = DEFAULT["conditions"]
    known = {found.setting or found.name: found for found in conditions.conditions()}
    assert set(stated) <= set(known)
    # No document gives a host alpha other than 1 as a value to time (the general-batched
    # guide shows 1.5 as an example of the option); mode 2 of the alpha vector is never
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
    # the guides also show options with example values, which are no values to time: the
    # default takes none of them
    assert '"``--alpha 1.5``"' in batched and '"``--beta 0.5``"' in batched
    emulation = _source("docs/how-to/fp-emulation.rst")
    cap = 128 << 20  # the runtime's cap for a split reduction (models.MAX_GSU_WORKSPACE)
    stated = {int(size) for size in re.findall(r"--workspace (\d+)", emulation)}
    assert stated and min(stated) > cap  # no example of a small workspace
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
        "bias_f32_r": "--bias_vector --bias_type f32_r",
        "bias_f16_r": "--bias_vector --bias_type f16_r",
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


# --- what a plan must not accept: the experiment the client would run is another -------------


def _refused(tmp_path, monkeypatch, call, words):
    from kintsugi.mcp.tools import InvalidArguments

    server, job, out = _frozen_job(tmp_path, monkeypatch, labels=(LABEL,))
    _challenge(server, job)
    with pytest.raises(InvalidArguments, match=words):
        server.handlers.call(
            "kintsugi_evaluation_plan", {"job_id": job["job_id"], "methodology_overrides": call}
        )
    assert not (out / "evaluation/plan.json").exists()


@pytest.mark.parametrize(
    "more, words",
    [
        ("--iters 1", "condition beta: --iters carries iterations of the timing command"),
        ("-i 1", "condition beta: -i carries iterations of the timing command"),
        ("--initialization zero", "--initialization carries initialization of the timing"),
        ("--transA T", "--transA carries trans_a of the timing command"),
        ("--batch_count 2", "--batch_count carries batch of the timing command"),
        ("--flush", "--flush carries icache_flush of the timing command"),
    ],
)
def test_a_condition_cannot_restate_the_case_or_a_setting(tmp_path, monkeypatch, more, words):
    call = {"conditions": {"beta": {"arguments": f"--beta 1 --c_equal_d {more}"}}}
    _refused(tmp_path, monkeypatch, call, words)


CHANGED = [
    # an option of the bench that is no option of a condition
    (
        {"conditions": {"beta": {"arguments": "--beta 1 --c_equal_d --algo_method all"}}},
        "beta",
        "--algo_method is not an option of a run-time condition",
    ),
    # a word the client reads no option in, with or without a help capture
    (
        {"conditions": {"c_equals_d": {"arguments": "--c_equal_d 0"}}},
        "c_equals_d",
        "0 is not an option of the client",
    ),
    (
        {"conditions": {"c_equals_d": {"arguments": "--c_equal_d --unexpected"}}},
        "c_equals_d",
        "--unexpected is not an option of the client",
    ),
    # a value that is no number, of a part that does not count or beside the condition
    (
        {"conditions": {"beta": {"arguments": "--beta 1 --betai bad --c_equal_d"}}},
        "beta",
        "--betai bad is not a value of the option",
    ),
    (
        {
            "conditions": {
                "activation": {"arguments": "--activation_type {activation} --activation_arg1 bad"}
            }
        },
        "activation_gelu",
        "--activation_arg1 bad is not a value of the option",
    ),
    # a bias stride the client refuses
    (
        {
            "conditions": {
                "bias": {"arguments": "--bias_vector --bias_type {bias_type} --bias_stride 999999"}
            }
        },
        "bias_f32_r",
        "--bias_stride 999999 is above M",
    ),
    # an imaginary part, which the client drops for a real problem
    (
        {"conditions": {"alpha_host_scalar": {"arguments": "--alpha 1 --alphai 2"}}},
        "alpha_host_scalar",
        "--alphai 2: the client drops the imaginary part for a real problem",
    ),
    (
        {"conditions": {"beta": {"arguments": "--beta 0 --betai 2 --c_equal_d"}}},
        "beta",
        "--betai 2: the client drops the imaginary part for a real problem",
    ),
    # a finite value the client's scalar type cannot hold: named, and the plan is written
    (
        {"conditions": {"alpha_host_scalar": {"arguments": "--alpha 1e40"}}},
        "alpha_host_scalar",
        "1e+40 is not finite in the client's float32 scalar",
    ),
    (
        {"conditions": {"beta": {"arguments": "--beta 1e60 --c_equal_d"}}},
        "beta",
        "1e+60 is not finite in the client's float32 scalar",
    ),
    # a number the client reads another value of
    (
        {"conditions": {"alpha_host_scalar": {"arguments": "--alpha 1_000"}}},
        "alpha_host_scalar",
        "--alpha 1_000 is not a value of the option",
    ),
    # a value the client's single-precision scalar turns into the base request
    (
        {"conditions": {"alpha_host_scalar": {"arguments": "--alpha 1.00000001"}}},
        "alpha_host_scalar",
        "alpha is 1.0: it must be not 1",
    ),
    (
        {"conditions": {"beta": {"arguments": "--beta 1e-60 --c_equal_d"}}},
        "beta",
        "beta is 0.0: it must be nonzero",
    ),
    # the condition stated twice, or the command restating it after the arguments
    (
        {"steps": {"timing": {"command": TIMING + " {condition}"}}},
        "beta",
        "the timing command holds {condition} 2 times: once places it",
    ),
    (
        {"steps": {"timing": {"command": TIMING.replace(" --beta 0", "") + " --beta 0"}}},
        "beta",
        "--beta is stated again after the condition's arguments: the client reads the later",
    ),
]


@pytest.mark.parametrize("call, name, words", CHANGED)
def test_a_command_the_client_would_read_otherwise_is_named(
    tmp_path, monkeypatch, call, name, words
):
    overrides = {**STATED, **call}
    if "conditions" in call:
        overrides["conditions"] = {**STATED["conditions"], **call["conditions"]}
    _, _, _, plan, document = _planned(tmp_path, monkeypatch, methodology_overrides=overrides)
    assert plan["label"] == "diagnostic"
    assert any(
        reason.startswith(f"methodology: {name}: ") and words in reason
        for reason in plan["diagnostic_reasons"]
    ), plan["diagnostic_reasons"]
    assert _rows_of(document, "NN")[name]["cases"] == 0
    assert not [e for e in document["steps"]["timing"] if e.get("condition") == name]


def test_an_exponent_and_a_sign_are_numbers_to_the_plan_too(tmp_path, monkeypatch):
    call = {**STATED["conditions"], "beta": {"arguments": "--beta -1E+2 --c_equal_d"}}
    _, _, _, plan, document = _planned(
        tmp_path, monkeypatch, methodology_overrides={"conditions": call}
    )
    assert plan["label"] == "promotion"
    beta = next(e for e in document["steps"]["timing"] if e.get("condition") == "beta")
    assert beta["request"] == {"beta": -100.0, "c_equals_d": True}


def test_both_sides_of_a_case_must_state_one_request(tmp_path, monkeypatch):
    call = {
        "settings": {"library_dirs": {"value": {"zero-shot": "1", "baseline": "0"}}},
        "conditions": {
            **STATED["conditions"],
            "beta": {"arguments": "--beta {library_dir} --c_equal_d"},
        },
    }
    _, _, _, plan, document = _planned(tmp_path, monkeypatch, methodology_overrides=call)
    assert plan["label"] == "diagnostic"
    assert plan["diagnostic_reasons"] == [
        "methodology: beta: baseline side: beta is 0.0: it must be nonzero",
        "methodology: beta: the two sides state different requests (beta)",
        f"methodology: beta: {APART} (1 and 0)",
    ]
    assert _rows_of(document, "NN")["beta"]["cases"] == 0


APART = "the two sides differ in more than the library they load"
SIDE_DIRS = {"library_dirs": {"value": {"zero-shot": "1", "baseline": "0"}}}


def test_the_sides_of_a_case_run_one_command_but_for_the_library(tmp_path, monkeypatch):
    # a value the dispatch does not read differs between the sides: no request field shows it
    arguments = "--activation_type {activation} --activation_arg1 {library_dir}"
    call = {
        "settings": SIDE_DIRS,
        "conditions": {**STATED["conditions"], "activation": {"arguments": arguments}},
    }
    _, _, _, plan, document = _planned(tmp_path / "value", monkeypatch, methodology_overrides=call)
    names = ("activation_gelu", "activation_relu", "activation_silu", "activation_clamp")
    assert plan["label"] == "diagnostic" and plan["diagnostic_reasons"] == [
        f"methodology: {name}: {APART} (1 and 0)" for name in names
    ]
    assert not {name for name in _arguments(document) if name.startswith("activation")}
    # an option of the timing command differs: every case of the plan, its base cases too
    command = TIMING.replace(" {condition}", " --device {library_dir} {condition}")
    call = {**STATED, "settings": SIDE_DIRS, "steps": {"timing": {"command": command}}}
    _, _, _, plan, document = _planned(tmp_path / "device", monkeypatch, methodology_overrides=call)
    assert plan["label"] == "diagnostic"
    assert plan["diagnostic_reasons"][: len(fakes.LAYOUTS)] == [
        f"base cases: {LABEL} {layout}: {APART} (1 and 0)" for layout in fakes.LAYOUTS
    ]
    assert not [e for e in document["steps"]["timing"] if e.get("condition")]
    # a variable of the environment other than the library's differs: another selector
    command = TIMING.replace("-u TENSILE_PREDICTION_LIB", "TENSILE_PREDICTION_LIB={library_dir}")
    assert command != TIMING
    call = {**STATED, "settings": SIDE_DIRS, "steps": {"timing": {"command": command}}}
    _, _, _, plan, document = _planned(
        tmp_path / "selector", monkeypatch, methodology_overrides=call
    )
    selector = "(TENSILE_PREDICTION_LIB=1 and TENSILE_PREDICTION_LIB=0)"
    assert plan["label"] == "diagnostic"
    assert plan["diagnostic_reasons"][: len(fakes.LAYOUTS)] == [
        f"base cases: {LABEL} {layout}: {APART} {selector}" for layout in fakes.LAYOUTS
    ]
    assert not [e for e in document["steps"]["timing"] if e.get("condition")]
    one = evaluation._one_experiment

    def bench(*environments):
        commands = (f"env {words} ./hipblaslt-bench -m 1" for words in environments)
        return dict(zip(methodology.SIDES, commands))

    path = methodology.RUNNERS["hipblaslt-bench"].library
    assert one(bench(f"{path}=a", f"{path}=b")) is None  # the variable that names the library
    assert one(bench("L=a", "L=b")) == f"{APART} (L=a and L=b)"
    assert one(bench(f"L=a {path}=a", f"L=b {path}=b")) == f"{APART} (L=a and L=b)"
    sides = dict(zip(methodology.SIDES, ("mybench --lib a -m 1", "mybench --lib b -m 1")))
    assert one(sides) is None  # another runner binds it in one word
    sides = dict(zip(methodology.SIDES, ("mybench --lib a --dev a", "mybench --lib b --dev b")))
    assert one(sides) == f"{APART} (a and b)"
    sides = dict(zip(methodology.SIDES, ("mybench --lib a", "mybench --lib b --fast")))
    assert one(sides) == "the two sides' commands differ in more than the library they load"


def test_the_earlier_spelling_of_the_batch_count_is_read(tmp_path, monkeypatch):
    readme = DOCUMENTS["clients/bench/README.md"]
    if readme is None:
        pytest.skip("the bench sources are not checked out")
    assert "\n--batch " not in readme  # the help lists the option it is rewritten to
    command = TIMING.replace("--batch_count {batch}", "--batch {batch}")
    call = {**STATED, "steps": {"timing": {"command": command}}}
    _, _, _, plan, document = _planned(
        tmp_path, monkeypatch, methodology_overrides=call, bench_help=readme
    )
    assert plan["label"] == "promotion" and plan["flags_validated"] is True
    timing = document["steps"]["timing"]
    assert all(" --batch " in entry["options"] for entry in timing)
    strided = next(e for e in timing if e.get("condition") == "padded_batch_strides")
    assert evaluation._case_fields(strided)[2]["batch"] > 1
    assert fakes.rewrites(CLIENT, "--batch", "--batch_count")


def test_a_condition_the_command_cancels_in_part_is_named(tmp_path, monkeypatch):
    rich = dict(fakes.HEADER, UseScaleAB="Vector", UseScaleCD=True)
    call = {**STATED, "steps": {"timing": {"command": TIMING + " --scaleA 0 --scaleD 0"}}}
    _, _, _, plan, document = _planned(
        tmp_path,
        monkeypatch,
        libraries={(LABEL, "TN"): {"header": rich}},
        methodology_overrides=call,
    )
    words = "is stated again after the condition's arguments: the client reads the later value"
    assert plan["diagnostic_reasons"] == [
        f"methodology: scale_ab_vector: --scaleA {words}",
        "methodology: scale_ab_vector: scale_a is none: it must be vector",
        f"methodology: scale_cd: --scaleD {words}",
        "methodology: scale_cd: scale_d is none: it must be scalar",
    ]
    assert "scale_cd" not in _arguments(document, "TN")


@pytest.mark.parametrize("source", "AB")
def test_a_bias_that_follows_a_or_b_is_named_not_planned(tmp_path, monkeypatch, source):
    header = dict(fakes.HEADER, Gradient=True, Activation=False, BiasSrc=source)
    libraries = {(LABEL, "NT"): {"header": header}}
    lower = source.lower()
    # the default states the documented bias, which follows D
    _, _, _, plan, document = _planned(
        tmp_path / "default", monkeypatch, libraries=libraries, methodology_overrides=STATED
    )
    refused = (
        f"the library refuses the request: BiasSrcWhiteList refuses bias source d: the header "
        f"has {lower}"
    )
    assert plan["label"] == "diagnostic" and plan["diagnostic_reasons"] == [
        f"methodology: bias_f32_r: bias_source is d: it must be {lower}",
        f"methodology: bias_f32_r: {refused}",
        f"methodology: bias_f16_r: bias_source is d: it must be {lower}",
        f"methodology: bias_f16_r: {refused}",
    ]
    assert not {name for name in _arguments(document, "NT") if name.startswith("bias")}
    assert "bias_f32_r" in _arguments(document, "NN")  # the libraries whose bias follows D
    # an override that names the source is not a plan either: the client would refuse it
    bias = {"arguments": "--bias_vector --bias_type {bias_type} --bias_source {bias_source}"}
    call = {"conditions": {**STATED["conditions"], "bias": bias}}
    _, _, _, plan, _ = _planned(
        tmp_path / "stated", monkeypatch, libraries=libraries, methodology_overrides=call
    )
    assert plan["label"] == "diagnostic"
    assert (
        all(
            f"a bias from source {lower} needs the client's gradient mode and a bias stride"
            in reason
            for reason in plan["diagnostic_reasons"]
        )
        and len(plan["diagnostic_reasons"]) == 2
    )


def test_condition_sizes_is_a_maximum(tmp_path, monkeypatch):
    call = {**STATED, "settings": {"condition_sizes": {"value": 999}}}
    _, _, _, plan, document = _planned(tmp_path, monkeypatch, methodology_overrides=call)
    assert plan["label"] == "promotion" and plan["diagnostic_reasons"] == []
    fresh = [
        evaluation._case_fields(entry)[2]
        for entry in document["steps"]["timing"]
        if entry["sample"] == "fresh" and entry["layout"] == "NN" and entry["side"] == "zero-shot"
    ]
    batched = [size for size in fresh if size["batch"] > 1]
    rows = _rows_of(document, "NN")
    # every fresh size that fits, and no more: fewer for a condition on a batch
    assert rows["beta"]["cases"] == len(fresh) < 999
    assert rows["padded_batch_strides"]["cases"] == len(batched)
    assert 0 < len(batched) < len(fresh)
    assert "at most" in DEFAULT["settings"]["condition_sizes"]["note"]


def test_the_capture_holds_the_flags_of_the_cases_a_plan_renders(tmp_path, monkeypatch):
    from kintsugi.mcp.tools import InvalidArguments

    readme = DOCUMENTS["clients/bench/README.md"]
    if readme is None:
        pytest.skip("the bench sources are not checked out")
    capture = "".join(line for line in readme.splitlines(True) if "--workspace" not in line)
    assert capture != readme
    # no fixture library splits a kernel: no case states a workspace
    _, _, _, plan, _ = _planned(
        tmp_path / "unused", monkeypatch, methodology_overrides=STATED, bench_help=capture
    )
    assert plan["label"] == "promotion" and plan["flags_validated"] is True
    split = {(LABEL, "NT"): {"solutions": [{"GlobalSplitU": -1, "_WorkspaceSizePerElemC": 4}, {}]}}
    call = {**STATED["conditions"], "workspace": {"parameters": {"workspace_bytes": 1 << 20}}}
    with pytest.raises(InvalidArguments, match="flags absent .*--workspace"):
        _planned(
            tmp_path / "split",
            monkeypatch,
            libraries=split,
            methodology_overrides={"conditions": call},
            bench_help=capture,
        )
    _, _, _, plan, document = _planned(
        tmp_path / "listed",
        monkeypatch,
        libraries=split,
        methodology_overrides={"conditions": call},
        bench_help=readme,
    )
    assert plan["label"] == "promotion" and plan["flags_validated"] is True
    assert _arguments(document, "NT")["workspace"] == "--workspace 1048576"
