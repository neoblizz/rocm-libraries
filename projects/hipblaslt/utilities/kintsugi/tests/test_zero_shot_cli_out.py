# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The zero-shot driver judges ``--out`` where it writes the job: the directory the path leads
to, which is not the path as written when ``..`` follows a name that does not exist.
CPU fakes only."""

import os

import pytest
from kintsugi.advisor.zeroshot import driver, provenance

from . import zeroshot_fakes as fakes

ARCH = "gfx1201"


def entries(directory):
    """Every entry below ``directory`` with what it holds (None for a directory)."""
    return {
        str(path.relative_to(directory)): path.read_bytes() if path.is_file() else None
        for path in sorted(directory.rglob("*"))
    }


def run(written):
    """The exit status of the driver run with ``--out written``."""
    try:
        return driver.main(["--arch", ARCH, "--out", written])
    except SystemExit as stopped:
        return stopped.code


@pytest.fixture
def jobs(tmp_path, monkeypatch):
    """``jobs``, in the working directory, with an earlier job ``old``, a link ``link`` to
    it, a file ``file`` and an empty directory ``empty``. A build is the fakes'."""
    fakes.install(monkeypatch)
    monkeypatch.setattr(
        provenance, "base", lambda **_: {"server": provenance.server_mode(True, [])}
    )
    found = tmp_path / "jobs"
    (found / "old").mkdir(parents=True)
    (found / "old" / "earlier.txt").write_text("an earlier job\n")
    (found / "link").symlink_to(found / "old")
    (found / "file").write_text("no directory\n")
    (found / "empty").mkdir()
    monkeypatch.chdir(tmp_path)
    return found


@pytest.mark.parametrize("name", ["old", "link"], ids=["a directory", "a link to one"])
def test_out_is_refused_where_it_leads_to_an_earlier_job(jobs, name, capsys):
    before = entries(jobs)
    written = f"jobs/missing/../{name}"  # no "missing": as written, the path does not exist
    status = run(written)
    said = capsys.readouterr()
    # Nothing was written into the earlier job, or anywhere beside it.
    assert entries(jobs) == before
    assert status == 2 and not said.out
    assert said.err.endswith(
        f"error: --out {written} leads to {(jobs / 'old').resolve()}, which exists and is "
        "not an empty directory\n"
    )


@pytest.mark.parametrize("name", ["old", "link", "file"])
def test_out_that_exists_as_written_is_refused_in_the_same_words(jobs, name, capsys):
    before = entries(jobs)
    status = run(f"jobs/{name}")
    said = capsys.readouterr()
    assert entries(jobs) == before and status == 2 and not said.out
    assert said.err.endswith(f"error: --out jobs/{name} exists and is not an empty directory\n")


@pytest.mark.parametrize("name", ["new", "empty"], ids=["a new directory", "an empty one"])
def test_out_that_leads_to_no_earlier_job_is_built_there(jobs, name, capsys):
    before = entries(jobs / "old")
    assert run(f"jobs/missing/../{name}") == 0
    assert "\nCHECKS PASSED: 4 libraries" in capsys.readouterr().out
    assert (jobs / name / "zero-shot-job.json").is_file()
    assert not (jobs / "missing").exists() and entries(jobs / "old") == before


@pytest.mark.skipif(os.geteuid() == 0, reason="the superuser may search any directory")
def test_out_the_system_cannot_walk_is_an_error_as_before(jobs):
    """As written, the path goes through a directory that may not be searched. Nothing can say
    where it leads, so no job is built where its ".." would lead."""
    locked = jobs / "locked"
    locked.mkdir()
    locked.chmod(0)
    try:
        with pytest.raises(PermissionError):
            run("jobs/locked/missing/../../fresh")
    finally:
        locked.chmod(0o700)
    assert not (jobs / "fresh").exists()
