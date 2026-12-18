#!/usr/bin/env python3
"""Usage: python3 -B e3r_analysis.py E3_F9_EVIDENCE E3R_EVIDENCE E3R_SHA NEW_PRIVATE_REPORT."""

import argparse
import math
import os
import random
from collections import Counter
from pathlib import Path
from statistics import median

import e3_f9 as f9
import e3_plans as plans
import e3_protocol as protocol
import e3_replay as replay
import e3r
from optgraph.contracts import encode, require, sha256

DRAWS = 20_000
SEED = 130304


def ranks(values):
    """Twice the centered midranks; all ties get the same exact integer weight."""
    order = sorted(range(len(values)), key=values.__getitem__)
    weights = [0] * len(values)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and values[order[end]] == values[order[start]]:
            end += 1
        for index in order[start:end]:
            weights[index] = start + end - len(order)
        start = end
    return weights


def spearman(predicted, measured):
    left, right = ranks(predicted), ranks(measured)
    norm = sum(value**2 for value in left) * sum(value**2 for value in right)
    if not norm:
        return None
    return sum(
        first * second for first, second in zip(left, right, strict=True)
    ) / math.sqrt(norm)


def interval(values):
    ordered = sorted(values)
    if len(ordered) * 100 < 99 * DRAWS:
        return None
    return [ordered[(percent * len(ordered) - 1) // 40] for percent in (1, 39)]


def predicate(primary):
    if primary["eligible"] < 100:
        return None
    return primary["bootstrap_95"][1] < 0


def paired(pairs, *, descriptive):
    indices = sorted(pairs)
    predicted = [pairs[index][0] for index in indices]
    measured = [pairs[index][1] for index in indices]
    differences = [
        abs(observed - forecast) - abs(observed)
        for forecast, observed in zip(predicted, measured, strict=True)
    ]
    sample = random.Random(SEED)
    medians, correlations = [], []
    size = len(indices)
    if size:
        for _ in range(DRAWS):
            draw = [sample.randrange(size) for _ in indices]
            medians.append(median(differences[position] for position in draw))
            if descriptive:
                coefficient = spearman(
                    [predicted[position] for position in draw],
                    [measured[position] for position in draw],
                )
                if coefficient is not None:
                    correlations.append(coefficient)
    primary = dict(
        eligible=size,
        eligible_indices_sha256=sha256(encode(indices)),
        paired_differences_sha256=sha256(encode(differences)),
        median_paired_absolute_log_error_difference=(
            median(differences) if size else None
        ),
        bootstrap_95=interval(medians),
    )
    result = dict(q1=primary)
    if descriptive:
        result["descriptives"] = dict(
            median_f=median(predicted) if size else None,
            median_y=median(measured) if size else None,
            zero_f=predicted.count(0),
            zero_y=measured.count(0),
            both_zero=sum(
                forecast == observed == 0 for forecast, observed in pairs.values()
            ),
            sign_agreement=sum(
                forecast < 0 and observed < 0 or forecast > 0 and observed > 0
                for forecast, observed in pairs.values()
            ),
            spearman=spearman(predicted, measured),
            spearman_bootstrap_95=interval(correlations),
            undefined_replicates=DRAWS - len(correlations),
        )
    return result


def yield_cost(verified, cost_ns):
    counts = Counter(row["decision"] for row in verified.values())
    require(counts.keys() <= {"loss", "win", "unresolved"}, "invalid timing decision")
    size, wins = len(verified), counts["win"]
    bounds = None
    if size:
        probability, critical = wins / size, 1.959963984540054
        center = probability + critical**2 / (2 * size)
        delta = critical * math.sqrt(
            probability * (1 - probability) / size + critical**2 / (4 * size**2)
        )
        bounds = [
            numerator / (1 + critical**2 / size)
            for numerator in (center - delta, center + delta)
        ]
    return dict(
        verified=size,
        timing_rule_wins=wins,
        losses=counts["loss"],
        unresolved=counts["unresolved"],
        wilson_95=bounds,
        exclusive_ns=cost_ns,
        exclusive_seconds_per_win=cost_ns / 10**9 / wins if wins else None,
    )


def capture(orders, rows, verified, prefixes):
    result = dict(prefixes=prefixes)
    for name in ("structural", "formocast"):
        positions = [index for index in orders[name] if index in rows]
        require(sorted(positions) == sorted(rows), "wrong queue membership")
        cuts = [positions[:limit] for limit in prefixes]
        result[name] = dict(
            wins=[
                sum(verified.get(index, {}).get("decision") == "win" for index in cut)
                for cut in cuts
            ],
            missing=[sum(index not in verified for index in cut) for cut in cuts],
        )
    return result


def summarize(rows, forecasts, cost_ns, *, descriptive=False):
    verified = {index: row for index, row in rows.items() if row["verified"]}
    pairs = {}
    for index, row in verified.items():
        frozen = forecasts[index]
        require(
            row["index"] == frozen["index"] == index
            and row["edit_id"] == frozen["edit_id"],
            "wrong forecast binding",
        )
        score = frozen["scores"]["formocast"]
        if score["status"] != "ok":
            continue
        require(
            all(
                math.isfinite(score[key]) and score[key] > 0
                for key in ("edit_us", "base_us")
            ),
            "invalid numerical prediction",
        )
        predicted = math.log(score["edit_us"] / score["base_us"])
        observed = math.log(row["t_median_us"] / row["s_median_us"])
        require(
            predicted == frozen["predicted_ln"] and observed == row["ln_ratio"],
            "log ratio drift",
        )
        pairs[index] = (predicted, observed)
    result = paired(pairs, descriptive=descriptive)
    result["q2"] = yield_cost(verified, cost_ns)
    result["coverage"] = {
        backend: dict(
            Counter(forecasts[index]["scores"][backend]["status"] for index in verified)
        )
        for backend in ("formocast", "origami-analytical")
    }
    return result


def analyze(previous, current, forecasts, orders):
    require(
        sha256(encode(previous)) == e3r.PRIOR_REPLAY and current["integrity_ok"],
        "wrong campaign",
    )
    original = {row["index"]: row for row in previous["rows"]}
    replication = {row["index"]: row for row in current["rows"]}
    require(
        len(replication) == len(current["rows"]) == 200
        and replication.keys()
        == {
            index
            for index, row in original.items()
            if row["attempted"] == 0 and row["observed_split"] is None
        },
        "not the never-attempted half",
    )
    require(
        all(
            all(original[index][key] == row[key] for key in ("edit_id", "lane"))
            for index, row in replication.items()
        ),
        "changed assignment",
    )
    cost = current["exclusive_ns"]
    separate = summarize(replication, forecasts, cost, descriptive=True)
    separate["q1"]["frozen_predicate_met"] = predicate(separate["q1"])
    verified = {index: row for index, row in replication.items() if row["verified"]}
    separate["q3"] = capture(orders, replication, verified, [20, 40])
    pooled = summarize(
        original | replication, forecasts, previous["exclusive_ns"] + cost
    )
    return dict(
        schema="e3r.analysis/1",
        claim=e3r.CLAIM,
        replication_replay_sha256=sha256(encode(current)),
        original_replay_sha256=e3r.PRIOR_REPLAY,
        replication=separate,
        pooled_descriptive_only=pooled,
        separate_failed_launch_ns=12536829566,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("digest")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    require(os.getenv("HIP_VISIBLE_DEVICES") == "-1", "run offline with devices masked")
    source = args.prior / "bundle"
    pins = protocol.load(source, f9.SECOND)
    require(e3r.load(args.current, args.digest) == pins, "runtime drift")
    previous = replay.aggregate(source / "run", f9.SECOND, *pins)
    current = e3r.aggregate(args.current / "bundle/run", args.digest, *pins)
    _, forecasts = plans.frozen(source)
    manifest = protocol.read(source / "forecasts/manifest.json")
    result = analyze(previous, current, forecasts, manifest["orders"])
    protocol.write(args.output, result)
    print(e3r.CLAIM, sha256(encode(result)))


if __name__ == "__main__":
    os.umask(0o077)
    main()
