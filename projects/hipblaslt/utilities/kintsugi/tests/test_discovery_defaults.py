# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The worker counts a zero-shot build probes with where its caller states none: the CPUs of
the build's budget for the types, the forms and the MX cases, never those of the machine. A
stated count is taken as it is, and the job is the same for any count. Fakes and stub probes
in real spawned processes; no generator. CPU only."""

import json
import os
from concurrent.futures import Future

import pytest
from kintsugi.advisor.zeroshot import budget, coverage, driver, mx, provenance

from . import test_discovery as discovery_tests
from . import zeroshot_fakes as fakes

ARCH = "gfx1201"
STUB_ARCH = discovery_tests.ARCH
MACHINE = os.cpu_count() or 2
# Two budgets the machine's own count cannot be mistaken for: not it, and not a third of it.
CPUS, WIDER = [count for count in (7, 9, 11, 13) if count not in (MACHINE, MACHINE // 3)][:2]
STUB_CPUS = 3  # the budget of the builds that probe with the stubs: fewer than their types
POOL = 6  # the fewest CPUs of a budget whose MX cases are probed in a pool (``mx.POOL_CPUS``)
GUARDED = {"status": "guarded", "violations": 0}
MX_LABELS = [f"mx-{index}" for index in range(12)]

stubbed = discovery_tests.stubbed  # the stub probes of the discovery tests, a fixture here too


@pytest.fixture
def budgeted(monkeypatch):
    """Give this process a CPU budget of a chosen size: ``budgeted(cpus)``. Only what
    ``budget.detect`` reads is replaced; ``os.cpu_count`` stays the machine's."""
    fakes.machine(monkeypatch)
    monkeypatch.delenv(mx.WORKERS_ENV, raising=False)
    return lambda cpus: monkeypatch.setattr(budget, "_available", lambda: cpus)


@pytest.fixture
def handed(monkeypatch):
    """The worker counts a build hands to its probes: ``{"types", "forms", "mx"}``, each the
    set of counts that probe was called with."""
    seen = {}

    def noting(name, probe, unstated):
        def call(arch, progress=None, workers=unstated):
            seen.setdefault(name, set()).add(workers)
            return probe(arch, progress, workers)

        return call

    monkeypatch.setattr(driver, "served_types", noting("types", driver.served_types, 1))
    monkeypatch.setattr(coverage, "variant_rows", noting("forms", coverage.variant_rows, 1))
    monkeypatch.setattr(coverage, "mx_matrix", noting("mx", coverage.mx_matrix, None))
    return seen


def counts(handed):
    """``(types, forms, MX cases)``: the one count each probe was handed."""
    assert all(len(found) == 1 for found in handed.values()), handed
    return tuple(next(iter(handed[name])) for name in ("types", "forms", "mx"))


def session(monkeypatch):
    """The session's facts of a command-line build, without reading the checkout."""
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )


# --- the counts a build hands to its probes --------------------------------------------------


@pytest.mark.parametrize(
    "options, cpus, variable, expected",
    [
        # No count: the budget's CPUs, whatever the machine has.
        ([], CPUS, None, (CPUS, CPUS, CPUS)),
        ([], WIDER, None, (WIDER, WIDER, WIDER)),
        ([], 1, None, (1, 1, 1)),
        # A budget below six CPUs probes the MX cases in the calling process.
        ([], POOL - 1, None, (POOL - 1, POOL - 1, 1)),
        ([], POOL, None, (POOL, POOL, POOL)),
        # The MX variable still counts the MX probes of a build that states no count.
        ([], CPUS, "4", (CPUS, CPUS, 4)),
        ([], CPUS, "1", (CPUS, CPUS, 1)),
        # A stated count is taken as it is: below the budget, above it, and before the variable.
        (["--workers", "3"], CPUS, None, (3, 3, 3)),
        (["--workers", "1"], CPUS, None, (1, 1, 1)),
        (["--workers", str(CPUS + 5)], CPUS, None, (CPUS + 5,) * 3),
        (["--workers", "3"], CPUS, "4", (3, 3, 3)),
    ],
)
def test_the_command_line_probes_with_its_budget_unless_a_count_is_stated(
    tmp_path, monkeypatch, capsys, budgeted, handed, options, cpus, variable, expected
):
    fakes.install(monkeypatch)
    session(monkeypatch)
    budgeted(cpus)
    if variable:
        monkeypatch.setenv(mx.WORKERS_ENV, variable)
    out = tmp_path / "job"
    assert driver.main(["--arch", ARCH, "--out", str(out), *options]) == 0
    assert "\nCOMPLETE: 4 libraries" in capsys.readouterr().out
    assert counts(handed) == expected
    # The budget is the one the job records. The machine's count is the same for every case
    # here, and the two budgets are neither it nor a third of it: it decided no count.
    job = fakes.load(out / "zero-shot-job.json")
    stated = int(options[1]) if options else None
    assert job["cpu_budget"]["cpus"] == min(cpus, stated or cpus)
    assert job["cpu_budget"]["limits"]["available"] == cpus
    assert job["cpu_budget"]["limits"]["operator"] == stated
    machine = os.cpu_count() or 2
    assert CPUS != WIDER and {CPUS, WIDER}.isdisjoint({machine, machine // 3})


@pytest.mark.parametrize(
    "stated, expected",
    [
        # ``build_all``'s own default keeps the types in the calling process.
        ({}, (1, CPUS, CPUS)),
        ({"discovery_workers": 1}, (1, CPUS, CPUS)),
        ({"discovery_workers": None}, (CPUS, CPUS, CPUS)),
        # A count for discovery is the types' and the forms'; the MX cases follow the job's.
        ({"discovery_workers": 4}, (4, 4, CPUS)),
        ({"workers": 3, "discovery_workers": 4}, (4, 4, 3)),
        # The job's own count, where it is stated, is every probe's that has none of its own.
        ({"workers": 3}, (1, 3, 3)),
        ({"workers": 3, "discovery_workers": None}, (3, 3, 3)),
        ({"workers": CPUS + 5}, (1, CPUS + 5, CPUS + 5)),
        ({"workers": CPUS + 5, "discovery_workers": None}, (CPUS + 5,) * 3),
    ],
)
def test_a_build_probes_with_its_budget_unless_a_count_is_stated(
    tmp_path, monkeypatch, budgeted, handed, stated, expected
):
    fakes.install(monkeypatch)
    budgeted(CPUS)
    result = driver.build_all(
        ARCH,
        tmp_path / "job",
        progress=lambda message: None,
        attestation=lambda: dict(GUARDED),
        **stated,
    )
    assert result["verdict"] == {"status": "complete", "reasons": []}
    assert counts(handed) == expected


@pytest.mark.parametrize("limit", ["argument", "variable"])
def test_the_probes_of_a_build_follow_the_budget_it_is_given(
    tmp_path, monkeypatch, budgeted, handed, limit
):
    """The operator's limit bounds the probes as it bounds the libraries: a budget shared by
    the builds of a server (its argument) and the variable of the process."""
    fakes.install(monkeypatch)
    budgeted(4 * WIDER)
    options = {}
    if limit == "argument":
        options["budget"] = budget.Budget(CPUS)
    else:
        monkeypatch.setenv(budget.LIMIT_VARIABLE, str(CPUS))
    result = driver.build_all(
        ARCH,
        tmp_path / "job",
        progress=lambda message: None,
        attestation=lambda: dict(GUARDED),
        discovery_workers=None,
        **options,
    )
    assert result["cpu_budget"]["cpus"] == CPUS
    assert result["cpu_budget"]["bound_by"] == "operator"
    assert counts(handed) == (CPUS, CPUS, CPUS)


# --- the MX cases without a build ------------------------------------------------------------


@pytest.fixture
def mx_pools(monkeypatch):
    """``mx.matrix`` over twelve unprobed labels, without the generator. Returns the width of
    each pool it starts: none where every label was probed in the calling process."""
    widths = []

    class Pool:
        def __init__(self, max_workers=None, **_):
            widths.append(max_workers)

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def submit(self, function, *args):
            future = Future()
            future.set_result(function(*args))
            return future

    monkeypatch.setattr(mx, "_known", lambda only: list(MX_LABELS))
    monkeypatch.setattr(mx, "_MATRIX", {})
    monkeypatch.setattr(mx, "_load", lambda arch, label: None)
    monkeypatch.setattr(mx, "_compute", lambda arch, label: ([{"case": label}], {}))
    monkeypatch.setattr(mx, "ProcessPoolExecutor", Pool)
    # What a pooled probe sets in its own process is set here: put back after the test.
    monkeypatch.setenv("HIP_VISIBLE_DEVICES", "-1")
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.delenv(coverage.CACHE_ENV, raising=False)
    return widths


@pytest.mark.parametrize(
    "cpus, variable, stated, pools",
    [
        # No count: the CPUs of the process's budget, a process for each label at most.
        (CPUS, None, None, [CPUS]),
        (WIDER, None, None, [WIDER]),
        (4 * len(MX_LABELS), None, None, [len(MX_LABELS)]),
        (POOL, None, None, [POOL]),
        # A budget below six CPUs probes in the calling process.
        (POOL - 1, None, None, []),
        (1, None, None, []),
        # The variable, then a stated count, are taken as they are.
        (CPUS, "4", None, [4]),
        (CPUS, "1", None, []),
        (CPUS, "0", None, []),
        (POOL - 1, "3", None, [3]),
        (CPUS, "4", 2, [2]),
        (CPUS, None, 1, []),
        (1, None, 3, [3]),
    ],
)
def test_the_mx_cases_are_probed_with_the_budget_where_no_count_is_stated(
    monkeypatch, budgeted, mx_pools, cpus, variable, stated, pools
):
    budgeted(cpus)
    if variable:
        monkeypatch.setenv(mx.WORKERS_ENV, variable)
    found = mx.matrix(ARCH, workers=stated)
    assert mx_pools == pools
    # The rows are the same wherever they were probed.
    assert found == {label: ([{"case": label}], {}) for label in MX_LABELS}


@pytest.mark.parametrize(
    "cpus, expected", [(1, 1), (POOL - 1, 1), (POOL, POOL), (CPUS, CPUS), (512, 512)]
)
def test_the_default_count_of_the_mx_probes_is_the_budget_from_six_cpus(
    monkeypatch, budgeted, cpus, expected
):
    assert mx.POOL_CPUS == POOL
    budgeted(cpus)
    assert mx.default_workers() == expected  # the budget of this process
    budgeted(3 * WIDER)
    assert mx.default_workers(cpus) == expected  # a build's budget, before the process's
    monkeypatch.setenv(mx.WORKERS_ENV, "3")
    assert mx.default_workers() == mx.default_workers(cpus) == 3  # the variable before both


# --- the same job, probed within the budget --------------------------------------------------


def comparable(result, out):
    """``(job, list digest, logic files)`` as two builds of one request must agree on them:
    the job without its times and without the hashes of the files that name its directory."""
    job = json.loads(json.dumps(result, default=str).replace(str(out), "<out>"))
    frozen = job.pop("freeze")
    assert job.pop("elapsed_s") >= 0 and "discovery" in job.pop("timing")
    job["written"] = {
        name: sha256 if name.endswith(".yaml") else "names its job directory"
        for name, sha256 in job["written"].items()
    }
    files = {path.relative_to(out).as_posix(): path.read_bytes() for path in out.rglob("*.yaml")}
    return job, frozen["list_digest"], files


def probe_processes(log):
    """``(types, forms)``: the processes the stub probes of each kind ran in."""
    calls = discovery_tests.entries(log)
    forms = {entry["pid"] for entry in calls if entry["layout"] == "variants"}
    return {entry["pid"] for entry in calls if entry["layout"] != "variants"}, forms


def test_a_build_without_a_count_probes_within_its_budget_and_is_the_same_job(
    tmp_path, monkeypatch, request, budgeted
):
    """Nine stub types on a budget of three CPUs. Without a count the types and the forms are
    probed in at most three processes each; the job is the one of a build that probes in the
    calling process and of one with a stated count."""
    fakes.install(monkeypatch, arch=STUB_ARCH)
    log = request.getfixturevalue("stubbed")
    budgeted(STUB_CPUS)
    builds = {
        "budget": {"discovery_workers": None},  # what the command line asks without a count
        "default": {},
        "stated": {"discovery_workers": 2},
        "here": {"workers": 1},
    }
    jobs, ran = {}, {}
    for name, options in builds.items():
        discovery_tests.fresh(monkeypatch)
        out = tmp_path / name
        result = driver.build_all(
            STUB_ARCH,
            out,
            progress=lambda message: None,
            attestation=lambda: dict(GUARDED),
            **options,
        )
        jobs[name] = comparable(result, out)
        ran[name] = probe_processes(log)
        log.unlink()
    here = {os.getpid()}
    types, forms = ran["budget"]
    assert types and forms and not (types | forms) & here
    assert len(types) <= STUB_CPUS and len(forms) <= STUB_CPUS
    types, forms = ran["default"]
    assert types == here and forms and not forms & here and len(forms) <= STUB_CPUS
    types, forms = ran["stated"]
    assert types and forms and not (types | forms) & here
    assert len(types) <= 2 and len(forms) <= 2
    assert ran["here"] == (here, here)
    # One request, three ways of counting its probes: the same job, list and logic files.
    assert jobs["budget"] == jobs["default"] == jobs["stated"]
    job, _, files = jobs["budget"]
    assert job["verdict"] == {"status": "complete", "reasons": []}
    assert job["workers"] == job["cpu_budget"]["cpus"] == STUB_CPUS
    assert len(files) == len(job["libraries"]) == 4 * 4 + 1  # "mixed" is served in NN only
    # A job of one worker differs in the count it records and in nothing it built.
    alone, _, alone_files = jobs["here"]
    assert alone.pop("workers") == alone.pop("cpu_budget")["cpus"] == 1
    del job["workers"], job["cpu_budget"]
    assert alone == job and alone_files == files


def test_the_command_line_audits_the_probe_processes_it_starts_without_a_count(
    tmp_path, monkeypatch, request, capsys, budgeted
):
    """The types and the forms of a command-line build without a count are probed in processes
    of the budget's width, each under the session's rules and counted in its audit."""
    fakes.install(monkeypatch, arch=STUB_ARCH)
    log = request.getfixturevalue("stubbed")
    session(monkeypatch)
    monkeypatch.delenv("KINTSUGI_LOGIC_ROOT", raising=False)
    budgeted(STUB_CPUS)
    out = tmp_path / "work" / "job"
    assert driver.main(["--arch", STUB_ARCH, "--out", str(out)]) == 0
    assert "\nCOMPLETE: 17 libraries" in capsys.readouterr().out
    calls = discovery_tests.entries(log)
    types, forms = probe_processes(log)
    assert types and forms and os.getpid() not in types | forms
    assert len(types) <= STUB_CPUS and len(forms) <= STUB_CPUS
    assert all(entry["guarded"] and str(out.resolve()) in entry["allowed"] for entry in calls)
    audit = fakes.load(out / "library-free-audit.json")
    children = {child["pid"]: child for child in audit["child_processes"]}
    assert types | forms <= set(children)
    assert all(child["complete"] and not child["violations"] for child in children.values())
    assert audit["library_free"] is True and audit["violations"] == []
    job = fakes.load(out / "zero-shot-job.json")
    assert job["library_free"]["session"]["status"] == "guarded"
    assert job["library_free"]["session"]["violations"] == 0
    assert job["workers"] == job["cpu_budget"]["cpus"] == STUB_CPUS
