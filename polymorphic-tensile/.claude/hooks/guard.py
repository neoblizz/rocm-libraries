#!/usr/bin/env python3
"""Usage: python3 -I .claude/hooks/guard.py check | pre < event.json | scan"""

import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
BASE = 'refs/remotes/origin/polymorphic-tensile'


def patterns():
    source = Path.home() / 'pt-local/deny-patterns.txt'
    lines = [line.strip() for line in source.read_text().splitlines()]
    terms = [line for line in lines if line and not line.startswith('#')]
    if not terms or any(line.startswith('<') for line in terms):
        raise ValueError
    return re.compile(b'|'.join(re.escape(term.encode()) for term in terms), re.I)


def deny(reason):
    print('Blocked: ' + reason, file=sys.stderr)
    sys.exit(2)


def scan(pattern):
    # All paths, including outside the project. Keep intermediate commits even
    # if their changes were later reverted. Never echo a match or a Git error.
    revision = BASE + '..HEAD'
    patch = ['--no-ext-diff', '--no-textconv', '--no-color', '--no-renames', '-U0', '--text']
    messages = ['log', '--format=%B', revision]
    for args in (messages, ['log', '--format=', '--diff-merges=first-parent', *patch, revision],
                 ['diff', '--cached', *patch, 'HEAD']):
        with subprocess.Popen(['git', *args, '--'], cwd=ROOT, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as git:
            for line in git.stdout:
                if args is not messages and not line.startswith((b'+', b'diff --git ')):
                    continue
                if pattern.search(line):
                    git.kill()
                    deny('private text in staged changes or branch history')
            if git.wait():
                deny('cannot inspect index or session history; check base ref')


def check_push(command, pattern):
    if 'push' not in command or 'git' not in command:
        return
    # Also catch common wrappers, -C, quoting, refspecs and compound commands.
    lexer = shlex.shlex(command, posix=True, punctuation_chars=';&|()')
    lexer.whitespace_split = True
    git = pushing = False
    for token in lexer:
        if token and all(char in ';&|()' for char in token):
            git = pushing = False
        elif os.path.basename(token) == 'git':
            git = True
        elif git and token == 'push':
            pushing = True
            scan(pattern)
        elif pushing and (token == 'upstream' or token.endswith('=upstream') or
                          token.split(':')[-1].lstrip('+').removeprefix('refs/heads/') == 'develop' or
                          token in ('--all', '--mirror', '--branches')):
            deny('restricted push destination')


def pre(pattern):
    event = json.load(sys.stdin)
    args = event['tool_input']
    if pattern.search(json.dumps(args, ensure_ascii=False).encode()):
        deny('private text in tool input')
    if event['tool_name'] == 'Bash':
        check_push(args['command'], pattern)
    else:
        path = Path(args.get('file_path') or args['notebook_path'])
        target = (Path(event.get('cwd', ROOT)) / path).resolve()
        registry = ROOT / 'orchestration/ledger/frozen.json'
        if target.is_relative_to(ROOT) and str(target.relative_to(ROOT.parent)) in json.loads(registry.read_bytes()):
            deny('registered prediction; use a new artifact')


if __name__ == '__main__':
    try:
        action = sys.argv[1]
        pattern = patterns()
        if action == 'pre':
            pre(pattern)
        elif action == 'scan':
            scan(pattern)
        elif action != 'check':
            raise ValueError
    except (OSError, ValueError, TypeError, KeyError, IndexError, re.error):
        deny('check private pattern file, hook input and freeze registry')
