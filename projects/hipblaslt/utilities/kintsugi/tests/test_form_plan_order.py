# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""A zero-shot job leaves a form to the same library whichever of its libraries finished first.

The job path of ``test_forms`` (the CPU fakes: a pool and a worker that writes each library's
header), with the libraries of a job handed back in a stated order. CPU only.
"""

from kintsugi.advisor.zeroshot import axes, coverage, driver, oracle

from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_forms import F16, build, install, scoped

pytestmark = needs_generator

# The scale class: a library scaled in A/B and in C/D also serves each scale alone, so both
# libraries a job plans for these forms admit the C/D scale alone.
ALONE = ("UseScaleAB=Scalar", "UseScaleAB=Vector", "UseScaleCD")
TOGETHER = ("UseScaleAB=Scalar+UseScaleCD", "UseScaleAB=Vector+UseScaleCD")


def build_finishing(tmp_path, monkeypatch, name, order):
    """A job of the scale class whose libraries finish as ``order`` lists them: it stands in
    for the driver's ``as_completed`` and is given the futures in the order they started."""
    monkeypatch.setattr(driver, "as_completed", lambda futures: order(list(futures)))
    return build(tmp_path, name, variants=["scale"])


def test_a_form_two_libraries_admit_is_left_to_the_first_in_task_order(tmp_path, monkeypatch):
    # ``install`` sets the fake pool's worker on the class: give it back after the test.
    monkeypatch.setattr(fakes.Pool, "worker", fakes.Pool.worker)
    install(monkeypatch, [scoped(F16, name) for name in ALONE + TOGETHER])
    jobs = [
        build_finishing(tmp_path, monkeypatch, "started", lambda futures: futures),
        build_finishing(tmp_path, monkeypatch, "reversed", lambda futures: futures[::-1]),
    ]
    scalar, vector, both = (f"{F16}+{name}" for name in ALONE)
    first, second = (f"{F16}+{name}" for name in TOGETHER)
    for result in jobs:
        gate = result["coverage"]
        forms = gate["forms"]
        assert gate["passes"] and forms["required"] == forms["covered"] == 5
        # The plan: the two scaled libraries, in task order, and no late one.
        planned = [lib["type"] for lib in result["libraries"] if lib["layout"] == "TN"]
        assert planned == [F16, first, second]
        served = {entry["type"]: entry["library"] for entry in forms["served_by"]}
        assert served == {scalar: first, vector: second, both: first}
        # The gate reads the libraries in task order too: the record names one library per form.
        serves = {item["type"]: item["serves"] for item in forms["libraries"]}
        assert all(entry["type"] in serves[entry["library"]] for entry in forms["served_by"])
    assert jobs[0]["coverage"]["forms"] == jobs[1]["coverage"]["forms"]
    # Both scaled libraries do admit the C/D scale alone, as their written headers read.
    headers = coverage.accepted_headers(jobs[1]["libraries"])[(F16, "TN")]
    request = axes.state(oracle.problem_type(both, "TN", False))
    admitting = [label for label, header in headers.items() if axes.admits(header, request)]
    assert admitting == [first, second]
