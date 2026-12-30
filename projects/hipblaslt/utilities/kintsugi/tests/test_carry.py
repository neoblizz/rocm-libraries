# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Carried kernels. An open-ended search records the searched parameters of its shortlist
(``shortlist_parameters``), and a later search of the same library starts from them (``carry``).
The tests cover what is recorded, that a carried set is held to the search's kernel family and
space before it is derived and can fail no library, that it is derived again under the pins
and refusals of the search and joins the floor's requests, what the record says of it, the
carry directory a command reads under its guard, and the libraries a job gives it to. The
generator and the model are made up (``open_ended_cases``). Nothing needs a GPU.
"""

import json
import os
import types

import pytest
from kintsugi.advisor.zeroshot import coverage, driver, genes, provenance, shares, stop, synth

from . import open_ended_cases as cases
from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator

SMALL = {"generations": 2, "offspring": 2}
PIN = {"kernel_parameters": {"StreamK": 5}}
GUARDED = {"status": "guarded", "violations": 0}
BASE = dict(wt0=1, wt1=1, wg0=1, wg1=1, du=64, pgr=2, lds1=0, sk=0)
SEEDS = [dict(seed) for seed in cases.SEEDS]


@pytest.fixture(autouse=True)
def no_stop_request(monkeypatch):
    monkeypatch.delenv(stop.FILE_ENV, raising=False)
    monkeypatch.delenv(stop.AT_ENV, raising=False)


def earlier(monkeypatch, out, rounds=3, **options):
    """An open-ended search that is stopped in its round ``rounds``; its record, read back
    from JSON as a later search reads it, and the search."""
    flag = out.parent / f"{out.name}.STOP"
    monkeypatch.setenv(stop.FILE_ENV, str(flag))
    script = cases.Script(
        above=(3,), losses=(0.9, 0.8, 0.7), events={rounds: lambda _search: flag.write_text("")}
    )
    record, search = cases.search(monkeypatch, out, script, open_ended=1, **SMALL, **options)
    flag.unlink()
    monkeypatch.delenv(stop.FILE_ENV)
    assert record["rounds"][-1]["stop"] == stop.REQUESTED
    return json.loads(json.dumps(record, default=str)), search


# --- what an open-ended search records ---------------------------------------------------------


def test_an_open_ended_record_holds_the_searched_parameters_of_its_shortlist(
    monkeypatch, tmp_path
):
    record, search = earlier(monkeypatch, tmp_path / "library")
    held = record["shortlist_parameters"]
    assert len(held) > 3 and all(type(genome) is dict for genome in held)
    # Each is the searched parameters of a kernel of the search, and no two are one kernel.
    known = [json.loads(json.dumps(kernel.genome_compact)) for kernel in search.kernels]
    assert all(genome in known for genome in held)
    assert len({json.dumps(genome, sort_keys=True) for genome in held}) == len(held)
    # The selected kernels are among them, with the parameters the library records for them.
    selected = [kernel["searched_parameters"] for kernel in record["kernels"]]
    assert selected and all(genome in held for genome in selected)
    # They are in the order the search derived their kernels. The better starting kernels
    # are among them, with kernels the search found beside them.
    rows = [known.index(genome) for genome in held]
    assert rows == sorted(rows)
    assert SEEDS[1] in held and any(genome["wt1"] > 8 for genome in held)
    # They are the shortlist of the last round and the selected kernels, no more.
    last = record["rounds"][-1]
    assert last["shortlist"] <= len(held) <= last["shortlist"] + last["kernels"]
    # Nothing but searched parameters: what a search can be started from again.
    names = set(cases.SEEDS[0])
    assert all(set(genome) == names for genome in held)
    assert all(type(value) is int for genome in held for value in genome.values())


def test_the_searched_parameters_of_a_pinned_search_carry_the_pin(monkeypatch, tmp_path):
    record, search = earlier(monkeypatch, tmp_path / "library", always_on=PIN)
    held = record["shortlist_parameters"]
    assert held and all(genome["sk"] == 5 for genome in held)
    assert [kernel["searched_parameters"]["sk"] for kernel in record["kernels"]] == [5]
    assert record["required_settings"]["kernel_parameters_verified"] == record["kernel_count"]
    assert all(kernel.state["WorkAssignment"] == "Hybrid" for kernel in search.kernels)


def test_a_search_that_is_not_open_ended_records_no_shortlist(monkeypatch, tmp_path):
    script = cases.Script(above=(3, 0))
    record, _ = cases.search(monkeypatch, tmp_path / "library", script, **SMALL)
    assert "shortlist_parameters" not in record and "carried_starting_kernels" not in record


# --- a later search starts from them -----------------------------------------------------------


def test_a_search_starts_from_the_kernels_an_earlier_one_recorded(monkeypatch, tmp_path):
    record, first = earlier(monkeypatch, tmp_path / "first")
    carry = record["shortlist_parameters"]
    again, second = cases.search(
        monkeypatch, tmp_path / "second", cases.Script(above=(0,)), carry=carry, **SMALL
    )
    found = again["carried_starting_kernels"]
    new = [genome for genome in carry if genome not in SEEDS]
    assert new and 0 < len(carry) - len(new) <= 3
    assert found == {
        "tried": len(carry),
        "sha256": synth.carried_digest(carry),
        "unfit": 0,
        "unfit_reasons": {},
        "legal": len(new),  # the starting kernels among them were held already
        "selection": synth.CARRIED_NOTE,
    }
    # They come after the starting kernels, in the order they were given, each derived again
    # by this search's generator.
    held = [kernel.genome_compact for kernel in second.kernels]
    assert held[:3] == SEEDS[:3]
    assert held[3 : 3 + len(new)] == new
    asked = [json.dumps(params, sort_keys=True) for params in second.oracle.asked]
    for genome in new:
        wanted = second.params([genome], second.instruction)[0]
        assert json.dumps(wanted, sort_keys=True) in asked
    assert second.oracle is not first.oracle
    assert again["starting_kernels_legal"] == 3 and again["starting_kernels_refused"] == 1
    assert again["map_elites"]["legal_kernels"] >= 3 + len(new)
    # They were derived before the sizes were made, and before any starting kernel, so the
    # floor of the size domain counts them. Its own requests are the seeds, as before.
    assert second.floor_seeds == SEEDS == second.seeds
    states = [kernel.state for kernel in second.kernels[3 : 3 + len(new)]]
    assert states and all(state in second.floor_known for state in states)
    first_asked = asked[: len(second.floor_known)]
    assert sorted(first_asked) == sorted(
        json.dumps(params, sort_keys=True) for params in second.requests(carry)[1]
    )
    # Each was derived once: the search took the answers the generator had given.
    assert len(asked) == len(set(asked)) == second.oracle.derived
    # The best of them is this library's kernel at once, where the starting kernels alone
    # would have given a narrower one.
    best = max(carry, key=lambda genome: genome["wt1"])
    assert again["kernels"][0]["searched_parameters"]["wt1"] >= best["wt1"]
    # The search is not open-ended, so it records none for a later one.
    assert "shortlist_parameters" not in again and again["search"] == dict(
        seed=20261225, **SMALL
    )


def test_an_open_ended_search_goes_on_from_the_one_before(monkeypatch, tmp_path):
    """Search after search of one library, each open-ended and each starting from the record
    of the one before, as a run in time slices does. No kernel is lost between them."""
    record, _ = earlier(monkeypatch, tmp_path / "slice0", rounds=1)
    widest = []
    widest.append(max(genome["wt1"] for genome in record["shortlist_parameters"]))
    for number in (1, 2, 3):
        carry = record["shortlist_parameters"]
        out = tmp_path / f"slice{number}"
        record, search = earlier(monkeypatch, out, rounds=1, carry=carry)
        found = record["carried_starting_kernels"]
        assert found["tried"] == len(carry) and found["unfit"] == 0
        assert found["legal"] == len([genome for genome in carry if genome not in SEEDS])
        held = [json.loads(json.dumps(kernel.genome_compact)) for kernel in search.kernels]
        assert all(genome in held for genome in carry)
        widest.append(max(genome["wt1"] for genome in record["shortlist_parameters"]))
        assert record["search"]["open_ended"] == 1
    # The best kernel a slice held is held by every slice after it.
    assert widest == sorted(widest) and len(widest) == 4


def test_the_floor_is_given_the_kernels_the_generator_derived_before_it(monkeypatch):
    """``kernel_floor`` hands the derivation of the floor its seeds and, as known kernels,
    every kernel the search's generator has derived by then. A search derives its carried
    kernels first, so they are among them and the floor lies at or below each."""
    cases.catalog_free(monkeypatch)
    search = cases.bare()
    search.notes, search.seeds = [], [dict(seed) for seed in cases.SEEDS]
    carried = [dict(BASE), dict(BASE, wt1=4), dict(BASE, du=48)]
    search.oracle.derive_many(search.requests(carried)[1])
    seen = {}

    def derive(found, families, oracle, seeds, **given):
        seen.update(search=found, families=families, oracle=oracle, seeds=seeds, **given)
        return None

    monkeypatch.setattr(synth.floor_module, "derive", derive)
    monkeypatch.setattr(synth.Synthesis, "floor_families", lambda self: ["families"])
    assert search.kernel_floor() is None
    assert seen["search"] is search and seen["families"] == ["families"]
    assert seen["seeds"] == SEEDS and seen["oracle"] is search.oracle
    states = [known.certificate.state for known in seen["known"]]
    # The two that derive, and not the one the generator refuses.
    assert [(state["MacroTile1"], state["DepthU"]) for state in states] == [(16, 64), (64, 64)]
    assert all(known.mine for known in seen["known"])


def test_no_carried_kernel_is_recorded_without_any(monkeypatch, tmp_path):
    for number, carry in enumerate((None, [], ())):
        record, search = cases.search(
            monkeypatch, tmp_path / f"library{number}", carry=carry, **SMALL
        )
        assert "carried_starting_kernels" not in record
        assert search.floor_seeds == SEEDS and search.floor_known == []


# --- a carried set is held to the search before it is derived ----------------------------------

UNFIT = [
    ({}, "leaves out wt0"),
    ({"wt0": 1}, "leaves out wt1"),
    ({key: value for key, value in BASE.items() if key != "lds1"}, "leaves out lds1"),
    # a vector kernel's parameters, given to a library of matrix-instruction kernels
    (
        dict(tt0=4, tt1=4, wg0=16, wg1=16, lsu=1, du=32, grvw=1, vw=1, pgr=1, gate=0),
        "names 'gate', which no kernel of this family searches",
    ),
    (dict(BASE, tile=3), "names 'tile', which no kernel of this family searches"),
    (dict(BASE, MatrixInstruction=[4, 4, 1, 16]), "names 'MatrixInstruction', which no kernel"),
    (dict(BASE, mi=7), "mi has not the type of the searched parameter"),
    (dict(BASE, mi=[]), "mi has not the type of the searched parameter"),
    (dict(BASE, mi=[16, 16, 4]), "mi has not the type of the searched parameter"),
    (dict(BASE, mi=[16, 16, 4, 1, 1]), "mi has not the type of the searched parameter"),
    (dict(BASE, mi=[16, 16, 4.0, 1]), "mi has not the type of the searched parameter"),
    (dict(BASE, mi="16x16x4x1"), "mi has not the type of the searched parameter"),
    (dict(BASE, sk=True), "sk has not the type of the searched parameter"),
    (dict(BASE, sk="5"), "sk has not the type of the searched parameter"),
    (dict(BASE, du=64.0), "du has not the type of the searched parameter"),
    (dict(BASE, du=None), "du has not the type of the searched parameter"),
    (dict(BASE, wt0=True), "wt0 has not the type of the searched parameter"),
    (dict(BASE, wg1=[1]), "wg has not the type of the searched parameter"),
    (dict(BASE, lsu="2"), "lsu has not the type of the searched parameter"),
    (dict(BASE, swap=1), "swap has not the type of the searched parameter"),
    (dict(BASE, dual=0), "dual has not the type of the searched parameter"),
    (dict(BASE, dtl=True), "dtl has not the type of the searched parameter"),
    (dict(BASE, grvw=[1]), "grvw has not the type of the searched parameter"),
    (dict(BASE, wt0=0), "wt0 is no size"),
    (dict(BASE, wt1=-4), "wt1 is no size"),
    (dict(BASE, wg0=0), "wg is no size"),
    (dict(BASE, wg1=-1), "wg is no size"),
    ("wt0", "not a mapping of searched parameters"),
    (None, "not a mapping of searched parameters"),
    ([1, 2], "not a mapping of searched parameters"),
    (7, "not a mapping of searched parameters"),
]


@pytest.mark.parametrize("genome, why", UNFIT, ids=[str(index) for index in range(len(UNFIT))])
def test_a_set_that_is_no_parameter_set_of_the_family_is_unfit(genome, why):
    search = cases.bare()
    assert search.unfit(genome).startswith(why)
    assert search.carried([genome]) == ([], {search.unfit(genome): 1})
    assert search.oracle.asked == [] and search.kernels == []


@pytest.mark.parametrize(
    "genome",
    [
        dict(BASE),
        {key: value for key, value in BASE.items() if key != "sk"},
        dict(BASE, mi=[32, 32, 2, 1]),
        dict(BASE, mi=(4, 4, 1, 16)),
        dict(BASE, lsu=2, swap=True, dtl=1, tlds=0, dtva=False, dual=True, grvw=0, sk=5),
    ],
)
def test_a_parameter_set_of_the_family_is_taken(genome):
    search = cases.bare()
    assert search.unfit(genome) is None
    assert search.carried([genome]) == ([genome], {})


def test_the_genes_a_set_must_name_are_those_its_parameters_cannot_do_without():
    """``REQUIRED_GENES`` is what ``mi_params`` and ``mac_params`` read without a default, and
    nothing more: every other gene has one."""
    mac = dict(tt0=4, tt1=4, wg0=16, wg1=16, lsu=1, du=32, grvw=1, vw=1, pgr=1)
    for mode, whole, params in (
        ("mi", BASE, lambda genome: synth.mi_params(genome, [16, 16, 4, 1])),
        ("mac", mac, synth.mac_params),
    ):
        needed = synth.REQUIRED_GENES[mode]
        assert set(needed) <= set(whole)
        least = {name: whole[name] for name in needed}
        assert params(least)["DepthU"] == whole["du"]
        for name in needed:
            with pytest.raises(KeyError):
                params({key: value for key, value in least.items() if key != name})
    searched = set(genes.genes_of("mi")) - {"wg"} | {"wg0", "wg1"}
    assert set(synth.REQUIRED_GENES["mi"]) <= searched and set(BASE) <= searched


def test_a_set_is_held_to_the_space_the_search_opened():
    """Every gene a set names is asked of the space (``Space.admits``), the wave group as its
    pair and a gene the set leaves out not at all, and one value the space does not take
    makes the set unfit."""
    search = cases.bare()
    asked = []

    def admits(item, value):
        asked.append((item.key, value))
        return not (item.key == "du" and value > 512) and not (item.key == "mi" and value[0] == 4)

    search.space = types.SimpleNamespace(admits=admits)
    genome = dict(BASE, mi=[32, 32, 2, 1], swap=True)
    assert search.unfit(genome) is None
    # The wave tile and the wave group have no domain: the space reaches them by moves, and
    # the generator bounds them kernel by kernel.
    assert sorted(asked, key=str) == sorted(
        [
            ("mi", [32, 32, 2, 1]),
            ("du", 64),
            ("pgr", 2),
            ("lds1", 0),
            ("sk", 0),
            ("swap", True),
        ],
        key=str,
    )
    assert search.unfit(dict(BASE, du=1024)) == "du has a value this search does not take"
    foreign = dict(BASE, mi=[4, 4, 1, 16])
    assert search.unfit(foreign) == "mi has a value this search does not take"
    taken, unfit = search.carried([genome, foreign, dict(BASE, du=1024), dict(BASE)])
    assert taken == [genome, dict(BASE)]
    assert unfit == {
        "mi has a value this search does not take": 1,
        "du has a value this search does not take": 1,
    }
    # A value of the wrong type is unfit before the space is asked of it.
    asked.clear()
    assert search.unfit(dict(BASE, du="64")) == "du has not the type of the searched parameter"
    assert ("du", "64") not in asked


@needs_generator
def test_the_space_of_the_generator_takes_its_own_sets_and_no_foreign_shape():
    """With the catalog's space: the seeds of the family are fit, and a shape the search does
    not use, a depth outside the registry, a wave group no thread count holds and a Stream-K
    mode the registry lacks are not."""
    search = cases.bare()
    search.space = genes.Space("mi", shapes=[[16, 16, 4, 1], [32, 32, 2, 1]])
    seeds = search.space.seeds()
    assert len(seeds) > 50 and all(search.unfit(genome) is None for genome in seeds)
    fit = dict(seeds[0])
    assert search.unfit(dict(fit, mi=[32, 32, 2, 1])) is None
    for change in (
        {"mi": [4, 4, 1, 16]},
        {"mi": [16, 16, 16, 1]},
        {"du": 100_000},
        {"du": 0},
        {"sk": 1},
        {"sk": 9},
        {"pgr": 99},
        {"tlds": 5},
        {"lsu": 3},
    ):
        why = search.unfit(dict(fit, **change))
        assert why and why.endswith("has a value this search does not take"), change
    assert search.unfit(dict(fit, wt0=0)) == "wt0 is no size"
    assert search.unfit(dict(fit, wg0=7, wg1=11)) is None  # the generator's to refuse


def test_unfit_sets_are_counted_and_left_out_and_cannot_fail_the_library(monkeypatch, tmp_path):
    good = [dict(BASE), dict(BASE, wt1=4), dict(BASE, mi=[32, 32, 2, 1])]
    carry = [genome for genome, _ in UNFIT] + good + [dict(BASE)]
    record, search = cases.search(
        monkeypatch, tmp_path / "library", cases.Script(above=(0,)), carry=carry, **SMALL
    )
    assert record["outcome"] == "built" and record["selection_check"]["passes"] is True
    found = record["carried_starting_kernels"]
    assert found["tried"] == len(carry) == len(UNFIT) + 4
    assert found["unfit"] == len(UNFIT) + 1 and found["legal"] == 3
    assert sum(found["unfit_reasons"].values()) <= found["unfit"]
    assert len(found["unfit_reasons"]) == 8  # the most frequent reasons
    counts = list(found["unfit_reasons"].values())
    assert counts == sorted(counts, reverse=True) and counts[0] == 6
    assert list(found["unfit_reasons"])[:4] == [
        "mi has not the type of the searched parameter",
        "not a mapping of searched parameters",
        "du has not the type of the searched parameter",
        "sk has not the type of the searched parameter",
    ]
    assert list(found["unfit_reasons"].values())[:4] == [6, 4, 2, 2]
    # None of the unfit sets reached the generator, and the fit ones were derived once each.
    assert search.oracle.derived == 4 + 3 + search.fresh
    held = [kernel.genome_compact for kernel in search.kernels]
    assert held[3:6] == good
    assert search.floor_seeds == SEEDS and len(search.floor_known) == 3
    assert [kernel.state for kernel in search.kernels[3:6]] == search.floor_known
    assert found["sha256"] == synth.carried_digest(carry)


def test_a_set_given_twice_is_derived_once(monkeypatch, tmp_path):
    twice = dict(BASE, wt1=3)
    carry = [twice, dict(BASE), dict(twice), dict(BASE, wt1=3, sk=0)]
    record, search = cases.search(
        monkeypatch, tmp_path / "library", cases.Script(above=(0,)), carry=carry, **SMALL
    )
    found = record["carried_starting_kernels"]
    assert (found["tried"], found["unfit"], found["legal"]) == (4, 2, 2)
    assert found["unfit_reasons"] == {"given more than once": 2}
    assert len(search.floor_known) == 2 and search.oracle.derived == 4 + 2 + search.fresh


# --- a carried kernel is derived again, under the search's pins and refusals -------------------


def test_a_carried_set_cannot_bypass_a_pin(monkeypatch, tmp_path):
    """Under a required StreamK 5, a carried set that names another mode is derived with the
    pin, and one whose kernel TensileLite derives without the pin is refused like any other
    candidate."""
    carry = [
        dict(BASE, sk=0),  # names no Stream-K
        dict(BASE, wt1=3, sk=3),  # names another mode
        dict(BASE, wt1=5),
        dict(BASE, wt1=6, lds1=1),  # the generator derives this one without Stream-K
    ]
    record, search = cases.search(
        monkeypatch,
        tmp_path / "library",
        cases.Script(above=(0,)),
        carry=carry,
        always_on=PIN,
        **SMALL,
    )
    found = record["carried_starting_kernels"]
    assert (found["tried"], found["unfit"], found["legal"]) == (4, 0, 3)
    held = {json.dumps(kernel.genome_compact, sort_keys=True): kernel for kernel in search.kernels}
    for genome in carry[:3]:
        kernel = held[json.dumps(dict(genome, sk=5), sort_keys=True)]
        assert kernel.state["TileProcessingStrategy"] == "StreamK"
        assert kernel.state["WorkAssignment"] == "Hybrid"
    assert all(kernel.genome_compact["sk"] == 5 for kernel in search.kernels)
    assert all(kernel.state["WorkAssignment"] == "Hybrid" for kernel in search.kernels)
    assert not [kernel for kernel in search.kernels if kernel.genome_compact["lds1"]]
    assert search.refusals["the generator dropped the pinned StreamK"] == 1
    # The request itself carried the pin, whatever the set named.
    requests = [params for params in search.oracle.asked if params["1LDSBuffer"] == 1]
    assert [params["StreamK"] for params in requests] == [5]
    assert all(params.get("StreamK") == 5 for params in search.oracle.asked)
    assert all("GlobalSplitU" not in params for params in search.oracle.asked)
    # The floor counts the three that derive with the pin, as the search asked them.
    assert len(search.floor_known) == 4  # the generator derived the fourth, without the pin
    assert [state["WorkAssignment"] for state in search.floor_known].count("Hybrid") == 3
    assert record["required_settings"]["kernel_parameters_verified"] == record["kernel_count"]
    assert all(kernel["searched_parameters"]["sk"] == 5 for kernel in record["kernels"])


def test_a_carried_set_cannot_bypass_a_refusal_of_the_generator(monkeypatch, tmp_path):
    carry = [dict(BASE, du=48), dict(BASE, wt1=3), dict(BASE, du=48, wt1=3)]
    record, search = cases.search(
        monkeypatch, tmp_path / "library", cases.Script(above=(0,)), carry=carry, **SMALL
    )
    found = record["carried_starting_kernels"]
    assert (found["tried"], found["unfit"], found["legal"]) == (3, 0, 1)
    assert search.refusals["rules: DepthU 48 is no power of two"] == 2
    assert not [kernel for kernel in search.kernels if kernel.state["DepthU"] == 48]
    assert record["starting_kernels_refused"] == 1  # of the search's own starting kernels
    assert record["map_elites"]["refused"] == 3
    assert record["refusals_top"]["rules: DepthU 48 is no power of two"] == 2


def test_a_carried_set_cannot_bypass_the_known_defect_refusal(monkeypatch, tmp_path):
    """The kernel ``synth.KNOWN_DEFECTS`` names, carried into a search of its library, is
    refused as it is when the search finds it itself. Carried into the library of another
    layout it is a kernel like any other."""
    carry = [dict(cases.DEFECT), dict(cases.DEFECT, du=32)]
    record, search = cases.search(
        monkeypatch,
        tmp_path / "defect",
        cases.Script(above=(0,)),
        target=cases.DEFECT_OF,
        carry=carry,
        **SMALL,
    )
    found = record["carried_starting_kernels"]
    assert (found["tried"], found["unfit"], found["legal"]) == (2, 0, 1)
    assert record["known_defects_refused"] == 1 and search.known_defects == 1
    fields = ("MatrixInstruction", "MacroTile0", "MacroTile1", "DepthU")
    tiles = [[kernel.state[name] for name in fields] for kernel in search.kernels]
    assert [[4, 4, 1, 16], 4, 64, 32] in tiles and [[4, 4, 1, 16], 4, 64, 16] not in tiles
    why = synth.KNOWN_DEFECTS[0][-1]
    assert search.refusals[why[:90]] == 1 and record["refusals_top"][why[:90]] == 1
    assert record["outcome"] == "built"
    arch, label, _ = cases.DEFECT_OF
    record, search = cases.search(
        monkeypatch,
        tmp_path / "plain",
        cases.Script(above=(0,)),
        target=(arch, label, "NN"),
        carry=carry,
        **SMALL,
    )
    assert record["carried_starting_kernels"]["legal"] == 2
    assert "known_defects_refused" not in record and search.known_defects == 0


# --- what the record says of what was carried in -----------------------------------------------


def test_the_digest_of_the_carried_sets_follows_their_order_and_content():
    sets = [dict(BASE), dict(BASE, wt1=2)]
    digest = synth.carried_digest(sets)
    assert len(digest) == 64 and digest == synth.carried_digest(json.loads(json.dumps(sets)))
    reordered = [{key: genome[key] for key in reversed(list(genome))} for genome in sets]
    assert synth.carried_digest(reordered) == digest  # the keys of a set have no order
    assert synth.carried_digest(sets[::-1]) != digest
    assert synth.carried_digest(sets[:1]) != digest
    assert synth.carried_digest([dict(BASE), dict(BASE, wt1=3)]) != digest
    # Sets no file gave (not JSON) still have a digest, and fail nothing.
    odd = [{1: 2, "a": 3}, {("x",): object}]
    assert len(synth.carried_digest(odd)) == 64


def test_the_record_says_where_the_carried_kernels_were_selected(monkeypatch, tmp_path):
    """The carried kernels were shortlisted by earlier searches on sizes this record does
    not hold, and the record says so beside their count and digest."""
    record, _ = cases.search(
        monkeypatch, tmp_path / "library", cases.Script(above=(0,)), carry=[dict(BASE)], **SMALL
    )
    found = record["carried_starting_kernels"]
    assert list(found) == ["tried", "sha256", "unfit", "unfit_reasons", "legal", "selection"]
    assert found["selection"] == synth.CARRIED_NOTE
    for word in ("earlier searches", "training sizes", "does not hold", "final test"):
        assert word in synth.CARRIED_NOTE, word
    said = " ".join(synth.synthesize.__doc__.split())
    for word in ("``carry``", "carried_starting_kernels", "about 4,100 sizes", "stop time"):
        assert word in said, word


# --- the carry directory -----------------------------------------------------------------------


def write(root, cells):
    for (folder, tag), parameters in cells.items():
        (root / folder).mkdir(parents=True, exist_ok=True)
        (root / folder / f"{tag}.json").write_text(json.dumps({"parameters": parameters}))


def test_read_carry_reads_a_file_for_each_library(tmp_path):
    case = "TN_blk32_ue8m0_32_8_ext_blk32_ue8m0_32_8_ext_column_column"  # an MX library's tag
    cells = {
        ("f32_f32_f32", "TN"): [dict(BASE)],
        ("f32_f32_f32", "NN"): [dict(BASE), dict(BASE, wt1=2)],
        ("f8_bf16_f32", case): [dict(BASE)],
    }
    root = tmp_path / "pool"
    write(root, cells)
    write(root, {("f16_f16_f32", "NN"): []})  # no set: no entry
    (root / "notes.json").write_text("{}")  # beside the type directories: not read
    (root / "f32_f32_f32" / "TN.txt").write_text("not JSON")  # no .json: not read
    (root / "f32_f32_f32" / "TT.json").write_text(
        json.dumps({"parameters": [dict(BASE)], "updated": 12.5, "from": "f32->f32/f32"})
    )
    found = driver.read_carry(root)
    assert found == {**cells, ("f32_f32_f32", "TT"): [dict(BASE)]}
    assert driver.read_carry(str(root)) == found
    empty = tmp_path / "empty"
    empty.mkdir()
    assert driver.read_carry(empty) == {}


@pytest.mark.parametrize(
    "content",
    [
        "",
        "not JSON",
        "{",
        "[]",
        "[{}]",
        "7",
        "null",
        "{}",
        '{"parameters": null}',
        '{"parameters": {}}',
        '{"parameters": "wt0"}',
        '{"parameters": [1]}',
        '{"parameters": [{}, []]}',
        '{"parameters": [{}, null]}',
        '{"shortlist_parameters": [{}]}',
        b"\xff\xfe\x00",
    ],
)
def test_read_carry_refuses_a_malformed_file(tmp_path, content):
    root = tmp_path / "pool"
    write(root, {("a", "NN"): [dict(BASE)]})
    path = root / "a" / "TN.json"
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content)
    with pytest.raises(ValueError):
        driver.read_carry(root)


def test_read_carry_refuses_what_is_no_directory_of_regular_files(tmp_path):
    root = tmp_path / "pool"
    with pytest.raises(ValueError, match="not a directory"):
        driver.read_carry(root)
    (tmp_path / "file").write_text("{}")
    with pytest.raises(ValueError, match="not a directory"):
        driver.read_carry(tmp_path / "file")
    write(root, {("a", "NN"): [dict(BASE)]})
    elsewhere = tmp_path / "elsewhere"
    write(elsewhere, {("b", "NN"): [dict(BASE, wt1=2)]})
    # A link to a file, a directory, a link that leads nowhere and a pipe are no regular files.
    # None is opened: a pipe without a writer would never answer.
    for name, make in (
        ("linked", lambda path: path.symlink_to(elsewhere / "b" / "NN.json")),
        ("folder", lambda path: path.mkdir()),
        ("dangling", lambda path: path.symlink_to(tmp_path / "nowhere.json")),
        ("pipe", lambda path: os.mkfifo(path)),
    ):
        path = root / "a" / f"{name}.json"
        make(path)
        with pytest.raises(ValueError, match=r"a/\w+\.json is no regular file"):
            driver.read_carry(root)
        if path.is_dir() and not path.is_symlink():
            path.rmdir()
        else:
            path.unlink()
    assert driver.read_carry(root) == {("a", "NN"): [dict(BASE)]}
    # A linked type directory is not entered: nothing is read but what stands in the directory.
    (root / "b").symlink_to(elsewhere / "b")
    assert driver.read_carry(root) == {("a", "NN"): [dict(BASE)]}


# --- the command reads it under its guard ------------------------------------------------------


def _session(monkeypatch):
    fakes.install(monkeypatch)
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )


def test_the_command_gives_the_carried_kernels_to_the_build_and_audits_the_reads(
    monkeypatch, tmp_path, capsys
):
    _session(monkeypatch)
    pool = tmp_path / "pool"
    cells = {("a", "NN"): [dict(BASE)], ("a", "TT"): [dict(BASE, wt1=2), dict(BASE, wt1=3)]}
    write(pool, cells)
    given = {}
    build = driver.build_all

    def build_all(arch, out_dir, **options):
        given.update(options)
        return build(arch, out_dir, **options)

    monkeypatch.setattr(driver, "build_all", build_all)
    out = tmp_path / "jobs" / "new"  # not beside the pool: what stands beside a job is denied
    assert driver.main(["--arch", "gfx1201", "--out", str(out), "--carry", str(pool)]) == 0
    assert given["carry"] == cells and given["options"] is None
    assert "CHECKS PASSED" in capsys.readouterr().out
    # Every file of the directory that was read is in the audit of the session.
    audit = fakes.load(out / "library-free-audit.json")
    assert audit["clean"] is True and audit["violations"] == []
    for folder, tag in cells:
        assert str(pool / folder / f"{tag}.json") in audit["paths"]
    assert str(pool) in audit["paths"] and str(pool / "a") in audit["paths"]
    # The job records no carry among its options: a library's record holds what it took.
    job = fakes.load(out / "zero-shot-job.json")
    assert "carry" not in job["options"] and "carry" not in job["provenance"]["search"]


def test_the_command_refuses_a_carry_directory_its_guard_denies(monkeypatch, tmp_path, capsys):
    """The session of a job may not read an earlier job beside it. Carried kernels kept
    there, or reached through a link from elsewhere, are refused before the job is made."""
    _session(monkeypatch)
    jobs = tmp_path / "jobs"
    earlier_job = jobs / "old"
    write(earlier_job / "pool", {("a", "NN"): [dict(BASE)]})
    out = jobs / "new"
    refused = "the file-read guard of this command refuses to read"
    command = ["--arch", "gfx1201", "--out", str(out), "--carry"]
    with pytest.raises(SystemExit) as stopped:
        driver.main([*command, str(earlier_job / "pool")])
    said = capsys.readouterr().err
    assert stopped.value.code == 2 and refused in said and str(earlier_job) in said
    assert not out.exists()
    assert "keep the carried kernels elsewhere" in said
    # So is a directory that stands beside the job, as every directory there is.
    beside = jobs / "pool"
    write(beside, {("a", "NN"): [dict(BASE)]})
    with pytest.raises(SystemExit) as stopped:
        driver.main([*command, str(beside)])
    said = capsys.readouterr().err
    assert stopped.value.code == 2 and refused in said and f"read {beside} (" in said
    assert not out.exists()
    # A directory elsewhere whose file is a link into the earlier job is no regular file.
    pool = tmp_path / "pool"
    (pool / "a").mkdir(parents=True)
    (pool / "a" / "NN.json").symlink_to(earlier_job / "pool" / "a" / "NN.json")
    with pytest.raises(SystemExit) as stopped:
        driver.main([*command, str(pool)])
    said = capsys.readouterr().err
    assert stopped.value.code == 2 and "NN.json is no regular file" in said and not out.exists()
    # A whole directory that is a link into the earlier job is read where it leads, and denied.
    linked = tmp_path / "linked"
    linked.symlink_to(earlier_job / "pool")
    with pytest.raises(SystemExit) as stopped:
        driver.main([*command, str(linked)])
    assert stopped.value.code == 2 and refused in capsys.readouterr().err and not out.exists()


@pytest.mark.parametrize(
    "content, why",
    [
        (None, "not a directory"),
        ("{", "Expecting property name"),
        ('{"parameters": [1]}', "does not hold a list of searched parameter sets"),
    ],
)
def test_the_command_refuses_a_malformed_carry_before_it_makes_the_job(
    monkeypatch, tmp_path, capsys, content, why
):
    _session(monkeypatch)
    pool = tmp_path / "pool"
    if content is not None:
        (pool / "a").mkdir(parents=True)
        (pool / "a" / "NN.json").write_text(content)
    out = tmp_path / "jobs" / "new"
    with pytest.raises(SystemExit) as stopped:
        driver.main(["--arch", "gfx1201", "--out", str(out), "--carry", str(pool)])
    said = capsys.readouterr().err
    assert stopped.value.code == 2 and f"--carry {pool}" in said and why in said
    assert "file-read guard" not in said and not out.exists()


@pytest.mark.parametrize("part", [("--share", "1/2"), ("--merge-shares", "2")])
def test_carried_kernels_are_not_for_a_job_built_as_shares(monkeypatch, tmp_path, capsys, part):
    _session(monkeypatch)
    pool = tmp_path / "pool"
    write(pool, {("a", "NN"): [dict(BASE)]})
    out = tmp_path / "jobs" / "new"
    with pytest.raises(SystemExit) as stopped:
        driver.main(["--arch", "gfx1201", "--out", str(out), "--carry", str(pool), *part])
    assert stopped.value.code == 2
    assert "--carry is not for a job built as shares" in capsys.readouterr().err
    assert not out.exists() and not shares.home(out).exists()


def test_a_build_as_shares_takes_no_carried_kernels(monkeypatch, tmp_path):
    fakes.install(monkeypatch)
    out = (tmp_path / "job").resolve()
    carry = {("a", "NN"): [dict(BASE)]}
    for part in (shares.Share(out, 1, 2), shares.Merge(out, 2)):
        with pytest.raises(ValueError, match="a job built as shares takes no carried kernels"):
            driver.build_all("gfx1201", out, progress=lambda _m: None, shares=part, carry=carry)
    assert not out.exists() and not shares.home(out).exists()


# --- a job gives each library its own ----------------------------------------------------------


def _capturing(monkeypatch, **options):
    """A worker of fakes that keeps what each library was given, by its directory and tag."""
    seen, inner = {}, fakes.worker(**options)

    def worker(arch, label, layout, out_dir, deny, given):
        seen[driver.slug(label), driver._tag(layout, given.get("mx"))] = dict(given)
        return inner(arch, label, layout, out_dir, deny, given)

    monkeypatch.setattr(fakes.Pool, "worker", worker)
    return seen


def _pool_of(job, pool):
    """A carry directory made from the records of ``job`` as a run keeps one: the file of a
    library is named by the directory and the tag of its record. Each holds its own set."""
    cells = {}
    for number, path in enumerate(sorted(job.glob("*/record_*.json"))):
        tag = path.stem[len("record_") :]
        cells[path.parent.name, tag] = [dict(BASE, wt1=number + 1)]
    write(pool, cells)
    return cells


def test_a_job_gives_each_library_the_kernels_carried_for_it(monkeypatch, tmp_path):
    fakes.install(monkeypatch, labels=("a", "f8->b8/f32"))
    seen = _capturing(monkeypatch)
    first = driver.build_all("gfx1201", tmp_path / "first", progress=lambda _m: None)
    assert len(seen) == 8 and not any("carry" in given for given in seen.values())
    cells = _pool_of(tmp_path / "first", tmp_path / "pool")
    assert len(cells) == 8 and set(cells) == set(seen)
    assert ("f8_b8_f32", "TN") in cells and ("a", "NN") in cells
    carry = driver.read_carry(tmp_path / "pool")
    assert carry == cells
    # Two libraries have none: no file, and a file without a set.
    (tmp_path / "pool" / "a" / "NT.json").unlink()
    (tmp_path / "pool" / "a" / "TT.json").write_text(json.dumps({"parameters": []}))
    carry = driver.read_carry(tmp_path / "pool")
    assert set(cells) - set(carry) == {("a", "NT"), ("a", "TT")}
    seen.clear()
    second = driver.build_all(
        "gfx1201",
        tmp_path / "second",
        progress=lambda _m: None,
        carry=carry,
        attestation=lambda: dict(GUARDED),
    )
    assert len(seen) == 8
    for cell, given in seen.items():
        if cell in carry:
            assert given["carry"] == cells[cell], cell
        else:
            assert "carry" not in given, cell
    # The carried sets are a library's, not the job's: its options are the search settings.
    search = {"seed": 20261225, "generations": 40, "offspring": 48}
    assert second["options"] == first["options"] == search
    assert second["verdict"] == {"status": "checks_passed", "reasons": []}
    # A set kept for a library the job does not build goes to none.
    seen.clear()
    others = [("a", "XX"), ("b", "NN"), ("a", "record_NN"), ("A", "NN"), ("gfx1201", "a")]
    driver.build_all(
        "gfx1201",
        tmp_path / "third",
        progress=lambda _m: None,
        carry={cell: [dict(BASE)] for cell in others},
    )
    assert len(seen) == 8 and not any("carry" in given for given in seen.values())


@needs_generator
def test_a_job_gives_an_mx_library_the_kernels_carried_for_its_case(monkeypatch, tmp_path):
    """The file of an MX library is named by the tag of its record, which holds its layout
    and its case. The base library of the same type and layout has its own file."""
    from kintsugi.advisor.zeroshot import mx

    from .test_mx import F8, PRE, case, mx_row

    served = case(F8, "TN", PRE, PRE)
    fakes.install(monkeypatch, labels=(F8,), arch="gfx950")
    monkeypatch.setattr(coverage, "_MX", {"gfx950": {F8: ([mx_row(served)], {})}})
    seen = _capturing(monkeypatch)
    driver.build_all("gfx950", tmp_path / "first", progress=lambda _m: None)
    tag = mx.tag("TN", mx.case_id(served))
    assert len(seen) == 5 and (driver.slug(F8), tag) in seen and tag != "TN"
    assert (tmp_path / "first" / driver.slug(F8) / f"record_{tag}.json").is_file()
    cells = _pool_of(tmp_path / "first", tmp_path / "pool")
    carry = driver.read_carry(tmp_path / "pool")
    assert carry == cells and len(cells) == 5
    seen.clear()
    driver.build_all("gfx950", tmp_path / "second", progress=lambda _m: None, carry=carry)
    assert {cell: given["carry"] for cell, given in seen.items()} == cells
    assert seen[driver.slug(F8), tag]["mx"]["case"] == mx.case_id(served)
    assert seen[driver.slug(F8), tag]["carry"] != seen[driver.slug(F8), "TN"]["carry"]
