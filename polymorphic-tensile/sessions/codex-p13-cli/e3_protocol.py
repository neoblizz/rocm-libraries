#!/usr/bin/env python3
"""Usage: imported by e3_run.py and e3_replay.py. No device calls."""

import re
from pathlib import Path

import e1c
import e3_guard as guard
import e3_plans as plans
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
SAMPLE = plans.SAMPLE
ORDER = plans.ORDER
PREFLIGHT = "45dd0e50317a9bac5617223566f65ae39fa4694e5c3438001888fdaef9c80d0e"
POOL = "f5863682cdcec29fbc05f3648eeb182bb08f78de4de2dfc32dae11c5d96f91f5"
TRACE = "a9eb0b44eadb98a65a7825c43daa4e4b1c2a3459cd7a7df2cc1cff62890d3e9d"
INSTALLED = "ce0f124ab843c38506d52deb2e1ce5d0d2763dfa5f35b5024152a169f852ef96"
DATA = Path.home() / "pt-data"
e1c.ROOTS["e3"] = "codex-p13-cli/e3/bundle/installed"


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
        "e3_plans.py",
        "e3_bind.py",
        "e3_geometry.py",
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


def match_sample(bench, sample):
    require(
        bench["label_source_sha256"] == SAMPLE == sha256(encode(sample))
        and sha256(encode(bench["order"])) == ORDER,
        "different frozen sample or plan order",
    )
    for identifier, item in zip(bench["order"], sample["rows"], strict=True):
        case = bench["cases"][identifier]
        edit, source = case["edit"], case["source"]
        require(
            all(
                case[name] == item[name]
                for name in ("index", "lane", "key", "solution_uid")
            )
            and source["logic_sha256"] == item["restricted_sha256"]
            and source["edit_id_scheme"] == "logic-row-v1"
            and edit["solution_index"] == edit["exact_index"] == 0
            and edit["from"] == item["split"]
            and sha256(case["kernel_name"].encode()) == item["symbol_sha256"],
            "different incumbent or restriction",
        )
        changes = edit["derived_changes"]
        before, after = changes["WorkspaceCheck"]
        require(
            changes.keys() == {"AutoGSU", "WorkspaceCheck"}
            and before == [*after[:2], item["split"]]
            and after[2:] == [1],
            "inconsistent workspace closure",
        )


def cases(sample, bindings, installed):
    require(
        installed["schema"] == "e3.installed/1"
        and installed["sample_sha256"] == SAMPLE,
        "wrong binding set",
    )
    return [
        dict(row, key=item["key"], **binding)
        for row, item, binding in zip(
            installed["rows"], sample["rows"], bindings, strict=True
        )
    ]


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


def create_inputs(directory, verifier_git):
    require(is_hex(verifier_git, 40), "need full candidate SHA")
    write(
        directory / "inputs.json",
        dict(
            schema="e3.inputs/1",
            verifier_git=verifier_git,
            sample_sha256=SAMPLE,
            predictions_sha256=plans.FORECAST,
            installed_sha256=file_sha256(directory / "installed.json"),
        ),
    )


def inventory(directory, bench, releases):
    require(
        directory / "installed" == DATA / e1c.ROOTS["e3"], "different installation root"
    )
    libraries = e1c.inventory(DATA, bench)
    for release, files in releases.items():
        require(filename(release), "invalid release")
        folder = directory / "installed/inputs" / release
        observed = {
            path.name: file_sha256(path)
            for path in folder.iterdir()
            if path.is_file() and not path.is_symlink()
        }
        require(
            len(observed) == len(list(folder.iterdir())) and observed == files,
            "library or lazy table drift",
        )
        libraries["objects"]["e3/" + release] = observed
    return libraries


def bind(directory, libraries=None):
    """Rebuild the protocol; only offline replay supplies an already pinned inventory."""
    original = e1c.pinned(directory / "e1b-freeze.json", e1c.FREEZE)
    previous = e1c.pinned(directory / "e1c-preflight.json", PREFLIGHT)
    inputs = read(directory / "inputs.json")
    require(inputs["installed_sha256"] == INSTALLED, "wrong installed bindings")
    installed = e1c.pinned(directory / "installed.json", inputs["installed_sha256"])
    sample, bindings = plans.load(directory)
    inputs["rows"] = cases(sample, bindings, installed)
    bench = roster(inputs, original, sources())
    require(file_sha256(directory / "ptpool.sh") == POOL, "different pool guard")
    require(
        file_sha256(directory / "e1_trace.cpp") == TRACE,
        "different untimed tracing source",
    )
    match_sample(bench, sample)
    require(inputs["predictions_sha256"] == plans.FORECAST, "wrong prediction freeze")
    if libraries is None:
        libraries = inventory(directory, bench, installed["releases"])
    require(
        libraries["binaries"] == bench["binaries"]
        and libraries["objects"]
        == {"e3/" + name: files for name, files in installed["releases"].items()}
        and libraries["mapped"] == previous["library_manifest"]["mapped"],
        "different startup libraries",
    )
    for case in bench["cases"].values():
        identity = case["identity"]
        images = libraries["objects"][identity["wire"] + "/" + identity["release"]]
        require(
            images[identity["main"]] == identity["image"]
            and images[identity["main"][:-3] + ".dat.zlib"] == identity["table"]
            and identity["helpers"].items() <= images.items(),
            "unbound code object",
        )
    devices = [
        dict(arch=ARCH, pci=pci, provenance=provenance)
        for pci, provenance in zip(original["pci"], previous["devices"], strict=True)
    ]
    require(len(devices) == LANES, "wrong device count")
    protocol = dict(
        schema="e3.protocol/1",
        claim=plans.CLAIM,
        plans_sha256=plans.PLANS,
        prediction_manifest_sha256=plans.FORECAST,
        prediction_epoch=guard.PREDICTION_EPOCH,
        pool_clock_lag_s=guard.CLOCK_LAG_S,
        preregistration_sha256=plans.PREREG,
        installed_sha256=inputs["installed_sha256"],
        trace_source_sha256=TRACE,
        capture_sha256=file_sha256(directory / "capture.so"),
        inputs_sha256=file_sha256(directory / "inputs.json"),
        bench_input_sha256=sha256(encode(bench)),
        ptpool_sha256=POOL,
        query_sha256=file_sha256(directory / "e3-device"),
        devices=devices,
        stagger_s=guard.STAGGER,
        prebench_backoff_s=list(guard.BACKOFF),
        lane_limit_ns=guard.LIMIT_NS,
        library_manifest=libraries,
        library_manifest_sha256=sha256(encode(libraries)),
    )
    return bench, protocol


def prepare(directory):
    return bind(directory)


def load(directory, digest):
    protocol = e1c.pinned(directory / "protocol.json", digest)
    bench = e1c.pinned(directory / "bench.json", protocol["bench_input_sha256"])
    require(
        bind(directory, protocol["library_manifest"]) == (bench, protocol),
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
