# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Discovery probes the budget-wiring tests run in spawned probe processes, which import this
module by name under their guard: it imports nothing else of the package."""

import os


def answers(size):
    """A probe with a large answer, in a process that ends at once if it ever sends a message
    in two parts, as one of more than 16 KiB goes out: between the parts."""
    from multiprocessing import connection

    real = connection.Connection._send

    def send(self, buffer, *rest):
        real(self, buffer, *rest)
        if len(buffer) == 4:  # a length alone: its message is the second part
            os._exit(9)

    connection.Connection._send = send
    return "x" * size


class Dies:
    """Part of an answer whose process ends while it writes it."""

    def __reduce__(self):
        os._exit(9)


def dies_answering(size):
    """A probe whose process ends while it writes its large answer."""
    return ["x" * size, Dies()]
