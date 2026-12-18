#!/usr/bin/env python3
"""Usage: python replay_autogsu.py [--scorer PATH] from the repo root, devices masked.

Replay E1b launch geometry as CPU fixtures only. With the scorer, also run the
integrated CLI on the eight E2 keys with and without the old specialization.
Requires the freeze commit locally, rg, TensileLite, rocisa and optgraph.
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from tensilelite.OptGraph import dumps, enumerate_edits

FREEZE = "ba0e25cf448:polymorphic-tensile/graph/codex-sweep12p"
LOGIC = "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942"
E2 = (256, 137, 218, 155, 124, 181, 214, 95)


def fixtures():
    """Join by case and UID, never by installed index or measured time."""
    sample = subprocess.check_output(["git", "show", f"{FREEZE}/e1-sample.json"])
    freeze = json.loads(
        subprocess.check_output(["git", "show", f"{FREEZE}/e1b-freeze.json"])
    )
    assert hashlib.sha256(sample).hexdigest() == freeze["sample"]
    records = {}
    for index, (case, row) in enumerate(
        zip(json.loads(sample)["sample"], freeze["rows"], strict=True)
    ):
        assert case["case"] == row["case"] and case["uid"] not in records
        control, edited = (row["flags"][arm] for arm in "ST")
        shape = [
            int(control[control.index(flag) + 1])
            for flag in ("-m", "-n", "--batch_count", "-k")
        ]
        target = int(edited[edited.index("--splitk") + 1])
        assert "--splitk" not in control and target in (1, 2)
        main = [row["witness"][arm]["stages"][0] for arm in "ST"]
        assert main[0]["image"] == main[1]["image"] == case["image"]
        assert main[0]["symbol"] == main[1]["symbol"]
        before, after = [list(map(int, stage["launch"].split())) for stage in main]
        assert before[1:] == after[1:] and before[0] > 0 and after[0] > 0
        natural, remainder = divmod(before[0] * target, after[0])
        assert remainder == 0 and target == (1 if natural > 1 else 2)
        records[case["uid"]] = index, shape, natural, target, case["cell"]
    assert len(records) == 272
    return records


def restrict(records):
    """Retain original YAML bytes except for pruning and rebasing the table slot to 0."""
    patterns = "".join(f"  SolutionUID: {uid}\n" for uid in records)
    paths = subprocess.check_output(
        ["rg", "-j2", "-lF", "-f", "-", LOGIC], input=patterns, text=True
    )
    found = set()
    for path in sorted(map(Path, paths.splitlines())):
        head, body = path.read_bytes().split(b"\nSolutions:\n")
        solutions, tail = body.split(b"\nIndexOrder: [2, 3, 0, 1]\nExactLogic:\n")
        table, footer = tail.split(b"\nRangeLogic: null\n")
        slots = re.split(rb"(?m)^(?=- SolutionIndex: )", solutions)[1:]
        for slot, entry in enumerate(slots):
            uid = re.search(rb"(?m)^  SolutionUID: (\S+)$", entry)[1].decode()
            if uid not in records:
                continue
            assert uid not in found
            found.add(uid)
            index, shape, natural, target, cell = records[uid]
            prefix = f"- - {shape}\n  - [".encode()
            (match,) = re.findall(
                rb"(?m)^" + re.escape(prefix) + rb"(\d+)(, [^\n]+\])$", table
            )
            assert int(match[0]) == slot
            raw = (
                head
                + b"\nSolutions:\n"
                + entry.rstrip(b"\n")
                + b"\nIndexOrder: [2, 3, 0, 1]\nExactLogic:\n"
                + prefix
                + b"0"
                + match[1]
                + b"\nRangeLogic: null\n"
                + footer
            )
            yield index, path.name, raw, uid, natural, target, cell
    assert found == records.keys()


def dry_run(path, scorer):
    command = [
        sys.executable,
        "-m",
        "optgraph",
        "run",
        "--logic",
        str(path),
        "--scorer",
        scorer,
        "--dry-run",
        "--json",
    ]
    report = json.loads(subprocess.check_output(command))
    assert (
        report["exit_code"] == 0
        and not report["verification"]
        and not report["emitted"]
    )
    assert (
        report["source"]["logic_sha256"]
        == hashlib.sha256(path.read_bytes()).hexdigest()
    )
    first = report["ranking"][0]
    (candidate,) = [row for row in report["candidates"] if row["edit"]["id"] == first]
    assert candidate["edit"]["param"] == "GlobalSplitU" and not candidate["excluded"]
    return candidate


def compare_e2(path, scorer, edit):
    auto = dry_run(path, scorer)
    assert auto["edit"] == edit and (edit["from"], edit["to"]) == (2, 1)
    raw = path.read_bytes()
    field = b"\n  GlobalSplitU: -1\n"
    assert raw.count(field) == 1
    path.write_bytes(raw.replace(field, b"\n  GlobalSplitU: 2\n"))
    fixed = dry_run(path, scorer)
    for score, reference in zip(auto["scores"], fixed["scores"], strict=True):
        assert score["edit_id"] == auto["edit"]["id"]
        assert reference["edit_id"] == fixed["edit"]["id"]
        assert dict(score, edit_id=reference["edit_id"]) == reference
    for name in ("id", "active_signature"):
        assert auto["edit"].pop(name) != fixed["edit"].pop(name)
    assert auto["edit"]["derived_changes"].pop("AutoGSU") == [-1, 2]
    assert dumps(auto["edit"]).encode() == dumps(fixed["edit"]).encode()
    return [(score["backend"], score["status"]) for score in auto["scores"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scorer", help="also check E2 with this origami-score executable"
    )
    args = parser.parse_args()
    counts, scores = Counter(), Counter()
    root = Path(__file__).resolve().parent / "build"
    root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as directory:
        for index, filename, raw, uid, natural, target, cell in restrict(fixtures()):
            path = Path(directory) / filename
            path.write_bytes(raw)
            plan = enumerate_edits(path)
            edits = [row for row in plan["edits"] if row["param"] == "GlobalSplitU"]
            assert len(edits) == 1, (index, uid, plan["unresolved"])
            (edit,) = edits
            assert (
                edit["solution_id"] == uid
                and edit["legal"]
                and edit["runtime_expressible"]
            )
            assert (edit["from"], edit["to"]) == (natural, target), (index, uid)
            automatic = b"\n  GlobalSplitU: -1\n" in raw
            assert edit["derived_changes"].get("AutoGSU") == (
                [-1, natural] if automatic else None
            )
            counts["automatic" if automatic else "explicit", cell, natural] += 1
            if args.scorer and index in E2:
                scores.update(compare_e2(path, args.scorer, edit))
    assert sum(counts.values()) == 272
    assert (
        sum(count for (mode, _, _), count in counts.items() if mode == "automatic")
        == 269
    )
    print("Witnesses:", sorted(counts.items()))
    if args.scorer:
        assert scores == {
            ("formocast", "ok"): 8,
            ("origami-analytical", "unsupported"): 8,
        }
        print("E2:", sorted(scores.items()))


if __name__ == "__main__":
    main()
