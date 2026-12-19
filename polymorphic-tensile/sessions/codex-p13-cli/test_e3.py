"""Usage: PYTHONPATH=projects/hipblaslt/utilities python3 -B -m pytest path/to/test_e3.py"""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

import e1c
import e3_geometry as geometry
import e3_guard as guard
import e3_protocol as protocol
import e3_replay as replay
import e3_run as runner
from optgraph.contracts import SchemaError, decode, edit_id, encode, sha256
from optgraph.tests.test_bench import bench_case, printed
from optgraph.tests.test_cli import documents

ARCH = "gfx942:sramecc+:xnack-"
UNKNOWN = "unknown KFD ownership"


def spec(lane=1):
    return dict(
        arch=ARCH,
        pci=dict(
            gpu=lane, bus=f"0000:{lane:02x}:00.0", ids=["0x1002", "0x74a9", "0x00"]
        ),
        provenance=dict(
            git_sha="1" * 40,
            gpu_sku="TEST",
            pci_device="0x74a9",
            pci_revision="0x00",
            power_cap_w=750,
            vbios="TEST-1",
            rocm_version="7.2.0",
        ),
    )


def event(out="", err="", code=0, start=0):
    return dict(start_ns=start, end_ns=start, code=code, stdout=out, stderr=err)


def metadata(lane=1):
    values = dict(power_cap_w=[750] * 8, skus=["TEST"] * 8, clocks="test clocks")
    expected = spec(lane)
    return dict(
        bus=expected["pci"]["bus"],
        ids=expected["pci"]["ids"],
        vbios="TEST-1",
        rocm="7.2.0",
        meta=event(encode(values).decode(), start=4 * 10**9),
    )


def admitted(lane=1):
    return dict(
        lane=lane,
        attempts=[event(f"{lane}\n")],
        before=metadata(lane),
        device=event(f"{ARCH}\t304\t{spec(lane)['pci']['bus']}\n", start=5 * 10**9),
    )


@pytest.mark.parametrize("accepted", [True, False])
def test_only_ambiguous_prebench_probes_can_retry(tmp_path, monkeypatch, accepted):
    attempts, delays = [], []
    output = tmp_path / "guard.json"

    def probe(command):
        if command[-1] == "--locked-lane":
            assert accepted and len(attempts) == 3
            return admitted()["device"]
        assert command == ["bash", "pool", "sample"]
        if attempts:
            assert decode(output.read_bytes())["attempts"] == attempts
        start = sum(delays) * 10**9
        result = event(err="warning\n" + UNKNOWN + "\n", code=1, start=start)
        if accepted and len(attempts) == 2:
            result = event("1\n", start=start)
        attempts.append(result)
        return result

    monkeypatch.setattr(guard, "capture", probe)
    monkeypatch.setattr(guard, "observe", lambda *_: metadata())
    monkeypatch.setattr(guard, "ready", lambda: None)
    monkeypatch.setattr(guard.time, "sleep", delays.append)
    if accepted:
        guard.guard_lane(1, spec(), "pool", "helper", output)
        guard.check_guard(1, spec(), decode(output.read_bytes()))
    else:
        with pytest.raises(SchemaError, match=UNKNOWN):
            guard.guard_lane(1, spec(), "pool", "helper", output)
        with pytest.raises(SchemaError, match=UNKNOWN):
            guard.check_guard(1, spec(), decode(output.read_bytes()))
    assert len(attempts) == 3 and delays == [1, 2]
    assert decode(output.read_bytes())["attempts"] == attempts


@pytest.mark.parametrize(
    "result,reason",
    [
        (event("0\n2\n"), "not idle"),
        (event("1\n1\n"), "invalid idle"),
        (event("1\nwarning\n"), "invalid idle"),
        (event("1\n", code=1), "probe failed"),
        (event(code=124), "probe failed"),
    ],
)
def test_busy_or_malformed_never_retried(tmp_path, monkeypatch, result, reason):
    output = tmp_path / "guard.json"
    monkeypatch.setattr(guard, "ready", lambda: None)
    monkeypatch.setattr(guard, "capture", lambda command: result)
    monkeypatch.setattr(guard.time, "sleep", lambda *_: pytest.fail("retry"))
    with pytest.raises(SchemaError, match=reason):
        guard.guard_lane(1, spec(), "pool", "helper", output)
    assert decode(output.read_bytes()) == dict(lane=1, attempts=[result])


def test_replay_rejects_missing_backoff_and_post_success_retry():
    with pytest.raises(SchemaError, match="count"):
        guard.check_attempts(1, [event()] * 4)
    with pytest.raises(SchemaError, match="backoff"):
        guard.check_attempts(1, [event(err=UNKNOWN, code=1), event("1\n")])
    with pytest.raises(SchemaError, match="definitive"):
        guard.check_attempts(1, [event("1\n"), event("1\n", start=10**9)])


@pytest.mark.parametrize(
    "old,new",
    [
        ("gfx942", "gfx950"),
        ("xnack-", "xnack+"),
        ("304", "228"),
        (":01:", ":02:"),
        ("\n", "\textra\n"),
    ],
)
def test_hip_profile_from_visible_device(old, new):
    actual = admitted()
    guard.check_guard(1, spec(), actual)
    result = actual["device"]
    result["stdout"] = result["stdout"].replace(old, new)
    with pytest.raises(SchemaError):
        guard.check_guard(1, spec(), actual)


@pytest.mark.parametrize("value", [-1, True, 1.0, 6 * 10**9])
def test_bad_probe_timestamp_rejected(value):
    actual = admitted()
    actual["device"]["start_ns"] = value
    with pytest.raises(SchemaError):
        guard.check_guard(1, spec(), actual)
    actual = admitted()
    actual["attempts"][0]["end_ns"] = value
    with pytest.raises(SchemaError):
        guard.check_guard(1, spec(), actual)


def test_power_revision_and_hardware_are_lane_specific():
    actual = admitted()
    for field, value in (
        ("bus", "0000:02:00.0"),
        ("ids", ["0x1002", "0x74a9", "0x01"]),
        ("ids", ["0x1002", "0x74a0", "0x00"]),
        ("rocm", "7.0.0"),
        ("vbios", "TEST-2"),
    ):
        altered = deepcopy(actual)
        altered["before"][field] = value
        with pytest.raises(SchemaError):
            guard.check_guard(1, spec(), altered)
    for field, value in (("power_cap_w", 600), ("skus", "OTHER")):
        altered = deepcopy(actual)
        meta = altered["before"]["meta"]
        fields = decode(meta["stdout"].encode())
        fields[field][1] = value
        meta["stdout"] = encode(fields).decode()
        with pytest.raises(SchemaError):
            guard.check_guard(1, spec(), altered)


def test_captures_probe_stderr(monkeypatch):
    monkeypatch.setattr(
        guard.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=1, stdout=b"", stderr=(UNKNOWN + "\n").encode()
        ),
    )
    captured = guard.capture(["fixture"])
    assert captured["stderr"] == UNKNOWN + "\n"
    assert guard.check_attempts(1, [captured]) == UNKNOWN


def fixture_row(index):
    edit, bench = bench_case()
    case = bench["cases"][edit["id"]]
    case["key"]["gcnArchName"] = ARCH
    source = dict(documents(edit)[0]["source"], edit_id_scheme="logic-row-v1")
    edit.update(
        exact_index=index, solution_index=3, derived_changes={"AutoGSU": [-1, 4]}
    )
    edit["id"] = edit_id(edit, source)
    name = f"sample-{index}"
    identity = dict(
        case=name,
        uid=case["solution_uid"],
        wire="x1",
        release="example",
        main="kernel.co",
        image="1" * 64,
        helpers={"helper.hsaco": "2" * 64},
    )
    stages = [sha256(b"kernel"), sha256(b"reduction helper")]
    return dict(
        case,
        edit=edit,
        source=source,
        case=name,
        identity=identity,
        macro_tile=[16, 64],
        threads=256,
        stage_digests=dict(S=stages, T=stages[:1]),
    )


def panel(count, binary):
    inputs = dict(
        schema="e3.inputs/1",
        verifier_git="a" * 40,
        sample_sha256="b" * 64,
        predictions_sha256="c" * 64,
        rows=[fixture_row(index) for index in range(count)],
    )
    return protocol.roster(
        inputs, dict(client="0" * 40, binaries={"hipblaslt-bench": binary}), {}
    )


def test_fixed_400_row_schedule_uses_installed_index():
    bench = panel(400, "1" * 64)
    for lane in range(8):
        assigned = bench["order"][lane::8]
        assert len(assigned) == 50
        for identifier in assigned:
            case = bench["cases"][identifier]
            assert case["lane"] == lane and len(case["argv"]) == 10
            for ordinal, command in enumerate(case["argv"]):
                assert command[command.index("--solution_index") + 1] == "2219"
                assert ("--splitk" in command) == bool(ordinal % 2)
    with pytest.raises(SchemaError, match="invalid E3 panel"):
        panel(399, "1" * 64)


def test_bias_off_frozen_restriction_and_workspace(monkeypatch):
    row = fixture_row(0)
    edit = row["edit"]
    edit["solution_index"] = 0
    edit["derived_changes"]["WorkspaceCheck"] = [[4, 0, 4], [4, 0, 1]]
    identifier = edit["id"] = edit_id(edit, row["source"])
    row["key"].update(bias_type=2, epilogue=1, bias_vector=0)
    case = protocol.checked_case(row, 0)
    assert all(
        "--bias_vector" not in command and "--bias_type" not in command
        for command in case["argv"]
    )
    item = dict(
        index=0,
        lane=0,
        key=deepcopy(case["key"]),
        solution_uid=case["solution_uid"],
        restricted_sha256=case["source"]["logic_sha256"],
        split=4,
        symbol_sha256=sha256(b"kernel"),
    )
    sample = dict(rows=[item])
    monkeypatch.setattr(protocol, "SAMPLE", sha256(encode(sample)))
    monkeypatch.setattr(protocol, "ORDER", sha256(encode([identifier])))
    bench = dict(
        cases={identifier: case},
        order=[identifier],
        label_source_sha256=protocol.SAMPLE,
    )
    protocol.match_sample(bench, sample)
    for field, value in (
        ("kernel_name", "other"),
        ("index", 1),
        ("solution_uid", "0uOther"),
    ):
        with pytest.raises(SchemaError, match="incumbent"):
            protocol.match_sample(
                dict(bench, cases={identifier: dict(case, **{field: value})}), sample
            )
    case["edit"]["derived_changes"]["WorkspaceCheck"][0][2] = 2
    with pytest.raises(SchemaError, match="workspace"):
        protocol.match_sample(bench, sample)


@pytest.mark.parametrize(
    "field,value",
    [
        ("uid", "0uDifferent"),
        ("wire", "missing"),
        ("release", ".."),
        ("image", ""),
        ("main", "../kernel.co"),
    ],
)
def test_unbound_installed_identity(field, value):
    row = fixture_row(0)
    row["identity"][field] = value
    with pytest.raises(SchemaError):
        protocol.checked_case(row, 0)


def test_launch_requires_relay(tmp_path):
    with pytest.raises(SchemaError, match="relay"):
        runner.main(["launch", str(tmp_path), "1" * 64])


def test_freeze_uses_corrected_pool_clock():
    with pytest.raises(SchemaError, match="pool clock"):
        guard.after_freeze("2026-12-18T14:01:30-08:00")
    guard.after_freeze("2026-12-18T14:01:31-08:00")
    with pytest.raises(SchemaError, match="pool clock"):
        guard.after_freeze("2026-12-18T14:02:50")


def traces(split, tiles=92):
    parent = "/fixture/pt-data/codex-cover11/abi1/inputs/example/"
    main = parent + "kernel.co\tkernel\t"
    suffix = " 1 1 256 1 1 0 0\taa\t8"
    baseline = [main + str(split * tiles * 256) + suffix]
    if split > 1:
        baseline.append(parent + "helper.hsaco\treduction helper\t256" + suffix)
    return dict(S=baseline, T=[main + str(tiles * 256) + suffix])


def simulate(
    tmp_path,
    monkeypatch,
    fail_slot=False,
    cutoff=False,
    holds=None,
    mismatch=False,
    late_hold=False,
):
    binary = tmp_path / e1c.BINARIES["hipblaslt-bench"]
    binary.parent.mkdir(parents=True)
    binary.touch(mode=0o700)
    (tmp_path / "ptpool.sh").touch()
    (tmp_path / "e3-device").touch()
    (tmp_path / "capture.so").touch()
    count = 16 if cutoff else 8
    monkeypatch.setattr(protocol, "COUNT", count)
    monkeypatch.setattr(protocol, "DATA", tmp_path)
    monkeypatch.setattr(protocol, "POOL", sha256(b""))
    bench = panel(count, sha256(b""))
    frozen = dict(
        devices=[spec(lane) for lane in range(8)],
        library_manifest_sha256="9" * 64,
        query_sha256=sha256(b""),
        capture_sha256=sha256(b""),
    )
    digest = sha256(encode(frozen))
    monkeypatch.setattr(protocol, "prepare", lambda *_: (bench, frozen))
    monkeypatch.setattr(protocol, "load", lambda *_: (bench, frozen))
    clock = 0
    lane = None
    calls = [0] * 8
    checks = [0] * 8
    holds = holds or {}
    starts = []
    environment = e1c.environment

    def sleep(seconds):
        nonlocal clock
        clock += seconds * 10**9

    def launch(command, **kwargs):
        nonlocal lane
        lane = int(command[3])
        assert command[:3] == ["bash", tmp_path / "ptpool.sh", "run"]
        assert command[-5:] == ["lane", tmp_path, digest, "--lane", str(lane)]
        starts.append(clock)
        code = runner.worker(tmp_path, digest, lane)
        if late_hold and lane == 2:
            guard.HOLD.unlink()
        return SimpleNamespace(wait=lambda: code)

    def probe(command):
        if command[-1] == "gpus":
            return event("0\n1\n2\n3\n4\n5\n6\n7\n", start=clock)
        if command[-1] == "--showpidgpus":
            return event("No KFD PIDs currently running\n", start=clock)
        if command[-1] == "sample":
            if lane == 1:
                return event(err=UNKNOWN, code=1, start=clock)
            return event(f"{lane}\n", start=clock)
        assert command == [tmp_path / "e3-device", "--locked-lane"] and lane != 1
        return event(admitted(lane)["device"]["stdout"], start=clock)

    def observe(pool, bus):
        current = metadata(lane)
        current["meta"].update(start_ns=clock, end_ns=clock)
        return current

    def invoke(command, *, env, stdout=None, **kwargs):
        assert Path(command[0]) == binary and lane != 1
        if "E1_CAPTURE" in env:
            if late_hold and lane == 2 and "--splitk" in command:
                sleep(1)
                guard.HOLD.touch()
            assert env["LD_PRELOAD"] == str(tmp_path / "capture.so")
            assert "--use_gpu_timer" not in command and command[-4:] == [
                "-i",
                "1",
                "-j",
                "2",
            ]
            arm = "T" if "--splitk" in command else "S"
            trace = traces(1 if mismatch and lane == 2 else 4)[arm]
            with Path(env["E1_CAPTURE"]).open("x") as log:
                log.write("\n".join(trace) + "\n")
            code = 76 if len(trace) == int(env["E1_LIMIT"]) else 77
            return SimpleNamespace(returncode=code, stdout=b"", stderr=b"")
        assert "LD_PRELOAD" not in env and command[-1] == "--use_gpu_timer"
        calls[lane] += 1
        if cutoff and calls[lane] == 1:
            sleep(45 * 60)
        listing = printed(command, 10 if "--splitk" in command else 12)
        if "--splitk" in command:
            listing = listing.replace("; reduction helper", "")
        stdout.write(listing.encode())
        failed = fail_slot and lane == 3 and calls[lane] == 2
        return SimpleNamespace(returncode=int(failed), stderr=b"")

    def locked(actual):
        assert actual == lane

    def ready():
        if lane in holds:
            checks[lane] += 1
            if checks[lane] == holds[lane]:
                sleep(1)
                raise SchemaError("pool on hold" if lane % 2 else "low disk")

    monkeypatch.setattr(guard, "locked", locked)
    monkeypatch.setattr(guard, "ready", ready)
    monkeypatch.setattr(guard, "HOLD", tmp_path / "HOLD")
    monkeypatch.setattr(guard, "observe", observe)
    monkeypatch.setattr(guard, "capture", probe)
    monkeypatch.setattr(runner.time, "monotonic_ns", lambda: clock)
    monkeypatch.setattr(runner, "now", lambda: "2026-12-18T14:20:00-08:00")
    monkeypatch.setattr(runner.time, "sleep", sleep)
    monkeypatch.setattr(
        e1c,
        "environment",
        lambda *args: dict(
            environment(*args), PT_GPU=str(lane), HIP_VISIBLE_DEVICES=str(lane)
        ),
    )
    monkeypatch.setattr(runner.subprocess, "Popen", launch)
    monkeypatch.setattr(runner.subprocess, "run", invoke)
    assert runner.launch(tmp_path, digest) == 4
    assert starts[0] == 0 and all(
        right - left >= 2 * 10**9 for left, right in zip(starts, starts[1:])
    )
    expected = [10, 0, 10, 2 if fail_slot else 10, 10, 10, 10, 10]
    if mismatch or late_hold:
        expected[2] = 0
    for held in holds:
        expected[held] = 0
    assert calls == expected
    with pytest.raises(FileExistsError):
        runner.launch(tmp_path, digest)
    with pytest.raises(SchemaError, match="no active relay"):
        runner.worker(tmp_path, digest, lane)
    return tmp_path / "run", digest, bench, frozen


@pytest.mark.parametrize("fail_slot", [False, True])
def test_frozen_aggregate_counts_prebench_refusal(tmp_path, monkeypatch, fail_slot):
    args = simulate(tmp_path, monkeypatch, fail_slot)
    run = args[0]
    report = replay.aggregate(*args)
    assert report["integrity_ok"] and report["prebench_refusals"] == 1
    assert report["refused"] == 1 + int(fail_slot) and report["verified"] == 7 - int(
        fail_slot
    )
    assert (
        report["rows"][1]["reason"] == UNKNOWN and report["rows"][1]["attempted"] == 0
    )
    assert len(protocol.read(run / "lane-1/guard.json")["attempts"]) == 3
    assert not (run / "records/001.json").exists() and not (run / "slots/001").exists()
    if fail_slot:
        assert report["rows"][3]["attempted"] == 2 and not report["rows"][3]["verified"]
    (run / "slots/000/0-S.log").write_bytes(b"tampered")
    damaged = replay.aggregate(*args)
    assert not damaged["integrity_ok"] and damaged["verified"] == report["verified"] - 1
    assert damaged["rows"][0]["reason"] == "wrong slot or log"
    (run / "lane-1/status.json").unlink()
    missing = replay.aggregate(*args)
    assert not missing["integrity_ok"] and missing["prebench_refusals"] == 0
    assert not missing["rows"][1]["verified"] and len(missing["rows"]) == 8
    assert report["unattempted"] == 1 and report["attempted_incomplete"] == int(
        fail_slot
    )


def test_refusal_clock_and_exclusive_lane_cost(tmp_path, monkeypatch):
    args = simulate(tmp_path, monkeypatch)
    run = args[0]
    report = replay.aggregate(*args)
    path = run / "lane-1/guard.json"
    status = run / "lane-1/status.json"
    stop = run / "stop.json"
    witness, worker, panel_stop = map(protocol.read, (path, status, stop))
    witness["attempts"][-1]["end_ns"] = panel_stop["end_ns"] + 10**9
    path.write_bytes(encode(witness))
    worker["guard_sha256"] = sha256(path.read_bytes())
    status.write_bytes(encode(worker))
    panel_stop["workers"][1]["status_sha256"] = sha256(status.read_bytes())
    stop.write_bytes(encode(panel_stop))
    damaged = replay.aggregate(*args)
    assert not damaged["integrity_ok"] and damaged["lanes"][1]["state"] == "invalid"
    assert damaged["refused"] == 0 and damaged["invalid"] == 1
    assert damaged["exclusive_ns"] is None
    assert report["lanes"][1]["exclusive_ns"] == 3 * 10**9
    assert report["exclusive_ns"] == sum(
        lane["exclusive_ns"] for lane in report["lanes"]
    )


def test_cutoff_never_relabels_or_interrupts_an_attempt(tmp_path, monkeypatch):
    report = replay.aggregate(
        *simulate(tmp_path, monkeypatch, fail_slot=True, cutoff=True)
    )
    assert (
        report["integrity_ok"] and report["exclusive_ns"] == (7 * 45 * 60 + 3) * 10**9
    )
    assert report["verified"] == 6 and report["unattempted"] == 9
    assert report["attempted_incomplete"] == 1 and report["rows"][3]["attempted"] == 2
    assert report["rows"][0]["verified"] and report["rows"][0]["attempted"] == 10
    for row in report["rows"][8:]:
        assert row["reason"] == (UNKNOWN if row["lane"] == 1 else guard.CUTOFF)
        assert row["attempted"] == 0


def test_wrong_resolver_split_never_timed(tmp_path, monkeypatch):
    args = simulate(tmp_path, monkeypatch, mismatch=True)
    report = replay.aggregate(*args)
    assert report["integrity_ok"] and report["resolver_discrepancies"] == [2]
    assert (
        report["rows"][2]["observed_split"] == 1 and report["rows"][2]["attempted"] == 0
    )
    assert report["rows"][3]["observed_split"] == 4 and report["verified"] == 6
    assert not (args[0] / "slots/002").exists()
    (args[0] / "geometry/002/S.trace").write_bytes(b"changed")
    assert not replay.aggregate(*args)["integrity_ok"]


def test_hold_after_geometry_never_starts_a_timed_slot(tmp_path, monkeypatch):
    args = simulate(tmp_path, monkeypatch, late_hold=True)
    report = replay.aggregate(*args)
    assert report["integrity_ok"] and report["rows"][2]["observed_split"] == 4
    assert report["rows"][2]["reason"] == guard.PRE_SLOT_HOLD
    assert report["rows"][2]["attempted"] == 0
    assert report["lanes"][2]["exclusive_ns"] == 10**9
    assert report["exclusive_ns"] == 4 * 10**9
    (args[0] / "records/002.json").touch()
    assert not replay.aggregate(*args)["integrity_ok"]


def test_witness_geometry_order_and_modules():
    case = fixture_row(0)
    assert geometry.resolve(case, traces(4), [76, 76]) == (4, None)
    assert geometry.resolve(case, traces(4, 184), [76, 76]) == (
        None,
        "wrong T grid",
    )
    for old, new in (
        ("kernel.co", "other.co"),
        ("kernel.co", "helper.hsaco"),
        ("94208", "94209"),
        (" 256 ", " 128 "),
    ):
        altered = traces(4)
        altered["S"][0] = altered["S"][0].replace(old, new)
        assert geometry.resolve(case, altered, [76, 76])[1] is not None
    altered = traces(4)
    altered["S"].reverse()
    assert geometry.resolve(case, altered, [76, 76])[1] is not None
    assert geometry.resolve(case, traces(4), [124, 76]) == (
        None,
        "untimed witness failed",
    )


def test_all_locks_and_no_kfd_required():
    free = event("0\n1\n2\n3\n4\n5\n6\n7\n")
    empty = event("====== GPUs Indexed by PID ======\nNo KFD PIDs currently running\n")
    guard.check_admission(dict(gpus=free, kfd=empty), 0, 1)
    for available, kfd in (
        (event("1\n2\n"), empty),
        (free, event("unknown")),
        (free, event(empty["stdout"] + "PID 5")),
        (free, event(empty["stdout"], "Unable to query")),
        (free, event(empty["stdout"] + "PID 42 is using 1 DRM device(s): 2")),
        (free, event(code=1)),
    ):
        with pytest.raises(SchemaError):
            guard.check_admission(dict(gpus=available, kfd=kfd), 0, 1)


def test_hold_before_idle_retry_metadata_or_device(tmp_path, monkeypatch):
    args = simulate(tmp_path, monkeypatch, holds={0: 1, 1: 2, 2: 2, 3: 3})
    report = replay.aggregate(*args)
    assert report["integrity_ok"] and report["prebench_refusals"] == 4
    assert report["unattempted"] == 4 and report["verified"] == 4
    assert report["exclusive_ns"] == 5 * 10**9
    for lane, step in enumerate(("idle", "idle", "metadata", "device")):
        witness = protocol.read(args[0] / f"lane-{lane}/guard.json")
        assert witness["halt"]["step"] == step
        assert report["rows"][lane]["reason"] == (
            "pool on hold" if lane % 2 else "low disk"
        )
        assert report["lanes"][lane]["exclusive_ns"] > 0
        assert not (args[0] / f"slots/{lane:03}").exists()
