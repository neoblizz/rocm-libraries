"""Usage: PYTHONPATH=projects/hipblaslt/utilities python3 -B -m pytest path/to/test_e3.py"""

from copy import deepcopy
from types import SimpleNamespace

import pytest

import e3_guard as guard
from optgraph.contracts import SchemaError, decode, encode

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
