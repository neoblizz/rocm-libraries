#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Drive a Kintsugi MCP server over stdio through one library build and keep every message.

Usage: mcp_client.py --out DIR (--request TEXT | --request-file FILE) [options] -- SERVER COMMAND...

The client starts SERVER COMMAND (for example ``mcp-server.sh --work-dir DIR/work``), calls
``kintsugi_capabilities``, ``kintsugi_parse_request`` and ``kintsugi_build_library``, polls
``kintsugi_job`` until the job ends, then calls each ``--then`` tool for that job. The request
goes to the server as written, with no structured override. Nothing of Kintsugi is imported:
the library is produced only through the server's tools.

DIR receives ``mcp-transcript.jsonl`` (every message in both directions with its time, appended),
``capabilities.json``, ``parsed-request.json``, ``build-result.json`` (the last ``kintsugi_job``
answer) and one ``<tool>.json`` per ``--then`` tool.

Exit status: 0 when the job succeeded and every ``--then`` tool answered (with ``--parse-only``,
when the request is ready to build); 1 when the server asked a question, a tool or the job
failed, the job ended in another state or the server stopped; 2 for a usage error.
"""

import argparse
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import NamedTuple

PROTOCOL_VERSION = "2025-06-18"
CLIENT = {"name": "kintsugi-reference-client", "version": "1"}
BUILD_WAIT = 30  # seconds the build call waits, so that the job's ID is known early
EXIT_WAIT = 120  # seconds the server gets to stop once its input is closed


class ClientError(Exception):
    """The session cannot go on: a JSON-RPC error, a line that is no message, or no server."""


class Answer(NamedTuple):
    """What a tool returned.

    ``document`` is its JSON document, ``failed`` the tool's own error flag (``isError``) and
    ``verdict`` the leading text block of a finished zero-shot job (``COMPLETE``,
    ``INCOMPLETE: reasons`` or ``FAILED: reasons``), else None.
    """

    document: object
    failed: bool
    verdict: str | None

    @property
    def questions(self):
        """What the server asks before it acts, as a list; empty when it asks nothing."""
        document = self.document if isinstance(self.document, dict) else {}
        asked = document.get("needs_input")
        if asked is None and document.get("ready") is False:
            asked = document.get("questions") or ["the request is not ready"]
        return [asked] if isinstance(asked, str) else list(asked or [])


class Session:
    """One stdio session with a server process, every message of it kept in ``transcript``."""

    def __init__(self, command, transcript, *, on_progress=None):
        self._transcript = open(transcript, "a", buffering=1, encoding="utf-8")
        self._on_progress = on_progress
        self._arrived = threading.Condition()
        self._replies = {}
        self._broken = None  # why no further reply can arrive
        self._next = 0
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        except OSError as error:
            self._transcript.close()
            raise ClientError(f"cannot start the server: {error}") from None
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        self.close(wait=EXIT_WAIT if kind is None else 5)

    def _log(self, direction, message):
        if not self._transcript.closed:
            record = {"t": time.time(), "dir": direction, "msg": message}
            self._transcript.write(json.dumps(record) + "\n")

    def _read(self):
        broken = "the server closed its output"
        for line in self.process.stdout:
            if not line.strip():
                continue
            try:
                message = json.loads(line)
                if not isinstance(message, dict):
                    raise ValueError
            except ValueError:
                text = line.decode("utf-8", errors="replace")
                with self._arrived:
                    self._log("server->client", {"unparsed": text})
                broken = f"the server wrote a line that is not a message: {text[:200]!r}"
                break
            with self._arrived:
                self._log("server->client", message)
                if "id" in message and ("result" in message or "error" in message):
                    self._replies[message["id"]] = message
                    self._arrived.notify_all()
            if message.get("method") == "notifications/progress" and self._on_progress:
                self._on_progress(message.get("params") or {})
        with self._arrived:
            self._broken = broken
            self._arrived.notify_all()

    def _send(self, message):
        with self._arrived:
            self._log("client->server", message)
        try:
            self.process.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
            self.process.stdin.flush()
        except (OSError, ValueError):
            raise ClientError(f"the server stopped before {message['method']}") from None

    def notify(self, method, params=None):
        """Send a notification: a message that gets no reply."""
        self._send({"jsonrpc": "2.0", "method": method, **_params(params)})

    def request(self, method, params=None):
        """Send a request and return its result; a JSON-RPC error raises ``ClientError``."""
        self._next += 1
        identifier = self._next
        self._send({"jsonrpc": "2.0", "id": identifier, "method": method, **_params(params)})
        with self._arrived:
            while identifier not in self._replies:
                if self._broken:
                    raise ClientError(f"no reply to {method}: {self._broken}")
                self._arrived.wait()
            reply = self._replies.pop(identifier)
        if "error" in reply:
            raise ClientError(f"{method}: {json.dumps(reply['error'])}")
        return reply["result"]

    def start(self):
        """Open the session; returns the server's ``initialize`` result."""
        hello = self.request(
            "initialize",
            {"protocolVersion": PROTOCOL_VERSION, "capabilities": {}, "clientInfo": CLIENT},
        )
        self.notify("notifications/initialized")
        return hello

    def tools(self):
        """The tools the server offers, by name."""
        return {tool["name"]: tool for tool in self.request("tools/list")["tools"]}

    def tool(self, name, arguments, *, progress=None):
        """Call a tool. ``progress`` is a token: the server then reports progress under it."""
        params = {"name": name, "arguments": arguments}
        if progress is not None:
            params["_meta"] = {"progressToken": progress}
        result = self.request("tools/call", params)
        texts = [
            block.get("text", "")
            for block in result.get("content", [])
            if block.get("type") == "text"
        ]
        document = result.get("structuredContent")
        if document is None and texts:
            try:
                document = json.loads(texts[-1])
            except ValueError:
                document = texts[-1]
        verdict = texts[0] if len(texts) > 1 else None
        return Answer(document, bool(result.get("isError")), verdict)

    def close(self, wait=EXIT_WAIT):
        """Close the server's input and return its exit status, stopping it after ``wait`` s."""
        if self._transcript.closed:
            return self.process.returncode
        try:
            self.process.stdin.close()
        except OSError:
            pass
        try:
            status = self.process.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                status = self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                status = self.process.wait()
        self._reader.join(timeout=10)  # the last messages reach the transcript first
        with self._arrived:
            self._log("meta", {"server_exit": status})
            self._transcript.close()
        return status


def _params(params):
    return {} if params is None else {"params": params}


def _later_tool(text):
    """``TOOL`` or ``TOOL=ARGUMENTS`` as (name, arguments); ``@FILE`` reads the arguments."""
    name, _, value = text.partition("=")
    try:
        if value.startswith("@"):
            value = Path(value[1:]).read_text(encoding="utf-8")
        arguments = json.loads(value) if value else {}
    except (OSError, ValueError) as error:
        raise argparse.ArgumentTypeError(f"{name}: {error}") from None
    if not name or not isinstance(arguments, dict):
        raise argparse.ArgumentTypeError(f"{text!r}: expected TOOL or TOOL=<JSON object>")
    return name, arguments


def options(argv):
    """Parse the command line; everything after the first ``--`` is the server command."""
    parser = argparse.ArgumentParser(
        prog="mcp_client.py",
        usage="%(prog)s --out DIR (--request TEXT | --request-file FILE) [options] "
        "-- SERVER COMMAND...",
        description=__doc__.split("\n\n")[0],
    )
    parser.add_argument(
        "--out", metavar="DIR", type=Path, required=True, help="directory for the records"
    )
    request = parser.add_mutually_exclusive_group(required=True)
    request.add_argument("--request", metavar="TEXT", help="the request, in the person's words")
    request.add_argument(
        "--request-file", metavar="FILE", type=Path, help="a file that holds the request"
    )
    parser.add_argument(
        "--parse-only", action="store_true", help="stop once the request is parsed; build nothing"
    )
    parser.add_argument(
        "--poll",
        metavar="SECONDS",
        type=float,
        default=600,
        help="seconds each kintsugi_job call waits for the job (default 600)",
    )
    parser.add_argument(
        "--then",
        metavar="TOOL[=ARGUMENTS]",
        type=_later_tool,
        action="append",
        default=[],
        help="a tool to call once the job has ended, in the order given; ARGUMENTS is a JSON "
        "object or @FILE, and the job's ID is added where the tool takes a job_id (repeatable)",
    )
    own, separator, command = list(argv), "--" in argv, []
    if separator:
        own, command = argv[: argv.index("--")], argv[argv.index("--") + 1 :]
    parsed = parser.parse_args(own)
    if not command:
        parser.error("give the server command after --")
    if parsed.request_file is not None:
        try:
            parsed.request = parsed.request_file.read_text(encoding="utf-8")
        except OSError as error:
            parser.error(f"--request-file: {error}")
    parsed.request = parsed.request.strip()
    if not parsed.request:
        parser.error("the request is empty")
    parsed.command = command
    try:
        parsed.out.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        parser.error(f"--out: {error}")
    return parsed


def _save(directory, name, document):
    path = directory / name
    path.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")


def _record(answer, name):
    """The job record a job tool answered with. A failed job is still a record."""
    document = answer.document
    if not isinstance(document, dict) or "job_id" not in document or "state" not in document:
        raise ClientError(f"{name} returned no job: {json.dumps(document)[:2000]}")
    return document


def _ask(what, questions):
    print(f"{what}: the server asks:")
    for question in questions:
        print(f"  - {question}")
    return 1


def run(session, request, out, *, parse_only=False, poll=600, then=()):
    """Take ``request`` through parsing, the build and the ``then`` tools; the exit status."""
    hello = session.start()
    print("server:", json.dumps(hello.get("serverInfo")))
    offered = session.tools()
    unknown = [name for name, _ in then if name not in offered]
    if unknown:
        raise ClientError(f"the server offers no tool named {', '.join(unknown)}")

    capabilities = session.tool("kintsugi_capabilities", {})
    _save(out, "capabilities.json", capabilities.document)
    if capabilities.failed:
        raise ClientError(f"kintsugi_capabilities failed: {json.dumps(capabilities.document)}")
    modes = capabilities.document.get("modes") or {}
    modes = {name: mode.get("available") for name, mode in modes.items()}
    print("capabilities: library_free", capabilities.document.get("library_free", False), modes)

    parsed = session.tool("kintsugi_parse_request", {"description": request})
    _save(out, "parsed-request.json", parsed.document)
    if parsed.failed:
        raise ClientError(f"kintsugi_parse_request failed: {json.dumps(parsed.document)}")
    print("parsed: ready", parsed.document.get("ready"), "mode", parsed.document.get("mode"))
    if parsed.questions:
        return _ask("kintsugi_parse_request", parsed.questions)
    if parse_only:
        return 0

    job = session.tool(
        "kintsugi_build_library",
        {"description": request, "wait_seconds": BUILD_WAIT},
        progress="build",
    )
    if job.questions:
        _save(out, "build-result.json", job.document)
        return _ask("kintsugi_build_library", job.questions)
    job_id = _record(job, "kintsugi_build_library")["job_id"]
    print("job:", job_id, job.document["state"])
    while job.document["state"] == "running":
        job = session.tool("kintsugi_job", {"job_id": job_id, "wait_seconds": poll})
        latest = (_record(job, "kintsugi_job").get("progress") or [{}])[-1].get("message", "")
        print(time.strftime("%H:%M:%S"), "job:", job.document["state"], latest)
    _save(out, "build-result.json", job.document)
    state = job.document["state"]
    print("result:", job.verdict or state)

    for name, arguments in then:
        if "job_id" in offered[name].get("inputSchema", {}).get("properties", {}):
            arguments = {"job_id": job_id, **arguments}
        answer = session.tool(name, arguments)
        _save(out, f"{name}.json", answer.document)
        if answer.failed:
            print(f"{name} failed: {json.dumps(answer.document)[:2000]}")
            return 1
        if answer.questions:
            return _ask(name, answer.questions)
        print(f"{name}: saved {name}.json")
    return 0 if state == "succeeded" else 1


def main(argv=None):
    parsed = options(sys.argv[1:] if argv is None else argv)
    sys.stdout.reconfigure(line_buffering=True)  # a redirected log follows the job

    def progress(params):
        print("progress:", params.get("message"))

    try:
        with Session(
            parsed.command, parsed.out / "mcp-transcript.jsonl", on_progress=progress
        ) as session:
            status = run(
                session,
                parsed.request,
                parsed.out,
                parse_only=parsed.parse_only,
                poll=parsed.poll,
                then=parsed.then,
            )
            code = session.close()
    except ClientError as error:
        print(f"mcp_client.py: {error}", file=sys.stderr)
        return 1
    print("server exit:", code)
    return status or (1 if code else 0)


if __name__ == "__main__":
    raise SystemExit(main())
