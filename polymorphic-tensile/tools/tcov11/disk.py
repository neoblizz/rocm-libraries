#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py COMMAND ...  (S15 D22 local headroom guard, never runs a GPU job)."""

import os
import shutil
import signal
import subprocess
import sys


GIB = 1 << 30


def admit():
    shown = subprocess.check_output(['df', '-B1G', '--output=avail', '/'], text=True)
    if int(shown.split()[-1]) < 4 or shutil.disk_usage('/').free < 4 * GIB:
        raise SystemExit('D22: less than 4 GiB free; not starting')


def guarded(command):
    admit()
    with subprocess.Popen(command, start_new_session=True) as process:
        while process.poll() is None:
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                if shutil.disk_usage('/').free < GIB:
                    os.killpg(process.pid, signal.SIGTERM)
                    raise SystemExit('D22: less than 1 GiB free; stopped own chunk')
        return process.returncode


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    raise SystemExit(guarded(sys.argv[1:]))
