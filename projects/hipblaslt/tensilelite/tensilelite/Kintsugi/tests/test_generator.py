# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The generator session: its lock, its state and its rejection capture."""

import subprocess
import sys
import threading

import pytest

from ...Common.GlobalParameters import globalParameters
from .. import generator, logic_loader
from ..space import config


def fresh(code):
    """Run ``code`` in a new interpreter, where nothing of the generator is loaded yet."""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def test_the_module_loads_without_the_generator():
    """A process may share the lock without paying for the generator."""
    loaded = fresh(
        "import sys, tensilelite.Kintsugi.generator\n"
        "print(sorted(name for name in sys.modules if name.split('.')[0] in "
        "('tensilelite', 'rocisa')))"
    )
    assert loaded == str(["tensilelite", "tensilelite.Kintsugi", "tensilelite.Kintsugi.generator"])


def test_a_session_restores_the_generator_state_after_an_error():
    before = dict(globalParameters)
    with pytest.raises(RuntimeError, match="the derivation broke"), generator.generator_state():
        globalParameters["CodeObjectVersion"] = "changed inside the session"
        raise RuntimeError("the derivation broke")
    assert dict(globalParameters) == before


def test_an_activation_waits_for_the_holder_of_the_lock():
    """``space.config`` derives under ``LOCK``: whoever holds it keeps activations out."""
    entered = threading.Event()

    def activate():
        with config._isolated():
            entered.set()

    worker = threading.Thread(target=activate, daemon=True)
    with generator.LOCK, generator.LOCK:  # re-entrant for its holder
        worker.start()
        assert not entered.wait(0.5)
    assert entered.wait(60)
    worker.join(60)
    assert not worker.is_alive()


def test_a_session_and_a_toolchain_probe_under_the_lock_take_turns():
    """Sessions and probes do not lock; callers that hold ``LOCK`` around them wait for the
    session that has it, and both finish after it."""
    inside, release, order = threading.Event(), threading.Event(), []

    def first():
        with generator.LOCK, generator.generator_state():
            inside.set()
            assert release.wait(60)
            order.append("first")

    def session():
        with generator.LOCK, generator.generator_state():
            order.append("session")

    def probe():
        with generator.LOCK:
            assembler, capabilities = logic_loader.toolchain("gfx942")
        if assembler is not None and capabilities:
            order.append("probe")

    threads = [threading.Thread(target=target, daemon=True) for target in (first, session, probe)]
    threads[0].start()
    assert inside.wait(60)
    for thread in threads[1:]:
        thread.start()
    for thread in threads[1:]:
        thread.join(0.5)
        assert thread.is_alive()
    release.set()
    for thread in threads:
        thread.join(120)
        assert not thread.is_alive()
    assert order[0] == "first" and sorted(order[1:]) == ["probe", "session"]


def test_the_holder_of_the_lock_may_nest_a_session_and_a_probe():
    """Sessions do not lock: under the caller's ``LOCK`` they nest, around a real probe."""
    before = dict(globalParameters)
    with generator.LOCK, generator.generator_state(), generator.generator_state():
        assembler, capabilities = logic_loader.toolchain("gfx942")
    assert assembler is not None and capabilities
    assert dict(globalParameters) == before


def test_the_capture_restores_modules_first_imported_inside_it():
    """A validator loaded during a capture binds the recorder; leaving the capture frees it.

    Checked in a new interpreter: this process loaded every validator long ago.
    """
    found = fresh(
        "import sys\n"
        "from tensilelite.Kintsugi import generator\n"
        "from tensilelite.SolutionStructs import Utilities\n"
        "real = Utilities.reject\n"
        "late = 'tensilelite.SolutionStructs.Validators.MatrixInstruction'\n"
        "early = late in sys.modules\n"
        "with generator.rejections() as first:\n"
        "    from tensilelite import BenchmarkProblems\n"
        "    sys.modules[late].reject({}, False, 'one')\n"
        "stale = sorted(name for name, module in sys.modules.items()\n"
        "    if name.startswith('tensilelite.') and getattr(module, 'reject', real) is not real)\n"
        "with generator.rejections() as second:\n"
        "    sys.modules[late].reject({}, False, 'two')\n"
        "print([early, stale, first, second])\n"
    )
    assert found == str([False, [], ["one"], ["two"]])


def test_the_earlier_names_are_the_same_objects():
    """utilities/kintsugi imports these names; they go when it stops."""
    assert config._generator_state is generator.generator_state
    assert config._rejections is generator.rejections
    assert logic_loader._toolchain is logic_loader.toolchain
