#!/bin/bash
# Run on the target Apple Silicon Mac; no automatic dependency download.
set -euo pipefail
cd "$(dirname "$0")"
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || { echo 'Requires Apple Silicon macOS' >&2; exit 2; }
PYTHON="${DC_PYTHON:-.venv/bin/python}"
[[ -x "$PYTHON" ]] || { echo 'Set up the local environment first' >&2; exit 2; }
"$PYTHON" -c 'import platform,tkinter,docx,openpyxl,pypdf,cryptography,PyInstaller; assert platform.machine()=="arm64"'
"$PYTHON" -m unittest discover -s tests -q
[[ ! -e dist-v08 && ! -e build-v08 && ! -e DocCreatorsAI.spec ]] || { echo 'Existing build output; choose a clean copy of the source' >&2; exit 2; }
"$PYTHON" -m PyInstaller --noconfirm --onedir --windowed --name DocCreatorsAI --distpath dist-v08 --workpath build-v08 --add-data 'style_data:style_data' --add-data 'benchmarks:benchmarks' app_v08.py
echo 'Build created; launch and test on target Mac. Not signed/notarized or approved for restricted documents.'
