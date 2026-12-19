#!/usr/bin/env python3
"""Usage: python3 -B e3_reference.py BUNDLE NEW_DIRECTORY VERIFIER_GIT (CPU, not pool preflight)."""

import argparse
import os
import shutil
import subprocess
from pathlib import Path

import e1c
import e3_protocol as protocol
from optgraph.bench import file_sha256
from optgraph.contracts import encode, is_hex, require, sha256

SESSION = "polymorphic-tensile/sessions/codex-p13-cli"
PRODUCT = "projects/hipblaslt/utilities/optgraph"


def check_sources(revision):
    require(is_hex(revision, 40), "need full verifier SHA")
    for name, expected in protocol.sources().items():
        folder = SESSION if name.startswith(("e1c.", "e3_")) else PRODUCT
        raw = subprocess.check_output(["git", "show", f"{revision}:{folder}/{name}"])
        require(sha256(raw) == expected, "different verifier source: " + name)


def reference_inventory(bundle):
    """Use D37's archived loader evidence, but hash every actual staged E3 file."""
    archived = e1c.pinned(bundle / "e1c-preflight.json", protocol.PREFLIGHT)
    installed = e1c.pinned(bundle / "installed.json", protocol.INSTALLED)
    inputs = bundle / "installed/inputs"
    require(
        {folder.name for folder in inputs.iterdir()} == installed["releases"].keys(),
        "different release set",
    )
    objects = {}
    for release, expected in installed["releases"].items():
        folder = inputs / release
        require(folder.is_dir() and not folder.is_symlink(), "invalid release root")
        files = {}
        for path in folder.iterdir():
            require(path.is_file() and not path.is_symlink(), "invalid release file")
            files[path.name] = file_sha256(path)
        require(files == expected, "different staged library")
        objects["e3/" + release] = files
    return dict(archived["library_manifest"], objects=objects)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("verifier_git")
    args = parser.parse_args()
    require(
        all(
            os.getenv(name + "_VISIBLE_DEVICES") == "-1"
            for name in ("HIP", "ROCR", "CUDA")
        ),
        "mask all devices",
    )
    check_sources(args.verifier_git)
    inventory = reference_inventory(args.bundle)
    args.output.mkdir()
    for name in (
        "installed.json",
        "plans.json",
        "sample.json",
        "e3-prereg-final.md",
        "e1b-freeze.json",
        "e1c-preflight.json",
        "ptpool.sh",
        "e1_trace.cpp",
        "e3-device",
        "capture.so",
    ):
        shutil.copyfile(args.bundle / name, args.output / name)
    shutil.copytree(args.bundle / "forecasts", args.output / "forecasts")
    protocol.create_inputs(args.output, args.verifier_git)
    bench, frozen = protocol.bind(args.output, inventory)
    protocol.write(args.output / "bench.json", bench)
    protocol.write(args.output / "protocol.json", frozen)
    digest = sha256(encode(frozen))
    require(protocol.load(args.output, digest) == (bench, frozen), "reference drift")
    print(frozen["claim"])
    print("D37 startup reference only; pool preflight still required")
    print("bench", frozen["bench_input_sha256"])
    print("libraries", frozen["library_manifest_sha256"])
    print("protocol", digest)


if __name__ == "__main__":
    os.umask(0o077)
    main()
