#!/bin/bash
# Run locally on the target Apple Silicon Mac; no automatic dependency download.
set -euo pipefail
cd "$(dirname "$0")"
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || { echo 'Requires Apple Silicon macOS' >&2; exit 2; }
PYTHON="${DC_PYTHON:-.venv/bin/python}"
[[ -x "$PYTHON" ]] || { echo 'Set up the local environment first' >&2; exit 2; }
"$PYTHON" -c 'import platform,tkinter,docx,openpyxl,pypdf,cryptography,PyInstaller; assert platform.machine()=="arm64"'
"$PYTHON" -m unittest discover -s tests -q
[[ ! -e dist-v09 && ! -e build-v09 && ! -e DocCreatorsAI_V09.spec ]] || { echo 'Existing build output; choose a clean source copy' >&2; exit 2; }
"$PYTHON" -m PyInstaller --noconfirm --onedir --windowed --name DocCreatorsAI_V09 --distpath dist-v09 --workpath build-v09 --add-data 'style_data:style_data' --add-data 'benchmarks:benchmarks' --add-data 'register_examples_v09.json:.' app_v09.py
echo 'Build created; run target tests. Not signed/notarized or approved for restricted documents.'
