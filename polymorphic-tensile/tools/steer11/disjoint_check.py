#!/usr/bin/env python3
"""Usage: python3 -B tools/steer11/disjoint_check.py PANEL_REF PLAN_PATH [--against REF ...] [--allow PREFIX ...]
                                                   [--fields id,uid,body,symbol,problem]

Steering's independent disjointness spot check of a registered held-out panel (read-only).
Reads PLAN_PATH (repo-relative, e.g. polymorphic-tensile/graph/eval11/a-plan.json) at PANEL_REF and takes the identity
tokens of every row (default fields id, uid, body, symbol, problem). It then searches
  (1) the checked-out polymorphic-tensile/ tree of this worktree (the merged base plus steering's own commits) with
      GNU grep, fixed strings, and
  (2) for each --against REF, only the lines that REF adds relative to this worktree's HEAD (git diff HEAD REF).
Files under an --allow prefix (the panel's own registration and its declared forecasts) are reported separately and not
counted as hits. Prints per-field hit counts and up to 20 example hits. A problem token is a shape key
("arch|M|N|K|batch"), so a problem hit means that shape was used before, not necessarily the same kernel.
Exit status 1 if any counted hit.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from collections import Counter

TOP = subprocess.run(('git', 'rev-parse', '--show-toplevel'), check=True, stdout=subprocess.PIPE,
                     text=True).stdout.strip()


def run(*args):
    return subprocess.run(args, check=False, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                          cwd=TOP).stdout


def tally(pairs, owner, allow, label):
    hits, allowed, examples, seen = Counter(), Counter(), [], set()
    for path, token in pairs:
        if token not in owner or (path, token) in seen:
            continue
        seen.add((path, token))
        counted = not any(path.startswith(prefix) for prefix in allow)
        bucket = hits if counted else allowed
        for field in owner[token]:
            bucket[field] += 1
        if counted and len(examples) < 20:
            examples.append(f'{path}: {"/".join(sorted(owner[token]))} {token[:24]}')
    print(f'{label}: hits={dict(hits) or 0} allowed={dict(allowed) or 0}')
    for example in examples:
        print('  ' + example)
    return sum(hits.values())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('panel_ref')
    parser.add_argument('plan_path')
    parser.add_argument('--against', nargs='*', default=[])
    parser.add_argument('--allow', nargs='*', default=[])
    parser.add_argument('--fields', default='id,uid,body,symbol,problem')
    args = parser.parse_args()
    plan = json.loads(run('git', 'show', f'{args.panel_ref}:{args.plan_path}'))
    rows = plan['rows'] if isinstance(plan, dict) else plan
    fields = args.fields.split(',')
    owner = {}
    for row in rows:
        for field in fields:
            value = row.get(field)
            if isinstance(value, str) and len(value) >= 8:
                owner.setdefault(value, set()).add(field)
    print(f'panel rows={len(rows)} tokens={len(owner)} fields={",".join(fields)} head={run("git", "rev-parse", "--short=11", "HEAD").strip()}')
    total = 0
    with tempfile.NamedTemporaryFile('w', suffix='.tokens') as handle:
        handle.write('\n'.join(sorted(owner)) + '\n')
        handle.flush()
        out = run('grep', '-r', '-F', '-o', '-a', '-H', '--exclude-dir=.git', '-f', handle.name, 'polymorphic-tensile')
        pairs = [line.rsplit(':', 1) for line in out.splitlines() if ':' in line]
        total += tally(pairs, owner, args.allow, 'worktree polymorphic-tensile/ (base + steering)')
        for ref in args.against:
            diff = run('git', 'diff', '--unified=0', '--no-color', 'HEAD', ref, '--', 'polymorphic-tensile')
            path, added = None, []
            for line in diff.splitlines():
                if line.startswith('+++ '):
                    path = line[6:] if line.startswith('+++ b/') else None
                elif line.startswith('+') and path:
                    added.append((path, line[1:]))
            matcher = subprocess.run(('grep', '-F', '-o', '-n', '-a', '-f', handle.name), input='\n'.join(
                text for _, text in added), stdout=subprocess.PIPE, text=True, check=False).stdout
            pairs = []
            for line in matcher.splitlines():
                number, _, token = line.partition(':')
                pairs.append((added[int(number) - 1][0], token))
            total += tally(pairs, owner, args.allow, f'{ref} (lines added vs HEAD)')
    sys.exit(1 if total else 0)


if __name__ == '__main__':
    main()
