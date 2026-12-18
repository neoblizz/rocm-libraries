"""Usage: python3 -B -m pytest -q -p no:cacheprovider tools/harness12"""

import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[2]
BASE = 'refs/remotes/origin/polymorphic-tensile'
PRIVATE = 'Private.Marker[1]'


def script(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('#!/bin/sh\nset -eu\n' + body + '\n')
    path.chmod(0o755)


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    project = tmp_path / 'pt-worktrees/demo/polymorphic-tensile'
    shutil.copytree(ROOT / '.claude', project / '.claude')
    shutil.copy(ROOT / '.gitignore', project)
    registry = project / 'orchestration/ledger/frozen.json'
    registry.parent.mkdir(parents=True)
    registry.write_text(json.dumps({'polymorphic-tensile/graph/a-prices.json': {}}))
    script(project / 'orchestration/bin/ptgate', '''
test "$1" = smoke && test /dev/dxg -ef /dev/null || exit 99
echo ran >> calls
test ! -e fail || { cat "$HOME/pt-local/deny-patterns.txt" >&2; exit 1; }''')
    patterns = tmp_path / 'pt-local/deny-patterns.txt'
    patterns.parent.mkdir()
    patterns.write_text('# ignore\n\n' + PRIVATE + '\n')
    monkeypatch.chdir(project)
    env = dict(HOME=str(tmp_path), PATH=os.defpath, CLAUDE_CONFIG_DIR=str(tmp_path / 'settings'),
               CLAUDE_PROJECT_DIR=str(project), PT_SESSION='demo', GIT_CONFIG_NOSYSTEM='1',
               GIT_AUTHOR_NAME='fixture', GIT_COMMITTER_NAME='fixture',
               GIT_AUTHOR_EMAIL='fixture', GIT_COMMITTER_EMAIL='fixture')

    def run(*args, event=None, code=0, **variables):
        result = subprocess.run(args, input=json.dumps(event or {}), text=True, env=env | variables,
                                capture_output=True, timeout=10)
        assert result.returncode == code, (result.returncode, result.stderr)
        assert PRIVATE.lower() not in (result.stdout + result.stderr).lower()
        if code == 2:
            assert 0 < len(result.stderr) < 160
        return result.stdout

    run('git', '-C', '..', 'init', '-q')
    Path('legacy').write_text(PRIVATE + '\n')
    run('git', 'add', '.')
    run('git', 'commit', '-qm', 'base')
    run('git', 'update-ref', BASE, 'HEAD')
    return run


def pre(run, command, code):
    run('.claude/hooks/guard.py', 'pre', code=code, event={'tool_name': 'Bash', 'tool_input': {'command': command}})


def test_runtime_policy(scratch):
    pre(scratch, 'echo privateXmarker1', 0)
    pre(scratch, 'echo ' + PRIVATE.upper(), 2)
    for action, target, text, code in [('Edit', 'notes/result', PRIVATE, 2), ('Write', 'notes/result', 'ok', 0),
                                       ('Edit', 'notes/../graph/a-prices.json', 'ok', 2)]:
        scratch('.claude/hooks/guard.py', 'pre', code=code,
                event={'tool_name': action, 'cwd': str(Path.cwd()), 'tool_input': {'file_path': target, 'content': text}})
    patterns = Path('../../..') / 'pt-local/deny-patterns.txt'
    patterns.unlink()
    pre(scratch, 'true', 2)
    for bad in ('# empty\n', Path('.claude/hooks/deny-patterns.example').read_text()):
        patterns.write_text(bad)
        pre(scratch, 'true', 2)
    patterns.write_text('rotated\n')
    pre(scratch, 'echo rotated', 2)
    pre(scratch, 'echo ' + PRIVATE, 0)


def test_push(scratch):
    for command in ('git push -u origin pt/demo', 'git fetch upstream', 'git push --set-upstream origin pt/demo'):
        pre(scratch, command, 0)
    for command in ('git push upstream', 'git -C . push -u "upstream" HEAD', 'git push origin develop',
                    'true && git push origin HEAD:refs/heads/develop', 'git push --mirror origin'):
        pre(scratch, command, 2)


def stop(run, code, **env):
    run('.claude/hooks/on-stop.sh', event={'session_id': 'fallback', 'stop_hook_active': True}, code=code, **env)


def test_cap_and_reset(scratch):
    state = Path('sessions/demo/.stop-hook')
    stop(scratch, 0)
    Path('fail').touch()
    for code in (2, 2, 2, 0, 0):
        stop(scratch, code)
    assert len((state / 'allowed.log').read_text().splitlines()) == 2
    assert PRIVATE not in (state / 'allowed.log').read_text()
    scratch('git', 'check-ignore', str(state / 'count'), str(state / 'allowed.log'))
    stop(scratch, 2, PT_SESSION='')
    assert Path('sessions/fallback/.stop-hook/count').read_text().strip() == '1'
    Path('fail').unlink()
    stop(scratch, 0)
    Path('fail').touch()
    stop(scratch, 2)
    assert (state / 'count').read_text().strip() == '1'
    assert len(Path('calls').read_text().splitlines()) == 9


@pytest.mark.parametrize('where', ['content', 'filename', 'message'])
def test_history(scratch, where):
    Path('legacy').unlink()
    scratch('git', 'add', '-u')
    stop(scratch, 0)
    target = Path('..') / (PRIVATE if where == 'filename' else 'other')
    target.write_text(PRIVATE if where == 'content' else '')
    scratch('git', 'add', str(target))
    if where != 'message':
        stop(scratch, 2)
        pre(scratch, 'git push origin pt/demo', 2)
    scratch('git', 'commit', '-qm', PRIVATE if where == 'message' else 'intermediate')
    scratch('git', 'rm', '-q', str(target))
    scratch('git', 'commit', '-qm', 'removed')
    stop(scratch, 2)
    pre(scratch, 'git push origin pt/demo', 2)
    scratch('git', 'update-ref', '-d', BASE)
    stop(scratch, 2)


def test_launch(scratch):
    home = Path.cwd().parents[2]
    tools = home / '.local/bin'
    script(tools / 'tmux', 'test "$1" = new-session')
    for agent in ('claude', 'codex'):
        script(tools / agent, 'echo "$PWD:$PT_SESSION"; cat >/dev/null')
    env = dict(PATH=f'{tools}:{os.defpath}')
    spec = home / 'brief.md'
    spec.write_text('work for @NAME@')
    launch = [ROOT / 'orchestration/launch.sh', 'demo', spec, 'fixture', '1']
    patterns = home / 'pt-local/deny-patterns.txt'
    patterns.unlink()
    scratch(*launch, code=1, **env)
    for agent, cwd in [('codex', Path.cwd().parent), ('claude', Path.cwd())]:
        if agent == 'claude':
            patterns.write_text(PRIVATE)
        scratch(*launch, AGENT=agent, **env)
        scratch(home / 'pt-logs/demo.run.sh', **env)
        assert (home / 'pt-logs/demo.jsonl').read_text().splitlines()[-1] == f'{cwd}:demo'
        assert 'work for demo' in Path('sessions/demo/PROMPT.md').read_text()
