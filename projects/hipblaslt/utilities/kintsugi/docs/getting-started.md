# Getting started

This page lists what each Kintsugi command needs, shows how to run Kintsugi from a checkout or
from an install, and walks through a first run. It is for anyone who has not run Kintsugi yet.

## What each command needs

Most commands run on the CPU. Only a real measurement needs a GPU.

| Needs | Commands |
| --- | --- |
| Python alone | `prioritize`, `export` and `benchmark --dry-run`. Also `graph` and `visualize` without `--logic` |
| TensileLite, `rocisa` and a ROCm compiler | `candidates`, `run`, `structure`, `patch` and `space`. Also `graph` and `visualize` with `--logic`, to replay the compile-time tier |
| `origami-score` | `predict` and `run`. Also the forecasts of `structure`, which `--no-forecast` skips |
| Origami's Python package, `origami` | `candidates` and `run`, for a kernel that stores an automatic `GlobalSplitU`. Without the package such a row is listed as unresolved |
| An idle GPU and `hipblaslt-bench` | `benchmark` and `run` without `--dry-run` or `--fixture`. Also MCP mode `gpu` |

`origami-score` is the command line of Origami's `edit_delta` scorer, in
`shared/origami/edit_delta`. The scorer is a separate Origami change that Kintsugi depends on.
With the scorer in the tree, the [Origami guide](../../../../../shared/origami/README.md)
describes how to build `origami-score`, in its section on the optional edit scorer. Kintsugi
finds the executable on `PATH`, or where `KINTSUGI_SCORER` points.

[Launch planner](planner/launch-planner.md#install-origamis-python-package) shows how to install
Origami's Python package. The planner needs a package that has `hardware_t.get_simds_per_cu`. A
separate change to the package adds that member, and Kintsugi depends on it. With an older
package the row of an automatic split is listed as unresolved.

The Python version and the packages depend on what you run.

| For | Python, at least | Python packages | Source tree |
| --- | --- | --- | --- |
| The commands on this page, and MCP modes `analytical` and `library` | 3.10 | PyYAML to read a logic file, and TensileLite's requirements to run the generator | The MCP server reads the checkout's logic tree unless `--logic-root` names another |
| A zero-shot library build (`--no-existing-logic`) and the evaluation tools | 3.10 | The `zeroshot` extra, which is NumPy and SciPy 1.9 or later | A Git checkout of this package, as a source tree or an editable install. The job records its commit. From a copy without Git, such as the benchmarks package or a wheel, the verdict stays `checks_failed` |
| MCP mode `gpu` | 3.11 | As the first row | Edits are measured in a second interpreter started with `-P` |
| `python3 -P -m kintsugi.mcp` | 3.11 | | `hipblaslt-kintsugi mcp` needs no `-P` |
| The tests | 3.10, and 3.11 for the tests that start that second interpreter | The `test` extra. The `browser` extra adds Playwright for the page tests | Those tests run only with the generator and `origami-score`, so a run with every prerequisite needs 3.11 |

## Run from a checkout

Kintsugi runs from the source tree with the TensileLite directory on `PYTHONPATH`. Nothing is
installed.

```sh
cd projects/hipblaslt/utilities
export PYTHONPATH="$PWD/../tensilelite${PYTHONPATH:+:$PYTHONPATH}"
python3 -m kintsugi --help
```

Start `python3 -m kintsugi` from `utilities`, not from the `kintsugi` directory. That directory
holds a `queue.py`, which Python would import in place of the standard module.

## Install

[`pyproject.toml`](../pyproject.toml) describes this directory as the Python distribution
`hipblaslt-kintsugi`, with the import name `kintsugi`. An editable install takes the place of
`PYTHONPATH` and adds the `hipblaslt-kintsugi` command. Run it from the repository root.

```sh
python3 -m pip install -e projects/hipblaslt/utilities/kintsugi   # or kintsugi[zeroshot], kintsugi[test]
python3 -m pip install -e projects/hipblaslt/tensilelite
```

TensileLite and `rocisa` are on no package index, so the distribution does not declare them.
Install TensileLite from the same checkout, as above. Install `rocisa` with `invoke rocisa`, as
[TensileLite's guide](../../../tensilelite/README.md) describes, or keep both on `PYTHONPATH`.

The CMake install of hipBLASLt does not read `pyproject.toml`. It installs the
`hipblaslt-kintsugi` launcher and the package with its benchmarks component.

## Render the bundled example

This first run needs no GPU, compiler or installed Python package. From `utilities`, with
`PYTHONPATH` set as above, render the example report that ships with the tests.

```sh
python3 -m kintsugi visualize --report kintsugi/tests/fixtures/viz/example.json --output example.html
python3 -m kintsugi graph --report kintsugi/tests/fixtures/viz/example.json --output example.json
```

Open `example.html` in a browser, or read the same graph from `example.json`. The page is the
[optimization graph](optimization-graph.md) of the report.

## Plan a real logic file

Planning a shipped logic file runs on the CPU. It needs PyYAML, the in-tree `rocisa` module on
`PYTHONPATH`, a ROCm compiler and `origami-score`. `invoke build` builds `rocisa` under
`build/release/tensilelite/rocisa`. Then, in the same directory, run these commands.

```sh
root=../library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
logic=$root/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml
python3 -m kintsugi run --logic "$logic" --dry-run --output preview.json --html preview.html
python3 -m kintsugi space export --logic "$logic" --output space.html
```

`run` prints a summary line of this form.

```text
4 candidates, 3 queued; 3 fixture previews: 3 wins, 0 losses, 0 unresolved, 0 skipped, 0 errors; 0 overlay rows
```

`preview.html` is the optimization graph of the planned edits. It shows forecasts and example
timings from [`fixtures/mock_timings.json`](../fixtures/mock_timings.json), beside every
structural value TensileLite accepts or refuses. `space.html` is the
[parameter space](parameter-space.md) of the same file.

A preview never produces an overlay. The timings of a dry run are fixture values, so the wins it
counts are examples of the report format, not measurements.

The other pages use `$logic` as set here.

## Related pages

- [Overview](overview.md) describes the parts of Kintsugi and how they fit.
- [Runtime edits](runtime-edits.md) shows how to measure an edit on a GPU and export an overlay.
- [Structural edits](structural-edits.md) shows how to check an edit with the generator and
  write a patch.
- [MCP server](mcp-server.md) shows how to register the server with an agent.
- [Testing](testing.md) shows how to run the test suites.
