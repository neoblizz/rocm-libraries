# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The stop request of an open-ended zero-shot search.

An open-ended search (``synth.synthesize``'s ``open_ended``) has no round limit. It ends its
rounds when the round check passes or when the caller asks. The caller asks with a file
(``FILE_ENV`` names it, and the search stops once it exists) or with a time (``AT_ENV``, in
seconds since the epoch).

This module holds the two settings and reads them. It imports nothing of the search, so a
command names the settings in its help, and checks them, before it loads the search.
"""

from __future__ import annotations

import math
import os
import time

FILE_ENV = "KINTSUGI_STOP_FILE"
AT_ENV = "KINTSUGI_STOP_AT"
REQUESTED = "stop requested: the stop file exists"
SLICE_ENDED = (
    "time slice ended: the search goes on from the carried kernels in the next search of "
    "this library"
)


def deadline():
    """The stop time ``AT_ENV`` gives, in seconds since the epoch, or None without one.

    ValueError for a value that is no finite number, so a time that was mistyped is not run as
    a search without one. The message names the setting and does not repeat its value."""
    text = os.environ.get(AT_ENV)
    if not text:
        return None
    try:
        at = float(text)
    except ValueError:
        at = math.nan
    if not math.isfinite(at):
        raise ValueError(f"{AT_ENV} is not a finite number of seconds since the epoch")
    return at


def requested():
    """Why an open-ended search is asked to end its rounds now, or None. The stop file is asked
    first. ValueError for a stop time that is no finite number (``deadline``)."""
    path = os.environ.get(FILE_ENV)
    if path and os.path.lexists(path):
        return REQUESTED
    at = deadline()
    if at is not None and time.time() >= at:
        return SLICE_ENDED
    return None
