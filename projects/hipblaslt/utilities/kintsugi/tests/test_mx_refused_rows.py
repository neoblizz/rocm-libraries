# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The coverage cache keeps no MX rows that were probed while the library-free guard refused
a read: a probe turns the refusal into a verdict, which is no fact about the architecture.

``mx.matrix`` with stand-ins for the per-case probes (``mx.api``, ``mx.verdict``) under a
session guard: probed in this process, and in a stand-in pool that runs ``mx._pooled`` here
without the session guard, as a spawned process does. The cases are TensileLite's catalog, so
the tests need the generator. CPU only.
"""

import json
from types import SimpleNamespace

import pytest
from kintsugi.advisor.zeroshot import coverage, guard, mx

from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_mx_command import ARCH, F8, FP4, PRE, REFUSED, verdict

BLOCKED = "synthesis cannot start: PermissionError"


@pytest.fixture
def probes(tmp_path, monkeypatch):
    """Stand-in probes, a library the session guard denies, and a cache it may write.

    The API accepts the cases of ``answers`` and refuses every other one; an accepted case is
    probed by handing out its answer. While ``library`` is in reach, the probe of a case of
    ``reads`` opens it first and, as the scoring probe does with any error, turns the guard's
    refusal into a verdict. The key of the cache is fixed.
    """
    denied = tmp_path / "denied"
    denied.mkdir()
    (denied / "library.yaml").write_text("Solutions: []\n")
    state = SimpleNamespace(
        answers={},
        probed=[],
        reads=set(),
        library=denied / "library.yaml",
        in_reach=True,
        cache=tmp_path / "cache",
    )

    def api(arch, wanted):
        if wanted in state.answers:
            return {"status": "pass", "reason": "accepted", "source": "stand-in"}
        return {"status": "excluded", "reason": REFUSED, "source": "stand-in"}

    def probe(arch, wanted):
        state.probed.append(wanted)
        if state.in_reach and wanted in state.reads:
            try:
                open(state.library).close()
            except PermissionError:
                return verdict(wanted, "gap", "scoring", BLOCKED)
        return state.answers[wanted]

    monkeypatch.setattr(mx, "api", api)
    monkeypatch.setattr(mx, "verdict", probe)
    monkeypatch.setattr(mx, "_MATRIX", {})
    for part in ("toolchain", "generator", "source", "scorer", "profile"):
        monkeypatch.setattr(coverage, f"{part}_digest", lambda *arch: "digest")
    # set_cache_dir has no undo, and ``_pooled`` sets the device variable of its process,
    # which is this one: all are put back after the test.
    monkeypatch.setenv("HIP_VISIBLE_DEVICES", "-1")
    monkeypatch.setattr(coverage, "CACHE_DIR", None)
    monkeypatch.setattr(coverage, "_CACHE_DIR_SET", False)
    monkeypatch.delenv(coverage.CACHE_ENV, raising=False)
    coverage.set_cache_dir(state.cache)
    return state


def cached(probes):
    """The labels whose rows the cache holds."""
    return sorted(json.loads(path.read_text())["label"] for path in probes.cache.glob("mx-*.json"))


def as_a_later_process(monkeypatch):
    monkeypatch.setattr(mx, "_MATRIX", {})


@needs_generator
def test_rows_probed_while_the_guard_refused_a_read_are_not_cached(probes, tmp_path, monkeypatch):
    served = mx.Case(F8, "TN", PRE, PRE, mx.COLUMN, mx.COLUMN)
    plain = mx.plain_case(FP4, "NN")
    probes.answers.update({served: verdict(served), plain: verdict(plain)})
    probes.reads = {served}
    with fakes.session(tmp_path) as active:
        found = mx.matrix(ARCH, only=[F8, FP4], workers=1)
    # The probe turned the refused read into a verdict; the audit holds the refusal.
    assert [(row["status"], row["reason"]) for row in found[F8][0]] == [
        ("gap", f"scoring: {BLOCKED}")
    ]
    assert [refused["path"] for refused in active.violations] == [str(probes.library)]
    # Such rows are kept for no later build. The type probed after them read nothing that
    # is denied: its rows are kept.
    assert found[FP4][0] == [probes.answers[plain]] and cached(probes) == [FP4]
    # A later build, with the library out of reach, probes the type itself and keeps its rows.
    probes.in_reach = False
    as_a_later_process(monkeypatch)
    with fakes.session(tmp_path) as later:
        again = mx.matrix(ARCH, only=[F8, FP4], workers=1)
    assert later.violations == []
    assert again[F8][0] == [probes.answers[served]] and again[FP4] == found[FP4]
    assert probes.probed == [served, plain, served] and cached(probes) == [F8, FP4]
    # And the build after it reads both from the cache.
    as_a_later_process(monkeypatch)
    assert mx.matrix(ARCH, only=[F8, FP4], workers=1) == again
    assert probes.probed == [served, plain, served]


@needs_generator
def test_a_probe_process_caches_no_rows_of_a_read_its_guard_refused(probes, tmp_path, monkeypatch):
    served = mx.Case(F8, "TN", PRE, PRE, mx.COLUMN, mx.COLUMN)
    plain = mx.plain_case(FP4, "NN")
    other = next(label for label in mx.labels() if label not in (F8, FP4))
    probes.answers.update({served: verdict(served), plain: verdict(plain)})
    probes.reads = {plain}

    def pooled(*args):
        # The pool's process has no guard of its own; here it is this one, set aside.
        active = guard._STATE["guard"]
        guard._STATE["guard"] = None
        try:
            return mx._pooled(*args)
        finally:
            guard._STATE["guard"] = active

    monkeypatch.setattr(fakes.Pool, "worker", pooled)
    monkeypatch.setattr(mx, "ProcessPoolExecutor", fakes.Pool)
    with fakes.session(tmp_path) as active:
        found = mx.matrix(ARCH, only=[F8, FP4, other], workers=2)
    assert [(row["status"], row["reason"]) for row in found[FP4][0]] == [
        ("gap", f"scoring: {BLOCKED}")
    ]
    assert [refused["path"] for refused in active.violations] == [str(probes.library)]
    # The process whose guard refused the read stored nothing; the other two stored theirs.
    assert found[F8][0] == [probes.answers[served]] and found[other][0] == []
    assert cached(probes) == sorted([F8, other])
    # A later build probes the type itself.
    probes.in_reach = False
    as_a_later_process(monkeypatch)
    with fakes.session(tmp_path) as later:
        again = mx.matrix(ARCH, only=[F8, FP4, other], workers=2)
    assert later.violations == [] and again[FP4][0] == [probes.answers[plain]]
    assert probes.probed == [served, plain, plain] and cached(probes) == sorted([F8, FP4, other])


@needs_generator
def test_an_unguarded_listing_caches_its_rows_as_before(probes, monkeypatch):
    served = mx.Case(F8, "TN", PRE, PRE, mx.COLUMN, mx.COLUMN)
    probes.answers[served] = verdict(served)
    probes.reads = {served}  # read, and not refused: no guard is active
    assert guard.active() is None
    found = mx.matrix(ARCH, only=[F8], workers=1)
    assert found[F8][0] == [probes.answers[served]] and cached(probes) == [F8]
    as_a_later_process(monkeypatch)
    assert mx.matrix(ARCH, only=[F8], workers=1) == found and probes.probed == [served]
