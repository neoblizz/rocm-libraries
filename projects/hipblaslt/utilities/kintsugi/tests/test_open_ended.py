# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Open-ended rounds of a zero-shot search. The tests cover the search extension ``open_ended``
(a job and a record name it only where it is set), what a search without it leaves as it was
and what a search with it lifts, the stop request that ends such a search (a stop file, a stop
time, kept from the first time it is seen), the stop inside MAP-Elites, the worst-case sample
of a round that added no size, and the driver's flags for the search options. The generator
and the model are made up (``open_ended_cases``). Nothing needs a GPU.
"""

import inspect
import json
import random
import subprocess
import sys
import time
import types

import numpy as np
import pytest
from kintsugi.advisor.zeroshot import driver, provenance, shapes, stop, synth

from . import open_ended_cases as cases
from . import zeroshot_fakes as fakes

ROUND_LIMIT = "round limit reached: failing sizes remain"
PLATEAU = "no progress: the worst-case loss did not fall in 2 rounds"
STALLED = "stalled: the search found no new kernel for the failing sizes"
PASSED = "round check passed"
SEARCH = {"seed": 20261225, "generations": 40, "offspring": 48}
# The keys of a library record of this search before a search could be open-ended. A search
# that is not open-ended writes exactly these.
EARLIER_KEYS = {
    "schema",
    "arch",
    "type",
    "layout",
    "problem_type",
    "requested_problem_type",
    "epilogue",
    "isa_facts",
    "scorer_module",
    "scorer_profile_sha256",
    "limits",
    "search",
    "notes",
    "required_settings",
    "kernel_family",
    "sizes",
    "search_space",
    "starting_kernels_legal",
    "starting_kernels_refused",
    "feature_starting_kernels",
    "narrow_read_starting_kernels",
    "map_elites",
    "rounds",
    "facility_location",
    "minimum_cover",
    "train_loss",
    "saturate_trace",
    "refine_trace",
    "refine_stop",
    "refusals_top",
    "build_check",
    "loader_check",
    "logic_file",
    "kernels",
    "kernel_count",
    "origami_calls",
    "selection_undecided",
    "generator_derivations",
    "host_launch",
    "selection_check",
    "outcome",
    "elapsed_s",
    "timing",
}
# What the record of an open-ended search holds beside them.
OPEN_ENDED_KEYS = {"shortlist_parameters", "phase_seconds"}
MAP_ELITES_KEYS = {
    "generations",
    "offspring_per_generation",
    "niches",
    "legal_kernels",
    "refused",
    "history_tail",
    "improving_generations",
}
SMALL = {"generations": 2, "offspring": 2}  # a short MAP-Elites search
GUARDED = {"status": "guarded", "violations": 0}  # a session audit, for a job of fakes


@pytest.fixture(autouse=True)
def no_stop_request(monkeypatch):
    """No stop is asked for unless the test asks. A stop file or a stop time of the session
    that runs the tests does not reach them."""
    monkeypatch.delenv(stop.FILE_ENV, raising=False)
    monkeypatch.delenv(stop.AT_ENV, raising=False)


def stops(record):
    return [step.get("stop") for step in record["rounds"]]


# --- the extension -----------------------------------------------------------------------------


def test_the_search_options_are_the_three_and_the_extensions_stand_beside_them():
    assert driver.SEARCH_OPTIONS == ("seed", "generations", "offspring")
    assert driver.SEARCH_EXTENSIONS == ("open_ended", "attach_in_search")
    parameters = inspect.signature(synth.synthesize).parameters
    for name in driver.SEARCH_EXTENSIONS:
        assert parameters[name].default == 0 and type(parameters[name].default) is int
    assert parameters["carry"].default is None
    constants = driver.search_constants()
    assert constants == dict(SEARCH, limits=dict(synth.DEFAULT_LIMITS))
    assert driver.search_configuration() == constants
    assert driver.search_configuration({}) == constants
    # The limits are the ones every search had, the round limit among them.
    assert synth.DEFAULT_LIMITS["extra_rounds"] == 4


@pytest.mark.parametrize("name", driver.SEARCH_EXTENSIONS)
def test_an_extension_is_in_the_configuration_only_where_it_is_1(name):
    constants = driver.search_constants()
    assert driver.search_configuration({name: 0}) == constants
    found = driver.search_configuration({name: 1})
    assert found == dict(constants, **{name: 1}) and type(found[name]) is int
    both = driver.search_configuration({name: 1, "seed": 7, "generations": 3})
    assert both == dict(constants, **{name: 1, "seed": 7, "generations": 3})
    every = dict.fromkeys(driver.SEARCH_EXTENSIONS, 1)
    assert driver.search_configuration(every) == dict(constants, **every)
    assert driver.search_configuration(dict.fromkeys(driver.SEARCH_EXTENSIONS, 0)) == constants


@pytest.mark.parametrize("name", driver.SEARCH_EXTENSIONS)
@pytest.mark.parametrize("value", [2, 17, -1, True, False, 1.0, 0.0, "1", None, [1]])
def test_an_extension_takes_0_and_1_and_nothing_else(name, value):
    with pytest.raises(ValueError) as refused:
        driver.search_configuration({name: value})
    assert str(refused.value) == f"option {name} is 0 or 1"
    assert driver.search_extension(name, value) is False
    assert driver.search_extension(name, 0) and driver.search_extension(name, 1)
    assert not driver.search_extension("seed", 1) and not driver.search_extension("carry", 1)


@pytest.mark.parametrize(
    "name", ["limits", "open-ended", "openended", "carry", "extra_rounds", "stop", "rounds"]
)
def test_search_configuration_refuses_an_unknown_name(name):
    with pytest.raises(ValueError) as refused:
        driver.search_configuration({name: 1})
    assert str(refused.value) == (
        f"option {name!r} cannot be set: a zero-shot job takes seed, generations, offspring, "
        "open_ended, attach_in_search; the limits are fixed"
    )
    # Nothing of a refused request is kept: the next configuration is the constants again.
    assert driver.search_configuration() == driver.search_constants()


def test_an_open_ended_job_needs_offspring():
    """Without a candidate to derive, the rounds of an open-ended search could find no kernel
    and would check one selection for ever."""
    with pytest.raises(ValueError, match="option open_ended needs offspring of 1 or more"):
        driver.search_configuration({"open_ended": 1, "offspring": 0})
    with pytest.raises(ValueError, match="option open_ended needs offspring of 1 or more"):
        driver.search_configuration({"offspring": 0, "open_ended": 1})
    # A search with a round limit may have none, as before.
    assert driver.search_configuration({"offspring": 0})["offspring"] == 0
    assert driver.search_configuration({"open_ended": 0, "offspring": 0})["offspring"] == 0
    assert driver.search_configuration({"open_ended": 1, "offspring": 1})["open_ended"] == 1
    assert driver.search_configuration({"open_ended": 1, "generations": 0})["generations"] == 0


@pytest.mark.parametrize("name", driver.SEARCH_EXTENSIONS)
@pytest.mark.parametrize("value", [2, -1, True, False, 1.0, "1", None])
def test_a_search_refuses_any_other_value_of_an_extension_itself(
    monkeypatch, tmp_path, name, value
):
    """``synth.synthesize`` is also called without the driver, and holds its extensions to
    the integers 0 and 1 as the driver does."""
    with pytest.raises(ValueError) as refused:
        cases.search(monkeypatch, tmp_path / "library", **{name: value}, **SMALL)
    assert str(refused.value) == f"{name} is 0 or 1"
    assert cases.Search.made == []  # refused before the search was set up
    assert not list(tmp_path.rglob("*.yaml"))
    assert not hasattr(refused.value, "partial_record")


def test_an_open_ended_search_itself_needs_offspring(monkeypatch, tmp_path):
    script = cases.Script(above=(3,))
    with pytest.raises(ValueError, match="an open-ended search needs offspring of 1 or more"):
        cases.search(
            monkeypatch, tmp_path / "none", script, open_ended=1, generations=2, offspring=0
        )
    assert cases.Search.made == []
    # A search with a round limit runs without, and finds nothing after its starting kernels.
    record, search = cases.search(
        monkeypatch, tmp_path / "bounded", script, generations=2, offspring=0
    )
    assert stops(record) == [STALLED] and len(search.kernels) == 3


def test_the_build_record_holds_an_extension_only_where_it_is_set(monkeypatch):
    """``provenance.collect`` records the search configuration it is given, or the constants.
    ``provenance.missing`` takes the three settings, alone as every job had them before there
    were extensions, or with extensions that hold a value an extension takes."""
    monkeypatch.setattr(provenance, "scorer", lambda probe: {"status": "ok"})
    monkeypatch.setattr(provenance, "toolchain", lambda arch: {"status": "ok"})
    session = {"git": {"status": "ok"}}
    plain = provenance.collect("gfxX", session=session, probe=object())
    assert plain["search"] == SEARCH
    assert plain["limits"] == dict(synth.DEFAULT_LIMITS, overridable=False)
    off = driver.search_configuration({"open_ended": 0, "attach_in_search": 0})
    assert provenance.collect("gfxX", session=session, probe=object(), search=off) == plain
    asked = driver.search_configuration({"open_ended": 1, "seed": 5})
    found = provenance.collect("gfxX", session=session, probe=object(), search=asked)
    assert found["search"] == dict(SEARCH, open_ended=1, seed=5)
    assert found["limits"] == plain["limits"]
    unrecorded = ["provenance: search settings not recorded"]
    whole = fakes.complete_provenance()
    assert whole["search"] == SEARCH and provenance.missing(whole) == []
    for extensions in (
        {"open_ended": 1},
        {"open_ended": 0},
        {"attach_in_search": 1},
        {"open_ended": 1, "attach_in_search": 1},
        {"open_ended": 0, "attach_in_search": 0},
    ):
        recorded = dict(whole, search=dict(SEARCH, **extensions))
        assert provenance.missing(recorded) == [], extensions
    for name in driver.SEARCH_EXTENSIONS:
        for value in (2, -1, True, "1", None, 1.0):
            mistyped = dict(whole, search=dict(SEARCH, **{name: value}))
            assert provenance.missing(mistyped) == unrecorded, (name, value)
    # Any other name beside the settings is none of a job's, and each setting is needed.
    assert provenance.missing(dict(whole, search=dict(SEARCH, carry=1))) == unrecorded
    assert provenance.missing(dict(whole, search=dict(SEARCH, rounds=9))) == unrecorded
    for name in driver.SEARCH_OPTIONS:
        without = {key: value for key, value in SEARCH.items() if key != name}
        assert provenance.missing(dict(whole, search=without)) == unrecorded
        assert provenance.missing(dict(whole, search=dict(without, open_ended=1))) == unrecorded
        assert provenance.missing(dict(whole, search=dict(SEARCH, **{name: "7"}))) == unrecorded


@pytest.mark.parametrize(
    "options, extensions",
    [
        (None, {}),
        ({"open_ended": 0}, {}),
        ({"open_ended": 0, "attach_in_search": 0}, {}),
        ({"open_ended": 1}, {"open_ended": 1}),
        ({"attach_in_search": 1}, {"attach_in_search": 1}),
        ({"open_ended": 1, "attach_in_search": 1}, {"open_ended": 1, "attach_in_search": 1}),
    ],
)
def test_a_job_gives_an_extension_to_its_workers_and_records_it_only_where_it_is_set(
    monkeypatch, tmp_path, options, extensions
):
    fakes.install(monkeypatch, labels=("a", "b"))
    seen, inner = [], fakes.Pool.worker

    def worker(arch, label, layout, out_dir, deny, given):
        seen.append(dict(given))
        return inner(arch, label, layout, out_dir, deny, given)

    monkeypatch.setattr(fakes.Pool, "worker", worker)
    result = driver.build_all(
        "gfx1201",
        tmp_path / "job",
        progress=lambda _m: None,
        options=options,
        attestation=lambda: dict(GUARDED),
    )
    search = dict(SEARCH, **extensions)
    assert len(seen) == 8 and all(given == search for given in seen)
    assert result["options"] == search and list(result["options"])[:3] == list(SEARCH)
    assert result["provenance"]["search"] == search
    rows = result["libraries"]
    assert len(rows) == 8
    assert all(row["search"] == dict(search, limits=synth.DEFAULT_LIMITS) for row in rows)
    assert result["verdict"] == {"status": "checks_passed", "reasons": []}
    record = fakes.load(tmp_path / "job" / "zero-shot-job.json")
    assert record["options"] == search and record["provenance"]["search"] == search
    library = fakes.load(tmp_path / "job" / "a" / "record_NN.json")
    assert library["search"] == search
    # A worker that ran otherwise than the job records is found out by the verdict.
    for name in driver.SEARCH_EXTENSIONS:
        other = dict(result, libraries=[dict(row) for row in rows])
        changed = dict(rows[0]["search"])
        if changed.pop(name, None) is None:
            changed[name] = 1
        other["libraries"][0]["search"] = changed
        assert driver.verdict(other)["reasons"] == [
            "search settings a NN: not the ones the job records"
        ]


def test_a_job_built_before_there_were_extensions_keeps_its_verdict(monkeypatch, tmp_path):
    """Such a job records the three settings, in its build record and in every row, and
    nothing of an extension. That is what a job without extensions records today, so the
    verdict of the earlier one is recomputed as it was."""
    fakes.install(monkeypatch)
    result = driver.build_all(
        "gfx1201",
        tmp_path / "job",
        progress=lambda _m: None,
        attestation=lambda: dict(GUARDED),
    )
    assert result["provenance"]["search"] == SEARCH
    rows = result["libraries"]
    assert all(row["search"] == dict(SEARCH, limits=synth.DEFAULT_LIMITS) for row in rows)
    assert driver.verdict(result) == {"status": "checks_passed", "reasons": []}
    # The same rows under a build record that states an extension are not that build's.
    build = dict(result["provenance"], search=dict(SEARCH, open_ended=1))
    reasons = driver.verdict(dict(result, provenance=build))["reasons"]
    assert len(reasons) == 4 and all(why.startswith("search settings ") for why in reasons)


def test_a_job_refuses_a_bad_option_before_a_worker_starts(monkeypatch, tmp_path):
    fakes.install(monkeypatch)
    started = []
    monkeypatch.setattr(fakes.Pool, "worker", lambda *given: started.append(given))
    for options in (
        {"open_ended": 2},
        {"open_ended": True},
        {"attach_in_search": 3},
        {"rounds": 9},
        {"open_ended": 1, "offspring": 0},
    ):
        with pytest.raises(ValueError, match="is 0 or 1|cannot be set|needs offspring"):
            driver.build_all(
                "gfx1201", tmp_path / "job", progress=lambda _m: None, options=options
            )
    assert started == []
    assert not (tmp_path / "job" / "zero-shot-job.json").exists()


# --- a search that is not open-ended is as it was ----------------------------------------------


def test_a_search_that_is_not_open_ended_stops_at_the_round_limit(monkeypatch, tmp_path):
    """Every round fails, its worst-case loss falls and its search finds new kernels, so only
    the round limit ends the rounds, at the fifth."""
    script = cases.Script(above=(3,), losses=(0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3))
    record, search = cases.search(monkeypatch, tmp_path / "library", script, **SMALL)
    assert stops(record) == [None, None, None, None, ROUND_LIMIT]
    assert [step["round"] for step in record["rounds"]] == [0, 1, 2, 3, 4]
    assert len(record["rounds"]) == synth.DEFAULT_LIMITS["extra_rounds"] + 1
    assert record["selection_check"]["stop"] == ROUND_LIMIT
    assert record["selection_check"]["passes"] is False
    assert record["outcome"] == "built" and record["logic_file"]
    # The last round searches no further: four targeted searches after the first search.
    assert [found["asked"] for found in search.searches] == [2, 8, 8, 8, 8]
    assert all(found["ran"] == found["asked"] for found in search.searches)
    assert "new_kernels_from_targeted_search" not in record["rounds"][-1]
    assert all(step["new_kernels_from_targeted_search"] > 0 for step in record["rounds"][:-1])


@pytest.mark.parametrize("extra", [0, 1, 2])
def test_the_round_limit_is_the_limit_a_search_is_given(monkeypatch, tmp_path, extra):
    script = cases.Script(above=(3,), losses=(0.9, 0.8, 0.7, 0.6, 0.5))
    record, _ = cases.search(
        monkeypatch, tmp_path / "library", script, limits={"extra_rounds": extra}, **SMALL
    )
    assert stops(record) == [None] * extra + [ROUND_LIMIT]
    assert record["limits"]["extra_rounds"] == extra


def test_a_search_that_is_not_open_ended_stops_on_a_plateau(monkeypatch, tmp_path):
    script = cases.Script(above=(3,), losses=(0.5,))  # the worst-case loss never falls
    record, _ = cases.search(monkeypatch, tmp_path / "library", script, **SMALL)
    assert stops(record) == [None, None, PLATEAU]
    assert [step["worst_case_loss"] for step in record["rounds"]] == [0.5, 0.5, 0.5]
    assert record["selection_check"]["stop"] == PLATEAU
    # A loss that falls by the least step that counts is progress, and less is not.
    falling = cases.Script(above=(3,), losses=(0.5, 0.5, 0.4985, 0.5, 0.497))
    record, _ = cases.search(monkeypatch, tmp_path / "falling", falling, **SMALL)
    assert stops(record) == [None, None, None, None, ROUND_LIMIT]
    barely = cases.Script(above=(3,), losses=(0.5, 0.5, 0.4995))
    record, _ = cases.search(monkeypatch, tmp_path / "barely", barely, **SMALL)
    assert stops(record) == [None, None, PLATEAU]


def test_a_search_that_is_not_open_ended_stops_when_it_stalls(monkeypatch, tmp_path):
    script = cases.Script(above=(3,), losses=(0.9, 0.8, 0.7), explore=False, finds=(True, False))
    record, search = cases.search(monkeypatch, tmp_path / "library", script, **SMALL)
    assert stops(record) == [None, STALLED]
    assert record["rounds"][0]["new_kernels_from_targeted_search"] > 0
    assert record["rounds"][1]["new_kernels_from_targeted_search"] == 0
    assert record["rounds"][1]["focused_elites"] == 0
    assert record["selection_check"]["stop"] == STALLED
    assert all("found_nothing_new" not in step for step in record["rounds"])


def test_a_search_stops_on_the_round_that_passes_whatever_it_is_asked(monkeypatch, tmp_path):
    for open_ended in (0, 1):
        script = cases.Script(above=(3, 2, 0), losses=(0.9, 0.8, 0.0))
        record, _ = cases.search(
            monkeypatch, tmp_path / f"library{open_ended}", script, open_ended=open_ended, **SMALL
        )
        assert stops(record) == [None, None, PASSED]
        assert record["selection_check"]["passes"] is True
        assert record["selection_check"]["reasons"] == []
        assert record["rounds"][-1]["selection_check_reasons"] == []
        assert record["rounds"][0]["selection_check_reasons"] == [
            "worst-case search: 3 sizes above the worst_loss limit"
        ]


def test_the_record_of_a_search_that_is_not_open_ended_is_the_earlier_one(monkeypatch, tmp_path):
    """It holds the keys a record had and no other, its search settings are the three, and
    nothing in it is of an open-ended search. Setting an extension to 0 is leaving it out."""
    script = cases.Script(above=(3, 0), losses=(0.9, 0.0))
    record, search = cases.search(monkeypatch, tmp_path / "library", script, **SMALL)
    assert set(record) == EARLIER_KEYS
    assert record["search"] == {"seed": 20261225, "generations": 2, "offspring": 2}
    assert list(record["search"]) == ["seed", "generations", "offspring"]
    assert set(record["map_elites"]) == MAP_ELITES_KEYS
    assert record["map_elites"]["generations"] == 2
    assert [item["generation"] for item in record["map_elites"]["history_tail"]] == [0, 1]
    said = json.dumps(record, default=str)
    for word in ("open_ended", "attach_in_search", "found_nothing_new", "moved_on", "carried"):
        assert word not in said, word
    for word in ("generations_run", "known_defects", "shortlist_parameters", "phase_seconds"):
        assert word not in said, word
    assert search.stop is None and search.stopped is None  # nothing asks whether to stop
    assert search.redraws == 0
    assert record["starting_kernels_legal"] == 3 and record["starting_kernels_refused"] == 1
    assert record["refusals_top"] == {"rules: DepthU 24 is no power of two": 1}
    assert record["selection_check"]["stop"] == PASSED and record["outcome"] == "built"
    summary = driver._summary(record)
    assert summary["search"] == dict(record["search"], limits=record["limits"])
    assert summary["selection_check_passed"] is True
    # The same search with the extensions named and off is the same record.
    again, _ = cases.search(
        monkeypatch,
        tmp_path / "off",
        script,
        open_ended=0,
        attach_in_search=0,
        carry=None,
        **SMALL,
    )
    volatile = ("elapsed_s", "timing", "logic_file")
    assert {k: v for k, v in again.items() if k not in volatile} == {
        k: v for k, v in record.items() if k not in volatile
    }


def test_a_search_that_is_not_open_ended_is_called_as_it_was(monkeypatch, tmp_path):
    """``synthesize`` gives ``_synthesize`` the sixteen arguments it had, and names an
    extension only where it is set. What stands in for ``_synthesize`` with the earlier
    signature still does for every search without one."""
    calls = []

    def earlier(
        arch,
        label,
        layout,
        out_dir,
        observed,
        progress,
        limits,
        seed,
        generations,
        offspring,
        taken_uids,
        always_on,
        profile,
        mx,
        helpers,
        stages,
    ):
        calls.append((arch, label, layout, seed, generations, offspring))
        return {"outcome": "stub"}

    monkeypatch.setattr(synth, "_synthesize", earlier)
    assert synth.synthesize("gfxX", "a", "NN", tmp_path) == {"outcome": "stub"}
    off = dict(open_ended=0, attach_in_search=0, carry=None)
    assert synth.synthesize("gfxX", "a", "NN", tmp_path, seed=3, **off) == {"outcome": "stub"}
    assert synth.synthesize("gfxX", "a", "NN", tmp_path, carry=[]) == {"outcome": "stub"}
    assert calls == [("gfxX", "a", "NN", 20261225, 40, 48), ("gfxX", "a", "NN", 3, 40, 48)] + [
        ("gfxX", "a", "NN", 20261225, 40, 48)
    ]
    for extension in ({"open_ended": 1}, {"attach_in_search": 1}, {"carry": [{"wt0": 1}]}):
        with pytest.raises(TypeError, match="unexpected keyword argument"):
            synth.synthesize("gfxX", "a", "NN", tmp_path, **extension)

    seen = {}

    def today(*arguments, **extensions):
        seen.update(count=len(arguments), extensions=extensions)
        return {}

    monkeypatch.setattr(synth, "_synthesize", today)
    synth.synthesize("gfxX", "a", "NN", tmp_path, open_ended=1, carry=[{"wt0": 1}])
    assert seen == {"count": 16, "extensions": {"open_ended": 1, "carry": [{"wt0": 1}]}}
    synth.synthesize("gfxX", "a", "NN", tmp_path, attach_in_search=1)
    assert seen == {"count": 16, "extensions": {"attach_in_search": 1}}


def test_a_search_that_is_not_open_ended_never_reads_the_stop_request(monkeypatch, tmp_path):
    """Neither a stop file that exists, nor a stop time that has passed, nor a mistyped one
    changes a search that is not open-ended."""
    script = cases.Script(above=(3,), losses=(0.9, 0.8, 0.7, 0.6, 0.5))
    plain, _ = cases.search(monkeypatch, tmp_path / "plain", script, **SMALL)
    flag = tmp_path / "STOP"
    flag.write_text("")
    asked = []
    monkeypatch.setattr(synth, "stop_requested", lambda: asked.append(1) or stop.REQUESTED)
    monkeypatch.setattr(stop, "requested", lambda: asked.append(2) or stop.REQUESTED)
    for when in ("0", "soon", "nan", ""):
        monkeypatch.setenv(stop.FILE_ENV, str(flag))
        monkeypatch.setenv(stop.AT_ENV, when)
        record, search = cases.search(monkeypatch, tmp_path / f"at-{when}", script, **SMALL)
        assert stops(record) == stops(plain) == [None, None, None, None, ROUND_LIMIT]
        assert search.stop is None and search.stopped is None and asked == []
        assert [found["ran"] for found in search.searches] == [2, 8, 8, 8, 8]
        assert set(record) == set(plain) == EARLIER_KEYS
        for name in ("search", "map_elites", "starting_kernels_legal", "kernels", "sizes"):
            assert record[name] == plain[name], name
        assert [step["kernels"] for step in record["rounds"]] == [
            step["kernels"] for step in plain["rounds"]
        ]


# --- an open-ended search ----------------------------------------------------------------------


def test_an_open_ended_search_goes_past_the_round_limit_until_the_stop_file_exists(
    monkeypatch, tmp_path
):
    flag = tmp_path / "STOP"
    monkeypatch.setenv(stop.FILE_ENV, str(flag))
    script = cases.Script(
        above=(3,), losses=(0.9, 0.8, 0.7), events={11: lambda _search: flag.write_text("")}
    )
    record, search = cases.search(
        monkeypatch, tmp_path / "library", script, open_ended=1, **SMALL
    )
    # Twelve rounds, where a search that is not open-ended has five at most.
    assert stops(record) == [None] * 11 + [stop.REQUESTED]
    assert [step["round"] for step in record["rounds"]] == list(range(12))
    assert len(record["rounds"]) > synth.DEFAULT_LIMITS["extra_rounds"] + 1
    assert record["limits"]["extra_rounds"] == 4  # the limit is recorded as it is, and lifted
    assert record["search"] == {"seed": 20261225, "generations": 2, "offspring": 2, "open_ended": 1}
    assert record["selection_check"]["stop"] == stop.REQUESTED
    assert record["selection_check"]["passes"] is False
    # The library is written from what the search holds, and the job counts it as built.
    assert record["outcome"] == "built" and record["logic_file"] and record["kernel_count"] == 1
    assert (tmp_path / "library" / "library.yaml").read_bytes() == b"x: 1\n"
    # Every round but the last searched on, and the last one fed nothing back.
    assert [found["asked"] for found in search.searches] == [2] + [8] * 11
    assert record["rounds"][-1]["feedback_sizes"] == []
    assert all(len(step["feedback_sizes"]) == 3 for step in record["rounds"][:-1])
    assert record["sizes"]["feedback"] == 33
    # What an open-ended record holds beside the keys every record has.
    assert set(record) == EARLIER_KEYS | OPEN_ENDED_KEYS
    assert set(record["map_elites"]) == MAP_ELITES_KEYS | {"generations_run"}
    assert record["map_elites"]["generations_run"] == 2
    summary = driver._summary(record)
    assert summary["outcome"] == "built" and summary["selection_check_passed"] is False
    assert summary["search"] == dict(record["search"], limits=record["limits"])


def test_an_open_ended_search_does_not_stop_on_a_plateau_or_when_it_stalls(monkeypatch, tmp_path):
    """The worst-case loss never falls and no search finds a kernel: a search that is not
    open-ended ends at once, and this one goes on until it is asked to stop."""
    flag = tmp_path / "STOP"
    script = cases.Script(above=(3,), losses=(0.5,), explore=False, finds=(False,))
    plain, _ = cases.search(monkeypatch, tmp_path / "plain", script, **SMALL)
    assert stops(plain) == [STALLED]
    monkeypatch.setenv(stop.FILE_ENV, str(flag))
    script.events = {7: lambda _search: flag.write_text("")}
    record, search = cases.search(
        monkeypatch, tmp_path / "library", script, open_ended=1, **SMALL
    )
    assert stops(record) == [None] * 7 + [stop.REQUESTED]
    assert [step["worst_case_loss"] for step in record["rounds"]] == [0.5] * 8
    assert [step.get("found_nothing_new") for step in record["rounds"]] == [True] * 7 + [None]
    assert all(step["new_kernels_from_targeted_search"] == 0 for step in record["rounds"][:-1])
    assert PLATEAU not in stops(record) and STALLED not in stops(record)
    assert len(search.kernels) == record["starting_kernels_legal"] == 3
    # A round that found nothing new still fed its failing sizes back, so the next round
    # searches other sizes, on the sample that follows their count.
    assert record["sizes"]["feedback"] == 21 and len(search.train) == 8 + 21
    assert search.redraws == 0
    assert all("worst_case_sample_moved_on" not in step for step in record["rounds"])


def test_an_open_ended_round_that_adds_no_size_moves_the_worst_case_sample_on(
    monkeypatch, tmp_path
):
    """The worst-case sample follows the count of the training sizes. A round whose failing
    sizes are all trained on already adds none, so the next round would draw this round's
    sample again, and with no new kernel it would be this round again, for ever."""
    flag = tmp_path / "STOP"
    monkeypatch.setenv(stop.FILE_ENV, str(flag))
    script = cases.Script(
        above=(3,),
        fresh=(True, False),  # from round 1 on the failing sizes are those of round 0
        explore=False,
        finds=(False,),
        events={5: lambda _search: flag.write_text("")},
    )
    record, search = cases.search(
        monkeypatch, tmp_path / "library", script, open_ended=1, **SMALL
    )
    assert stops(record) == [None] * 5 + [stop.REQUESTED]
    moved = [step.get("worst_case_sample_moved_on") for step in record["rounds"]]
    assert moved == [None, True, True, True, True, None]
    assert [len(step["feedback_sizes"]) for step in record["rounds"]] == [3, 0, 0, 0, 0, 0]
    assert search.redraws == 4 and len(search.train) == 8 + 3
    # A search with a round limit draws as it did: its sample follows the training sizes only.
    script = cases.Script(above=(3,), fresh=(True, False), losses=(0.9, 0.8, 0.7, 0.6, 0.5))
    record, search = cases.search(monkeypatch, tmp_path / "bounded", script, **SMALL)
    assert stops(record)[-1] == ROUND_LIMIT and search.redraws == 0
    assert all("worst_case_sample_moved_on" not in step for step in record["rounds"])


def test_the_worst_case_sample_follows_the_training_sizes_and_the_redraws(monkeypatch):
    """``Synthesis.worst_case_search`` seeds its dense sample with the search's seed, the count
    of the training sizes and the redraws, so no two rounds of an open-ended search draw one
    sample: each round adds a size or a redraw."""
    search = object.__new__(synth.Synthesis)
    search.seed, search.limits = 11, dict(synth.DEFAULT_LIMITS)
    search.domain = cases.domain()
    search.train, search.unseen, search.routing, search.final_test = [], [], [], []
    search._annotate = lambda found: found

    def loss_on(found, chosen_rows, shortlist):
        search.last_unserved, search.last_unscored = 0, np.zeros(len(found), bool)
        return np.zeros(len(found)), np.ones(len(found), bool), None, None

    search.loss_on = loss_on
    seeds, sobol = [], shapes.sobol

    def spy(count, seed, domain, stratum="sobol"):
        seeds.append(seed)
        return sobol(count, seed, domain, stratum=stratum)

    monkeypatch.setattr(shapes, "sobol", spy)
    assert synth.Synthesis.redraws == 0
    first = search.worst_case_search([0], [0], count=32, refine_top=1)["sizes"]
    again = search.worst_case_search([0], [0], count=32, refine_top=1)["sizes"]
    assert seeds == [11 + 104729, 11 + 104729] and again == first
    search.redraws = 2
    moved = search.worst_case_search([0], [0], count=32, refine_top=1)["sizes"]
    assert seeds[-1] == 11 + 104729 + 2 and moved != first
    search.train = [cases.size(i, "sobol") for i in range(5)]
    search.worst_case_search([0], [0], count=32, refine_top=1)
    assert seeds[-1] == 11 + 104729 + 5 + 2


def test_an_open_ended_search_stops_at_the_stop_time(monkeypatch, tmp_path):
    later = str(time.time() + 86400)
    monkeypatch.setenv(stop.AT_ENV, later)
    script = cases.Script(
        above=(3,),
        losses=(0.9, 0.8, 0.7),
        # The time comes while round 6 is checked.
        events={6: lambda _search: monkeypatch.setenv(stop.AT_ENV, "1")},
    )
    record, _ = cases.search(monkeypatch, tmp_path / "library", script, open_ended=1, **SMALL)
    assert stops(record) == [None] * 6 + [stop.SLICE_ENDED]
    assert record["selection_check"]["stop"] == stop.SLICE_ENDED
    assert record["outcome"] == "built" and record["selection_check"]["passes"] is False
    # A stop time that is not reached, and a stop file that is not there, stop nothing: the
    # search ends on its round check.
    monkeypatch.setenv(stop.AT_ENV, later)
    monkeypatch.setenv(stop.FILE_ENV, str(tmp_path / "no-such-file"))
    script = cases.Script(above=(3,) * 9 + (0,), losses=(0.9,))
    record, search = cases.search(
        monkeypatch, tmp_path / "passes", script, open_ended=1, **SMALL
    )
    assert stops(record) == [None] * 9 + [PASSED]
    assert record["selection_check"]["passes"] is True and search.stopped is None


def test_an_open_ended_search_that_starts_after_its_stop_writes_what_it_holds(
    monkeypatch, tmp_path
):
    """A library that starts when the stop file exists, or after the stop time, derives its
    starting kernels, runs no generation and one round, and is written."""
    flag = tmp_path / "STOP"
    flag.write_text("")
    for name, value, label in (
        (stop.FILE_ENV, str(flag), stop.REQUESTED),
        (stop.AT_ENV, "1", stop.SLICE_ENDED),
    ):
        monkeypatch.delenv(stop.FILE_ENV, raising=False)
        monkeypatch.delenv(stop.AT_ENV, raising=False)
        monkeypatch.setenv(name, value)
        script = cases.Script(above=(3,), losses=(0.9,))
        record, search = cases.search(
            monkeypatch, tmp_path / name, script, open_ended=1, generations=5, offspring=2
        )
        assert stops(record) == [label] and search.stopped == label
        assert search.searches == [{"asked": 5, "ran": 0, "focus": [], "round": -1}]
        assert record["map_elites"]["generations"] == 5
        assert record["map_elites"]["generations_run"] == 0
        assert record["map_elites"]["history_tail"] == []
        assert record["map_elites"]["legal_kernels"] == record["starting_kernels_legal"] == 3
        assert record["outcome"] == "built" and record["kernel_count"] == 1
        assert len(record["shortlist_parameters"]) == 3


def test_the_last_round_of_an_open_ended_search_always_says_why_it_stopped(monkeypatch, tmp_path):
    """Whatever ends the rounds, the last round holds the reason and no earlier one does, and
    the selection check repeats it."""
    flag = tmp_path / "STOP"
    monkeypatch.setenv(stop.FILE_ENV, str(flag))
    appears = lambda _search: flag.write_text("")  # noqa: E731
    ends = lambda _search: monkeypatch.setenv(stop.AT_ENV, "1")  # noqa: E731
    endings = {
        "passes": (cases.Script(above=(3, 3, 0)), PASSED),
        "file": (cases.Script(above=(3,), events={4: appears}), stop.REQUESTED),
        "time": (cases.Script(above=(3,), events={2: ends}), stop.SLICE_ENDED),
        "in the first search": (
            cases.Script(above=(3,), in_search={(0, 1): appears}),
            stop.REQUESTED,
        ),
        "in a targeted search": (
            cases.Script(above=(3,), in_search={(3, 2): appears}),
            stop.REQUESTED,
        ),
        "stalled and asked": (
            cases.Script(above=(3,), explore=False, finds=(False,), events={3: appears}),
            stop.REQUESTED,
        ),
        "no size added and asked": (
            cases.Script(above=(3,), fresh=(True, False), events={3: appears}),
            stop.REQUESTED,
        ),
    }
    for name, (script, label) in endings.items():
        flag.unlink(missing_ok=True)
        monkeypatch.delenv(stop.AT_ENV, raising=False)
        record, _ = cases.search(
            monkeypatch, tmp_path / name.replace(" ", "-"), script, open_ended=1, **SMALL
        )
        found = stops(record)
        assert found[-1] == label and set(found[:-1]) <= {None}, name
        assert record["selection_check"]["stop"] == label, name
        assert record["selection_check"]["passes"] is (label == PASSED), name
        assert record["outcome"] == "built", name


# --- the stop request --------------------------------------------------------------------------


def test_the_search_names_the_stop_settings_of_the_stop_module():
    assert (stop.FILE_ENV, stop.AT_ENV) == ("KINTSUGI_STOP_FILE", "KINTSUGI_STOP_AT")
    assert (synth.STOP_FILE_ENV, synth.STOP_AT_ENV) == (stop.FILE_ENV, stop.AT_ENV)
    assert (synth.STOP_REQUESTED, synth.SLICE_ENDED) == (stop.REQUESTED, stop.SLICE_ENDED)
    assert synth.stop_requested is stop.requested
    assert stop.REQUESTED == "stop requested: the stop file exists"
    assert stop.SLICE_ENDED.startswith("time slice ended: ")
    # The two labels are distinct and neither is one of a search with a round limit.
    assert len({PASSED, ROUND_LIMIT, PLATEAU, STALLED, stop.REQUESTED, stop.SLICE_ENDED}) == 6
    source = inspect.getsource(synth._synthesize)
    for label in (PASSED, ROUND_LIMIT, STALLED):
        assert label in source


def test_nothing_is_asked_without_a_stop_file_and_a_stop_time(monkeypatch):
    assert stop.requested() is None and stop.deadline() is None
    for name in (stop.FILE_ENV, stop.AT_ENV):
        monkeypatch.setenv(name, "")  # set and empty is not set
    assert stop.requested() is None and stop.deadline() is None


def test_the_stop_file_asks_once_it_exists_whatever_it_is(monkeypatch, tmp_path):
    flag = tmp_path / "STOP"
    monkeypatch.setenv(stop.FILE_ENV, str(flag))
    assert stop.requested() is None
    flag.write_text("")
    assert stop.requested() == stop.REQUESTED
    flag.unlink()
    assert stop.requested() is None
    flag.mkdir()
    assert stop.requested() == stop.REQUESTED
    flag.rmdir()
    flag.symlink_to(tmp_path / "nowhere")  # a link that leads nowhere is there all the same
    assert stop.requested() == stop.REQUESTED


def test_the_stop_file_is_asked_before_the_stop_time(monkeypatch, tmp_path):
    flag = tmp_path / "STOP"
    flag.write_text("")
    monkeypatch.setenv(stop.FILE_ENV, str(flag))
    monkeypatch.setenv(stop.AT_ENV, "1")
    assert stop.requested() == stop.REQUESTED
    flag.unlink()
    assert stop.requested() == stop.SLICE_ENDED


def test_the_stop_time_asks_from_its_second_on(monkeypatch):
    clock = types.SimpleNamespace(now=1000.0)
    # Only the clock the stop module reads is set, not the interpreter's.
    monkeypatch.setattr(stop, "time", types.SimpleNamespace(time=lambda: clock.now))
    for text, expected in (
        ("1000.5", None),
        ("1001", None),
        ("1000", stop.SLICE_ENDED),
        ("999.999", stop.SLICE_ENDED),
        ("1e3", stop.SLICE_ENDED),
        (" 1000 ", stop.SLICE_ENDED),
        ("0", stop.SLICE_ENDED),
        ("-5", stop.SLICE_ENDED),
    ):
        monkeypatch.setenv(stop.AT_ENV, text)
        assert stop.requested() == expected, text
        assert stop.deadline() == float(text)
    monkeypatch.setenv(stop.AT_ENV, "1000.5")
    clock.now = 1000.4
    assert stop.requested() is None
    clock.now = 1000.5
    assert stop.requested() == stop.SLICE_ENDED


@pytest.mark.parametrize(
    "text", ["soon", "12:30", "1,5", "2026-12-30", "0x10", "1 2", "nan", "inf", "-inf", "1e999"]
)
def test_a_stop_time_that_is_no_finite_number_raises_and_is_not_repeated(monkeypatch, text):
    """A time that was mistyped is not run as a search without one, and one that is not finite
    would never come. The error names the setting, not what it holds."""
    monkeypatch.setenv(stop.AT_ENV, text)
    for ask in (stop.deadline, stop.requested):
        with pytest.raises(ValueError) as refused:
            ask()
        assert str(refused.value) == (
            "KINTSUGI_STOP_AT is not a finite number of seconds since the epoch"
        )
        assert text not in str(refused.value)


def test_an_open_ended_job_with_a_mistyped_stop_time_is_refused_before_a_worker_starts(
    monkeypatch, tmp_path, capsys
):
    fakes.install(monkeypatch)
    started = []
    monkeypatch.setattr(fakes.Pool, "worker", lambda *given: started.append(given))
    monkeypatch.setenv(stop.AT_ENV, "soon")
    with pytest.raises(ValueError, match="KINTSUGI_STOP_AT is not a finite number"):
        driver.build_all(
            "gfx1201", tmp_path / "job", progress=lambda _m: None, options={"open_ended": 1}
        )
    monkeypatch.setenv(stop.AT_ENV, str(time.time() + 86400))  # one that can be read is taken
    monkeypatch.setattr(fakes.Pool, "worker", fakes.worker())
    taken = driver.build_all(
        "gfx1201", tmp_path / "taken", progress=lambda _m: None, options={"open_ended": 1}
    )
    assert taken["options"]["open_ended"] == 1 and len(taken["libraries"]) == 4
    monkeypatch.setattr(fakes.Pool, "worker", lambda *given: started.append(given))
    monkeypatch.setenv(stop.AT_ENV, "soon")
    assert started == [] and not (tmp_path / "job" / "zero-shot-job.json").exists()
    out = tmp_path / "command"
    with pytest.raises(SystemExit) as stopped:
        driver.main(["--arch", "gfx1201", "--out", str(out), "--open-ended"])
    said = capsys.readouterr().err
    assert stopped.value.code == 2 and not out.exists() and started == []
    assert "KINTSUGI_STOP_AT is not a finite number of seconds since the epoch" in said
    assert "soon" not in said
    # A job that is not open-ended does not read the setting.
    monkeypatch.setattr(fakes.Pool, "worker", fakes.worker())
    result = driver.build_all(
        "gfx1201",
        tmp_path / "plain",
        progress=lambda _m: None,
        attestation=lambda: dict(GUARDED),
    )
    assert result["verdict"] == {"status": "checks_passed", "reasons": []}


def test_an_open_ended_search_with_a_mistyped_stop_time_fails_and_writes_no_library(
    monkeypatch, tmp_path
):
    """Called without the driver, the search finds the setting when it first asks, in its
    first generation. The failure is the library's, as any error of a search is, with the
    stages it reached."""
    monkeypatch.setenv(stop.AT_ENV, "soon")
    script = cases.Script(above=(3,))
    with pytest.raises(ValueError, match="KINTSUGI_STOP_AT is not a finite number") as failed:
        cases.search(monkeypatch, tmp_path / "library", script, open_ended=1, **SMALL)
    partial = failed.value.partial_record
    assert [stage["stage"] for stage in partial["timing"]["stages"]][-1] == "search"
    assert cases.Search.made[-1].searches == []  # raised in the first generation
    assert not list(tmp_path.rglob("*.yaml"))
    # A worker records it as a failed library, and the job goes on.
    monkeypatch.setattr(driver, "_UNLED", None)
    monkeypatch.setattr(driver, "_CANCELLED", None)
    out = tmp_path / "job"
    out.mkdir()
    options = {"open_ended": 1, **SMALL}
    record = driver._worker(cases.ARCH, cases.LABEL, cases.LAYOUT, out, [], options)
    assert record["outcome"] == "failed"
    assert record["error"] == (
        "ValueError: KINTSUGI_STOP_AT is not a finite number of seconds since the epoch"
    )
    assert "logic_file" not in record
    written = fakes.load(out / driver.slug(cases.LABEL) / f"record_{cases.LAYOUT}.json")
    assert written["outcome"] == "failed" and written["error"] == record["error"]


# --- a stop that was seen holds ----------------------------------------------------------------


def test_a_search_keeps_the_first_stop_it_is_given():
    search = object.__new__(synth.Synthesis)
    assert search.stop is None and search.stopped is None and search.asked() is None
    answers = iter([None, "", None, "first", "second", None])
    asked = []
    search.stop = lambda: asked.append(1) or next(answers)
    assert [search.asked() for _ in range(3)] == [None, None, None] and search.stopped is None
    assert search.asked() == "first" and search.stopped == "first"
    # It is not asked again, and what it would say now changes nothing.
    assert [search.asked() for _ in range(3)] == ["first"] * 3 and len(asked) == 4
    search.stop = None
    assert search.asked() == "first"


def test_a_stop_seen_inside_map_elites_holds_when_the_stop_file_is_gone(monkeypatch, tmp_path):
    """The file exists while the second generation of the first search runs and is removed
    before the rounds. The search stopped its generations for it, so it stops its rounds."""
    flag = tmp_path / "STOP"
    monkeypatch.setenv(stop.FILE_ENV, str(flag))
    script = cases.Script(
        above=(3,),
        in_search={(0, 2): lambda _search: flag.write_text("")},
        events={0: lambda _search: flag.unlink()},
    )
    record, search = cases.search(
        monkeypatch, tmp_path / "library", script, open_ended=1, generations=9, offspring=2
    )
    assert not flag.exists() and stop.requested() is None
    assert search.searches == [{"asked": 9, "ran": 2, "focus": [], "round": -1}]
    assert stops(record) == [stop.REQUESTED] and search.stopped == stop.REQUESTED
    assert record["map_elites"]["generations_run"] == 2
    # The same in the search of a round: it ends there, and the next round is the last.
    script = cases.Script(
        above=(3,),
        losses=(0.9, 0.8, 0.7),
        in_search={(2, 3): lambda _search: flag.write_text("")},
        events={2: lambda _search: flag.unlink()},
    )
    record, search = cases.search(
        monkeypatch, tmp_path / "round", script, open_ended=1, **SMALL
    )
    assert not flag.exists()
    assert [(found["asked"], found["ran"]) for found in search.searches] == [(2, 2), (8, 8), (8, 3)]
    assert stops(record) == [None, None, stop.REQUESTED]


def test_a_stop_time_seen_once_holds_when_the_time_is_moved(monkeypatch, tmp_path):
    later = str(time.time() + 86400)
    script = cases.Script(
        above=(3,),
        in_search={(0, 1): lambda _search: monkeypatch.setenv(stop.AT_ENV, "1")},
        events={0: lambda _search: monkeypatch.setenv(stop.AT_ENV, later)},
    )
    record, search = cases.search(
        monkeypatch, tmp_path / "library", script, open_ended=1, generations=9, offspring=2
    )
    assert stop.requested() is None
    assert search.searches[0]["ran"] == 1 and stops(record) == [stop.SLICE_ENDED]


# --- the stop inside MAP-Elites ----------------------------------------------------------------


def test_map_elites_stops_between_generations_when_it_is_asked(monkeypatch):
    """``Synthesis.map_elites`` asks before each generation. A generation that has started
    runs to its end, and the archive is what the search holds then."""
    cases.catalog_free(monkeypatch)
    wider = iter(range(9, 10_000))
    monkeypatch.setattr(synth, "mutate", lambda genome, *_, **__: dict(genome, wt1=next(wider)))
    search = cases.bare()
    search.rng = random.Random(3)
    search.add([dict(genome) for genome in cases.SEEDS])
    assert len(search.kernels) == 3
    asked = []

    def enough():
        asked.append(len(search.kernels))
        return "enough" if len(asked) > 3 else None

    search.stop = enough
    archive, history = search.map_elites(10, 4)
    # Three generations of four new kernels each, then the fourth question ends the search.
    assert [item["generation"] for item in history] == [0, 1, 2]
    assert asked == [3, 7, 11, 15] and len(search.kernels) == 15
    assert sorted(archive) == ["r"] and len(archive["r"]) == 6
    assert set(archive["r"]) <= set(range(15))
    # Asked again, it runs no generation, asks nothing and still returns the elites it holds.
    archive, history = search.map_elites(10, 4)
    assert history == [] and len(search.kernels) == 15 and len(archive["r"]) == 6
    assert len(asked) == 4 and search.stopped == "enough"
    # Without a stop to ask, every generation runs, as in a search that is not open-ended.
    search.stop = search.stopped = None
    archive, history = search.map_elites(5, 4)
    assert len(history) == 5 and len(search.kernels) == 35


def test_an_open_ended_search_stops_inside_map_elites(monkeypatch, tmp_path):
    flag = tmp_path / "STOP"
    monkeypatch.setenv(stop.FILE_ENV, str(flag))
    # The file appears while the third generation of the first search derives its children.
    script = cases.Script(above=(3,), in_search={(0, 3): lambda _search: flag.write_text("")})
    record, search = cases.search(
        monkeypatch, tmp_path / "library", script, open_ended=1, generations=40, offspring=4
    )
    assert search.searches == [{"asked": 40, "ran": 3, "focus": [], "round": -1}]
    assert record["map_elites"]["generations"] == 40
    assert record["map_elites"]["generations_run"] == 3
    assert [item["generation"] for item in record["map_elites"]["history_tail"]] == [0, 1, 2]
    assert record["map_elites"]["legal_kernels"] == 3 + 3 * 4
    assert search.stop is stop.requested
    assert stops(record) == [stop.REQUESTED]
    assert record["outcome"] == "built" and record["kernel_count"] == 1
    # The same search without the file runs every generation.
    flag.unlink()
    record, search = cases.search(
        monkeypatch,
        tmp_path / "whole",
        cases.Script(above=(0,)),
        open_ended=1,
        generations=40,
        offspring=4,
    )
    assert search.searches == [{"asked": 40, "ran": 40, "focus": [], "round": -1}]
    assert record["map_elites"]["generations_run"] == 40 and stops(record) == [PASSED]


def test_an_open_ended_search_stops_inside_the_search_of_a_round(monkeypatch, tmp_path):
    """The stop time comes in the second generation of the search round 1 aims at its failing
    sizes. That search ends there, and the next round is the last one."""
    script = cases.Script(
        above=(3,),
        losses=(0.9, 0.8, 0.7),
        in_search={(2, 2): lambda _search: monkeypatch.setenv(stop.AT_ENV, "1")},
    )
    record, search = cases.search(
        monkeypatch, tmp_path / "library", script, open_ended=1, **SMALL
    )
    assert [(found["asked"], found["ran"]) for found in search.searches] == [(2, 2), (8, 8), (8, 2)]
    assert search.searches[2]["focus"] == ["failing:r"] and search.searches[2]["round"] == 1
    assert stops(record) == [None, None, stop.SLICE_ENDED]
    assert record["rounds"][1]["new_kernels_from_targeted_search"] == 2 * 2
    assert record["map_elites"]["generations_run"] == 2  # of the first search


# --- the driver's flags ------------------------------------------------------------------------


def _command(monkeypatch, tmp_path, *flags):
    """``driver.main`` with ``flags`` over a job of fakes; what ``build_all`` was given."""
    fakes.install(monkeypatch)
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )
    given = {}
    build = driver.build_all

    def build_all(arch, out_dir, **options):
        given.update(options)
        return build(arch, out_dir, **options)

    monkeypatch.setattr(driver, "build_all", build_all)
    out = tmp_path / f"job{len(list(tmp_path.glob('job*')))}"
    code = driver.main(["--arch", "gfx1201", "--out", str(out), *flags])
    return code, given, out


def test_the_command_takes_the_search_options(monkeypatch, tmp_path, capsys):
    code, given, out = _command(monkeypatch, tmp_path)
    assert code == 0 and given["options"] is None and given["carry"] is None
    plain = fakes.load(out / "zero-shot-job.json")
    assert plain["options"] == SEARCH and plain["provenance"]["search"] == SEARCH
    code, given, out = _command(monkeypatch, tmp_path, "--open-ended")
    assert code == 0 and given["options"] == {"open_ended": 1}
    assert fakes.load(out / "zero-shot-job.json")["options"] == dict(SEARCH, open_ended=1)
    code, given, out = _command(monkeypatch, tmp_path, "--attach-in-search")
    assert code == 0 and given["options"] == {"attach_in_search": 1}
    assert fakes.load(out / "zero-shot-job.json")["options"] == dict(SEARCH, attach_in_search=1)
    flags = ("--seed", "0", "--generations", "3", "--offspring", "5", "--open-ended")
    code, given, out = _command(monkeypatch, tmp_path, *flags)
    asked = {"seed": 0, "generations": 3, "offspring": 5, "open_ended": 1}
    assert code == 0 and given["options"] == asked
    job = fakes.load(out / "zero-shot-job.json")
    assert job["options"] == asked and job["provenance"]["search"] == asked
    rows = job["libraries"]
    assert all(row["search"] == dict(asked, limits=synth.DEFAULT_LIMITS) for row in rows)
    code, given, _ = _command(monkeypatch, tmp_path, "--seed", "11")
    assert code == 0 and given["options"] == {"seed": 11}
    assert "CHECKS PASSED" in capsys.readouterr().out


@pytest.mark.parametrize(
    "flags, why",
    [
        (("--seed", "-1"), "option seed must be a non-negative integer"),
        (("--generations", "-2"), "option generations must be a non-negative integer"),
        (("--offspring", "-3"), "option offspring must be a non-negative integer"),
        (("--seed", "1.5"), "argument --seed: invalid int value: '1.5'"),
        (("--generations", "many"), "argument --generations: invalid int value: 'many'"),
        (("--open-ended", "1"), "unrecognized arguments: 1"),
        (("--open-ended", "--offspring", "0"), "option open_ended needs offspring of 1 or more"),
    ],
)
def test_the_command_refuses_a_bad_search_option_before_it_makes_the_job(
    monkeypatch, tmp_path, capsys, flags, why
):
    fakes.install(monkeypatch)
    out = tmp_path / "job"
    with pytest.raises(SystemExit) as stopped:
        driver.main(["--arch", "gfx1201", "--out", str(out), *flags])
    assert stopped.value.code == 2 and why in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize(
    "flags, named",
    [
        (("--seed", "0"), "--seed"),
        (("--generations", "3"), "--generations"),
        (("--offspring", "0"), "--offspring"),
        (("--open-ended",), "--open-ended"),
        (("--attach-in-search",), "--attach-in-search"),
        (("--carry", "DIR"), "--carry"),
    ],
)
def test_a_command_that_only_prepares_takes_no_search_option(tmp_path, capsys, flags, named):
    """``--prepare`` builds nothing, so an option of a build is refused, not passed over."""
    command = ["--arch", "gfx1201", "--prepare", "--coverage-cache", str(tmp_path / "cache")]
    with pytest.raises(SystemExit) as stopped:
        driver.main([*command, *flags])
    said = capsys.readouterr().err
    assert stopped.value.code == 2
    assert f"--coverage-cache and --workers, not {named}" in said
    assert not (tmp_path / "cache").exists()


def test_the_help_names_the_stop_settings(capsys):
    with pytest.raises(SystemExit) as stopped:
        driver.main(["--help"])
    said = " ".join(capsys.readouterr().out.split())
    assert stopped.value.code == 0
    for word in ("--open-ended", "--attach-in-search", "--seed", "--generations", "--offspring"):
        assert word in said, word
    assert "--carry DIR" in said and stop.FILE_ENV in said and stop.AT_ENV in said


def test_the_help_of_the_command_loads_neither_the_search_nor_numpy():
    """The command names the stop settings from a module that imports nothing of the search,
    so its help needs no numerical package and nothing initializes a math library before the
    command has set its thread limits."""
    code = (
        "import contextlib, io, sys\n"
        "from kintsugi.advisor.zeroshot import driver, stop\n"
        "assert 'numpy' not in sys.modules, 'importing the driver loaded numpy'\n"
        "with contextlib.redirect_stdout(io.StringIO()) as said:\n"
        "    try:\n"
        "        driver.main(['--help'])\n"
        "    except SystemExit as stopped:\n"
        "        assert stopped.code == 0\n"
        "assert stop.FILE_ENV in said.getvalue() and stop.AT_ENV in said.getvalue()\n"
        "loaded = [name for name in ('numpy', 'scipy', 'kintsugi.advisor.zeroshot.synth')\n"
        "          if name in sys.modules]\n"
        "assert not loaded, loaded\n"
        "print('ok')\n"
    )
    found = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=120
    )
    assert found.returncode == 0 and found.stdout.strip() == "ok", found.stderr[-2000:]
    assert set(vars(stop)) & {"np", "numpy", "synth"} == set()
