#!/bin/bash
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$SCRIPT_DIR/.print-venv/bin/python3"
if [[ ! -x "$PYTHON" ]]; then
  echo 'Set up dependencies first (from the script directory):' >&2
  echo 'python3 -m venv .print-venv' >&2
  echo '.print-venv/bin/pip install .' >&2
  exit 1
fi
exec "$PYTHON" "$SCRIPT_DIR/print_labels.py" "$@"
