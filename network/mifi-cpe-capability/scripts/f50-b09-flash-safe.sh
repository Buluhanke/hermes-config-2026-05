#!/bin/zsh
# B09 A/B 安全刷写：35 文件白名单；不写 splloader/miscdata/common_rs1_a/ztepersist。
# userdata 不在白名单；如需保留，先单独 read_part user_partition。
# 用法: ./f50-b09-flash-safe.sh <ROM 目录> [--list|--flash]
# 默认 --list（只打印/校验，不写设备）。--flash 才等待 FDL 并写入。
set -euo pipefail
ROM=${1:?usage: $0 <ROM dir> [--list|--flash]}
MODE=${2:---list}
case "$MODE" in --list|--flash) ;; *) echo "mode must be --list|--flash" >&2; exit 2 ;; esac
TOOLKIT=${F50_TOOLKIT:-$HOME/zte-f50-toolkit}
SPD="$TOOLKIT/mac-f50/bin/spd_dump"
[[ -x "$SPD" ]] || { echo "missing $SPD; set F50_TOOLKIT" >&2; exit 1; }
[[ -d "$ROM" ]] || { echo "missing ROM dir: $ROM" >&2; exit 1; }

FILES=(
  super.bin
  metadata.bin
  nr_modem_a.bin nr_modem_b.bin
  nr_phy_a.bin nr_phy_b.bin
  pm_sys_a.bin pm_sys_b.bin
  dtbo_a.bin dtbo_b.bin
  vendor_boot_a.bin vendor_boot_b.bin
  boot_a.bin boot_b.bin
  vbmeta_odm_a.bin vbmeta_odm_b.bin
  vbmeta_product_a.bin vbmeta_product_b.bin
  vbmeta_system_a.bin vbmeta_system_b.bin
  vbmeta_system_ext_a.bin vbmeta_system_ext_b.bin
  vbmeta_vendor_a.bin vbmeta_vendor_b.bin
  vbmeta_a.bin vbmeta_b.bin
  teecfg_a.bin teecfg_b.bin
  sml_a.bin sml_b.bin
  trustos_a.bin trustos_b.bin
  uboot_a.bin uboot_b.bin
  misc.bin
)
PROTECTED=(splloader.bin miscdata.bin common_rs1_a.bin ztepersist.bin)

for f in "${FILES[@]}"; do
  [[ -s "$ROM/$f" ]] || { echo "MISSING $ROM/$f" >&2; exit 2; }
done
for p in "${PROTECTED[@]}"; do
  [[ " ${FILES[*]} " != *" $p "* ]] || { echo "protected file in whitelist: $p" >&2; exit 3; }
done

echo "ROM=$ROM"
printf 'flashable: %d\n' "${#FILES[@]}"
printf 'protected: %s\n' "${PROTECTED[*]}"
for f in "${FILES[@]}"; do
  printf '%10s  %s\n' "$(stat -f%z "$ROM/$f")" "$f"
done
[[ "$MODE" == --list ]] && exit 0

OUT="${F50_OUT:-$HOME/Backups/f50-b09-flash-$(date +%Y%m%d-%H%M%S)}"
mkdir -p "$OUT"
( cd "$ROM" && sha256sum "${FILES[@]}" > "$OUT/rom-manifest.sha256" )
echo "out=$OUT"

ARGS=(
  --wait 60 --verbose 1 --kickto 2
  exec_addr 0x65012f48
  fdl fdl1-dl.bin 0x65000800
  fdl fdl2-dl.bin 0xb4fffe00
  exec path "$OUT"
)
for f in "${FILES[@]}"; do
  ARGS+=(w "${f:t:r}" "$ROM/$f")
done
ARGS+=(set_active a reset)

echo "waiting for F50 download mode (cold boot: unplug USB/power 5s, replug)"
while true; do
  echo "--- attempt $(date +%H:%M:%S) ---"
  if (cd "$TOOLKIT/mac-f50/vendor" && "$SPD" "${ARGS[@]}"); then
    echo "B09_FLASH_OK $OUT"
    exit 0
  fi
  echo "attempt incomplete; retrying"
  sleep 5
done
