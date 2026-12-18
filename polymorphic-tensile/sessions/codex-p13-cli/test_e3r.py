"""Usage: PYTHONPATH=projects/hipblaslt/utilities python3 -B -m pytest path/to/test_e3r.py"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

import e1c
import e3_guard as guard
import e3_protocol as protocol
import e3_run as runner
import e3r
import e3r_barrier as barrier
import test_e3 as fixture
from optgraph.contracts import SchemaError, encode, sha256


def simulate(tmp_path, monkeypatch, *, refused=None, stop=None, cutoff=False):
    """Use four concurrent CPU workers; intercept all probes and client processes."""
    binary = tmp_path / e1c.BINARIES["hipblaslt-bench"]
    binary.parent.mkdir(parents=True)
    binary.touch(mode=0o700)
    directory = tmp_path / "bundle"
    directory.mkdir()
    run = directory / "run"
    count = 16 if cutoff else 8
    monkeypatch.setattr(protocol, "COUNT", count)
    monkeypatch.setattr(protocol, "DATA", tmp_path)
    monkeypatch.setattr(e3r, "ROOT", tmp_path)
    bench = fixture.panel(count, sha256(b""))
    frozen = dict(
        devices=[fixture.spec(lane) for lane in range(8)],
        library_manifest_sha256="9" * 64,
    )
    digest = sha256(encode(frozen))
    monkeypatch.setattr(protocol, "prepare", lambda *_: (bench, frozen))
    monkeypatch.setattr(e3r, "load", lambda *_: (bench, frozen))
    monkeypatch.setattr(runner, "now", lambda: "2026-12-18T15:30:00-08:00")
    if stop == barrier.TIMEOUT:
        monkeypatch.setattr(barrier, "WAIT_NS", 10**9)
    launched, calls, witnesses = [], [0] * 8, []
    local = threading.local()
    offset = 0
    environment = e1c.environment

    def now():
        return time.monotonic_ns() + offset

    def advance(seconds):
        nonlocal offset
        offset += seconds * 10**9

    jump = threading.Barrier(4, action=lambda: advance(2697), timeout=5)

    def sleep(seconds):
        if seconds == guard.STAGGER:
            previous = run / f"lane-{launched[-1]}/arrival.json"
            limit = time.monotonic() + 5
            while not previous.exists():
                assert time.monotonic() < limit
                time.sleep(0.001)
            advance(seconds)
        else:
            time.sleep(0.001)

    clock = SimpleNamespace(monotonic_ns=now, sleep=sleep)
    for module in (runner, runner.geometry, guard, barrier, e3r):
        monkeypatch.setattr(module, "time", clock)

    def ready():
        if not hasattr(local, "lane") and len(launched) == 4 and stop in barrier.SAFETY:
            raise SchemaError(stop)

    def probe(command):
        lane = getattr(local, "lane", None)
        if command[-1] == "--showpidgpus":
            return fixture.event("No KFD PIDs currently running\n", start=now())
        if lane is None:
            return fixture.event("0\n1\n2\n3\n4\n5\n6\n7\n", start=now())
        if command[-1] == "sample":
            return fixture.event("" if lane == refused else f"{lane}\n", start=now())
        assert command == [directory / "e3-device", "--locked-lane"] and lane != refused
        return fixture.event(fixture.admitted(lane)["device"]["stdout"], start=now())

    def observe(pool, bus):
        result = fixture.metadata(local.lane)
        result["meta"].update(start_ns=now(), end_ns=now())
        return result

    def invoke(command, *, env, stdout=None, **kwargs):
        lane = local.lane
        assert lane != refused and stop is None and command[0] == str(binary)
        assert env["HIP_VISIBLE_DEVICES"] == str(lane)
        assert all(
            (run / f"lane-{other}/arrival.json").exists() for other in barrier.LANES
        )
        assert protocol.read(run / "barrier.json")["reason"] is None
        arm = "T" if "--splitk" in command else "S"
        if "E1_CAPTURE" in env:
            witnesses.append(lane)
            assert env["LD_PRELOAD"] == str(directory / "capture.so")
            Path(env["E1_CAPTURE"]).write_text("\n".join(fixture.traces(4)[arm]) + "\n")
            return SimpleNamespace(returncode=76, stdout=b"", stderr=b"")
        assert "LD_PRELOAD" not in env and command[-1] == "--use_gpu_timer"
        calls[lane] += 1
        if cutoff and calls[lane] == 1:
            jump.wait()
        listing = fixture.printed(command, 10 if arm == "T" else 12)
        if arm == "T":
            listing = listing.replace("; reduction helper", "")
        stdout.write(listing.encode())
        failed = cutoff and lane == 4 and calls[lane] == 2
        return SimpleNamespace(returncode=int(failed), stderr=b"")

    def launch(command, **kwargs):
        lane = int(command[3])
        launched.append(lane)
        assert command[:3] == ["bash", directory / "ptpool.sh", "run"]
        assert command[-7:-1] == [
            "lane",
            tmp_path,
            digest,
            "--lane",
            str(lane),
            "--campaign",
        ]
        future = workers.submit(e3r.worker, tmp_path, digest, lane, command[-1])
        return SimpleNamespace(
            poll=lambda: future.result() if future.done() else None,
            wait=lambda: future.result(timeout=10),
        )

    monkeypatch.setattr(guard, "ready", ready)
    monkeypatch.setattr(guard, "locked", lambda lane: setattr(local, "lane", lane))
    monkeypatch.setattr(guard, "HOLD", tmp_path / "HOLD")
    monkeypatch.setattr(guard, "capture", probe)
    monkeypatch.setattr(guard, "observe", observe)
    monkeypatch.setattr(
        e1c,
        "environment",
        lambda *args: dict(
            environment(*args),
            PT_GPU=str(getattr(local, "lane", "")),
            HIP_VISIBLE_DEVICES=str(getattr(local, "lane", "")),
        ),
    )
    monkeypatch.setattr(e3r.subprocess, "Popen", launch)
    monkeypatch.setattr(e3r.subprocess, "run", invoke)
    with ThreadPoolExecutor(4) as workers:
        assert e3r.launch(tmp_path, digest) == (4 if refused or stop or cutoff else 0)
    assert launched == [3, 4, 6, 7]
    if stop:
        assert not witnesses and not any(calls)
    elif refused:
        assert calls[refused] == 0 and refused not in witnesses
    monkeypatch.setattr(guard, "ready", lambda: None)
    with pytest.raises(FileExistsError):
        e3r.launch(tmp_path, digest)
    return run, digest, bench, frozen


@pytest.mark.parametrize("refused", [None, 3, 7])
def test_barrier_and_f7_wait(tmp_path, monkeypatch, refused):
    args = simulate(tmp_path, monkeypatch, refused=refused)
    run = args[0]
    report = e3r.aggregate(*args)
    assert [row["index"] for row in report["rows"]] == [3, 4, 6, 7]
    assert report["verified"] == 4 - int(bool(refused))
    assert report["prebench_refusals"] == report["unattempted"] == int(bool(refused))
    guard_ends, witness_starts, costs = [], [], []
    for lane in barrier.LANES:
        guard_record = protocol.read(run / f"lane-{lane}/guard.json")
        guard_ends.append(guard.timeline(guard_record))
        status = protocol.read(run / f"lane-{lane}/status.json")
        costs.append(status["end_ns"] - guard_record["attempts"][0]["start_ns"])
        if lane != refused:
            witness = protocol.read(run / f"geometry/{lane:03}/witness.json")
            witness_starts.append(witness["calls"][0]["start_ns"])
    assert max(guard_ends) <= min(witness_starts)
    assert costs[1] >= 4 * 10**9
    assert [lane["exclusive_ns"] for lane in report["lanes"]] == costs
    assert report["exclusive_ns"] == sum(costs)


@pytest.mark.parametrize("stop", [barrier.TIMEOUT, *barrier.SAFETY])
def test_barrier_cancellation_never_touches_a_row(tmp_path, monkeypatch, stop):
    report = e3r.aggregate(*simulate(tmp_path, monkeypatch, stop=stop))
    assert report["barrier_refusal"] == stop and report["unattempted"] == 4
    assert {row["reason"] for row in report["rows"]} == {stop}
    assert report["exclusive_ns"] > 0 and not report["verified"]


def test_cutoff_includes_barrier_and_finishes_the_row(tmp_path, monkeypatch):
    report = e3r.aggregate(*simulate(tmp_path, monkeypatch, cutoff=True))
    rows = {row["index"]: row for row in report["rows"]}
    assert rows[3]["verified"] and rows[3]["attempted"] == 10
    assert rows[11]["reason"] == guard.CUTOFF and not rows[11]["attempted"]
    assert report["attempted_incomplete"] == 1 and rows[4]["attempted"] == 2
    assert rows[15]["verified"]


@pytest.mark.parametrize(
    "field", ["campaign_sha256", "rows_sha256", "gpu", "lane", "missing"]
)
def test_missing_or_foreign_arrival(tmp_path, monkeypatch, field):
    args = simulate(tmp_path, monkeypatch, refused=7)
    path = args[0] / "lane-7/arrival.json"
    if field == "missing":
        path.unlink()
    else:
        path.write_bytes(encode(dict(protocol.read(path), **{field: 0})))
    with pytest.raises((FileNotFoundError, SchemaError)):
        e3r.aggregate(*args)


def test_resealed_release_after_first_span_rejected(tmp_path, monkeypatch):
    args = simulate(tmp_path, monkeypatch)
    run = args[0]
    gate, stop = map(protocol.read, (run / "barrier.json", run / "stop.json"))
    first = protocol.read(run / "lane-3/status.json")["spans"][0]["start_ns"]
    gate["resolved_ns"] = first + 1
    (run / "barrier.json").write_bytes(encode(gate))
    stop["barrier_sha256"] = sha256(encode(gate))
    for entry in stop["workers"]:
        path = run / f"lane-{entry['lane']}/status.json"
        status = dict(protocol.read(path), release_sha256=stop["barrier_sha256"])
        path.write_bytes(encode(status))
        entry["status_sha256"] = sha256(encode(status))
    (run / "stop.json").write_bytes(encode(stop))
    with pytest.raises(SchemaError, match="before release"):
        e3r.aggregate(*args)


def test_no_outside_lanes_or_unrelayed_launch(tmp_path):
    with pytest.raises(SchemaError, match="relay"):
        e3r.main(["launch", str(tmp_path), "a" * 64])
    with pytest.raises(SchemaError, match="replication lane"):
        e3r.worker(tmp_path, "a" * 64, 5, "b" * 64)
