#!/bin/bash
# Android 设备无线调试一键开启（本地中继，两 WiFi/换网通用）。
# 前提：设备已用 USB 执行过 `adb tcpip 5555`（重启设备后需重做一次）。
# 原理见 pad_adb_relay.py：守护进程直连 LAN IP 被本地拦截时改连
# 127.0.0.1:15555，中继按 mDNS 自动解析设备当前 IP、换网自动跟随。
# 环境变量：PAD_SERIAL=设备序列号（默认华为平板 MRX-W29）。
SERIAL="${PAD_SERIAL:-S8M6R20A27000680}"
PORT=15555
PIDFILE="$HOME/.hermes/cache/scratch/pad-relay.pid"
LOG="$HOME/.hermes/cache/scratch/pad-relay.log"
mkdir -p "$(dirname "$PIDFILE")"

if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE" 2>/dev/null)" 2>/dev/null; then
  echo "relay already running (pid $(cat "$PIDFILE"))"
else
  PAD_SERIAL="$SERIAL" nohup /usr/bin/python3 "$HOME/pad-adb-relay.py" >"$LOG" 2>&1 &
  echo $! >"$PIDFILE"
  echo "relay started (pid $!, log $LOG)"
  sleep 1
fi

adb disconnect "127.0.0.1:$PORT" >/dev/null 2>&1
adb connect "127.0.0.1:$PORT"
VERDICT=$(adb -s "127.0.0.1:$PORT" shell echo PAD_WIRELESS_OK 2>&1)
echo "verify: $VERDICT"
adb devices -l | grep -E "127.0.0.1:$PORT|$SERIAL" || true
