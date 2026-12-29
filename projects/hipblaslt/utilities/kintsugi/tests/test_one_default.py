# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""One default GPU evaluation methodology: no module states a value of its own for an input
the default document holds, and the client's default request is read from the client."""

import argparse
import json
import re
from pathlib import Path

import pytest
from kintsugi import bench_runner
from kintsugi.advisor import gpu
from kintsugi.advisor.zeroshot import conditions, methodology

from .test_conditions import REAL_TEXT, _patched

PACKAGE = Path(__file__).resolve().parents[1]
DEFAULT = methodology.default()
SHIPPED = {
    name: entry["parameters"]
    for name, entry in DEFAULT["conditions"].items()
    if "parameters" in entry
}
# A size in bytes written as code: a shift, or a product by 1024 (128 << 20, 256 * 1024 * 1024).
SIZE = re.compile(r"\d+\s*<<\s*[23]\d\b|\d+(?:\s*\*\s*1024){2,}")
# The defaults of --workspace and --alpha, as the client's option table writes them.
WORKSPACE = "tuningEnv && tuningMaxWorkSpace ? atoi(tuningMaxWorkSpace) : 128 * 1024 * 1024"
ALPHA = "value<double>(&arg.alpha)->default_value(1.0)"


@pytest.fixture(autouse=True)
def _fresh_sources():
    conditions.clear_cache()
    yield
    conditions.clear_cache()


def _client(monkeypatch, old, new):
    """Serve the client's option table with ``old``, which it holds once, replaced."""
    assert REAL_TEXT("bench").count(old) == 1, old
    _patched(monkeypatch, {"bench": lambda text: text.replace(old, new)})


def _known():
    return {found.setting or found.name: found for found in conditions.conditions()}


def test_the_default_document_is_the_one_home_of_each_parameter():
    assert SHIPPED == {
        "padded_leading_dimensions": {"padding": 0},
        "padded_batch_strides": {"padding": 0},
        "alpha_host_scalar": {"alpha": 1},
        "workspace": {"workspace_bytes": 134217728},
    }
    for name, parameters in SHIPPED.items():
        for key, value in parameters.items():
            assert methodology.default_parameter(name, key) == value
    with pytest.raises(KeyError):
        methodology.default_parameter("workspace", "padding")
    with pytest.raises(KeyError):
        methodology.default_parameter("beta", "beta")  # a condition without a parameter


def test_a_tuning_run_takes_the_workspace_of_the_default_methodology():
    parser = argparse.ArgumentParser()
    bench_runner.add_arguments(parser)
    shipped = SHIPPED["workspace"]["workspace_bytes"]
    assert parser.parse_args([]).workspace == shipped
    assert f"default: {shipped}" in parser.format_help()
    # a request's own value is the only other one
    assert parser.parse_args(["--workspace", "268435456"]).workspace == 268435456


def test_the_sweep_takes_the_workspace_of_the_default_methodology(monkeypatch):
    commands = []

    def run(command, **_):
        commands.append(command)
        return 0, b"", b""

    monkeypatch.setattr(gpu, "run", run)
    monkeypatch.setattr(gpu, "problem_arguments", lambda *_: ["-m", "8"])
    size = {"m": 8, "n": 8, "k": 8, "batch": 1}
    gpu.sweep("bench", {}, None, size, arch="gfx942")
    gpu.sweep("bench", {}, None, size, arch="gfx942", workspace=4096)
    stated = [command[command.index("--workspace") + 1] for command in commands]
    assert stated == [str(SHIPPED["workspace"]["workspace_bytes"]), "4096"]


def test_no_module_that_builds_a_bench_command_states_a_workspace_size():
    for name in ("bench_runner.py", "launch.py", "binding.py", "advisor/gpu.py"):
        found = SIZE.search((PACKAGE / name).read_text())
        assert not found, (name, found[0])
    # the catalog holds no copy of the client's default request either
    assert "BASE = " not in (PACKAGE / "advisor/zeroshot/conditions.py").read_text()
    # what the pattern finds: the two sizes that were written before, and no small number
    assert SIZE.search("workspace=256 << 20") and SIZE.search("default=256 * 1024 * 1024")
    assert SIZE.search("128 << 20") and not SIZE.search("1 << 3")
    assert not SIZE.search("4 * 1024")


def test_the_clients_default_request_is_read_from_its_option_table(monkeypatch):
    options = conditions.bench_options()
    assert options["alpha"]["default"] == 1.0 and options["alpha"]["expression"] is None
    assert options["workspace"]["default"] is None
    assert options["workspace"]["expression"] == WORKSPACE
    assert conditions.client_defaults() == {"padding": 0, "alpha": 1, "workspace_bytes": 128 << 20}
    assert type(conditions.client_defaults()["alpha"]) is int
    assert conditions.BASE == conditions.client_defaults()
    conditions.BASE["alpha"] = 7  # a copy: the catalog's own values stay
    assert conditions.BASE["alpha"] == 1
    with pytest.raises(AttributeError):
        conditions.NO_SUCH_NAME
    # the values follow the client: another product, a literal, another alpha
    _client(monkeypatch, ": 128 * 1024 * 1024)", ": 64 * 1024)")
    assert conditions.BASE["workspace_bytes"] == 64 * 1024
    _client(monkeypatch, f"default_value({WORKSPACE})", "default_value(4096)")
    assert conditions.BASE["workspace_bytes"] == 4096
    _client(monkeypatch, ALPHA, ALPHA.replace("1.0", "2.5"))
    assert conditions.BASE == {"padding": 0, "alpha": 2.5, "workspace_bytes": 128 << 20}


@pytest.mark.parametrize(
    "old, new, problem",
    [
        (": 128 * 1024 * 1024)", ": defaultWorkspace)", "the default of --workspace changed"),
        ("tuningEnv && tuningMaxWorkSpace ?", "tuningMaxWorkSpace ?", "of --workspace changed"),
        (": 128 * 1024 * 1024)", ": 128 * 1024 * 1024 + 1)", "of --workspace changed"),
        (f"->default_value({WORKSPACE})", "", "of --workspace changed"),
        ("(&arg.alpha)->default_value(1.0)", "(&arg.alpha)", "--alpha has no numeric default"),
        ("(&arg.alpha)->default_value(1.0)", "(&arg.alpha)->default_value(one)", "--alpha has"),
    ],
)
def test_a_client_default_written_another_way_is_refused(monkeypatch, old, new, problem):
    _client(monkeypatch, old, new)
    with pytest.raises(conditions.CatalogError, match=re.escape(problem)):
        conditions.client_defaults()
    with pytest.raises(conditions.CatalogError, match=re.escape(problem)):
        conditions.BASE
    # the plan's question has no answer then: it is not read as left to the base cases
    known = _known()
    with pytest.raises(conditions.CatalogError, match=re.escape(problem)):
        conditions.left_to_base(known["workspace"], DEFAULT["conditions"]["workspace"])


def test_a_condition_is_left_to_the_base_cases_by_the_clients_default_alone(monkeypatch):
    """The shipped value is left to the base cases because it is the client's default
    request, not because it is the shipped one: with another client default it is timed."""
    stated = DEFAULT["conditions"]
    known = _known()
    for name in SHIPPED:
        assert conditions.left_to_base(known[name], stated[name])
    _client(monkeypatch, ": 128 * 1024 * 1024)", ": 64 * 1024 * 1024)")
    known = _known()
    assert conditions.left_to_base(known["workspace"], stated["workspace"]) is None
    moved = {**stated["workspace"], "parameters": {"workspace_bytes": 64 << 20}}
    assert conditions.left_to_base(known["workspace"], moved)
    for name in set(SHIPPED) - {"workspace"}:  # the other parameters are as they were
        assert conditions.left_to_base(known[name], stated[name])
    _client(monkeypatch, ALPHA, ALPHA.replace("1.0", "2.0"))
    known = _known()
    assert conditions.left_to_base(known["alpha_host_scalar"], stated["alpha_host_scalar"]) is None
    moved = {**stated["alpha_host_scalar"], "parameters": {"alpha": 2}}
    assert conditions.left_to_base(known["alpha_host_scalar"], moved)
    assert conditions.left_to_base(known["workspace"], stated["workspace"])  # and back


# --- the guides restate the default: each value they give is the document's ------------------


def _table(text, header):
    """The rows of the table whose header line starts with ``header``, as lists of cells."""
    lines = text[text.index(header) :].splitlines()[2:]
    rows = []
    for line in lines:
        if not line.strip().startswith("|"):
            break
        rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


def _spans(cell):
    return re.findall(r"`([^`]+)`", cell)


def test_the_readme_tables_give_the_values_of_the_default_document():
    guide = (PACKAGE / "README.md").read_text()
    settings = DEFAULT["settings"]
    rows = {_spans(row[0])[0]: row for row in _table(guide, "| Setting | Default | Status |")}
    assert set(rows) == set(settings)
    described = set()
    for name, (_, default, status, _) in rows.items():
        value, spans = settings[name]["value"], _spans(default)
        assert status == settings[name]["status"], name
        if not spans:
            described.add(name)
        elif name == "library_dirs":
            assert spans == [value[side] for side in methodology.SIDES]
        elif isinstance(value, str):
            assert spans == [value], name
        else:
            assert [json.loads(span) for span in spans] == [value], name
            assert type(json.loads(spans[0])) is type(value), name  # false is not 0
    assert described == {"type_names", "load_evidence", "uid_capture"}  # text, not a value
    seen = {}
    for first, default, status, _ in _table(guide, "| Parameter of `conditions` |"):
        for path in _spans(first):
            name, _, key = path.partition(".parameters.")
            assert json.loads(_spans(default)[0]) == SHIPPED[name][key], path
            assert status == DEFAULT["conditions"][name]["status"], path
            seen.setdefault(name, {})[key] = SHIPPED[name][key]
    assert seen == SHIPPED
    # the option of the tuning runs names the same workspace
    size, mib = map(int, re.search(r"Workspace \(default (\d+), (\d+) MiB", guide).groups())
    assert size == SHIPPED["workspace"]["workspace_bytes"] == mib << 20
    assert len(re.findall(r"\(default \d+, \d+ MiB", guide)) == 1


def test_the_design_guide_gives_the_values_of_the_default_document():
    guide = (PACKAGE / "KINTSUGI_ZERO_SHOT.md").read_text()
    section = guide[guide.index("## 7. The default evaluation methodology") :]
    settings = DEFAULT["settings"]
    rows = {row[0]: row[1] for row in _table(section, "| Setting | Default | Evidence |")}
    assert _spans(rows["Initialization"]) == [settings["initialization"]["value"]]
    rotating = f"--rotating {settings['rotating_buffer']['value']}"
    assert _spans(rows["Rotating buffers (data cache)"]) == [rotating]
    flush, timer = settings["icache_flush"], settings["gpu_timer"]
    assert rows["Instruction-cache flush"] == f"off (no `{flush['flag']}`)" and not flush["value"]
    assert rows["Timer"] == f"host (no `{timer['flag']}`)" and not timer["value"]
    assert settings["warmup_iterations"]["value"] == {"iterations_divided_by": 1}
    assert rows["Warm-up"] == "`--cold_iters` = `--iters`"
    rule = settings["iterations"]["value"]
    assert f"{rule['target_ms']} ms" in rows["Timed iterations"]
    assert f"+ {rule['overhead_us']} µs" in rows["Timed iterations"]
    count = settings["condition_sizes"]["value"]
    assert count == 1 and rows["Run-time conditions"].startswith("one fresh size each")
    assert rows["Aggregation"].startswith(settings["aggregation"]["value"])
    # the parameters, in bold in the table of the conditions
    given = {}
    for first, arguments, _ in _table(section, "| Condition entry | Default arguments |"):
        bold = re.search(r"`(\w+)` \*\*(\d+)\*\*", arguments)
        for name in _spans(first) if bold else ():
            given[name] = {bold[1]: int(bold[2])}
    assert given == SHIPPED
