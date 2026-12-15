#!/usr/bin/env bash
# Run a command holding the exclusive the workstation GPU lock. Usage: gpu-lock.sh [-w SECONDS] CMD...
mkdir -p "$HOME/pt-locks"; W=3600
[ "$1" = "-w" ] && { W="$2"; shift 2; }
exec flock -w "$W" "$HOME/pt-locks/gpu-local.lock" "$@"
