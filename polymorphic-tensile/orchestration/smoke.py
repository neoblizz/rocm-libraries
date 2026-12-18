"""Usage: orchestration/bin/ptgate smoke (isolated CPU-only pytest suites)."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
BASE = 'e10dc9621408af189cd337e3bd4980067c103ba5'


def replay(root):
    """Current tests and readers, but the exact graph and evaluator used for frozen prices."""
    shutil.copytree(ROOT / 'tools', root / 'tools', ignore=shutil.ignore_patterns('__pycache__'))
    (root / 'graph').mkdir()
    for path in (ROOT / 'graph').iterdir():
        if path.name != 'graph-v2.json':
            (root / 'graph' / path.name).symlink_to(path)
    for name in ('graph/graph-v2.json', 'tools/graph_core.py'):
        blob = f'{BASE}:polymorphic-tensile/{name}'
        (root / name).write_bytes(subprocess.check_output(['git', 'show', blob], cwd=ROOT))
    for directory in ('data', 'orchestration'):
        (root / directory).symlink_to(ROOT / directory)


def run(suite):
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        root = ROOT
        paths = [ROOT / 'tools']
        if suite in ('tools/chanphase', 'tools/kstart', 'tools/demand', 'tools/detaxis', 'tools/usotail'):
            paths.append(ROOT / 'tools/demand')
        if suite == 'tools/underfill':
            paths.append(Path.home() / 'pt-data/codex-underfill/ext/py')
        if suite in ('tools/graph_origami', 'tools/kstart'):
            root = Path(temp) / 'polymorphic-tensile'
            replay(root)
            paths = [root / path.relative_to(ROOT) for path in paths]
            binding = 'codex-kstart/backend' if suite == 'tools/kstart' else 'codex-origami/stock'
            paths.append(Path.home() / 'pt-data' / binding / 'py')
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, paths)))
        if os.environ.get('PYTHONPATH'):
            env['PYTHONPATH'] += os.pathsep + os.environ['PYTHONPATH']
        mode = 'importlib' if suite == 'tools/kstart' else 'append'
        result = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-x', '--no-header', '--tb=short',
                                 f'--import-mode={mode}', '-p', 'no:cacheprovider', suite], env=env, cwd=root,
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return suite, result.returncode, result.stdout


def main():
    suites = ['orchestration/tests', *sorted(map(str, Path('tools').glob('test_*.py'))),
              *sorted({str(test.parent) for test in Path('tools').glob('*/test_*.py')})]
    suites.sort(key=lambda suite: suite not in ('tools/steer7', 'tools/graph_viz'))
    with ThreadPoolExecutor(max_workers=8 if os.environ.get('PT_STOP_SMOKE') == '1' else 4) as pool:
        results = list(pool.map(run, suites))
    failed = [(name, output) for name, code, output in results if code]
    passed = sum(int(count) for _, _, output in results for count in re.findall(r'\b(\d+) passed\b', output))
    print(f'{len(suites)} suites, {len(failed)} failed; {passed} tests passed')
    for name, output in failed[:5]:
        lines = output.splitlines()
        reason = next((line for line in lines if line.startswith(('E ', 'INTERNALERROR> ', 'FAILED ', 'ERROR '))),
                      lines[-1] if lines else 'no output')
        print(f'{name}: {reason[:210]}')
    return int(bool(failed))


if __name__ == '__main__':
    sys.exit(main())
