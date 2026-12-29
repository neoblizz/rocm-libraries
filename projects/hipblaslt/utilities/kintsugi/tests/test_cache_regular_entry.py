# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A coverage-cache entry that is not a regular file is a miss that no reader waits for.

The open of a pipe waits for its writer. The readers of the cache are ``coverage._cache_load``
(the matrix and the form rows) and ``mx._load`` (the MX cases); the probes are the stand-ins
of ``test_coverage_cache`` and ``test_mx_command``. CPU only.
"""

import os
import stat
import threading
import time

import pytest
from kintsugi.advisor.zeroshot import coverage, mx

from .advisor_cases import needs_generator
from .test_coverage_cache import ARCH, fake, files  # noqa: F401 - fake is the fixture
from .test_mx_command import F8, PRE, probes, verdict  # noqa: F401 - probes is the fixture

PATIENCE = 20.0  # seconds a reader has before it counts as waiting for the pipe's writer


def unaided(read, pipe):
    """``(whether read() returned by itself, what it returned)``. A reader that still runs
    after PATIENCE is released by opening the other end of ``pipe``: it then reads an empty
    entry, so the test ends either way."""
    box = {}

    def body():
        try:
            box["value"] = read()
        except BaseException as error:  # noqa: BLE001 - raised again in the test's thread
            box["error"] = error

    thread = threading.Thread(target=body, daemon=True)
    thread.start()
    thread.join(PATIENCE)
    alone = not thread.is_alive()
    deadline = time.monotonic() + PATIENCE
    while thread.is_alive() and time.monotonic() < deadline:
        try:
            if stat.S_ISFIFO(os.lstat(pipe).st_mode):
                os.close(os.open(pipe, os.O_WRONLY | os.O_NONBLOCK))
        except OSError:
            pass  # no reader has opened the pipe yet
        thread.join(0.05)
    assert not thread.is_alive(), "the reader could not be released"
    if "error" in box:
        raise box["error"]
    return alone, box["value"]


@pytest.mark.parametrize("kind", ["matrix", "variants"])
def test_a_pipe_in_place_of_an_entry_is_a_miss_and_is_replaced(
    fake, monkeypatch, kind  # noqa: F811 - the fixture
):
    calls, _, cache = fake
    rows_of = {"matrix": coverage.matrix, "variants": coverage.variant_rows}[kind]
    counted = {"matrix": "probe", "variants": "variants"}[kind]

    def later():  # the memos of a later process
        monkeypatch.setattr(coverage, "_MATRIX", {})
        monkeypatch.setattr(coverage, "_VARIANTS", {})

    first = rows_of(ARCH)
    (path,) = files(cache, kind)
    once = calls[counted]
    path.unlink()
    os.mkfifo(path)
    later()
    alone, rows = unaided(lambda: rows_of(ARCH), path)
    assert alone, f"the reader of the {kind} entry waited for a writer of the pipe"
    assert rows == first and calls[counted] == 2 * once
    # A process that writes the cache stores what it probed over the pipe: the next one hits.
    assert stat.S_ISREG(path.lstat().st_mode)
    later()
    assert rows_of(ARCH) == first and calls[counted] == 2 * once


@needs_generator
def test_a_pipe_in_place_of_an_mx_record_is_a_miss_and_is_replaced(
    probes, tmp_path, monkeypatch  # noqa: F811 - the fixture
):
    served = mx.Case(F8, "TN", PRE, PRE, mx.COLUMN, mx.COLUMN)
    probes.answers[served] = verdict(served)
    coverage.set_cache_dir(tmp_path)
    first = mx.matrix(ARCH, only=[F8])
    (path,) = tmp_path.iterdir()
    record = path.read_text()
    path.unlink()
    os.mkfifo(path)
    monkeypatch.setattr(mx, "_MATRIX", {})
    alone, found = unaided(lambda: mx.matrix(ARCH, only=[F8]), path)
    assert alone, "the reader of the MX record waited for a writer of the pipe"
    assert found == first and probes.probed == [served, served]
    assert stat.S_ISREG(path.lstat().st_mode) and path.read_text() == record


def test_an_entry_is_read_as_text_only_from_a_regular_file(tmp_path):
    entry, link, pipe = (tmp_path / name for name in ("entry.json", "link.json", "pipe.json"))
    entry.write_text('{"rows": []}\n')
    link.symlink_to(entry)
    os.mkfifo(pipe)
    assert coverage._entry_text(entry) == coverage._entry_text(link) == '{"rows": []}\n'
    alone, text = unaided(lambda: coverage._entry_text(pipe), pipe)
    assert alone and text is None
    assert coverage._entry_text(tmp_path) is None  # a directory
    with pytest.raises(FileNotFoundError):
        coverage._entry_text(tmp_path / "absent.json")
