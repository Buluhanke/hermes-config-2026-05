#!/bin/bash
# Evidence bundle: is the Hermes gateway supervised, single-owner, and actually up?
# Read-only, safe to run while the gateway is alive.
# Usage: check-gateway-supervision.sh [gateway-port]   (default 8642)

PORT="${1:-8642}"
GUI_LABEL=ai.hermes.gateway
SYS_LABEL=ai.hermes.gateway.sysd
KEEPER_LOG=/Users/aimac/.hermes/logs/gateway-sysd-ensure.log

fail=0
section() { printf '\n== %s ==\n' "$1"; }
ok()   { printf 'OK   %s\n' "$1"; }
warn() { printf 'WARN %s\n' "$1"; fail=1; }

section "boot / auto-login"
printf 'boot time:   %s\n' "$(date -r "$(sysctl -n kernel.boottime)" '+%H:%M:%S' 2>/dev/null)"
printf 'auto-login:  %s\n' "$(defaults read /Library/Preferences/com.apple.loginwindow autoLoginUser 2>/dev/null || echo 'not set')"
printf 'FileVault:   %s\n' "$(fdesetup status 2>/dev/null | head -1)"

section "launchd jobs"
for spec in "gui/501/$GUI_LABEL" "system/$SYS_LABEL"; do
  echo "--- $spec"
  launchctl print "$spec" 2>&1 | grep -E '^[[:space:]]*(state|runs|last exit|program) ='
done

section "listener on :$PORT"
LISTENERS=$(lsof -ti ":$PORT" -sTCP:LISTEN -P -n 2>/dev/null)
if [ -z "$LISTENERS" ]; then
  warn "nothing listening on :$PORT — gateway is down"
else
  for p in $LISTENERS; do
    printf 'PID %s started %s\n' "$p" "$(ps -o lstart= -p "$p" 2>/dev/null)"
  done
  if [ "$(echo "$LISTENERS" | wc -l)" -gt 1 ]; then
    warn "multiple listeners on :$PORT — duplicate gateway"
  fi
fi

section "gateway processes (listening or not)"
for pat in 'hermes_cli\.main.*gateway run' 'hermes gateway run'; do
  pgrep -f "$pat" 2>/dev/null | while read -r p; do
    printf 'PID %s ppid %s started %s\n' "$p" "$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' ')" "$(ps -o lstart= -p "$p" 2>/dev/null)"
  done
done

section "keeper log (last 3 lines)"
if [ -f "$KEEPER_LOG" ]; then tail -n 3 "$KEEPER_LOG"; else warn "no keeper log at $KEEPER_LOG"; fi

section "verdict"
if [ -n "$LISTENERS" ] && [ "$(echo "$LISTENERS" | wc -l)" -eq 1 ]; then
  ok "single gateway listening on :$PORT"
else
  warn "gateway not up single-owned"
fi
exit "$fail"
