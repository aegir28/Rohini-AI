#!/usr/bin/env bash
# Kill-switch drill, offline part: proves in the test suite that ADVISORAI_NEW_CASES_ENABLED=false answers 423 on new
# cases, uploads and chat, and that reading stays open. No network, no real service.
# The LIVE part (flip the variable on the host, check the paused message in the app, flip back) is done by a person,
# see company/launch/gates/incident-backup-rollback-runbook.md section 5. Optional: BASE_URL=<your own test backend>
# adds a health probe (GET only).
set -uo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$root/backend" || exit 1
echo "[offline] kill switch and invite gate tests"
uv run --locked pytest tests/unit/test_launch_gate.py tests/unit/test_chat_kill_switch.py -q -p no:cacheprovider 2>&1 | tail -4
rc=${PIPESTATUS[0]}
if [ -n "${BASE_URL:-}" ]; then
  echo "[live probe] GET $BASE_URL/api/v1/health"
  curl -s -o /dev/null -w "%{http_code}\n" --max-time 20 "$BASE_URL/api/v1/health"
fi
exit "$rc"
