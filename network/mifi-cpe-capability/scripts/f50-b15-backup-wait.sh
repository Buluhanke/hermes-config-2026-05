#!/bin/zsh
# 单参数：zte-f50-toolkit 根目录；第二参数 manual|standard，默认 manual。
# B15 stock --kickto 2 会在 FDL2 报 incompatible partition；manual 用 exec_addr 加载 UMS9620 专用 exec。
# 用法：./f50-b15-backup-wait.sh /path/to/zte-f50-toolkit [manual|standard]
# 设备必须已接 USB；先启动本脚本，再断电/重插 USB（5 秒）进入下载模式。
# 成功只认 <OUT>/partition_list.xml，不认退出码。
set -euo pipefail

TOOLKIT=${1:?usage: $0 /path/to/zte-f50-toolkit [manual|standard]}
MODE=${2:-manual}
case "$MODE" in manual|standard) ;; *) echo "mode must be manual|standard" >&2; exit 2 ;; esac
SPD="$TOOLKIT/mac-f50/bin/spd_dump"
[[ -x "$SPD" ]] || { echo "missing $SPD; run $TOOLKIT/mac-f50/install-mac.sh first" >&2; exit 1; }
OUT="${F50_OUT:-$TOOLKIT/../backups/mac_wait}"
mkdir -p "$OUT"

run_attempt() {
  if [[ "$MODE" == "manual" ]]; then
    (cd "$TOOLKIT/mac-f50/vendor" && "$SPD" --wait 45 --verbose 1 --kickto 2 \
      exec_addr 0x65012f48 \
      fdl fdl1-dl.bin 0x65000800 \
      fdl fdl2-dl.bin 0xb4fffe00 \
      exec path "$OUT" r all_lite reset)
  else
    "$SPD" --wait 90 --verbose 1 --kickto 2 path "$OUT" r all_lite reset
  fi
}

echo "waiting for F50 download mode (mode=$MODE; cold-boot: unplug/replug USB within 90s)"
while true; do
  if [[ -f "$OUT/partition_list.xml" ]]; then
    echo "BACKUP_READY $OUT"
    exit 0
  fi
  echo "--- attempt $(date +%H:%M:%S) ---"
  if run_attempt; then
    if [[ -f "$OUT/partition_list.xml" ]]; then
      echo "BACKUP_READY $OUT"
      exit 0
    fi
  fi
  echo "not ready; cold-boot again"
  sleep 5
done
