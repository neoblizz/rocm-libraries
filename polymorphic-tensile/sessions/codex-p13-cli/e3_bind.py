#!/usr/bin/env python3
"""Usage: python3 -B e3_bind.py BUNDLE [--stage] (masked CPU, with polymorphic-tensile/tools)."""

import argparse
import math
import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import e3_plans as plans
import e3_protocol as protocol
from codex_review_library import LLVM, read, unbundle
from eval10 import library
from eval12 import census
from optgraph.bench import file_sha256, uid_number
from optgraph.contracts import encode, require, sha256
from sk11 import fresh

HELPER = "Kernels.so-000-gfx942.hsaco"
MAPPING = "TensileLiteLibrary_lazy_gfx942_"
OUTPUT = {
    "f32_r": "S",
    "bf16_r": "B",
    "f16_r": "H",
    "f8_fnuz_r": "F8N",
    "bf8_fnuz_r": "B8N",
}


def conversion(key, split, limit):
    """ContractionSolution::generateOutputConversionCall and outputConversionKernelName, sampled profiles only."""
    width = 1
    if key["m"] * key["n"] > 2048:
        width = next(value for value in (4, 2, 1) if key["m"] % value == 0)
    name = "Cijk_S" + OUTPUT[key["d_type"]]
    if key["bias_vector"]:
        name += "_BiasS_HAS"
    if key["scaleA"]:
        name += "_ScaleAB"
    if key["scaleC"]:
        name += "_ScaleCD"
    if key["bias_vector"]:
        name += "_ScaleAlphaVec"
    parts = min(1 << (split - 1).bit_length(), limit)
    return f"{name}_PostGSU{parts}_VW{width}"


def release_folders(registry):
    for name in ("GridBased-HHS", "GridBased2"):
        yield "base", name, library.RELEASES[name]
    for group in ("x1", "x3f", "x4p", "x4t"):
        folders = {}
        for name, folder, _ in census.tables(group, registry[group]):
            require(
                folders.setdefault(name, folder) == folder, "duplicate release root"
            )
        for name, folder in sorted(folders.items()):
            yield group, name, folder


def symbols(folder):
    notes = subprocess.check_output(
        [LLVM / "llvm-readelf", "--notes", folder / HELPER], text=True
    )
    return Counter(
        line.split()[-1]
        for line in notes.splitlines()
        if line.strip().startswith(".name:")
    )


def bind_one(item, entry, group, release, prefix, files, helpers, text):
    key, mapping = item["key"], entry["sizeMapping"]
    main = prefix + ".co"
    kernel = entry["kernelName"]
    number = entry["solutionUid"]
    require(
        uid_number(item["solution_uid"]) == number
        and entry["libraryLogicIndex"] == item["slot"]
        and entry["internalArgsSupport"]["gsu"] is True
        and mapping["globalSplitU"] == -1,
        "different loaded incumbent",
    )
    require(
        sha256(kernel.encode()) == item["symbol_sha256"]
        and sha256(text[kernel]) == item["body_sha256"]
        and sha256(text[kernel].rstrip(b"\0")) == item["code_sha256"],
        "main kernel mismatch",
    )
    accumulation = mapping["globalAccumulation"]
    require(accumulation in (2, 3), "unbound accumulation scheme")
    stages = [item["symbol_sha256"]]
    if accumulation == 2:
        helper = conversion(key, item["split"], mapping["globalSplitUPGR"])
        require(
            helpers[helper] == 1,
            f"missing or repeated helper for row {item['index']}: {helper}",
        )
        stages.append(sha256(helper.encode()))
    name = f"e3-{item['index']:03}"
    identity = dict(
        case=name,
        uid=item["solution_uid"],
        wire="e3",
        release=release,
        main=main,
        image=files[main],
        helpers={HELPER: files[HELPER]},
        origin=group,
        table=files[prefix + ".dat.zlib"],
    )
    return dict(
        case=name,
        identity=identity,
        solution_uid=item["solution_uid"],
        solution_index=entry["index"],
        solution_name=entry["name"],
        kernel_name=kernel,
        global_accumulation=accumulation,
        threads=math.prod(mapping["workGroup"]),
        macro_tile=mapping["macroTile"][:2],
        stage_digests=dict(S=stages, T=[item["symbol_sha256"]]),
    )


def bind(directory, sample, stage):
    _, registry, _ = fresh.prior()
    records, releases = {}, {}
    targets = {uid_number(item["solution_uid"]): item for item in sample["rows"]}
    require(len(targets) == protocol.COUNT, "duplicate target UID")
    for group, name, folder in release_folders(registry):
        inverse = read(folder / (MAPPING + "UidMapping.dat.zlib"))
        selected = targets.keys() & inverse.keys()
        if not selected:
            continue
        mapping = read(folder / (MAPPING + "Mapping.dat.zlib"))
        files = {
            file.name: file_sha256(file)
            for file in sorted(folder.iterdir())
            if file.is_file()
        }
        require(
            all(protocol.filename(filename) for filename in files),
            "bad library filename",
        )
        helpers = symbols(folder)
        tables = registry[group][name]["tables"]
        prefixes = {
            mapping[max(base for base in mapping if base <= inverse[number])]
            for number in selected
        }
        for prefix in sorted(prefixes):
            table = prefix + ".dat.zlib"
            require(
                files[table] == tables[prefix]["table"]
                and files[prefix + ".co"] == tables[prefix]["image"],
                "release differs from catalog",
            )
            entries = read(folder / table)["solutions"]
            with TemporaryDirectory(dir=directory) as work:
                text = unbundle(folder / (prefix + ".co"), 942, Path(work))
            for entry in entries:
                number = entry["solutionUid"]
                if number not in selected:
                    continue
                item = targets[number]
                index = item["index"]
                require(
                    index not in records
                    and entry["index"] == inverse[number]
                    and mapping[max(base for base in mapping if base <= entry["index"])]
                    == prefix,
                    f"ambiguous index for row {index}",
                )
                records[index] = bind_one(
                    item, entry, group, name, prefix, files, helpers, text
                )
        require(name not in releases, "release collision")
        releases[name] = files
        if stage:
            destination = directory / "installed/inputs" / name
            destination.mkdir(parents=True, exist_ok=False)
            for filename, expected in files.items():
                shutil.copyfile(folder / filename, destination / filename)
                require(file_sha256(destination / filename) == expected, "copy drift")
    require(len(records) == protocol.COUNT, f"only {len(records)} identities")
    return dict(
        schema="e3.installed/1",
        sample_sha256=plans.SAMPLE,
        catalog_revision=fresh.PIN,
        releases=releases,
        rows=[records[index] for index in range(protocol.COUNT)],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--stage", action="store_true")
    args = parser.parse_args()
    require(
        all(
            os.getenv(name + "_VISIBLE_DEVICES") == "-1"
            for name in ("HIP", "ROCR", "CUDA")
        ),
        "mask all devices",
    )
    sample, bindings = plans.load(args.directory)
    installed = bind(args.directory, sample, args.stage)
    cases = protocol.cases(sample, bindings, installed)
    for index, case in enumerate(cases):
        protocol.checked_case(case, index)
    if args.stage:
        protocol.write(args.directory / "installed.json", installed)
    print(plans.CLAIM)
    print(
        sha256(encode(installed)),
        len(cases),
        len(installed["releases"]),
        Counter(case["global_accumulation"] for case in cases),
    )


if __name__ == "__main__":
    os.umask(0o077)
    main()
