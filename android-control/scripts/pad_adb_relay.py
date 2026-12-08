#!/usr/bin/python3
"""Android 设备无线调试本地中继（通用版，串号经环境变量指定）。

用途：adb 守护进程直连局域网 IP 报 `No route to host`、且 en0 抓包
零发包（守护进程本地 connect 被拦；nc 与原始 ADB CNXN 握手却正常）
时绕过——守护进程连 127.0.0.1:15555，本中继转发到设备当前 IP。
目标 IP 在每次新连接时走 `adb mdns services` 自动解析，设备换 WiFi
（IP 变化）后守护进程重连即自动跟随，无需改配置。

前提：设备 adbd 已处于 TCP 模式（USB 执行过 `adb tcpip 5555`；
重启设备后失效，华为等无原生无线调试开关的机型需重做一次）。

用法：PAD_SERIAL=<adb devices 里的序列号> python3 pad_adb_relay.py
然后 `adb connect 127.0.0.1:15555`，后续以 127.0.0.1:15555 为序列号。
"""
import os
import re
import socket
import subprocess
import threading

SERIAL = os.environ.get("PAD_SERIAL", "S8M6R20A27000680")
LISTEN = ("127.0.0.1", int(os.environ.get("PAD_RELAY_PORT", "15555")))
ADB = os.path.expanduser(os.environ.get("ADB_BIN", "~/.local/bin/adb"))

_cache = {"target": None}


def resolve_target():
    try:
        out = subprocess.run(
            [ADB, "mdns", "services"], capture_output=True, text=True, timeout=8
        ).stdout
        m = re.search(
            rf"adb-{re.escape(SERIAL)}\s+_adb\._tcp\.\s+(\d+\.\d+\.\d+\.\d+):(\d+)",
            out,
        )
        if m:
            _cache["target"] = (m.group(1), int(m.group(2)))
    except Exception as e:
        print(f"resolve err: {e}", flush=True)
    return _cache["target"]


def pump(src, dst):
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except Exception:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except Exception:
            pass


def handle(client):
    target = resolve_target()
    if not target:
        print("no mdns target for serial", SERIAL, flush=True)
        client.close()
        return
    try:
        up = socket.create_connection(target, timeout=5)
    except Exception as e:
        print(f"upstream connect to {target} err: {e}", flush=True)
        client.close()
        return
    print(f"relay {client.getpeername()} -> {target}", flush=True)
    threading.Thread(target=pump, args=(client, up), daemon=True).start()
    threading.Thread(target=pump, args=(up, client), daemon=True).start()


def main():
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(LISTEN)
    srv.listen(8)
    print(f"pad-adb-relay listening on {LISTEN} serial={SERIAL}", flush=True)
    while True:
        client, _ = srv.accept()
        threading.Thread(target=handle, args=(client,), daemon=True).start()


if __name__ == "__main__":
    main()
