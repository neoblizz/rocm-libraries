# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""``mx.matrix``'s pool of probe processes: what every process that answered read is counted
in the guard of the process that asked, whichever of them failed.

The pool is a stand-in that runs each probe at once in this process, without the session
guard as a spawned process is, and keeps a probe's error in its future as a process pool
does. The probes are stand-ins for ``mx._compute``; ``mx._pooled`` is the real one. CPU only.
"""

from concurrent.futures import Future
from types import SimpleNamespace

import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import coverage, guard, mx

from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator

ARCH = "gfx950"
BROKE = "the probe broke"


class Pool(fakes.Pool):
    """``fakes.Pool`` with the answers of a process pool: a probe runs without the guard of
    the process that asked, and its error is its future's."""

    def submit(self, function, *args):
        future = Future()
        active = guard._STATE["guard"]
        guard._STATE["guard"] = None
        try:
            future.set_result(function(*args))
        except Exception as error:  # noqa: BLE001 - whatever the probe raised is its answer
            future.set_exception(error)
        finally:
            guard._STATE["guard"] = active
        return future


@pytest.fixture
def pooled(tmp_path, monkeypatch):
    """Three MX labels that no listing holds, probed in the stand-in pool under a session
    guard that denies ``denied`` and allows ``notes``.

    ``run(probe, progress=None)`` lists them with ``probe`` in place of ``mx._compute`` and
    returns the error the listing ended in and the session guard. ``refused(name)`` reads a
    denied file: the guard's PermissionError leaves the probe unless the probe catches it.
    """
    denied = tmp_path / "denied"
    denied.mkdir()
    for name in ("library", "first", "second", "third"):
        (denied / f"{name}.yaml").write_text("Solutions: []\n")
    notes = tmp_path / "notes.txt"
    notes.write_text("read by a probe\n")
    labels = mx.labels()[:3]
    monkeypatch.setattr(mx, "_MATRIX", {})
    monkeypatch.setattr(mx, "_load", lambda arch, label: None)
    monkeypatch.setattr(mx, "ProcessPoolExecutor", Pool)
    # ``_pooled`` sets the device variable and the cache directory of its process, which is
    # this one: both are put back after the test.
    monkeypatch.setenv("HIP_VISIBLE_DEVICES", "-1")
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.delenv(coverage.CACHE_ENV, raising=False)

    def refused(name):
        open(denied / name).close()

    def run(probe, progress=None):
        monkeypatch.setattr(mx, "_compute", probe)
        with fakes.session(tmp_path) as active:
            with pytest.raises(Exception) as caught:  # noqa: PT011 - each test says which
                mx.matrix(ARCH, only=labels, workers=2, progress=progress)
        return caught.value, active

    return SimpleNamespace(labels=labels, denied=denied, notes=notes, refused=refused, run=run)


def paths(active):
    return [violation["path"] for violation in active.violations]


@needs_generator
def test_the_refusal_of_a_probe_process_outlives_the_error_of_an_earlier_one(pooled):
    first, second, third = pooled.labels

    def probe(arch, label):
        if label == first:
            raise RuntimeError(BROKE)
        if label == second:
            pooled.refused("library.yaml")
        open(pooled.notes).close()
        return [], {}

    error, active = pooled.run(probe)
    # What the processes after the failed one read is in the session's audit.
    assert paths(active) == [str(pooled.denied / "library.yaml")]
    assert active.accessed[str(pooled.denied / "library.yaml")] == 1
    assert active.accessed[str(pooled.notes)] == 1
    # And the refused read is the listing's error, before the other process's own.
    assert type(error) is coverage.CoverageError and str(error) == (
        f"the MX probe of {second} read a path the library-free guard denies: "
        f"{pooled.denied / 'library.yaml'}"
    )


@needs_generator
def test_every_refused_probe_process_is_counted_and_the_first_is_the_error(pooled):
    first, second, third = pooled.labels

    def probe(arch, label):
        if label == third:
            try:  # a probe turns a refused read into a verdict of its own
                pooled.refused("third.yaml")
            except PermissionError:
                pass
            open(pooled.notes).close()
            return [], {}
        pooled.refused("first.yaml" if label == first else "second.yaml")

    error, active = pooled.run(probe)
    assert paths(active) == [str(pooled.denied / f"{n}.yaml") for n in ("first", "second", "third")]
    assert active.accessed[str(pooled.notes)] == 1
    assert type(error) is coverage.CoverageError and str(error) == (
        f"the MX probe of {first} read a path the library-free guard denies: "
        f"{pooled.denied / 'first.yaml'}"
    )


@needs_generator
def test_the_error_of_a_probe_process_is_raised_once_the_others_are_counted(pooled):
    first, second, third = pooled.labels

    def probe(arch, label):
        if label == second:
            raise RuntimeError(BROKE)
        if label == third:
            try:
                pooled.refused("third.yaml")
            except PermissionError:
                pass
        open(pooled.notes).close()
        return [], {}

    said = []
    error, active = pooled.run(probe, said.append)
    assert paths(active) == [str(pooled.denied / "third.yaml")]
    assert active.accessed[str(pooled.notes)] == 2  # of the first process and of the third
    # No process was stopped by the guard: the error is the failed process's own, and the
    # listing reported the labels before it, as it did.
    assert type(error) is RuntimeError and str(error) == BROKE
    assert said == [f"MX cases of {first} on {ARCH} (1/3)"]


@needs_generator
def test_a_cancelled_listing_counts_the_processes_that_were_still_probing(pooled):
    first, second, third = pooled.labels

    def probe(arch, label):
        if label == third:
            try:
                pooled.refused("third.yaml")
            except PermissionError:
                pass
        open(pooled.notes).close()
        return [], {}

    said = []

    def cancelled(message):
        said.append(message)
        raise Cancelled("the job was cancelled")

    error, active = pooled.run(probe, cancelled)
    assert paths(active) == [str(pooled.denied / "third.yaml")]
    assert active.accessed[str(pooled.notes)] == 3
    assert type(error) is Cancelled and said == [f"MX cases of {first} on {ARCH} (1/3)"]


@needs_generator
def test_clean_probe_processes_are_listed_and_reported_in_label_order(pooled, monkeypatch):
    def probe(arch, label):
        open(pooled.notes).close()
        return [label], {}

    monkeypatch.setattr(mx, "_compute", probe)
    said = []
    with fakes.session(pooled.notes.parent) as active:
        found = mx.matrix(ARCH, only=pooled.labels, workers=2, progress=said.append)
    assert found == {label: ([label], {}) for label in pooled.labels}
    assert list(found) == list(pooled.labels) and active.violations == []
    assert active.accessed[str(pooled.notes)] == 3
    assert said == [
        f"MX cases of {label} on {ARCH} ({done}/3)" for done, label in enumerate(pooled.labels, 1)
    ]
