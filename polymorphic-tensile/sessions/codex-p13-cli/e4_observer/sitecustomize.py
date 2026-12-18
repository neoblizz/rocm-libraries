"""Usage: on PYTHONPATH only for the E4 stock `python3 -B -m optgraph run` parent."""

import os
import subprocess
import sys
from pathlib import Path


def observe():
    from optgraph.contracts import encode, sha256

    folder = Path(os.environ["E4_LOGDIR"])
    bench = os.environ["E4_BENCH"]
    scorer = os.environ["E4_SCORER"]
    ordinal = 0

    def save(name, data):
        with (folder / name).open("xb") as stream:
            stream.write(data)

    def record(frame, event, result):
        nonlocal ordinal
        if (
            event == "call"
            and frame.f_code.co_name == "verify"
            and frame.f_globals.get("__name__") == "__main__"
        ):
            report = frame.f_locals["report"]
            save("rank.json", encode(report))
            if (
                report["ranking"][:1] != [os.environ["E4_FIRST"]]
                or report["inputs"]["plan"] != os.environ["E4_PLAN"]
            ):
                raise SystemExit("rank 1 differs")
        if event != "return" or frame.f_code is not subprocess.run.__code__:
            return
        local = frame.f_locals
        process = local.get("process")
        if process is None or not isinstance(process.args, list):
            return
        if process.args[0] == scorer and result is not None:
            save("plan.json", local["input"])
            save("scores.json", result.stdout)
            return
        if process.args[0] != bench:
            return
        text = local.get("stdout") if result is None else result.stdout
        raw = text.encode("utf-8") if isinstance(text, str) else text or b""
        save(f"{ordinal}.log", raw)
        save(
            f"{ordinal}.json",
            encode(
                dict(
                    argv=process.args,
                    code=process.returncode,
                    environment=local["kwargs"]["env"],
                    sha256=sha256(raw),
                )
            ),
        )
        ordinal += 1

    sys.setprofile(record)


if os.getenv("E4_LOGDIR") and sys.orig_argv[1:5] == ["-B", "-m", "optgraph", "run"]:
    observe()
