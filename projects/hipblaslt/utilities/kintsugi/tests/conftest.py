# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Shared test setup: the operand budget of zero-shot sizes, and the browser of page tests.

Every test runs with a recorded operand budget (``operand_budget``) and with no MX case on
the made-up architecture ``gfxX`` (``synthetic_target_has_no_mx_cases``).

Resolve the browser the optional page tests launch.

``KINTSUGI_CHROMIUM`` names a Chromium executable, or is exactly ``1`` to ask for the
browser Playwright installed: its Chromium if present, else its headless shell. The
browser tests stay skipped while the variable is unset. A named executable that does not
exist is an error, never replaced by another browser. Nothing is resolved, and the
browser variable is never changed, until a browser test asks for the executable.
"""

import functools
import os
from pathlib import Path

import pytest

VARIABLE = "KINTSUGI_CHROMIUM"
AUTOMATIC = "1"


@pytest.fixture(autouse=True)
def operand_budget(monkeypatch):
    """Record a 16 GiB operand budget for the test.

    Zero-shot synthesis assumes no device memory (``shapes.domain``), and the scorer the tests
    run with reports none, so a test that synthesizes needs the recorded setting.
    """
    from kintsugi.advisor.zeroshot import shapes

    monkeypatch.setenv(shapes.MEMORY_SETTING, str(16 << 30))


@pytest.fixture(autouse=True)
def synthetic_target_has_no_mx_cases(monkeypatch):
    """gfxX is a made-up architecture: the coverage gate has no MX case of it to probe."""
    from kintsugi.advisor.zeroshot import coverage

    monkeypatch.setitem(coverage._MX, "gfxX", {})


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
