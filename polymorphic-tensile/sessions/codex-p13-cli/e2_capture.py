#!/usr/bin/env python3
"""Usage: python3 -B e2_capture.py verify ... (private copy of each completed bench pipe)."""

import runpy
import subprocess
import sys
from pathlib import Path

from optgraph.contracts import encode, sha256


def main():
    logs = Path("logs")
    logs.mkdir()
    ordinal = 0

    def record(frame, event, result):
        nonlocal ordinal
        if event != "return" or frame.f_code is not subprocess.run.__code__:
            return
        local = frame.f_locals
        process = local.get("process")
        if process is None:
            return
        text = local.get("stdout") if result is None else result.stdout
        data = text.encode("utf-8") if isinstance(text, str) else b""
        with (logs / f"{ordinal}.log").open("xb") as output:
            output.write(data)
        receipt = dict(
            argv=process.args,
            code=process.returncode,
            environment=local["kwargs"]["env"],
            sha256=sha256(data),
        )
        with (logs / f"{ordinal}.json").open("xb") as output:
            output.write(encode(receipt))
        ordinal += 1

    sys.setprofile(record)
    try:
        runpy.run_module("optgraph", run_name="__main__", alter_sys=True)
    finally:
        sys.setprofile(None)


if __name__ == "__main__":
    main()
