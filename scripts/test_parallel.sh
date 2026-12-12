#!/usr/bin/env bash
# test:parallel - runs the authenticated API suite in parallel with pytest-xdist.
#
#   scripts/test_parallel.sh                 2 workers, grouped by module (recommended)
#   scripts/test_parallel.sh -n 4            more workers (more risk of GitHub rate limits)
#   scripts/test_parallel.sh -m smoke        any extra argument is passed to pytest
#
# --dist loadscope keeps every module on one worker, so module-scoped fixtures are not split.
# Without a user -n, 2 workers are used. tests/poc and tests/core are excluded: the POCs burn the
# anonymous 60 req/h quota and the unit tests are faster sequentially.
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ -x ".venv/bin/python" ]]; then
  PYTHON=".venv/bin/python"
else
  PYTHON="${PYTHON:-python3}"
fi

workers_args=(-n 2)
for argument in "$@"; do
  if [[ "$argument" == -n* ]]; then
    workers_args=()
  fi
done

exec "$PYTHON" -m pytest "${workers_args[@]}" --dist loadscope \
  --ignore=tests/poc --ignore=tests/core -m "not no_token" "$@"
