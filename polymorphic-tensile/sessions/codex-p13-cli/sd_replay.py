#!/usr/bin/env python3
"""Usage: python3 -B sd_replay.py E1C_DIR E2_EVIDENCE (masked CPU, read-only)."""

import argparse
import math
import os
import statistics
import sys
from collections import Counter
from pathlib import Path

import e1c
import e2_protocol as protocol
from e2_replay import digest_tree
from optgraph.__main__ import load_report
from optgraph.contracts import decode, encode, require, sha256
from optgraph.overlay import cache_bytes, overlay_rows
from optgraph.verify import measure


def report_changes(label, index, old, new):
    for field in ("S", "T", "dispersion"):
        before, after = (
            (
                math.hypot(values["S"], values["T"])
                if field == "dispersion"
                else values[field]
            )
            for values in (old, new)
        )
        if before != after:
            require(math.nextafter(before, after) == after, "more than one ULP")
            print(label, index, field, before.hex(), "->", after.hex(), file=sys.stderr)


def rederive(label, index, record):
    pairs = record["pairs_us"]
    actual = measure(
        {"noise_floor_pct": record["noise_floor_pct"]}, pairs, record["bitwise_ok"]
    )
    stored = dict(record)
    if label == "D37":
        require("dispersion_log" not in stored, "unexpected historical format")
        stored["dispersion_log"] = math.hypot(*record["sd_log"].values())
    require(
        all(stored[key] == value for key, value in actual.items()), "changed record"
    )
    prior = {
        arm: statistics.stdev(math.log(pair[arm]) for pair in pairs) for arm in "ST"
    }
    report_changes(label, index, prior, actual["sd_log"])
    gap = abs(actual["ln_ratio"])
    require(
        (gap > math.hypot(*prior.values())) == (gap > actual["dispersion_log"]),
        "changed dispersion gate",
    )
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    require(os.environ.get("HIP_VISIBLE_DEVICES") == "-1", "mask GPUs")
    inputs, device = args.evidence / "inputs", args.evidence / "device"
    selection = e1c.pinned(inputs / "selection.json", protocol.SELECTION)
    observed = protocol.read(Path(__file__).with_name("e2-observations.json"))
    frozen = e1c.pinned(args.evidence / "e2-freeze.json", observed["freeze_sha256"])
    require(digest_tree(device) == observed["device_evidence_sha256"], "changed E2")
    journals = [
        (args.archive / f"run/records/{index:03}.json").read_bytes()
        for index in range(e1c.COUNT)
    ]
    require(
        sha256(encode(list(map(sha256, journals)))) == selection["records"],
        "changed D37",
    )

    raw, gated, deliveries = {}, {}, {}
    for index, journal in enumerate(journals):
        record = decode(journal)
        require(
            record["index"] == index and record["noise_floor_pct"] == 0, "wrong row"
        )
        raw[index] = rederive("D37", index, record)
        gated[index] = measure(
            {"noise_floor_pct": 1.0}, record["pairs_us"], record["bitwise_ok"]
        )
    eligible = selection["eligible"]
    winners = {index for index, row in gated.items() if row["decision"] == "win"}
    require(
        winners
        == {index for lane in eligible for index, _ in lane}
        | set(selection["refused"]),
        "different historical rule-wins",
    )
    for lane, pins in enumerate(frozen["rows"]):
        index = pins["index"]
        require(index == selection["selected"][lane], "wrong selection")
        selected = e1c.pinned(
            inputs / str(lane) / "row.json", pins["inputs"]["row.json"]
        )
        prior = selected["decision"]
        current = gated[index]
        report_changes("A1", index, prior["sd_log"], current["sd_log"])
        require(
            all(
                prior[key] == value for key, value in current.items() if key != "sd_log"
            ),
            "changed selection decision or dispersion",
        )
        margins = {}
        for candidate, saved in eligible[lane]:
            result = gated[candidate]
            threshold = max(-math.log1p(-0.01), result["dispersion_log"])
            margins[candidate] = -result["ln_ratio"] - threshold
            if margins[candidate] != saved:
                change = (margins[candidate] - saved) / math.ulp(saved)
                print("A1", candidate, "margin", change, "ULPs", file=sys.stderr)
        require(max(margins, key=margins.get) == index, "different lane maximum")
        folder = device / str(lane)
        if index == 137:
            require(not folder.exists(), "unexpected refused lane")
            continue
        report = load_report(folder / "verify.json")
        (record,) = report["verification"]
        deliveries[index] = rederive("E2", index, record)
        rows = overlay_rows(report)
        require(
            record["edit_id"] == pins["edit_id"]
            and len(rows) == 1
            and load_report(folder / "emit.json") == dict(report, emitted=rows)
            and cache_bytes(rows) == (folder / "cache.csv").read_bytes(),
            "different E2 emission",
        )
    require(len(deliveries) == observed["delivered"] == 7, "missing delivery")
    for name, series in (("D37", raw), ("1%", gated), ("E2", deliveries)):
        counts = Counter(record["decision"] for record in series.values())
        print(name, dict(counts), sha256(encode(series)))


if __name__ == "__main__":
    main()
