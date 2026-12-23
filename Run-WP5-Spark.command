#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/Library/Frameworks/Python.framework/Versions/3.13/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
python=python3
if [[ -x .venv/bin/python ]]; then python=.venv/bin/python; fi
if ! "$python" -c 'import pyspark' 2>/dev/null; then
  version=$("$python" -c 'import sys; print("python%d.%d"%sys.version_info[:2])')
  lib="$HOME/Downloads/pyspark1/.venv/lib/$version/site-packages"
  if [[ -d "$lib/pyspark" ]]; then export PYTHONPATH="$lib${PYTHONPATH:+:$PYTHONPATH}"; fi
fi
export SPARK_LOCAL_IP=127.0.0.1
export PYSPARK_PYTHON="$(command -v "$python")"
export PYSPARK_SUBMIT_ARGS='--master local[2] --conf spark.ui.enabled=false pyspark-shell'
"$python" python/runner/wp5.py --engine spark
