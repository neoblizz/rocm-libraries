# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What a library's record keeps of TensileLite's build check: when the check rejects a file,
the checker's own lines that name the solution and the validator. The first tests run a child
process that writes the checker's two streams; the last one runs the checker itself."""

import re
import subprocess
import sys

import pytest
from kintsugi.advisor.zeroshot import oracle

from .advisor_cases import needs_generator
from .test_forms import small_library
from .test_zeroshot import needs_scorer

ARCH = "gfx950"
SUMMARY = "Total  162 solutions\nKeep   161 solutions\nReject 1 solutions\n"
CLEARED = "\r" + " " * 50 + "\r"  # the checker clears its own progress line before the summary
BAR = "\r  0%|          | 0/1 [00:00<?, ?it/s]\r100%|##########| 1/1 [00:01<00:00,  1.03s/it]\n"
# The work-group validator on the solution of index 128, as TensileLite prints it for a file
# that is checked by its own path.
REFUSED = "Error: Validation failed: WorkGroup.py:31 (file: ., index: 128)"
WRITES = (
    "import sys; sys.stdout.write({!r}); sys.stdout.flush(); sys.stderr.write({!r}); sys.exit({})"
)


RUN = subprocess.run


def check(monkeypatch, path, stdout, stderr=BAR, code=1):
    """``oracle.logic_check`` of ``path`` with a checker that writes these streams and exits
    with ``code``: a child process, read the way the real one is."""

    def stand_in(command, **options):
        assert str(path) in command and "--check-all" in command
        return RUN([sys.executable, "-c", WRITES.format(stdout, stderr, code)], **options)

    monkeypatch.setattr(subprocess, "run", stand_in)
    return oracle.logic_check(path, ARCH)


def test_a_rejected_check_keeps_the_line_that_names_the_solution(monkeypatch, tmp_path):
    found = check(monkeypatch, tmp_path / "x.yaml", REFUSED + "\n" + CLEARED + SUMMARY)
    assert (found["status"], found["exit"], found["keep"], found["reject"]) == (
        "rejected",
        1,
        161,
        1,
    )
    assert found["rejections"] == [REFUSED] and found["rejections_omitted"] == 0
    # The six last lines alone do not say it: the counts and the bar fill them.
    assert len(found["tail"]) == 6 and not any("index" in line for line in found["tail"])


def test_an_accepted_check_has_no_rejection_line(monkeypatch, tmp_path):
    summary = "Total  162 solutions\nKeep   162 solutions\nReject 0 solutions\n"
    found = check(monkeypatch, tmp_path / "x.yaml", CLEARED + summary, code=0)
    assert (found["status"], found["keep"], found["reject"]) == ("accepted", 162, 0)
    assert found["rejections"] == [] and found["rejections_omitted"] == 0


def test_progress_output_on_the_line_of_a_rejection_is_left_out(monkeypatch, tmp_path):
    # A check that takes long draws its progress without ending the line; the validator's
    # line follows it.
    slow = "\rValidating library logic... 5s elapsed    " + REFUSED + "\n"
    found = check(monkeypatch, tmp_path / "x.yaml", slow + CLEARED + SUMMARY)
    assert found["rejections"] == [REFUSED]
    quick = check(monkeypatch, tmp_path / "x.yaml", REFUSED + "\n" + CLEARED + SUMMARY)
    assert quick["rejections"] == found["rejections"]


def test_a_rejection_of_the_file_names_it_as_the_command_does(monkeypatch, tmp_path):
    # The chip-ID validator rejects the file, on the standard error, with the path it was
    # given: a staged copy in a directory with a random name.
    path = tmp_path / ".staging-k3_9zq0a" / "x.yaml"
    said = f"Error: DeviceNames is empty (file: {path})\n"
    summary = SUMMARY.replace("Reject 1", "Reject 0") + "Chip-ID failures  1 files\n"
    found = check(monkeypatch, path, CLEARED + summary, stderr=said + BAR)
    assert (found["status"], found["chip_id_failures"]) == ("rejected", 1)
    assert found["rejections"] == ["Error: DeviceNames is empty (file: FILE)"]
    assert "FILE" in found["command"] and str(tmp_path) not in str(found["rejections"])


def test_the_generators_reason_is_kept_and_a_traceback_is_not(monkeypatch, tmp_path):
    # A validator that prints the generator's reason raises for a library solution: the
    # checker ends with a traceback and without counts.
    reason = "reject: Invalid MFMA configuration: {'ProblemType': " + "x" * 2000 + "}"
    raised = "Exception: !! Warning: Any rejection of a LibraryLogic is not expected"
    trace = 'Traceback (most recent call last):\n  File "run.py", line 190, in _runChecks\n'
    found = check(monkeypatch, tmp_path / "x.yaml", "\n" + reason + "\n", trace + raised + "\n")
    assert (found["status"], found["keep"], found["reject"]) == ("rejected", None, None)
    assert found["rejections"] == [reason[: oracle.REJECTION_LENGTH]]
    assert found["rejections"][0].startswith("reject: Invalid MFMA configuration: {")
    assert found["tail"][-1] == raised
    # A checker that could not run rejects nothing: the name of its exception is no marker.
    died = check(monkeypatch, tmp_path / "x.yaml", "", trace + "RuntimeError: no checker\n")
    assert (died["status"], died["rejections"], died["rejections_omitted"]) == ("rejected", [], 0)
    assert died["tail"][-1] == "RuntimeError: no checker"


def test_of_many_rejections_the_first_are_kept_and_the_rest_counted(monkeypatch, tmp_path):
    lines = [REFUSED.replace("128", str(index)) for index in range(oracle.REJECTIONS_KEPT + 5)]
    summary = "Total  162 solutions\nKeep   125 solutions\nReject 37 solutions\n"
    found = check(monkeypatch, tmp_path / "x.yaml", "\n".join(lines) + "\n" + CLEARED + summary)
    assert found["reject"] == 37
    assert found["rejections"] == lines[: oracle.REJECTIONS_KEPT]
    assert found["rejections_omitted"] == 5


@pytest.mark.slow
@needs_generator
@needs_scorer
def test_the_checker_itself_names_the_solution_it_rejects(tmp_path):
    import yaml

    arch = "gfx1201"
    _, _, target, _ = small_library(arch, "f16->f16/f32", "NN", tmp_path)
    logic = yaml.safe_load(target.read_text())
    count = len(logic["Solutions"])
    accepted = oracle.logic_check(target, arch)
    assert (accepted["status"], accepted["keep"], accepted["reject"]) == ("accepted", count, 0)
    assert accepted["rejections"] == [] and accepted["rejections_omitted"] == 0
    # The last solution gets a work group that TensileLite's registry does not list: none
    # splits the summation by three.
    wrong = logic["Solutions"][-1]
    held = wrong.get("WorkGroup") or logic["DefaultSolution"]["WorkGroup"]
    wrong["WorkGroup"] = [held[0], held[1], 3]
    target.write_text(yaml.safe_dump(logic, default_flow_style=None, sort_keys=False))
    found = oracle.logic_check(target, arch)
    assert (found["status"], found["exit"]) == ("rejected", 1)
    assert (found["keep"], found["reject"]) == (count - 1, 1)
    assert found["rejections_omitted"] == 0 and len(found["rejections"]) == 1
    # The validator, by the place of its failed check, and the solution, by its index.
    said = re.fullmatch(
        r"Error: Validation failed: (.+) \(file: \., index: (\d+)\)", found["rejections"][0]
    )
    assert said and said[1].startswith("WorkGroup.py:"), found["rejections"]
    assert int(said[2]) == wrong["SolutionIndex"] == count - 1
