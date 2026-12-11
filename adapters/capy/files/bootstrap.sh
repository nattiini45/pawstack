#!/usr/bin/env bash
# Idempotent Capy.ai Drive bootstrapper for pawstack.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
SCOPE="user"
DRIVE="${PAWSTACK_CAPY_DRIVE:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --scope) SCOPE="$2"; shift 2 ;;
    --drive) DRIVE="$2"; shift 2 ;;
    -h|--help) echo "Usage: bash bootstrap.sh [--scope user|org] [--drive <path>]"; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done
if [ -z "$DRIVE" ]; then
  matches=("$HOME/.capy/drive/${SCOPE}-"*)
  [ "${#matches[@]}" -eq 1 ] && [ -d "${matches[0]}" ] || { echo "Pass --drive <path> explicitly" >&2; exit 1; }
  DRIVE="${matches[0]}"
fi
python3 -B "$SCRIPT_DIR/../../scripts/install.py" --host capy --target-dir "$DRIVE"
