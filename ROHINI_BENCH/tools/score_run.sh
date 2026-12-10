#!/usr/bin/env bash
# Scores a Rohini Bench run (LLM judge through Rohini gateway) with the backend's synthetic-only provider settings.
# The provider key comes from the backend environment (in this cloud session the network proxy injects it;
# the value below is a placeholder that is replaced in transit and never a real secret).
set -euo pipefail
cd "$(dirname "$0")/../.."
export ADVISORAI_DATA_MODE=synthetic_only
export ADVISORAI_AI_PROVIDER="${ADVISORAI_AI_PROVIDER:-openai}"
export ADVISORAI_OPENAI_API="${ADVISORAI_OPENAI_API:-chat}"
export ADVISORAI_OPENAI_SYNTHETIC_ONLY=true
export ADVISORAI_AI_REASONING_EFFORT="${ADVISORAI_AI_REASONING_EFFORT:-low}"
export ADVISORAI_SYSTEM_DATABASE_URL="postgresql+asyncpg://unused.invalid/none"  # settings check only; never connected (runner uses its own budget-capped gateway)
export OPENAI_API_KEY="${OPENAI_API_KEY:-proxy-injected-placeholder}"
exec backend/.venv/bin/python ROHINI_BENCH/tools/score_run.py "$@"
