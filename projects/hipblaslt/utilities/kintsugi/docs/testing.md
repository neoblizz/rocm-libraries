# Testing

This page shows how to run the two Kintsugi test suites, what the markers mean and how a run is
kept from passing by skipping. It is for anyone who changes Kintsugi.

Kintsugi has a utility suite in `utilities/kintsugi/tests` and a planner suite in
`tensilelite/tensilelite/Kintsugi/tests`. Both run on the CPU. No test needs a GPU.

## Run a suite with pytest

Run the utility suite from `projects/hipblaslt/utilities`, with `../tensilelite` on `PYTHONPATH`
or both packages [installed](getting-started.md#install).

```sh
cd projects/hipblaslt/utilities
PYTHONPATH="$PWD/../tensilelite${PYTHONPATH:+:$PYTHONPATH}" python3 -m pytest -q kintsugi/tests
```

The assignment keeps what `PYTHONPATH` already holds, such as a built `rocisa`.

Run the planner suite from `projects/hipblaslt/tensilelite`.

```sh
cd projects/hipblaslt/tensilelite
python3 -m pytest -q tensilelite/Kintsugi/tests
```

Start the utility suite from `utilities`, not from the `kintsugi` directory. That directory
holds a `queue.py`, which Python would import in place of the standard module. pytest's root is
the `kintsugi` directory, so the node ID of a utility test starts with `tests/`. Use that form
when you deselect a test by its ID.

Report the skip count with the result. A test that needs more than Python skips without its
prerequisite.

## Prerequisites and markers

The generator tests need TensileLite's Python requirements, a built `rocisa` and the ROCm
compiler. The zero-shot tests also need NumPy and SciPy. A test that needs more than Python
carries a marker, in both suites.

| Marker | The test needs |
| --- | --- |
| `generator` | The TensileLite generator, which needs a built `rocisa` |
| `origami` | `origami-score`, the command line of Origami's edit scorer. The scorer is a separate Origami change that Kintsugi depends on |
| `rocm_origami` | The `origami` Python package (rocm-origami), which the planner's automatic split reads. The package must have `hardware_t.get_simds_per_cu`, which a separate change to it adds. Kintsugi depends on that change |
| `browser` | Chromium and Playwright, named by `KINTSUGI_CHROMIUM` |
| `docs` | Sphinx, to build the generated reference |
| `shipped_logic` | The shipped logic tree of a checkout |
| `gpu` | A GPU. No Kintsugi test carries this marker |

Three more markers describe cost.

| Marker | Meaning |
| --- | --- |
| `slow` | A case that takes at least 30 seconds on the reference CPU. A parametrized test can carry the mark for its whole family |
| `timing` | A wall-clock limit, measured serially and without tracing |
| `resource` | A memory or process limit that tracing would disturb |

This command runs what needs only Python and a checkout. Run it from
`projects/hipblaslt/utilities`, like the first command.

```sh
PYTHONPATH="$PWD/../tensilelite${PYTHONPATH:+:$PYTHONPATH}" python3 -m pytest -q kintsugi/tests \
  -m "not generator and not origami and not rocm_origami and not browser and not docs"
```

Without a built `rocisa` both suites still collect. A test module that imports the generator is
then one skipped test.

With the generator and `origami-score` present, the tests that start the second interpreter of
MCP mode `gpu` run. They fail before Python 3.11, which is the first version to accept `-P`.

## Run both suites with the runner

From `projects/hipblaslt`, [`scripts/run-tests.sh`](../scripts/run-tests.sh) runs both suites in
the environment of [`scripts/test-env.sh`](../scripts/test-env.sh). That environment puts both
trees on `PYTHONPATH` and shows no GPU to the runtimes. The runner prints, per suite, the
result, each failure and why tests were skipped. Pass `tensilelite` or `utility` to run one
suite.

```sh
utilities/kintsugi/scripts/run-tests.sh --fast
utilities/kintsugi/scripts/run-tests.sh tensilelite -- -k parity
utilities/kintsugi/scripts/run-tests.sh --coverage
```

The first command runs the fast tests, the second a focused planner selection and the third the
complete coverage check.

Without options, the runner executes each test once, in three groups. It runs the `timing` and
`resource` tests first, serially and without tracing. Then it runs the `slow` tests, and then
the rest, which is the fast group. Select one group with `--timing`, `--slow` or `--fast`. A
plain pytest selection after `--` runs once. With a group flag, the runner intersects a pytest
`-m` expression with that group.

`test-env.sh` reads three variables. `KINTSUGI_ROCISA` names a directory that holds a built
`rocisa` package, for when `rocisa` is not installed. `KINTSUGI_SCORER` names the
`origami-score` executable. `KINTSUGI_CHROMIUM` names a Chromium executable, or is `1` for
Playwright's own.

### Workers and time limits

Install the utility's `test` extra for pytest-cov and parallel workers. With pytest-xdist the
runner uses up to eight workers within the CPU allocation. Set `KINTSUGI_TEST_WORKERS` to
override the count, or to `1` for a serial run.

The runner distributes slow utility tests individually, with or without coverage, so library
builds run in parallel. It also distributes fast utility tests individually, except under
coverage. Under coverage, each fast utility file runs on one worker to reuse expensive module
fixtures. Planner tests always run by file.

`KINTSUGI_TEST_TIMEOUT` sets a time limit in seconds per suite, shared across its groups. A
focused pytest selection and `--timing` default to 1,800 seconds. The other runs allow for real
library builds and default to 7,200 seconds, or 21,600 under coverage.

## Keep a run from passing by skipping

A run that deselects what the machine lacks can still pass for the wrong reason. A selected
test can skip for a prerequisite that the machine was meant to have, and a whole group of tests
can drop out of the selection. Two variables turn each of these into a failure.

`KINTSUGI_TEST_NO_SKIP=1` fails a selected test that skips for a known prerequisite. The known
prerequisites are those of the first marker table. A skip for any other reason still passes.
`all` fails on every skip, for a host that provides every prerequisite, user and mount
namespaces included.

`KINTSUGI_TEST_REQUIRE=generator,shipped_logic` stops a run whose selection holds no test of a
named marker.

## Check coverage

`--coverage` measures Python in both trees, subprocesses and the launcher included. It omits the
tests themselves. Each run starts with an empty coverage database. The full check requires more
than 95% of executable lines and more than 95% of branch exits, before rounding.

Coverage turns `KINTSUGI_TEST_NO_SKIP` on by default, so a full coverage run needs the
prerequisite of every marker that a test carries. The
[first marker table](#prerequisites-and-markers) lists them. The run also needs Python 3.11 or
later, for the tests that start the second interpreter of MCP mode `gpu`.

The timing and resource checks keep their limits and run outside the profiler. Ask for one
suite, `--fast --coverage` or `--slow --coverage` to get a partial report. Each requested group
must select at least one test, also when you pass a further pytest filter. Set
`KINTSUGI_COVERAGE_JSON` to save the report to a file.

## How a test gets its markers

Tests declare `slow`, `timing` and `resource` directly. They can also declare their
prerequisites.
[`prerequisites.py`](../../../tensilelite/tensilelite/Kintsugi/tests/prerequisites.py) gives a
test the marker of every skip it can reach. It looks at the test's `skip` and `skipif` marks, at
the top of its module, and in the source of the test, its fixtures and the functions of the test
directory they call by name.

Two tables in the `conftest.py` files cover what that cannot see. `UNGATED` names the tests that
use a prerequisite without skipping for it. `SPARED` names the cases of a parametrized test that
need less than the others.

A module that skips as a whole, as a generator module does without `rocisa`, is collected as one
test named `import`, with the module's markers. A `rocisa` that is installed but fails to import
is an error, not a skip.

## Runtime tests of the overlay

The hipBLASLt runtime applies an overlay, and its side is tested in C++ by the test suites
`TuningStore` and `OverlayTuningStore`. A client build compiles them into `hipblaslt-test`. A
build without clients builds them alone, without a device, when it is configured with
`-DHIPBLASLT_BUILD_TUNING_STORE_TESTS=ON`.

## Continuous integration

The [Component CI lane](../../../../../.github/workflows/component-ci-kintsugi.yml) for
Kintsugi is the only lane that runs the two suites, and the only place where their coverage is
measured. It starts for a change to either Kintsugi tree, the Python sources of TensileLite's
generator outside `Tests`, the rocisa package, or the headers and sources of TensileLite's
host library (`tensilelite/include/Tensile` and `tensilelite/src`). It runs
the Python-only selection in one job. Its generator jobs build `rocisa` and
`origami-score` and install the other prerequisites. An ordinary run has a fast job and a slow
job, and the fast job checks the timing and memory limits first. A manual Component CI run has
one coverage job in their place, which checks coverage for both suites.

A generator job needs two things that are separate Origami changes, on which Kintsugi depends.
The first is `origami-score`, from Origami's edit scorer. The second is the member of the
`origami` package that the marker table names. A job that lacks either one runs the tests that
do not need it and then fails. On a manual run such a job runs the timing, fast and slow steps
in place of the coverage check.

The lane sets `KINTSUGI_TEST_NO_SKIP=1`. Each run of the runner in the lane also names, with
`KINTSUGI_TEST_REQUIRE`, the markers it must select at least one test of. In a job that has the
scorer, the fast run and the slow run of the utility suite must each select a test marked
`origami`. In a job that has the package member, the fast run of the planner suite must select
a test marked `rocm_origami`.

## Zero-shot jobs in real processes

[`tests/parallel_harness.py`](../tests/parallel_harness.py) runs a zero-shot job in real spawned
processes with a stub generator. The stub is an `Oracle` whose derivations follow fixed rules,
and it can derive in helper processes. The module compares two runs on everything except times,
solution UIDs and the hashes over them. The tests use it across worker and helper counts, with
failures injected.

## Related pages

- [Getting started](getting-started.md) lists the Python versions and packages the tests need.
- The [build runbook](zero-shot/runbook.md) holds commands that the docs tests run as written.
- [API reference](api-reference.md) shows how to build the generated reference, which the docs
  tests check.
- [Planner overview](planner/overview.md) describes the planner half.
