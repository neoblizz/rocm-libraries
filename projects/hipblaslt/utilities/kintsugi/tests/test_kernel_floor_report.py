# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What a job reports of the floor of a library's size domain. The sizes a floor leaves out
are known to have no kernel only while the library's certificate found the floor to hold. A
kernel derived below it, or a published type it was not asked of, fails the certificate; the
library's row then says why, and the gate lists what the floor left out apart, as unverified."""

import json

import pytest
from kintsugi.advisor.zeroshot import coverage, driver, shapes, synth

from .advisor_cases import needs_generator
from .test_certificate_stats import _synthesize
from .test_coverage import row, write_logic

ARCH, LABEL = "gfxX", "f16->f16/f32"
# What a floor leaves out, as its domain records it: entries the report passes on unread.
LEFT_OUT = [
    {"sizes": "N < 2", "rule": "LeadingFree1SizesGreaterOrEqual 2", "why": "the generator's words"},
    {"sizes": "beyond a 32-bit buffer offset", "rule": "BufferLoadOffsetLimitCheck"},
]
BREACH = "a derived kernel has GlobalReadVectorWidthB 1, below the floor's 2"
SHALLOW = (
    "a derived kernel has DepthU 32 with macro tile 16 x 16: no floor kernel asserts as little"
)
DRIFT = (
    "the size domain's floor was asked of Cijk_Bias; the library is published as Cijk, where "
    "TensileLite answers otherwise for BufferLoad: the sizes left out are not those of the "
    "published type"
)
# What the two floor checks of a synthesis can find: (breaches, drift).
FOUND = {
    "holds": ([], None),
    "breach": ([BREACH], None),
    "drift": ([], DRIFT),
    "both": ([BREACH, SHALLOW], DRIFT),
}
FAILED = {name: found for name, found in FOUND.items() if name != "holds"}


def _failures(breaches=(), drift=None):
    """The certificate reasons of a floor that does not hold, as a synthesis words them."""
    return [f"size domain: {why}" for why in (drift, *breaches) if why]


def _record(layout, breaches=(), drift=None, left_out=LEFT_OUT, **fields):
    """The record of an accepted library as far as a job reads its floor: the certificate
    with what the domain's floor leaves out (None: a domain without a floor) and what the
    two floor checks found."""
    failures = _failures(breaches, drift)
    certificate = {
        "passes": not failures,
        "reasons": failures,
        "floor_breaches": list(breaches),
        "domain": {} if left_out is None else {shapes.FLOOR: {"no_kernel": left_out}},
    }
    return dict(type=LABEL, layout=layout, outcome="accepted", certificate=certificate, **fields)


# --- the library's row ------------------------------------------------------------------------


def test_the_row_of_a_floor_that_holds_says_nothing_of_a_failure():
    summary = driver._summary(_record("NN"))
    assert summary == {
        "type": LABEL,
        "layout": "NN",
        "mx": None,
        "outcome": "accepted",
        "kernels": 0,
        "mode": None,
        "genes": {"searched": [], "selected": None},
        "origami_scoreable": None,
        "certificate_passes": True,
        "heldout_worst_regret": None,
        "heldout_p95_regret": None,
        "adversarial_worst_regret": None,
        "residual_holes": None,
        "no_kernel": LEFT_OUT,
        "logic_file": None,
        "validation": None,
        "library_free": None,
        "search": {"targets": None},
        "elapsed_s": None,
        "error": None,
        "refusal": None,
        "always_on": {"pins_verified": None, "attached": None, "refused": None, "fields": None},
    }
    # A certificate that fails on something else says nothing against the floor.
    other = _record("NN")
    other["certificate"].update(passes=False, reasons=["final_test: worst 0.2000 above 0.0500"])
    assert driver._summary(other) == dict(summary, certificate_passes=False)
    assert driver._summary(_record("NN", left_out=None)) == dict(summary, no_kernel=None)
    # A library that failed before its certificate has no floor to speak of.
    failed = driver._summary({"type": LABEL, "layout": "NN", "outcome": "failed"})
    assert failed == dict(summary, outcome="failed", certificate_passes=None, no_kernel=None)


@pytest.mark.parametrize("breaches, drift", FAILED.values(), ids=FAILED)
def test_the_row_of_a_floor_that_does_not_hold_carries_the_certificates_reasons(breaches, drift):
    held = driver._summary(_record("NT"))
    summary = driver._summary(_record("NT", breaches, drift))
    failures = _failures(breaches, drift)
    # Beside what the floor left out, which stays in the row; nothing else differs.
    assert summary == dict(held, certificate_passes=False, floor_failures=failures)
    assert summary["no_kernel"] == LEFT_OUT and len(failures) == len(breaches) + bool(drift)


def test_every_floor_failure_of_a_certificate_is_carried_once():
    record = _record("NT", [BREACH], DRIFT)
    record["certificate"]["reasons"].insert(0, "final_test: worst 0.2000 above 0.0500")
    assert driver._summary(record)["floor_failures"] == _failures([BREACH], DRIFT)
    # A breach the certificate lists is a failure with or without a reason of its own.
    record["certificate"]["reasons"] = []
    assert driver._summary(record)["floor_failures"] == _failures([BREACH])
    # A floor that leaves nothing out can be undercut too.
    nothing = driver._summary(_record("NT", [SHALLOW], left_out=None))
    assert nothing["no_kernel"] is None and nothing["floor_failures"] == _failures([SHALLOW])


# --- the lists of a job -----------------------------------------------------------------------


def test_what_a_failed_floor_left_out_is_listed_apart_with_its_reasons():
    held = driver._summary(_record("NN"))
    breached = driver._summary(_record("NT", [BREACH]))
    drifted = driver._summary(_record("TN", drift=DRIFT))
    plain = driver._summary(_record("TT", left_out=None))
    libraries = [held, breached, drifted, plain]
    libraries += [dict(held, mx="case id"), dict(drifted, mx="case id")]
    # What is not an accepted library serves nothing: neither list speaks of it.
    libraries += [dict(held, layout="TT", outcome="failed"), dict(breached, outcome="unchecked")]
    assert coverage.no_kernel(libraries) == [
        {"type": LABEL, "layout": "NN", "sizes": LEFT_OUT},
        {"type": LABEL, "layout": "NN", "mx": "case id", "sizes": LEFT_OUT},
    ]
    drift = _failures(drift=DRIFT)
    assert coverage.no_kernel(libraries, verified=False) == [
        {"type": LABEL, "layout": "NT", "sizes": LEFT_OUT, "reasons": _failures([BREACH])},
        {"type": LABEL, "layout": "TN", "sizes": LEFT_OUT, "reasons": drift},
        {"type": LABEL, "layout": "TN", "mx": "case id", "sizes": LEFT_OUT, "reasons": drift},
    ]
    # Without a failure nothing is unverified; a floor that leaves nothing out lists nothing.
    assert coverage.no_kernel([held, plain], verified=False) == []
    for left_out in (None, []):
        nothing = driver._summary(_record("NT", [SHALLOW], left_out=left_out))
        assert nothing["floor_failures"] == _failures([SHALLOW])
        assert coverage.no_kernel([nothing]) == coverage.no_kernel([nothing], verified=False) == []


@needs_generator
def test_the_gate_lists_what_a_failed_floor_left_out_as_unverified(tmp_path):
    out = tmp_path.resolve()
    matrix = [row(LABEL, "served")]

    def job(**floors):
        """The rows of a job with a library of every layout: ``floors`` names the layouts
        whose domain has a floor, each with what its two floor checks found."""
        return [
            driver._summary(
                _record(
                    layout,
                    logic_file=write_logic(out, ARCH, LABEL, layout),
                    validation={"status": "accepted"},
                    **floors.get(layout, {"left_out": None}),
                )
            )
            for layout in coverage.LAYOUTS
        ]

    libraries = job(NN={}, NT={"breaches": [BREACH]}, TN={"drift": DRIFT})
    gate = coverage.report(ARCH, matrix, libraries, out_dir=out)
    assert gate["no_kernel"] == [{"type": LABEL, "layout": "NN", "sizes": LEFT_OUT}]
    assert gate["no_kernel_unverified"] == [
        {"type": LABEL, "layout": "NT", "sizes": LEFT_OUT, "reasons": _failures([BREACH])},
        {"type": LABEL, "layout": "TN", "sizes": LEFT_OUT, "reasons": _failures(drift=DRIFT)},
    ]
    # Which pairs have a library is not the certificate's question: the gate judges the job
    # as it judges one whose floors all hold, and differs from it in the two lists alone.
    held = coverage.report(ARCH, matrix, job(NN={}, NT={}, TN={}), out_dir=out)
    assert held["kind"] == "gate" and held["passes"] and held["reasons"] == []
    assert held["counts"]["covered"] == 4 and held["uncovered"] == []
    assert held["no_kernel"] == [
        {"type": LABEL, "layout": layout, "sizes": LEFT_OUT} for layout in ("NN", "NT", "TN")
    ]
    assert "no_kernel_unverified" not in held
    lists = ("no_kernel", "no_kernel_unverified")
    rest = lambda report: {k: v for k, v in report.items() if k not in lists}  # noqa: E731
    assert rest(gate) == rest(held)
    # The certificates that failed fail the job, as every certificate that fails does.
    reasons = driver.verdict({"libraries": libraries, "coverage": gate})["reasons"]
    assert [why for why in reasons if why.startswith(("certificate", "coverage"))] == [
        f"certificate {LABEL} NT: not passed",
        f"certificate {LABEL} TN: not passed",
    ]
    # A job gated again from its record says the same.
    recorded = {
        "schema": driver.SCHEMA,
        "source": "zero-shot",
        "arch": ARCH,
        "out_dir": str(out),
        "scope": {"all_types": True, "types": [LABEL]},
        "libraries": libraries,
    }
    again, scope, out_dir, _ = coverage.load_job(json.loads(json.dumps(recorded)), out)
    assert coverage.report(ARCH, matrix, again, types=scope, out_dir=out_dir) == gate


# --- the certificate of a synthesis -----------------------------------------------------------


@pytest.mark.parametrize("breaches, drift", FOUND.values(), ids=FOUND)
def test_a_synthesis_fails_its_certificate_on_a_floor_that_does_not_hold(
    monkeypatch, tmp_path, breaches, drift
):
    """A synthesis that passes otherwise (a faked model: no generator, no scorer), with what
    its two floor checks find given: a breach or a drift fails the certificate with reasons
    of the size domain, and the library's row and the job's verdict follow."""
    monkeypatch.setattr(synth.Synthesis, "floor_breaches", lambda self: list(breaches))
    monkeypatch.setattr(synth.Synthesis, "floor_drift", lambda self, *asked: drift)
    record, _ = _synthesize(monkeypatch, tmp_path, final_regret=0.0)
    certificate, failures = record["certificate"], _failures(breaches, drift)
    assert certificate["stop"] == "certificate passes"  # the rounds found nothing
    assert certificate["final_test"]["passes"]
    assert certificate["floor_breaches"] == breaches
    assert sorted(certificate["reasons"]) == sorted(failures)
    assert certificate["passes"] is (not failures)
    # The library is written and loads either way: its row takes the failure to the job.
    assert record["outcome"] == "accepted" and record["logic_file"]
    summary = driver._summary(record)
    assert summary["certificate_passes"] is (not failures)
    assert sorted(summary.get("floor_failures", [])) == sorted(failures)
    assert ("floor_failures" in summary) == bool(failures)
    unpassed = f"certificate {record['type']} {record['layout']}: not passed"
    assert (unpassed in driver.verdict({"libraries": [summary]})["reasons"]) == bool(failures)
