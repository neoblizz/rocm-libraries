# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The search extension ``attach_in_search``. With required epilogue features, a search that
sets it runs under the problem type its library is published with, so a kernel that cannot
carry the features is no candidate. The tests cover that a search without the extension is
made as it was, what a record says of a search with it, the all-or-none rule of
``Synthesis._search_attached`` on a made-up generator, and the problem type a search of
TensileLite's generator runs under.
"""

import types

import pytest
from kintsugi.advisor.zeroshot import always_on, scoring, stop, synth
from kintsugi.advisor.zeroshot import oracle as oracle_module

from . import open_ended_cases as cases
from . import pick_cases
from .advisor_cases import needs_generator

SMALL = {"generations": 2, "offspring": 2}
FIELDS = {
    "Activation": {"Activation": True, "ActivationType": "hipblaslt_all"},
    "UseBias": {"UseBias": 1},
}
SHAPES = [[16, 16, 4, 1], [32, 32, 2, 1]]


@pytest.fixture(autouse=True)
def no_stop_request(monkeypatch):
    monkeypatch.delenv(stop.FILE_ENV, raising=False)
    monkeypatch.delenv(stop.AT_ENV, raising=False)


# --- a search without the extension is made as it was ------------------------------------------


def test_a_search_is_given_the_extension_only_where_it_is_set(monkeypatch, tmp_path):
    record, search = cases.search(monkeypatch, tmp_path / "plain", **SMALL)
    assert "attach_in_search" not in search.given and "attach_in_search" not in record["search"]
    # It is made with what a search was made with before there were extensions.
    assert sorted(search.given) == sorted(
        ["progress", "epilogue", "mx", "observed", "profile", "post_selection"]
    )
    assert "searched_with_epilogue" not in record and search.searched_with == ()
    record, search = cases.search(monkeypatch, tmp_path / "off", attach_in_search=0, **SMALL)
    assert "attach_in_search" not in search.given and "attach_in_search" not in record["search"]
    record, search = cases.search(monkeypatch, tmp_path / "on", attach_in_search=1, **SMALL)
    assert search.given["attach_in_search"] == 1
    assert record["search"] == {"seed": 20261225, **SMALL, "attach_in_search": 1}
    # Without a required epilogue feature there is nothing to search with.
    assert search.given["post_selection"] == () and "searched_with_epilogue" not in record
    both, search = cases.search(
        monkeypatch, tmp_path / "both", open_ended=1, attach_in_search=1, **SMALL
    )
    assert both["search"] == {"seed": 20261225, **SMALL, "open_ended": 1, "attach_in_search": 1}
    assert synth.Synthesis.searched_with == ()


def test_the_record_names_the_features_a_search_ran_with(monkeypatch, tmp_path):
    def attach(arch, oracle, selected, patterns):
        return None, None, {"attached": [], "refused": {}, "trials": 0, "derivations": 0}

    settings = {"epilogue": ["UseBias", "Activation"]}
    cases.install(monkeypatch)
    monkeypatch.setattr(synth.always_on_module, "attach", attach)
    options = dict(progress=lambda _message: None, always_on=settings, **SMALL)
    out = tmp_path / "library"
    out.mkdir()
    target = (cases.ARCH, cases.LABEL, cases.LAYOUT)
    record = synth.synthesize(*target, out, attach_in_search=1, **options)
    search = cases.Search.made[-1]
    assert search.given["post_selection"] == ("Activation", "UseBias")
    assert search.given["epilogue"] is False and search.given["attach_in_search"] == 1
    assert record["searched_with_epilogue"] == ["Activation", "UseBias"]
    assert record["search"]["attach_in_search"] == 1 and record["outcome"] == "built"
    # The same request without the extension searches without them, as before.
    record = synth.synthesize(*target, out, **options)
    search = cases.Search.made[-1]
    assert "attach_in_search" not in search.given and search.given["epilogue"] is False
    assert "searched_with_epilogue" not in record and "attach_in_search" not in record["search"]


# --- all the features, or none -----------------------------------------------------------------


class Attached:
    """What stands in for the oracle of the published type: it refuses a type that holds
    ``Refused``."""

    made = []

    def __init__(self, arch, fields):
        if fields.get("Refused"):
            raise oracle_module.ProblemRefused("TensileLite refused the problem type: no")
        self.arch, self.requested_type = arch, dict(fields)
        Attached.made.append(self)


def legal(*flags):
    return [types.SimpleNamespace(legal=bool(flag)) for flag in flags]


def attached_search(monkeypatch, with_features, without, fields=FIELDS, requested=None):
    """A search that is only what ``_search_attached`` reads. Its probe answers
    ``with_features`` for the oracle of the published type and ``without`` for its own, two
    matrix-instruction kernels first and then the vector ones."""
    search = object.__new__(synth.Synthesis)
    search.arch, search.label, search.notes = "gfxX", "a", []
    search.post_selection = tuple(fields)
    plain = types.SimpleNamespace(
        problem=types.SimpleNamespace(state={"DataType": 0}),
        requested_type=dict(requested or {"OperationType": "GEMM", "UseBeta": True}),
    )
    search.oracle, search.plain, search.probed = plain, plain, []

    def probe(oracle, shapes):
        search.probed.append((oracle, shapes))
        return legal(*(without if oracle is plain else with_features))

    search._probe = probe
    planned = {"fields": {name: dict(found) for name, found in fields.items()}}
    monkeypatch.setattr(Attached, "made", [])
    monkeypatch.setattr(synth.always_on_module, "type_key", lambda state: "S,S,S,S")
    monkeypatch.setattr(synth.always_on_module, "plan", lambda arch, key, patterns: planned)
    monkeypatch.setattr(synth.oracle_module, "Oracle", Attached)
    monkeypatch.setattr(synth.coverage, "fields", lambda label: {"label": label})
    monkeypatch.setattr(synth.coverage, "mi_shapes", lambda fields: [list(s) for s in SHAPES])
    return search


def test_a_search_runs_under_the_published_type_where_a_probe_kernel_takes_it(monkeypatch):
    search = attached_search(monkeypatch, with_features=(0, 1, 0, 0), without=(1, 1, 1, 1))
    search._search_attached()
    (attached,) = Attached.made
    assert search.oracle is attached and search.searched_with == ("Activation", "UseBias")
    # Every feature the shipped evidence turns on is set on the type of the search, together.
    assert attached.requested_type == {
        "OperationType": "GEMM",
        "UseBeta": True,
        "Activation": True,
        "ActivationType": "hipblaslt_all",
        "UseBias": 1,
    }
    assert search.plain.requested_type == {"OperationType": "GEMM", "UseBeta": True}
    # One probe of the published type decided, with the shapes of the type's own table.
    assert search.probed == [(attached, SHAPES)]
    assert search.notes == [
        "epilogue: the search derives every candidate with the required features "
        "Activation, UseBias"
    ]


def test_a_search_stays_without_the_features_where_no_probe_kernel_takes_them(monkeypatch):
    """Every matrix-instruction probe that is legal without the features is refused with
    them: the search stays as it was, and the attachment decides feature by feature."""
    search = attached_search(monkeypatch, with_features=(0, 0, 1, 1), without=(1, 0, 1, 1))
    search._search_attached()
    assert search.oracle is search.plain and search.searched_with == ()
    assert [oracle for oracle, _ in search.probed] == [Attached.made[0], search.plain]
    assert len(search.notes) == 1 and "the search runs without them" in search.notes[0]
    assert "attached after selection" in search.notes[0]


def test_a_vector_type_is_decided_on_its_vector_probes(monkeypatch):
    """No matrix-instruction kernel is legal either way, so every probe counts. One that is
    legal with the features is enough, and none is not."""
    search = attached_search(monkeypatch, with_features=(0, 0, 0, 1), without=(0, 0, 1, 1))
    search._search_attached()
    assert search.oracle is Attached.made[0] and search.searched_with == ("Activation", "UseBias")
    search = attached_search(monkeypatch, with_features=(0, 0, 0, 0), without=(0, 0, 1, 0))
    search._search_attached()
    assert search.oracle is search.plain and search.searched_with == ()
    assert "the search runs without them" in search.notes[0]


def test_a_type_without_a_legal_probe_either_way_is_searched_as_planned(monkeypatch):
    """Nothing is legal with or without the features, so nothing says they are to blame: the
    search takes the published type, as the default epilogue is kept in the same case."""
    search = attached_search(monkeypatch, with_features=(0, 0, 0, 0), without=(0, 0, 0, 0))
    search._search_attached()
    assert search.oracle is Attached.made[0] and search.searched_with == ("Activation", "UseBias")


def test_a_search_stays_as_it_was_where_tensilelite_refuses_the_type(monkeypatch):
    search = attached_search(
        monkeypatch, with_features=(1, 1, 1, 1), without=(1, 1, 1, 1), requested={"Refused": 1}
    )
    search._search_attached()
    assert search.oracle is search.plain and search.searched_with == () and search.probed == []
    assert Attached.made == []
    assert search.notes == [
        "required epilogue features refused by TensileLite for the search (TensileLite "
        "refused the problem type: no); attached after selection"
    ]


def test_a_type_the_shipped_evidence_turns_nothing_on_for_is_searched_as_it_was(monkeypatch):
    search = attached_search(monkeypatch, with_features=(1, 1), without=(1, 1), fields={})
    search.post_selection = ("UseScaleAB",)
    search._search_attached()
    assert search.oracle is search.plain and search.searched_with == ()
    assert search.probed == [] and Attached.made == [] and search.notes == []


# --- on TensileLite's generator ----------------------------------------------------------------


@needs_generator
@pick_cases.needs_scorer
def test_a_search_of_the_generator_runs_under_the_published_type():
    """gfx950 fp32 TN with the shipped epilogue features and Stream-K 5 required, as the
    gfx950 run asks for it. Without the extension the search has no epilogue. With it, its
    problem type holds every field the shipped evidence turns on for the type, and the type
    is the one a library with those features attached is published with."""
    arch, label, layout = cases.DEFECT_OF
    patterns = always_on.parse({"epilogue": "shipped"}).post_selection
    snapshot = scoring.profile(pick_cases.NATIVE, arch, pick_cases.reference(arch)).snapshot()

    def search(**extension):
        return synth.Synthesis(
            arch,
            label,
            layout,
            progress=lambda _message: None,
            pins={"StreamK": 5},
            epilogue=False,
            profile=snapshot,
            post_selection=patterns,
            **extension,
        )

    plain = search()
    assert plain.searched_with == () and plain.epilogue is False
    key = always_on.type_key(plain.oracle.problem.state)
    planned = always_on.plan(arch, key, patterns)["fields"]
    assert planned, "the shipped evidence turns a feature on for gfx950 fp32"
    wanted = {name: value for fields in planned.values() for name, value in fields.items()}
    asked = plain.oracle.requested_type
    assert any(asked.get(name) != value for name, value in wanted.items())
    again = search(attach_in_search=0)
    assert again.searched_with == () and again.oracle.problem_name == plain.oracle.problem_name
    attached = search(attach_in_search=1)
    assert attached.searched_with == tuple(planned)
    for name, value in wanted.items():
        assert attached.oracle.requested_type[name] == value, name
    assert attached.oracle.problem_name != plain.oracle.problem_name
    assert attached.published_oracle().problem_name == attached.oracle.problem_name
    assert plain.published_oracle().problem_name == attached.oracle.problem_name
    said = "derives every candidate with the required features"
    assert any(said in note for note in attached.notes)
    assert not any(said in note for note in plain.notes)
    # TensileLite derives a kernel of the search's family under that type, and Origami ranks it.
    assert attached.choose_mode()["family"] == plain.choose_mode()["family"] == "mi"
