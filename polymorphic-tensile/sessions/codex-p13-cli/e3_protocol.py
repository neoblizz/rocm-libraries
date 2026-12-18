#!/usr/bin/env python3
"""Usage: imported by e3_run.py and e3_replay.py. No device calls."""

import re
from pathlib import Path

import e1c
import e3_guard as guard
from optgraph.bench import bench_argv, check_case, file_sha256
from optgraph.contracts import (
    decode,
    encode,
    fields,
    is_hex,
    require,
    sha256,
    validate_edits,
)
from optgraph.verify import REPEATS

ARCH = "gfx942:sramecc+:xnack-"
LANES = e1c.LANES
COUNT = 400
PREFLIGHT = "45dd0e50317a9bac5617223566f65ae39fa4694e5c3438001888fdaef9c80d0e"
POOL = "f5863682cdcec29fbc05f3648eeb182bb08f78de4de2dfc32dae11c5d96f91f5"
DATA = Path.home() / "pt-data"


def read(path):
    return decode(path.read_bytes())


def write(path, document):
    with path.open("xb") as stream:
        stream.write(encode(document))


def sources():
    scripts = (
        "e3_guard.py",
        "e3_run.py",
        "e3_replay.py",
        "e3_protocol.py",
        "e3_device.cpp",
    )
    directory = Path(__file__).resolve().parent
    return {
        **e1c.sources(),
        **{name: file_sha256(directory / name) for name in scripts},
    }


def filename(value):
    return isinstance(value, str) and re.fullmatch(
        r"[a-zA-Z0-9_][a-zA-Z0-9_+.-]*", value
    )


def checked_case(row, index):
    """Generate the commands from the product edit and the installed identity, never a local slot."""
    edit, source, installed = row["edit"], row["source"], row["identity"]
    validate_edits(
        dict(
            schema="optgraph.edits/1",
            source=source,
            arch="gfx942",
            edits=[edit],
            equivalence=[],
        )
    )
    check_case(row, "gfx942", edit, source)
    require(
        edit["param"] == "GlobalSplitU"
        and edit["direction"] == "removal"
        and edit["from"] > 1
        and edit["to"] == 1
        and edit["derived_changes"].get("AutoGSU") == [-1, edit["from"]]
        and row["key"]["gcnArchName"] == ARCH
        and row["key"]["CUs"] == 304,
        "expected an automatic gfx942 removal",
    )
    require(
        row["case"] == installed["case"]
        and installed["uid"] == row["solution_uid"] == edit["solution_id"]
        and installed["wire"] in e1c.ROOTS
        and filename(installed["release"])
        and filename(installed["main"])
        and is_hex(installed["image"])
        and installed["main"] not in installed["helpers"]
        and all(
            filename(name) and is_hex(value)
            for name, value in installed["helpers"].items()
        ),
        "unbound installed identity",
    )
    fields(row["stage_digests"], "S T")
    for arm in "ST":
        stages = row["stage_digests"][arm]
        require(
            isinstance(stages, list)
            and stages
            and stages[0] == sha256(row["kernel_name"].encode())
            and all(is_hex(symbol) for symbol in stages),
            "missing or inconsistent ordered stages",
        )
    commands = (
        bench_argv(edit, row["key"], solution_index=row["solution_index"]) * REPEATS
    )
    for name, value in (("index", index), ("lane", index % LANES), ("argv", commands)):
        require(row.get(name, value) == value, "inconsistent schedule")
    return dict(row, index=index, lane=index % LANES, argv=commands)


def roster(inputs, original, pins):
    require(
        inputs["schema"] == "e3.inputs/1"
        and is_hex(inputs["verifier_git"], 40)
        and is_hex(inputs["sample_sha256"])
        and is_hex(inputs["predictions_sha256"])
        and len(inputs["rows"]) == COUNT,
        "invalid E3 panel",
    )
    cases = {}
    for index, row in enumerate(inputs["rows"]):
        cases[row["edit"]["id"]] = checked_case(row, index)
    require(
        len(cases) == len({case["case"] for case in cases.values()}) == COUNT,
        "duplicate case or edit",
    )
    return dict(
        schema="optgraph.bench/1",
        profile="e3-fixed-witness/1",
        verifier_git=inputs["verifier_git"],
        sources=pins,
        label_source_sha256=inputs["sample_sha256"],
        predictions_sha256=inputs["predictions_sha256"],
        client_git=original["client"],
        binaries=original["binaries"],
        order=list(cases),
        cases=cases,
        provenance=None,
        library_manifest_sha256=None,
    )


def prepare(directory):
    """Hash the full offline input set, binaries, ELF mappings and referenced libraries."""
    original = e1c.pinned(directory / "e1b-freeze.json", e1c.FREEZE)
    previous = e1c.pinned(directory / "e1c-preflight.json", PREFLIGHT)
    inputs = read(directory / "inputs.json")
    bench = roster(inputs, original, sources())
    require(file_sha256(directory / "ptpool.sh") == POOL, "different pool guard")
    for stem in ("sample", "predictions"):
        require(
            file_sha256(directory / (stem + ".json")) == inputs[stem + "_sha256"],
            "changed panel",
        )
    libraries = e1c.inventory(DATA, bench)
    require(
        libraries["mapped"] == previous["library_manifest"]["mapped"],
        "different startup libraries",
    )
    devices = [
        dict(arch=ARCH, pci=pci, provenance=provenance)
        for pci, provenance in zip(original["pci"], previous["devices"], strict=True)
    ]
    require(len(devices) == LANES, "wrong device count")
    protocol = dict(
        schema="e3.protocol/1",
        inputs_sha256=file_sha256(directory / "inputs.json"),
        bench_input_sha256=sha256(encode(bench)),
        ptpool_sha256=POOL,
        query_sha256=file_sha256(directory / "e3-device"),
        devices=devices,
        stagger_s=guard.STAGGER,
        prebench_backoff_s=list(guard.BACKOFF),
        library_manifest=libraries,
        library_manifest_sha256=sha256(encode(libraries)),
    )
    return bench, protocol


def load(directory, digest):
    protocol = e1c.pinned(directory / "protocol.json", digest)
    bench = e1c.pinned(directory / "bench.json", protocol["bench_input_sha256"])
    require(
        protocol["schema"] == "e3.protocol/1"
        and bench["profile"] == "e3-fixed-witness/1"
        and bench["sources"] == sources()
        and len(bench["order"]) == len(bench["cases"]) == COUNT
        and protocol["stagger_s"] == guard.STAGGER
        and protocol["prebench_backoff_s"] == list(guard.BACKOFF)
        and protocol["ptpool_sha256"] == POOL
        and protocol["library_manifest_sha256"]
        == sha256(encode(protocol["library_manifest"])),
        "protocol drift",
    )
    return bench, protocol


def manifest(bench, protocol, lane):
    return dict(
        bench,
        provenance=protocol["devices"][lane]["provenance"],
        library_manifest_sha256=protocol["library_manifest_sha256"],
    )


def context(digest, guard_sha256):
    return sha256(encode([digest, guard_sha256]))
