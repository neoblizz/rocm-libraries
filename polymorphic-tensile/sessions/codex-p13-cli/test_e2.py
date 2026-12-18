"""Usage: PYTHONPATH=projects/hipblaslt/utilities python3 -B -m pytest path/to/test_e2.py"""

from pathlib import Path

import pytest

import e2_protocol as protocol
from e2_replay import verdict
from optgraph.bench import uid_number
from optgraph.contracts import SchemaError, sha256


def example():
    return dict(
        identity=dict(
            solution_index=1140,
            solution_uid="0uExample",
            solution_name="solution",
            kernel_name="kernel",
        ),
        stages={
            arm: [dict(symbol=sha256(b"kernel"), launch=f"{width} 1 1 256 1 1 0 0")]
            for arm, width in (("S", 73728), ("T", 36864))
        },
        key=dict(
            m=512,
            n=144,
            k=2048,
            transB="N",
            a_type="bf8_fnuz_r",
            b_type="f8_fnuz_r",
            d_type="bf16_r",
            gcnArchName="gfx942",
            CUs=304,
        ),
        installed=dict(wire="x1", release="example"),
        lane=1,
        pci=dict(bus="0000:0c:00.0"),
    )


def output(arm, timed=False):
    row = example()
    return (
        "device\tgfx942\t304\t0000:0C:00.0\nversions\t700\t700\n"
        f"identity\t1140\t{uid_number('0uExample')}\t0\tsolution\tkernel\n"
        + f"launch\timage\tkernel\t{row['stages'][arm][0]['launch']}\n"
        * (52 if timed else 1)
        + "validated\t73728\nloaded\tlibhipblaslt.so\nloaded\tlibtensilelite-host.so\n"
        + ("us\t20\n" if timed else "")
    )


@pytest.mark.parametrize("mode", [*protocol.CONTROLS, *protocol.TIMES])
def test_same_symbol_not_a_launch_witness(mode):
    arm = protocol.CONTROLS.get(mode, "T")
    text = output(arm, mode in protocol.TIMES)
    assert protocol.parse_launch(text, example(), mode)["arm"] == arm
    other = output("S" if arm == "T" else "T", mode in protocol.TIMES)
    with pytest.raises(SchemaError, match="geometry"):
        protocol.parse_launch(other, example(), mode)


@pytest.mark.parametrize(
    "before, after",
    [
        ("1140", "99"),
        ("0000:0C", "0000:0D"),
        ("304", "300"),
        ("kernel", "other"),
        ("solution", "different"),
        ("validated", "unchecked"),
        ("us\t20", "us\tnan"),
        ("versions", "versions\t7"),
    ],
)
def test_refuse_bad_observations(before, after):
    with pytest.raises((ValueError, KeyError)):
        protocol.parse_launch(
            output("T", True).replace(before, after, 1), example(), "time0"
        )


def test_schedule():
    calls = protocol.schedule(example(), Path("/fixture"))
    assert len(calls) == 13
    assert all(
        calls[name]["argv"] == calls["original"]["argv"] for name in protocol.CONTROLS
    )
    patched = calls["patched"]["environment"]
    assert [
        name
        for name in patched
        if patched[name] != calls["original"]["environment"][name]
    ] == ["LD_LIBRARY_PATH"]
    assert all(not name.startswith("HIPBLASLT_TUNING_") for name in patched)
    off = calls["off"]["environment"]
    assert "HIPBLASLT_TUNING_OVERLAY" not in off
    assert dict(off, HIPBLASLT_TUNING_OVERLAY="1") == calls["apply"]["environment"]
    for name in ["cell", "foreign"]:
        assert calls[name]["environment"]["HIPBLASLT_TUNING_CACHE_PATH"].endswith(
            name + ".csv"
        )
        assert calls[name]["environment"]["HIPBLASLT_TUNING_OVERLAY"] == "1"
    for call in calls.values():
        assert call["environment"]["HIP_VISIBLE_DEVICES"] == "1"
        assert call["environment"]["HIPBLASLT_TENSILE_LIBPATH"].endswith(
            "/inputs/example"
        )
        assert "--splitk" not in call["argv"]


@pytest.mark.parametrize(
    "delivered, expected", [(5, "FAIL"), (6, "PASS"), (7, "PASS"), (8, "PASS")]
)
def test_every_delivery_must_pass(delivered, expected):
    rows = [
        dict(
            index=index,
            delivered=lane < delivered,
            checks=dict.fromkeys(protocol.CONTROLS, "pass"),
        )
        for lane, index in enumerate(protocol.INDICES)
    ]
    assert verdict(rows)["verdict"] == expected
    rows[0]["checks"]["foreign"] = "unexpected launch"
    assert verdict(rows)["verdict"] == "FAIL"
    with pytest.raises(SchemaError):
        verdict(rows[:-1])
