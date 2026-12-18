# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Resume an indexed benchmark without re-running a completed S or T slot."""

import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from .contracts import decode, document, encode, finite, is_hex, require, sha256
from .verify import REPEATS


class Paused(RuntimeError):
    """The operator has stopped new benchmark invocations."""


def save_record(path, state):
    with NamedTemporaryFile(dir=path.parent, delete=False) as output:
        output.write(encode(state))
        output.flush()
        os.fsync(output.fileno())
    os.replace(output.name, path)
    folder = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(folder)
    finally:
        os.close(folder)


def save_checkpoint(path, state):
    save_record(path, dict(state, checkpoint_sha256=sha256(encode(state))))


@contextmanager
def checkpoint(directory, identifier, binding, *, whole_pair=False):
    """One writer per edit, even if two processes request the same lane."""
    state = dict(
        schema="optgraph.checkpoint/1",
        binding_sha256=sha256(encode(binding)),
        samples=[],
        attempted=0,
        pending=None,
        failure=None,
    )
    if directory is None:
        yield state, lambda: None
        return

    import fcntl

    require(is_hex(identifier), "invalid checkpoint id")
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{identifier}.json"
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if path.exists():
            saved = decode(path.read_bytes())
            document(saved, "checkpoint", "binding_sha256 samples attempted pending failure")
            checksum = saved.pop("checkpoint_sha256", None)
            require(checksum == sha256(encode(saved)), "missing or invalid checkpoint checksum")
            require(saved["binding_sha256"] == state["binding_sha256"], "checkpoint inputs changed")
            samples = saved["samples"]
            require(
                isinstance(samples, list)
                and len(samples) <= 2 * REPEATS
                and all(finite(value) and value > 0 for value in samples),
                "invalid checkpoint samples",
            )
            require(
                saved["failure"] is None
                or (
                    isinstance(saved["failure"], str)
                    and saved["failure"]
                    and len(samples) < 2 * REPEATS
                ),
                "invalid checkpoint failure",
            )
            attempted = saved["attempted"]
            require(
                type(attempted) is int
                and len(samples) <= attempted <= min(2 * REPEATS, len(samples) + 1),
                "invalid attempted count",
            )
            if saved["pending"] is not None:
                require(
                    type(saved["pending"]) is int
                    and saved["pending"] == len(samples)
                    and attempted == len(samples) + 1
                    and len(samples) < 2 * REPEATS
                    and saved["failure"] is None,
                    "invalid pending slot",
                )
                saved.update(pending=None, failure="interrupted slot: unknown outcome; no retry")
                save_checkpoint(path, saved)
            elif saved["failure"] is None:
                require(attempted == len(samples), "missing slot outcome")
                if whole_pair and len(samples) < 2 * REPEATS:
                    saved["failure"] = "interrupted pair: no retry"
                    save_checkpoint(path, saved)
            state = saved
        yield state, lambda: save_checkpoint(path, state)
