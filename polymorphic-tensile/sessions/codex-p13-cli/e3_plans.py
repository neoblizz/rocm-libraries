#!/usr/bin/env python3
"""Usage: python3 -B e3_plans.py BUNDLE (masked, from the clean product snapshot; no scorer)."""

import argparse
import os
from pathlib import Path

import e1c
from optgraph.bench import file_sha256
from optgraph.contracts import encode, require, sha256, validate_edits

PRODUCT = "32a5273a57dfda4d5f5e42f76e9a8b9afa03a5ab"
SAMPLE = "0b84e45eb0f9cec084df0064a5f945e1fcf5566bcfb361854b90dc44127f91e4"
ORDER = "3d8e3d0e813377eddba5318bcc15d5e7d77439b489c5a7ab904a7524edee51ab"
FORECAST = "08dd957c02e4c838f0d9d2a73d00ceda284ca606069f89274c7bbb89462684bc"
PLANS = "40695a048c53a5d72dbc344b97ac94ca0f0347fc60cf26eedb0cdee40c44a091"
PREREG = "d4d7a37f33480ee9e59dda3cd5680c83acc9a2378fbf421c9837273a152d329a"
CLAIM = "incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown"


def frozen(directory):
    require(
        file_sha256(directory / "e3-prereg-final.md") == PREREG,
        "missing F8 preregistration",
    )
    sample = e1c.pinned(directory / "sample.json", SAMPLE)
    folder = directory / "forecasts"
    manifest = e1c.pinned(folder / "manifest.json", FORECAST)
    require(
        manifest["plans_sha256"] == PLANS
        and manifest["sample_sha256"] == SAMPLE
        and manifest["claim"] == sample["claim"] == CLAIM
        and manifest["edit_ids_sha256"] == ORDER
        and manifest["product"] == PRODUCT,
        "wrong forecast manifest",
    )
    rows = []
    for lane, item in enumerate(manifest["shards"]):
        shard = e1c.pinned(folder / item["path"], item["sha256"])
        require(
            lane == shard["lane"] and shard["sample_sha256"] == SAMPLE,
            "wrong forecast lane",
        )
        rows.extend(shard["rows"])
    rows.sort(key=lambda row: row["index"])
    require(manifest["rows_sha256"] == sha256(encode(rows)), "changed forecast order")
    return sample, rows


def removal(plan, item, forecast):
    validate_edits(plan)
    source = plan["source"]
    (edit,) = [
        candidate for candidate in plan["edits"] if candidate["param"] == "GlobalSplitU"
    ]
    require(
        sha256(encode(plan)) == forecast["plan_sha256"]
        and plan["arch"] == "gfx942"
        and source["tensilelite_git"] == PRODUCT
        and source["tensilelite_dirty"] is False
        and source["logic_file"] == forecast["source"]
        and source["logic_sha256"]
        == forecast["logic_sha256"]
        == item["restricted_sha256"]
        and all(
            forecast[key] == item[key]
            for key in ("index", "lane", "split", "solution_uid")
        )
        and edit["solution_id"] == item["solution_uid"]
        and edit["id"] == forecast["edit_id"]
        and edit["from"] == forecast["split"]
        and edit["to"] == forecast["to"] == 1,
        "different full plan or prediction binding",
    )
    return edit


def load(directory):
    sample, forecasts = frozen(directory)
    plans = e1c.pinned(directory / "plans.json", PLANS)
    rows = []
    for item, forecast, plan in zip(sample["rows"], forecasts, plans, strict=True):
        rows.append(dict(edit=removal(plan, item, forecast), source=plan["source"]))
    return sample, rows


def regenerate(forecast):
    from optgraph.__main__ import plan_edits

    args = argparse.Namespace(
        logic=Path(forecast["source"]), edits=None, edit_id_scheme=None
    )
    return plan_edits(args, {})


def main():
    from concurrent.futures import ProcessPoolExecutor

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    require(
        all(
            os.getenv(name + "_VISIBLE_DEVICES") == "-1"
            for name in ("HIP", "ROCR", "CUDA")
        ),
        "mask all devices",
    )
    sample, forecasts = frozen(args.directory)
    with ProcessPoolExecutor(3) as pool:
        plans = list(pool.map(regenerate, forecasts))
    for plan, item, forecast in zip(plans, sample["rows"], forecasts, strict=True):
        removal(plan, item, forecast)
    raw = encode(plans)
    require(sha256(raw) == PLANS, "wrong full plan digest")
    with (args.directory / "plans.json").open("xb") as stream:
        stream.write(raw)
    print(CLAIM, len(plans), PLANS)


if __name__ == "__main__":
    os.umask(0o077)
    main()
