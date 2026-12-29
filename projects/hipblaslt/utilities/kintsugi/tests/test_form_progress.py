# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A form enumeration one process wide tells its caller of its progress, which is where a
cancelled caller is heard."""

import pytest

from kintsugi.advisor.zeroshot import coverage

ARCH = "gfxX"  # no target: every probe here is a stand-in


@pytest.fixture
def one_type(monkeypatch):
    """One served type whose forms a stand-in probes: it reports, as the wait for a probe
    process that has ended does, and answers."""

    def probe(arch, row, forms, unowned, isolated, watch):
        watch(row, True)
        return [f"the forms of {row}"]

    monkeypatch.setattr(coverage, "matrix", lambda arch, progress=None, workers=1: ["a type"])
    monkeypatch.setattr(coverage, "_forms_of", lambda row: ["a form"])
    monkeypatch.setattr(coverage, "_isolated", probe)
    monkeypatch.setattr(coverage, "_cached", lambda kind, arch, clean, extra: clean())
    monkeypatch.setattr(coverage, "_VARIANTS", {})
    monkeypatch.setattr(coverage, "_VARIANT_OWNERS", {})


def test_a_form_enumeration_one_process_wide_still_hears_its_progress(one_type, monkeypatch):
    said = []
    assert coverage.variant_rows(ARCH, said.append) == ["the forms of a type"]
    assert said[-1] == f"probed the forms of a type on {ARCH}"
    # The callback of one call is not heard by the next.
    monkeypatch.setattr(coverage, "_VARIANTS", {})
    assert coverage.variant_rows(ARCH) == ["the forms of a type"] and len(said) == 2


def test_a_cancelled_caller_stops_a_form_enumeration_one_process_wide(one_type):
    class Cancelled(RuntimeError):
        """What a cancelled job's progress callback raises."""

    def cancelled(message):
        if message.startswith("probed"):
            raise Cancelled("the job was cancelled")

    with pytest.raises(Cancelled):
        coverage.variant_rows(ARCH, cancelled)
