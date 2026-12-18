#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m tcov11.proof plan|jobs x4ta --only TypeTNExplicit [--write]."""

from contextlib import contextmanager
from unittest.mock import patch

from cover11 import proof as parent
from tcov11 import census, inventory, releases, wire


@contextmanager
def interface(module):
    with patch.multiple(module, census=census, inventory=inventory, releases=releases, wire=wire):
        yield


def cpu_pack(frame):
    with interface(parent):
        return parent.cpu_pack(frame)


if __name__ == '__main__':
    with interface(parent):
        parent.main()
