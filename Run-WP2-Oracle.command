#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PATH="/Library/Frameworks/Python.framework/Versions/3.13/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
python=python3
if [[ -x .venv/bin/python ]]; then python=.venv/bin/python; fi
"$python" python/runner/native_wp2.py
