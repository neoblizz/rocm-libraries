# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Mark each test with what it needs beyond Python, and resolve the optional browser.

``generator``, ``origami``, ``browser`` and ``shipped_logic`` mark the tests that skip without
rocisa, ``origami-score``, a browser or the shipped logic tree. They are derived from those
skips (see ``prerequisites`` in the TensileLite half's tests), so ``-m "not generator"``
selects what runs without the generator. ``KINTSUGI_TEST_NO_SKIP=1`` fails a selected test
that skips for one of them.

``KINTSUGI_CHROMIUM`` names a Chromium executable, or is exactly ``1`` to ask for the
browser Playwright installed: its Chromium if present, else its headless shell. The
browser tests stay skipped while the variable is unset. A named executable that does not
exist is an error, never replaced by another browser. Nothing is resolved, and the
environment is never changed, until a browser test asks for the executable.
"""

import functools
import os
from pathlib import Path

import pytest
from tensilelite.Kintsugi.tests import prerequisites

VARIABLE = "KINTSUGI_CHROMIUM"
AUTOMATIC = "1"
# Tests that run the generator without a skip of their own, as the start and the end of
# "file::test". They take the marker, and skip without rocisa, here.
UNGATED = (
    ("test_always_on.py::test_mcp_build_passes_server_and_call_settings_to_the_driver", ""),
    ("test_space_config.py::test_unclear_requests_are_usage_errors[", "-no 9]"),
    (
        "test_space_evidence.py"
        "::test_influence_edges_cover_the_launch_couplings_of_the_runtime_graph",
        "",
    ),
    ("test_zeroshot.py::test_mac_thread_tiles_must_be_multiples_of_the_vector_width", ""),
)


def pytest_configure(config):
    prerequisites.register(config)
    prerequisites.hide_unbuilt_rocisa()


def pytest_collection_modifyitems(items):
    here = Path(__file__).parent
    prerequisites.mark(items, here)
    available = prerequisites.generator_available()
    for item in items:
        name = f"{item.path.name}::{item.name}"
        if item.path.parent == here and any(
            name.startswith(start) and name.endswith(end) for start, end in UNGATED
        ):
            item.add_marker("generator")
            if not available:
                item.add_marker(pytest.mark.skip(reason="requires the TensileLite rocisa module"))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport():
    outcome = yield
    prerequisites.require(outcome.get_result())


def _playwright_executable() -> str:
    """Where Playwright's own Chromium would be. Skips when Playwright is not installed."""
    sync_api = pytest.importorskip("playwright.sync_api", reason="Playwright is not installed")
    with sync_api.sync_playwright() as playwright:
        return playwright.chromium.executable_path


def installed(locate=_playwright_executable) -> str | None:
    """The Chromium Playwright installed, or its headless shell, if either exists."""
    chromium = Path(locate())
    if chromium.is_file():
        return str(chromium)
    # <cache>/chromium-<revision>/chrome-<platform>/chrome beside
    # <cache>/chromium_headless_shell-<revision>/chrome-headless-shell-<platform>/chrome-headless-shell
    build = chromium.parent.parent.name.replace("chromium-", "chromium_headless_shell-", 1)
    platform = chromium.parent.name.replace("chrome-", "chrome-headless-shell-", 1)
    shell = chromium.parents[2] / build / platform / "chrome-headless-shell"
    return str(shell) if shell.is_file() else None


def resolve(value: str | None, find=installed) -> str:
    """The executable a browser test launches for a value of ``KINTSUGI_CHROMIUM``.

    Unset skips the test. ``1`` uses Playwright's browser, and skips when there is none.
    Any other value is a path, and a path that names no file fails the test.
    """
    if not value:
        pytest.skip(f"optional browser test: set {VARIABLE}")
    if value == AUTOMATIC:
        found = find()
        if found is None:
            pytest.skip(f"{VARIABLE}=1, and Playwright installed no Chromium")
        return found
    if not Path(value).is_file():
        pytest.fail(f"{VARIABLE}={value!r} names no executable file", pytrace=False)
    return value


@functools.cache
def _resolved(value: str) -> str:
    return resolve(value)


def chromium_executable() -> str:
    """The browser for this run, resolved once, on the first browser test that asks."""
    value = os.environ.get(VARIABLE)
    if not value:
        pytest.skip(f"optional browser test: set {VARIABLE}")
    pytest.importorskip("playwright.sync_api", reason="Playwright is not installed")
    return _resolved(value)
