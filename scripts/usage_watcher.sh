#!/bin/zsh
# usage_watcher.sh — OpenCode Go allowance MONITOR ONLY.
# Created 2026-11-27. Rewritten 2026-11-28 16:45 (Aaron directive).
#
# ── HARD RULE (Aaron, 2026-11-28) ────────────────────────────────────────────
# DO NOT change the session model. Ever.
#   The free seats (opencode/deepseek-v4.1-flash-free, nemotron-3.5-super-vl-free,
#   opencode-go/hy4-flash-free) have a DAILY FREE-MESSAGE CAP that is separate
#   from the Go allowance. When that cap is hit, the user's interactive session
#   is stranded behind a "Free limit reached" modal mid-task (happened
#   2026-11-28 16:33). Aaron said: do not switch back.
#   So this script now only READS and LOGS. It never posts a model change and
#   never spawns a run on a free seat.
#
# What it does:
#   1. Reads the Go usage meters (rolling / weekly / monthly) and appends a line.
#   2. Flags when the rolling or weekly limit is reached, so the human (or the
#      agent) can decide what to do. No automatic action.
#
# Runs via an OpenCode automation every 10 minutes. Costs no model tokens.

OC=/Users/aaronguo/.opencode/bin/opencode
REPO=/Users/aaronguo/Github/Job-Automation-Suite
LOG=$REPO/.scratch_batch/usage_watcher.log

LIMITS=$($OC api get /api/experimental/usage/limits 2>/dev/null) || exit 0

LINE=$(echo "$LIMITS" | python3 -c "
import json, sys
try:
    go = json.load(sys.stdin)['data']['go']
except Exception:
    print('parse-error')
    raise SystemExit
r = go.get('rolling', {})
w = go.get('weekly', {})
m = go.get('monthly', {})
print(f\"rolling={r.get('percent')}% ({r.get('status')}) weekly={w.get('percent')}% ({w.get('status')}) monthly={m.get('percent')}%\")
" 2>/dev/null)

[ -z "$LINE" ] && exit 0

LOG_LINE="$(date '+%m-%d %H:%M') $LINE"
# Avoid spamming identical lines back to back.
LAST=$(tail -n 1 "$LOG" 2>/dev/null | cut -d' ' -f3-)
if [ "$(echo "$LOG_LINE" | cut -d' ' -f3-)" != "$LAST" ]; then
  echo "$LOG_LINE" >> "$LOG"
fi

# Loud marker only when a limit is actually reached. Nothing is changed.
if echo "$LINE" | grep -q "rate-limited"; then
  echo "$(date '+%m-%d %H:%M') LIMIT REACHED — no automatic action taken (monitor-only mode)" >> "$LOG"
fi

exit 0
