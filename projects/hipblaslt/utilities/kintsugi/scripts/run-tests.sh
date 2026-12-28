#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: run-tests.sh [tensilelite] [utility] [-- PYTEST ARGUMENTS]
#
# Run the Kintsugi suites on the CPU in the environment of test-env.sh: the TensileLite
# half (tensilelite/Kintsugi/tests), then the utility (utilities/kintsugi/tests). Without
# a suite name both run. Each suite prints its pytest summary line, the reasons tests
# were skipped with counts, and every failure; the exit status is nonzero if a suite
# failed or timed out. Needs GNU timeout.
#
#   KINTSUGI_TEST_TIMEOUT  seconds allowed per suite (default 1800)

set -u
source "$(dirname "${BASH_SOURCE[0]}")/test-env.sh" || exit 2

suites=()
while [ $# -gt 0 ]; do
    case "$1" in
        tensilelite | utility) suites+=("$1") ;;
        --) shift; break ;;
        *) echo "usage: run-tests.sh [tensilelite] [utility] [-- PYTEST ARGUMENTS]" >&2; exit 2 ;;
    esac
    shift
done
[ ${#suites[@]} -gt 0 ] || suites=(tensilelite utility)

log=$(mktemp) || exit 2
trap 'rm -f "$log"' EXIT
status=0
for suite in "${suites[@]}"; do
    case "$suite" in
        tensilelite) directory=tensilelite tests=tensilelite/Kintsugi/tests ;;
        utility) directory=utilities tests=kintsugi/tests ;;
    esac
    (cd "$kintsugi_hipblaslt/$directory" &&
        timeout --kill-after=30 "${KINTSUGI_TEST_TIMEOUT:-1800}" \
            python3 -m pytest -q -rfEs --color=no -p no:cacheprovider "$tests" "$@") >"$log" 2>&1
    result=$?
    summary=$(grep -E '^(=+ )?([0-9]+ (passed|failed|skipped|deselected|errors?)|no tests ran)' "$log" | tail -1)
    echo "$suite: ${summary:-no pytest summary}"
    # One line per skip reason; the name of a missing shipped logic file is dropped.
    sed -nE 's/^SKIPPED \[([0-9]+)\] [^ ]+: (.*)$/\1 \2/p' "$log" |
        sed -E 's/(requires the shipped logic file) .*/\1/' |
        awk '{ n = $1; $1 = ""; count[$0] += n } END { for (r in count) print "  skipped " count[r] ":" r }' |
        sort
    grep -E '^(FAILED|ERROR) ' "$log"
    if [ $result -ne 0 ]; then
        if [ $result -eq 124 ] || [ $result -eq 137 ]; then
            echo "$suite: timed out"
        elif ! grep -qE '^(FAILED|ERROR) ' "$log"; then
            echo "$suite: pytest exited with $result:"
            tail -n 15 "$log" | sed 's/^/  /'
        fi
        status=1
    fi
done
exit $status
