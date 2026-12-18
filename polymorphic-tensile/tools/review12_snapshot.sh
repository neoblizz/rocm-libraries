#!/usr/bin/env bash
# Usage: tools/review12_snapshot.sh REV [COMMAND ...] (default: masked ptgate smoke).
set -euo pipefail
root=$(git rev-parse --show-toplevel)
revision=$(git rev-parse --verify "${1:?commit required}^{commit}")
shift
if (($# == 0)); then set -- orchestration/bin/ptgate smoke; fi
parent="$HOME/pt-data/codex-review-13"
mkdir -p "$parent"
scratch=$(mktemp -d "$parent/snapshot-XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
git init -q "$scratch"
export GIT_ALTERNATE_OBJECT_DIRECTORIES="$(git -C "$root" rev-parse --path-format=absolute --git-path objects)"
git -C "$scratch" update-ref --no-deref HEAD "$revision"
git -C "$root" for-each-ref --format='update %(refname) %(objectname)' refs/remotes/origin/pt refs/remotes/origin/polymorphic-tensile |
    git -C "$scratch" update-ref --stdin
for tree in projects shared; do
    git -C "$root" diff --quiet "$revision" HEAD -- "$tree"
    mkdir "$scratch/$tree"
done
git -C "$scratch" restore --source=HEAD --staged --worktree -- polymorphic-tensile
cd "$scratch/polymorphic-tensile"
printf 'snapshot %.12s\n' "$revision"
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unshare -rm sh -ec '
    mount --bind /dev/null /dev/dxg
    test /dev/dxg -ef /dev/null
    for tree in projects shared; do
        mount --bind "$1/$tree" "../$tree"
        mount -o remount,bind,ro "../$tree"
    done
    shift
    exec "$@"
' masked "$root" "$@"
