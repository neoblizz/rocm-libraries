"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.clear PUBLICATION. D13 and sweep-priority check."""

from datetime import datetime
from pathlib import Path
import re
import sys

from graph_origami.evidence import git, parse, require


def outstanding(files):
    names = set(files)
    return sorted(name.split('-')[0] for name in names if re.fullmatch(r'p\d+-plan\.json', name)
                  and name.replace('-plan.json', '-labels.jsonl') not in names
                  and name.replace('-plan.json', '-terminal.json') not in names)


def clear(publication):
    now = datetime.now().astimezone()
    require((now - datetime.fromisoformat(publication['pushed'])).total_seconds() >= 62, 'D13 margin')
    ref = 'origin/pt/codex-sweep12p'
    tip = git('rev-parse', ref)
    files = git('ls-tree', '--name-only', tip + ':polymorphic-tensile/graph/codex-sweep12p').splitlines()
    require('p10-labels.jsonl' in files and not outstanding(files), 'yield to sweep: ' + str(outstanding(files)))
    print('sweep clear', tip[:12], now.isoformat())


if __name__ == '__main__':
    clear(parse(Path(sys.argv[1]).read_bytes()))
