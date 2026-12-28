# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Discovery shared between callers and probed in worker processes: the same rows, cache
records and job for any worker count. Stub probes run in real spawned processes; the last test
uses the real generator. CPU only."""

import contextlib
import json
import multiprocessing
import os
import re
import runpy
import threading
import time
from pathlib import Path

import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import coverage, discovery, driver, guard
from kintsugi.mcp import server as server_module

from . import discovery_stubs as stubs
from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_zeroshot import needs_scorer

ARCH = "gfxX"
REAL_ARCH = "gfx1201"
PATIENCE = 60  # seconds a test waits for another thread or process before failing


@pytest.fixture
def stubbed(tmp_path, monkeypatch):
    """``coverage`` with the stub probes and no cache; returns the stubs' call log."""
    log = tmp_path / "probes.log"
    monkeypatch.setenv(stubs.LOG, str(log))
    monkeypatch.delenv(stubs.OPEN, raising=False)
    monkeypatch.setattr(coverage, "candidates", stubs.candidates)
    monkeypatch.setattr(coverage, "layouts", stubs.layouts)
    monkeypatch.setattr(coverage, "probe", stubs.probe)
    monkeypatch.setattr(coverage, "_same_kernel", stubs.same_kernel)
    monkeypatch.setattr(coverage, "variants", stubs.variants)
    monkeypatch.setattr(coverage, "preflight", lambda arch: None)
    monkeypatch.setattr(coverage, "_SCORER", {})
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", True)
    fresh(monkeypatch)
    return log


def fresh(monkeypatch):
    monkeypatch.setattr(coverage, "_MATRIX", {})
    monkeypatch.setattr(coverage, "_VARIANTS", {})


def cache_in(directory, monkeypatch):
    """Turn the on-disk cache on, with fixed digests for everything the stubs do not have."""
    monkeypatch.setattr(coverage, "asm_caps", lambda arch: {"HasX": True})
    monkeypatch.setattr(coverage, "fp8_encodings", lambda arch: frozenset({"OCP"}))
    for part in ("scorer", "generator", "source"):
        monkeypatch.setattr(coverage, f"{part}_digest", lambda *arch: "digest")
    coverage.set_cache_dir(directory)


def entries(log):
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def started(log, label, layout):
    """The position of a stub call in the log, which is in start order."""
    return [(e["label"], e["layout"]) for e in entries(log)].index((label, layout))


def until(condition):
    deadline = time.monotonic() + PATIENCE
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.01)


def threads(count, target):
    """Run ``target(index)`` on ``count`` threads: ``(threads, results, errors)``."""
    results, errors = [None] * count, [None] * count

    def body(index):
        try:
            results[index] = target(index)
        except BaseException as error:  # noqa: BLE001 - the test inspects it
            errors[index] = error

    found = [threading.Thread(target=body, args=(index,)) for index in range(count)]
    for thread in found:
        thread.start()
    return found, results, errors


def gone(pids):
    """Whether none of ``pids`` is a process any more."""
    for pid in pids:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            continue
        return False
    return True


def test_the_module_names_no_architecture():
    source = Path(discovery.__file__).read_text(encoding="utf-8")
    assert not re.search(r"gfx\d", source)


# --- one result for simultaneous callers -----------------------------------------------------


def test_simultaneous_callers_share_one_computation():
    memo, calls, waiting, release = {}, [], [], threading.Event()

    def compute():
        calls.append(1)
        assert release.wait(PATIENCE)
        return ["rows"]

    found, results, errors = threads(
        5, lambda _: discovery.once("matrix", memo, ARCH, compute, waiting.append)
    )
    until(lambda: len(waiting) == 4)
    release.set()
    for thread in found:
        thread.join(PATIENCE)
    assert errors == [None] * 5 and len(calls) == 1
    assert all(result is memo[ARCH] for result in results)
    assert all(m.startswith("waiting for the matrix discovery of gfxX") for m in waiting)
    assert discovery._FLIGHTS == {}
    assert discovery.once("matrix", memo, ARCH, compute) is memo[ARCH] and len(calls) == 1


def test_a_shared_error_answers_every_waiting_caller_and_is_not_kept():
    memo, calls, waiting, release = {}, [], [], threading.Event()

    def compute():
        calls.append(1)
        assert release.wait(PATIENCE)
        raise coverage.CoverageError("no assembler")

    def ask(_):
        return discovery.once("matrix", memo, ARCH, compute, waiting.append, coverage.CoverageError)

    found, _, errors = threads(3, ask)
    until(lambda: len(waiting) == 2)
    release.set()
    for thread in found:
        thread.join(PATIENCE)
    assert len(calls) == 1 and memo == {} and discovery._FLIGHTS == {}
    assert all(type(e) is coverage.CoverageError and str(e) == "no assembler" for e in errors)
    assert len({id(error) for error in errors}) == 3  # each caller raises its own
    with pytest.raises(coverage.CoverageError):
        ask(0)
    assert len(calls) == 2  # a later caller asks again


def test_a_waiting_caller_computes_for_itself_after_another_callers_own_failure():
    memo, calls, waiting, release = {}, [], [], threading.Event()

    def compute():
        calls.append(1)
        if len(calls) == 1:
            assert release.wait(PATIENCE)
            raise Cancelled("the server stopped this job")
        return ["rows"]

    def ask(_):
        return discovery.once("matrix", memo, ARCH, compute, waiting.append, coverage.CoverageError)

    found, results, errors = threads(2, ask)
    until(lambda: len(waiting) == 1)
    release.set()
    for thread in found:
        thread.join(PATIENCE)
    assert sorted(type(error).__name__ for error in errors) == ["Cancelled", "NoneType"]
    assert ["rows"] in results and memo == {ARCH: ["rows"]} and len(calls) == 2


def test_a_cancelled_waiter_stops_waiting_and_the_producer_goes_on(monkeypatch):
    monkeypatch.setattr(discovery, "WAIT_NOTICE_S", 0.02)
    memo, seen, begun, release = {}, [], threading.Event(), threading.Event()

    def compute():
        begun.set()
        assert release.wait(PATIENCE)
        return ["rows"]

    def progress(message):
        seen.append(message)
        if len(seen) == 3:
            raise Cancelled("the server stopped this job")

    found, results, errors = threads(1, lambda _: discovery.once("matrix", memo, ARCH, compute))
    assert begun.wait(PATIENCE)
    with pytest.raises(Cancelled):
        discovery.once("matrix", memo, ARCH, compute, progress)
    release.set()
    found[0].join(PATIENCE)
    assert len(seen) == 3 and results == [["rows"]] and errors == [None]


def test_a_producer_that_asks_again_does_not_wait_for_itself():
    memo = {}

    def compute():
        return discovery.once("matrix", memo, ARCH, lambda: ["inner"]) + ["outer"]

    assert discovery.once("matrix", memo, ARCH, compute) == ["inner", "outer"]
    assert memo == {ARCH: ["inner", "outer"]} and discovery._FLIGHTS == {}


def test_matrix_and_variant_callers_share_one_enumeration(monkeypatch):
    labels = {"a->a/a": {"key": ["A"] * 4}, "b->b/b": {"key": ["B"] * 4}}
    calls, release = {"probe": 0, "variants": 0}, threading.Event()

    def probe(arch, label, layout="NN"):
        calls["probe"] += 1
        assert release.wait(PATIENCE)
        verdict = {"type": label, "layout": layout, "key": labels[label]["key"]}
        return dict(verdict, status="served", served=True, reason="", origami_scoreable=True)

    def variants(arch, rows):
        calls["variants"] += 1
        return [{"type": row["type"], "variant": "v"} for row in rows]

    monkeypatch.setattr(coverage, "candidates", lambda: labels)
    monkeypatch.setattr(coverage, "layouts", lambda label: ("NN", "NT"))
    monkeypatch.setattr(coverage, "preflight", lambda arch: None)
    monkeypatch.setattr(coverage, "probe", probe)
    monkeypatch.setattr(coverage, "_same_kernel", lambda *arguments: None)
    monkeypatch.setattr(coverage, "variants", variants)
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", True)
    fresh(monkeypatch)
    release.set()
    alone = coverage.matrix(ARCH), coverage.variant_rows(ARCH)
    expected = dict(calls)
    assert expected == {"probe": 4, "variants": 1}
    fresh(monkeypatch)
    calls.update(probe=0, variants=0)
    release.clear()
    waiting = []

    def ask(index):
        if index % 2:
            return coverage.variant_rows(ARCH, waiting.append)
        return coverage.matrix(ARCH, waiting.append)

    found, results, errors = threads(6, ask)
    until(
        lambda: sum("the matrix discovery" in m for m in waiting) >= 2
        and sum("the variants discovery" in m for m in waiting) >= 2
    )
    release.set()
    for thread in found:
        thread.join(PATIENCE)
    assert errors == [None] * 6 and calls == expected
    assert all(rows is coverage._MATRIX[ARCH] for rows in results[::2])
    assert all(rows is coverage._VARIANTS[ARCH] for rows in results[1::2])
    assert (results[0], results[1]) == alone


# --- probes in worker processes --------------------------------------------------------------


@pytest.mark.parametrize("workers", [2, 3, 8])
def test_rows_are_the_serial_rows_for_any_worker_count(stubbed, monkeypatch, workers):
    serial = coverage.matrix(ARCH), coverage.variant_rows(ARCH)
    assert {entry["pid"] for entry in entries(stubbed)} == {os.getpid()}
    stubbed.unlink()
    fresh(monkeypatch)
    messages = []
    pooled = (
        coverage.matrix(ARCH, messages.append, workers),
        coverage.variant_rows(ARCH, workers=workers),
    )
    # repr: tuples stay tuples and every dictionary keeps its order
    assert pooled == serial and repr(pooled) == repr(serial)
    assert [row["type"] for row in pooled[0]] == list(stubs.LABELS)
    statuses = {row["type"]: row["status"] for row in pooled[0]}
    assert statuses["mixed"] == "gap" and statuses["slow-served"] == "served"
    assert pooled[0][0]["layouts"]["TT"]["reason"] == "probed in TT"  # the full-probe fallback
    log = entries(stubbed)
    assert os.getpid() not in {entry["pid"] for entry in log}
    assert all(entry["guarded"] for entry in log)
    begun = [message for message in messages if message.startswith("probing")]
    assert begun == [f"probing {label} on {ARCH}" for label in stubs.LABELS]  # table order
    assert len(messages) == 18 and messages[-1].endswith("(9 of 9)")
    assert multiprocessing.active_children() == []


def test_probes_run_in_several_processes_at_once(tmp_path):
    meeting = tmp_path / "meeting"
    pids = discovery.each(2, stubs.meet, [(str(meeting), 2)] * 2)
    assert len(set(pids)) == 2 and os.getpid() not in pids
    assert discovery.each(4, stubs.square, []) == []
    # results by position: the first call finishes last
    assert discovery.each(3, stubs.square, [(3, 0.5), (4, 0.1), (5, 0.0)]) == [9, 16, 25]


def test_a_types_other_layouts_start_when_its_nn_probe_finishes(stubbed):
    coverage.matrix(ARCH, workers=2)
    # "served" answers in NN while the first type is still being probed: its layouts go
    # next, ahead of the NN probes of the types after it.
    for layout in ("NT:same-kernel", "TN:same-kernel", "TT:same-kernel", "TT"):
        assert started(stubbed, "served", layout) < started(stubbed, "gap", "NN")
        assert started(stubbed, "served", layout) < started(stubbed, "served-3", "NN")
    # a layout-independent verdict is copied, never probed again
    assert [e["layout"] for e in entries(stubbed) if e["label"] == "excluded"] == ["NN"]


def test_the_preflight_scorer_answer_reaches_the_probe_processes(stubbed, monkeypatch):
    def preflight(arch):
        coverage._SCORER[arch] = {"available": False, "detail": "no module"}

    monkeypatch.setattr(coverage, "preflight", preflight)
    serial = coverage.matrix(ARCH)
    fresh(monkeypatch)
    monkeypatch.setattr(coverage, "_SCORER", {})
    pooled = coverage.matrix(ARCH, workers=3)
    assert pooled == serial
    # without the answer a new process would have taken the scorer as available
    assert [row["status"] for row in pooled if row["type"].startswith("served")] == ["gap"] * 3
    assert pooled[2]["reason"] == f"legal on {ARCH}, unscored: no module"


def test_the_cached_record_is_the_same_bytes_for_any_worker_count(stubbed, tmp_path, monkeypatch):
    records = {}
    for workers in (1, 3):
        fresh(monkeypatch)
        cache = tmp_path / f"cache-{workers}"
        cache_in(cache, monkeypatch)
        coverage.matrix(ARCH, workers=workers)
        coverage.variant_rows(ARCH, workers=workers)
        records[workers] = {path.name: path.read_bytes() for path in sorted(cache.iterdir())}
    assert records[1] == records[3] and len(records[1]) == 2
    # a caller with another count is served from the cache: nothing is probed
    rows = coverage._MATRIX[ARCH]
    fresh(monkeypatch)
    stubbed.unlink()
    assert coverage.matrix(ARCH, workers=2) == rows and not stubbed.exists()


def test_a_worker_count_is_claimed_only_while_probes_run(stubbed, tmp_path, monkeypatch):
    claims = {"open": 0, "most": 0, "made": 0}

    @contextlib.contextmanager
    def slots(count=3):
        claims["open"] += 1
        claims["made"] += 1
        claims["most"] = max(claims["most"], claims["open"])
        try:
            yield count
        finally:
            claims["open"] -= 1

    serial = coverage.matrix(ARCH), coverage.variant_rows(ARCH)
    fresh(monkeypatch)
    stubbed.unlink()
    cache_in(tmp_path / "cache", monkeypatch)
    # cold: one claim for the matrix, then one for the variants, never both at once
    assert coverage.variant_rows(ARCH, workers=slots) == serial[1]
    assert coverage.matrix(ARCH, workers=slots) == serial[0]
    assert claims == {"open": 0, "most": 1, "made": 2}
    assert os.getpid() not in {entry["pid"] for entry in entries(stubbed)}
    # memoized, then read from the cache: nothing is claimed
    assert coverage.matrix(ARCH, workers=slots) == serial[0]
    fresh(monkeypatch)
    assert coverage.variant_rows(ARCH, workers=slots) == serial[1]
    assert claims["made"] == 2
    # a claim of one slot probes in the calling process
    fresh(monkeypatch)
    coverage.set_cache_dir(None)
    stubbed.unlink()
    assert coverage.matrix(ARCH, workers=lambda: slots(1)) == serial[0]
    assert {entry["pid"] for entry in entries(stubbed)} == {os.getpid()} and claims["made"] == 3


def test_how_rows_were_come_by_is_kept_with_them(stubbed, tmp_path, monkeypatch):
    cache_in(tmp_path / "cache", monkeypatch)
    assert coverage.how("matrix", ARCH) is None
    rows = coverage.matrix(ARCH, workers=2)
    cold = coverage.how("matrix", ARCH)
    assert cold["source"] == "probed" and cold["workers"] == 2 and cold["wall_s"] > 0.5
    assert coverage.matrix(ARCH) is rows and coverage.how("matrix", ARCH) == cold  # from memory
    coverage.variant_rows(ARCH)
    assert coverage.how("variants", ARCH)["workers"] == 1
    fresh(monkeypatch)
    assert coverage.how("matrix", ARCH) is None  # these rows are no longer held
    assert coverage.matrix(ARCH) == rows
    warm = coverage.how("matrix", ARCH)
    assert warm["source"] == "cache" and "workers" not in warm and warm["wall_s"] < cold["wall_s"]
    monkeypatch.setattr(coverage, "_MATRIX", {ARCH: list(rows)})  # rows it did not produce
    assert coverage.how("matrix", ARCH) is None


def test_probe_processes_run_under_the_callers_rules_and_count_in_its_audit(
    stubbed, tmp_path, monkeypatch
):
    opened = tmp_path / "work" / "note.txt"
    opened.parent.mkdir()
    opened.write_text("x")
    monkeypatch.setenv(stubs.OPEN, str(opened))
    audit = tmp_path / "audit.json"
    active = guard.LibraryFree(
        denied_roots=[tmp_path / "denied"], allowed_roots=[opened.parent], log_path=audit
    )
    with active:
        coverage.matrix(ARCH, workers=2)
        coverage.variant_rows(ARCH, workers=2)
    log = entries(stubbed)
    assert all(e["denied"] == active.denied and e["allowed"] == active.allowed for e in log)
    pids = {entry["pid"] for entry in log}
    assert os.getpid() not in pids and set(active.children) == pids
    report = json.loads(audit.read_text())
    children = report["child_processes"]
    assert [child["pid"] for child in children] == sorted(pids)
    assert all(c["events_checked"] > 0 and c["distinct_paths"] > 0 for c in children)
    assert report["library_free"] is True and report["violations"] == []
    assert report["events_checked"] >= sum(child["events_checked"] for child in children)
    assert str(opened) in report["paths"]  # opened by the probe processes only
    # a serial enumeration leaves the audit as it was: no child processes
    assert "child_processes" not in guard.LibraryFree().report()


@pytest.mark.parametrize("session", [True, False])
def test_a_probe_process_that_reads_a_library_fails_the_enumeration(
    stubbed, tmp_path, monkeypatch, session
):
    library = tmp_path / "denied" / "Tensile" / "Logic" / "library.yaml"
    library.parent.mkdir(parents=True)
    library.write_text("Solutions: []\n")
    monkeypatch.setenv(stubs.OPEN, str(library))
    cache_in(tmp_path / "cache", monkeypatch)
    active = guard.LibraryFree(denied_roots=[tmp_path / "denied"])
    if session:
        active.__enter__()
    try:
        # The stub, like a real probe, turns the refused read into a verdict; the audit does not.
        with pytest.raises(coverage.CoverageError, match="existing kernel library.*library.yaml"):
            coverage.matrix(ARCH, workers=2)
    finally:
        if session:
            active.__exit__(None, None, None)
    assert coverage._MATRIX == {} and not (tmp_path / "cache").exists()
    assert multiprocessing.active_children() == []
    if session:
        assert active.violations and all(v["pid"] != os.getpid() for v in active.violations)
        assert {v["path"] for v in active.violations} == {str(library)}
        assert active.report()["library_free"] is False


def test_a_probe_process_that_dies_fails_the_enumeration(stubbed, monkeypatch):
    table = dict(stubs.LABELS, dies=stubs.KEYS["dies"])
    monkeypatch.setattr(coverage, "candidates", lambda: table)
    with pytest.raises(coverage.CoverageError, match="probe process died"):
        coverage.matrix(ARCH, workers=2)
    assert coverage._MATRIX == {}
    assert multiprocessing.active_children() == []
    assert gone({entry["pid"] for entry in entries(stubbed)})


def test_a_probes_error_is_raised_as_the_serial_enumeration_raises_it(stubbed, monkeypatch):
    table = dict(stubs.LABELS, raises=stubs.KEYS["raises"])
    monkeypatch.setattr(coverage, "candidates", lambda: table)
    for workers in (1, 2):
        with pytest.raises(ValueError, match="no verdict for raises NN"):
            coverage.matrix(ARCH, workers=workers)
        assert coverage._MATRIX == {}
    assert multiprocessing.active_children() == []


def test_cancelling_stops_the_probe_processes(stubbed, monkeypatch):
    table = {name: stubs.KEYS[name] for name in ("excluded", "sleeps", "sleeps-2")}
    monkeypatch.setattr(coverage, "candidates", lambda: table)

    def progress(message):
        if message.startswith("probed excluded"):
            until(lambda: len(entries(stubbed)) == 3)  # both sleepers are running
            raise Cancelled("the server stopped this job")

    began = time.monotonic()
    with guard.LibraryFree() as active, pytest.raises(Cancelled):
        coverage.matrix(ARCH, progress, workers=3)
    assert time.monotonic() - began < PATIENCE  # the sleepers would take ten minutes
    pids = {entry["pid"] for entry in entries(stubbed)}
    assert len(pids) >= 2 and gone(pids)
    assert multiprocessing.active_children() == [] and coverage._MATRIX == {}
    # the probe that finished is in the audit; the ones that were stopped never reported
    finished = {entry["pid"] for entry in entries(stubbed) if entry["label"] == "excluded"}
    assert set(active.children) == finished


@pytest.mark.filterwarnings("ignore:.*found in sys.modules:RuntimeWarning")
def test_the_coverage_cli_runs_the_importable_module(monkeypatch):
    """As ``__main__`` the module is a second copy: its preflight answer and its CoverageError
    would not be the ones discovery and the probe processes use."""
    calls = []
    monkeypatch.setattr(coverage, "main", lambda argv=None: calls.append(argv) or 0)
    with pytest.raises(SystemExit) as stop:
        runpy.run_module("kintsugi.advisor.zeroshot.coverage", run_name="__main__")
    assert stop.value.code == 0 and calls == [None]


def test_variants_split_by_row_are_the_serial_variants(monkeypatch):
    """The pooled branch of the real ``coverage.variants``, with its probes faked in process."""
    labels = {name: {"key": [name.upper()] * 4} for name in "abc"}
    monkeypatch.setattr(coverage, "candidates", lambda: labels)
    monkeypatch.setattr(coverage, "fp8_encodings", lambda arch: frozenset({"OCP"}))
    monkeypatch.setattr(coverage, "_rule", lambda arch, row: "rule" if row is labels["c"] else None)
    monkeypatch.setattr(coverage, "_type_name", lambda char: char.lower())
    monkeypatch.setattr(
        coverage,
        "_variant",
        lambda arch, row, name, update, base: {"type": row["type"], "variant": name, **update},
    )
    monkeypatch.setattr(coverage, "_SCORER", {ARCH: {"available": True}})
    seen = []

    def each(workers, function, calls, setup=None, args=()):
        seen.append((workers, function, setup, args, [call[1] for call in calls]))
        return [function(*call) for call in calls]

    monkeypatch.setattr(discovery, "each", each)
    rows = [
        {"type": name, "key": labels[name]["key"], "layouts": {"NN": {"status": "served"}}}
        for name in labels
    ]
    serial = coverage.variants(ARCH, rows)
    assert serial and not seen
    assert coverage.variants(ARCH, rows, 3) == serial
    assert seen == [
        (
            3,
            coverage.variants,
            discovery.adopt_preflight,
            (ARCH, {"available": True}),
            [[row] for row in rows],
        )
    ]
    assert coverage.variants(ARCH, rows[:1], 3) == coverage.variants(ARCH, rows[:1])
    assert len(seen) == 1  # one row needs no process


# --- a job -----------------------------------------------------------------------------------


def test_a_job_is_the_same_for_any_discovery_worker_count(tmp_path, monkeypatch, request):
    fakes.install(monkeypatch, arch=ARCH)
    log = request.getfixturevalue("stubbed")
    jobs = {}
    for workers in (1, 3):
        fresh(monkeypatch)
        out = tmp_path / f"job-{workers}"
        result = driver.build_all(
            ARCH,
            out,
            progress=lambda message: None,
            workers=workers,
            attestation=lambda: {"status": "guarded", "violations": 0},
        )
        document = json.loads(json.dumps(result, default=str).replace(str(out), "<out>"))
        frozen = document.pop("freeze")
        document.pop("elapsed_s")  # a time; the freeze's own digest covers its timestamp
        assert document.pop("workers") == workers and document.pop("cpu_budget")["cpus"] == workers
        files = {
            path.relative_to(out).as_posix(): path.read_bytes() for path in out.rglob("*.yaml")
        }
        jobs[workers] = (document, frozen["list_digest"], files)
        pids = {entry["pid"] for entry in entries(log)}
        assert (os.getpid() in pids) is (workers == 1)
        log.unlink()
    assert jobs[1] == jobs[3]
    document, _, files = jobs[3]
    assert document["verdict"]["status"] == "complete", document["verdict"]
    served = ["slow-served", "served", "mixed", "served-2", "served-3"]
    assert [row["type"] for row in document["served_types"]] == served
    assert len(files) == len(document["libraries"]) == 4 * 4 + 1  # "mixed" is served in NN only


# --- the MCP server --------------------------------------------------------------------------


def test_an_mcp_call_probes_in_the_budgets_free_slots_and_claims_none_when_warm(stubbed, tmp_path):
    server = server_module.Server(tmp_path, library_free=True, cpu_budget=2)
    cold = server.handlers.type_coverage({"arch": ARCH, "variants": True})
    assert cold["candidates"] == len(stubs.LABELS) and cold["variants"]["rows"]
    assert os.getpid() not in {entry["pid"] for entry in entries(stubbed)}
    stubbed.unlink()
    with server.budget.slots() as held:  # every slot is taken, as by running builds
        assert held == 2
        found, results, errors = threads(
            1, lambda _: server.handlers.type_coverage({"arch": ARCH, "variants": True})
        )
        found[0].join(PATIENCE)
        assert not found[0].is_alive() and errors == [None]  # it did not wait for a slot
    assert results == [cold] and not stubbed.exists()


def test_a_job_poll_is_answered_while_every_call_thread_is_taken(tmp_path, monkeypatch):
    server = server_module.Server(tmp_path)
    hello = {"protocolVersion": "2025-06-18", "capabilities": {}}
    hello["clientInfo"] = {"name": "test", "version": "1"}
    server.handle({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": hello})
    job = server.jobs.start("test", lambda job: {"answer": 42}, wait=PATIENCE)
    taken, release, real = [], threading.Event(), server.handlers.call

    def call(name, arguments, listener=None):
        if name == "kintsugi_parse_request":  # stands for callers waiting for one discovery
            taken.append(1)
            assert release.wait(PATIENCE)
            return {"ready": False}
        return real(name, arguments, listener)

    monkeypatch.setattr(server.handlers, "call", call)

    class Output:
        def __init__(self):
            self.replies = []

        def write(self, data):
            self.replies.append(json.loads(data))

        def flush(self):
            pass

    output = Output()

    def line(identifier, name, **arguments):
        params = {"name": name, "arguments": arguments}
        request = {"jsonrpc": "2.0", "id": identifier, "method": "tools/call", "params": params}
        return json.dumps(request).encode() + b"\n"

    def requests():
        for index in range(server_module.MAX_WORKERS):
            yield line(index + 1, "kintsugi_parse_request", description="x")
        until(lambda: len(taken) == server_module.MAX_WORKERS)
        yield line(100, "kintsugi_job", job_id=job.id)
        yield line(101, "kintsugi_job", job_id=job.id, wait_seconds=1)  # waits: needs a thread
        until(lambda: any(reply["id"] == 100 for reply in output.replies))
        yield line(102, "kintsugi_job", job_id="unknown")
        release.set()

    server.serve(requests(), output)
    order = [reply["id"] for reply in output.replies]
    assert order[:2] == [100, 102] and sorted(order[2:]) == [*range(1, 9), 101]
    poll = output.replies[0]["result"]
    assert poll["structuredContent"]["state"] == "succeeded" and not poll.get("isError")
    assert poll["structuredContent"]["result"] == {"answer": 42}
    assert output.replies[1]["result"]["isError"]


# --- the real generator ----------------------------------------------------------------------


@needs_generator
@needs_scorer
def test_real_probes_in_worker_processes_give_the_serial_rows(monkeypatch):
    table = coverage.candidates()
    excluded = next(label for label, row in table.items() if coverage._rule(REAL_ARCH, row))
    chosen = {"f16->f16/f32", "f32->f32/f32", excluded}
    subset = {label: row for label, row in table.items() if label in chosen}
    monkeypatch.setattr(coverage, "candidates", lambda: subset)
    serial = coverage._compute_matrix(REAL_ARCH, None)
    pooled = coverage._compute_matrix(REAL_ARCH, None, 2)
    assert pooled == serial and repr(pooled) == repr(serial)
    assert [row["type"] for row in pooled] == list(subset)
    assert {row["status"] for row in pooled} == {"served", "excluded"}
    assert multiprocessing.active_children() == []
