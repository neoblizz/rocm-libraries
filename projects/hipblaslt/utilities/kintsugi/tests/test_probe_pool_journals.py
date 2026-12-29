# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A pool of probe processes leaves no journal behind. Its journal directory goes when the
pool cannot be made, and its journals are closed (the refusals they hold counted in the
session's audit, the directory removed) however the pool is left, also when the pool's own
close fails. Stub probes in real spawned processes for the ways out. CPU only."""

import multiprocessing
import os
import tempfile
from concurrent.futures import ProcessPoolExecutor

import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import discovery, guard

from . import discovery_stubs as stubs
from .test_discovery import ARCH, denied_library, entries, gone, until


def test_a_probe_pool_that_cannot_be_made_leaves_no_journal_directory(tmp_path, monkeypatch):
    made = []

    def directory(**options):
        made.append(tmp_path / f"journals-{len(made)}")
        made[-1].mkdir()
        return str(made[-1])

    def refuse(**_options):
        raise OSError("no more processes")

    monkeypatch.setattr(discovery.tempfile, "mkdtemp", directory)
    monkeypatch.setattr(discovery, "ProcessPoolExecutor", refuse)
    with pytest.raises(OSError, match="no more processes"):
        discovery.Probes(2)
    assert len(made) == 1 and not made[0].exists()


@pytest.mark.parametrize("left", ["normally", "on an error"])
def test_the_journals_are_closed_though_the_pools_own_close_fails(tmp_path, monkeypatch, left):
    class Interrupted(ProcessPoolExecutor):
        """The pool's executor, whose close is interrupted as it ends: by then it has done
        its work, and the pool's processes are gone."""

        def shutdown(self, wait=True, *, cancel_futures=False):
            super().shutdown(wait=wait, cancel_futures=cancel_futures)
            raise KeyboardInterrupt

    real, made = tempfile.mkdtemp, []

    def directory(*arguments, **options):
        made.append(real(*arguments, **options))
        return made[-1]

    log = tmp_path / "probes.log"
    monkeypatch.setenv(stubs.LOG, str(log))
    for name in (stubs.OPEN_FOR, stubs.WORKERS):
        monkeypatch.delenv(name, raising=False)
    library = denied_library(tmp_path, monkeypatch)  # every probe tries to read it
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(tempfile, "mkdtemp", directory)
    monkeypatch.setattr(discovery, "ProcessPoolExecutor", Interrupted)
    with guard.LibraryFree(denied_roots=[tmp_path / "denied"]) as active:
        with pytest.raises(KeyboardInterrupt), discovery.Probes(1) as pool:
            answer = pool.submit(stubs.probe, ARCH, "served", "NN")
            until(answer.done)  # the probe has answered, and nobody reads the answer
            if left == "on an error":
                raise Cancelled("the server stopped this job")
    (probe,) = entries(log)
    # The probe process was refused the read and journalled it. Its result was never read,
    # and the pool's close, or its stop, failed: the journal is read all the same, so the
    # refusal is in the session's audit, and the process's report counts as incomplete.
    assert [(r["path"], r["pid"]) for r in active.violations] == [(str(library), probe["pid"])]
    assert active.children[probe["pid"]]["violations"] == 1
    assert active.children[probe["pid"]]["complete"] is False
    assert active.report()["library_free"] is False
    # And the journal directory the pool made is gone.
    journals = [path for path in made if os.path.basename(path).startswith("kintsugi-probes-")]
    assert len(journals) == 1 and not os.path.exists(journals[0])
    assert gone({probe["pid"]}) and multiprocessing.active_children() == []
