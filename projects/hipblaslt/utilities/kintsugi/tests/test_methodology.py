# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The default GPU evaluation methodology, its overrides and replacement, and what a plan and
its results record of them; CPU fakes only."""

import copy
import json
import math
import re
from pathlib import Path

import pytest
from kintsugi import launch
from kintsugi.advisor import models
from kintsugi.advisor.zeroshot import evaluation, methodology
from kintsugi.mcp.server import Server, arguments
from kintsugi.mcp.tools import InvalidArguments

from . import zeroshot_fakes as fakes
from .test_mechanized import session_guard  # noqa: F401 - session_guard is the session fixture
from .test_mechanized import (  # noqa: F401 - session_guard is the session fixture
    BAR,
    LABEL,
    _challenge,
    _frozen_job,
    _record,
    _replay,
    _rows,
    _trace,
    _write,
)
from .test_mechanized import methodology as replacement

ARCH = "gfx1201"


def _source(path):
    """A hipBLASLt source file, read at import: the tests run under a guard that denies it."""
    found = Path(__file__).resolve().parents[3] / path
    return found.read_text() if found.is_file() else None


CLIENT = _source("clients/bench/src/client.cpp")
README = _source("clients/bench/README.md")
TYPE_STRINGS = _source("library/src/amd_detail/include/hipblaslt_type_strings.hpp")
FLUSH_ON = {"settings": {"icache_flush": {"value": True}}}
SMALL = {"m": 64, "n": 64, "k": 64}


def _help(document):
    """A --help capture that lists every flag of a methodology's bench steps."""
    flags = set()
    for step in document["steps"].values():
        if step.get("bench", True):
            flags |= methodology._flags(step["command"])
    flags |= {s["flag"] for s in document["settings"].values() if "flag" in s}
    return "usage: bench\n" + "".join(f"  {flag} <value>\n" for flag in sorted(flags))


def _plan(server, job, **call):
    return server.handlers.call("kintsugi_evaluation_plan", dict(job_id=job["job_id"], **call))


def _planned(tmp_path, monkeypatch, server=None, **call):
    """A frozen job with a challenge set, planned with the default unless ``call`` says so."""
    monkeypatch.setattr(evaluation, "scorer_identity", lambda: fakes.SCORER_MODULE)
    monkeypatch.setattr(evaluation, "predict", _replay())
    fakes.install(monkeypatch, labels=(LABEL,))
    server = fakes.server(tmp_path, **(server or {}))
    job = server.handlers.call(
        "kintsugi_build_library",
        {"description": f"an Origami library of every data type for {ARCH}", "wait_seconds": 60},
    )
    _challenge(server, job)
    out = Path(job["result"]["out_dir"])
    return server, job, out, _plan(server, job, **call)


def _stored(out):
    return json.loads((out / "evaluation/plan.json").read_text())


# --- the shipped default ---------------------------------------------------------------------


def test_the_default_is_complete_and_says_where_every_entry_comes_from():
    document = methodology.default()
    steps, settings, validation = methodology.check(document)
    assert validation == {"validated": False, "detail": "no bench --help capture"}
    assert set(steps) == set(methodology.STEPS) and set(settings) == set(methodology.SETTINGS)
    values = {name: entry["value"] for name, entry in settings.items()}
    assert values["initialization"] == "trig_float" and values["rotating_buffer"] == 512
    assert values["icache_flush"] is False and values["gpu_timer"] is False
    assert values["iterations"] == {"target_ms": 100, "overhead_us": 6}
    assert values["warmup_iterations"] == {"iterations_divided_by": 1}
    assert values["aggregation"] == "geomean"
    # What no document states is labelled so; no shipped entry is an override.
    statuses = {name: entry["status"] for name, entry in {**steps, **settings}.items()}
    assert statuses == {
        "timing": "inferred",
        "library_load_proof": "inferred",
        "initialization": "owner-instruction",
        "rotating_buffer": "documented",
        "icache_flush": "inferred",
        "gpu_timer": "inferred",
        "iterations": "inferred",
        "warmup_iterations": "documented",
        "type_names": "documented",
        "uid_capture": "documented",
        "aggregation": "documented",
    }
    assert all(len(entry["source"]) > 40 for entry in {**steps, **settings}.values())
    identity = methodology.default_identity()
    assert identity["version"] == 1 and identity["sha256"] == methodology.canonical(document)


def test_the_default_is_one_copy_without_an_architecture_or_a_dataset():
    text = methodology.DEFAULT_FILE.read_text()
    assert not re.search(r"gfx\d", text)

    def lists(value):
        if isinstance(value, dict):
            return any(lists(item) for item in value.values())
        return isinstance(value, list)

    # No list anywhere: nothing here can hold the rows of an evaluation dataset.
    assert not lists(json.loads(text))


def test_synthesis_does_not_read_the_methodology():
    package = Path(methodology.__file__).parent
    readers = {
        path.name
        for path in package.glob("*.py")
        if re.search(r"\bmethodology\b", path.read_text())
    }
    assert readers == {"methodology.py", "evaluation.py", "promotion.py"}


def _options(source):
    """``{long name: takes a value}`` and the short names of the bench's option table."""
    found, short = {}, set()
    pattern = r'\("([A-Za-z_0-9]+)(?:,(\w))?",\s*(value<bool>|valueVec|value)?'
    for name, letter, kind in re.findall(pattern, source):
        found[name] = kind != "value<bool>"
        if letter:
            short.add(letter)
    return found, short


def test_every_flag_of_the_default_is_an_option_of_the_in_tree_bench():
    if CLIENT is None or README is None:
        pytest.skip("the bench sources are not checked out")
    options, short = _options(CLIENT)
    document = methodology.default()
    command = document["steps"]["timing"]["command"]
    tokens = re.sub(r"\{[^}]*\}", "VALUE", command).split()
    for index, token in enumerate(tokens):
        if not token.startswith("-"):
            continue
        valued = index + 1 < len(tokens) and not tokens[index + 1].startswith("-")
        if token.startswith("--"):
            # A flag that is given a value takes one; a bare flag is a switch.
            assert options.get(token[2:]) is valued, token
        else:
            assert token[1:] in short and valued, token
    for name, entry in document["settings"].items():
        if "flag" in entry:
            assert options.get(entry["flag"][2:]) is False, name  # a switch: no value
    assert methodology.check(document, README)[2] == {
        "validated": True,
        "detail": "every flag is in the capture; not a bench command: library_load_proof",
    }
    initializations = re.search(r'"initialization",.*?"Options: ([^"]*)"', CLIENT, re.S)
    assert document["settings"]["initialization"]["value"] in initializations.group(1)


def test_the_default_type_names_are_the_launchers_and_the_bench_parsers():
    names = methodology.default()["settings"]["type_names"]["value"]
    for char, name in launch.BENCH_TYPES.items():
        assert names["storage"][char] == name
    if TYPE_STRINGS is None:
        pytest.skip("the library sources are not checked out")
    storage, compute = TYPE_STRINGS.split("string_to_hipblas_computetype(const")[:2]
    assert all(f'"{name}"' in storage for name in names["storage"].values())
    assert all(f'"{name}"' in compute for name in names["compute"].values())


# --- default, overrides, replacement ---------------------------------------------------------


def test_without_a_choice_the_default_is_the_methodology():
    found = methodology.resolve()
    assert found["document"] == methodology.default()
    assert found["source"] == "built-in default" and found["overridden"] == []
    assert found["base"] == dict(methodology.default_identity(), by="default")
    assert found["overrides"] == [] and found["not_applied"] == []


def test_a_partial_override_changes_one_value_and_keeps_every_other_default():
    default = methodology.default()
    found = methodology.resolve(methodology.select(overrides=FLUSH_ON))
    document = found["document"]
    methodology.check(document)
    changed = document["settings"].pop("icache_flush")
    kept = default["settings"].pop("icache_flush")
    assert document == default
    # The flag and the note stay; the default's source no longer describes the value.
    assert changed == dict(kept, value=True, status="override", source="call override")
    assert found["source"] == "built-in default with overrides"
    assert found["overridden"] == [
        {"path": "settings.icache_flush.value", "from": False, "to": True, "by": "call"}
    ]
    assert methodology.default()["settings"]["icache_flush"]["value"] is False


def test_an_override_merges_into_a_value_and_keeps_a_source_it_states():
    patch = {
        "settings": {
            "iterations": {
                "value": {"target_ms": 50},
                "source": "lab note 7",
                "status": "documented",
            }
        }
    }
    found = methodology.resolve(methodology.select(overrides=patch))
    entry = found["document"]["settings"]["iterations"]
    assert entry["value"] == {"target_ms": 50, "overhead_us": 6}
    assert (entry["source"], entry["status"]) == ("lab note 7", "documented")
    paths = {change["path"]: change for change in found["overridden"]}
    assert paths["settings.iterations.value.target_ms"]["from"] == 100
    assert set(paths) == {
        "settings.iterations.value.target_ms",
        "settings.iterations.source",
        "settings.iterations.status",
    }
    # A rule replaced by a count is one change, and the count is every case's.
    fixed = methodology.resolve(
        methodology.select(overrides={"settings": {"iterations": {"value": 40}}})
    )
    assert fixed["document"]["settings"]["iterations"]["value"] == 40
    assert fixed["overridden"][0]["from"] == {"target_ms": 100, "overhead_us": 6}


def test_an_override_of_the_provenance_alone_is_recorded_and_not_relabelled():
    patch = {"settings": {"icache_flush": {"status": "documented", "source": "team wiki, p. 3"}}}
    found = methodology.resolve(methodology.select(overrides=patch))
    entry = found["document"]["settings"]["icache_flush"]
    assert (entry["value"], entry["status"], entry["source"]) == (
        False,
        "documented",
        "team wiki, p. 3",
    )
    assert {change["path"] for change in found["overridden"]} == {
        "settings.icache_flush.status",
        "settings.icache_flush.source",
    }
    same = methodology.resolve(
        methodology.select(overrides={"settings": {"rotating_buffer": {"value": 512}}})
    )
    assert same["source"] == "built-in default" and same["overridden"] == []
    assert same["document"] == methodology.default()


def test_the_servers_overrides_come_first_and_a_call_overrides_them():
    server = {
        "overrides": {
            "settings": {"rotating_buffer": {"value": 0}, "icache_flush": {"value": True}}
        }
    }
    call = {"settings": {"icache_flush": {"value": False}, "gpu_timer": {"value": True}}}
    found = methodology.resolve(methodology.select(overrides=call, server=server))
    settings = found["document"]["settings"]
    assert settings["rotating_buffer"]["value"] == 0
    assert settings["rotating_buffer"]["source"] == "server override"
    assert settings["icache_flush"]["value"] is False and settings["gpu_timer"]["value"] is True
    assert settings["icache_flush"]["source"] == "call override"
    assert [(c["path"], c["by"], c["from"], c["to"]) for c in found["overridden"]] == [
        ("settings.rotating_buffer.value", "server", 512, 0),
        ("settings.icache_flush.value", "server", False, True),
        ("settings.icache_flush.value", "call", True, False),
        ("settings.gpu_timer.value", "call", False, True),
    ]
    assert [layer["by"] for layer in found["overrides"]] == ["server", "call"]


def test_null_removes_an_entry_and_the_result_is_still_checked():
    command = methodology.default()["steps"]["timing"]["command"].replace("{gpu_timer} ", "")
    patch = {"settings": {"gpu_timer": None}, "steps": {"timing": {"command": command}}}
    found = methodology.resolve(methodology.select(overrides=patch))
    methodology.check(found["document"])
    assert "gpu_timer" not in found["document"]["settings"]
    removed = next(c for c in found["overridden"] if c["path"] == "settings.gpu_timer")
    assert removed["to"] is None and removed["from"]["flag"] == "--use_gpu_timer"
    assert found["document"]["steps"]["timing"]["status"] == "override"
    # Removing the setting alone leaves a command that uses it; a required one cannot go.
    for patch, words in (
        ({"settings": {"gpu_timer": None}}, "undeclared settings .'gpu_timer'"),
        ({"settings": {"initialization": None}}, "initialization: missing"),
    ):
        document = methodology.resolve(methodology.select(overrides=patch))["document"]
        with pytest.raises(methodology.EvaluationError, match=words):
            methodology.check(document)


def test_a_complete_methodology_replaces_the_default_and_the_servers_layers():
    document = replacement()
    server = {"overrides": FLUSH_ON, "methodology": None}
    found = methodology.resolve(methodology.select(document, server=server))
    assert found["document"] == document and found["overridden"] == []
    assert found["source"] == "replacement (call)"
    assert found["base"] == {
        "by": "call",
        "sha256": methodology.canonical(document),
        "document": document,
    }
    assert found["not_applied"] == ["server overrides"]
    with pytest.raises(methodology.EvaluationError, match="not both"):
        methodology.select(document, FLUSH_ON)
    # The server's own replacement is the base of a call's overrides.
    layered = methodology.resolve(
        methodology.select(overrides=FLUSH_ON, server={"methodology": document})
    )
    assert layered["source"] == "replacement (server)"  # the fixture's flush is already on
    off = {"settings": {"icache_flush": {"value": False}}}
    layered = methodology.resolve(
        methodology.select(overrides=off, server={"methodology": document})
    )
    assert layered["source"] == "replacement (server) with overrides"
    assert (
        layered["document"]["settings"]["rotating_buffer"]
        == document["settings"]["rotating_buffer"]
    )
    for bad in ([], "default", 3):
        with pytest.raises(
            methodology.EvaluationError, match="must be a kintsugi.eval-methodology/2"
        ):
            methodology.resolve(methodology.select(bad))


@pytest.mark.parametrize(
    "patch, words",
    [
        ([], "give an object"),
        ({"schema": methodology.SCHEMA}, "unknown section 'schema'"),
        ({"setting": {}}, "unknown section 'setting'"),
        ({"settings": []}, "settings must be an object"),
        (
            {"settings": {"flush": {"value": True}}},
            "unknown setting 'flush'; known: initialization",
        ),
        ({"steps": {"verify": {"command": "x"}}}, "unknown step 'verify'; known: timing"),
        ({"settings": {"icache_flush": True}}, "must be an object of fields"),
        ({"settings": {"icache_flush": {"valeu": True}}}, r"unknown fields \['valeu'\]"),
        ({"steps": {"timing": {"value": "x"}}}, r"unknown fields \['value'\]"),
    ],
)
def test_an_override_naming_something_unknown_is_refused(patch, words):
    with pytest.raises(methodology.EvaluationError, match="overrides refused: .*" + words):
        methodology.resolve(methodology.select(overrides=patch))


@pytest.mark.parametrize(
    "name, entry, words",
    [
        ("initialization", {"value": ""}, "initialization: no value"),
        ("initialization", {"value": 3}, "initialization: value must be a name"),
        # A value cannot carry a flag past the --help check.
        ("initialization", {"value": "hpl --verify"}, "initialization: value must be a name"),
        ("icache_flush", {"flag": "--flush --verify"}, "icache_flush: a switch names the one flag"),
        (
            "type_names",
            {"value": {"storage": {"S": "f32_r --verify"}}},
            "type_names: value must be",
        ),
        ("rotating_buffer", {"value": -1}, "rotating_buffer: value must be a non-negative"),
        ("rotating_buffer", {"value": "512"}, "rotating_buffer: value must be"),
        ("rotating_buffer", {"value": True}, "rotating_buffer: value must be"),
        ("icache_flush", {"value": "yes"}, "icache_flush: value must be true or false"),
        ("icache_flush", {"value": 1}, "icache_flush: value must be true or false"),
        ("icache_flush", {"flag": "flush"}, "icache_flush: a switch names the one flag"),
        ("rotating_buffer", {"flag": "--rotating"}, "only a true or false setting has a flag"),
        ("iterations", {"value": 0}, "iterations: value must be a positive integer"),
        ("iterations", {"value": 2.5}, "iterations: value must be"),
        ("iterations", {"value": {"target_ms": 0}}, "iterations: value must be"),
        ("iterations", {"value": {"target_s": 1}}, "iterations: value must be"),
        ("iterations", {"value": {"overhead_us": float("inf")}}, "iterations: value must be"),
        ("iterations", {"value": {"device": "fast"}}, "iterations: value must be"),
        ("iterations", {"value": {"device": {}}}, "iterations: value must be"),
        ("iterations", {"value": {"device": {"clock_ghz": 2.0}}}, "iterations: value must be"),
        ("iterations", {"value": {"device": {"hbm_gbps": 0}}}, "iterations: value must be"),
        (
            "iterations",
            {"value": {"device": {"peak_tflops": {"f16": "fast"}}}},
            "iterations: value must be",
        ),
        ("warmup_iterations", {"value": -1}, "warmup_iterations: value must be"),
        ("warmup_iterations", {"value": {"iterations_divided_by": 0}}, "warmup_iterations: value"),
        ("warmup_iterations", {"value": {"times": 2}}, "warmup_iterations: value must be"),
        ("type_names", {"value": {"storage": {"S": 4}}}, "type_names: value must be"),
        ("uid_capture", {"value": False}, "uid_capture: value must be"),
        ("aggregation", {"value": "median"}, 'aggregation: value must be "geomean"'),
        ("iterations", {"status": "guessed"}, "iterations: status must be one of"),
        ("iterations", {"source": " "}, "iterations: no source"),
        ("iterations", {"note": 3}, "iterations: a note is text"),
    ],
)
def test_an_invalid_override_is_refused_once_merged(name, entry, words):
    found = methodology.resolve(methodology.select(overrides={"settings": {name: entry}}))
    with pytest.raises(methodology.EvaluationError, match="methodology refused: .*" + words):
        methodology.check(found["document"])


@pytest.mark.parametrize(
    "change, words",
    [
        ({"extra": 1}, r"unknown fields \['extra'\]"),
        (
            {"settings": {"verify": {"value": 1, "source": "s", "status": "inferred"}}},
            "setting verify: unknown",
        ),
        (
            {"steps": {"sweep": {"command": "c", "source": "s", "status": "inferred"}}},
            "step sweep: unknown",
        ),
        ({"steps": {"timing": {"bench": "no"}}}, "bench must be true or false"),
        ({"steps": {"timing": {"bench": False}}}, "timing: it is a bench command"),
        (
            {"steps": {"timing": {"command": "bench {m} {n} {k} {library_dir} {type} {layout}"}}},
            "does not bind initialization, rotating_buffer",
        ),
        (
            {"steps": {"library_load_proof": {"command": "sha256sum {library_dir} {iterations}"}}},
            "no value in this step",
        ),
    ],
)
def test_a_methodology_naming_something_unknown_is_refused(change, words):
    document = methodology.default()
    for key, value in change.items():
        if isinstance(value, dict):
            for name, entry in value.items():
                document[key][name] = dict(document[key].get(name, {}), **entry)
        else:
            document[key] = value
    with pytest.raises(methodology.EvaluationError, match=words):
        methodology.check(document)


def test_a_new_setting_needs_no_change_to_the_merge(monkeypatch):
    added = methodology.Setting(methodology._value(methodology._count, "a count"))
    monkeypatch.setitem(methodology.SETTINGS, "workspace_mb", added)
    document = methodology.default()
    document["settings"]["workspace_mb"] = {
        "value": 128,
        "source": "bench default",
        "status": "inferred",
    }
    document["steps"]["timing"]["command"] += " --workspace {workspace_mb}"
    monkeypatch.setattr(methodology, "_default_text", lambda: json.dumps(document))
    patch = {"settings": {"workspace_mb": {"value": 256}}}
    found = methodology.resolve(methodology.select(overrides=patch))
    methodology.check(found["document"])
    assert found["overridden"] == [
        {"path": "settings.workspace_mb.value", "from": 128, "to": 256, "by": "call"}
    ]
    values, _ = methodology.Rendering(found["document"], ARCH).case(LABEL, "NN", SMALL)
    assert values["workspace_mb"] == 256
    with pytest.raises(methodology.EvaluationError, match="workspace_mb: value must be a count"):
        methodology.check(
            methodology.resolve(
                methodology.select(overrides={"settings": {"workspace_mb": {"value": "big"}}})
            )["document"]
        )


# --- what the architecture and the problem derive --------------------------------------------


def _case(overrides=None, label=LABEL, size=SMALL, arch=ARCH, layout="NT"):
    found = methodology.resolve(methodology.select(overrides=overrides))
    methodology.check(found["document"])
    rendering = methodology.Rendering(found["document"], arch)
    values, per_case = rendering.case(label, layout, size)
    return values, per_case, rendering.derived


@pytest.mark.parametrize(
    "label, names",
    [
        ("f32->f32/f32", ["f32_r", "f32_r", "f32_r", "f32_r", "f32_r"]),
        ("f32->f32/xf32", ["f32_r", "f32_r", "f32_r", "f32_r", "xf32_r"]),
        ("f16->f16/f32", ["f16_r", "f16_r", "f16_r", "f16_r", "f32_r"]),
        ("bf16->bf16/f32", ["bf16_r", "bf16_r", "bf16_r", "bf16_r", "f32_r"]),
        ("f8->b8/f32", ["f8_r", "f8_r", "bf8_r", "bf8_r", "f32_r"]),
        ("f8xb8->f8/f32", ["f8_r", "bf8_r", "f8_r", "f8_r", "f32_r"]),
        ("f8n->b8n/f32", ["f8_fnuz_r", "f8_fnuz_r", "bf8_fnuz_r", "bf8_fnuz_r", "f32_r"]),
        ("f64->f64/f64", ["f64_r", "f64_r", "f64_r", "f64_r", "f64_r"]),
    ],
)
def test_the_bench_names_of_a_problems_types_come_from_the_table(label, names):
    values, _, _ = _case(label=label)
    assert [values[name] for name in methodology.TYPE_NAMES] == names


def test_a_type_without_a_bench_name_is_refused_not_guessed():
    with pytest.raises(methodology.EvaluationError, match="no bench name for the storage type F4"):
        _case(label="fp4->f32/f32")
    for count in ({}, {"settings": {"iterations": {"value": 3}}}):
        with pytest.raises(methodology.EvaluationError, match="a: it is not a problem type"):
            _case(count, label="a")
    named = {"settings": {"type_names": {"value": {"storage": {"F4": "f4_r"}}}}}
    values, _, _ = _case(named, label="fp4->f32/f32")
    assert values["a_type"] == "f4_r" and values["d_type"] == "f32_r"  # merged into the table


def test_the_iteration_rule_sizes_each_case_from_the_architectures_device():
    values, per_case, derived = _case()
    device = models.hardware(ARCH)
    assert derived["arch"] == ARCH and derived["device"]["hbm_gbps"] == device.hbm_gbps
    assert derived["device"]["source"].startswith(device.source)
    flops, size = 2 * 64**3, 64 * 64 * 3  # one byte per element of A, B and D
    each = max(flops / (device.peak_tflops["f8"] * 1e12), size / (device.hbm_gbps * 1e9)) * 1e6 + 6
    assert per_case == {
        "iterations": math.ceil(100_000 / each),
        "warmup_iterations": math.ceil(100_000 / each),
    }
    assert 16_000 < per_case["iterations"] <= 16_667  # the overhead bounds a tiny case
    big = {"m": 30000, "n": 30000, "k": 30000}
    assert _case(size=big)[1] == {"iterations": 1, "warmup_iterations": 1}
    batched = _case(size=dict(m=2048, n=2048, k=2048, batch=8))[1]["iterations"]
    assert batched < _case(size=dict(m=2048, n=2048, k=2048))[1]["iterations"]
    # The other recorded warm-up, and a fixed warm-up.
    fifth = {"settings": {"warmup_iterations": {"value": {"iterations_divided_by": 5}}}}
    assert _case(fifth)[1]["warmup_iterations"] == math.ceil(per_case["iterations"] / 5)
    none = {"settings": {"warmup_iterations": {"value": 0}}}
    assert _case(none)[0]["warmup_iterations"] == 0
    assert values["icache_flush"] == "" and values["gpu_timer"] == ""
    assert _case(FLUSH_ON)[0]["icache_flush"] == "--flush"


def test_a_count_or_a_device_overrides_the_rule():
    fixed = {"settings": {"iterations": {"value": 1000}}}
    values, per_case, derived = _case(fixed)
    assert per_case == {"iterations": 1000, "warmup_iterations": 1000}
    assert derived == {"arch": ARCH}  # no device limit was used
    slow = {"settings": {"iterations": {"value": {"device": {"peak_tflops": {"f8": 1.0}}}}}}
    size = {"m": 4096, "n": 4096, "k": 4096}
    _, per_case, derived = _case(slow, size=size)
    assert per_case["iterations"] < _case(size=size)[1]["iterations"]
    # One class's rate is laid over the nominal table: the other classes keep theirs.
    nominal = models.hardware(ARCH)
    assert derived["device"]["peak_tflops"] == dict(nominal.peak_tflops, f8=1.0)
    assert derived["device"]["hbm_gbps"] == nominal.hbm_gbps
    assert derived["device"]["source"].endswith("with the rule's device on top")
    assert set(derived["device"]) == {"name", "hbm_gbps", "peak_tflops", "source", "use"}
    other = _case(slow, label="f16->f16/f32", size=size)[1]["iterations"]
    assert other == _case(label="f16->f16/f32", size=size)[1]["iterations"]


def test_an_architecture_without_device_limits_needs_a_count_or_a_device():
    with pytest.raises(methodology.EvaluationError, match="no device limits for gfx0000"):
        _case(arch="gfx0000")
    assert _case({"settings": {"iterations": {"value": 30}}}, arch="gfx0000")[1]["iterations"] == 30
    for partial in ({"hbm_gbps": 100.0}, {"peak_tflops": {"f16": 8.0}}):
        given = {"settings": {"iterations": {"value": {"device": partial}}}}
        with pytest.raises(methodology.EvaluationError, match="no device limits for gfx0000"):
            _case(given, arch="gfx0000")
    device = {"hbm_gbps": 100.0, "peak_tflops": {"f16": 8.0}}
    given = {"settings": {"iterations": {"value": {"device": device}}}}
    _, per_case, derived = _case(given, arch="gfx0000")
    assert per_case["iterations"] > 1 and derived["device"]["source"] == "given with the rule"
    # Without a rate for the case's class, or a 16-bit one to derive it from, nothing is sized.
    device = {"hbm_gbps": 100.0, "peak_tflops": {"f32": 8.0}}
    given = {"settings": {"iterations": {"value": {"device": device}}}}
    with pytest.raises(methodology.EvaluationError, match="no peak rate for its type class"):
        _case(given, arch="gfx0000")


# --- the plan and the results ----------------------------------------------------------------


def test_a_plan_without_a_methodology_uses_the_default(tmp_path, monkeypatch):
    server, job, out, plan = _planned(tmp_path, monkeypatch, gates=BAR)
    document = _stored(out)
    record = document["methodology"]
    assert plan["methodology"]["source"] == record["source"] == "built-in default"
    assert record["document"] == methodology.default() and record["overridden"] == []
    assert record["base"] == dict(methodology.default_identity(), by="default")
    assert (
        record["sha256"]
        == methodology.canonical(record["document"])
        == plan["methodology"]["sha256"]
    )
    assert record["derived"]["device"]["name"] == models.hardware(ARCH).name
    assert "document" not in plan["methodology"]
    assert document["schema"] == "kintsugi.eval-plan/3"
    for entry in document["steps"]["timing"]:
        m, n, k, batch = entry["case"].split(":")[2].split("x")
        trans_a, trans_b = entry["layout"]
        count = entry["iterations"]
        assert entry["warmup_iterations"] == count >= 1
        assert entry["options"] == (
            "HIPBLASLT_TENSILE_LIBPATH={library_dir} hipblaslt-bench "
            f"-m {m} -n {n} -k {k} --batch_count {batch} --transA {trans_a} --transB {trans_b} "
            "--a_type f8_r --b_type f8_r --c_type bf8_r --d_type bf8_r --compute_type f32_r "
            "--alpha 1 --beta 0 --initialization trig_float --algo_method heuristic "
            f"--requested_solution 1 --rotating 512 --cold_iters {count} --iters {count} "
            "--print_kernel_info"
        )
    proof = document["steps"]["library_load_proof"]
    assert proof["command"] == "sha256sum -c ./libraries.sha256"
    assert set(document["steps"]) == {"timing", "library_load_proof"}  # no step tests an output


def test_overrides_reach_the_commands_and_the_plan_says_what_changed(tmp_path, monkeypatch):
    server = {"evaluation_overrides": {"settings": {"rotating_buffer": {"value": 256}}}}
    call = {"settings": {"icache_flush": {"value": True}, "iterations": {"value": 7}}}
    _, _, out, plan = _planned(tmp_path, monkeypatch, server=server, methodology_overrides=call)
    document = _stored(out)
    record = document["methodology"]
    assert plan["methodology"]["source"] == "built-in default with overrides"
    changed = [(c["path"], c["by"], c["to"]) for c in plan["methodology"]["overridden"]]
    assert changed == [
        ("settings.rotating_buffer.value", "server", 256),
        ("settings.icache_flush.value", "call", True),
        ("settings.iterations.value", "call", 7),
    ]
    assert record["overridden"] == plan["methodology"]["overridden"]
    assert [layer["by"] for layer in record["overrides"]] == ["server", "call"]
    for entry in document["steps"]["timing"]:
        assert "--rotating 256 --flush --cold_iters 7 --iters 7 " in entry["options"]
        assert "--initialization trig_float " in entry["options"]  # the rest of the default
    settings = record["document"]["settings"]
    untouched = set(settings) - {"rotating_buffer", "icache_flush", "iterations"}
    assert all(settings[name] == methodology.default()["settings"][name] for name in untouched)
    assert "device" not in record["derived"]


def test_a_replacement_is_planned_as_given_and_recorded_as_one(tmp_path, monkeypatch):
    server = {"evaluation_overrides": FLUSH_ON}
    _, _, out, plan = _planned(tmp_path, monkeypatch, server=server, methodology=replacement())
    record = _stored(out)["methodology"]
    assert plan["methodology"]["source"] == record["source"] == "replacement (call)"
    assert record["document"] == replacement() and record["base"]["by"] == "call"
    assert record["not_applied"] == plan["methodology"]["not_applied"] == ["server overrides"]
    assert all(e["options"].startswith("fakebench time ") for e in _stored(out)["steps"]["timing"])


@pytest.mark.parametrize(
    "call, words",
    [
        (
            {"methodology_overrides": {"settings": {"flush": {"value": True}}}},
            "unknown setting 'flush'",
        ),
        (
            {"methodology_overrides": {"settings": {"rotating_buffer": {"value": -5}}}},
            "rotating_buffer: value must be",
        ),
        (
            {"methodology_overrides": {"steps": {"timing": {"command": "hipblaslt-bench --fast"}}}},
            "does not bind",
        ),
        ({"methodology_overrides": FLUSH_ON, "methodology": replacement()}, "not both"),
        (
            {"methodology": {"schema": "kintsugi.eval-methodology/1"}},
            "must be a kintsugi.eval-methodology/2",
        ),
        (
            {"methodology_overrides": FLUSH_ON, "bench_help": "usage: bench\n"},
            "flags absent from the bench --help",
        ),
    ],
)
def test_a_refused_methodology_publishes_no_plan(tmp_path, monkeypatch, call, words):
    server, job, out, _ = _frozen_job(tmp_path, monkeypatch, labels=(LABEL,)), None, None, None
    server, job, out = server
    _challenge(server, job)
    with pytest.raises(InvalidArguments, match=words):
        _plan(server, job, **call)
    assert not (out / "evaluation/plan.json").exists()
    assert _plan(server, job)["methodology"]["source"] == "built-in default"


def test_a_plan_whose_methodology_record_was_edited_is_never_read(tmp_path, monkeypatch):
    server, job, out, plan = _planned(tmp_path, monkeypatch, methodology_overrides=FLUSH_ON)
    path = out / "evaluation/plan.json"
    original = path.read_text()
    edits = {
        "source": lambda record: record.update(source="built-in default"),
        "overridden": lambda record: record.update(overridden=[]),
        "value": lambda record: record["document"]["settings"]["rotating_buffer"].update(value=0),
        "overrides": lambda record: record["overrides"][0]["document"]["settings"].update(
            gpu_timer={"value": True}
        ),
        "derived": lambda record: record["derived"]["device"].update(hbm_gbps=1.0),
    }
    path.chmod(0o644)
    for name, edit in edits.items():
        document = json.loads(original)
        edit(document["methodology"])
        path.write_text(json.dumps(document, indent=1) + "\n")
        with pytest.raises(evaluation.EvaluationError, match="changed after it was issued"):
            evaluation.check_plan(out, evaluation._verified(out)[1])
        promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
        assert promotion["gates"]["plan"]["status"] == "fail", name
    path.write_text(original)
    assert evaluation.check_plan(out, evaluation._verified(out)[1])[1] == plan["plan_sha256"]
    # A plan made under another shipped default says so instead of being re-read as this one.
    shipped = methodology.default()
    shipped["settings"]["rotating_buffer"]["value"] = 1024
    monkeypatch.setattr(methodology, "_default_text", lambda: json.dumps(shipped))
    with pytest.raises(
        evaluation.EvaluationError, match="issued under default methodology version 1"
    ):
        evaluation.check_plan(out, evaluation._verified(out)[1])


def test_the_results_and_the_promotion_check_carry_the_methodology(tmp_path, monkeypatch):
    call = {"settings": {"warmup_iterations": {"value": {"iterations_divided_by": 5}}}}
    helped = _help(methodology.default())
    from kintsugi.advisor.zeroshot import attest

    traced = {"status": "ok", "traced": True, "pid": 99, "comm": "strace"}
    monkeypatch.setattr(attest, "tracer", lambda _path=None: traced)
    server, job, out, plan = _planned(
        tmp_path, monkeypatch, gates=BAR, bench_help=helped, methodology_overrides=call
    )
    assert attest.main([_trace(out, label=LABEL), "--job", str(out)]) == 0
    assert plan["flags_validated"] is True
    receipt = plan["plan_sha256"]
    recorded = _record(server, job, _write(out, _rows(out, receipt)), receipt)
    assert recorded["status"] == "complete", recorded["reasons"][:5]
    stored = fakes.load(out / "evaluation/results.json")
    assert stored["schema"] == "kintsugi.eval-results/3"
    found = stored["methodology"]
    assert found == recorded["methodology"]
    assert found["source"] == "built-in default with overrides"
    assert found["sha256"] == _stored(out)["methodology"]["sha256"]
    assert found["document"]["settings"]["warmup_iterations"]["status"] == "override"
    assert [c["path"] for c in found["overridden"]] == [
        "settings.warmup_iterations.value.iterations_divided_by"
    ]
    assert found["derived"]["device"]["hbm_gbps"] == models.hardware(ARCH).hbm_gbps
    assert "overrides" not in found and "base" not in found
    promotion = server.handlers.call("kintsugi_promotion_check", {"job_id": job["job_id"]})
    assert promotion["eligible"], promotion["blocking"]
    assert promotion["gates"]["plan"]["detail"].endswith(
        "methodology: built-in default with overrides"
    )


# --- the server, the tool and the command line -----------------------------------------------


def test_the_tool_shows_the_methodology_a_plan_would_use(tmp_path):
    server = Server(tmp_path, evaluation_overrides={"settings": {"rotating_buffer": {"value": 0}}})
    shown = server.handlers.call("kintsugi_evaluation_methodology", {})
    assert shown["source"] == "built-in default with overrides"
    assert shown["document"]["settings"]["rotating_buffer"]["value"] == 0
    assert shown["overridden"][0]["by"] == "server"
    assert shown["known"]["settings"]["gpu_timer"] == "optional"
    assert shown["known"]["settings"]["initialization"] == "required"
    assert shown["known"]["steps"] == ["timing", "library_load_proof"]
    assert shown["flags_validated"] is False and "override" in shown["statuses"]
    more = server.handlers.call(
        "kintsugi_evaluation_methodology",
        {"methodology_overrides": FLUSH_ON, "bench_help": _help(methodology.default())},
    )
    assert [c["by"] for c in more["overridden"]] == ["server", "call"] and more["flags_validated"]
    with pytest.raises(InvalidArguments, match="unknown setting 'cache'"):
        server.handlers.call(
            "kintsugi_evaluation_methodology",
            {"methodology_overrides": {"settings": {"cache": {"value": 1}}}},
        )
    with pytest.raises(InvalidArguments, match="not a known field"):
        server.handlers.call("kintsugi_evaluation_methodology", {"overrides": {}})
    from kintsugi.mcp.tools import INSTRUCTIONS, listed_tools

    assert "kintsugi_evaluation_methodology" in INSTRUCTIONS
    assert "kintsugi_evaluation_methodology" in [tool["name"] for tool in listed_tools(50)]
    replaced = server.handlers.call(
        "kintsugi_evaluation_methodology", {"methodology": replacement()}
    )
    assert replaced["source"] == "replacement (call)"
    assert replaced["not_applied"] == ["server overrides"]


def test_a_server_refuses_to_start_with_a_methodology_it_would_refuse(tmp_path, capsys):
    with pytest.raises(ValueError, match="evaluation methodology: .*unknown setting 'flush'"):
        Server(tmp_path, evaluation_overrides={"settings": {"flush": {"value": True}}})
    with pytest.raises(ValueError, match="rotating_buffer: value must be"):
        Server(tmp_path, evaluation_overrides={"settings": {"rotating_buffer": {"value": "x"}}})
    with pytest.raises(ValueError, match="must be a kintsugi.eval-methodology/2"):
        Server(tmp_path, evaluation_methodology={"schema": "other"})
    files = {"good": FLUSH_ON, "bad": {"settings": {"flush": {"value": 1}}}, "full": replacement()}
    for name, document in files.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(document))
    (tmp_path / "broken.json").write_text("{")
    options = arguments(
        [
            "--evaluation-overrides",
            str(tmp_path / "good.json"),
            "--evaluation-methodology",
            str(tmp_path / "full.json"),
        ]
    )
    assert options.evaluation_overrides == FLUSH_ON
    assert options.evaluation_methodology == replacement()
    for name, words in (
        ("bad", "unknown setting 'flush'"),
        ("broken", "JSONDecodeError"),
        ("absent", "FileNotFoundError"),
    ):
        with pytest.raises(SystemExit):
            arguments(["--evaluation-overrides", str(tmp_path / f"{name}.json")])
        assert words in capsys.readouterr().err


def test_the_environment_names_the_servers_methodology_files(tmp_path, monkeypatch):
    (tmp_path / "overrides.json").write_text(json.dumps(FLUSH_ON))
    monkeypatch.setenv("KINTSUGI_EVALUATION_OVERRIDES", str(tmp_path / "overrides.json"))
    options = arguments([])
    assert options.evaluation_overrides == FLUSH_ON and options.evaluation_methodology is None


def test_the_command_line_plans_with_the_default_and_prints_the_methodology(
    tmp_path, monkeypatch, capsys
):
    server, job, out = _frozen_job(tmp_path, monkeypatch, labels=(LABEL,))
    _challenge(server, job)
    overrides = tmp_path / "overrides.json"
    overrides.write_text(json.dumps(FLUSH_ON))
    assert evaluation.main(["methodology", "--overrides", str(overrides)]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["source"] == "built-in default with overrides"
    assert shown["document"]["settings"]["icache_flush"]["value"] is True
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"settings": {"flush": {}}}))
    assert evaluation.main(["methodology", "--overrides", str(bad)]) == 1
    assert "unknown setting 'flush'" in capsys.readouterr().err
    assert evaluation.main(["plan", str(out), "--overrides", str(overrides)]) == 0
    printed = capsys.readouterr().out
    assert "methodology: built-in default with overrides" in printed
    assert _stored(out)["methodology"]["overridden"][0]["path"] == "settings.icache_flush.value"


def test_the_default_document_is_not_shared_between_callers():
    first = methodology.default()
    first["settings"]["initialization"]["value"] = "hpl"
    assert methodology.default()["settings"]["initialization"]["value"] == "trig_float"
    found = methodology.resolve(methodology.select(overrides=copy.deepcopy(FLUSH_ON)))
    found["document"]["settings"]["rotating_buffer"]["value"] = 1
    assert methodology.resolve()["document"]["settings"]["rotating_buffer"]["value"] == 512
