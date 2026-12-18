#!/usr/bin/env python3
"""Usage: PYTHONPATH=projects/hipblaslt/utilities python3 -B e1c.py {build,preflight,verify} --help"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import optgraph
from optgraph.bench import (
    SCALES,
    TIMING,
    TYPES,
    BenchVerifier,
    bench_argv,
    file_sha256,
    valid_uid,
)
from optgraph.checkpoint import Paused, save_record
from optgraph.contracts import SchemaError, decode, encode, is_hex, require, sha256
from optgraph.verify import REPEATS, result, validate_provenance

FREEZE = "5a4023d3e994ab6e321b895ed6e994237e86f41995c1503fdd382c711b3b1e56"
IDENTITIES = "fb3ef4867b80932033d436fd88c93a09682928088e18be0abe5373594ef8cba9"
IDENTITY_FIELDS = ("case", "uid", "wire", "release", "main", "image", "helpers")
LANES = 8
COUNT = 272
ROOTS = {
    "x1": "codex-cover11/abi1",
    "x3f": "codex-xcov11/abi3f",
    "x4e": "codex-tcov11/abi4m",
}
BINARIES = {
    "hipblaslt-bench": "codex-splitx/build-gfx942/clients/hipblaslt-bench",
    "libhipblaslt.so": "codex-detaxis/host/build-gfx942/library/libhipblaslt.so",
    "libtensilelite-host.so": "codex-detaxis/host/build-gfx942/tensilelite/libtensilelite-host.so",
}
ROCM = Path("/opt/rocm")
PCI = Path("/sys/bus/pci/devices")
POOL = Path.home() / "pt-locks/pool"


def pinned(path, digest):
    raw = path.read_bytes()
    require(sha256(raw) == digest, "pinned document changed")
    return decode(raw)


def sources():
    package = Path(optgraph.__file__).parent
    files = [
        package / (stem + ".py")
        for stem in ("__init__", "bench", "checkpoint", "contracts", "verify")
    ]
    return {file.name: file_sha256(file) for file in [Path(__file__), *files]}


def commands(row):
    """Reconstruct with the product builder, then compare all ten invocations to E1b."""
    base, changed = (row["flags"][arm] for arm in "ST")

    def option(flag):
        return base[base.index(flag) + 1]

    key = {field: option("--" + field) for field in ("transA", "transB", *TYPES)}
    key.update(uniform_summation_order=1, bias_vector=1)
    key.update({field: int("--" + field in base) for field in SCALES})
    shape = {dim: int(option("-" + dim)) for dim in ("m", "n", "k")}
    edit = dict(
        problem=dict(shape, batch=1),
        solution_index=int(option("--solution_index")),
        legal=True,
        runtime_expressible=True,
        reject_reasons=[],
        param="GlobalSplitU",
        to=int(changed[-1]),
    )
    pair = bench_argv(edit, key)
    require(
        pair == [["hipblaslt-bench", *flags, *TIMING] for flags in (base, changed)],
        "argv drift",
    )
    return pair * REPEATS


def build(freeze, identities, verifier_sha):
    require(is_hex(verifier_sha, 40), "expected the full verifier commit")
    require(
        sha256(encode(identities)) == IDENTITIES, "unrecognized UID or image binding"
    )
    require(
        freeze["flags"] == TIMING and freeze["order"] == ["ST"] * REPEATS,
        "different schedule",
    )
    cases = {}
    for index, (row, identity) in enumerate(
        zip(freeze["rows"], identities, strict=True)
    ):
        name = row["case"]
        require(
            row["admitted"] and name == identity["case"] and valid_uid(identity["uid"]),
            "case mismatch",
        )
        symbols = {}
        for arm in "ST":
            witness = row["witness"][arm]
            require(
                (witness["index"], witness["case"], witness["arm"])
                == (index, name, arm),
                "witness mismatch",
            )
            stages = witness["stages"]
            require(
                stages[0]["image"] == identity["image"]
                and all(
                    stage["image"] in identity["helpers"].values()
                    for stage in stages[1:]
                ),
                "image mismatch",
            )
            symbols[arm] = [stage["symbol"] for stage in stages]
        identifier = sha256(encode([FREEZE, name]))
        cases[identifier] = dict(
            index=index,
            lane=index % LANES,
            case=name,
            solution_uid=identity["uid"],
            identity=identity,
            stage_digests=symbols,
            witness_sha256=sha256(encode(row["witness"])),
            argv=commands(row),
        )
    require(len(cases) == COUNT, "wrong roster size")
    before = freeze["before"]
    return dict(
        schema="optgraph.bench/1",
        profile="e1c-fixed-witness/1",
        verifier_git=verifier_sha,
        sources=sources(),
        freeze_sha256=FREEZE,
        label_source_sha256=freeze["sample"],
        client_git=freeze["client"],
        binaries=freeze["binaries"],
        order=list(cases),
        cases=cases,
        provenance=dict(
            git_sha=freeze["host"],
            gpu_sku=before["sku"],
            pci_device=freeze["pci"][0]["ids"][1],
            pci_revision=freeze["pci"][0]["ids"][2],
            power_cap_w=before["power_cap_w"][0],
            rocm_version=freeze["rocm"],
            vbios=None,
        ),
        library_manifest_sha256=None,
    )


def load_roster(path, freeze):
    raw = path.read_bytes()
    roster = decode(raw)
    identities = [
        roster["cases"][identifier]["identity"] for identifier in roster["order"]
    ]
    require(
        raw == encode(build(freeze, identities, roster["verifier_git"])),
        "roster or verifier changed",
    )
    return roster


def folder(data, identity):
    return data / ROOTS[identity["wire"]] / "inputs" / identity["release"]


def environment(data, identity):
    require(
        not os.environ.get("LD_PRELOAD") and not os.environ.get("LD_AUDIT"),
        "unexpected interposer",
    )
    libraries = [
        (data / BINARIES[name]).parent
        for name in ("libhipblaslt.so", "libtensilelite-host.so")
    ]
    return dict(
        {
            name: os.environ[name]
            for name in ("PATH", "HOME", "TMPDIR", "PT_GPU", "HIP_VISIBLE_DEVICES")
            if name in os.environ
        },
        HIPBLASLT_TENSILE_LIBPATH=str(folder(data, identity)),
        LD_LIBRARY_PATH=os.pathsep.join(map(str, [*libraries, ROCM / "lib"])),
        OMP_NUM_THREADS="1",
    )


def launch_environment(data, env):
    """Retain the pinned settings with portable roots, never local path prefixes."""
    return {
        "LD_PRELOAD": None,
        "LD_AUDIT": None,
        **{
            key: env.get(key)
            for key in ("OMP_NUM_THREADS", "PT_GPU", "HIP_VISIBLE_DEVICES")
        },
        **{
            key: env[key].replace(str(data), "$DATA").replace(str(ROCM), "$ROCM")
            for key in ("HIPBLASLT_TENSILE_LIBPATH", "LD_LIBRARY_PATH")
        },
    }


def linked(data, identity, digest):
    """Inventory every file-backed ELF mapping reported by the startup loader."""
    env = dict(
        environment(data, identity),
        HIP_VISIBLE_DEVICES="-1",
        ROCR_VISIBLE_DEVICES="-1",
        LC_ALL="C",
    )
    text = subprocess.run(
        ["ldd", str(data / BINARIES["hipblaslt-bench"])],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    ).stdout
    mapped = {}
    for line in text.splitlines():
        if line.strip().startswith("linux-vdso."):
            continue
        alias, arrow, target = line.strip().partition(" => ")
        path = Path((target if arrow else alias).rsplit(" (", 1)[0])
        name = alias if arrow else path.name
        require(
            path.is_absolute()
            and name not in mapped
            and re.fullmatch(r"[A-Za-z0-9.+_-]+", name),
            "unresolved dependency",
        )
        mapped[name] = path
    for name in ("libhipblaslt.so", "libtensilelite-host.so"):
        matches = [
            path
            for alias, path in mapped.items()
            if alias == name or alias.startswith(name + ".")
        ]
        require(
            len(matches) == 1 and matches[0].samefile(data / BINARIES[name]),
            "loaded library mismatch",
        )
    return {name: digest(path) for name, path in mapped.items()}


def inventory(data, roster):
    digest = lru_cache(maxsize=None)(file_sha256)
    binaries = {name: digest(data / path) for name, path in BINARIES.items()}
    require(binaries == roster["binaries"], "binary mismatch")
    objects = {}
    for case in roster["cases"].values():
        identity = case["identity"]
        root = folder(data, identity)
        key = identity["wire"] + "/" + identity["release"]
        if key not in objects:
            objects[key] = {
                file.name: digest(file)
                for file in sorted(root.iterdir())
                if file.is_file()
                and (
                    file.suffix in (".co", ".hsaco", ".dat", ".yaml")
                    or ".so" in file.name
                )
            }
        for name, expected in {
            identity["main"]: identity["image"],
            **identity["helpers"],
        }.items():
            require(objects[key].get(name) == expected, "code object mismatch")
    first = roster["cases"][roster["order"][0]]["identity"]
    return dict(binaries=binaries, mapped=linked(data, first, digest), objects=objects)


def preflight(data, roster, freeze, meta):
    require(
        (ROCM / ".info/version").read_text().strip() == freeze["rocm"], "ROCm mismatch"
    )
    require(
        meta["power_cap_w"] == freeze["before"]["power_cap_w"] == [750] * LANES,
        "power mismatch",
    )
    require(
        meta["sku"] == freeze["before"]["sku"]
        and meta.get("skus", [meta["sku"]] * LANES) == [meta["sku"]] * LANES,
        "SKU mismatch",
    )
    devices = []
    for lane, device in enumerate(freeze["pci"]):
        root = PCI / device["bus"]
        ids = [
            (root / field).read_text().strip()
            for field in ("vendor", "device", "revision")
        ]
        require(device["gpu"] == lane and ids == device["ids"], "PCI mismatch")
        provenance = dict(
            roster["provenance"],
            pci_device=ids[1],
            pci_revision=ids[2],
            vbios=(root / "vbios_version").read_text().strip(),
        )
        validate_provenance(provenance)
        devices.append(provenance)
    require(len(devices) == LANES, "wrong number of devices")
    manifest = inventory(data, roster)
    return dict(
        schema="optgraph.preflight/1",
        bench_input_sha256=sha256(encode(roster)),
        devices=devices,
        library_manifest=manifest,
        library_manifest_sha256=sha256(encode(manifest)),
    )


def check_logs(record, directory, *, interrupted=False):
    slots = record["slots"]
    require(len(slots) == len(record["argv"]), "missing slot evidence")
    for ordinal, slot in enumerate(slots):
        arm = "ST"[ordinal % 2]
        require(slot["slot"] == ordinal and slot["arm"] == arm, "different slot order")
        path = directory / f"{ordinal}-{arm}.log"
        actual = file_sha256(path) if path.exists() else None
        if interrupted and slot["sha256"] is None:
            slot["sha256"] = actual
        require(actual == slot["sha256"], "slot log changed")
        if record["decision"] != "error":
            require(
                actual
                and slot["code"] == 0
                and slot["us"] == record["pairs_us"][ordinal // 2][arm],
                "unverified slot",
            )


def record_row(verifier, roster, identifier, path, data, hold):
    """The outer journal is authoritative even before the first slot is reserved."""
    case = roster["cases"][identifier]
    env = environment(data, case["identity"])
    record = dict(
        result({"id": identifier}, "bench", verifier.device, 0),
        case=case["case"],
        index=case["index"],
        lane=case["lane"],
        solution_uid=case["solution_uid"],
        stage_digests=case["stage_digests"],
        verifier_git=roster["verifier_git"],
        label_source_sha256=roster["label_source_sha256"],
        binary_sha256=verifier.binary_sha256,
        manifest_sha256=verifier.manifest_sha256,
        library_manifest_sha256=verifier.library_sha256,
        context_sha256=verifier.context_sha256,
        environment=launch_environment(data, env),
    )
    receipt = verifier.checkpoint_dir / (identifier + ".json")
    logs = verifier.checkpoint_dir / f"{case['index']:03}"
    if path.exists():
        previous = decode(path.read_bytes())
        require(
            all(
                previous[field] == record[field]
                for field in (
                    "schema",
                    "edit_id",
                    "index",
                    "case",
                    "lane",
                    "solution_uid",
                    "stage_digests",
                    "environment",
                    "manifest_sha256",
                    "context_sha256",
                    "library_manifest_sha256",
                    "binary_sha256",
                )
            ),
            "row inputs changed",
        )
        if previous["pending"] is False:
            require(
                previous["receipt_sha256"]
                == (file_sha256(receipt) if receipt.exists() else None),
                "slot receipt changed",
            )
            require(
                previous["argv"] == case["argv"][: len(previous["slots"])],
                "wrong slot command",
            )
            if previous["decision"] != "error":
                state = decode(receipt.read_bytes())
                require(
                    len(previous["slots"]) == 2 * REPEATS
                    and previous["slots"] == state["slots"]
                    and state["failure"] is None
                    and state["pending"] is None
                    and state["samples"] == [slot["us"] for slot in previous["slots"]],
                    "inconsistent receipt",
                )
            check_logs(previous, logs)
            return previous
        require(previous == dict(record, pending=True), "invalid pending journal")
        state = (
            decode(receipt.read_bytes())
            if receipt.exists()
            else dict(samples=[], attempted=0)
        )
        checked = dict(
            record,
            detail="interrupted row: no retry",
            completed_us=state["samples"],
            argv=case["argv"][: state["attempted"]],
            slots=state.get("slots", []),
        )
        check_logs(checked, logs, interrupted=True)
    else:
        require(not receipt.exists() and not logs.exists(), "orphan slot evidence")
        if hold.exists():
            raise Paused("benchmark on hold")
        require(shutil.disk_usage(data).free >= 4 * (1 << 30), "low space")
        require(
            os.access(verifier.executable, os.X_OK)
            and file_sha256(verifier.executable) == verifier.binary_sha256,
            "bench absent or changed",
        )
        save_record(path, dict(record, pending=True))
        checked = verifier.run_pair(
            record,
            case["argv"][:2],
            lane=case["lane"],
            stage_digests=case["stage_digests"],
            environment=env,
            log_dir=logs,
        )
        check_logs(checked, logs)
    checked.update(
        pending=False, receipt_sha256=file_sha256(receipt) if receipt.exists() else None
    )
    save_record(path, checked)
    return checked


def run_lane(roster, flight, data, lane, hold, directory):
    require(
        0 <= lane < LANES
        and os.getenv("PT_GPU") == os.getenv("HIP_VISIBLE_DEVICES") == str(lane),
        "wrong pool lane",
    )
    require(os.path.samefile(9, POOL / f"gpu{lane}.lock"), "missing pool lock")
    require(hold.resolve() == (POOL / "HOLD").resolve(), "wrong HOLD path")
    slots, records = directory / "slots", directory / "records"
    records.mkdir(parents=True, exist_ok=True)
    manifest = dict(
        roster,
        provenance=flight["devices"][lane],
        library_manifest_sha256=flight["library_manifest_sha256"],
    )
    verifier = BenchVerifier(
        manifest,
        0,
        str(data / BINARIES["hipblaslt-bench"]),
        context_sha256=sha256(encode(flight)),
        checkpoint_dir=slots,
    )
    require(
        verifier.binary_sha256 == roster["binaries"]["hipblaslt-bench"], "bench changed"
    )
    failed = False
    for identifier in roster["order"][lane::LANES]:
        case = roster["cases"][identifier]
        path = records / f"{case['index']:03}.json"
        checked = record_row(verifier, roster, identifier, path, data, hold)
        failed |= checked["decision"] == "error"
        print(
            case["index"],
            case["case"],
            "refused" if checked["decision"] == "error" else "complete",
            flush=True,
        )
    return 4 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "preflight", "verify"))
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--sample", type=Path)
    parser.add_argument("--verifier-sha")
    parser.add_argument("--bench-input", type=Path)
    parser.add_argument("--data-root", type=Path, default=Path.home() / "pt-data")
    parser.add_argument("--meta", type=Path)
    parser.add_argument("--preflight", type=Path)
    parser.add_argument("--preflight-sha256")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--lane", choices=[f"{lane}/8" for lane in range(LANES)])
    parser.add_argument("--hold-file", type=Path)
    parser.add_argument("--checkpoint-dir", type=Path)
    args = parser.parse_args(argv)
    freeze = pinned(args.freeze, FREEZE)
    if args.action == "build":
        require(
            args.sample and args.output and not args.dry_run,
            "build needs --sample, --verifier-sha, --output",
        )
        sample = pinned(args.sample, freeze["sample"])
        identities = [
            {field: row[field] for field in IDENTITY_FIELDS} for row in sample["sample"]
        ]
        payload = build(freeze, identities, args.verifier_sha)
    else:
        require(args.bench_input, "missing --bench-input")
        roster = load_roster(args.bench_input, freeze)
        if args.dry_run:
            require(
                args.action == "verify" and not args.lane,
                "dry-run prints the full roster",
            )
            for identifier in roster["order"]:
                for command in roster["cases"][identifier]["argv"]:
                    print(json.dumps(command, separators=(",", ":")))
            return 0
        require(args.meta, "missing --meta from ptpool.sh meta")
        data = args.data_root.resolve(strict=True)
        payload = preflight(data, roster, freeze, decode(args.meta.read_bytes()))
        if args.action == "verify":
            require(
                args.lane
                and args.hold_file
                and args.checkpoint_dir
                and args.preflight
                and args.preflight_sha256,
                "need --lane, --hold-file, --checkpoint-dir, --preflight and --preflight-sha256",
            )
            require(
                pinned(args.preflight, args.preflight_sha256) == payload,
                "preflight drift",
            )
            return run_lane(
                roster,
                payload,
                data,
                int(args.lane[0]),
                args.hold_file,
                args.checkpoint_dir,
            )
    require(args.output, "missing --output")
    with args.output.open("xb") as stream:
        stream.write(encode(payload))
    print(sha256(encode(payload)))
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    try:
        sys.exit(main())
    except Paused:
        sys.exit(75)
    except SchemaError as error:
        print(str(error), file=sys.stderr)
        sys.exit(5)
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
    ) as error:
        print("input or preflight failure:", type(error).__name__, file=sys.stderr)
        sys.exit(2)
