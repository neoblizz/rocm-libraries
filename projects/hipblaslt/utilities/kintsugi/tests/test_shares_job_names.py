# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A job whose directory is named like one the generator's build check reads, built in
shares and merged.

Cases of ``test_shares`` that take minutes each, in a file of their own so that they run
beside the others.
"""

import json
from concurrent.futures import ProcessPoolExecutor

from kintsugi.advisor.zeroshot import coverage, driver

from . import share_cases as cases
from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_zeroshot import needs_scorer


def _one_real_library(tmp_path, monkeypatch, name, arch=None):
    """One library of the real generator in a job directory named ``name``, built on one
    host and built as a share of two and merged: ``(merged, on one host)``, of each its
    libraries' type, layout, outcome and whether it has a logic file. ``arch``: for
    another architecture than that of ``test_budget_synthesis``."""
    from kintsugi.advisor.zeroshot import shares

    from .test_budget_synthesis import ARCH, LABEL, LAYOUTS

    ARCH = arch or ARCH
    fakes.install(monkeypatch, labels=(LABEL,), arch=ARCH)
    for layout, verdict in coverage._MATRIX[ARCH][0]["layouts"].items():
        verdict["origami_scoreable"] = True
        if layout != LAYOUTS[0]:
            verdict["status"] = "excluded"
    monkeypatch.setattr(driver, "ProcessPoolExecutor", ProcessPoolExecutor)
    monkeypatch.setattr(shares, "fingerprint", lambda arch, job=None: dict(cases.FINGERPRINT))
    build = {
        "workers": 1,
        "options": {"generations": 1, "offspring": 8},
        "progress": lambda _message: None,
        "attestation": lambda: {"status": "guarded", "violations": 0},
    }
    alone, job = tmp_path / "alone" / name, tmp_path / "shared" / name
    single = driver.build_all(ARCH, alone, **build)
    for number in (1, 2):
        share = shares.Share(job, number, 2)
        share.reserve()
        driver.build_all(ARCH, job, shares=share, **build)
        share.finish()
    merged = driver.build_all(ARCH, job, shares=shares.Merge(job, 2), **build)

    def rows(found):
        return [
            (r["type"], r["layout"], r["outcome"], bool(r["logic_file"]))
            for r in found["libraries"]
        ]

    return rows(merged), rows(single)


@needs_generator
@needs_scorer
def test_a_job_named_like_a_directory_the_checker_skips_is_the_job_of_one_host(
    tmp_path, monkeypatch
):
    """The build check of the generator passes over every logic file under a directory
    named Experimental. A build on one host into a job of that name and a share of the
    same job check the same library: the merged job has the outcome of the one host's."""
    merged, single = _one_real_library(tmp_path, monkeypatch, "Experimental")
    assert merged == single


@needs_generator
@needs_scorer
def test_a_job_named_like_a_chip_of_the_architecture_is_the_job_of_one_host(tmp_path, monkeypatch):
    """Where the generator tells the chips of an architecture apart, its build check takes
    the nearest directory named as the architecture with a chip for the chip a logic file
    is for, and refuses a name that is not in its form. A job directory of such a name is
    that directory for a build on one host, whose library the check then refuses: so it is
    for a share of the job."""
    from tensilelite.Common.Architectures import GFX_CHIP_IDS, supportsChipIdPredicate

    arch = next(name for name in sorted(GFX_CHIP_IDS) if supportsChipIdPredicate(name))
    merged, single = _one_real_library(tmp_path, monkeypatch, f"{arch}_0f", arch)
    (record,) = (tmp_path / "alone" / f"{arch}_0f").rglob("record_*.json")
    assert json.loads(record.read_text())["build_check"]["chip_id_failures"] >= 1
    assert merged == single
