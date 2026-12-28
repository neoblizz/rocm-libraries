# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Check the zero-shot documents against each other and against the code they describe.

The design document, the runbook and the history refer to each other by section number, and
the runbook gives command lines: both go stale silently. The runbook's commands after the
build are run here as written, on a fake frozen job.
"""

import importlib
import json
import re
import shlex
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import evaluation
from kintsugi.mcp.tools import TOOLS

from . import zeroshot_fakes as fakes
from .test_mechanized import (
    BAR,
    HELP,
    LABEL,
    _replay,
    _rows,
    _trace,
    _traced_job,
    _write,
    methodology,
)

PACKAGE = Path(__file__).resolve().parents[1]
DESIGN = PACKAGE / "KINTSUGI_ZERO_SHOT.md"
RUNBOOK = PACKAGE / "KINTSUGI_ZERO_SHOT_RUNBOOK.md"
HISTORY = PACKAGE / "KINTSUGI_ZERO_SHOT_HISTORY.md"
DOCUMENTS = {"design": DESIGN, "runbook": RUNBOOK, "history": HISTORY}
GUIDES = [*DOCUMENTS.values(), PACKAGE / "README.md"]

CODE = re.compile(r"`[^`]*`")
INLINE = re.compile(r"\]\(([^)\s]+)\)")
DEFINITION = re.compile(r"^\[([^\]]+)\]: (\S+)$")
LABELLED = re.compile(r"\[([^\]]*)\]\[([^\]]+)\]")
SECTION = re.compile(r"§§?(\d+(?:\.\d+)?)(?:–(\d+(?:\.\d+)?))?")
NUMBERED = re.compile(r"#+ (?:(\d+)\. |(\d+\.\d+) |Step (\d+)\. )")


def prose(path):
    """A document's lines outside code blocks, without inline code."""
    lines, fence = [], False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            fence = not fence
        elif not fence:
            lines.append(line if line.startswith("#") else CODE.sub("", line))
    return lines


def anchor(heading):
    """The anchor GitHub gives a heading line."""
    plain = re.sub(r"[`*]", "", heading.lstrip("#")).strip().lower()
    return re.sub(r"[^\w\- ]", "", plain).replace(" ", "-")


def headings(path):
    """``{anchor: number}`` of a document's headings; the number is None, "3", "3.1" or "step 9"."""
    found = {}
    for line in prose(path):
        if not line.startswith("#"):
            continue
        name, repeat = anchor(line), 0
        while name in found:  # GitHub numbers a repeated heading
            repeat += 1
            name = f"{anchor(line)}-{repeat}"
        numbered = NUMBERED.match(line)
        chapter, section, step = numbered.groups() if numbered else (None, None, None)
        found[name] = chapter or section or (step and f"step {step}")
    return found


def definitions(path):
    return dict(m.groups() for line in prose(path) if (m := DEFINITION.match(line)))


def resolve(guide, target):
    """The (file, anchor) a relative link of ``guide`` points at; None outside this package."""
    name, _, fragment = target.partition("#")
    path = (guide.parent / name).resolve() if name else guide
    if "://" in target or not path.is_relative_to(PACKAGE):
        return None
    return path, fragment


@pytest.mark.parametrize("guide", GUIDES, ids=lambda path: path.name)
def test_links_between_the_documents_resolve(guide):
    text = "\n".join(prose(guide))
    defined = definitions(guide)
    used = {label for _, label in LABELLED.findall(text)}
    assert used == set(defined)
    for target in [*INLINE.findall(text), *defined.values()]:
        found = resolve(guide, target)
        if found is None:
            continue
        path, fragment = found
        assert path.is_file(), target
        assert not fragment or fragment in headings(path), target


@pytest.mark.parametrize("name", DOCUMENTS)
def test_section_references_name_existing_sections(name):
    """``§3.1`` is a section of the same document; ``[history §2.1][h-2.1]`` links to that
    section of the history, and ``[runbook, step 9][r-step9]`` to that step."""
    guide = DOCUMENTS[name]
    text = "\n".join(line for line in prose(guide) if not DEFINITION.match(line))
    defined = definitions(guide)
    for shown, label in LABELLED.findall(text):
        cited = re.fullmatch(
            r"(design|history|runbook)(?: §§?|, )(step \d+|\d[\d.]*)(?:–[\d.]+)?", shown
        )
        if cited is None:
            assert "§" not in shown and shown == "the runbook", shown
            continue
        path, fragment = resolve(guide, defined[label])
        assert path == DOCUMENTS[cited[1]] and headings(path)[fragment] == cited[2], shown
    own = set(headings(guide).values())
    for first, last in SECTION.findall(LABELLED.sub("", text)):
        assert first in own and (not last or last in own), f"§{first} in {guide.name}"


def test_the_design_names_every_tool_and_module():
    text = DESIGN.read_text(encoding="utf-8")
    tools = re.findall(r"^\| `(kintsugi_[a-z_]+)` \|", text, re.MULTILINE)
    assert sorted(tools) == sorted(tool["name"] for tool in TOOLS)
    modules = re.findall(r"^\| `([a-z_]+\.py)` \|", text, re.MULTILINE)
    package = (PACKAGE / "advisor" / "zeroshot").glob("*.py")
    assert sorted(modules) == sorted(path.name for path in package if path.name != "__init__.py")


# --- the runbook's commands -------------------------------------------------------------------

COMMAND = re.compile(r"python3 (?:-P )?-m (kintsugi[\w.]*)((?:\\\n|[^`\n])*)")
OPTION = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")
MAINS = {"kintsugi.mcp": "kintsugi.mcp.server"}
# Options of other programs the runbook names: the ROCm compiler and the bench.
EXTERNAL = {"--offload-arch", "--help"}


def commands():
    """``(module, arguments)`` of every Kintsugi command line in the runbook, in order."""
    text = RUNBOOK.read_text(encoding="utf-8")
    return [(m[1], m[2].replace("\\\n", " ").strip()) for m in COMMAND.finditer(text)]


def entry(module):
    return importlib.import_module(MAINS.get(module, module)).main


def usage(module, arguments, capsys):
    """The ``--help`` text of the command, and of the subcommand, a runbook line runs."""
    first = arguments.split()[0]
    text = ""
    for prefix in ([], [first]):
        with pytest.raises(SystemExit):
            entry(module)([*prefix, "--help"])
        text += capsys.readouterr().out
        if not re.search(rf"\{{[\w,]*\b{re.escape(first)}\b[\w,]*\}}", text):
            break  # not a subcommand
    return text


def test_the_runbook_uses_only_options_its_commands_define(capsys):
    found = commands()
    assert {module.rpartition(".")[2] for module, _ in found} >= {
        "mcp",
        "coverage",
        "attest",
        "freeze",
        "challenge",
        "evaluation",
        "promotion",
    }
    defined = set()
    for module, arguments in found:
        options = set(OPTION.findall(usage(module, arguments, capsys)))
        assert set(OPTION.findall(arguments)) <= options, (module, arguments)
        defined |= options
    assert set(OPTION.findall(RUNBOOK.read_text(encoding="utf-8"))) <= defined | EXTERNAL


def test_the_runbook_finishes_as_written(tmp_path, monkeypatch, capsys):
    """Steps 6 to 11 as the runbook gives them, after the server has exited: the trace review,
    one plan with a dataset the session was denied, the record and the promotion check."""
    monkeypatch.setattr(evaluation, "scorer_identity", lambda: fakes.SCORER_MODULE)
    monkeypatch.setattr(evaluation, "predict", _replay())
    with fakes.session(tmp_path):  # the server's session ends before any step below runs
        _, _, out = _traced_job(tmp_path, monkeypatch, labels=(LABEL,))
    dataset = tmp_path / "denied" / "suite.csv"
    dataset.parent.mkdir()
    dataset.write_text("m,n,k\n1,2,3\n")
    inputs = {"methodology.json": methodology(), "bar.json": BAR}
    for name, document in inputs.items():
        (tmp_path / name).write_text(json.dumps(document))
    (tmp_path / "bench-help.txt").write_text(HELP)
    values = {name: str(tmp_path / name) for name in (*inputs, "bench-help.txt")}
    values.update(
        {
            "<out_dir>": str(out),
            "TRACE": _trace(out, label=LABEL),
            "<server cwd>": str(tmp_path),
            "<dataset>": str(dataset),
        }
    )
    ran = []
    for module, arguments in commands():
        name = module.rpartition(".")[2]
        if name not in ("attest", "freeze", "challenge", "evaluation", "promotion"):
            continue
        if "<results dir>" in arguments and "<results dir>" not in values:
            # Step 10, the GPU run: one result row per planned step.
            values["<results dir>"] = _write(out, _rows(out, values["<plan_sha256>"]))
        for placeholder, value in values.items():
            arguments = arguments.replace(placeholder, value)
        assert not re.search(r"<[^>]*>", arguments), arguments
        status = entry(module)(shlex.split(arguments))
        printed = capsys.readouterr()
        assert status == 0, (module, arguments, printed)
        receipt = re.search(r"^plan_sha256 ([0-9a-f]{64})$", printed.out, re.MULTILINE)
        if receipt:
            values["<plan_sha256>"] = receipt[1]
        ran.append(" ".join([name, *[word for word in arguments.split()[:1] if word.isalpha()]]))
    assert ran == [
        "attest",
        "freeze verify",
        "challenge",
        "evaluation plan",
        "evaluation record",
        "promotion",
    ]
    plan = fakes.load(out / "evaluation/plan.json")
    assert plan["label"] == "promotion" and plan["flags_validated"] is True
    assert plan["dataset"]["isolation"] == "proven" and plan["gates"]["document"] == BAR
    # The plan is published once: a second one, as the earlier runbook asked for, is refused.
    again = ["plan", str(out), "--methodology", values["methodology.json"]]
    assert entry("kintsugi.advisor.zeroshot.evaluation")(again) == 1
    assert "results exist" in capsys.readouterr().err
