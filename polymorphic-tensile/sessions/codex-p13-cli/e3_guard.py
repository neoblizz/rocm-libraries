#!/usr/bin/env python3
"""Usage: imported by e3_run.py and e3_replay.py for the E3 per-lane checks."""

import datetime
import fcntl
import os
import re
import shutil
import subprocess
import time

import e1c
from optgraph.checkpoint import save_record
from optgraph.contracts import SchemaError, decode, require

STAGGER = 2
LIMIT_NS = 45 * 60 * 10**9
CUTOFF = "45-minute lane cutoff"
PRE_SLOT_HOLD = "benchmark on hold"
CLOCK_LAG_S = 52
PREDICTION_EPOCH = 1797631342
BACKOFF = (0, 1, 2)
UNKNOWN = ("unknown KFD ownership", "incomplete KFD ownership")
HOLD = e1c.POOL / "HOLD"


def ready():
    require(not HOLD.exists(), "pool on hold")
    require(shutil.disk_usage(e1c.POOL.parent.parent).free >= 50 << 30, "low disk")


def after_freeze(timestamp):
    local_time = datetime.datetime.fromisoformat(timestamp)
    require(
        local_time.tzinfo is not None
        and local_time.timestamp() + CLOCK_LAG_S > PREDICTION_EPOCH,
        "pool clock does not establish launch after forecast freeze",
    )


def locked(lane):
    require(
        0 <= lane < e1c.LANES
        and os.getenv("HIP_VISIBLE_DEVICES") == os.getenv("PT_GPU") == str(lane),
        "wrong visible GPU",
    )
    path = e1c.POOL / f"gpu{lane}.lock"
    require(os.path.samefile(9, path), "wrong pool lock")
    with path.open("rb") as independent:
        try:
            fcntl.flock(independent, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
    raise SchemaError("pool lock not held")


def capture(command):
    """Keep stdout and stderr of the exact check, even when the probe exits nonzero."""
    start = time.monotonic_ns()
    try:
        result = subprocess.run(command, capture_output=True, timeout=90)
        code, out, err = result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as error:
        code, out, err = 124, error.stdout or b"", error.stderr or b""
    except OSError:
        code, out, err = 127, b"", b"probe unavailable"
    return dict(
        start_ns=start,
        end_ns=time.monotonic_ns(),
        code=code,
        stdout=out.decode("utf-8", "replace"),
        stderr=err.decode("utf-8", "replace"),
    )


def idle_status(lane, attempt):
    stderr = attempt["stderr"].splitlines()
    if (
        attempt["code"] == 1
        and stderr
        and stderr[-1] in UNKNOWN
        and not attempt["stdout"]
    ):
        return stderr[-1]
    if attempt["code"] != 0:
        return "idle probe failed"
    available = attempt["stdout"].splitlines()
    if len(set(available)) != len(available) or not all(
        value in {str(gpu) for gpu in range(e1c.LANES)} for value in available
    ):
        return "invalid idle readings"
    return None if str(lane) in available else "GPU not idle"


def timestamp(value):
    require(type(value) is int and value >= 0, "invalid monotonic timestamp")
    return value


def interval(event, earliest=0, latest=None):
    start, end = timestamp(event["start_ns"]), timestamp(event["end_ns"])
    require(
        earliest <= start <= end and (latest is None or end <= latest),
        "invalid event interval",
    )
    return end


def timeline(witness, earliest=0, latest=None):
    events = list(witness["attempts"])
    if "before" in witness:
        events.append(witness["before"]["meta"])
    if "device" in witness:
        events.append(witness["device"])
    if "halt" in witness:
        events.append(witness["halt"])
    for event in events:
        earliest = interval(event, earliest, latest)
    return earliest


def check_admission(probes, earliest, latest):
    available, kfd = probes["gpus"], probes["kfd"]
    interval(kfd, interval(available, earliest, latest), latest)
    require(
        available["code"] == 0
        and sorted(available["stdout"].splitlines()) == list("01234567"),
        "not all eight lanes idle and unlocked",
    )
    body = re.sub(r"(?m)^=+ GPUs Indexed by PID =+$", "", kfd["stdout"])
    require(
        kfd["code"] == 0
        and body.splitlines().count("No KFD PIDs currently running") == 1
        and not re.search(
            r"\bPID\b|DRM device|Unable|failed|error",
            body + "\n" + kfd["stderr"],
            re.I,
        ),
        "KFD not empty",
    )


def admission(pool):
    ready()
    available = capture(["bash", pool, "gpus"])
    kfd = capture([e1c.ROCM / "bin/rocm-smi", "--showpidgpus"])
    return dict(gpus=available, kfd=kfd)


def check_attempts(lane, attempts):
    """One to three pre-bench samples; only ambiguous ownership may be retried."""
    require(1 <= len(attempts) <= len(BACKOFF), "wrong idle attempt count")
    previous = None
    for ordinal, attempt in enumerate(attempts):
        interval(attempt)
        if ordinal:
            require(previous in UNKNOWN, "retry of a definitive probe")
            gap = attempt["start_ns"] - attempts[ordinal - 1]["end_ns"]
            require(gap >= BACKOFF[ordinal] * 10**9, "missing probe backoff")
        previous = idle_status(lane, attempt)
    return previous


def observe(pool, bus):
    """Bind pool telemetry to the physical PCI function named in the freeze."""
    require(
        re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]", bus), "bad PCI bus"
    )
    root = e1c.PCI / bus
    return dict(
        bus=bus,
        ids=[
            (root / field).read_text().strip()
            for field in ("vendor", "device", "revision")
        ],
        vbios=(root / "vbios_version").read_text().strip(),
        rocm=(e1c.ROCM / ".info/version").read_text().strip(),
        meta=capture(["bash", pool, "meta"]),
    )


def check_metadata(lane, expected, observation):
    interval(observation["meta"])
    pci, device = expected["pci"], expected["provenance"]
    require(
        pci["gpu"] == lane
        and observation["bus"] == pci["bus"]
        and observation["ids"] == pci["ids"]
        and pci["ids"] == ["0x1002", device["pci_device"], device["pci_revision"]],
        "PCI identity mismatch",
    )
    require(observation["vbios"] == device["vbios"], "VBIOS mismatch")
    require(observation["rocm"] == device["rocm_version"], "ROCm mismatch")
    meta = observation["meta"]
    require(meta["code"] == 0, "metadata probe failed")
    values = decode(meta["stdout"].encode())
    require(
        len(values["skus"]) == len(values["power_cap_w"]) == e1c.LANES
        and values["skus"][lane] == device["gpu_sku"]
        and values["clocks"],
        "SKU or clock mismatch",
    )
    require(
        values["power_cap_w"][lane] == device["power_cap_w"] == 750,
        "power cap mismatch",
    )


def check_device(expected, result):
    interval(result)
    require(result["code"] == 0, "HIP query failed")
    match = re.fullmatch(r"([^\s]+)\t([0-9]+)\t([0-9a-fA-F:.]+)\n", result["stdout"])
    require(match, "invalid HIP profile")
    arch, units, bus = match.groups()
    require(
        arch.split(":")[0] == "gfx942" and arch == expected["arch"],
        "wrong HIP architecture",
    )
    require(int(units) == 304, "wrong HIP CU count")
    require(bus.lower() == expected["pci"]["bus"], "wrong visible PCI bus")


def check_halt(lane, expected, witness):
    halt, attempts = witness["halt"], witness["attempts"]
    require(
        witness["lane"] == lane
        and "device" not in witness
        and halt["reason"] in ("pool on hold", "low disk"),
        "invalid safety stop",
    )
    if halt["step"] == "idle":
        require(
            "before" not in witness and len(attempts) < len(BACKOFF),
            "misplaced idle stop",
        )
        if attempts:
            require(
                check_attempts(lane, attempts) in UNKNOWN
                and halt["start_ns"] - attempts[-1]["end_ns"]
                >= BACKOFF[len(attempts)] * 10**9,
                "wrong halted retry",
            )
    else:
        require(check_attempts(lane, attempts) is None, "non-idle before halt")
        if halt["step"] == "metadata":
            require("before" not in witness, "metadata after halt")
        else:
            require(halt["step"] == "device", "wrong stop point")
            check_metadata(lane, expected, witness["before"])
    return halt["reason"]


def check_guard(lane, expected, guard):
    timeline(guard)
    require("halt" not in guard, "safety stop")
    require(guard["lane"] == lane, "misplaced lane guard")
    refusal = check_attempts(lane, guard["attempts"])
    if refusal:
        require("device" not in guard and "before" not in guard, "probe after refusal")
        raise SchemaError(refusal)
    check_metadata(lane, expected, guard["before"])
    check_device(expected, guard["device"])


def guard_lane(lane, expected, pool, helper, output):
    guard = dict(lane=lane, attempts=[])

    def ensure(step):
        start = time.monotonic_ns()
        try:
            ready()
        except SchemaError as error:
            guard["halt"] = dict(
                step=step, start_ns=start, end_ns=time.monotonic_ns(), reason=str(error)
            )
            save_record(output, guard)
            raise

    for delay in BACKOFF:
        if delay:
            time.sleep(delay)
        ensure("idle")
        attempt = capture(["bash", pool, "sample"])
        guard["attempts"].append(attempt)
        save_record(output, guard)
        if idle_status(lane, attempt) not in UNKNOWN:
            break
    refusal = check_attempts(lane, guard["attempts"])
    if refusal:
        raise SchemaError(refusal)
    ensure("metadata")
    guard["before"] = observe(pool, expected["pci"]["bus"])
    save_record(output, guard)
    check_metadata(lane, expected, guard["before"])
    ensure("device")
    guard["device"] = capture([helper, "--locked-lane"])
    save_record(output, guard)
    check_guard(lane, expected, guard)
