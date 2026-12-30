# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A parse the pool took before it failed to start a process is still counted.

The interpreter's process pool queues a call and then starts a process for it. Where that
start fails (the host is out of processes), handing the parse out has failed although the
pool holds it, and a check process the pool already has makes it. The loop that reads
ahead (``coverage.window``) keeps such a parse like any other: what its guard checked by
the pool's end is counted in the session's audit, which stays clean, and the loop goes on
in place.

Real spawned check processes. The start of one more is refused from this process once the
parse it was to be started for is being made by a process the pool already has. No
generator, scorer or GPU.
"""

import concurrent.futures
import contextlib
import errno
import multiprocessing
import os
import threading
import time

import pytest
from kintsugi.advisor.zeroshot import coverage, guard

from . import job_check_cases as cases

WAIT = 60  # seconds a test waits for check processes before it fails
# Skipped where the build itself starts no check process (``coverage.poolable``).
pooled = pytest.mark.skipif(
    not coverage.poolable(),
    reason="no check process is started here: an older Python, small pipes, a long "
    "interpreter path, or the signal that ends a pool's processes ignored or blocked",
)


@pytest.fixture(autouse=True)
def nothing_left_behind():
    """Every test ends without a live check process and with nothing stated on its thread."""
    yield
    assert multiprocessing.active_children() == []
    assert not coverage.stated()


def _until(condition):
    """Wait, up to ``WAIT`` seconds, until ``condition()`` holds; whether it does."""
    deadline = time.monotonic() + WAIT
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return bool(condition())


@pooled
def test_a_parse_queued_before_a_process_could_not_start_is_counted(tmp_path, monkeypatch):
    # Five parses, each of which goes on only once the marker of its own directory is noted.
    notes = [tmp_path / f"notes-{index}" for index in range(5)]
    for directory in notes:
        directory.mkdir()
    contents = [f"wait {directory / 'go'}\n".encode() for directory in notes]
    handing, refused = [], []

    def release(directories):
        for directory in directories:
            cases.note(str(directory), "go")

    start = multiprocessing.context.SpawnProcess.start

    def started_or_refused(process):
        """A process the pool starts for a parse it is handed cannot start: the host is
        out of processes. By then the pool has queued that parse, and here a process it
        already has is making it."""
        if not handing:  # the pool's first process, or one for a wake-up call
            return start(process)
        (at,) = handing
        release(notes[:at])  # the parses handed out before it end, and it is next
        refused.append((at, _until(lambda: any(notes[at].glob("started-*")))))
        raise OSError(errno.EAGAIN, os.strerror(errno.EAGAIN))

    class Released(concurrent.futures.ProcessPoolExecutor):
        """A pool of check processes whose parses may all go on once it is ended."""

        def shutdown(self, wait=True, *, cancel_futures=False):
            release(notes)
            super().shutdown(wait=wait, cancel_futures=cancel_futures)

    monkeypatch.setattr(multiprocessing.context.SpawnProcess, "start", started_or_refused)
    monkeypatch.setattr(concurrent.futures, "ProcessPoolExecutor", Released)

    def reading():
        with coverage.window(cases.parse, len(contents)) as ahead:
            for index, data in enumerate(contents):
                ahead.reading(len(data))
                handing.append(index)
                try:
                    ahead.add(data, data)
                finally:
                    handing.clear()
                while ahead.full():
                    yield ahead.next()
            while ahead:
                yield ahead.next()

    # Whatever happens, no parse waits for its marker longer than the test waits.
    bounded = threading.Timer(WAIT, release, [notes])
    bounded.start()
    try:
        with guard.LibraryFree(allowed_roots=[str(tmp_path)]) as active:
            with coverage.beside(), coverage.checking(3), contextlib.closing(reading()) as turns:
                found = [made[0] if made else cases.parse(data) for data, made in turns]
    finally:
        bounded.cancel()
        bounded.join(WAIT)
    # One start was refused, while a parse was handed out, and a check process the pool
    # already had was making that parse by then.
    assert len(refused) == 1 and refused[0][1] is True
    at = refused[0][0]
    (begun,) = notes[at].glob("started-*")
    pid = int(begun.name.removeprefix("started-"))
    assert pid != os.getpid() and pid in active.children
    # What the guard of that parse checked is in the session's audit: the two notes its
    # process wrote, when it began and when it ended.
    assert str(begun) in active.accessed
    assert str(notes[at] / f"ended-{pid}") in active.accessed
    # Every parse that was handed out has reported: no refusal, and the audit is clean.
    # The processes of a pool that failed are not complete.
    assert not active.violations and active.report()["clean"] is True
    assert not any(child["complete"] for child in active.children.values())
    # The loop went on in place: every item is judged with its parse, made by this process.
    here = [cases.parse(data) for data in contents]
    assert found == here and {value["pid"] for value in found} == {os.getpid()}
