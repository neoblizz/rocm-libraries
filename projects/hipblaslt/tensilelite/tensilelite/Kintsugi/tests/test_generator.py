# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""The generator session: one lock over the generator's process state."""

import subprocess
import sys
import threading

import pytest

from ...Common.GlobalParameters import globalParameters
from .. import generator, logic_loader
from ..space import config


def test_the_module_loads_without_the_generator():
    """A process may share the lock without paying for the generator."""
    code = (
        "import sys, tensilelite.Kintsugi.generator\n"
        "print(sorted(name for name in sys.modules if name.split('.')[0] in "
        "('tensilelite', 'rocisa')))"
    )
    loaded = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert loaded.returncode == 0, loaded.stderr
    assert loaded.stdout.strip() == str(
        ["tensilelite", "tensilelite.Kintsugi", "tensilelite.Kintsugi.generator"]
    )


def test_a_session_restores_the_generator_state_after_an_error():
    before = dict(globalParameters)
    with pytest.raises(RuntimeError), generator.generator_state():
        globalParameters["CodeObjectVersion"] = "changed inside the session"
        raise RuntimeError("the derivation broke")
    assert dict(globalParameters) == before


def test_sessions_and_the_toolchain_probe_take_turns():
    """A second session and a probe from other threads wait for the session that holds the lock."""
    inside, release, order = threading.Event(), threading.Event(), []

    def first():
        with generator.generator_state():
            inside.set()
            assert release.wait(60)
            order.append("first")

    def session():
        with generator.generator_state():
            order.append("session")

    def probe():
        logic_loader.toolchain("gfx942")
        order.append("probe")

    threads = [threading.Thread(target=target) for target in (first, session, probe)]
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
    assert order[0] == "first" and sorted(order[1:]) == ["probe", "session"]


def test_the_holder_of_the_lock_may_nest_a_session_and_a_probe():
    with generator.generator_state(), generator.generator_state():
        assembler, capabilities = logic_loader.toolchain("gfx942")
    assert assembler is not None and capabilities


def test_the_earlier_names_are_the_same_objects():
    """utilities/kintsugi imports these names; they go when it stops."""
    assert config._generator_state is generator.generator_state
    assert config._rejections is generator.rejections
    assert logic_loader._toolchain is logic_loader.toolchain
