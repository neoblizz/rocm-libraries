# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Store one checksummed measurement per edit, never partial timing samples.

Claim the edit, call begin() before the probe, then finish(record) after the
last pair. A crash leaves an interrupted attempt. An explicit retry starts
again at the probe, without reusing any samples from the previous attempt.
"""

import re
from contextlib import ExitStack, contextmanager
from pathlib import Path

from .decision import REPEATS
from .schema import atomic_write, decode, document, encode, finite, is_hex, require, sha256

_SCHEMA = "kintsugi.receipt/1"
_DIGEST = re.compile("[0-9a-f]{64}")


class ReceiptError(Exception):
    """One edit cannot be claimed, resumed or saved."""


class Receipt:
    """A claimed edit. Only a new claim can start a measurement."""

    def __init__(self, path: Path | None, edit_id: str, inputs_sha256: str):
        self.status = "new"
        self.record: dict | None = None
        self._path = path
        self._edit_id = edit_id
        self._inputs_sha256 = inputs_sha256
        self._attempts = 0
        self._running = False
        self._closed = False

    def _resume(self, retry_interrupted: bool) -> None:
        if self._path is None:
            return
        try:
            data = self._path.read_bytes()
        except FileNotFoundError:
            return
        try:
            saved = decode(data)
        except (ValueError, RecursionError) as error:
            raise ReceiptError(f"{self._path}: invalid JSON: {error}") from error

        require(isinstance(saved, dict), "expected a receipt object")
        checksum = saved.pop("receipt_sha256", None)
        require(checksum == sha256(encode(saved)), "missing or invalid receipt checksum")
        require(data == encode(dict(saved, receipt_sha256=checksum)), "noncanonical receipt JSON")
        require(saved.get("schema") == _SCHEMA, "unsupported receipt schema")
        require(saved.get("edit_id") == self._edit_id, "receipt belongs to a different edit")
        require(saved.get("inputs_sha256") == self._inputs_sha256, "inputs digest mismatch")
        attempts = saved.get("attempts")
        require(
            isinstance(attempts, int) and not isinstance(attempts, bool) and attempts > 0,
            "invalid attempt count",
        )
        self._attempts = attempts
        record = saved.get("record")
        if saved.get("status") == "complete":
            self._check_record(record)
            self.record = record
            self.status = "complete"
        else:
            require(
                saved.get("status") == "in_progress" and record is None, "invalid receipt state"
            )
            if not retry_interrupted:
                self.status = "interrupted"

    def _check_record(self, record):
        """Check the measurement header. The runner checks its commands and incumbent."""
        required = {"decision", "detail", "noise_floor_pct", "repeats", "bitwise_ok"}
        if (
            not isinstance(record, dict)
            or record.get("schema") != "kintsugi.measurement/1"
            or record.get("verifier") != "bench"
            or record.get("edit_id") != self._edit_id
            or not required.issubset(record)
        ):
            raise ReceiptError(f"{self._path}: expected a measurement for edit {self._edit_id}")

    def _write(self, attempts, record):
        if self._path is None:
            return
        state = {
            "schema": _SCHEMA,
            "edit_id": self._edit_id,
            "inputs_sha256": self._inputs_sha256,
            "attempts": attempts,
            "status": "in_progress" if record is None else "complete",
            "record": record,
        }
        try:
            state["receipt_sha256"] = sha256(encode(state))
            atomic_write(self._path, encode(state), overwrite=True)
        except (OSError, ValueError, TypeError, RecursionError) as error:
            raise ReceiptError(f"{self._path}: cannot save receipt: {error}") from error

    def begin(self) -> None:
        """Commit the attempt marker before launching anything on the GPU."""
        if self._closed or self._running or self.status != "new":
            raise ReceiptError(f"{self._path}: begin requires a new claim")
        self._write(self._attempts + 1, None)
        self._attempts += 1
        self._running = True

    def finish(self, record: dict) -> None:
        """Replace the attempt marker with the entire measurement in one write."""
        if self._closed or not self._running:
            raise ReceiptError(f"{self._path}: finish requires an active attempt")
        self._check_record(record)
        self._write(self._attempts, record)
        self.record = record
        self.status = "complete"
        self._running = False


class Receipts:
    """Claim edits in a shared directory, or disable persistence with None."""

    def __init__(self, directory: Path | None):
        self.directory = Path(directory) if directory is not None else None

    @contextmanager
    def claim(self, edit_id: str, inputs_sha256: str, *, retry_interrupted: bool = False):
        """Lock a stable sibling file because each update replaces the JSON inode."""
        if not isinstance(edit_id, str) or not _DIGEST.fullmatch(edit_id):
            raise ReceiptError(f"invalid edit ID: {edit_id!r}")
        path = self.directory / f"{edit_id}.json" if self.directory is not None else None
        if not isinstance(inputs_sha256, str) or not _DIGEST.fullmatch(inputs_sha256):
            raise ReceiptError(f"{path}: invalid inputs digest")
        receipt = Receipt(path, edit_id, inputs_sha256)
        with ExitStack() as locks:
            try:
                if path is not None:
                    import fcntl

                    path.parent.mkdir(parents=True, exist_ok=True)
                    lock = locks.enter_context(path.with_suffix(".lock").open("a"))
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                receipt._resume(retry_interrupted)
            except BlockingIOError as error:
                raise ReceiptError(f"{path}: locked by another run") from error
            except (OSError, ValueError, RecursionError) as error:
                raise ReceiptError(f"{path}: {error}") from error
            try:
                yield receipt
            finally:
                receipt._closed = True


class Paused(RuntimeError):
    """The operator has stopped new benchmark invocations."""


def save_checkpoint(path, state):
    saved = dict(state, checkpoint_sha256=sha256(encode(state)))
    atomic_write(path, encode(saved), overwrite=True)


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
