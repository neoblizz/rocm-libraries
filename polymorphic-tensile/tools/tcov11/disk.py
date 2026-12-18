#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py COMMAND ...  (local disk headroom guard, updated December 17 at 23:58 PST)."""

import os
import shutil
import signal
import subprocess
import sys


GIB = 1 << 30
FLOOR = 50


def admit():
    shown = subprocess.check_output(['df', '-B1G', '--output=avail', '/'], text=True)
    if int(shown.split()[-1]) < FLOOR or shutil.disk_usage('/').free < FLOOR * GIB:
        raise SystemExit(f'Less than {FLOOR} GiB free; not starting')


def guarded(command):
    admit()
    with subprocess.Popen(command, start_new_session=True) as process:
        while process.poll() is None:
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                if shutil.disk_usage('/').free < FLOOR * GIB:
                    os.killpg(process.pid, signal.SIGTERM)
                    raise SystemExit(f'Less than {FLOOR} GiB free; stopped own chunk')
        return process.returncode


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    raise SystemExit(guarded(sys.argv[1:]))
