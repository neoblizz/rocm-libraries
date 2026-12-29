# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A server that has reached the end of its input starts no job."""

import io
import json

from . import zeroshot_fakes as fakes

WAIT = 30.0  # the most a tool call here waits for its job, which ends at once


def test_a_job_claimed_after_the_end_of_input_starts_nothing(tmp_path, monkeypatch):
    fakes.install(monkeypatch)
    with fakes.session(tmp_path):
        server = fakes.server(tmp_path)
        ran = []
        # While the server reads its input a job runs.
        first = server.handlers._job(
            "probe", {"wait_seconds": WAIT}, lambda job: ran.append(1), None
        )
        assert ran == [1] and first.get("error") is None
        server.serve(io.BytesIO(b""), io.BytesIO())  # the end of input: the server stops
        # A tool call that was still at work claims its job now. The server has cancelled the
        # jobs it had: this one is not among them, and it ends before its function runs.
        late = server.handlers._job(
            "probe", {"wait_seconds": WAIT}, lambda job: ran.append(2), None
        )
        assert ran == [1]
        assert late["state"] != first["state"]
        assert "the end of its input" in json.dumps(late["error"])
