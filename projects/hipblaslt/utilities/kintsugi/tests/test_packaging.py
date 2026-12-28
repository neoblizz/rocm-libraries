# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Compare ``pyproject.toml`` with the package tree, its imports and the CMake install rules."""

import ast
import fnmatch
import re
import sys
from pathlib import Path

from .. import cli

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10, where pytest itself depends on tomli
    import tomli as tomllib

PACKAGE = Path(__file__).resolve().parents[1]
PROJECT = tomllib.loads((PACKAGE / "pyproject.toml").read_text(encoding="utf-8"))
SETUPTOOLS = PROJECT["tool"]["setuptools"]
# Found in this checkout, never on a package index.
CHECKOUT = {"kintsugi", "tensilelite", "rocisa"}
IMPORT_NAMES = {"pyyaml": "yaml"}


def cmake_installed():
    """The files ``cmake --install`` copies from this directory, by the rule's patterns."""
    text = (PACKAGE.parents[1] / "CMakeLists.txt").read_text(encoding="utf-8")
    (rule,) = re.findall(
        r'rocm_install\(\s*DIRECTORY "[^"]*/utilities/kintsugi"(.*?)\)', text, re.DOTALL
    )
    patterns = re.findall(r'PATTERN "([^"]+)"(?! EXCLUDE)', rule)
    excluded = re.findall(r'PATTERN "([^"]+)" EXCLUDE', rule)
    return {
        path.relative_to(PACKAGE).as_posix()
        for path in PACKAGE.rglob("*")
        if path.is_file()
        and any(fnmatch.fnmatch(path.name, pattern) for pattern in patterns)
        and not any(
            fnmatch.fnmatch(part, pattern)
            for part in path.relative_to(PACKAGE).parts
            for pattern in excluded
        )
    }


def test_a_wheel_holds_what_cmake_installs():
    wheel = set()
    for package in SETUPTOOLS["packages"]:
        directory = PACKAGE.joinpath(*package.split(".")[1:])
        for pattern in ["*.py", *SETUPTOOLS["package-data"].get(package, [])]:
            wheel.update(path.relative_to(PACKAGE).as_posix() for path in directory.glob(pattern))
    assert wheel == cmake_installed()


def test_the_script_is_the_launcher():
    assert PROJECT["project"]["scripts"] == {"hipblaslt-kintsugi": "kintsugi.cli:main"}
    assert callable(cli.main) and (PACKAGE / "hipblaslt-kintsugi").is_file()


def requirements(*extras):
    """The import names of the base requirements and of the named extras."""
    project = PROJECT["project"]
    listed = list(project["dependencies"])
    for extra in extras:
        listed += project["optional-dependencies"][extra]
    names = {re.match(r"[A-Za-z0-9_.-]+", requirement).group().lower() for requirement in listed}
    return {IMPORT_NAMES.get(name, name) for name in names}


def imported(paths):
    """Top-level modules the files import that are neither standard nor from this checkout."""
    found = set()
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found.update(alias.name.partition(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and not node.level:
                found.add(node.module.partition(".")[0])
    return found - CHECKOUT - set(sys.stdlib_module_names)


def test_every_import_is_a_stated_requirement():
    """NumPy and SciPy stay inside the zero-shot package, so the base install needs neither."""
    zeroshot = PACKAGE / "advisor" / "zeroshot"
    tests = PACKAGE / "tests"
    modules = [path for path in PACKAGE.rglob("*.py") if tests not in path.parents]
    base = [path for path in modules if zeroshot not in path.parents]
    assert imported(base) <= requirements()
    assert imported(modules) <= requirements("zeroshot")
    assert imported(tests.rglob("*.py")) <= requirements("zeroshot", "test", "browser")
