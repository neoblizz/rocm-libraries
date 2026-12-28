# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Share one discovery result between the callers that ask for it at the same time."""

from __future__ import annotations

import threading

WAIT_NOTICE_S = 30.0  # how often a waiting caller reports, which also lets a cancelled job stop

_FLIGHTS = {}  # (kind, key) -> the computation running for it
_FLIGHTS_LOCK = threading.Lock()


class _Flight:
    def __init__(self):
        self.owner = threading.get_ident()
        self.done = threading.Event()
        self.error = None


def once(kind, memo, key, compute, progress=None, shared=()):
    """``memo[key]``, computed once for every caller that asks while it is being computed.

    The first caller runs ``compute`` and stores its value; callers that arrive meanwhile wait
    for it and report to ``progress`` every ``WAIT_NOTICE_S``. An error of a ``shared`` type
    is the answer of every waiter too; after any other failure (a cancelled job, say) a waiter
    computes for itself. ``kind`` names the result in the flight table and in the messages.
    """
    name = (kind, key)
    while True:
        with _FLIGHTS_LOCK:
            if key in memo:
                return memo[key]
            flight = _FLIGHTS.get(name)
            first = flight is None
            if first:
                flight = _FLIGHTS[name] = _Flight()
        if first:
            try:
                value = compute()
                with _FLIGHTS_LOCK:
                    memo[key] = value
                return value
            except BaseException as error:
                flight.error = error
                raise
            finally:
                with _FLIGHTS_LOCK:
                    del _FLIGHTS[name]
                flight.done.set()
        if flight.owner == threading.get_ident():
            return compute()  # a nested call by the producer must not wait for itself
        waited = 0
        while True:
            if progress:
                progress(
                    f"waiting for the {kind} discovery of {key} that another request started"
                    + (f" ({waited:.0f} s)" if waited else "")
                )
            if flight.done.wait(WAIT_NOTICE_S):
                break
            waited += WAIT_NOTICE_S
        if shared and isinstance(flight.error, shared):
            raise type(flight.error)(*flight.error.args)
