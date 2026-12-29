# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Whether a frozen zero-shot job is eligible for promotion: advisory only.

Every gate is ``pass``, ``fail`` or ``unavailable``, and ``unavailable`` is not a pass. Nothing
recorded earlier is taken on trust: the freeze is verified, the verdict recomputed, the
external audit validated, the plan re-derived from its own inputs (``evaluation.check_plan``)
and the results re-derived from the plan and every stored result set (``evaluation.review``), with
the dispatch parity replayed and each criterion of the pre-registered bar evaluated on the
measurements. A bar that cannot be evaluated, bench flags that were not validated and a
registered dataset whose isolation is unproven all block. So do a plan that leaves a run-time
condition of a library without timing cases, and a baseline side whose dispatch was not
replayed (``baseline_parity``). The check changes nothing and installs nothing.

A caller that kept what was issued passes it in: the freeze digest of the build, the plan's
receipt and the sha256 a record call returned. A directory that holds another freeze, another
plan or a changed history of result sets then fails, however consistent it is in itself.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ...schema import decode
from . import attest, driver
from . import evaluation as evaluation_module
from . import freeze as freeze_module
from . import names, records

SCHEMA = "kintsugi.promotion-check/2"
AFTER_FREEZE = (
    "verdict",
    "coverage",
    "attestation",
    "plan",
    "flags",
    "results",
    "parity",
    "baseline_parity",
    "bar",
    "runtime_profile",
)


def _gate(status, detail=""):
    return {"status": status, "detail": str(detail)[:2000]}


def _read(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def _uncovered(plan):
    """Why a plan's condition coverage is incomplete (empty: every planned condition of every
    covered library has timing cases)."""
    catalog = plan.get("conditions") or {}
    if catalog.get("status") == "unavailable" or "libraries" not in catalog:
        return [f"no condition catalog: {catalog.get('reason', 'absent')}"]
    return [
        f"{library['type']} {library['layout']}: {row['condition']} has no timing case"
        for library in catalog["libraries"]
        for row in library["conditions"]
        if row["status"] == "planned" and not row.get("cases")
    ]


def _summary(path):
    """``(document, problem)`` of the stored summary, read as strictly as the result sets: None and
    no problem if there is none, None and why if it repeats a JSON field or is not JSON."""
    try:
        return decode(path.read_bytes()), None
    except FileNotFoundError:
        return None, None
    except (OSError, ValueError, RecursionError) as error:
        return None, f"{type(error).__name__}: {error}"[:200]


def _plan_gates(root, frozen, plan_sha256):
    """``(plan, gates)``: the stored plan if it holds, and the plan and flags gates."""
    try:
        plan, _ = evaluation_module.check_plan(root, frozen, plan_sha256)
    except evaluation_module.EvaluationError as error:
        status = "unavailable" if str(error).startswith("no evaluation plan") else "fail"
        return None, {"plan": _gate(status, error), "flags": _gate("unavailable", "no plan")}
    if plan.get("label") != evaluation_module.ACCEPTANCE:
        why = "; ".join(plan.get("diagnostic_reasons") or [])
        found = _gate("fail", "a diagnostic plan cannot promote" + (": " + why) * bool(why))
    elif _uncovered(plan):
        found = _gate("fail", "; ".join(_uncovered(plan)))
    elif not plan.get("acceptance_criteria"):
        found = _gate("fail", "no acceptance criteria were registered with the plan")
    else:
        found = _gate("pass", f"acceptance criteria {plan['acceptance_criteria']['sha256'][:12]}")
    # A changed methodology does not block; the gate says which one the plan was made with.
    found["detail"] += f"; methodology: {plan['methodology']['source']}"
    flags = _gate(
        "pass" if plan.get("flags_validated") is True else "unavailable",
        plan.get("flags_detail") or "",
    )
    return plan, {"plan": found, "flags": flags}


def _result_gates(root, plan_sha256, result_set_sha256):
    """The results, parity and bar gates, from a fresh ``evaluation.review``."""
    names = ("results", "parity", "baseline_parity", "bar")
    try:
        results = evaluation_module.review(
            root, plan_sha256=plan_sha256, result_set_sha256=result_set_sha256
        )
    except evaluation_module.EvaluationError as error:
        missing = str(error).startswith(("no recorded results", "no evaluation plan"))
        return {name: _gate("unavailable" if missing else "fail", error) for name in names}
    gates = {}
    stored, problem = _summary(root / evaluation_module.DIRECTORY / "results.json")
    if problem:
        gates["results"] = _gate("fail", f"results.json is unreadable: {problem}")
    elif not evaluation_module.same_summary(root, stored, results):
        gates["results"] = _gate(
            "fail", "results.json is not what the plan and the stored result sets produce"
        )
    else:
        gates["results"] = _gate(
            "pass" if results["status"] == evaluation_module.PASSED else "fail",
            "; ".join(results["reasons"]),
        )
    parity = results["kernel_match"]
    gates["parity"] = _gate(
        {"ok": "pass", "mismatch": "fail"}.get(parity.get("status"), "unavailable"),
        parity.get("reason") or f"{parity.get('agree')}/{parity.get('cases')} agree",
    )
    baseline = results["baseline_kernel_match"]
    gates["baseline_parity"] = _gate(
        {"ok": "pass", "mismatch": "fail"}.get(baseline.get("status"), "unavailable"),
        baseline.get("reason") or f"{baseline.get('agree')}/{baseline.get('cases')} agree",
    )
    criteria = results["speedup"]["criteria"]
    if criteria is None:
        gates["bar"] = _gate("unavailable", "no acceptance criteria to evaluate")
    else:
        states = {item["status"] for item in criteria.values()}
        gates["bar"] = _gate(
            "fail" if "fail" in states else "unavailable" if "unavailable" in states else "pass",
            "; ".join(
                f"{name} {item['status']}: measured {item['measured']}, required {item['required']}"
                for name, item in criteria.items()
            ),
        )
    return gates


def profile_gate(profile, parity_passed):
    """The runtime-profile gate, from the profile a job recorded (``scoring.runtime_profile``).

    Only a ``reported`` profile, built from device properties as the runtime builds it, claims
    runtime parity and passes this gate by itself. Any other status (``nominal``, ``unknown``)
    passes once the parity replay passed and is unavailable until then. The replay is a gate
    of its own (``parity``): promotion needs it to pass whatever the profile.
    """
    status = profile.get("status") or "unknown"
    if status == "reported":
        return _gate("pass", profile.get("source", ""))
    if parity_passed:
        return _gate("pass", f"{status} profile; the parity replay passed")
    return _gate(
        "unavailable", f"{status} profile claims no runtime parity and no parity replay passed"
    )


def check(job_dir, plan_sha256=None, *, freeze_digest=None, result_set_sha256=None):
    """The advisory check of a frozen job. What the caller kept is held against the directory:
    ``freeze_digest`` (the digest the build issued), ``plan_sha256`` (the plan's receipt) and
    ``result_set_sha256`` (what a record call returned). A freeze, a plan or a history of result sets
    that is not the one issued under them fails."""
    root = Path(job_dir).resolve()
    gates = {}
    frozen = freeze_module.verify(root)
    if frozen["status"] == "verified" and freeze_digest not in (None, frozen["digest"]):
        frozen = {"status": "mismatch", "detail": "not the freeze the job's build issued"}
    gates["freeze"] = _gate(
        "pass" if frozen["status"] == "verified" else "fail",
        frozen.get("detail") or frozen["status"],
    )
    job = _read(root / freeze_module.JOB) if frozen["status"] == "verified" else None
    job = names.current("job", job)
    if job is None:
        gates.update({name: _gate("unavailable", "no verified freeze") for name in AFTER_FREEZE})
    else:
        verdict = driver.verdict(dict(job, freeze={"status": "frozen"}))
        gates["verdict"] = _gate(
            "pass" if verdict["status"] == "checks_passed" else "fail",
            "; ".join(verdict["reasons"]),
        )
        gate = job.get("coverage") or {}
        gates["coverage"] = _gate(
            "pass" if gate.get("passes") is True else "fail", "; ".join(gate.get("reasons") or [])
        )
        # ``load`` reviews the kept trace again; a record it refuses contradicts the evidence.
        audit = attest.load(root, frozen["digest"])
        states = {"clean": "pass", "violations": "fail", "refused": "fail"}
        gates["attestation"] = _gate(
            states.get(audit.get("status"), "unavailable"),
            audit.get("reason") or audit.get("status", ""),
        )
        # One view of the plan, the result sets and their summary: a call that writes them waits.
        with records.locked(root, shared=True):
            plan, found = _plan_gates(root, frozen, plan_sha256)
            gates.update(found)
            gates.update(_result_gates(root, plan_sha256, result_set_sha256))
        profile = (((job.get("provenance") or {}).get("scorer") or {}).get("probe") or {}).get(
            "runtime_profile"
        ) or {}
        gates["runtime_profile"] = profile_gate(profile, gates["parity"]["status"] == "pass")
        dataset = (plan or {}).get("dataset")
        if dataset:
            # Registering a dataset claims it was held out: the claim has to be proven.
            gates["dataset"] = _gate(
                "pass" if dataset.get("withheld_from_build") == "proven" else "fail",
                f"{dataset.get('withheld_from_build')}: {dataset.get('detail')}; "
                f"{dataset.get('use')}",
            )
    blocking = [name for name, gate in gates.items() if gate["status"] != "pass"]
    return {
        "schema": SCHEMA,
        "eligible": not blocking,
        "blocking": blocking,
        "gates": gates,
        "advisory": "this check changes nothing, installs nothing and promotes nothing",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kintsugi.advisor.zeroshot.promotion",
        description="Advisory promotion check of a frozen zero-shot job (exit 0 if eligible).",
    )
    parser.add_argument("dir")
    parser.add_argument("--plan-sha256", help="the receipt the plan command printed")
    parser.add_argument("--result-set-sha256", help="the digest a record command printed")
    args = parser.parse_args(argv)
    result = check(args.dir, args.plan_sha256, result_set_sha256=args.result_set_sha256)
    print(json.dumps(result, indent=1))
    return 0 if result["eligible"] else 1


if __name__ == "__main__":
    sys.exit(main())
