# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Keep a zero-shot synthesis away from every existing kernel library, and record that it did.

A zero-shot library is synthesized from TensileLite's generator and Origami's model only: no
shipped logic file, installed ``TensileLibrary*`` file, code object or earlier generated library
may be read, listed, parsed or copied while it runs. ``LibraryFree`` enforces that inside the
process with a Python audit hook (PEP 578): every ``open``, directory listing, ``os.walk``,
``glob`` and file copy of a denied path raises ``PermissionError`` and is recorded as a
violation, and every path the process opens is recorded in an access log. The hook cannot be
removed once installed, so it is installed once per process and switched on and off by the
guard; while it is off it records nothing.

The in-process guard sees what Python opens. A native library can open files without Python
knowing; an outside trace of the whole process (``strace -f -e trace=%file``) covers that, and
``audit_trace`` checks such a trace against the same rules.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from pathlib import Path

# Path fragments that identify an existing kernel library, wherever it is.
DENIED_FRAGMENTS = (
    "/Tensile/Logic/",  # the shipped logic tree of any checkout, build or install
    "/kintsugi-mcp-eval/",  # the 2026-12-25 MCP evaluation: its libraries and results
    "/hipblaslt/library/",  # installed hipBLASLt kernel libraries (lib/hipblaslt/library)
)
# File names of installed or built kernel libraries.
DENIED_NAMES = re.compile(
    r"^(TensileLibrary.*|TensileManifest.*|.*\.(co|hsaco)|hipblasltExtOpLibrary.*\.dat)$"
)
_EVENTS = {
    "open": 0,
    "os.listdir": 0,
    "os.scandir": 0,
    "os.walk": 0,
    "glob.glob": 0,
    "shutil.copyfile": 0,
    "shutil.copytree": 0,
    "os.rename": 0,
}

_LOCK = threading.RLock()
_STATE = {"installed": False, "guard": None}


def _path(argument):
    if isinstance(argument, int):
        return None  # a file descriptor: its path was checked when it was opened
    try:
        path = os.fspath(argument)
    except TypeError:
        return None
    return os.fsdecode(path) if isinstance(path, bytes) else path


def _inside(path, root):
    return path == root or path.startswith(root + os.sep)


class LibraryFree:
    """A context that refuses access to existing kernel libraries and logs every access.

    ``denied_roots`` are directories (the logic tree, earlier output trees) denied with all they
    contain, in addition to ``DENIED_FRAGMENTS`` and ``DENIED_NAMES``. ``allowed_roots`` (the
    job's own directory) are never denied, so a job may read back the files it wrote.
    """

    def __init__(self, denied_roots=(), allowed_roots=(), log_path=None):
        # Lexical paths: resolving one would stat the denied root itself.
        self.denied = sorted({os.path.abspath(root) for root in denied_roots if root})
        extra = os.environ.get("KINTSUGI_DENY_PATHS", "")
        self.denied += sorted({os.path.abspath(p) for p in extra.split(os.pathsep) if p})
        self.allowed = sorted({os.path.abspath(root) for root in allowed_roots if root})
        self.log_path = Path(log_path) if log_path else None
        self.accessed = {}
        self.violations = []
        self.started = None
        self.stopped = None
        self.events = 0

    # --- rules ---------------------------------------------------------------------------

    def reason(self, path):
        """Why ``path`` is denied, or None.

        The path is checked as written (made absolute) and as resolved through symbolic links,
        so a link cannot lead into a denied root. Built library file names are denied
        everywhere, allowed roots included. Between a denied and an allowed root the more
        specific (deeper) one decides, so an earlier job inside the work directory stays denied.
        """
        if isinstance(path, bytes):
            path = os.fsdecode(path)
        text = str(path)
        if not text:
            return None
        absolute = os.path.abspath(text)
        candidates = [absolute]
        try:
            resolved = os.path.realpath(absolute)
        except (OSError, ValueError):
            resolved = absolute
        if resolved != absolute:
            candidates.append(resolved)
        for candidate in candidates:
            why = self._reason(candidate)
            if why:
                return why
        return None

    def _reason(self, absolute):
        if DENIED_NAMES.match(os.path.basename(absolute)):
            return "a built kernel library file"
        allowed = max((len(r) for r in self.allowed if _inside(absolute, r)), default=-1)
        denied = [r for r in self.denied if _inside(absolute, r)]
        deepest = max(denied, key=len, default=None)
        if deepest is not None and len(deepest) > allowed:
            return f"inside the denied library root {deepest}"
        if allowed >= 0:
            return None
        for fragment in DENIED_FRAGMENTS:
            if fragment in absolute + "/":
                return f"a kernel library path ({fragment.strip('/')})"
        return None

    # --- hook ----------------------------------------------------------------------------

    def _hook(self, event, args):
        if event not in _EVENTS or not args:
            return
        pairs = ("shutil.copyfile", "shutil.copytree", "os.rename")
        targets = list(args[:2]) if event in pairs else [args[0]]
        for target in targets:
            path = _path(target)
            if path is None:
                continue
            self.events += 1
            key = os.path.abspath(path)
            self.accessed[key] = self.accessed.get(key, 0) + 1
            why = self.reason(key)
            if why:
                self.violations.append({"event": event, "path": key, "reason": why})
                raise PermissionError(f"Kintsugi zero-shot synthesis may not read {key}: {why}")

    def __enter__(self):
        with _LOCK:
            if _STATE["guard"] is not None:
                raise RuntimeError("a library-free guard is already active in this process")
            if not _STATE["installed"]:
                sys.addaudithook(_dispatch)
                _STATE["installed"] = True
            self.started = time.time()
            _STATE["guard"] = self
        return self

    def __exit__(self, *exc):
        with _LOCK:
            _STATE["guard"] = None
            self.stopped = time.time()
        if self.log_path is not None:
            self.write(self.log_path)
        return False

    def report(self):
        yaml_files = sorted(path for path in self.accessed if path.endswith((".yaml", ".yml")))
        return {
            "schema": "kintsugi.library-free-audit/1",
            "mechanism": "PEP 578 audit hook on open, os.listdir, os.scandir, os.walk, "
            "glob.glob, shutil.copyfile, shutil.copytree and os.rename",
            "denied_roots": self.denied,
            "denied_fragments": list(DENIED_FRAGMENTS),
            "denied_names": DENIED_NAMES.pattern,
            "allowed_roots": self.allowed,
            "started": self.started,
            "stopped": self.stopped,
            "events_checked": self.events,
            "distinct_paths": len(self.accessed),
            "violations": self.violations,
            "yaml_files_opened": yaml_files,
            "library_free": not self.violations,
        }

    def write(self, path):
        report = self.report()
        report["paths"] = sorted(self.accessed)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")


def _dispatch(event, args):
    guard = _STATE["guard"]
    if guard is not None:
        guard._hook(event, args)


_TRACE_PATH = re.compile(
    r"(open|openat|openat2|execve|execveat|stat|newfstatat|lstat|statx|access|faccessat2?|"
    r'readlink|readlinkat|chdir|mkdir|mkdirat|unlink|unlinkat|rename|renameat2?)\([^"]*"([^"]+)"'
)
_READS = {"open", "openat", "openat2", "execve", "execveat"}


def audit_trace(trace_lines, guard=None):
    """Check an ``strace -f -e trace=%file`` log against the guard's rules.

    Returns ``{"lines", "paths", "violations", "metadata"}``. A violation is an open or exec of
    a denied path (a directory listing needs an open first): content could have been read. A
    ``metadata`` entry is a stat, access, readlink or similar of a denied path: it reveals that
    the path exists, not what it holds. ``guard`` supplies extra denied roots; without it only
    the fixed rules apply.
    """
    rules = guard or LibraryFree()
    paths, violations, metadata = set(), [], []
    count = 0
    for line in trace_lines:
        count += 1
        for match in _TRACE_PATH.finditer(line):
            call, path = match.group(1), match.group(2)
            paths.add(path)
            why = rules.reason(path)
            if why:
                entry = {"call": call, "line": line.strip()[:400], "path": path, "reason": why}
                (violations if call in _READS else metadata).append(entry)
    return {"lines": count, "paths": len(paths), "violations": violations, "metadata": metadata}


def existing_children(directory, keep=()):
    """Entries of ``directory`` that exist now (earlier jobs, caches), except ``keep``.

    Called before a guard starts, so that the guard can deny what was there before the session:
    a job may read only what it writes itself.
    """
    directory = Path(directory)
    keep = {os.path.abspath(str(item)) for item in keep}
    if not directory.is_dir():
        return []
    return sorted(
        str(entry.resolve())
        for entry in directory.iterdir()
        if os.path.abspath(str(entry)) not in keep and str(entry.resolve()) not in keep
    )
