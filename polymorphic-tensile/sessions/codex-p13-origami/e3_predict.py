#!/usr/bin/env python3
"""Usage: python3 -B e3_predict.py SCORER OUT [--workers 3] (masked CPU, clean product checkout)."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import math
from pathlib import Path
import subprocess

from optgraph import __main__ as product
from optgraph.bench import check_key
from optgraph.contracts import encode, require
from optgraph.ranking import rank
from tensilelite.OptGraph import enumerate as planner

from e3_population import masked
from e3_sample import CLAIM, LANES, digest, load


PRODUCT = "32a5273a57dfda4d5f5e42f76e9a8b9afa03a5ab"
SESSION = Path("polymorphic-tensile/sessions/codex-p13-origami")
SAMPLE = "1d48cba7d55e8eaf4153aca510dc92dc6ee4a279"
PREREG = "82d6a777a24797317c4d695c4020eff3bb381a1f"
SPEC = "polymorphic-tensile/orchestration/specs/e3-prereg-final.md"
INPUTS = SESSION / "build/e3"
ORDINALS = "3d8e3d0e813377eddba5318bcc15d5e7d77439b489c5a7ab904a7524edee51ab"
INDEX = "8315ea5769e5f9e813b1685b1ae3f62c9d1dd53e4335857327bea1e6eb5de1cf"
FULL = "0b84e45eb0f9cec084df0064a5f945e1fcf5566bcfb361854b90dc44127f91e4"
SPEC_SHA = "cf9e41d10e188667ba392efd7b64d2b3d386d949951490d130d016c9b30f0e1f"


def git(*args):
    return subprocess.check_output(["git", *args])


def pinned_inputs():
    require(
        git("rev-parse", "HEAD").decode().strip() == PRODUCT, "wrong product revision"
    )
    require(not git("status", "--porcelain"), "dirty snapshot")
    require(Path(product.__file__).resolve().parents[4] == Path.cwd(), "foreign CLI")
    require(
        Path(planner.__file__).resolve().parents[5] == Path.cwd(), "foreign planner"
    )
    require(
        digest(git("show", f"{PREREG}:{SPEC}")) == SPEC_SHA, "different preregistration"
    )
    index = Path(__file__).resolve().with_name("e3-sample.json")
    require(
        digest(index.read_bytes())
        == digest(git("show", f"{SAMPLE}:{SESSION}/e3-sample.json"))
        == INDEX,
        "different index",
    )
    sample = load(index)
    require(
        sample["product"] == PRODUCT and digest(encode(sample)) == FULL,
        "different roster",
    )
    for row in sample["rows"]:
        source = INPUTS / f"{row['index']:03d}.yaml"
        require(
            digest(source.read_bytes()) == row["restricted_sha256"], "input changed"
        )
    return sample["rows"]


def run(scorer, row):
    args = argparse.Namespace(
        logic=INPUTS / f"{row['index']:03d}.yaml",
        edits=None,
        edit_id_scheme=None,
        scores=None,
        scorer=scorer,
        backend="all",
    )
    hashes = {}
    plan = product.plan_edits(args, hashes)
    source = plan["source"]
    require(
        source["tensilelite_git"] == PRODUCT
        and source["tensilelite_dirty"] is False
        and source["logic_file"] == str(args.logic)
        and source["logic_sha256"] == row["restricted_sha256"],
        "different plan provenance",
    )
    (edit,) = [entry for entry in plan["edits"] if entry["param"] == "GlobalSplitU"]
    require(
        edit["solution_id"] == row["solution_uid"]
        and edit["direction"] == "removal"
        and edit["from"] == row["split"] > 1
        and edit["to"] == 1
        and edit["legal"]
        and edit["runtime_expressible"]
        and not edit["reject_reasons"]
        and edit["derived_changes"]["AutoGSU"] == [-1, row["split"]],
        "not the frozen removal",
    )
    check_key(row["key"], plan["arch"], edit)
    result = product.score_edits(args, hashes, plan)
    require(
        hashes["plan"] == result["provenance"]["input_sha256"] == digest(encode(plan))
        and hashes["scores"] == digest(encode(result)),
        "noncanonical plan or scores",
    )
    return plan, result, edit


def orders(edits, scores):
    candidates, structural = rank(edits, scores)
    by_id = {edit["id"]: index for index, edit in enumerate(edits)}
    require(
        len(structural) == len(by_id) == len(edits)
        and digest(encode(list(by_id))) == ORDINALS,
        "changed edit set or order",
    )
    numeric = {
        score["edit_id"]: score["predicted_delta_pct"]
        for score in scores
        if score["backend"] == "formocast" and score["status"] == "ok"
    }
    require(
        all(
            item["excluded"] is None
            and item["expected_delta_pct"] == numeric.get(item["edit"]["id"])
            for item in candidates
        ),
        "unexpected exclusion or fallback",
    )
    ordered = sorted(
        structural,
        key=lambda identity: (identity not in numeric, numeric.get(identity)),
    )
    return {
        name: [by_id[identity] for identity in queue]
        for name, queue in (("structural", structural), ("formocast", ordered))
    }


def forecast(sample, results):
    plans, documents, edits = zip(*results, strict=True)
    rows, scores = [], []
    shared = None
    for row, plan, result, edit in zip(sample, plans, documents, edits, strict=True):
        provenance = dict(result["provenance"])
        plan_hash = provenance.pop("input_sha256")
        logic_hash = provenance.pop("logic_sha256")
        common = dict(provenance=provenance, backends=result["backends"])
        if shared is None:
            shared = common
        require(common == shared, "backend or hardware drift")
        pair = [item for item in result["scores"] if item["edit_id"] == edit["id"]]
        scores.extend(pair)
        endpoints = {
            entry["backend"]: {
                key: value
                for key, value in entry.items()
                if key not in ("edit_id", "backend")
            }
            for entry in pair
        }
        require(
            set(endpoints) == {"formocast", "origami-analytical"}
            and endpoints["origami-analytical"]["status"] == "unsupported",
            "unexpected GSU backend",
        )
        estimate = endpoints["formocast"]
        predicted_ln = None
        if estimate["status"] == "ok":
            predicted_ln = math.log(estimate["edit_us"] / estimate["base_us"])
        rows.append(
            dict(
                index=row["index"],
                lane=row["lane"],
                solution_uid=edit["solution_id"],
                edit_id=edit["id"],
                split=edit["from"],
                to=edit["to"],
                logic_sha256=logic_hash,
                plan_sha256=plan_hash,
                scores_sha256=digest(encode(result)),
                source=plan["source"]["logic_file"],
                scores=endpoints,
                predicted_ln=predicted_ln,
            )
        )
    manifest = dict(
        schema="e3/forecast/1",
        claim=CLAIM,
        product=PRODUCT,
        sample_revision=SAMPLE,
        sample_sha256=FULL,
        sample_index_sha256=INDEX,
        preregistration=PREREG,
        preregistration_sha256=SPEC_SHA,
        edit_ids_sha256=ORDINALS,
        requested_edit="GlobalSplitU removal",
        validation="unvalidated",
        source_trees={
            path: git("rev-parse", "HEAD:" + path).decode().strip()
            for path in (
                "projects/hipblaslt/tensilelite",
                "projects/hipblaslt/utilities/optgraph",
                "shared/origami",
            )
        },
        backends_sha256=digest(encode(shared["backends"])),
        **shared,
        plans_sha256=digest(encode(plans)),
        scores_sha256=digest(encode(documents)),
        rows_sha256=digest(encode(rows)),
        count=len(rows),
        statuses={
            name: Counter(row["scores"][name]["status"] for row in rows)
            for name in shared["backends"]
        },
        orders=orders(edits, scores),
        shards=[],
        measured_delta=None,
    )
    return manifest, rows


def main():
    masked()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scorer", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    require(not args.out.exists(), "use a new output directory")
    sample = pinned_inputs()
    with ProcessPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(run, str(args.scorer.resolve()), row) for row in sample]
        results = [job.result() for job in jobs]
    manifest, rows = forecast(sample, results)
    require(not git("status", "--porcelain"), "product changed during freeze")
    args.out.mkdir(parents=True)
    for lane in range(LANES):
        path = args.out / f"lane-{lane}.json"
        raw = encode(
            dict(
                schema="e3/forecast-lane/1",
                claim=CLAIM,
                lane=lane,
                sample_sha256=FULL,
                rows=rows[lane::LANES],
            )
        )
        path.write_bytes(raw)
        manifest["shards"].append(dict(path=path.name, sha256=digest(raw)))
    (args.out / "manifest.json").write_bytes(encode(manifest))
    print(CLAIM)
    print("Forecast SHA-256:", digest(encode(manifest)), manifest["statuses"])
    print("Plans:", manifest["plans_sha256"], "scores:", manifest["scores_sha256"])


if __name__ == "__main__":
    main()
