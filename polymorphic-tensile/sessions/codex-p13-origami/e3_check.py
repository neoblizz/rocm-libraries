#!/usr/bin/env python3
"""Usage: python3 -B e3_check.py SAMPLE.json IGNORED_INPUT_DIR [--workers 3] (masked CPU)."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import subprocess

from optgraph.__main__ import plan_edits
from optgraph.bench import FNUZ, bench_argv, check_key
from optgraph.contracts import encode, require

from e3_population import masked
from e3_sample import digest, load, materialize


def check(directory, row):
    source = directory / f"{row['index']:03d}.yaml"
    args = argparse.Namespace(logic=source, edits=None, edit_id_scheme=None)
    hashes = {}
    plan = plan_edits(args, hashes)
    require(hashes["logic"] == row["restricted_sha256"], "unbound one-key input")
    (edit,) = [item for item in plan["edits"] if item["param"] == "GlobalSplitU"]
    require(
        edit["solution_id"] == row["solution_uid"]
        and edit["solution_index"] == edit["exact_index"] == 0
        and edit["legal"]
        and edit["runtime_expressible"]
        and edit["direction"] == "removal"
        and edit["from"] == row["split"] > 1
        and edit["to"] == 1,
        "not the same incumbent removal",
    )
    changes = edit["derived_changes"]
    require(changes["AutoGSU"] == [-1, row["split"]], "unresolved split")
    before, after = changes["WorkspaceCheck"]
    require(
        before == [*after[:2], row["split"]] and after[2:] == [1], "workspace drift"
    )
    key = row["key"]
    require((key["d_type"] in FNUZ) == row["fnuz_output"], "FNUZ flag")
    check_key(key, plan["arch"], edit)
    baseline, treatment = bench_argv(edit, key)
    position = treatment.index("--splitk")
    require(
        treatment[position + 1] == "1"
        and treatment[:position] + treatment[position + 2 :] == baseline,
        "different bench arms",
    )
    return edit["id"], tuple(sorted(changes))


def main():
    masked()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    data = load(args.sample)
    subprocess.run(
        [
            "git",
            "diff",
            "--exit-code",
            "--quiet",
            data["product"],
            "--",
            "projects/hipblaslt",
            "shared/origami",
        ],
        check=True,
    )
    rows = data["rows"]
    materialize(rows, args.directory)
    with ProcessPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(check, args.directory, row) for row in rows]
        results = [job.result() for job in jobs]
    ids = [identity for identity, _ in results]
    require(len(set(ids)) == len(rows), "duplicate edit ID")
    print(
        "Plan-only checks:",
        len(rows),
        digest(encode(ids)),
        Counter(keys for _, keys in results),
    )


if __name__ == "__main__":
    main()
