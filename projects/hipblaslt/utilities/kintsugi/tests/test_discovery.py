# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Discovery shared between the callers that ask for it at the same time. CPU only."""

import threading
import time

import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import coverage, discovery

ARCH = "gfxX"
PATIENCE = 60  # seconds a test waits for another thread before failing


def fresh(monkeypatch):
    monkeypatch.setattr(coverage, "_MATRIX", {})
    monkeypatch.setattr(coverage, "_VARIANTS", {})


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
