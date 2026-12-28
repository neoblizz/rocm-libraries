# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Origami forecasts of ordered comparisons: five statuses, and only ``ok`` is a number."""

import re
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from tensilelite.Kintsugi.space import evidence as records
from tensilelite.Kintsugi.space.schema import identity, untyped, validate, witness_ids

from ..space import origami
from ..space.origami import Pair
from .space_cases import FIXTURE, HIPBLASLT, activated, requires_generator

BINDING = "shared/origami/edit_delta/bindings.cpp"
SCORER = "shared/origami/edit_delta/edit_delta.cpp"
BLIND_TEXT = "The model reads no field that this edit changes."


class Fake:
    """A scorer that reads ``reads`` and answers as the native module does."""

    def __init__(self, reads=(), *, times=None, raises=None, launch=None):
        self.reads = set(reads)
        self.times = times
        self.raises = raises
        self.launch = launch or {"status": "ok", "base_us": 100.0, "edit_us": 90.0}
        self.asked = []

    def reference_devices(self):
        return [{"arch": "gfx942", "kind": "nominal"}]

    def score(self, backend, arch, kind, solution, change):
        self.asked.append(("launch", change["param"], change["to"]))
        return dict(self.launch)

    def score_kernels(self, backend, arch, kind, base, trial, shape):
        self.asked.append(("kernels", shape["m"], shape["n"]))
        if self.raises is not None:
            raise self.raises
        changed = {key for key in set(base) | set(trial) if base.get(key) != trial.get(key)}
        if not changed & self.reads:
            return {"status": "unsupported", "detail": BLIND_TEXT}
        base_us, trial_us = self.times or (100.0, 100.0 + len(changed & self.reads))
        return {"status": "ok", "base_us": base_us, "edit_us": trial_us, "detail": ""}


@pytest.fixture(scope="module")
def document(tmp_path_factory):
    requires_generator()
    return activated(FIXTURE, tmp_path_factory.mktemp("origami"))


def one(document, pair, native, **options):
    made, decision = origami.score(document, [pair], native=native, **options)
    (item,) = made
    validate(records.attach(document, made))
    return item["payload"], decision


def shape_of(document, row=0):
    table = origami.Effective(document)
    _, keys = records.slot_row_keys(document["witnesses"][0])
    return table, origami._shape(table, row, keys)


def test_without_a_scorer_nothing_is_asked(document):
    payload, decision = one(document, Pair(0, 1, 0), None)
    assert payload["status"] == "not_asked" and records.forecast_text(payload) == "not asked"
    assert payload["base_us"] is payload["trial_us"] is payload["delta_pct"] is None
    assert decision == {
        "precompute": False,
        "sampled": 1,
        "shortcut": 0,
        "disagreements": [],
        "scorer_calls": 0,
        "native": False,
    }


def test_each_status_reads_as_the_design_says(document):
    every = {
        name.partition("/")[2]
        for name in origami.changed_fields(origami.Effective(document), Pair(0, 1))
    }
    ok, _ = one(document, Pair(0, 1, 0), Fake(every, times=(100.0, 94.0)))
    assert ok["status"] == "ok" and records.forecast_text(ok) == "-6.00%"
    assert untyped(ok["base_us"]) == 100.0 and untyped(ok["trial_us"]) == 94.0
    tie, _ = one(document, Pair(0, 1, 0), Fake(every, times=(50.0, 50.0)))
    assert tie["status"] == "ok" and records.forecast_text(tie) == "tie"
    blind, _ = one(document, Pair(0, 1, 0), Fake())
    assert blind["status"] == "blind"
    assert records.forecast_text(blind) == "model cannot see this change"
    error, _ = one(document, Pair(0, 1, 0), Fake(every, raises=RuntimeError("boom")))
    assert (
        error["status"] == "error" and records.forecast_text(error) == "error: RuntimeError: boom"
    )
    for payload in (blind, error):
        assert all(payload[name] is None for name in records.NUMBERS)


@pytest.mark.parametrize(
    "pair, native, reason",
    [
        # The scorer compares two kernels on one launch, or one kernel on two launches.
        (Pair(0, 1, 0, {"launch/GlobalSplitU": 2}), Fake({"MacroTile0"}), "launch-changed"),
        (Pair(0, 1, None), Fake({"MacroTile0"}), "missing-input"),
        (
            Pair(0, 0, 0, {"launch/GlobalSplitU": 2}),
            Fake(
                launch={
                    "status": "unsupported",
                    "detail": "Stock grid estimation does not read GlobalSplitU",
                }
            ),
            "split-not-read",
        ),
        (
            Pair(0, 0, 0, {"launch/WorkGroupMapping": 2}),
            Fake(
                launch={
                    "status": "unsupported",
                    "detail": "Stock estimation does not read WorkGroupMapping here",
                }
            ),
            "mapping-not-read",
        ),
        (
            Pair(0, 1, 0),
            Fake(
                {"MacroTile0"},
                raises=ValueError("logic CU count does not match the hardware profile"),
            ),
            "cu-mismatch",
        ),
        (
            Pair(0, 1, 0),
            Fake({"MacroTile0"}, raises=ValueError("unsupported hardware profile gfx000")),
            "no-hardware-profile",
        ),
    ],
)
def test_unsupported_comparisons_say_why(document, pair, native, reason):
    payload, _ = one(document, pair, native)
    assert payload["status"] == "unsupported" and payload["reason"] == reason
    assert records.forecast_text(payload)
    assert all(payload[name] is None for name in records.NUMBERS)


def test_an_architecture_without_a_profile_is_never_asked(document):
    other = deepcopy(document)
    section = other["witnesses"][0]
    context = section["context"]
    context["arch"] = "gfx90a"
    # A file of that architecture has its own context, and so its own witness identifiers.
    fields = {key: value for key, value in context.items() if key not in ("id", "target")}
    context["id"] = identity("context", fields)
    section["ids"] = witness_ids(section)
    native = Fake({"MacroTile0"})
    payload, _ = one(other, Pair(0, 1, 0), native)
    assert payload["reason"] == "no-hardware-profile" and native.asked == []


def test_a_precomputed_blind_must_agree_with_the_scorer(document):
    pairs = [Pair(0, 1, 0), Pair(1, 0, 0), Pair(0, 1, 1), Pair(1, 0, 1)]
    reads = {"solution/StreamK": True}  # no comparison here changes it
    agreeing = Fake()  # reads nothing: every answer is blind
    made, decision = origami.score(document, pairs, native=agreeing, reads=reads, sample=1)
    assert decision["precompute"] and decision["shortcut"] == 4 and decision["sampled"] == 1
    assert decision["scorer_calls"] == 1
    precomputed = [item["payload"] for item in made if item["payload"]["precomputed"]]
    assert len(precomputed) == 3 and all(payload["status"] == "blind" for payload in precomputed)
    # The scorer, asked every comparison, says the same.
    asked, _ = origami.score(document, pairs, native=Fake())
    assert [item["payload"]["status"] for item in asked] == ["blind"] * 4
    assert [item["subject"] for item in asked] == [item["subject"] for item in made]
    # A scorer that disagrees on a sampled comparison switches the shortcut off.
    disagreeing = Fake({"MacroTile0", "MacroTile1"})
    made, decision = origami.score(document, pairs, native=disagreeing, reads=reads, sample=1)
    assert not decision["precompute"] and decision["disagreements"]
    assert decision["scorer_calls"] == 4
    assert not any(item["payload"]["precomputed"] for item in made)
    # A launch change is never precomputed: model_reads is about kernel fields.
    launch = [Pair(0, 0, 0, {"launch/GlobalSplitU": 2})]
    _, decision = origami.score(document, launch, native=agreeing, reads=reads)
    assert decision["shortcut"] == 0


def test_every_model_input_has_a_catalog_field(document):
    """A key the scorer reads with no catalog field could change without the space seeing it."""
    names = {(field["namespace"], field["name"]) for field in document["catalog"]["fields"]}
    for source, key, _ in origami.MODEL_INPUTS:
        spaces = origami.KERNEL_NAMESPACES if source == "solution" else origami.TYPE_NAMESPACES
        assert any((space, key) in names for space in spaces), f"{source}[{key!r}]"


def test_perturbing_each_field_records_what_the_mirror_reads(document):
    table, shape = shape_of(document)
    values = table.values(0)
    reads = origami.model_reads(values, shape, "gfx942")
    _, _, used = origami.inputs(values)
    assert sorted(reads) == used  # every field the inputs are built from is perturbed once
    keys = {key for _, key, _ in origami.MODEL_INPUTS} - set(origami.IDENTITY) - set(origami.CHECKS)
    read = {name.partition("/")[2] for name, found in reads.items() if found}
    assert read <= keys
    # Every model input the witness binds is read, except an occupancy below one, which
    # the scorer reads as one whatever it is.
    bound = {name.partition("/")[2] for name in used} & keys
    assert bound - read <= {"CUOccupancy"} and {"MacroTile0", "DepthU", "GlobalSplitU"} <= read
    assert not reads["record/SolutionIndex"]
    record = origami.reads_record(document, reads, producer="mirror")
    validate(records.attach(document, [record]))


def binding_source(path=BINDING):
    checkout = HIPBLASLT.parents[1] / path
    if checkout.is_file():
        return checkout.read_text()
    try:
        shown = subprocess.run(
            ["git", "show", f"HEAD:{path}"], cwd=HIPBLASLT, capture_output=True, timeout=60
        )
    except (OSError, subprocess.SubprocessError):
        shown = None
    if shown is None or shown.returncode:
        pytest.skip(f"requires the Origami source {path}")
    return shown.stdout.decode()


def test_the_mirror_reads_what_the_binding_reads(document):
    source = binding_source()
    assert origami.manifest(source) == {(source, key) for source, key, _ in origami.MODEL_INPUTS}
    assert origami.unknown_keys(source, document["catalog"]) == []
    # A key the binding reads with no catalog field fails the check.
    extra = source.replace('solution["DepthU"]', 'solution["DepthU"] + solution["NoSuchKey"]', 1)
    assert origami.unknown_keys(extra, document["catalog"]) == ["NoSuchKey"]
    # Formatting and namespaces do not hide a read.
    for written in (
        'field( solution, "NoSuchKey")',
        'field (solution ,\n      "NoSuchKey", 1)',
        'detail::field(solution, "NoSuchKey")',
        'solution [ "NoSuchKey" ]',
    ):
        extra = source.replace('solution["DepthU"]', f'solution["DepthU"] + {written}', 1)
        assert origami.unknown_keys(extra, document["catalog"]) == ["NoSuchKey"], written
    # A qualified or spaced header is still found; a missing function is an error.
    spaced = source.replace("problem_t make_problem(", "problem_t  ::make_problem (", 1)
    assert origami.manifest(spaced) == origami.manifest(source)
    with pytest.raises(ValueError, match="make_config"):
        origami.manifest(source.replace("make_config", "build_config"))


# Every unsupported answer of the native scorer, read from its source.
def scorer_messages():
    messages = set()
    for path in (SCORER, BINDING):
        text = binding_source(path)
        literal = r'"((?:[^"\\]|\\.)*)"'
        joined = rf"{literal}(?:\s*{literal})*"
        patterns = (
            rf"invalid_argument\(\s*({joined})\s*\)",
            rf"value_error\(\s*({joined})\s*\)",
            rf"status_t::unsupported,\s*({joined})\s*\}}",
            rf"return\s+({joined})\s*;",
        )
        for pattern in patterns:
            for match in re.finditer(pattern, text):
                messages.add("".join(re.findall(literal, match.group(1))))
    # The selection filter's refusals are the host's names for them, not scorer answers.
    listed = binding_source(BINDING)
    listed = listed[listed.index("selection_tokens[]") :]
    names = set(re.findall(r'"(\w+)"', listed[: listed.index("};")]))
    assert "GlobalAccumulation" in names
    return {m for m in messages if m not in names and not m.startswith("?")}


# The native words that name no reason more specific than "the scorer could not score it".
GENERIC = {
    "unknown backend",  # a backend name the module does not register
    "backend rejected the launch",  # the model returned an unusable time
    "Formocast rejected the launch",  # the simulation's own rejection, with no cause
}


def test_every_native_answer_normalizes_to_a_specific_reason():
    messages = scorer_messages()
    assert "grid exceeds the scorer's workgroup limit" in messages
    for message in messages:
        status, reason = origami.normalize("unsupported", message)
        if message in GENERIC:
            assert (status, reason) == ("unsupported", "scorer"), message
        else:
            assert reason != "scorer" or status == "blind", message
    expected = {
        "grid exceeds the scorer's workgroup limit": ("unsupported", "grid-limits"),
        "expected a valid, unclustered TensileLite grid kernel": ("unsupported", "grid-limits"),
        "The model reads no field that this edit changes.": ("blind", None),
        "expected the same launch for both kernels": ("unsupported", "launch-changed"),
        "logic CU count does not match the hardware profile": ("unsupported", "cu-mismatch"),
        "invalid or unsupported hardware profile": ("unsupported", "no-hardware-profile"),
        "unsupported matrix instruction": ("unsupported", origami.INVALID_INPUT),
    }
    for message, answer in expected.items():
        assert message in messages and origami.normalize("unsupported", message) == answer
    # A profile refusal names its architecture and cause after a fixed prefix.
    prefix = "unsupported hardware profile: "
    assert prefix in binding_source()
    for cause in ("no device record for gfx90a: pass one", "the device record has no kind"):
        assert origami.normalize("unsupported", prefix + cause) == (
            "unsupported",
            "no-hardware-profile",
        )
    split = next(message for message in messages if "does not read GlobalSplitU" in message)
    assert origami.normalize("unsupported", split) == ("unsupported", "split-not-read")
    mapping = next(message for message in messages if "does not read WorkGroupMapping" in message)
    assert origami.normalize("unsupported", mapping) == ("unsupported", "mapping-not-read")
    # Legacy statuses: ok and error stand, anything else is read from its words.
    assert origami.normalize("ok", "anything") == ("ok", None)
    assert origami.normalize("error", "grid exceeds the scorer's workgroup limit") == (
        "error",
        None,
    )
    assert origami.normalize(None, None) == ("unsupported", "scorer")
    assert origami.normalize("skipped", "expected TensileLite kernels") == (
        "unsupported",
        "grid-limits",
    )


def test_a_native_grid_limit_is_reported_as_one(document):
    native = Fake({"MacroTile0"}, raises=ValueError("grid exceeds the scorer's workgroup limit"))
    payload, _ = one(document, Pair(0, 1, 0), native)
    assert payload["status"] == "unsupported" and payload["reason"] == "grid-limits"


def test_data_type_codes_match_the_generator():
    enum = pytest.importorskip("rocisa.enum", reason="requires the TensileLite rocisa module")
    for name, code in origami.DATA_TYPES.items():
        assert int(getattr(enum.DataTypeEnum, name).value) == code, name
    # Every type of TensileLite's table has a code here: the 4- and 6-bit ones, and the MX
    # scale types the scorer refuses by name.
    header = HIPBLASLT / "tensilelite" / "rocisa" / "rocisa" / "include" / "enum.hpp"
    body = header.read_text()
    body = body[body.index("enum class DataType") :]
    named = [item.strip() for item in body[body.index("{") + 1 : body.index("}")].split(",")]
    named = [item for item in named if item and item != "Count" and not item.startswith("None")]
    assert list(origami.DATA_TYPES.items()) == [(name, code) for code, name in enumerate(named)]


def test_narrow_types_and_mx_blocks_reach_the_scorer_inputs(document):
    table, _ = shape_of(document)
    values = dict(table.values(0))
    values.update(
        {
            "problem/DataTypeA": "Float4",
            "problem/DataTypeB": "BFloat6",
            "problem/MXBlockA": 32,
            "problem/MXBlockB": 16,
        }
    )
    _, kind, _ = origami.inputs(values)
    assert (kind["DataTypeA"], kind["DataTypeB"]) == (21, 20)
    assert (kind["MXBlockA"], kind["MXBlockB"]) == (32, 16)
    assert {("type", "MXBlockA", False), ("type", "MXBlockB", False)} <= set(origami.MODEL_INPUTS)
    native = origami.locate()
    if native is None or not hasattr(native, "data_types"):
        pytest.skip("requires the native Origami scorer beside origami-score")
    assert {row["name"]: row["id"] for row in native.data_types()} == origami.DATA_TYPES


def test_the_live_scorer_agrees_with_the_mirror(document):
    native = origami.locate()
    if native is None:
        pytest.skip("requires the native Origami scorer beside origami-score")
    table, shape = shape_of(document)
    values = table.values(0)
    units = document["witnesses"][0]["context"].get("cu_count")
    control = origami.native_control(native, values, shape, "gfx942", cu_count=units)
    if control is not None:
        with pytest.raises(ValueError, match="control"):
            origami.model_reads(values, shape, "gfx942", native=native, cu_count=units)
    else:
        found = origami.model_reads(values, shape, "gfx942", native=native, cu_count=units)
        mirror = origami.model_reads(values, shape, "gfx942", cu_count=units)
        known = {name: read for name, read in found.items() if read is not None}
        assert known == {name: mirror[name] for name in known}
        assert not any(found.get(f"solution/{key}") for key in ("LdsPadA", "ScheduleIterAlg"))
    payload, _ = one(document, Pair(0, 0, 0, {"launch/GlobalSplitU": 2}), native)
    # Whether the stock estimate reads GlobalSplitU depends on the kernel; it says so if not.
    assert payload["status"] == "ok" or payload["reason"] == "split-not-read"
    assert (payload["status"] == "ok") == (payload["delta_pct"] is not None)
    payload, _ = one(document, Pair(0, 1, 0), native)
    assert payload["status"] in records.STATUSES


def fake_module(directory, *names):
    directory.mkdir(parents=True, exist_ok=True)
    body = "".join(f"def {name}(*args):\n    return {{'status': 'error'}}\n" for name in names)
    (directory / f"{origami.MODULE}.py").write_text(body or "VALUE = 1\n")
    return directory


def test_the_scorer_is_located_by_directory_only(tmp_path, monkeypatch):
    monkeypatch.delenv("KINTSUGI_SCORER", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    path = list(sys.path)
    # An empty directory has no scorer, and nothing else is imported in its place.
    (tmp_path / "empty").mkdir()
    assert origami.locate(tmp_path / "empty") is None
    # A module of another version, without score_kernels, is an error, not a scorer.
    old = fake_module(tmp_path / "old", "score")
    with pytest.raises(ValueError, match="score_kernels"):
        origami.locate(old)
    # Two compatible modules: each is loaded from exactly the directory asked for.
    for name in ("first", "second"):
        directory = fake_module(tmp_path / name, "score", "score_kernels")
        native = origami.locate(directory)
        assert Path(native.__file__).resolve().parent == directory.resolve()
    assert sys.path == path and origami.MODULE not in sys.modules
    # Beside origami-score when no directory is given.
    beside = fake_module(tmp_path / "bin", "score", "score_kernels")
    (beside / "origami-score").write_text("")
    monkeypatch.setenv("KINTSUGI_SCORER", str(beside / "origami-score"))
    assert Path(origami.locate().__file__).resolve().parent == beside.resolve()


class Control(Fake):
    """A scorer that refuses every comparison of this kernel, the control included."""

    def score_kernels(self, backend, arch, kind, base, trial, shape):
        self.asked.append(("kernels", shape["m"], shape["n"]))
        raise ValueError("logic CU count does not match the hardware profile")


class Picky(Fake):
    """Answers the control, then rejects or refuses some perturbed values."""

    def __init__(self, reads=(), *, rejects=(), refuses=()):
        super().__init__(reads)
        self.rejects, self.refuses = set(rejects), set(refuses)

    def score_kernels(self, backend, arch, kind, base, trial, shape):
        changed = {key for key in set(base) | set(trial) if base.get(key) != trial.get(key)}
        if changed & self.rejects:
            raise RuntimeError("the binding could not convert the value")
        if changed & self.refuses:
            return {"status": "unsupported", "detail": "unsupported matrix instruction"}
        return super().score_kernels(backend, arch, kind, base, trial, shape)


def test_model_reads_needs_a_working_control(document):
    table, shape = shape_of(document)
    values = table.values(0)
    # A scorer that refuses the kernel itself says nothing about what it reads.
    refusing = Control({"MacroTile0"})
    reason = origami.native_control(refusing, values, shape, "gfx942")
    assert reason and "CU count" in reason
    with pytest.raises(ValueError, match="control comparison failed"):
        origami.model_reads(values, shape, "gfx942", native=refusing)
    assert len(refusing.asked) == 2  # two controls, and nothing was perturbed
    unsupported = Fake({"MacroTile0"}, raises=ValueError("unsupported hardware profile gfx1250"))
    with pytest.raises(ValueError):
        origami.model_reads(values, shape, "gfx1250", native=unsupported)
    # With a working control, only a number is a read; a refusal or a failure is unknown.
    picky = Picky({"MacroTile0"}, rejects={"DepthU"}, refuses={"MatrixInstruction"})
    assert origami.native_control(picky, values, shape, "gfx942") is None
    reads = origami.model_reads(values, shape, "gfx942", native=picky)
    assert reads["derived/MacroTile0"] is True
    assert reads["solution/DepthU"] is None and reads["solution/MatrixInstruction"] is None
    assert reads["solution/LdsPadA"] is False and reads.get("solution/ScheduleIterAlg") is not True
    assert {read for read in reads.values()} <= {True, False, None}
    # The mirror never reads what the binding does not.
    mirror = origami.model_reads(values, shape, "gfx942")
    assert mirror["solution/LdsPadA"] is False and not mirror.get("solution/ScheduleIterAlg")
    record = origami.reads_record(document, reads, producer="native")
    assert record["payload"]["unknown"] == sorted(
        name for name, read in reads.items() if read is None
    )
    assert record["payload"]["reads"]["solution/DepthU"] is None


def test_an_ineligible_comparison_is_never_precomputed(document):
    reads = {"solution/StreamK": True}  # no comparison here changes it
    pairs = [Pair(0, 1, 0), Pair(0, 1, None)]
    made, decision = origami.score(document, pairs, native=Fake(), reads=reads, sample=1)
    assert decision["shortcut"] == 1 and decision["precompute"]
    payloads = {item["subject"]["base"]["row"]: item["payload"] for item in made}
    assert payloads[0]["status"] == "blind"
    assert payloads[None]["status"] == "unsupported"
    assert payloads[None]["reason"] == "missing-input" and not payloads[None]["precomputed"]
    # Without a verified sample there is no shortcut at all.
    many = [Pair(0, 1, 0), Pair(1, 0, 0), Pair(0, 1, 1)]
    made, decision = origami.score(document, many, native=Fake(), reads=reads, sample=0)
    assert not decision["precompute"] and decision["shortcut"] == 0
    assert not any(item["payload"]["precomputed"] for item in made)
    # A manifest measured on another section is not used here.
    _, decision = origami.score(
        document, many, native=Fake(), reads=reads, reads_section=1, sample=1
    )
    assert decision["shortcut"] == 0 and not decision["precompute"]


def test_rows_are_checked_before_anything_is_scored(document):
    rows = len(records.slot_row_keys(document["witnesses"][0])[0])
    native = Fake({"MacroTile0"})
    with pytest.raises(ValueError, match=f"no exact row {rows}"):
        origami.score(document, [Pair(0, 1, rows)], native=native)
    with pytest.raises(ValueError, match="no slot 9"):
        origami.score(document, [Pair(0, 9, 0)], native=native)
    assert native.asked == []
    assert origami.first_row(document, 0) == 0
    assert origami.first_row(document, 1) == 1
    other = deepcopy(document)
    rows_of = other["witnesses"][0]
    assert origami.first_row(other, rows_of["slots"] + 5) is None
