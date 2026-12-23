#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/Library/Frameworks/Python.framework/Versions/3.13/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
umask 077
python=python3
if [[ -x .venv/bin/python ]]; then python=.venv/bin/python; fi
"$python" -c 'import pandas, pyarrow, oracledb'
"$python" shared/check_inputs.py oracle/raw/source
profile=retailx-wp2
container=retailx-wp2-db
if ! colima status --profile "$profile" >/dev/null 2>&1; then
  free=$(df -k "$HOME" | awk 'END {print $4}')
  if [[ "$free" -lt 10485760 && ! -d "$HOME/.colima/$profile" ]]; then
    echo "Low disk space. I recommend 10 GiB free before creating a VM and pulling Oracle."
    read -r -p "Continue with limited space? [y/N] " answer
    [[ "$answer" == y || "$answer" == Y ]] || exit 1
  fi
  colima start --profile "$profile" --activate=false --memory 4 --cpu 2 --disk 24
fi
export DOCKER_HOST="unix://$HOME/.colima/$profile/docker.sock"
unset DOCKER_CONTEXT
docker info >/dev/null
if docker container inspect "$container" >/dev/null 2>&1; then
  [[ "$(docker inspect --format '{{index .Config.Labels "retailx.wp2"}}' "$container")" == "local" ]] || exit 1
  docker start "$container" >/dev/null
else
  docker run -d --name "$container" --label retailx.wp2=local \
    -p 127.0.0.1:11521:1521 -e ORACLE_RANDOM_PASSWORD=yes \
    -v retailx-wp2-data:/opt/oracle/oradata gvenzl/oracle-free:23-slim
fi
echo "Waiting for FREEPDB1..."
for ((i=0; i<120; i++)); do
  if docker exec "$container" healthcheck.sh >/dev/null 2>&1; then
    exec "$python" python/runner/local_oracle.py
  fi
  sleep 5
done
echo "Oracle did not become ready in ten minutes. No data was removed."
exit 1
