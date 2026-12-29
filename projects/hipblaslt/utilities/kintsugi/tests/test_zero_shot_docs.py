# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Check the zero-shot documents against each other and against the code they describe.

The design document, the runbook and the history refer to each other by section number, and
the runbook gives command lines: both go stale silently. The runbook's commands after the
build are run here as written, on a fake frozen job.
"""

import ast
import importlib
import json
import re
import shlex
from pathlib import Path

import pytest
from kintsugi.advisor.zeroshot import coverage, evaluation
from kintsugi.advisor.zeroshot import methodology as methodology_module
from kintsugi.mcp.tools import TOOLS

from . import zeroshot_fakes as fakes
from .advisor_cases import needs_generator
from .test_mechanized import HELP, LABEL, _replay, _rows, _trace, _traced_job, _write, methodology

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
SCRIPT = re.compile(r"kintsugi/scripts/([\w.-]+)((?:\\\n|[^`\n])*)")
# The patterns of a wrapper's option loop: the arms of its ``case "$1"``, such as ``--a | --b)``.
ARM = re.compile(r"^\s*(-[\w=*-]+(?:\s*\|\s*-[\w=*-]+)*)\)", re.MULTILINE)
# The command a wrapper script ends in, which takes the options the wrapper does not parse.
FORWARDS = {"mcp-server.sh": "kintsugi.mcp"}
SCRIPTS = {"mcp-server.sh", "mcp_client.py"}
OPTION = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")
MAINS = {"kintsugi.mcp": "kintsugi.mcp.server"}
# Options of other programs the runbook names: the ROCm compiler and the bench.
EXTERNAL = {"--offload-arch", "--help"}
# Tools that plan or check the evaluation. The runbook runs their command-line forms after the
# session: a plan is published once, and a job cannot be looked up once its server has exited.
AFTER_SESSION = {
    "kintsugi_challenge_sizes",
    "kintsugi_evaluation_plan",
    "kintsugi_record_evaluation",
    "kintsugi_promotion_check",
}


def runbook(start=None):
    """The runbook's text, from the heading ``start`` on."""
    text = RUNBOOK.read_text(encoding="utf-8")
    return text if start is None else text[text.index(f"\n## {start}") :]


def commands(start=None):
    """``(module, arguments)`` of every Kintsugi command line in the runbook, in order."""
    found = COMMAND.finditer(runbook(start))
    return [(m[1], m[2].replace("\\\n", " ").strip()) for m in found]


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


def declared(script):
    """The options a script parses itself. A shell wrapper: those of its option loop, which
    are the ones its usage line gives. A Python script: those its parser is given, and
    ``--help``. No other option-shaped word of the script counts."""
    text = (PACKAGE / "scripts" / script).read_text(encoding="utf-8")
    if script.endswith(".py"):
        calls = [node for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Call)]
        names = [
            argument.value
            for call in calls
            if isinstance(call.func, ast.Attribute) and call.func.attr == "add_argument"
            for argument in call.args
            if isinstance(argument, ast.Constant) and isinstance(argument.value, str)
        ]
        own = {name for name in names if OPTION.fullmatch(name)}
        assert own and "argparse.ArgumentParser(" in text, script
        return own | {"--help"}
    loop = text[text.index('case "$1" in') :]
    own = set(OPTION.findall(" ".join(ARM.findall(loop[: loop.index("esac")]))))
    (line,) = re.findall(rf"^# Usage: {re.escape(script)} (.*)$", text, re.MULTILINE)
    assert own - {"--help"} == set(OPTION.findall(line)) and own, (script, own)
    # The command the wrapper builds (no comment line) ends in that module and "$@".
    code = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
    assert any(f"-m {FORWARDS[script]} " in line and '"$@"' in line for line in code), script
    return own


def test_a_script_declares_only_the_options_it_parses():
    assert declared("mcp-server.sh") == {"--trace", "--hide-device", "--help"}
    client = {"--out", "--request", "--request-file", "--parse-only", "--poll", "--then"}
    assert declared("mcp_client.py") == client | {"--help"}


def script_options(script, arguments, by_module):
    """``{script: options}`` a runbook line gives each script it runs: the script named
    first and, after ``--``, the server command it starts. Each option is one the script
    parses or one of the command it ends in."""
    own, _, command = arguments.replace("\\\n", " ").partition(" -- ")
    given = set(OPTION.findall(own))
    allowed = declared(script) | by_module.get(FORWARDS.get(script), set())
    assert given <= allowed, (script, arguments)
    found = {script: given}
    if command:
        started = SCRIPT.fullmatch(command.strip())
        assert started and started[1] not in found, arguments
        found.update(script_options(started[1], started[2], by_module))
    return found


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
    defined, by_module = set(), {}
    for module, arguments in found:
        options = set(OPTION.findall(usage(module, arguments, capsys)))
        assert set(OPTION.findall(arguments)) <= options, (module, arguments)
        defined |= options
        by_module.setdefault(module, set()).update(options)
    # A script adds the options it parses itself, and nothing else: an option the runbook
    # gives it is one of those or one of the command it ends in.
    given = {}
    for script, arguments in SCRIPT.findall(runbook()):
        for name, options in script_options(script, arguments, by_module).items():
            given.setdefault(name, set()).update(options)
    assert set(given) == SCRIPTS and all(given.values()), given
    assert set(FORWARDS.values()) <= set(by_module)
    for script in SCRIPTS:
        defined |= declared(script)
    assert set(OPTION.findall(runbook())) <= defined | EXTERNAL


def test_the_session_ends_at_the_freeze_check():
    """The stdio exchange builds, gates and checks the freeze, and plans nothing."""
    (exchange,) = re.findall(r"```jsonc\n(.*?)\n```", runbook(), re.DOTALL)
    called = re.findall(r'"name":"(kintsugi_[a-z_]+)"', exchange)
    assert set(called) <= {tool["name"] for tool in TOOLS}
    assert "kintsugi_build_library" in called and called[-1] == "kintsugi_freeze_check"
    step = runbook("Step 5.")
    assert not AFTER_SESSION & set(
        re.findall(r"kintsugi_[a-z_]+", step[: step.index("\n## Step 6.")])
    )


def test_the_runbook_states_the_limits_of_a_results_directory():
    text = " ".join(runbook("Step 10.").split())
    assert f"at most {evaluation.MAX_RESULT_FILES} files" in text
    assert f"{evaluation.MAX_RESULT_BYTES >> 20} MiB in total" in text


def _finished_job(tmp_path, monkeypatch, bench_help):
    """``(out, values, bar)``: a fake frozen job whose server has exited, the value of each
    placeholder the runbook's later commands use, and the bar the runbook shows.
    ``bench_help`` is the capture ``bench-help.txt`` holds."""
    monkeypatch.setattr(evaluation, "scorer_identity", lambda: fakes.SCORER_MODULE)
    monkeypatch.setattr(evaluation, "predict", _replay())
    # Production has no replay of the baseline's dispatch yet (step 11 says so); the fake one
    # lets the record reach ``complete``.
    monkeypatch.setattr(evaluation, "predict_baseline", fakes.baseline_replay)
    with fakes.session(tmp_path):  # the server's session ends before any step below runs
        _, _, out = _traced_job(tmp_path, monkeypatch, labels=(LABEL,))
    # The fake gate lacks the fields the coverage command prints besides the verdict.
    gate, printed_only = coverage.report, {"candidates": 0, "notes": [], "incomplete": []}
    monkeypatch.setattr(
        coverage, "report", lambda *args, **kw: {**printed_only, **gate(*args, **kw)}
    )
    dataset = tmp_path / "denied" / "suite.csv"
    dataset.parent.mkdir()
    dataset.write_text("m,n,k\n1,2,3\n")
    (bar,) = re.findall(r"```json\n(.*?)\n```", runbook(), re.DOTALL)
    files = {
        "methodology.json": json.dumps(methodology()),
        "bar.json": bar,
        "bench-help.txt": bench_help,
    }
    for name, content in files.items():
        (tmp_path / name).write_text(content)
    values = {name: str(tmp_path / name) for name in (*files, "report.json")}
    values.update(
        {
            "<out_dir>": str(out),
            "ARCH": fakes.load(out / "zero-shot-job.json")["arch"],
            "TRACE": _trace(out, label=LABEL),
            "<server cwd>": str(tmp_path),
            "<dataset>": str(dataset),
        }
    )
    return out, values, bar


def _filled(written, values):
    """A runbook command line with its placeholders replaced."""
    for placeholder, value in values.items():
        written = written.replace(placeholder, value)
    assert not re.search(r"<[^>]*>", written), written
    return written


def _named(module, written):
    return " ".join([module.rpartition(".")[2], *re.findall(r"^[a-z]+\b", written)])


# The conditions the README says the default leaves unstated ("Evaluation methodology").
UNSTATED = {
    "alpha_host_scalar",
    "padded_leading_dimensions",
    "padded_batch_strides",
    "workspace",
    "bias",
}


@needs_generator  # the default names the bench's types from TensileLite's table
def test_the_runbook_plans_with_the_default_methodology_as_written(tmp_path, monkeypatch, capsys):
    """Step 9 exactly as the runbook gives it, with no option added: the plan is made with
    the default methodology, for hipblaslt-bench, checked against a capture of its help."""
    from .test_methodology import BENCH_HELP  # the capture of hipblaslt-bench --help

    out, values, bar = _finished_job(tmp_path, monkeypatch, BENCH_HELP)
    step = commands("Step 9.")[:3]
    assert [_named(*command) for command in step] == [
        "evaluation methodology",
        "challenge",
        "evaluation plan",
    ]
    printed = {}
    for module, written in step:
        assert "--methodology" not in written and "--overrides" not in written, written
        assert entry(module)(shlex.split(_filled(written, values))) == 0, capsys.readouterr()
        printed[_named(module, written)] = capsys.readouterr().out
    shown = json.loads(printed["evaluation methodology"])
    assert shown["source"] == "built-in default" and shown["overridden"] == []
    plan = fakes.load(out / "evaluation/plan.json")
    record = plan["methodology"]
    assert record["source"] == "built-in default" and record["overridden"] == []
    assert record["document"] == methodology_module.default() == shown["document"]
    assert plan["flags_validated"] is True
    assert plan["dataset"]["isolation"] == "proven" and plan["gates"]["document"] == json.loads(bar)
    # The default leaves a few run-time conditions unstated, as the step says: the plan is
    # diagnostic, and the command prints each reason.
    reasons = plan["diagnostic_reasons"]
    assert plan["label"] == "diagnostic" and reasons
    assert all(reason.startswith("methodology: ") for reason in reasons), reasons
    named = {reason.split(": ")[1] for reason in reasons}
    always = {"alpha_host_scalar", "padded_leading_dimensions", "padded_batch_strides"}
    assert always <= named <= UNSTATED, reasons
    lines = printed["evaluation plan"].splitlines()
    assert lines[0] == f"diagnostic plan: {len(plan['steps']['timing'])} timing entries"
    assert lines[1] == "methodology: built-in default"
    assert lines[2:-1] == [f"diagnostic: {reason}" for reason in reasons]
    assert re.fullmatch(r"plan_sha256 [0-9a-f]{64}", lines[-1])


def test_the_runbook_finishes_as_written(tmp_path, monkeypatch, capsys):
    """Every command of steps 6 to 11 as the runbook gives it, after the server has exited:
    the offline gate, the trace review, the freeze check, one plan with the bar the runbook
    shows and a dataset the session was denied, the record and the promotion check."""
    out, values, bar = _finished_job(tmp_path, monkeypatch, HELP)
    ran = []
    for module, written in commands("Step 6."):
        name = _named(module, written)
        if name in ("evaluation record", "promotion"):
            assert "--plan-sha256 <plan_sha256>" in written, written
        if name == "promotion":
            assert "--ingest-sha256 <ingest_sha256>" in written, written
        if "<results dir>" in written and "<results dir>" not in values:
            # Step 10, the GPU run: one result row per planned step, as arrays in three files.
            values["<results dir>"] = _write(out, _rows(out, values["<plan_sha256>"]), files=3)
        arguments = _filled(written, values)
        if name == "evaluation plan":
            # The runbook plans with the default methodology, which is for hipblaslt-bench
            # (test_the_runbook_plans_with_the_default_methodology_as_written). The fake job
            # has a fake bench: its methodology replaces the default, as step 9 says.
            arguments += f" --methodology {values['methodology.json']}"
            planned = (module, arguments)
        assert not re.search(r"<[^>]*>", arguments), arguments
        status = entry(module)(shlex.split(arguments))
        printed = capsys.readouterr()
        assert status == 0, (module, arguments, printed)
        if name == "coverage":  # a gate of the job, not a probe of the architecture
            assert "--job" in written and fakes.load(values["report.json"])["kind"] == "gate"
        if name == "evaluation plan":
            values["<plan_sha256>"] = re.search(r"^plan_sha256 ([0-9a-f]{64})$", printed.out, re.M)[
                1
            ]
            # The plan is published once: the same command again, before any result, is refused.
            assert entry(module)(shlex.split(arguments)) == 1
            assert "a plan exists for this freeze" in capsys.readouterr().err
        if name == "evaluation record":
            values["<ingest_sha256>"] = re.search(
                r"ingest_sha256 ([0-9a-f]{64})$", printed.out, re.M
            )[1]
            # With results recorded, the plan command is refused for that reason.
            assert entry(planned[0])(shlex.split(planned[1])) == 1
            assert "results exist" in capsys.readouterr().err
        ran.append(name)
    assert ran == [
        "coverage",
        "attest",
        "freeze verify",
        "evaluation methodology",
        "challenge",
        "evaluation plan",
        "evaluation record",
        "promotion",
    ]
    plan = fakes.load(out / "evaluation/plan.json")
    assert plan["label"] == "promotion" and plan["flags_validated"] is True
    assert plan["dataset"]["isolation"] == "proven" and plan["gates"]["document"] == json.loads(bar)
    results = fakes.load(out / "evaluation/results.json")
    assert results["status"] == "complete" and results["bar"]["passes"] is True
