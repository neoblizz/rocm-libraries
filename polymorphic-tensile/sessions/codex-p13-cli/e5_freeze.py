#!/usr/bin/env python3
"""Usage: python3 -B runtime/e5_freeze.py prepare | verify DIGEST (pool nogpu, in private E5)."""

import argparse
import os
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import e1c
import e4_check as check
from e4_freeze import digests
import e3_f9 as loader
import e5_protocol as spec
from optgraph.__main__ import load_report
from optgraph.bench import file_sha256
from optgraph.contracts import encode, require, sha256

ROOT = spec.ROOT
PROOF = ROOT / "proof"
MASK = dict(
    HIP_VISIBLE_DEVICES="-1", ROCR_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1"
)


def space():
    require(shutil.disk_usage(ROOT).free >= 50 << 30, "low disk")


def source_pins(rows):
    checkout = ROOT / "product"
    git = ["/usr/bin/git", "--no-optional-locks", "-C", str(checkout)]
    require(
        subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        == spec.PRODUCT
        and not subprocess.check_output([*git, "status", "--porcelain"]),
        "unclean product snapshot",
    )
    source = checkout / "projects/hipblaslt"
    package = {
        path.relative_to(checkout).as_posix(): file_sha256(path)
        for directory in (
            source / "utilities/optgraph",
            source / "tensilelite/tensilelite",
        )
        for path in sorted(directory.rglob("*.py"))
    }
    for row in rows:
        name = row["source"]["logic_file"]
        require(
            file_sha256(checkout / name) == row["source"]["logic_sha256"],
            "different one-key YAML",
        )
        package[name] = row["source"]["logic_sha256"]
    src = ROOT / "src"
    patched = {}
    for line in (ROOT / "04ea93860a3.sha256").read_text().splitlines():
        digest, filename = line.split()
        require(file_sha256(src / filename) == digest, "patched source drift")
        patched[filename] = digest
    header = ROOT / "build/library/include/hipblaslt/hipblaslt-version.h"
    require(
        len(patched) == 6 and spec.PRODUCT in header.read_text(),
        "incomplete library stamp",
    )
    build_files = [
        "configure.json",
        "CMakeCache.txt",
        "original-CMakeCache.txt",
        "library.diff",
        "e08c461685e.sha256",
        "04ea93860a3.sha256",
        "apply.log",
        str(header.relative_to(ROOT)),
    ]
    return dict(
        python=package,
        patched=patched,
        build={name: file_sha256(ROOT / name) for name in build_files},
    )


def inventory(rows, parent):
    home = Path.home()
    require(
        ROOT.resolve() == ROOT
        and (ROOT / spec.BENCH).resolve(strict=True) == ROOT / spec.BENCH,
        "observer expects the resolved bench path",
    )
    require(
        Path(sys.executable).samefile(spec.PYTHON)
        and Path(spec.__file__).samefile(ROOT / "runtime/e5_protocol.py"),
        "wrong controller or interpreter",
    )
    require(
        Path(sys.modules["optgraph"].__file__).samefile(
            ROOT / "product/projects/hipblaslt/utilities/optgraph/__init__.py"
        ),
        "wrong stock verifier package",
    )
    scorer = ROOT / "deps/origami-score"
    require(
        Path(scorer.read_text().splitlines()[0].removeprefix("#!")).samefile(
            spec.PYTHON
        ),
        "scorer interpreter mismatch",
    )
    files = {}
    for stock, label in ((True, "original"), (False, "patched")):
        files[label] = {
            path.name: file_sha256(path) for path in spec.libraries(home, stock)
        }
    require(
        all(
            parent["library_manifest"]["binaries"][name] == value
            for name, value in files["original"].items()
        ),
        "different original library",
    )
    files["bench"] = file_sha256(ROOT / spec.BENCH)
    objects, bindings = {}, {}
    for row in rows:
        identity = row["identity"]
        folder = e1c.folder(home / "pt-data", identity)
        name = identity["wire"] + "/" + identity["release"]
        if name not in objects:
            observed = {
                path.name: file_sha256(path)
                for path in folder.iterdir()
                if path.is_file() and not path.is_symlink()
            }
            require(
                len(observed) == len(list(folder.iterdir()))
                and {
                    path: digest
                    for path, digest in observed.items()
                    if not path.endswith(".dat.zlib")
                }
                == parent["library_manifest"]["objects"][name],
                "changed E1c release",
            )
            objects[name] = observed
        bindings[str(row["index"])] = spec.binding(row, folder)
    require(
        (ROOT / "data/reference.txt").read_bytes() == b"E4M3 40 48 E5M2 40 44\n",
        "wrong independent CPU FNUZ check",
    )
    return dict(host=files, objects=objects, bindings=bindings)


def contexts(home, rows):
    root = home / spec.BASE
    env = dict(PATH="/usr/bin:/bin:/opt/rocm/bin", LC_ALL="C.UTF-8", **MASK)
    for name in (*loader.TOOLS, "git"):
        yield name, Path("/usr/bin") / name, env
    yield "device", root / "bin/e3-device", env
    yield "encoding", root / "bin/e5-encoding", env
    for name, pattern in (
        ("rocisa", "rocisa/_rocisa*.so"),
        ("origami", "_origami_edit_delta*.so"),
    ):
        (module,) = (root / "deps").glob(pattern)
        yield name, Path(spec.PYTHON), dict(env, LD_PRELOAD=str(module))
    for row in rows:
        commands = spec.schedule(home, row, 0)
        for name, target in (
            ("bench", spec.BENCH),
            ("S", spec.BENCH),
            ("original", "bin/e5-apply"),
            ("patched", "bin/e5-apply"),
            ("time0", "bin/e5-apply"),
        ):
            actual = commands["run" if name == "bench" else name]["environment"]
            context = dict(
                env,
                **{
                    key: value
                    for key, value in actual.items()
                    if key.startswith(("LD_", "HIPBLASLT_"))
                },
            )
            yield f"{row['index']}-{name}", root / target, context


def load_checks(rows, installed, collect):
    folder = PROOF / "loader"
    if collect:
        folder.mkdir()
    digest = lru_cache(maxsize=None)(file_sha256)
    records = {}
    for label, target, env in contexts(Path.home(), rows):
        if "LD_PRELOAD" in env:
            command = [loader.LOADER, str(target)]
            env.update(loader.TRACE)
        else:
            command = [loader.LDD, "-r", str(target)]
        path = folder / (label + ".json")
        if collect:
            process = subprocess.run(
                command, env=env, capture_output=True, text=True, timeout=60
            )
            spec.write(
                path,
                dict(
                    command=command,
                    environment=env,
                    stdout=process.stdout,
                    stderr=process.stderr,
                    code=process.returncode,
                ),
            )
        result = spec.read(path)
        require(
            result["command"] == command and result["environment"] == env,
            "loader context drift",
        )
        mapped = {
            name: digest(filename) for name, filename in loader.mappings(result).items()
        }
        if "LD_PRELOAD" in env:
            preload = Path(env["LD_PRELOAD"])
            require(mapped[preload.name] == digest(preload), "wrong preload")
        if label in ("origami", "rocisa", "encoding"):
            require(
                not any(name.startswith(("libamdhip", "libhsa-")) for name in mapped),
                "GPU-linked CPU adapter",
            )
        if label[0].isdigit():
            lib = installed["host"][
                "original" if label.endswith("-original") else "patched"
            ]
            require(
                all(mapped[name + ".1"] == lib[name] for name in spec.HOST),
                "wrong startup libraries",
            )
            require(
                ("capture.so" in mapped) == label.endswith(("-original", "-patched"))
                and ("e5-witness.so" in mapped) == label.endswith("-S"),
                "capture context drift",
            )
        records[label] = dict(
            target=digest(target), mapped=mapped, proof=file_sha256(path)
        )
    return records


def masked(row, collect):
    directory = PROOF / str(row["index"])
    logs = directory / "logs"
    call = spec.schedule(Path.home(), row, 0, directory)
    if collect:
        logs.mkdir(parents=True)
        spec.write(directory / "command.json", call)
        result = subprocess.run(
            call["argv"],
            env=call["environment"],
            cwd=directory,
            capture_output=True,
            timeout=90,
        )
        (directory / "dry.json").write_bytes(result.stdout)
        (directory / "dry.err").write_bytes(result.stderr)
        require(result.returncode == 0, "masked preview failed")
    require(
        spec.read(directory / "command.json") == call
        and not (directory / "cache.csv").exists(),
        "different preview",
    )
    dry = load_report(directory / "dry.json")
    rank = spec.read(logs / "rank.json")
    require(
        dry["exit_code"] == 0
        and dry["previews"]
        and not dry["verification"]
        and not dry["emitted"]
        and dry["ranking"][:1] == [row["edit"]["id"]]
        and dry["source"] == row["source"]
        and dry["inputs"]["plan"]
        == file_sha256(logs / "plan.json")
        == row["plan_sha256"]
        and dry["inputs"]["scores"] == file_sha256(logs / "scores.json")
        and dry["inputs"]
        == dict(
            rank["inputs"],
            mock=file_sha256(
                ROOT / "product/projects/hipblaslt/utilities/optgraph/mock.json"
            ),
        )
        and all(
            dry[key] == value
            for key, value in rank.items()
            if key not in ("previews", "inputs")
        )
        and not rank["previews"]
        and len(list(logs.iterdir())) == 3,
        "masked rank proof failed",
    )
    return dict(
        rank=file_sha256(logs / "rank.json"),
        scores=dry["inputs"]["scores"],
        plan=row["plan_sha256"],
        first=dry["ranking"][0],
        dry=file_sha256(directory / "dry.json"),
    )


def inventory_digest(preflight):
    return sha256(
        encode(dict(installation=preflight["installation"], loader=preflight["loader"]))
    )


def handoff(row, parent, preflight, collect):
    """Exercise the exact --logic parent and observe its first child under all masks, never the bench."""
    index = str(row["index"])
    directory = PROOF / index / "stub"
    stub = "/usr/bin/false"
    old = str(ROOT / "run" / index) + "/"
    command = spec.schedule(Path.home(), row, 0)["run"]
    args = [value.replace(old, str(directory) + "/") for value in command["argv"]]
    args[args.index("--bench") + 1] = stub
    env = dict(command["environment"], **MASK)
    del env["PT_GPU"]
    env.update(E4_LOGDIR=str(directory / "logs"), E4_BENCH=stub)
    call = dict(argv=args, environment=env)
    require(
        env["HIP_VISIBLE_DEVICES"] == "-1"
        and not env.get("LD_PRELOAD")
        and args[args.index("--bench") + 1] == "/usr/bin/false",
        "not a masked stub",
    )
    manifest = spec.manifest(row, spec.device(parent, 0), inventory_digest(preflight))
    if collect:
        (directory / "logs").mkdir(parents=True)
        spec.write(directory / "command.json", call)
        spec.write(directory / "bench.json", manifest)
        result = subprocess.run(
            args, env=env, cwd=directory, capture_output=True, timeout=90
        )
        (directory / "run.out").write_bytes(result.stdout)
        (directory / "run.err").write_bytes(result.stderr)
        spec.write(directory / "exit.json", {"code": result.returncode})
    require(
        spec.read(directory / "command.json") == call
        and spec.read(directory / "bench.json") == manifest
        and spec.read(directory / "exit.json") == {"code": 4},
        "unexpected stub invocation",
    )
    trial = dict(preflight, installation=dict(host=dict(bench=file_sha256(stub))))
    record, winners = check.verification(directory, row, call, 4, manifest, trial)
    require(
        record["decision"] == "error"
        and record["detail"] == "bench call failed"
        and len(record["argv"]) == 1
        and not winners,
        "stub did not fail closed",
    )
    return file_sha256(directory / "logs/0.json")


def definition(home, rows, parent, preflight):
    devices = [spec.device(parent, lane) for lane in range(8)]
    inventory_sha = inventory_digest(preflight)
    commands = {}
    for row in rows:
        commands[str(row["index"])] = [
            dict(
                manifest_sha256=sha256(
                    encode(spec.manifest(row, device, inventory_sha))
                ),
                schedule_sha256=sha256(encode(spec.schedule(home, row, lane))),
            )
            for lane, device in enumerate(devices)
        ]
    return dict(
        schema="e5.protocol/1",
        prior_claim=spec.CLAIM,
        product=spec.PRODUCT,
        tools=spec.TOOLS,
        preregistration_sha256=spec.PREREG,
        preflight_sha256=sha256(encode(preflight)),
        indices=list(spec.INDICES),
        cutoff_ns=spec.LIMIT_NS,
        devices=devices,
        commands=commands,
        inventory_sha256=inventory_sha,
        controls=spec.CONTROLS,
        descriptive=list(spec.TIMES),
    )


def validate(root, digest, *, live=False):
    rows, parent = spec.panel(root)
    protocol = e1c.pinned(root / "protocol.json", digest)
    preflight = e1c.pinned(root / "preflight.json", protocol["preflight_sha256"])
    home = Path(preflight["home"])
    require(protocol == definition(home, rows, parent, preflight), "protocol drift")
    require(
        all(
            digests(root / folder) == files
            for folder, files in preflight["evidence"].items()
        ),
        "proof, tool or runtime changed",
    )
    if live:
        require(root == ROOT and Path.home() == home, "wrong pool root")
        space()
        installed = inventory(rows, parent)
        require(
            installed == preflight["installation"]
            and source_pins(rows) == preflight["sources"]
            and load_checks(rows, installed, False) == preflight["loader"]
            and {str(row["index"]): masked(row, False) for row in rows}
            == preflight["ranks"]
            and {
                str(row["index"]): handoff(row, parent, preflight, False)
                for row in rows
            }
            == preflight["handoffs"],
            "launch inventory drift",
        )
    return rows, protocol, preflight


def prepare():
    space()
    require(not (ROOT / "run").exists(), "already attempted")
    rows, parent = spec.panel(ROOT)
    installed = inventory(rows, parent)
    PROOF.mkdir()
    loaders = load_checks(rows, installed, True)
    ranks = {str(row["index"]): masked(row, True) for row in rows}
    preflight = dict(
        schema="e5.preflight/1",
        home=str(Path.home()),
        sources=source_pins(rows),
        installation=installed,
        loader=loaders,
        ranks=ranks,
    )
    preflight["handoffs"] = {
        str(row["index"]): handoff(row, parent, preflight, True) for row in rows
    }
    preflight["evidence"] = {
        name: digests(ROOT / name)
        for name in ("runtime", "bin", "deps", "data", "proof")
    }
    spec.write(ROOT / "preflight.json", preflight)
    spec.write(ROOT / "protocol.json", definition(Path.home(), rows, parent, preflight))
    return file_sha256(ROOT / "protocol.json")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify"))
    parser.add_argument("digest", nargs="?")
    args = parser.parse_args()
    require(
        all(os.getenv(key) == value for key, value in MASK.items())
        and not os.getenv("PT_GPU")
        and Path.cwd() == ROOT,
        "requires masked E5 root",
    )
    digest = prepare() if args.action == "prepare" else args.digest
    _, protocol, preflight = validate(ROOT, digest, live=True)
    print(
        "protocol",
        digest,
        "preflight",
        protocol["preflight_sha256"],
        "loader",
        len(preflight["loader"]),
    )
