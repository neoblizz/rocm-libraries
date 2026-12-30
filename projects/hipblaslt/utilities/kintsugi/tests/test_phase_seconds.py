# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Where a search spent its time. ``Synthesis.phase`` counts the wall seconds of the blocks
that derive candidates (``legality``) and that score kernels (``prediction``), and the record of
an open-ended search holds them (``phase_seconds``). The tests cover the timer (a nested block
is not counted twice, an exception leaves it usable), the methods it counts, and that only an
open-ended record holds the times, so the record of any other search is the one it was.
"""

import types

import numpy as np
import pytest
from kintsugi.advisor.zeroshot import stop, synth

from . import open_ended_cases as cases

SMALL = {"generations": 2, "offspring": 2}


@pytest.fixture(autouse=True)
def no_stop_request(monkeypatch):
    monkeypatch.delenv(stop.FILE_ENV, raising=False)
    monkeypatch.delenv(stop.AT_ENV, raising=False)


@pytest.fixture
def clock(monkeypatch):
    """The monotonic clock the search reads, set by the test: ``clock.now`` is its reading,
    and each reading moves it on by ``clock.step``."""
    state = types.SimpleNamespace(now=100.0, step=0.0, readings=0)

    def monotonic():
        state.readings += 1
        state.now += state.step
        return state.now

    monkeypatch.setattr(synth, "time", types.SimpleNamespace(monotonic=monotonic))
    return state


def bare():
    return object.__new__(synth.Synthesis)


# --- the timer ---------------------------------------------------------------------------------


def test_a_search_has_counted_nothing_before_its_first_block(clock):
    search = bare()
    assert synth.Synthesis.phase_seconds is None and search.phase_seconds is None
    assert search._phase is None and clock.readings == 0


def test_a_block_counts_its_wall_time_under_its_name(clock):
    search = bare()
    with search.phase("legality"):
        assert search._phase == "legality"
        clock.now += 2.5
    assert search.phase_seconds == {"legality": 2.5} and search._phase is None
    with search.phase("prediction"):
        clock.now += 1.25
    with search.phase("legality"):
        clock.now += 0.5
    assert search.phase_seconds == {"legality": 3.0, "prediction": 1.25}
    assert clock.readings == 6  # two readings a block, and none between them
    # The times are a search's own: another search has counted nothing.
    other = bare()
    assert other.phase_seconds is None and synth.Synthesis.phase_seconds is None
    with other.phase("prediction"):
        clock.now += 4.0
    assert other.phase_seconds == {"prediction": 4.0}
    assert search.phase_seconds == {"legality": 3.0, "prediction": 1.25}


def test_a_nested_block_is_not_counted_twice(clock):
    search = bare()
    with search.phase("prediction"):
        clock.now += 1.0
        with search.phase("prediction"):
            clock.now += 2.0
            with search.phase("legality"):  # counted with the block it is in
                clock.now += 4.0
            assert search._phase == "prediction"
        clock.now += 8.0
    assert search.phase_seconds == {"prediction": 15.0} and search._phase is None
    assert clock.readings == 2  # only the outer block read the clock
    with search.phase("legality"):
        clock.now += 1.0
    assert search.phase_seconds == {"prediction": 15.0, "legality": 1.0}


def test_an_exception_inside_a_block_leaves_the_timer_usable(clock):
    search = bare()
    with pytest.raises(RuntimeError, match="the generator failed"):
        with search.phase("legality"):
            clock.now += 3.0
            raise RuntimeError("the generator failed")
    # The time up to the exception is counted, and the timer is in no block.
    assert search.phase_seconds == {"legality": 3.0} and search._phase is None
    with search.phase("prediction"):
        clock.now += 1.0
    assert search.phase_seconds == {"legality": 3.0, "prediction": 1.0}
    # In a nested block too, and for an exit that is no Exception.
    for error in (ValueError("inner"), KeyboardInterrupt(), SystemExit(3)):
        with pytest.raises(type(error)):
            with search.phase("legality"):
                clock.now += 1.0
                with search.phase("prediction"):
                    clock.now += 1.0
                    raise error
        assert search._phase is None
    assert search.phase_seconds == {"legality": 9.0, "prediction": 1.0}
    with search.phase("prediction"):
        clock.now += 0.5
    assert search.phase_seconds == {"legality": 9.0, "prediction": 1.5}


def test_a_generator_that_ends_early_inside_a_block_still_closes_it(clock):
    """A block left by ``return`` or ``break`` is closed as one that runs to its end."""
    search = bare()

    def left():
        for number in range(3):
            with search.phase("legality"):
                clock.now += 1.0
                if number == 1:
                    return number
        return None

    assert left() == 1 and search._phase is None
    assert search.phase_seconds == {"legality": 2.0}


# --- the methods it counts ---------------------------------------------------------------------


def test_the_methods_that_score_are_counted_as_prediction():
    for name in ("_utility", "loss_on", "worst_case_search", "evaluate_final_test"):
        method = getattr(synth.Synthesis, name)
        assert method.__name__ == name and method.__doc__, name
        assert method.__wrapped__.__name__ == name, name
    # What the helpers of a library call to score, and what selects, are counted by no block
    # of their own: a helper has no timer, and the caller's block holds its own time.
    for name in ("_score", "choose", "dispatched_train", "map_elites", "add", "_derive_new"):
        assert not hasattr(getattr(synth.Synthesis, name), "__wrapped__"), name


def test_a_counted_method_returns_and_raises_as_the_method_does(clock):
    class Search(synth.Synthesis):
        def __init__(self):
            pass

        @synth._phased("prediction")
        def scored(self, value, *, more=0):
            """Scores."""
            clock.now += 2.0
            if value < 0:
                raise ValueError("no score")
            return value + more

        @synth._phased("legality")
        def derived(self, value):
            clock.now += 1.0
            return self.scored(value)  # counted with the derivation it is called in

    search = Search()
    assert search.scored(3, more=4) == 7 and Search.scored.__doc__ == "Scores."
    assert search.phase_seconds == {"prediction": 2.0}
    with pytest.raises(ValueError, match="no score"):
        search.scored(-1)
    assert search.phase_seconds == {"prediction": 4.0} and search._phase is None
    assert search.derived(5) == 5
    assert search.phase_seconds == {"prediction": 4.0, "legality": 3.0}


def test_add_counts_the_derivation_as_legality_and_the_scoring_as_prediction(
    clock, monkeypatch
):
    """``add`` derives its candidates in a block of ``legality`` and scores the new kernels
    in one of ``prediction``, one after the other: neither holds the other's time."""
    cases.catalog_free(monkeypatch)
    search = cases.bare()
    del search._utility  # the method itself, over a made-up model
    search.observed, search.launch = {}, {"kernel_sizes": {}}
    search.scorer = types.SimpleNamespace(undecided={})

    def score(certificates, found):
        clock.now += 5.0
        count = (len(certificates), len(found))
        arrays = (np.ones(count), np.ones(count, bool), np.ones(count), np.ones(count, bool))
        return arrays, ({}, {}, {})

    search._score = score
    derive = search.oracle._derive

    def slow(params):
        clock.now += 1.0
        return derive(params)

    search.oracle._derive = slow
    assert search.add([dict(genome) for genome in cases.SEEDS]) == [0, 1, 2]
    assert search.phase_seconds == {"legality": 4.0, "prediction": 5.0}
    # Requests the search holds already cost no derivation and no scoring.
    assert search.add([dict(cases.SEEDS[0])]) == [0]
    assert search.phase_seconds == {"legality": 4.0, "prediction": 5.0}
    # A derivation that raises is counted up to there, and the next block starts clean.
    def broken(params):
        clock.now += 2.0
        raise RuntimeError("the generator failed")

    search.oracle._derive = broken
    with pytest.raises(RuntimeError, match="the generator failed"):
        search.add([dict(cases.SEEDS[0], du=128)])
    assert search.phase_seconds == {"legality": 6.0, "prediction": 5.0}
    assert search._phase is None and len(search.kernels) == 3


# --- the record --------------------------------------------------------------------------------


def test_only_the_record_of_an_open_ended_search_holds_the_times(monkeypatch, tmp_path):
    flag = tmp_path / "STOP"
    monkeypatch.setenv(stop.FILE_ENV, str(flag))
    script = cases.Script(above=(3,), events={2: lambda _search: flag.write_text("")})
    record, search = cases.search(
        monkeypatch, tmp_path / "open", script, open_ended=1, **SMALL
    )
    seconds = record["phase_seconds"]
    assert list(seconds) == ["legality", "prediction"]  # by name, as a report reads them
    assert all(type(value) is float and value >= 0.0 for value in seconds.values())
    assert all(round(value, 2) == value for value in seconds.values())
    assert seconds == {
        name: round(value, 2) for name, value in sorted(search.phase_seconds.items())
    }
    assert sum(seconds.values()) <= record["elapsed_s"] + 0.02
    # A search with a round limit counts its time all the same and records none of it: its
    # record holds nothing that two builds of one library differ in.
    flag.unlink()
    record, search = cases.search(monkeypatch, tmp_path / "bounded", script, **SMALL)
    assert "phase_seconds" not in record
    assert set(search.phase_seconds) == {"legality", "prediction"}


def test_the_times_of_a_record_are_those_the_search_counted(monkeypatch, tmp_path):
    """Every block a search enters reads the clock twice. With a clock that moves a quarter
    of a second at each reading, the record holds a quarter of a second for each block."""
    state = types.SimpleNamespace(now=0.0, readings=0)

    def monotonic():
        state.readings += 1
        state.now += 0.25
        return state.now

    cases.install(monkeypatch, cases.Script(above=(0,)))
    blocks = {"legality": 0, "prediction": 0}
    phase = synth.Synthesis.phase

    def counted(self, name):
        if self._phase is None:
            blocks[name] += 1
        return phase(self, name)

    monkeypatch.setattr(cases.Search, "phase", counted)
    monkeypatch.setattr(synth, "time", types.SimpleNamespace(monotonic=monotonic))
    record = synth.synthesize(
        cases.ARCH,
        cases.LABEL,
        cases.LAYOUT,
        tmp_path,
        progress=lambda _message: None,
        open_ended=1,
        **SMALL,
    )
    assert record["outcome"] == "built" and blocks["legality"] > 3 and blocks["prediction"] > 3
    assert record["phase_seconds"] == {
        "legality": 0.25 * blocks["legality"],
        "prediction": 0.25 * blocks["prediction"],
    }
