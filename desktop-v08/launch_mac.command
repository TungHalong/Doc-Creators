#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
PYTHON="${DC_PYTHON:-.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then
  echo 'Missing local Python environment. Follow RELEASE_V08.md to install dependencies.' >&2
  exit 1
fi
exec "$PYTHON" app_v08.py "$@"
