# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What the tests of a stopped probe pool run in spawned probe processes: probes that start
a tool, as a real probe starts the assembler, and end, or are ended, while it runs.

A spawned process imports this module by name.
"""

import os
import struct
import subprocess  # nosec B404 - starts one waiting process, as a probe starts a tool
import sys
import time

PATIENCE = 60.0  # seconds a tool, and a probe that waits, give their test
TOOL = """import os, sys, time
deadline = time.monotonic() + float(sys.argv[2])
while not os.path.exists(sys.argv[1]) and time.monotonic() < deadline:
    time.sleep(0.02)
"""


def began(directory):
    """A probe process's setup: note the process in ``directory`` before any probe."""
    with open(os.path.join(directory, str(os.getpid())), "w"):
        pass


def _tool(directory, end):
    """Start a tool that runs until the file ``end`` exists (``PATIENCE`` at most) and note
    it under this process's number in ``directory``. It joins this process's group."""
    tool = subprocess.Popen([sys.executable, "-c", TOOL, end, str(PATIENCE)])  # nosec B603
    noted = os.path.join(directory, str(os.getpid()))
    with open(noted, "w") as note:
        note.write(str(tool.pid))
    os.replace(noted, noted + ".tool")  # there with its content, or not there


def probe(role, directory, end):
    """One probe. ``leaves``: starts a tool and ends its process without a word. ``works``:
    starts a tool and goes on, until its pool ends it. ``dies``: ends its process once
    another probe has noted a tool or a read. ``waits``: goes on until the file ``end``
    exists."""
    if role == "leaves":
        _tool(directory, end)
        os._exit(71)
    if role == "works":
        _tool(directory, end)
        time.sleep(PATIENCE)
    deadline = time.monotonic() + PATIENCE
    if role == "dies":
        while not any(name.endswith((".tool", ".read")) for name in os.listdir(directory)):
            if time.monotonic() > deadline:
                break
            time.sleep(0.02)
        os._exit(71)
    while not os.path.exists(end) and time.monotonic() < deadline:
        time.sleep(0.02)
    return role


def forms(arch, row, forms, unowned_mx=False, evidence=True):
    """In place of ``coverage._variants_of``: the probe of a type's forms starts a tool and
    ends its process (``leaves``), with the directory and the file in its row."""
    probe("leaves", row["noted"], row["end"])


def reads(path, directory, stays):
    """A probe that reads the file ``path``, as a real one reads its assembly source, and
    notes that it has. With ``stays`` it then goes on, until its pool ends it."""
    with open(path) as source:
        source.read()
    with open(os.path.join(directory, f"{os.getpid()}.{os.path.basename(path)}.read"), "w"):
        pass
    if stays:
        time.sleep(PATIENCE)
    return os.getpid()


def step(role, *arguments):
    """One probe of a pool whose probes differ: ``reads`` or one of ``probe``'s roles."""
    return reads(*arguments) if role == "reads" else probe(role, *arguments)


def sends_half(directory):
    """A probe whose process is stopped in the middle of a result: it writes the header of
    a large message and its first bytes to the pool's result pipe, as the executor's worker
    does when it sends, notes itself and goes on, until its pool ends it."""
    frame = sys._getframe()
    while frame.f_code.co_name != "_process_worker":  # the executor's loop in this process
        frame = frame.f_back
    results = frame.f_locals["result_queue"]
    os.write(results._writer.fileno(), struct.pack("!i", 1 << 20) + bytes(64))
    began(directory)
    time.sleep(PATIENCE)


def takes(payload, end):
    """A probe handed ``payload`` that goes on until the file ``end`` exists."""
    return len(payload), probe("waits", "", end)
