# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""``space moves``, ``space slice`` and ``space why``: the oracle's answers on the command line."""

import json

import pytest

from ..cli import main
from ..schema import SchemaError, decode, encode
from ..space import reader
from .space_cases import BYPASS, BYPASS_SLOT, FIXTURE, kintsugi, requires_generator, shipped


def cli(capsys, *args):
    code = main([str(arg) for arg in args])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


@pytest.fixture(scope="module")
def star(tmp_path_factory):
    """The default star of the fixture's first kernel, from a fresh CPU-only process."""
    requires_generator()
    output = tmp_path_factory.mktemp("moves") / "moves.json"
    result = kintsugi("space", "moves", "--logic", FIXTURE, "--slot", 0, "--output", output)
    assert result.returncode == 0, result.stderr.decode()
    return result.stdout.decode(), decode(output.read_bytes())


def test_moves_command_prints_the_star(star):
    summary, record = star
    reader.load_query(encode(record))
    assert record["kind"] == "moves" and record["scope"] == "isolated"
    assert record["profile"] == "logic-load" and record["base"]["isolated"] is True
    assert len(record["requests"]) == sum(record["counts"].values())
    fixed = sum(1 for move in record["moves"] if move["mode"] == "fixed")
    released = record["released"]
    assert released == len(record["moves"]) - fixed > 0
    lines = summary.splitlines()
    assert lines[0].startswith(f"slot 0: {len(record['requests'])} requests (")
    assert f"{fixed} moves with every other input held, {released} more" in lines[0]
    assert sum(1 for line in lines if line.startswith("  released: ")) == released
    assert (
        "  released: mi/MIWaveTile = [2, 8] with solution/StoreVectorWidth 4 -> 2, "
        "solution/VectorWidthA 4 -> 2\n"
    ) in summary


def test_every_refused_request_is_a_record_and_never_a_move(star):
    _, record = star
    for item in record["requests"]:
        if item["state"] != "accepted":
            move = item["move"]
            assert move is None or move["mode"] == "released"
        if item["state"] == "refused":
            assert item["reasons"] and item["result"] is None


def test_moves_of_one_field_with_every_registered_value(capsys):
    requires_generator()
    code, out, _ = cli(
        capsys,
        "space",
        "moves",
        "--logic",
        FIXTURE,
        "--slot",
        0,
        "--field",
        "1LDSBuffer",
        "--complete",
        "--json",
    )
    assert code == 0
    record = reader.load_query(out.encode())
    assert record["field"] == "solution/1LDSBuffer" and record["policy"] == "complete"
    states = {
        json.dumps(item["request"]["solution/1LDSBuffer"]): item["state"]
        for item in record["requests"]
    }
    assert states == {"-1": "normalized", "0": "refused"}
    coverage = record["coverage"]["solution/1LDSBuffer"]
    assert coverage["domain"] == 3 and coverage["accepted"] == 1 and coverage["unprobed"] == 0


def test_slice_command(capsys):
    requires_generator()
    code, out, _ = cli(
        capsys,
        "space",
        "slice",
        "--logic",
        FIXTURE,
        "--slot",
        0,
        "--fields",
        "DepthU,1LDSBuffer",
        "--values",
        "DepthU=32,64",
        "--json",
    )
    assert code == 0
    record = reader.load_query(out.encode())
    cells = {tuple(cell["values"]): cell["state"] for cell in record["cells"]}
    assert cells[(64, 0)] == "refused" and cells[(32, 0)] == "accepted"
    assert cells[(64, 1)] == "accepted" and cells[(64, -1)] == "normalized"
    assert record["closed"] is False  # DepthU covers 2 of its values
    code, out, _ = cli(
        capsys,
        "space",
        "slice",
        "--logic",
        FIXTURE,
        "--slot",
        0,
        "--fields",
        "1LDSBuffer",
        "--set",
        "DepthU=32",
    )
    assert code == 0
    assert out == "slot 0: solution/1LDSBuffer (3): 3 cells, 2 accepted, 1 normalized; closed\n"
    code, out, _ = cli(
        capsys,
        "space",
        "slice",
        "--logic",
        FIXTURE,
        "--slot",
        0,
        "--fields",
        "MIWaveTile",
        "--values",
        "MIWaveTile=[[2, 8], [4, 8]]",
    )
    assert code == 0 and "2 cells, 1 accepted, 1 refused; open" in out


@pytest.mark.parametrize(
    "arguments, message",
    [
        (("--fields", "MIWaveTile"), "open domain"),
        (("--fields", "ThreadTile"), "cells"),
        (("--fields", "A,B,C,D"), "one to 3 axes"),
        (("--fields", "DepthU", "--values", "StaggerU=0"), "not --fields axes"),
        (("--fields", "problem/DataType"), "not a stored solution parameter"),
    ],
)
def test_slice_command_refuses_unbounded_requests(capsys, arguments, message):
    requires_generator()
    code, _, err = cli(capsys, "space", "slice", "--logic", FIXTURE, "--slot", 0, *arguments)
    assert code == 2 and message in err


def test_why_command(capsys):
    requires_generator()
    code, out, _ = cli(
        capsys, "space", "why", "--logic", FIXTURE, "--slot", 0, "--set", "PrefetchGlobalRead=3"
    )
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == "slot 0: solution/PrefetchGlobalRead = 3 is refused (isolated)"
    assert lines[1] == "  Kernel Uses 148992 > 65536 bytes of LDS"
    assert (
        lines[2].startswith("  rule: SolutionStructs/Solution.py:")
        and "depthUIteration" in lines[2]
    )
    assert lines[3] == "  0 stored witnesses of the file bind these values"
    code, out, _ = cli(
        capsys, "space", "why", "--logic", FIXTURE, "--slot", 0, "--set", "MIWaveTile=[2, 8]"
    )
    assert code == 0 and "is refused" in out
    assert "accepted with companions released: solution/StoreVectorWidth 4 -> 2" in out
    code, out, _ = cli(
        capsys,
        "space",
        "why",
        "--logic",
        FIXTURE,
        "--slot",
        0,
        "--set",
        "NoReject=true",
        "--set",
        "PrefetchGlobalRead=3",
        "--json",
    )
    record = reader.load_query(out.encode())
    assert code == 0 and record["state"] == "indeterminate" and "NoReject" in record["cause"]
    code, out, _ = cli(
        capsys, "space", "why", "--logic", FIXTURE, "--slot", 0, "--set", "BufferLoad=1", "--json"
    )
    record = reader.load_query(out.encode())
    assert record["state"] == "refused" and record["type_mismatches"]


def test_why_command_needs_a_request_of_stored_inputs(capsys):
    requires_generator()
    code, _, err = cli(capsys, "space", "why", "--logic", FIXTURE, "--slot", 0)
    assert code == 2 and "--set" in err
    code, _, err = cli(capsys, "space", "why", "--logic", FIXTURE, "--slot", 0, "--set", "Nope=1")
    assert code == 2 and "not a stored solution parameter" in err
    code, _, err = cli(capsys, "space", "why", "--logic", FIXTURE, "--slot", 0, "--set", "DepthU")
    assert code == 2 and "NAME=VALUE" in err


def test_an_unchecked_kernel_has_no_moves(capsys):
    requires_generator()
    path = shipped(BYPASS)
    code, _, err = cli(capsys, "space", "moves", "--logic", path, "--slot", BYPASS_SLOT)
    assert code == 2 and "declaration with no moves" in err


def test_a_query_record_is_checked_without_the_generator(star):
    _, record = star
    broken = json.loads(json.dumps(record))
    refused = next(
        item for item in broken["requests"] if item["state"] == "refused" and not item["move"]
    )
    refused["move"] = broken["moves"][0]
    with pytest.raises(SchemaError):
        reader.load_query(encode(broken))
    broken = dict(record, kind="outcome")
    with pytest.raises(SchemaError, match="unknown query kind"):
        reader.load_query(encode(broken))


def test_contradictory_query_records_are_schema_errors(star):
    """The reader refuses what the generator never writes: a malformed move, graph
    vocabulary, a request whose types changed, and a slice cell asked twice."""
    _, record = star
    move = next(item for item in record["requests"] if item["move"])
    broken = json.loads(json.dumps(record))
    for item in broken["requests"]:
        if item["move"] and item["move"]["id"] == move["move"]["id"]:
            del item["move"]["mode"]
    with pytest.raises(SchemaError):
        reader.load_query(encode(broken))
    with pytest.raises(SchemaError, match="not part of the space"):
        reader.load_query(encode(dict(record, edges=[])))
    broken = json.loads(json.dumps(record))
    flag = next(
        item
        for item in broken["requests"]
        if item["move"] and json.dumps(list(item["request"].values())[0]) == "true"
    )
    ((field, _),) = flag["request"].items()
    flag["request"] = {field: 1}
    with pytest.raises(SchemaError):
        reader.load_query(encode(broken))


def test_a_slice_with_a_repeated_cell_is_a_schema_error(capsys):
    requires_generator()
    code, out, _ = cli(
        capsys,
        "space",
        "slice",
        "--logic",
        FIXTURE,
        "--slot",
        0,
        "--fields",
        "1LDSBuffer",
        "--json",
    )
    assert code == 0
    record = reader.load_query(out.encode())
    record["cells"][1] = dict(record["cells"][0])
    with pytest.raises(SchemaError):
        reader.load_query(encode(record))


@pytest.mark.parametrize(
    "arguments",
    [
        ("--fields", "1LDSBuffer,1LDSBuffer"),
        ("--fields", "1LDSBuffer,solution/1LDSBuffer"),
        ("--fields", "1LDSBuffer", "--values", "1LDSBuffer=0,1", "--values", "1LDSBuffer=1"),
    ],
)
def test_slice_command_refuses_a_repeated_axis(capsys, arguments):
    requires_generator()
    code, _, err = cli(capsys, "space", "slice", "--logic", FIXTURE, "--slot", 0, *arguments)
    assert code == 2 and "twice" in err


def test_why_labels_a_diagnostic_request(capsys):
    requires_generator()
    code, out, _ = cli(
        capsys,
        "space",
        "why",
        "--logic",
        FIXTURE,
        "--slot",
        0,
        "--set",
        "DebugDisableInstrMask=1",
        "--json",
    )
    assert code == 0 and reader.load_query(out.encode())["probe"] == "diagnostic"


def test_parity_command_exits_by_what_it_measured(capsys, tmp_path):
    requires_generator()
    code, _, err = cli(
        capsys, "space", "parity", "--logic", tmp_path / "missing.yaml", "--kernels", -1
    )
    assert code == 2
    output = tmp_path / "parity.json"
    code, out, _ = cli(
        capsys, "space", "parity", "--logic", tmp_path / "missing.yaml", "--output", output
    )
    report = decode(output.read_bytes())
    assert code == 3 and not report["gate"]["complete"] and "gate incomplete" in out
    code, out, _ = cli(
        capsys,
        "space",
        "parity",
        "--logic",
        FIXTURE,
        "--per-stratum",
        2,
        "--per-type",
        6,
        "--kernels",
        1,
        "--output",
        output,
    )
    report = decode(output.read_bytes())
    assert report["schema"] == "kintsugi.space-parity/1" and report["disagreements"] == []
    assert code == (0 if report["gate"]["complete"] else 3)
    assert out.splitlines()[0].startswith("Equality: ")
