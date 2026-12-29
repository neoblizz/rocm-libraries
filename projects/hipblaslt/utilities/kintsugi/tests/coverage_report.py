# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Report both Kintsugi trees from the fresh pytest-cov database of run-tests.sh."""

import json
import os
import sys
from pathlib import Path


def main(mode):
    import coverage

    utility = Path(__file__).resolve().parents[1]
    generator = utility.parents[1] / "tensilelite/tensilelite/Kintsugi"
    # Explicit sources keep a never-imported module and the extensionless launcher in the total.
    sources = [
        str(path)
        for root in (utility, generator)
        for path in root.rglob("*.py")
        if "tests" not in path.relative_to(root).parts
    ]
    sources.append(str(utility / "hipblaslt-kintsugi"))
    data = Path(os.environ["COVERAGE_FILE"])
    report = Path(os.environ.get("KINTSUGI_COVERAGE_JSON", data.with_suffix(".json")))
    cov = coverage.Coverage(data_file=str(data), branch=True, config_file=False)
    cov.load()
    cov.report(morfs=sources, show_missing=True, precision=2)
    cov.json_report(morfs=sources, outfile=str(report))
    result = json.loads(report.read_text())
    if not result["meta"]["branch_coverage"] or len(result["files"]) != len(sources):
        raise SystemExit("Expected branch coverage for every Kintsugi Python source")
    check_totals(result["totals"], mode)


def check_totals(counts, mode):
    """Only a complete run of both suites has a coverage requirement."""
    failed = []
    for label, key in (("lines", "num_statements"), ("branches", "num_branches")):
        hits, total = counts[f"covered_{label}"], counts[key]
        print(f"{mode} {label}: {hits} of {total} ({100 * hits / total:.4f}%)")
        if mode == "full" and 100 * hits <= 95 * total:
            failed.append(label)
    if failed:
        raise SystemExit(f"Coverage must exceed 95% for {' and '.join(failed)}")


if __name__ == "__main__":
    main(sys.argv[1])
