#!/usr/bin/env bash
# Supervised local development. No DB migrations, installs or automatic paid
# calls unless --news is explicitly selected. Stop everything with Ctrl+C.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: bash scripts/run_local.sh [--news] [--plan]
  --news  Start budgeted continuous RSS collection (144 analysis calls/day,
          max 6 per cycle, every 15 minutes). Requires the prepared schema.
  --plan  Print the launch plan only; no processes, DB or network access.
Optional: SYNAPTIX_PYTHON=/path/to/venv/bin/python
The app binds to loopback only. No public deployment or schema changes.
EOF
}
news=0
plan=0
for arg in "$@"; do
  case "$arg" in
    --news) news=1 ;;
    --plan) plan=1 ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
done
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
python_bin=${SYNAPTIX_PYTHON:-"$root/../venv/bin/python"}
printf 'Synaptix local launch: API 127.0.0.1:8000, frontend 127.0.0.1:3000.\n'
if [[ "$news" == 1 ]]; then
  printf 'News collection requested: 15-minute interval, 48/day, max 4/cycle.\n'
else
  printf 'News collection disabled; no scheduled paid calls.\n'
fi
if [[ "$plan" == 1 ]]; then exit 0; fi
if [[ ! -x "$python_bin" ]]; then
  printf 'Python virtual environment not found. Set SYNAPTIX_PYTHON to the existing venv Python.\n' >&2
  exit 1
fi
if [[ ! -x "$root/node_modules/.bin/next" ]]; then
  printf 'Frontend dependencies not installed. Run npm ci in the repository first.\n' >&2
  exit 1
fi
# Never silently start a second local instance on an alternate port.
"$python_bin" - <<'PY'
import socket
for port in (8000, 3000):
    with socket.socket() as sock:
        try:
            sock.bind(('127.0.0.1', port))
        except OSError:
            raise SystemExit(f'Local port {port} is already in use. Stop the previous app instance.')
PY
if [[ "$news" == 1 ]]; then
  # Check the precise configured target database and key before any paid work.
  (cd "$root/backend" && SYNAPTIX_ENABLE_AUTO_REFRESH=1 "$python_bin" - <<'PYTHON'
from refresh_news import preflight, RefreshPreflightError
try:
    preflight(continuous=True, max_ai_calls=6)
except RefreshPreflightError as error:
    raise SystemExit(str(error)) from None
except Exception as error:
    raise SystemExit(f'News prerequisite check failed: {type(error).__name__}') from None
PYTHON
  )
fi
pids=()
cleanup() {
  trap - EXIT INT TERM
  if [[ ${#pids[@]} -gt 0 ]]; then
    for pid in "${pids[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done
    for pid in "${pids[@]}"; do wait "$pid" 2>/dev/null || true; done
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
# Loads the local search models now, so the first question is not slow.
(cd "$root/backend" && SYNAPTIX_WARM_LOCAL_MODELS=${SYNAPTIX_WARM_LOCAL_MODELS:-1} exec "$python_bin" -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log) &
pids+=("$!")
(cd "$root" && exec ./node_modules/.bin/next dev --hostname 127.0.0.1 --port 3000) &
pids+=("$!")
if [[ "$news" == 1 ]]; then
  (cd "$root/backend" && SYNAPTIX_ENABLE_AUTO_REFRESH=1 exec "$python_bin" refresh_news.py --apply --continuous --interval-minutes 15 --daily-ai-budget 144 --max-ai-calls 6 --max-age-hours 168) &
  pids+=("$!")
fi
printf 'Open http://localhost:3000 after startup. Ctrl+C stops the local stack.\n'
while true; do
  for pid in "${pids[@]}"; do
    if ! kill -0 "$pid" 2>/dev/null; then
      printf 'A local service exited. Stopping the remaining services; inspect the preceding error.\n' >&2
      exit 1
    fi
  done
  sleep 1
done
