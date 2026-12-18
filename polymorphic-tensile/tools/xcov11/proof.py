#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.proof plan|jobs x3fa [--only Single] [--write]."""

from unittest.mock import patch

from cover11 import proof
from xcov11 import census, inventory, releases, wire


if __name__ == '__main__':
    with patch.multiple(proof, census=census, inventory=inventory, releases=releases, wire=wire):
        proof.main()
