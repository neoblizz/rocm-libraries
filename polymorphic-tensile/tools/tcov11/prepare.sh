#!/usr/bin/env bash
# Usage: tools/tcov11/prepare.sh EMPTY_DIR abi1|abi2v|abi4m|abi4p
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
case $2 in
  abi1|abi2v) "$here/../cover11/prepare.sh" "$1" "$2" ;;
  abi4m|abi4p)
    "$here/../cover11/prepare.sh" "$1" abi1
    patch --batch --fuzz=0 -p1 -d "$1" < "$here/mixed.patch"
    if [[ $2 == abi4p ]]; then
        patch --batch --fuzz=0 -p1 -d "$1" < "$here/plain.patch"
    fi
    ;;
  *) exit 2 ;;
esac
