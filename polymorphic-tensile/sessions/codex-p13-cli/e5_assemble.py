#!/usr/bin/env python3
"""Usage: python3 -B runtime/e5_assemble.py (masked pool CPU; PYTHONPATH includes product and deps)."""

import argparse
import os
import shutil
from pathlib import Path

import e1c
import e5_protocol as spec
from optgraph.__main__ import plan_edits
from optgraph.bench import file_sha256
from optgraph.contracts import encode, require, sha256


def main():
    root = spec.ROOT
    data = root / "data"
    require(
        Path.cwd() == root
        and not os.getenv("PT_GPU")
        and not (root / "run").exists()
        and all(
            os.getenv(name + "_VISIBLE_DEVICES") == "-1"
            for name in ("HIP", "ROCR", "CUDA")
        ),
        "masked preparation only",
    )
    for row, digest in zip(
        e1c.pinned(data / "inputs.json", spec.INPUTS), spec.PLANS, strict=True
    ):
        index, identity = row["index"], row["identity"]
        table = identity["main"][:-3] + ".dat.zlib"
        source = e1c.folder(Path.home() / "pt-data", identity) / table
        if not (data / table).exists():
            shutil.copyfile(source, data / table)
        require(
            file_sha256(source) == file_sha256(data / table),
            "different installed table",
        )
        logic = root / "product" / spec.LOGIC / f"{index}.yaml"
        args = argparse.Namespace(
            logic=logic, edits=None, edit_id_scheme="logic-row-v1"
        )
        plan = plan_edits(args, {})
        require(sha256(encode(plan)) == digest, "plan drift")
        path = data / f"{index}.plan.json"
        if not path.exists():
            spec.write(path, plan)
        require(file_sha256(path) == digest, "changed plan")
    rows, _ = spec.panel(root)
    for row in rows:
        installed = spec.binding(
            row, e1c.folder(Path.home() / "pt-data", row["identity"])
        )
        print(
            row["index"],
            row["source"]["logic_sha256"][:12],
            row["edit"]["id"][:12],
            installed["symbol_indices"],
        )


if __name__ == "__main__":
    os.umask(0o077)
    main()
