# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Choose a library by regret: facility location for the mean, Saturate for the worst case.

``E[k, x]`` is the efficiency of kernel ``k`` at size ``x``: its utility over the best utility of
the frontier at that size (0 where its predicates refuse the size or the model rejects it). For
an Origami library the runtime launches the admitted kernel Origami ranks fastest, so a set
``S`` reaches ``f_x(S) = max_{k in S} E[k, x]`` and its regret at ``x`` is ``1 - f_x(S)``.

- ``saturate`` finds a set whose every size reaches the floor ``c`` (worst-case regret at most
  ``1 - c``): greedy on the truncated objective ``sum_x w_x min(f_x(S), c)`` (Krause et al.,
  Saturate). ``minimum_cover`` certifies it with the exact minimum number of kernels any set
  needs for the same floor (a 0/1 program solved by HiGHS, or its LP bound).
- ``refine`` keeps adding the kernel of largest weighted facility-location gain while some
  regime's worst or p95 regret is above target, up-weighting the sizes of failing regimes (a
  DRO step), and stops when every regime meets its targets and the gain flattens. The weights
  change between steps, so the sequence carries no greedy approximation guarantee. There is no
  kernel cap.
- ``online_bound`` is the data-dependent upper bound on the best ``|S|``-kernel facility
  location value (Minoux / Krause), valid for any set of that size on the fixed matrix: the
  certified optimality gap of the chosen set.
- ``certificate_verdict`` is the per-round acceptance predicate: train and held-out regret
  against the worst and p95 targets, unserved sizes per split, adversarial holes above target
  and served sizes without a model score (``missing_scores``). ``final_verdict`` judges the
  untouched final test sample, evaluated once after the rounds stop.
"""

from __future__ import annotations

import warnings

import numpy as np

from . import budget as budget_module


def coverage(E, members):
    if not members:
        return np.zeros(E.shape[1])
    return E[list(members)].max(axis=0)


def saturate(E, weights, floor, start=()):
    """Greedy truncated cover: kernels until every size reaches ``floor`` (or none helps)."""
    chosen = list(start)
    current = coverage(E, chosen)
    target = float(np.sum(weights * floor))
    trace = []
    while float(np.sum(weights * np.minimum(current, floor))) < target - 1e-12:
        gains = (
            weights * (np.minimum(np.maximum(E, current), floor) - np.minimum(current, floor))
        ).sum(axis=1)
        gains[chosen] = -1.0
        best = int(np.argmax(gains))
        if gains[best] <= 1e-15:
            break
        chosen.append(best)
        current = np.maximum(current, E[best])
        trace.append(
            {
                "kernel": best,
                "gain": float(gains[best]),
                "floor_met": float(np.mean(current >= floor - 1e-12)),
            }
        )
    return chosen, trace


def minimum_cover(E, floor, time_limit=60.0):
    """The fewest kernels that bring every size to ``floor``: exact 0/1 optimum or LP bound."""
    from scipy.optimize import Bounds, LinearConstraint, milp

    A = (E >= floor - 1e-12).astype(float).T  # sizes x kernels
    reachable = A.sum(axis=1) > 0
    A = A[reachable]
    if A.shape[0] == 0:
        return {"floor": floor, "sizes": 0, "status": "empty"}
    count = A.shape[1]
    c = np.ones(count)
    constraint = LinearConstraint(A, lb=np.ones(A.shape[0]), ub=np.inf)
    # One solver thread, like the math libraries of the process (budget.limit_threads): left
    # alone, HiGHS starts a thread for every other CPU of the machine.
    threads = {"threads": budget_module.THREADS}
    with warnings.catch_warnings():
        # SciPy passes the option on to HiGHS and warns that it does not know it.
        warnings.filterwarnings(
            "ignore",
            message=r"Unrecognized options detected: \{'threads'\}",
            category=RuntimeWarning,
        )
        lp = milp(
            c,
            constraints=[constraint],
            bounds=Bounds(0, 1),
            integrality=np.zeros(count),
            options=dict(threads),
        )
        ip = milp(
            c,
            constraints=[constraint],
            bounds=Bounds(0, 1),
            integrality=np.ones(count),
            options={"time_limit": time_limit, **threads},
        )
    result = {
        "floor": floor,
        "sizes": int(A.shape[0]),
        "unreachable_sizes": int((~reachable).sum()),
        "lp_lower_bound": float(lp.fun) if lp.status == 0 else None,
        "lp_lower_bound_kernels": int(np.ceil(lp.fun - 1e-9)) if lp.status == 0 else None,
    }
    if ip.x is not None:
        result["integer_kernels"] = int(round(ip.fun))
        result["integer_status"] = "optimal" if ip.status == 0 else f"time limit ({ip.message})"
        # A zero dual bound is a bound; a missing one is unknown, never the incumbent.
        dual = getattr(ip, "mip_dual_bound", None)
        if ip.status == 0 and dual is None:
            dual = ip.fun  # proven optimal: the incumbent is the bound
        result["integer_bound"] = None if dual is None else float(dual)
        result["integer_gap"] = None if dual is None else float(ip.fun - dual)
    else:
        result["integer_status"] = f"no solution ({ip.message})"
    return result


def stats(f, regimes, weights=None):
    """Regret statistics overall and per regime for coverage ``f``."""
    regret = 1.0 - f

    def summary(values):
        if len(values) == 0:
            return None
        ordered = np.sort(values)
        tail = ordered[-max(1, int(np.ceil(0.05 * len(ordered)))) :]
        return {
            "sizes": int(len(values)),
            "mean": float(np.mean(values)),
            "p95": float(np.quantile(values, 0.95)),
            "worst": float(np.max(values)),
            # mean of the worst ceil(5% n) regrets (rounded upper-tail mean, not fractional CVaR)
            "tail_mean_5pct": float(np.mean(tail)),
        }

    result = {"all": summary(regret), "regimes": {}}
    for name in sorted(set(regimes)):
        mask = np.array([item == name for item in regimes])
        result["regimes"][name] = summary(regret[mask])
    return result


def meets(summary, worst_target, p95_target):
    """Names of the regimes of ``summary`` whose worst or p95 regret misses its target."""
    failing = []
    for name, item in summary["regimes"].items():
        if item and (item["worst"] > worst_target + 1e-12 or item["p95"] > p95_target + 1e-12):
            failing.append(name)
    return failing


def refine(E, weights, regimes, start, *, worst_target, p95_target, flat=1e-3, boost=4.0):
    """Facility-location greedy from ``start`` until the regret targets hold and gain flattens."""
    chosen = list(start)
    current = coverage(E, chosen)
    trace = []
    regimes = list(regimes)
    while len(chosen) < E.shape[0]:
        summary = stats(current, regimes)
        failing = meets(summary, worst_target, p95_target)
        w = weights.copy()
        if failing:
            mask = np.array([item in failing for item in regimes])
            w = w * np.where(mask, 1.0 + boost, 1.0)
            w = w / w.sum()
        gains = (w * (np.maximum(E, current) - current)).sum(axis=1)
        gains[chosen] = -1.0
        best = int(np.argmax(gains))
        plain_gain = float((weights * (np.maximum(E[best], current) - current)).sum())
        if gains[best] <= 1e-12:
            trace.append({"stop": "no kernel improves any size", "failing_regimes": failing})
            break
        if not failing and plain_gain < flat:
            trace.append({"stop": f"targets met and mean gain {plain_gain:.2e} < {flat:g}"})
            break
        chosen.append(best)
        current = np.maximum(current, E[best])
        trace.append(
            {
                "kernel": best,
                "mean_gain": plain_gain,
                "failing_regimes": failing,
                "kernels": len(chosen),
            }
        )
    return chosen, trace


def online_bound(E, weights, prefixes, k):
    """Upper bound on max_{|S| <= k} F(S) from greedy prefixes: min_i F(S_i) + top-k gains."""
    best = np.inf
    for prefix in prefixes:
        current = coverage(E, prefix)
        value = float((weights * current).sum())
        gains = (weights * (np.maximum(E, current) - current)).sum(axis=1)
        top = np.sort(gains)[::-1][:k]
        best = min(best, value + float(top.sum()))
    return min(best, float(weights.sum()))


def certificate(E, weights, chosen):
    """The facility-location value of ``chosen`` and its certified optimality gap."""
    k = len(chosen)
    prefixes = [chosen[:i] for i in range(0, k + 1, max(1, k // 12))] + [chosen]
    value = float((weights * coverage(E, chosen)).sum())
    bound = online_bound(E, weights, prefixes, k)
    return {
        "objective": "weighted mean efficiency (facility location, monotone submodular)",
        "value": value,
        "upper_bound_same_size": bound,
        "certified_ratio": value / bound if bound > 0 else 1.0,
        "certified_gap": max(0.0, bound - value),
        "greedy_guarantee": "none for the final sequence (the objective's weights change between "
        "steps); the bound above is valid for any set of this size on the fixed matrix",
        "kernels": k,
    }


def split_misses(summary, targets):
    """Why a split's ``stats`` summary misses the worst or p95 target, overall or in a regime
    (empty when it meets them); an empty split is a miss."""
    worst, p95 = targets["worst"], targets["p95"]
    overall = (summary or {}).get("all")
    if not overall:
        return ["empty split"]
    reasons = []
    if overall["worst"] > worst + 1e-12:
        reasons.append(f"worst {overall['worst']:.4f} > {worst:g}")
    if overall["p95"] > p95 + 1e-12:
        reasons.append(f"p95 {overall['p95']:.4f} > {p95:g}")
    failing = meets(summary, worst, p95)
    if failing:
        reasons.append(f"{len(failing)} regimes miss a target")
    return reasons


def certificate_verdict(
    *, train, heldout, targets, uncovered, holes_above_target, missing_scores=0
):
    """The one acceptance predicate of a zero-shot certificate, with every reason it fails.

    ``train`` and ``heldout`` are ``stats`` summaries of the regret of the kernel the runtime
    dispatches; both must exist and meet the worst and p95 targets overall and in every regime.
    ``uncovered`` maps split name -> count of sizes no selected kernel serves; every count must be
    zero, as must the adversarial holes above target and the sizes without a model score.
    """
    reasons = []
    for name, summary in (("train", train), ("heldout", heldout)):
        reasons += [f"{name}: {why}" for why in split_misses(summary, targets)]
    for name, count in sorted(uncovered.items()):
        if count:
            reasons.append(f"{name}: {count} sizes not served")
    if holes_above_target:
        reasons.append(f"adversarial: {holes_above_target} holes above the worst target")
    if missing_scores:
        reasons.append(f"{missing_scores} served sizes without a model score")
    return {"passes": not reasons, "reasons": reasons}


def final_verdict(summary, targets, *, sizes, unserved, uncovered, missing_scores):
    """Verdict on the final test sample: ``summary`` (``stats``) meets the worst and p95 targets
    overall and in every regime, and no size is unserved, uncovered or without a model score."""
    overall = (summary or {}).get("all")
    reasons = split_misses(summary, targets)
    for name, count in (
        ("unserved", unserved),
        ("uncovered", uncovered),
        ("missing_scores", missing_scores),
    ):
        if count:
            reasons.append(f"{count} sizes {name}")
    return {
        "sizes": int(sizes),
        "worst": overall["worst"] if overall else None,
        "p95": overall["p95"] if overall else None,
        "unserved": int(unserved),
        "uncovered": int(uncovered),
        "missing_scores": int(missing_scores),
        "passes": not reasons,
        "reasons": reasons,
    }
