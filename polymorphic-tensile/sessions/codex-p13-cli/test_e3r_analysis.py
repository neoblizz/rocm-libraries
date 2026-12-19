"""Usage: PYTHONPATH=projects/hipblaslt/utilities python3 -B -m pytest path/to/test_e3r_analysis.py"""

import math

import pytest

import e3r_analysis as analysis
from optgraph.contracts import SchemaError, encode, sha256


def test_ties_and_degenerate_ranks():
    assert analysis.ranks([3, 1, 1, 4]) == [1, -2, -2, 3]
    assert analysis.spearman([3, 1, 1, 4], [2, 3, 3, 1]) == -1.0
    assert analysis.spearman([3, 1, 1, 4], [2, 4, 3, 1]) == -18 / math.sqrt(360)
    assert analysis.spearman([2, 2], [2, 1]) is None
    assert analysis.spearman([], []) is None


def test_interval_order_and_minimum():
    assert analysis.interval(range(20_000)) == [499, 19499]
    assert analysis.interval(range(19_800)) == [494, 19304]
    assert analysis.interval(range(19_799)) is None
    assert analysis.predicate(dict(eligible=99, bootstrap_95=[-2, -1])) is None
    assert analysis.predicate(dict(eligible=100, bootstrap_95=[-2, -1]))
    assert not analysis.predicate(dict(eligible=100, bootstrap_95=[-2, 0]))


def test_paired_median_signs_and_reranking(monkeypatch):
    monkeypatch.setattr(analysis, "DRAWS", 400)
    pairs = {8: (2, 0), 5: (0, 0), 3: (-1, -1), 1: (3, 2)}
    result = analysis.paired(pairs, descriptive=True)
    assert analysis.paired(dict(sorted(pairs.items())), descriptive=True) == result
    assert result["q1"]["median_paired_absolute_log_error_difference"] == -0.5
    detail = result["descriptives"]
    assert detail["sign_agreement"] == 2
    assert [detail[key] for key in ("zero_f", "zero_y", "both_zero")] == [1, 2, 1]
    assert detail["median_f"] == 1 and detail["median_y"] == 0
    assert detail["undefined_replicates"] > 4
    assert detail["spearman_bootstrap_95"] is None


@pytest.mark.parametrize(
    "wins,size,expected",
    [
        (0, 150, [0.0, 0.024970244368076596]),
        (150, 150, [0.9750297556319234, 1.0]),
        (3, 200, [0.005114237793258312, 0.04316572879269027]),
    ],
)
def test_wilson_count_endpoints(wins, size, expected):
    rows = {
        index: dict(decision="win" if index < wins else "loss") for index in range(size)
    }
    assert analysis.yield_cost(rows, 0)["wilson_95"] == expected


def test_separate_primary_and_descriptive_pool(monkeypatch):
    monkeypatch.setattr(analysis, "DRAWS", 100)
    prior = dict(rows=[], exclusive_ns=8_000_000_000)
    current = dict(rows=[], integrity_ok=True, exclusive_ns=4_000_000_000)
    forecasts = []
    orders = dict(structural=list(range(400)), formocast=list(reversed(range(400))))
    for index in orders["structural"]:
        identity = dict(index=index, edit_id=str(index), lane=index % 8)
        withheld = identity["lane"] in (3, 4, 6, 7)
        predicted = 2 if withheld else 0.5
        scores = {
            "formocast": dict(status="ok", edit_us=predicted, base_us=1),
            "origami-analytical": dict(status="unsupported"),
        }
        forecasts.append(
            dict(identity, scores=scores, predicted_ln=math.log(predicted))
        )
        measured = dict(
            identity,
            verified=True,
            attempted=10,
            observed_split=2,
            decision="loss",
            s_median_us=1,
            t_median_us=2,
            ln_ratio=math.log(2),
        )
        if withheld:
            prior["rows"].append(
                dict(identity, verified=False, attempted=0, observed_split=None)
            )
            current["rows"].append(measured)
        else:
            prior["rows"].append(measured)
    monkeypatch.setattr(analysis.e3r, "PRIOR_REPLAY", sha256(encode(prior)))
    result = analysis.analyze(prior, current, forecasts, orders)
    separate, pooled = result["replication"], result["pooled_descriptive_only"]
    assert separate["q1"]["eligible"] == 200 and separate["q1"]["frozen_predicate_met"]
    assert separate["q2"]["exclusive_ns"] == current["exclusive_ns"]
    assert pooled["q1"]["eligible"] == 400
    assert pooled["q1"]["median_paired_absolute_log_error_difference"] == 0
    assert "frozen_predicate_met" not in pooled["q1"]
    assert pooled["q2"]["exclusive_ns"] == 12_000_000_000
    current["rows"][0] = prior["rows"][0]
    with pytest.raises(SchemaError, match="never-attempted half"):
        analysis.analyze(prior, current, forecasts, orders)


def test_unscored_win_keeps_position_and_cost():
    forecasts = [
        {
            "index": 0,
            "edit_id": "case",
            "scores": {
                "formocast": {"status": "unsupported"},
                "origami-analytical": {"status": "unsupported"},
            },
        }
    ]
    rows = {
        0: dict(index=0, verified=True, edit_id="case", decision="win"),
        1: dict(verified=False),
    }
    result = analysis.summarize(rows, forecasts, 1_500_000_000)
    assert result["q1"]["eligible"] == 0 and result["q1"]["bootstrap_95"] is None
    assert result["q2"]["exclusive_seconds_per_win"] == 1.5
    assert analysis.yield_cost({}, 100)["wilson_95"] is None
    assert (
        analysis.yield_cost({0: dict(decision="loss")}, 100)[
            "exclusive_seconds_per_win"
        ]
        is None
    )
    orders = dict(structural=[3, 1, 0, 2], formocast=[2, 0, 3, 1])
    queues = analysis.capture(orders, rows, {0: rows[0]}, [1, 2])
    assert queues["structural"] == dict(wins=[0, 1], missing=[1, 1])
    assert queues["formocast"] == dict(wins=[1, 1], missing=[0, 1])
    with pytest.raises(SchemaError, match="queue membership"):
        analysis.capture(dict(orders, structural=[1, 1]), rows, {}, [1, 2])
