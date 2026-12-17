#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.clock ssh -o BatchMode=yes DEST '... -m splitx.collect measure LANE'."""

import subprocess
import sys

from graph_origami.evidence import require
from splitx.protocol import timestamp, utc


def exchange(command):
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1) as process:
        for line in process.stdout:
            if line != 'CLOCK\n':
                print(line, end='', flush=True)
                continue
            process.stdin.write(utc() + '\n')
            process.stdin.flush()
            sample = process.stdout.readline().strip().split()
            right = utc()
            require(len(sample) == 2 and sample[0] == 'SAMPLE' and timestamp(sample[1]) > 0, 'clock response')
            process.stdin.write(right + '\n')
            process.stdin.flush()
        return process.wait()


if __name__ == '__main__':
    require(sys.argv[1:4] == ['ssh', '-o', 'BatchMode=yes'], 'expected batch transport')
    sys.exit(exchange(sys.argv[1:]))
