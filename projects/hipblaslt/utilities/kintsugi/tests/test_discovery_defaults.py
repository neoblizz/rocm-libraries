# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The worker counts a zero-shot build probes its forms and its MX cases with where its caller
states none: the CPUs of a budget the build made itself, not a third of the machine's. A stated
count is taken as it is; a build on a budget it was given, and an MX listing outside a build,
probe as before; the job is the same for any count. Fakes, and stub probes in real spawned
processes; no generator. CPU only."""

import json
import os
from concurrent.futures import Future

import pytest
from kintsugi.advisor.zeroshot import axes, budget, coverage, driver, freeze, mx, provenance
from kintsugi.advisor.zeroshot import stages as stages_module

from . import discovery_stubs as stubs
from . import test_discovery as discovery_tests
from . import zeroshot_fakes as fakes

ARCH = "gfx1201"
STUB_ARCH = discovery_tests.ARCH
# Machines by their CPU count: a third of the large one is a pool of 16, of the small one none.
LARGE, SMALL = 48, 5
# Budgets that are neither machine's count nor a third of it.
CPUS, WIDER = 7, 9
STUB_CPUS = 3  # the budget of the builds that probe with the stubs: fewer than their types
GUARDED = {"status": "guarded", "violations": 0}
MX_LABELS = [f"mx-{index}" for index in range(20)]  # more than a third of the large machine

stubbed = discovery_tests.stubbed  # the stub probes of the discovery tests, a fixture here too


@pytest.fixture
def host(monkeypatch):
    """``host(cpus, machine)``: give this process a CPU budget of ``cpus`` on a machine of
    ``machine`` CPUs. The budget is set through what ``budget.detect`` reads, which does not
    read ``os.cpu_count``; the machine's count is pinned apart, so each can be told from the
    other in a probe count."""
    fakes.machine(monkeypatch)
    monkeypatch.delenv(mx.WORKERS_ENV, raising=False)

    def give(cpus, machine=LARGE):
        monkeypatch.setattr(budget, "_available", lambda: cpus)
        monkeypatch.setattr(os, "cpu_count", lambda: machine)

    return give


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


def build(directory, **options):
    return driver.build_all(
        options.pop("arch", ARCH),
        directory,
        progress=lambda message: None,
        attestation=lambda: dict(GUARDED),
        **options,
    )


# --- the counts a build hands to its probes --------------------------------------------------


@pytest.mark.parametrize(
    "options, cpus, machine, variable, expected",
    [
        # No count: the forms and the MX cases take the budget's CPUs, not a third of the
        # machine's; the types stay in the calling process.
        ([], CPUS, LARGE, None, (1, CPUS, CPUS)),
        ([], WIDER, LARGE, None, (1, WIDER, WIDER)),
        ([], 1, LARGE, None, (1, 1, 1)),
        # The budget sets the width of the MX pool and never starts one: none on a machine a
        # third of which is no pool.
        ([], CPUS, SMALL, None, (1, CPUS, 1)),
        # The MX variable still counts the MX probes of a build that states no count.
        ([], CPUS, LARGE, "4", (1, CPUS, 4)),
        ([], CPUS, LARGE, "1", (1, CPUS, 1)),
        # A stated count is taken as it is: below the budget, above it, before the variable.
        (["--workers", "3"], CPUS, LARGE, None, (3, 3, 3)),
        (["--workers", "1"], CPUS, LARGE, None, (1, 1, 1)),
        (["--workers", str(CPUS + 5)], CPUS, LARGE, None, (CPUS + 5,) * 3),
        (["--workers", "3"], CPUS, LARGE, "4", (3, 3, 3)),
        (["--workers", "3"], CPUS, SMALL, None, (3, 3, 3)),
    ],
)
def test_the_command_line_probes_with_its_budget_unless_a_count_is_stated(
    tmp_path, monkeypatch, capsys, host, handed, options, cpus, machine, variable, expected
):
    fakes.install(monkeypatch)
    session(monkeypatch)
    host(cpus, machine)
    if variable:
        monkeypatch.setenv(mx.WORKERS_ENV, variable)
    out = tmp_path / "job"
    assert driver.main(["--arch", ARCH, "--out", str(out), *options]) == 0
    assert "\nCOMPLETE: 4 libraries" in capsys.readouterr().out
    assert counts(handed) == expected
    # The budget is the one the job records.
    job = fakes.load(out / "zero-shot-job.json")
    stated = int(options[1]) if options else None
    assert job["cpu_budget"]["cpus"] == min(cpus, stated or cpus)
    assert job["cpu_budget"]["limits"]["available"] == cpus
    assert job["cpu_budget"]["limits"]["operator"] == stated


@pytest.mark.parametrize(
    "stated, expected",
    [
        ({}, (1, CPUS, CPUS)),
        ({"workers": 0}, (1, CPUS, CPUS)),  # as omitted
        # A count for discovery is the types' and the forms'; the MX cases follow the job's.
        ({"discovery_workers": 4}, (4, 4, CPUS)),
        ({"workers": 3, "discovery_workers": 4}, (4, 4, 3)),
        # The job's own count, where it is stated, is every probe's that has none of its own.
        ({"workers": 3}, (1, 3, 3)),
        ({"workers": CPUS + 5}, (1, CPUS + 5, CPUS + 5)),
    ],
)
def test_a_build_probes_with_the_budget_it_made_unless_a_count_is_stated(
    tmp_path, monkeypatch, host, handed, stated, expected
):
    fakes.install(monkeypatch)
    host(CPUS)
    result = build(tmp_path / "job", **stated)
    assert result["verdict"] == {"status": "complete", "reasons": []}
    assert counts(handed) == expected


def test_the_operators_limit_bounds_the_probes_of_a_build(tmp_path, monkeypatch, host, handed):
    fakes.install(monkeypatch)
    host(4 * WIDER)
    monkeypatch.setenv(budget.LIMIT_VARIABLE, str(CPUS))
    result = build(tmp_path / "job")
    assert result["cpu_budget"]["cpus"] == CPUS
    assert result["cpu_budget"]["bound_by"] == "operator"
    assert counts(handed) == (1, CPUS, CPUS)


@pytest.mark.parametrize(
    "stated, expected",
    [
        ({}, (1, LARGE // 3, None)),
        ({"workers": 0}, (1, LARGE // 3, 0)),
        ({"workers": 3}, (1, 3, 3)),
    ],
)
def test_a_build_on_a_budget_it_was_given_probes_as_before(
    tmp_path, monkeypatch, host, handed, stated, expected
):
    """The CPUs of a budget that is handed to a build (a server's) are other builds' too, and
    probes hold none of its slots: such a build takes a third of the machine's CPUs for the
    forms and leaves the MX count to ``mx.matrix``, whatever the budget has."""
    fakes.install(monkeypatch)
    host(CPUS)
    shared = budget.Budget()
    result = build(tmp_path / "job", budget=shared, **stated)
    assert result["cpu_budget"]["cpus"] == shared.cpus == CPUS
    assert counts(handed) == expected


# --- the MX cases ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "machine, cpus, variable, expected",
    [
        # Without a budget: a third of the machine's CPUs.
        (LARGE, None, None, LARGE // 3),
        (6, None, None, 2),
        (SMALL, None, None, 1),
        (2, None, None, 0),
        # A budget is the width of the pool where that third is one, whatever the third is.
        (LARGE, CPUS, None, CPUS),
        (LARGE, 512, None, 512),
        (LARGE, 1, None, 1),
        (6, CPUS, None, CPUS),
        # It starts no pool where the third is none.
        (SMALL, CPUS, None, 1),
        (2, CPUS, None, 0),
        # The variable is read before both.
        (LARGE, None, "3", 3),
        (LARGE, CPUS, "3", 3),
        (SMALL, CPUS, "3", 3),
        (LARGE, CPUS, "0", 0),
    ],
)
def test_the_default_count_of_the_mx_probes(monkeypatch, host, machine, cpus, variable, expected):
    host(CPUS, machine)
    if variable:
        monkeypatch.setenv(mx.WORKERS_ENV, variable)
    assert mx.default_workers(cpus) == expected


@pytest.fixture
def mx_pools(monkeypatch):
    """``mx.matrix`` over twenty unprobed labels, without the generator. Returns the width of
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
    "machine, variable, stated, pools",
    [
        (LARGE, None, None, [LARGE // 3]),
        (SMALL, None, None, []),
        (LARGE, "4", None, [4]),
        (LARGE, "1", None, []),
        (LARGE, "4", 2, [2]),
        (LARGE, None, 1, []),
        (SMALL, None, 3, [3]),
        (LARGE, None, 4 * len(MX_LABELS), [len(MX_LABELS)]),  # a process for each label at most
    ],
)
def test_an_mx_listing_outside_a_build_does_not_take_the_budget(
    monkeypatch, host, mx_pools, machine, variable, stated, pools
):
    """``mx.matrix`` by itself (the command, a server's preview) knows no build's budget: its
    count is the stated one, else the variable, else a third of the machine's CPUs, with a
    budget of seven CPUs in this process all the while."""
    host(CPUS, machine)
    if variable:
        monkeypatch.setenv(mx.WORKERS_ENV, variable)
    found = mx.matrix(ARCH, workers=stated)
    assert mx_pools == pools
    # The rows are the same wherever they were probed.
    assert found == {label: ([{"case": label}], {}) for label in MX_LABELS}


# --- the same job, probed within the budget --------------------------------------------------


@pytest.fixture
def stub_job(monkeypatch, request, host):
    """A job over the stub types, as ``build_all`` runs it without a generator: fake library
    workers, stub probes in real spawned processes, and the real gate, so that the job holds
    the forms discovery returned. On a large machine with a budget of three CPUs. Returns
    the stubs' call log and the form rows each gate was handed."""
    fakes.install(monkeypatch, arch=STUB_ARCH)
    log = request.getfixturevalue("stubbed")
    # What these builds produce is all their own: no cost record of an earlier test's.
    monkeypatch.setattr(stages_module, "_PRODUCED", {})
    # As the discovery tests set the real gate up: only its reading of the fake workers'
    # logic files is replaced, and a stub type's forms are those the stub probes return.
    monkeypatch.setattr(coverage, "artifact_problem", lambda *arguments: None)
    monkeypatch.setattr(coverage, "accepted_headers", lambda libraries: {})
    monkeypatch.setattr(axes, "forms", discovery_tests.stub_forms)
    gated = []

    def report(arch, rows=None, libraries=None, **options):
        gated.append(options["variant_list"])
        return discovery_tests.REAL_REPORT(arch, rows, libraries, **options)

    monkeypatch.setattr(coverage, "report", report)
    host(STUB_CPUS, LARGE)
    return log, gated


def comparable(result, out):
    """What two builds of one request must agree on: the job without its times and without
    the hashes of the files that name its directory, the digest of its file list, its logic
    files, its sealed form rows, and every library's record."""
    job = json.loads(json.dumps(result, default=str).replace(str(out), "<out>"))
    frozen = job.pop("freeze")
    assert job.pop("elapsed_s") >= 0 and "discovery" in job.pop("timing")
    job["written"] = {
        name: sha256 if name.endswith(".yaml") else "names its job directory"
        for name, sha256 in job["written"].items()
    }
    files = {path.relative_to(out).as_posix(): path.read_bytes() for path in out.rglob("*.yaml")}
    records = {
        path.relative_to(out).as_posix(): path.read_text().replace(str(out), "<out>")
        for path in out.rglob("record_*.json")
    }
    forms = json.loads((out / freeze.FORMS).read_text())
    return job, frozen["list_digest"], files, forms, records


def probe_processes(log):
    """``(types, forms)``: the processes the stub probes of each kind ran in."""
    calls = discovery_tests.entries(log)
    forms = {entry["pid"] for entry in calls if entry["layout"] == "variants"}
    return {entry["pid"] for entry in calls if entry["layout"] != "variants"}, forms


def test_a_build_without_a_count_probes_its_forms_within_its_budget_and_is_the_same_job(
    tmp_path, monkeypatch, stub_job
):
    """Nine stub types, a budget of three CPUs, a machine of 48. Without a count the forms
    are probed in at most three processes (a third of the machine would be sixteen) and the
    types in the calling process; the job is that of a build with a stated count and of one
    that probes everything in the calling process."""
    log, gated = stub_job
    here = {os.getpid()}
    scope = list(discovery_tests.SCOPE)
    builds = {"default": {}, "stated": {"discovery_workers": 2}, "here": {"workers": 1}}
    jobs, ran = {}, {}
    for name, options in builds.items():
        discovery_tests.fresh(monkeypatch)  # every build probes for itself
        out = tmp_path / name
        result = build(out, arch=STUB_ARCH, types=list(scope), **options)
        jobs[name] = (*comparable(result, out), gated[-1])
        ran[name] = probe_processes(log)
        log.unlink()
    types, forms = ran["default"]
    assert types == here and forms and not forms & here and len(forms) <= STUB_CPUS
    types, forms = ran["stated"]
    assert types and forms and not (types | forms) & here
    assert len(types) <= 2 and len(forms) <= 2
    assert ran["here"] == (here, here)
    # One request, two ways of counting its probes: the same job, list, logic files, form
    # rows (sealed, and as the gate was handed them) and library records.
    assert jobs["default"] == jobs["stated"]
    job, _, files, forms, records, handed = jobs["default"]
    assert job["verdict"] == {"status": "complete", "reasons": []}
    assert job["workers"] == job["cpu_budget"]["cpus"] == STUB_CPUS
    assert len(files) == len(records) == len(job["libraries"]) == 3 * 4
    assert [row["type"] for row in forms] == [
        label for label in ("slow-served", "served", "served-2") for _ in range(2)
    ]
    assert forms == [row for row in handed if row["type"] in scope]
    assert sorted({row["type"] for row in handed}) == sorted(
        ["slow-served", "served", "mixed", "served-2", "served-3"]
    )
    # A job of one worker differs in the count it records and in nothing it built.
    alone, _, alone_files, alone_forms, alone_records, alone_handed = jobs["here"]
    assert alone.pop("workers") == alone.pop("cpu_budget")["cpus"] == 1
    del job["workers"], job["cpu_budget"]
    assert alone == job and alone_files == files and alone_records == records
    assert alone_forms == forms and alone_handed == handed


def test_the_command_line_audits_the_form_probes_it_starts_without_a_count(
    tmp_path, monkeypatch, capsys, stub_job
):
    """The forms of a command-line build without a count are probed in processes of the
    budget's width, each under the session's rules; what each one's guard checked, and a path
    that only they open, are in the session's audit."""
    log, _ = stub_job
    session(monkeypatch)
    monkeypatch.delenv("KINTSUGI_LOGIC_ROOT", raising=False)
    noted = tmp_path / "probe-processes.log"  # written by each probe process as it starts
    monkeypatch.setenv(stubs.WORKERS, str(noted))
    out = tmp_path / "work" / "job"
    scope = [option for label in discovery_tests.SCOPE for option in ("--type", label)]
    assert driver.main(["--arch", STUB_ARCH, "--out", str(out), *scope]) == 0
    assert "\nCOMPLETE: 12 libraries" in capsys.readouterr().out
    calls = discovery_tests.entries(log)
    types, forms = probe_processes(log)
    assert types == {os.getpid()}  # as before: the types in the calling process
    started = {int(pid) for pid in noted.read_text().split()}
    assert forms and forms <= started and os.getpid() not in started
    assert len(started) <= STUB_CPUS  # a third of the machine would be sixteen
    assert all(entry["guarded"] and str(out.resolve()) in entry["allowed"] for entry in calls)
    audit = fakes.load(out / "library-free-audit.json")
    children = {child["pid"]: child for child in audit["child_processes"]}
    assert set(children) == started
    assert all(child["complete"] and child["violations"] == 0 for child in children.values())
    for pid in forms:  # what the guard of a process that probed checked is counted here
        assert children[pid]["events_checked"] > 0 and children[pid]["distinct_paths"] > 0
    assert str(noted) in audit["paths"]  # opened by the probe processes alone
    assert audit["library_free"] is True and audit["violations"] == []
    job = fakes.load(out / "zero-shot-job.json")
    assert job["library_free"]["session"]["status"] == "guarded"
    assert job["library_free"]["session"]["violations"] == 0
    assert job["workers"] == job["cpu_budget"]["cpus"] == STUB_CPUS
