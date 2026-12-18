#!/usr/bin/env python3
"""Usage: python3 -B e3_f9.py ROOT [--verify PREFLIGHT_SHA] (F9 sidecar, never executes HIP code)."""

import argparse
import os
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import e1c
import e3_protocol as protocol
from optgraph.bench import file_sha256
from optgraph.contracts import encode, require, sha256

AMENDMENT = "fbf0f739f4f3943cd67cd6b0097abdd83e794ed41d2890d923325e073ff3f7b1"
FIRST = "644ed96d75eb07f491a715938720081aa4ee02fe638501b9580a78876e832022"
OLD_QUERY = "b8d729439ec5a83d725f3dabb15679efc77586b9d80babdf54026f541bc91cbe"
OLD_CAPTURE = "a81290e7da9f0d7e19234f57668628c99e5e5c9ba99076a18049b9df9c2a2b0e"
SECOND = "e009a331dc50693b225466541ecdc72993bce279766e0026ba11184e2d74c02a"
ARGV = "f2dcc5f737371a30a7877582e85cb8c2d04b8a867215a13d4f57c63ad7856e6d"
TOOLS = ("bash", "python3", "env", "flock", "sleep", "mkdir")
LOADER = "/lib64/ld-linux-x86-64.so.2"
LDD = "/usr/bin/ldd"
TRACE = dict(LD_TRACE_LOADED_OBJECTS="1", LD_WARN="yes", LD_BIND_NOW="yes")


def pins(root):
    bundle = root / "bundle"
    bench, frozen = protocol.load(bundle, SECOND)
    prior = dict(frozen, query_sha256=OLD_QUERY, capture_sha256=OLD_CAPTURE)
    require(sha256(encode(prior)) == FIRST, "non-helper protocol change")
    require(file_sha256(root / "F9.md") == AMENDMENT, "wrong F9 amendment")
    require(file_sha256(root / "dry.jsonl") == ARGV, "different timed commands")
    require(
        file_sha256(root / "library-manifest.json")
        == frozen["library_manifest_sha256"],
        "different startup bindings",
    )
    return bench, frozen


def mappings(result):
    """glibc's ldd -r can exit zero with resolution errors. Accept mapping lines only."""
    require(result["code"] == 0 and not result["stderr"], "loader error")
    paths = {}
    for line in result["stdout"].splitlines():
        match = re.fullmatch(
            r"\s*(?:([\w.+-]+) => )?(/\S+|linux-vdso\.so\.1) \(0x[0-9a-f]+\)", line
        )
        require(match, "unresolved or unexpected loader diagnostic")
        alias, value = match.groups()
        if value == "linux-vdso.so.1":
            continue
        path = Path(value)
        name = alias or path.name
        require(name not in paths, "duplicate loader binding")
        paths[name] = path
    require("libc.so.6" in paths and Path(LOADER).name in paths, "missing loader maps")
    return paths


def check_maps(label, hashes, frozen):
    expected = frozen["library_manifest"]["mapped"]
    if label.startswith("witness-"):
        require(
            hashes == dict(expected, **{"capture.so": frozen["capture_sha256"]}),
            "wrong preloaded mappings",
        )
    elif label.startswith("bench-"):
        require(hashes == expected, "wrong bench mappings")
    elif label == "e3-device":
        require(
            {"libamdhip64.so.7", "libstdc++.so.6"} <= hashes.keys()
            and all(
                hashes[key] == expected[key] for key in hashes.keys() & expected.keys()
            ),
            "wrong device helper runtime",
        )


def check_call(folder, label, target, environment, frozen, digest, preload=None):
    """Use ldd -r's glibc trace mode directly for preload, never preload the ldd shell."""
    command = [LDD, "-r", str(target)]
    env = dict(
        environment, HIP_VISIBLE_DEVICES="-1", ROCR_VISIBLE_DEVICES="-1", LC_ALL="C"
    )
    if preload is not None:
        command = [LOADER, str(target)]
        env.update(TRACE, LD_PRELOAD=str(preload))
    response = subprocess.run(command, env=env, capture_output=True, timeout=60)
    result = dict(
        command=command,
        environment={
            key: value
            for key, value in env.items()
            if key.startswith(("LD_", "HIP", "ROCR"))
        },
        code=response.returncode,
        stdout=response.stdout.decode(),
        stderr=response.stderr.decode(),
    )
    protocol.write(folder / (label + ".json"), result)
    paths = mappings(result)
    hashes = {alias: digest(path) for alias, path in paths.items()}
    check_maps(label, hashes, frozen)
    return dict(
        result_sha256=sha256(encode(result)),
        target_sha256=digest(target),
        mapped=hashes,
    )


def releases(bench):
    return {
        row["identity"]["release"]: row["identity"] for row in bench["cases"].values()
    }


def collect(root, bench, frozen, *, installation=None):
    require(
        os.environ.get("HIP_VISIBLE_DEVICES") == "-1"
        and not any(key.startswith("LD_") for key in os.environ),
        "expected a clean masked parent",
    )
    bundle = root / "bundle"
    require(not (bundle / "run").exists(), "attempt already started")
    require(
        protocol.prepare(installation or bundle) == (bench, frozen), "startup drift"
    )
    folder = root / "loader"
    folder.mkdir()
    digest = lru_cache(maxsize=None)(file_sha256)
    checks = {}
    for name in TOOLS:
        target = Path("/usr/bin") / name
        require(Path(shutil.which(name)).samefile(target), "different tool on PATH")
        checks[name] = check_call(folder, name, target, os.environ, frozen, digest)
    scripts = {
        "ldd": Path(LDD),
        "ptpool": bundle / "ptpool.sh",
        "rocm-smi": e1c.ROCM / "bin/rocm-smi",
    }
    require(
        Path(shutil.which("rocm-smi")).samefile(scripts["rocm-smi"]), "different SMI"
    )
    for script in scripts.values():
        require(
            script.read_bytes().splitlines()[0]
            in (b"#!/bin/bash", b"#!/usr/bin/env bash", b"#!/usr/bin/env python3"),
            "unexpected interpreter",
        )
    checks["e3-device"] = check_call(
        folder, "e3-device", bundle / "e3-device", os.environ, frozen, digest
    )
    executable = protocol.DATA / e1c.BINARIES["hipblaslt-bench"]
    for ordinal, (_, identity) in enumerate(sorted(releases(bench).items())):
        env = e1c.environment(protocol.DATA, identity)
        for kind, preload in (("bench", None), ("witness", bundle / "capture.so")):
            label = f"{kind}-{ordinal:02}"
            checks[label] = check_call(
                folder, label, executable, env, frozen, digest, preload
            )
    return dict(
        schema="e3.f9-preflight/1",
        claim=frozen["claim"],
        amendment_sha256=AMENDMENT,
        first_protocol_sha256=FIRST,
        protocol_sha256=SECOND,
        preflight_source_sha256=file_sha256(__file__),
        library_manifest_sha256=frozen["library_manifest_sha256"],
        dry_run_sha256=ARGV,
        stages_sha256=file_sha256(root / "stage.sha256"),
        scripts={label: digest(path) for label, path in scripts.items()},
        checks=checks,
    )


def verify(root, bench, frozen, digest):
    proof = e1c.pinned(root / "preflight.json", digest)
    require(
        proof["schema"] == "e3.f9-preflight/1"
        and proof["claim"] == frozen["claim"]
        and proof["amendment_sha256"] == AMENDMENT
        and proof["protocol_sha256"] == SECOND
        and proof["first_protocol_sha256"] == FIRST
        and proof["preflight_source_sha256"] == file_sha256(__file__)
        and proof["library_manifest_sha256"] == frozen["library_manifest_sha256"]
        and proof["stages_sha256"] == file_sha256(root / "stage.sha256")
        and proof["scripts"]["ptpool"] == protocol.POOL
        and proof["dry_run_sha256"] == ARGV,
        "incorrect F9 binding",
    )
    names = sorted(releases(bench))
    expected = {*TOOLS, "e3-device"}
    expected.update(
        f"{kind}-{index:02}"
        for kind in ("bench", "witness")
        for index in range(len(names))
    )
    require(proof["checks"].keys() == expected, "missing relocation check")
    for label, check in proof["checks"].items():
        result = e1c.pinned(root / "loader" / (label + ".json"), check["result_sha256"])
        require(
            mappings(result).keys() == check["mapped"].keys(),
            "different mapped libraries",
        )
        check_maps(label, check["mapped"], frozen)
        env = result["environment"]
        command = result["command"]
        require(
            env["HIP_VISIBLE_DEVICES"] == env["ROCR_VISIBLE_DEVICES"] == "-1",
            "unmasked check",
        )
        if label.startswith("witness-"):
            require(
                command[:-1] == [LOADER]
                and all(env[key] == value for key, value in TRACE.items())
                and env["LD_PRELOAD"].endswith("/bundle/capture.so"),
                "missing preload trace",
            )
        else:
            require(
                command[:-1] == [LDD, "-r"] and "LD_PRELOAD" not in env,
                "wrong ldd check",
            )
        if label.startswith(("bench-", "witness-")):
            release = names[int(label.split("-")[-1])]
            client = e1c.BINARIES["hipblaslt-bench"]
            data = Path(command[-1].removesuffix("/" + client))
            expected_env = e1c.environment(data, releases(bench)[release])
            require(
                check["target_sha256"] == bench["binaries"]["hipblaslt-bench"]
                and command[-1] == str(data / client)
                and env["LD_LIBRARY_PATH"] == expected_env["LD_LIBRARY_PATH"]
                and env["HIPBLASLT_TENSILE_LIBPATH"]
                == expected_env["HIPBLASLT_TENSILE_LIBPATH"],
                "different release or client",
            )
        elif label == "e3-device":
            require(
                check["target_sha256"] == frozen["query_sha256"], "different HIP query"
            )
    return len(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--verify")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    bench, frozen = pins(root)
    digest = args.verify
    if not digest:
        proof = collect(root, bench, frozen)
        protocol.write(root / "preflight.json", proof)
        digest = sha256(encode(proof))
    count = verify(root, bench, frozen, digest)
    print(frozen["claim"])
    print(count, "relocation checks; F9 preflight", digest)


if __name__ == "__main__":
    os.umask(0o077)
    main()
