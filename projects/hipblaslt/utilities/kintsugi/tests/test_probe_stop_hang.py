# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A pool of probe processes that is stopped while a probe's result is on its way.

The executor's thread reads each result from a pipe whose writing end the parent holds as well
as the probe processes. A process that is killed in the middle of a message leaves that thread
reading for the rest of it, and the pool's stop waits for the thread. Real probe processes, no
generator. CPU only."""

import contextlib
import threading
from multiprocessing import connection

import pytest
from kintsugi.advisor.jobs import Cancelled
from kintsugi.advisor.zeroshot import discovery

from .test_discovery import PATIENCE, gone, threads

LARGE = 1 << 24  # bytes of a probe's value: many times what the result pipe holds


@pytest.mark.parametrize("killer", ("the stop", "another"))
def test_a_pool_stopped_while_a_result_is_on_its_way_comes_back(monkeypatch, killer):
    """A cancelled job stops the pool while a probe process is still writing its result, or
    after something else killed the process in the middle of it, as the kernel does to one
    that runs out of memory."""
    arriving, made, sending = threading.Event(), [], []

    class Slow(discovery.Probes):
        """A pool whose executor reads a result only once the process that sends it is gone:
        until then the pipe holds what fits of the message and the process writes the rest."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            made.append(self)
            reader, processes = self.pool._result_queue._reader, self.pool._processes
            recv = reader.recv

            def late():
                sending[:] = processes.values()
                if killer == "another":
                    for process in sending:
                        process.kill()
                arriving.set()
                connection.wait([process.sentinel for process in sending])
                return recv()

            reader.recv = late

    def cancelled(done, total):
        if arriving.is_set():
            raise Cancelled("the job was cancelled")

    def enumeration(_index):
        # The probe is ``bytes``: its value is that many bytes.
        return discovery.each(1, bytes, [(LARGE,)], tick=cancelled)

    monkeypatch.setattr(discovery, "Probes", Slow)
    monkeypatch.setattr(discovery, "WAIT_NOTICE_S", 0.05)
    running, _, errors = threads(1, enumeration)
    try:
        running[0].join(PATIENCE)
        assert not running[0].is_alive(), "the stopped pool did not come back"
        assert arriving.is_set(), "the result did not pass the reader this test slows"
        assert isinstance(errors[0], Cancelled), errors[0]
        assert len(sending) == 1 and gone({process.pid for process in sending})
    finally:
        if running[0].is_alive():  # a pool that hangs is let go, so that the test fails and ends
            for process in sending:
                process.kill()
            for pool in made:
                with contextlib.suppress(AttributeError, OSError):
                    pool.pool._result_queue._writer.close()
            running[0].join(PATIENCE)
