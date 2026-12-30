# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Known defects. A kernel TensileLite derives and that is known to compute wrong results on a
target (``synth.KNOWN_DEFECTS``) is refused as a candidate, whatever asks for it. The tests
cover the predicate (exactly the stated kernel, in a library of the type or of a form of it),
the refusal in ``Synthesis.add`` and its place after the pins, and what a record says, of a
library that was written and of one that has no kernel left. One test asks TensileLite for the
stated kernel. The others use a made-up generator (``open_ended_cases``).
"""

import pytest
from kintsugi.advisor.zeroshot import driver, scoring, stop, synth

from . import open_ended_cases as cases
from . import pick_cases
from .advisor_cases import needs_generator

ARCH, LABEL, LAYOUT = cases.DEFECT_OF
WHY = synth.KNOWN_DEFECTS[0][-1]
SMALL = {"generations": 2, "offspring": 2}
# The stated kernel as TensileLite derives it: the fields the predicate reads, and others.
STATE = {
    "MatrixInstruction": [4, 4, 1, 16],
    "MacroTile0": 4,
    "MacroTile1": 64,
    "DepthU": 16,
    "MIWaveTile": [1, 1],
    "MIWaveGroup": [1, 1],
    "TileProcessingStrategy": "StreamK",
    "WorkAssignment": "Hybrid",
    "PrefetchGlobalRead": 2,
}


@pytest.fixture(autouse=True)
def no_stop_request(monkeypatch):
    monkeypatch.delenv(stop.FILE_ENV, raising=False)
    monkeypatch.delenv(stop.AT_ENV, raising=False)


# --- the predicate -----------------------------------------------------------------------------


def test_the_one_known_defect_is_the_stated_kernel_of_gfx950_fp32_tn():
    assert len(synth.KNOWN_DEFECTS) == 1
    arch, label, layout, fields, why = synth.KNOWN_DEFECTS[0]
    assert (arch, label, layout) == ("gfx950", "f32->f32/f32", "TN")
    assert fields == {
        "MatrixInstruction": (4, 4, 1, 16),
        "MacroTile0": 4,
        "MacroTile1": 64,
        "DepthU": 16,
    }
    for word in ("gfx950", "fp32 TN", "[4,4,1,16]", "4x64", "DepthU 16", "wrong results"):
        assert word in why, word
    assert synth.known_defect(ARCH, LABEL, LAYOUT, STATE) == why


def test_the_stated_kernel_is_a_defect_whatever_else_it_holds():
    """The predicate reads the instruction, the macro tile and the depth. A kernel of that
    tile and depth is refused with any schedule, read width or feature."""
    for change in (
        {},
        {"TileProcessingStrategy": "None", "WorkAssignment": "StaticGrid"},
        {"PrefetchGlobalRead": 0, "GlobalReadVectorWidthA": 1, "GlobalReadVectorWidthB": 1},
        {"MatrixInstruction": (4, 4, 1, 16)},
        # A request names nine values, and a derived kernel keeps the first four.
        {"MatrixInstruction": [4, 4, 1, 16, 1, 1, 1, 1, 1]},
        {"SourceSwap": True, "LocalSplitU": 2, "1LDSBuffer": 1},
    ):
        assert synth.known_defect(ARCH, LABEL, LAYOUT, dict(STATE, **change)) == WHY, change


@pytest.mark.parametrize(
    "arch, label, layout",
    [
        ("gfx950", "f32->f32/f32", "NN"),
        ("gfx950", "f32->f32/f32", "NT"),
        ("gfx950", "f32->f32/f32", "TT"),
        ("gfx950", "f32->f32/f32", "CN"),
        ("gfx950", "f32->f32/f32", "tn"),
        ("gfx950", "f32->f32/xf32", "TN"),
        ("gfx950", "f64->f64/f64", "TN"),
        ("gfx950", "f16->f16/f32", "TN"),
        ("gfx950", "f32c->f32c/f32c", "TN"),
        ("gfx950", "f32->f32/f32x", "TN"),
        ("gfx942", "f32->f32/f32", "TN"),
        ("gfx1201", "f32->f32/f32", "TN"),
        ("gfx90a", "f32->f32/f32", "TN"),
        ("gfx9500", "f32->f32/f32", "TN"),
        ("", "f32->f32/f32", "TN"),
    ],
)
def test_the_stated_kernel_is_no_defect_of_another_library(arch, label, layout):
    assert synth.known_defect(arch, label, layout, STATE) is None


@pytest.mark.parametrize(
    "change",
    [
        {"MacroTile0": 8},
        {"MacroTile1": 128},
        {"MacroTile1": 32},
        {"MacroTile0": 64, "MacroTile1": 4},  # the tile the other way round
        {"DepthU": 32},
        {"DepthU": 8},
        {"DepthU": 64},
        {"MatrixInstruction": [16, 16, 4, 1]},
        {"MatrixInstruction": [32, 32, 2, 1]},
        {"MatrixInstruction": [4, 4, 1, 8]},
        {"MatrixInstruction": [4, 4, 4, 16]},
        {"MatrixInstruction": [4, 4, 1]},
        {"MatrixInstruction": []},
        {"MatrixInstruction": None},
    ],
)
def test_another_kernel_of_the_library_is_no_defect(change):
    assert synth.known_defect(ARCH, LABEL, LAYOUT, dict(STATE, **change)) is None


def test_a_kernel_that_lacks_a_field_is_no_defect():
    for name in ("MatrixInstruction", "MacroTile0", "MacroTile1", "DepthU"):
        state = {key: value for key, value in STATE.items() if key != name}
        assert synth.known_defect(ARCH, LABEL, LAYOUT, state) is None, name
    assert synth.known_defect(ARCH, LABEL, LAYOUT, {}) is None


@pytest.mark.parametrize(
    "label", ["f32->f32/f32+OutputAmaxD", "f32->f32/f32+UseScaleAB=Scalar", "f32->f32/f32+a+b"]
)
def test_a_library_of_a_form_of_the_type_refuses_the_kernel_too(label):
    """A form of a type is built from the type's kernels, and the defect is the kernel's."""
    assert synth.known_defect(ARCH, label, LAYOUT, STATE) == WHY
    assert synth.known_defect(ARCH, label, "NN", STATE) is None
    assert synth.known_defect("gfx942", label, LAYOUT, STATE) is None
    assert synth.known_defect(ARCH, label.replace("f32/f32", "f32/xf32"), LAYOUT, STATE) is None


# --- the refusal -------------------------------------------------------------------------------


def test_a_search_refuses_the_known_defect_and_counts_it(monkeypatch):
    cases.catalog_free(monkeypatch)
    search = cases.bare(ARCH, LABEL, LAYOUT)
    assert synth.Synthesis.known_defects == 0 and search.known_defects == 0
    other = [dict(cases.DEFECT, du=32), dict(cases.DEFECT, wt1=2), dict(cases.DEFECT, wg0=2)]
    # The stated kernel, and two more requests whose kernels have its tile and depth.
    stated = [cases.DEFECT, dict(cases.DEFECT, pgr=1), dict(cases.DEFECT, sk=5)]
    rows = search.add([*stated, *other, dict(cases.DEFECT, du=24)])
    assert rows == [0, 1, 2] and len(search.kernels) == 3
    assert [kernel.genome_compact for kernel in search.kernels] == other
    assert search.known_defects == 3 and search.refused == 4
    assert search.refusals == {WHY[:90]: 3, "rules: DepthU 24 is no power of two": 1}
    assert len(WHY[:90]) == 90 and WHY.startswith(WHY[:90])
    # It is refused each time it is asked for, and counted each time.
    new, rows = search._derive_new([cases.DEFECT, other[0]])
    assert new == [] and rows == [0]
    assert search.known_defects == 4 and search.refusals[WHY[:90]] == 4
    # The generator derived it: the refusal is the search's, of a legal kernel.
    assert all(certificate.legal for certificate in search.oracle.cache.values()) is False
    legal = [found.state for found in search.oracle.cache.values() if found.legal]
    defects = [state for state in legal if synth.known_defect(ARCH, LABEL, LAYOUT, state)]
    assert len(legal) == 6 and len(defects) == 3


@pytest.mark.parametrize(
    "target", [(ARCH, LABEL, "NN"), ("gfx942", LABEL, LAYOUT), (ARCH, "f64->f64/f64", LAYOUT)]
)
def test_a_search_of_another_library_takes_the_kernel(monkeypatch, target):
    cases.catalog_free(monkeypatch)
    search = cases.bare(*target)
    assert search.add([cases.DEFECT, dict(cases.DEFECT, du=32)]) == [0, 1]
    assert search.known_defects == 0 and search.refused == 0 and search.refusals == {}


def test_a_search_of_a_form_refuses_the_kernel(monkeypatch):
    cases.catalog_free(monkeypatch)
    search = cases.bare(ARCH, LABEL + "+OutputAmaxD", LAYOUT)
    assert search.add([cases.DEFECT, dict(cases.DEFECT, du=32)]) == [0]
    assert search.known_defects == 1 and search.refusals == {WHY[:90]: 1}


def test_a_pin_the_generator_dropped_is_the_reason_before_the_defect(monkeypatch):
    """The known defects are counted of the candidates that are legal and carry the pins. A
    kernel refused for a pin is counted for the pin."""
    cases.catalog_free(monkeypatch)
    search = cases.bare(ARCH, LABEL, LAYOUT, pins={"StreamK": 5})
    # One LDS buffer: the made-up generator derives the kernel without Stream-K.
    assert search.add([dict(cases.DEFECT, lds1=1), cases.DEFECT]) == []
    assert search.known_defects == 1 and search.refused == 2
    assert search.refusals == {"the generator dropped the pinned StreamK": 1, WHY[:90]: 1}


# --- what the record says ----------------------------------------------------------------------


def test_the_record_counts_the_known_defects_a_search_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(cases, "SEEDS", (*cases.SEEDS, cases.DEFECT, dict(cases.DEFECT, pgr=1)))
    record, search = cases.search(
        monkeypatch,
        tmp_path / "library",
        cases.Script(above=(0,)),
        target=cases.DEFECT_OF,
        **SMALL,
    )
    assert record["outcome"] == "built" and record["known_defects_refused"] == 2
    assert record["starting_kernels_legal"] == 3 and record["starting_kernels_refused"] == 3
    assert record["refusals_top"] == {WHY[:90]: 2, "rules: DepthU 24 is no power of two": 1}
    assert record["map_elites"]["refused"] == 3
    states = [kernel.state for kernel in search.kernels]
    assert not [state for state in states if synth.known_defect(ARCH, LABEL, LAYOUT, state)]
    # The same search of the library of another layout takes them, and its record has no count.
    record, search = cases.search(
        monkeypatch,
        tmp_path / "other",
        cases.Script(above=(0,)),
        target=(ARCH, LABEL, "NN"),
        **SMALL,
    )
    assert "known_defects_refused" not in record and record["starting_kernels_legal"] == 5
    assert record["starting_kernels_refused"] == 1


def test_a_library_whose_starting_kernels_are_all_known_defects_says_so(monkeypatch, tmp_path):
    """No kernel is left, and the record does not blame TensileLite alone: it tells the
    generator's refusals from the kernels the search left out, and keeps the count."""
    monkeypatch.setattr(cases, "SEEDS", (cases.DEFECT, dict(cases.DEFECT, pgr=1)))
    record, search = cases.search(
        monkeypatch, tmp_path / "defects", target=cases.DEFECT_OF, **SMALL
    )
    assert record["outcome"] == "failed" and "logic_file" not in record
    assert record["reason"] == (
        "no starting kernel is left: TensileLite refused 0 and 2 are known defects of the target"
    )
    assert record["known_defects_refused"] == 2 and record["refusals"] == {WHY[:90]: 2}
    assert "rounds" not in record and "phase_seconds" not in record
    assert record["starting_kernels_legal"] == 0 and record["starting_kernels_refused"] == 2
    assert [stage["stage"] for stage in record["timing"]["stages"]][-1] == "seeds"
    row = driver._summary(record)
    assert row["outcome"] == "failed" and row["error"] == record["reason"]
    assert row["refusal"] == (WHY[:90], 2)
    # With a kernel the generator refused among them, and under a required parameter.
    monkeypatch.setattr(cases, "SEEDS", (cases.DEFECT, dict(cases.DEFECT, du=24)))
    record, _ = cases.search(
        monkeypatch,
        tmp_path / "mixed",
        target=cases.DEFECT_OF,
        always_on={"kernel_parameters": {"StreamK": 5}},
        **SMALL,
    )
    assert record["reason"] == (
        "no starting kernel is left: TensileLite refused 1 and 1 are known defects of the "
        "target with the required kernel parameters StreamK=5"
    )
    assert record["known_defects_refused"] == 1


def test_an_open_ended_library_without_a_kernel_keeps_where_its_time_went(monkeypatch, tmp_path):
    monkeypatch.setattr(cases, "SEEDS", (cases.DEFECT,))
    record, _ = cases.search(
        monkeypatch, tmp_path / "library", target=cases.DEFECT_OF, open_ended=1, **SMALL
    )
    assert record["outcome"] == "failed" and record["known_defects_refused"] == 1
    assert set(record["phase_seconds"]) == {"legality"}
    assert record["search"]["open_ended"] == 1 and "shortlist_parameters" not in record


def test_a_library_the_generator_refuses_whole_says_what_it_said_before(monkeypatch, tmp_path):
    """Without a known defect among them the reason is the one a record had, word for word."""
    monkeypatch.setattr(cases, "SEEDS", (dict(cases.DEFECT, du=24), dict(cases.DEFECT, du=48)))
    record, _ = cases.search(monkeypatch, tmp_path / "plain", target=cases.DEFECT_OF, **SMALL)
    assert record["outcome"] == "failed"
    assert record["reason"] == "TensileLite refused every starting kernel"
    assert "known_defects_refused" not in record and "phase_seconds" not in record
    assert record["refusals"] == {
        "rules: DepthU 24 is no power of two": 1,
        "rules: DepthU 48 is no power of two": 1,
    }
    record, _ = cases.search(
        monkeypatch,
        tmp_path / "pinned",
        target=cases.DEFECT_OF,
        always_on={"kernel_parameters": {"StreamK": 3}},
        **SMALL,
    )
    assert record["reason"] == (
        "TensileLite refused every starting kernel with the required kernel parameters StreamK=3"
    )


# --- the kernel as TensileLite derives it ------------------------------------------------------


def _search(layout):
    """A search of gfx950 fp32 as the gfx950 run makes one: Stream-K 5 required and the
    epilogue left to the attachment, on the scorer's reference device."""
    snapshot = scoring.profile(pick_cases.NATIVE, ARCH, pick_cases.reference(ARCH)).snapshot()
    search = synth.Synthesis(
        ARCH,
        LABEL,
        layout,
        progress=lambda _message: None,
        pins={"StreamK": 5},
        epilogue=False,
        profile=snapshot,
    )
    search.choose_mode()
    assert search.mode == "mi", search.mode
    return search


@needs_generator
@pick_cases.needs_scorer
def test_tensilelite_derives_the_stated_kernel_and_the_search_refuses_it():
    """The predicate is held to the kernel itself. TensileLite derives the request of the
    stated kernel for gfx950 fp32 TN as a legal kernel with exactly the fields the predicate
    names, the search refuses it, and it takes the kernel of the next depth. The library of
    another layout takes the stated request."""
    stated = dict(wt0=1, wt1=1, wg0=1, wg1=1, du=16, pgr=2, lds1=0, sk=5, grvw=0, mi=[4, 4, 1, 16])
    deeper = dict(stated, du=32, lsu=2)  # a kernel the run's fp32 TN library holds
    search = _search("TN")
    new, rows = search._derive_new([stated, deeper])
    (certificate,) = search.oracle.derive_many(search.requests([stated])[1])
    assert certificate.legal, certificate.reasons
    state = certificate.state
    assert list(state["MatrixInstruction"])[:4] == [4, 4, 1, 16]
    assert (state["MacroTile0"], state["MacroTile1"], state["DepthU"]) == (4, 64, 16)
    assert synth.known_defect(ARCH, LABEL, "TN", state) == WHY
    assert search.known_defects == 1 and search.refusals[WHY[:90]] == 1
    assert rows == [0] and [found.genome_compact for found in new] == [deeper]
    assert (new[0].state["MacroTile0"], new[0].state["MacroTile1"]) == (4, 64)
    assert new[0].state["DepthU"] == 32
    assert synth.known_defect(ARCH, LABEL, "TN", new[0].state) is None
    other = _search("NN")
    new, rows = other._derive_new([stated])
    assert rows == [0] and other.known_defects == 0 and other.refusals == {}
    assert (new[0].state["MacroTile0"], new[0].state["MacroTile1"]) == (4, 64)
    assert new[0].state["DepthU"] == 16
