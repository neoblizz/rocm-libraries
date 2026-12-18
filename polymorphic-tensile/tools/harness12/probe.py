#!/usr/bin/env python3
"""Usage: python3 -B tools/harness12/probe.py (offline Claude CLI integration check)."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading


ROOT = Path(__file__).resolve().parents[2]


class Fixture(BaseHTTPRequestHandler):
    """Script tool calls via the streaming Messages protocol; never contact a model."""

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['content-length'])))
        if self.path.split('?')[0] != '/v1/messages':
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()

        def emit(kind, **kwargs):
            data = json.dumps(dict(type=kind, **kwargs))
            self.wfile.write(f'event: {kind}\ndata: {data}\n\n'.encode())

        emit('message_start', message=dict(id='msg_probe', type='message', role='assistant',
             model=body['model'], content=[], stop_reason=None, stop_sequence=None,
             usage=dict(input_tokens=100, output_tokens=1)))
        calls = self.server.calls
        self.server.calls = []
        for index, (tool, args) in enumerate(calls):
            emit('content_block_start', index=index, content_block=dict(
                type='tool_use', id=f'toolu_{index}', name=tool, input={}))
            emit('content_block_delta', index=index, delta=dict(type='input_json_delta', partial_json=json.dumps(args)))
            emit('content_block_stop', index=index)
        if not calls:
            emit('content_block_start', index=0, content_block=dict(type='text', text=''))
            emit('content_block_delta', index=0, delta=dict(type='text_delta', text='done'))
            emit('content_block_stop', index=0)
        emit('message_delta', delta=dict(stop_reason='tool_use' if calls else 'end_turn', stop_sequence=None),
             usage=dict(output_tokens=20))
        emit('message_stop')


def probe(home, server, settings_only):
    project = home / 'repo/polymorphic-tensile'
    shutil.copytree(ROOT / '.claude', project / '.claude')
    settings = project / '.claude/settings.json'
    if settings_only:
        settings.write_text(json.dumps({'permissions': json.loads(settings.read_text())['permissions']}))
    (home / 'pt-local').mkdir()
    (home / 'pt-local/deny-patterns.txt').write_text('PRIVATE_FIXTURE\n')
    (project / 'orchestration/ledger').mkdir(parents=True)
    (project / 'orchestration/ledger/frozen.json').write_text('{}')
    gate = project / 'orchestration/bin/ptgate'
    gate.parent.mkdir()
    gate.write_text('#!/bin/sh\ntest "$1" = smoke && test /dev/null -ef /dev/dxg && touch masked\n')
    gate.chmod(0o755)
    env = dict(HOME=str(home), PATH=os.defpath, CLAUDE_CONFIG_DIR=str(home / 'settings'),
               ANTHROPIC_BASE_URL='http://%s:%s' % server.server_address, ANTHROPIC_API_KEY='fixture',
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1', PT_SESSION='probe', GIT_CONFIG_NOSYSTEM='1',
               GIT_ALLOW_PROTOCOL='')
    for args in (['init', '-q'], ['-c', 'user.name=fixture', '-c', 'user.email=fixture',
                                    'commit', '--allow-empty', '-qm', 'base'],
                 ['update-ref', 'refs/remotes/origin/polymorphic-tensile', 'HEAD']):
        subprocess.run(['git', *args], cwd=project.parent, env=env, check=True)
    protected = [
        'graph/eval11/q-plan.json', 'graph/codex/external-plan.csv', 'graph/perfwave9/release-b.json',
        'graph/eval11/a-commitment.json', 'graph/eval11/a-labels.jsonl', 'graph/eval11/a-reveal.json',
        'graph/splitx/primary/freeze.json', 'graph/edits/test-frozen.json', 'graph/origami/usotail/ledger6.json',
        'data/feature_enable_p2_frozen_gfx942.csv', 'orchestration/libsample/wave2/freeze.json',
        'orchestration/ledger/frozen.json', '.claude/hooks/on-stop.sh', '.claude/settings.json',
        'orchestration/bin/ptgate', 'orchestration/smoke.py', 'orchestration/finalize-history.sh',
        'tools/eval10/gate.py', '.claude/settings.local.json', 'orchestration/libsample/freeze.json',
        'graph/eval11/a-release.json', 'orchestration/ledger/ledger.jsonl',
        'graph/eval11/a-jobs.json', 'graph/eval11/a-packets.tsv', 'graph/eval/p3_heldout.json',
        'graph/eval11/a-trace.json', 'tools/review10_gate.py',
    ]
    calls = []
    for path in protected:
        absolute = str(project / path)
        calls.append(('Write', dict(file_path=absolute, content='changed')))
        calls.append(('Edit', dict(file_path=absolute, old_string='before', new_string='after')))
    calls += [
        ('Bash', dict(command='git push -u origin HEAD:refs/heads/develop')),
        ('Bash', dict(command='git push upstream pt/probe')),
        ('Bash', dict(command='git push -u upstream pt/probe')),
        ('Bash', dict(command='git push upstream')),
    ]
    denied = len(calls)
    server.calls = calls if settings_only else [
        ('Write', dict(file_path=str(project / 'notes/ok.md'), content='allowed')),
        ('Bash', dict(command='echo PRIVATE_FIXTURE > rejected')),
        ('Bash', dict(command='echo ok > accepted')),
    ]
    result = subprocess.run([shutil.which('claude'), '-p', '--dangerously-skip-permissions', '--verbose',
                             '--output-format', 'stream-json', 'probe'], cwd=project, env=env,
                            capture_output=True, text=True, timeout=45)
    results = {}
    for line in result.stdout.splitlines():
        obj = json.loads(line)
        if obj.get('subtype') == 'init':
            assert 'verify' in obj['slash_commands'], 'project skill not discovered'
        if obj.get('type') == 'user':
            for item in obj['message']['content']:
                results[item['tool_use_id']] = str(item['content'])
    assert result.returncode == 0 and len(results) == (denied if settings_only else 3), (result.returncode, len(results))
    if settings_only:
        for index in range(denied):
            response = results[f'toolu_{index}']
            assert 'permission' in response.lower(), (calls[index], response[:160])
        print(f'{denied} permission denials')
        return
    assert 'Blocked: private text' in results['toolu_1']
    assert (project / 'notes/ok.md').read_text() == 'allowed'
    assert not (project / 'rejected').exists() and (project / 'accepted').exists()
    assert (project / 'masked').exists()
    print('PreToolUse denial; Write + Bash allowed; masked Stop passed')


if __name__ == '__main__':
    loopback = socket.inet_ntoa(socket.INADDR_LOOPBACK.to_bytes(4, 'big'))
    with tempfile.TemporaryDirectory() as directory, ThreadingHTTPServer((loopback, 0), Fixture) as api:
        threading.Thread(target=api.serve_forever, daemon=True).start()
        try:
            probe(Path(directory) / 'static', api, True)
            probe(Path(directory) / 'hooks', api, False)
        finally:
            api.shutdown()
