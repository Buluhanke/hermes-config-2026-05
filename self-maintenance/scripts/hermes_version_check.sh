#!/bin/bash
# Hermes 版本核验（只读）：本地 HEAD/tag vs origin 最新 stable tag vs 运行中网关 /health
# 用法: bash ~/.hermes/skills/self-maintenance/scripts/hermes_version_check.sh
set -uo pipefail
REPO="$HOME/.hermes/hermes-agent"

echo "== 本地 =="
hermes --version 2>&1 | head -2

if [ ! -d "$REPO/.git" ]; then
  echo "!! 不是 git 仓库: $REPO"
  exit 1
fi
cd "$REPO" || exit 1

echo "HEAD: $(git rev-parse --short HEAD)  $(git log -1 --format=%cI)"
echo "describe: $(git describe --tags --always 2>/dev/null)"
echo "exact tag: $(git describe --tags --exact-match 2>/dev/null || echo '-')"
echo "dirty files: $(git status --porcelain | wc -l | tr -d ' ')"

git fetch origin --tags --quiet 2>/dev/null
echo "behind origin/main: $(git rev-list --count HEAD..origin/main 2>/dev/null || echo '?')"
echo "origin 最新 tag（剥离 ^{} 剥离行）:"
git ls-remote --tags origin 2>/dev/null | awk -F'refs/tags/' '{print $2}' | grep -v '\^{}' | sort -V | tail -4

echo
echo "== 运行中网关 =="
curl -s -m 4 http://127.0.0.1:8642/health || echo "!! 8642 无 /health 响应"
echo
pgrep -f "hermes_cli.main serve" | head -3 | while read -r p; do
  echo "gateway pid $p start: $(ps -o lstart= -p "$p" 2>/dev/null)"
done