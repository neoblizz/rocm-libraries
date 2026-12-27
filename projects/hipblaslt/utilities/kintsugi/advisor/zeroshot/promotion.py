# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Whether a frozen zero-shot job is eligible for promotion: advisory only.

Every gate is ``pass``, ``fail`` or ``unavailable``, and ``unavailable`` is not a pass. The
check reads the freeze, the job's verdict and coverage, the external audit, the evaluation plan
(non-diagnostic, with a pre-registered bar), the results and the dispatch parity. It changes
nothing and installs nothing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from . import attest, driver
from . import evaluation as evaluation_module
from . import freeze as freeze_module

SCHEMA = "kintsugi.promotion-check/1"


def _gate(status, detail=""):
    return {"status": status, "detail": detail}


def _read(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def check(job_dir):
    root = Path(job_dir).resolve()
    gates = {}
    frozen = freeze_module.verify(root)
    gates["freeze"] = _gate(
        "pass" if frozen["status"] == "verified" else "fail",
        frozen.get("detail") or frozen["status"],
    )
    job = _read(root / freeze_module.JOB) if frozen["status"] == "verified" else None
    if job is None:
        names = ("verdict", "coverage", "attestation", "runtime_profile", "plan", "results")
        gates.update({name: _gate("unavailable", "no verified freeze") for name in names})
        gates["parity"] = _gate("unavailable", "no verified freeze")
    else:
        verdict = driver.verdict(dict(job, freeze={"status": "frozen"}))
        gates["verdict"] = _gate(
            "pass" if verdict["status"] == "complete" else "fail", "; ".join(verdict["reasons"])
        )
        gate = job.get("coverage") or {}
        gates["coverage"] = _gate(
            "pass" if gate.get("passes") is True else "fail", "; ".join(gate.get("reasons") or [])
        )
        audit = attest.load(root, frozen["digest"])
        gates["attestation"] = _gate(
            {"clean": "pass", "violations": "fail"}.get(audit.get("status"), "unavailable"),
            audit.get("reason") or audit.get("status", ""),
        )
        plan_path = root / evaluation_module.DIRECTORY / "plan.json"
        plan = _read(plan_path)
        results = _read(root / evaluation_module.DIRECTORY / "results.json")
        if plan is None:
            gates["plan"] = _gate("unavailable", "no evaluation plan")
        elif plan.get("freeze_digest") != frozen["digest"]:
            gates["plan"] = _gate("fail", "the plan belongs to another freeze")
        elif plan.get("label") != "promotion":
            gates["plan"] = _gate("fail", "a diagnostic plan cannot promote")
        elif not plan.get("gates"):
            gates["plan"] = _gate("fail", "no promotion bar was pre-registered in the plan")
        else:
            gates["plan"] = _gate("pass", f"bar {plan['gates']['sha256'][:12]}")
        if results is None:
            gates["results"] = _gate("unavailable", "no recorded results")
            gates["parity"] = _gate("unavailable", "no recorded results")
        else:
            plan_sha = hashlib.sha256(plan_path.read_bytes()).hexdigest() if plan else None
            if results.get("plan_sha256") != plan_sha:
                gates["results"] = _gate("fail", "the plan changed after the results")
            else:
                gates["results"] = _gate(
                    "pass" if results.get("status") == "complete" else "fail",
                    "; ".join(results.get("reasons") or [])[:2000],
                )
            parity = results.get("parity") or {}
            gates["parity"] = _gate(
                {"ok": "pass", "mismatch": "fail"}.get(parity.get("status"), "unavailable"),
                parity.get("reason") or f"{parity.get('agree')}/{parity.get('cases')} agree",
            )
        profile = (((job.get("provenance") or {}).get("scorer") or {}).get("probe") or {}).get(
            "runtime_profile"
        ) or {}
        if profile.get("status") == "reported":
            gates["runtime_profile"] = _gate("pass", profile.get("source", ""))
        elif gates["parity"]["status"] == "pass":
            gates["runtime_profile"] = _gate("pass", "unknown profile; the parity replay passed")
        else:
            gates["runtime_profile"] = _gate(
                "unavailable", "the scorer does not report its profile and no parity replay passed"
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
    result = check(parser.parse_args(argv).dir)
    print(json.dumps(result, indent=1))
    return 0 if result["eligible"] else 1


if __name__ == "__main__":
    sys.exit(main())
