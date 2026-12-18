#!/usr/bin/env python3
"""Usage: python3 -B tools/steer10/freeze_check.py REF PATH [PATH ...] [--observed OBSERVED.tsv]

Read-only freeze chronology for steering. For each PATH on REF (e.g. origin/pt/codex-ga3-10), print every commit that
touched it (oldest first) with author/committer time, the blob SHA-256 at that commit, and, if OBSERVED.tsv is given
(lines: local_epoch<TAB>branch<TAB>short_hash, written by tools/steer10/watch_origin.sh), the first time steering saw
that commit (or a descendant) on origin. Shared-reflog entries for the remote-tracking ref are printed too, as an
upper bound on when the fetch saw it. Nothing is written.
"""
import hashlib
import subprocess
import sys


def git(*args):
    return subprocess.run(('git',) + args, check=True, stdout=subprocess.PIPE).stdout


def main(argv):
    observed_path = None
    if '--observed' in argv:
        i = argv.index('--observed')
        observed_path = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    ref, paths = argv[0], argv[1:]
    seen = []
    if observed_path:
        for line in open(observed_path):
            parts = line.rstrip('\n').split('\t')
            if len(parts) >= 3:
                seen.append((float(parts[0]), parts[1], parts[2]))
    for path in paths:
        full = path if path.startswith('polymorphic-tensile/') else 'polymorphic-tensile/' + path
        log = git('log', '--reverse', '--format=%H %ct %ci', ref, '--', ':(top)' + full).decode().split('\n')
        print(f'== {path}')
        for line in filter(None, log):
            commit, epoch, *stamp = line.split()
            try:
                blob = git('show', f'{commit}:{full}')
                digest = hashlib.sha256(blob).hexdigest()
            except subprocess.CalledProcessError:
                digest = 'deleted'
            first = None
            for t, _, short in sorted(seen):
                probe = subprocess.run(['git', 'merge-base', '--is-ancestor', commit, short], stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL)
                if probe.returncode == 0:
                    first = t
                    break
            obs = '' if first is None else f' first_seen_local={first:.0f} (+{first - int(epoch):.0f}s)'
            print(f'  {commit[:11]} {" ".join(stamp)} sha256={digest[:16]}{obs}')
    reflog = git('reflog', 'show', '--date=iso', '--format=%h %gd %gs', ref).decode().strip().split('\n')
    print('reflog (most recent first, up to 8):')
    for line in reflog[:8]:
        print('  ' + line)


if __name__ == '__main__':
    main(sys.argv[1:])
