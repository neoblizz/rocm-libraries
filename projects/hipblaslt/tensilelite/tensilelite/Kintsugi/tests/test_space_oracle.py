# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The oracle behind the space: bypassed checks are never legal, and every verdict has a scope."""

import contextlib
import io
import json
from collections import Counter
from itertools import product
from pathlib import Path

import pytest

from .. import evaluate_edit, plan_structure
from ..legality import UnsupportedIncumbent, bypass_reason, require_checked
from ..logic_loader import _load_with_metadata
from ..space.activate import _plain, activation
from ..space.catalog import build_catalog, generator_fingerprint
from ..space.probe import default_probes, evaluate, values_in_use
from ..space.query import decoded
from ..space.schema import (
    REQUEST_STATES,
    SCOPES,
    classify,
    content_hash,
    typed,
    value_key,
    witness_rows,
)
from ..structure import _Incumbent, _Library, stored_solutions
from .space_cases import FIXTURES, HHS, SHIPPED_SAMPLES, golden, shipped

ARCHITECTURES = ("gfx942", "gfx950", "gfx1201")
NO_REJECT = "NoReject suppresses the candidate's legality checks"
STALE = (
    "The golden {name} was recorded with generator {recorded}, and the generator's sources "
    "have changed since. A golden certifies one generator: run the suite once with "
    "KINTSUGI_UPDATE_GOLDENS=1, review the difference and commit the new golden. This is "
    "generator "
)
HANDWRITTEN = "Handwritten kernels bypass assignDerivedParameters"


def incumbent_of(path: Path, slot: int = 0) -> _Incumbent:
    logic, _, _ = _load_with_metadata(path)
    entries, defaults, _ = stored_solutions(path)
    library = _Library(path, logic.solutions)
    return _Incumbent(library, logic.solutions[slot], slot, entries[slot], defaults)


def ask(incumbent, edits: dict) -> dict:
    """The two answers of one request, as states: ``fixed``, ``released`` and its ``closure``.

    ``fixed`` is the state of the request exactly as pinned. ``released`` is set only
    when that request was refused and the generator then answered the request with
    the companions in ``closure`` chosen again; that is the answer to another request,
    so it never replaces the fixed one. Nothing raised here is a refusal.
    """
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            answer = incumbent.answer(edits)
    except (Exception, SystemExit) as error:
        return {"fixed": classify(error=error), "released": None, "closure": {}}
    released = answer.released
    return {
        "fixed": classify(answer.fixed),
        "released": classify(released) if released is not None else None,
        "closure": (
            {key: typed(pair) for key, pair in released["closure"].items()} if released else {}
        ),
    }


def answers(state: str, verdict: dict | None) -> dict:
    """The two answers of ``ask``, read back from a request's final state and verdict."""
    if verdict is None or verdict.get("mode") != "released":
        return {"fixed": state, "released": None, "closure": {}}
    pinned = {"legal": False, "reject_reasons": verdict["pinned_reject_reasons"]}
    return {
        "fixed": classify(pinned),
        "released": state,
        "closure": {key: typed(pair) for key, pair in verdict["closure"].items()},
    }


def star(catalog: dict, incumbent, *, in_use: dict | None = None) -> dict:
    """Ask every default probe of one kernel and count the states.

    A probe's state is its fixed answer: the value changed and every other input held.
    The counts sum to the size of the probe set. ``released`` lists the probes refused
    that way and accepted once the generator chose their companions again. ``sha256``
    covers every probe with its state and the released list, so two runs agree only if
    each request ended the same way.
    """
    results, released = [], []
    for name, value in default_probes(catalog, incumbent, in_use=in_use):
        answer = ask(incumbent, {name: value})
        results.append([name, typed(value), answer["fixed"]])
        if answer["released"] == "accepted":
            released.append([name, typed(value)])
    counts = Counter(state for _, _, state in results)
    return {
        "probes": len(results),
        "classes": {state: counts.get(state, 0) for state in REQUEST_STATES if state != "unprobed"},
        "sha256": content_hash({"results": results, "released": released}),
        "results": results,
        "released": released,
    }


def slice_answers(incumbent, axes: dict[str, list]) -> list[dict]:
    """Every combination of the axes' values, asked as one request each with every axis pinned.

    A value equal to the kernel's own is pinned like any other, so the generator never
    releases an axis to accept a combination. Each cell holds the pinned values and the
    two answers of ``ask``.
    """
    names = list(axes)
    cells = []
    for combination in product(*(axes[name] for name in names)):
        answer = ask(incumbent, dict(zip(names, combination)))
        cells.append({"values": [typed(value) for value in combination], **answer})
    return cells


def slice_states(incumbent, axes: dict[str, list]) -> list[list]:
    """An exact table: the fixed answer of every combination of the axes' values.

    A combination the generator accepts only by changing a companion outside the axes
    is not accepted here: the table is exact for the pins it names.
    """
    return [[*cell["values"], cell["fixed"]] for cell in slice_answers(incumbent, axes)]


@pytest.fixture(scope="module")
def incumbent(logic_file):
    return incumbent_of(logic_file)


@pytest.fixture(scope="module")
def stars():
    """The default star of each fixture, twice: with the values its file's witnesses use."""
    found = {}
    for arch in ARCHITECTURES:
        kernel = incumbent_of(FIXTURES / f"{arch}.yaml")
        catalog = build_catalog(arch)
        section = activation(FIXTURES / f"{arch}.yaml").document["witnesses"][0]
        IN_USE[arch] = values_in_use(catalog, section, decoded)
        used = IN_USE[arch]
        found[arch] = (
            catalog,
            kernel,
            star(catalog, kernel, in_use=used),
            star(catalog, kernel, in_use=used),
        )
    return found


# Per fixture: the values of large domains its witnesses use, which the default star asks.
IN_USE: dict = {}


def test_a_candidate_carrying_noreject_is_never_certified(incumbent):
    """PrefetchGlobalRead 3 needs 148,992 of 65,536 LDS bytes; NoReject hid that refusal."""
    alone = incumbent.evaluate({"PrefetchGlobalRead": 3})
    assert not alone["legal"] and classify(alone) == "refused"
    assert alone["reject_reasons"] == ["Kernel Uses 148992 > 65536 bytes of LDS"]

    for edits in ({"PrefetchGlobalRead": 3, "NoReject": True}, {"NoReject": True}):
        verdict = incumbent.evaluate(edits)
        assert verdict["legal"] is False, edits
        assert verdict["indeterminate"] == NO_REJECT and verdict["reject_reasons"] == [NO_REJECT]
        assert verdict["changes"] == {} and verdict["kernel_changed"] is None
        assert classify(verdict) == "indeterminate"
    # Setting the flag to the value it already has is an ordinary request.
    assert classify(incumbent.evaluate({"NoReject": False, "DepthU": 32})) == "accepted"


def test_a_handwritten_candidate_is_indeterminate(incumbent):
    for edits in (
        {"CustomKernelName": "handwritten"},
        {"CustomKernel": {"name": "handwritten"}, "DepthU": 32},
    ):
        verdict = incumbent.evaluate(edits)
        assert not verdict["legal"] and verdict["indeterminate"] == HANDWRITTEN
        assert classify(verdict) == "indeterminate"


def test_every_verdict_names_its_scope(incumbent):
    requests = (
        {"DepthU": 32},  # accepted
        {"PrefetchGlobalRead": 3},  # refused
        {"1LDSBuffer": -1},  # normalized
        {"NoReject": True},  # indeterminate
        {"MIWaveTile": [2, 8]},  # accepted once companions are released
    )
    states = []
    for edits in requests:
        verdict = incumbent.evaluate(edits)
        assert verdict["scope"] == "isolated" and verdict["scope"] in SCOPES
        states.append(classify(verdict))
    assert states[:4] == ["accepted", "refused", "normalized", "indeterminate"]


def test_bypass_reason_reads_stored_fields_and_solutions(incumbents):
    assert bypass_reason({}) is None and bypass_reason({"NoReject": False}) is None
    assert bypass_reason({"NoReject": True}, "candidate") == NO_REJECT
    assert bypass_reason({"CustomKernelName": "k"}) == HANDWRITTEN
    assert bypass_reason({"CustomKernel": {"name": "k"}}) == HANDWRITTEN
    assert bypass_reason({"CustomKernel": {"name": "k", "generated": True}}) is None
    require_checked(incumbents[0])
    state = incumbents[0].getAttributes()
    previous = state.get("CustomKernelName")
    state["CustomKernelName"] = "handwritten"
    try:
        with pytest.raises(UnsupportedIncumbent, match="Handwritten"):
            require_checked(incumbents[0])
    finally:
        state["CustomKernelName"] = previous


def test_planner_documents_keep_their_fields(logic_file):
    """``kintsugi.structure/1`` and the edit verdict gain no scope or indeterminate field."""
    plan = plan_structure(logic_file)
    for solution in plan["solutions"]:
        for parameter in solution["parameters"]:
            for candidate in parameter["candidates"]:
                assert "scope" not in candidate and "indeterminate" not in candidate
    verdict = evaluate_edit(logic_file, 0, {"DepthU": 32})
    assert verdict["legal"] and "scope" not in verdict and "indeterminate" not in verdict


def test_default_probes_exclude_bypass_and_diagnostic_values(stars):
    for arch, (catalog, kernel, _, _) in stars.items():
        probes = default_probes(catalog, kernel, in_use=IN_USE[arch])
        names = {name for name, _ in probes}
        fields = {
            field["name"]: field for field in catalog["fields"] if field["namespace"] == "solution"
        }
        assert "NoReject" not in names, arch
        diagnostic = {name for name, field in fields.items() if "diagnostic" in field["facets"]}
        assert {
            "DebugStreamK",
            "DebugPersistentKernelLoopForever",
            "DebugDisableInstrMask",
        } <= diagnostic
        assert not names & diagnostic  # the fixtures hold the neutral value of each
        assert len(probes) == len({(name, repr(value)) for name, value in probes})
        state = kernel.base.getAttributes()
        held = {name: value_key(typed(_plain(state[name]))) for name in names if name in state}
        assert all(value_key(typed(value)) != held[name] for name, value in probes)
        # The 25-entry annotation table is not an allow-list: string-valued and
        # unannotated parameters are probed like any other.
        assert {"GlobalSplitUAlgorithm", "ScheduleIterAlg", "KernelLanguage"} & names
        assert len(names) > 100


def test_a_diagnostic_field_is_probed_only_back_to_its_neutral_value(stars):
    catalog, kernel, _, _ = stars["gfx942"]
    state = kernel.base.getAttributes()
    previous = state["DebugStreamK"]
    field = next(field for field in catalog["fields"] if field["id"] == "solution/DebugStreamK")
    neutral = field["default"]
    active = next(
        value for value in field["domain"]["values"] if value_key(value) != value_key(neutral)
    )
    state["DebugStreamK"] = active
    try:
        probes = [
            value for name, value in default_probes(catalog, kernel) if name == "DebugStreamK"
        ]
    finally:
        state["DebugStreamK"] = previous
    assert probes == [neutral]


def test_star_classes_are_stable_and_sum_to_the_probe_set(stars):
    current = {"generator": generator_fingerprint(), "fixtures": {}}
    for arch, (catalog, kernel, first, second) in stars.items():
        assert first["results"] == second["results"], arch
        assert first["classes"] == second["classes"] and first["sha256"] == second["sha256"]
        assert (
            sum(first["classes"].values())
            == first["probes"]
            == len(default_probes(catalog, kernel, in_use=IN_USE[arch]))
        )
        assert set(first["classes"]) == set(REQUEST_STATES) - {"unprobed"}
        assert first["classes"]["accepted"] and first["classes"]["refused"]
        current["fixtures"][arch] = {
            "probes": first["probes"],
            "classes": first["classes"],
            "released": len(first["released"]),
            "sha256": first["sha256"],
        }
    recorded = golden("space_star_classes.json", current)
    assert recorded["generator"] == current["generator"], (
        STALE.format(name="space_star_classes.json", recorded=recorded["generator"][:12])
        + current["generator"][:12]
    )
    assert current["fixtures"] == recorded["fixtures"], (
        "The default star of a fixture changed. The golden was recorded with generator "
        f"{recorded['generator'][:12]}; this is {current['generator'][:12]}. If the generator "
        "changed on purpose, set KINTSUGI_UPDATE_GOLDENS=1 and commit the new golden."
    )


def test_no_default_probe_is_certified_through_a_bypass(stars):
    for arch, (_, kernel, first, _) in stars.items():
        for name, value, state in first["results"]:
            assert name != "NoReject" and state in REQUEST_STATES
    catalog, kernel, _, _ = stars["gfx942"]
    state, verdict, error = evaluate(kernel, {"NoReject": True})
    assert state == "indeterminate" and error is None and verdict["scope"] == "isolated"


def test_an_exception_is_indeterminate_not_refused(stars, monkeypatch):
    _, kernel, _, _ = stars["gfx942"]

    def fail(edits):
        raise RuntimeError("the compiler is missing")

    monkeypatch.setattr(kernel, "evaluate", fail)
    state, verdict, error = evaluate(kernel, {"DepthU": 32})
    assert state == "indeterminate" and verdict is None and "compiler is missing" in error


def test_depth_by_lds_buffer_slice(incumbent):
    """DepthU 64 with one LDS buffer is stored; DepthU 64 without it is refused; 32 fits."""
    depths, buffers = [8, 16, 32, 64, 128, 256], [-1, 0, 1]
    table = slice_states(incumbent, {"DepthU": depths, "1LDSBuffer": buffers})
    assert len(table) == len(depths) * len(buffers)
    cells = {(depth, buffer): state for depth, buffer, state in table}
    assert cells[(64, 1)] == "accepted"  # the stored kernel itself
    assert cells[(64, 0)] == "refused" and cells[(32, 0)] == "accepted"
    assert cells[(32, 1)] == "accepted" and cells[(128, 1)] == "refused"
    assert cells[(64, -1)] == "normalized"  # the automatic value resolves to 1
    # The fixed answer is the LDS refusal. The released one is another request: the
    # generator accepts one LDS buffer only after choosing a smaller depth again.
    answer = incumbent.answer({"1LDSBuffer": 0})
    assert answer.fixed["reject_reasons"] == ["Kernel Uses 99328 > 65536 bytes of LDS"]
    assert answer.released["legal"] and answer.released["closure"] == {"DepthU": [64, 32]}
    assert classify(answer.fixed) == "refused" and answer.final() is answer.released
    assert Counter(cells.values()) == Counter(state for _, _, state in table)
    current = {"generator": generator_fingerprint(), "table": table}
    recorded = golden("space_slice_depth_lds.json", current)
    assert recorded["generator"] == current["generator"], (
        STALE.format(name="space_slice_depth_lds.json", recorded=recorded["generator"][:12])
        + current["generator"][:12]
    )
    assert table == recorded["table"]
    assert table == slice_states(incumbent, {"DepthU": depths, "1LDSBuffer": buffers})


def test_the_pair_one_kernel_refuses_is_stored_by_another_file():
    """A pairwise edge would have to lie: shipped kernels hold (DepthU 64, 1LDSBuffer 0)."""
    from ..space.activate import activate

    rows = witness_rows(activate(shipped(HHS))["witnesses"][0])
    assert len(rows) == 82
    pair = [
        row
        for row in rows
        if row["effective"]["solution/DepthU"] == "64"
        and row["effective"]["solution/1LDSBuffer"] == "0"
    ]
    assert len(pair) == 10 and all(row["state"] == "accepted" for row in pair)


def test_a_golden_recorded_by_another_generator_fails(incumbent, monkeypatch, tmp_path):
    """A changed generator fails the golden on its fingerprint alone, with its results equal."""
    from . import space_cases
    from . import test_space_oracle as module

    name = "space_slice_depth_lds.json"
    text = (space_cases.GOLDENS / name).read_text(encoding="utf-8")
    assert json.loads(text)["generator"] == generator_fingerprint()
    (tmp_path / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr(space_cases, "GOLDENS", tmp_path)
    monkeypatch.delenv(space_cases.UPDATE, raising=False)
    test_depth_by_lds_buffer_slice(incumbent)  # the copy passes with this generator
    monkeypatch.setattr(module, "generator_fingerprint", lambda: "0" * 64)
    with pytest.raises(AssertionError, match="KINTSUGI_UPDATE_GOLDENS=1"):
        test_depth_by_lds_buffer_slice(incumbent)


@pytest.mark.parametrize("edit", [{"BufferLoad": 1}, {"PrefetchGlobalRead": True}])
def test_a_request_of_the_wrong_type_is_never_certified(incumbent, edit):
    """True is not 1. Library creation is fatal on a type mismatch, so the oracle refuses it."""
    (name,) = edit
    state = incumbent.base.getAttributes()
    assert type(state[name]) is not type(edit[name])
    verdict = incumbent.evaluate(edit)
    assert verdict["legal"] is False and verdict["changes"] == {}
    assert classify(verdict) == "refused" and verdict["indeterminate"] is None
    (reason,) = verdict["reject_reasons"]
    assert name in reason and "expects" in reason
    # The value of the right type is an ordinary request.
    typed_value = bool(edit[name]) if type(state[name]) is bool else 1
    assert classify(incumbent.evaluate({name: typed_value})) in ("accepted", "refused")
    assert "expects" not in str(incumbent.evaluate({name: typed_value})["reject_reasons"])
    # The planner's command refuses the value before it asks: by name or by typed value.
    with pytest.raises(ValueError, match="not a registered|not a structural parameter"):
        evaluate_edit(FIXTURES / "gfx942.yaml", 0, edit)


def test_a_pin_is_kept_only_with_typed_equality():
    from ..structure import _same

    assert _same(1, 1) and _same([2, 8], (2, 8)) and _same({"a": [1]}, {"a": [1]})
    assert not _same(True, 1) and not _same(1, 1.0) and not _same(0, False)
    assert not _same([1, 2], [True, 2]) and not _same([[1]], [[True]])
    assert not _same({"a": 1}, {"a": True}) and not _same([1], [1, 1])


def test_a_slice_pins_every_axis_and_keeps_fixed_apart_from_released(incumbent):
    """MIWaveTile [2, 8] is accepted only by releasing VectorWidthA from 4 to 2."""
    state = incumbent.base.getAttributes()
    assert state["VectorWidthA"] == 4 and list(state["MIWaveTile"]) == [4, 8]
    alone = incumbent.evaluate({"MIWaveTile": [2, 8]})
    assert alone["legal"] and alone["mode"] == "released"
    assert alone["closure"]["VectorWidthA"] == [4, 2]
    pinned = incumbent.evaluate({"MIWaveTile": [2, 8], "VectorWidthA": 4})
    assert not pinned["legal"] and pinned["mode"] == "fixed" and classify(pinned) == "refused"
    assert pinned["reject_reasons"] == alone["pinned_reject_reasons"]

    # The joint assignment the oracle refuses is refused in the slice: 4 is the kernel's
    # own VectorWidthA, and it is pinned like any other value.
    table = slice_states(incumbent, {"MIWaveTile": [[2, 8], [4, 8]], "VectorWidthA": [4, 2]})
    cells = {(tuple(tile), width): state for tile, width, state in table}
    assert cells[((2, 8), 4)] == "refused"
    assert cells[((4, 8), 4)] == "accepted"  # the stored kernel itself
    for tile, width, state in table:
        verdict = incumbent.evaluate({"MIWaveTile": tile, "VectorWidthA": width})
        assert state == answers(classify(verdict), verdict)["fixed"], (tile, width)

    # One axis: the fixed answer is a refusal; the released one is kept beside it.
    (cell,) = slice_answers(incumbent, {"MIWaveTile": [[2, 8]]})
    assert cell["fixed"] == "refused" and cell["released"] == "accepted"
    assert cell["closure"]["VectorWidthA"] == [4, 2]
    assert slice_states(incumbent, {"MIWaveTile": [[2, 8]]}) == [[[2, 8], "refused"]]
    (held,) = slice_answers(incumbent, {"DepthU": [32]})
    assert held == {"values": [32], "fixed": "accepted", "released": None, "closure": {}}


def test_a_star_names_the_probes_accepted_only_with_companions_released(stars):
    _, kernel, first, _ = stars["gfx942"]
    assert ["MIWaveTile", [2, 8]] in first["released"]
    states = {(name, value_key(value)): state for name, value, state in first["results"]}
    for name, value in first["released"]:
        # The probe's own state is its fixed answer; the acceptance belongs to another request.
        assert states[(name, value_key(value))] == "refused"
        verdict = kernel.evaluate({name: value})
        assert verdict["mode"] == "released" and verdict["closure"]
        answer = kernel.answer({name: value})
        assert classify(answer.fixed) == "refused" and classify(answer.released) == "accepted"
    assert 0 < len(first["released"]) < first["classes"]["accepted"]


def test_a_bypass_is_unchecked_before_the_geometry_is_converted(incumbent):
    """[0, 0] cannot be converted, and NoReject makes the request unchecked before that.

    The conversion fails dividing by zero, which no rule of the generator decided: alone,
    the request is indeterminate, never refused.
    """
    alone = incumbent.evaluate({"MIWaveGroup": [0, 0]})
    assert classify(alone) == "indeterminate" and "convert" in alone["indeterminate"]
    assert "ZeroDivisionError" in alone["indeterminate"]
    for edits in (
        {"NoReject": True, "MIWaveGroup": [0, 0]},
        {"CustomKernelName": "handwritten", "MIWaveTile": [0, 0]},
    ):
        verdict = incumbent.evaluate(edits)
        assert verdict["legal"] is False and verdict["indeterminate"]
        assert classify(verdict) == "indeterminate", edits


def test_probes_use_the_registry_of_the_kernels_architecture():
    """Only gfx1250 widens LdsPad: its kernels are probed in that domain, by numeric neighbour."""
    from ...Common.ValidParameters import validParameters, validParametersForArch

    path = shipped(SHIPPED_SAMPLES["GridBased-list"])
    kernel = incumbent_of(path)
    assert kernel.library.arch == "gfx1250"
    catalog = build_catalog("gfx1250")
    probes = default_probes(catalog, kernel)
    state = kernel.base.getAttributes()
    for name in ("LdsPadA", "LdsBlockSizePerPadA"):
        wide = validParametersForArch("gfx1250")[name]
        assert set(wide) > set(validParameters[name])
        asked = [value for probed, value in probes if probed == name]
        numbers = sorted(wide)
        place = numbers.index(state[name])
        expected = {numbers[place - 1], numbers[place + 1], numbers[0], numbers[-1]}
        assert set(asked) == expected - {state[name]}, name
        assert all(value in wide for value in asked)
    pads = sorted(value for probed, value in probes if probed == "LdsPadA")
    assert state["LdsPadA"] == 16 and pads == [-1, 14, 18, 1024]
    # The planner's value check and neighbours read the same registry.
    from ..structure import _neighbors, check_value, structural_parameters

    check_value("LdsPadA", 1024, "gfx1250")
    with pytest.raises(ValueError, match="not a registered"):
        check_value("LdsPadA", 1024, "gfx942")
    pad = structural_parameters()["LdsPadA"]
    assert set(_neighbors(pad, 16, "gfx1250")) == {14, 18}
    assert set(_neighbors(pad, 16, "gfx942")) != {14, 18}
