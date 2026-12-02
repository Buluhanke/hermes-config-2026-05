#!/bin/bash
# MTK BROM/Preloader 检测：接上 MTK 安卓设备（音箱/平板/盒子）时用来确认调试口与数据线是否可用
# 用法：bash mtk_detect.sh [监听秒数，默认120]
DUR=${1:-120}
MTK_VID=3315   # 0x0e8d 十进制

echo "=== 监听 ${DUR}s，等 MTK 设备出现（VID 0x0e8d = 联发科 BROM/Preloader） ==="
echo "操作顺序：1) 数据线插好设备内部调试口 2) USB 插电脑 3) 拔插一次设备电源（多数机型需按住音量+不放）"
found=0
for i in $(seq 1 "$DUR"); do
  hits=$(ioreg -p IOUSB -w0 2>/dev/null | grep -B1 -A3 "\"idVendor\" = $MTK_VID" | grep '"USB Product Name"' | sed 's/.*= //')
  if [ -n "$hits" ]; then
    echo "[${i}s] ✅ 检测到联发科设备: $hits"
    ioreg -p IOUSB -w0 | grep -A6 "\"idVendor\" = $MTK_VID" | grep -E '"USB (Product|Vendor) Name"|"idProduct"'
    found=1
    break
  fi
  sleep 1
done

if [ "$found" = "0" ]; then
  echo "❌ ${DUR}s 内无联发科 USB 设备出现。按顺序排查："
  echo "   1. 插的是外壳上的 DC 供电口（纯供电无数据）—— 需拆机用内部 Micro-USB 调试口"
  echo "   2. 用的是充电线（无 D+/D- 线芯）—— 换一根能传文件的线"
  echo "   3. 没进 BROM 模式 —— 拔电源，按住音量+（部分机型电源+音量+），再插电源"
  echo "   4. 换 USB 口、去掉扩展坞直插电脑；新固件可能已封 BROM"
  echo "--- 当前所有 USB 设备 ---"
  ioreg -p IOUSB -w0 | grep -E '\+-o ' | sed 's/^[ |+-]*//'
fi
