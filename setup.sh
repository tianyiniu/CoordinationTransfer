#!/usr/bin/env bash
# Install the experiment packages into the current Python environment.
set -euo pipefail
cd "$(dirname "$0")"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' ||
    { echo "Python 3.12 or newer is needed. The active one is $(python3 --version) at $(command -v python3)." >&2; exit 1; }
python3 -m pip install -r requirements.txt
